"""The newer CaixaBank export drops the concept-9 label; the parser restores it so old and new exports dedup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from openpyxl import Workbook

from scripts.restore_concept_labels import restore_labels
from src.ingest import load_and_parse_source
from src.parsers.caixabank import concept_label
from src.store.database import connect, init_db, insert_transactions

_HEADER = [
    "Oficina", "Divisa", "F. Operación", "F. Valor",
    "Ingreso (+)", "Gasto (-)", "Saldo (+)", "Saldo (-)",
    "Concepto común", "Concepto propio", "Referencia 1", "Referencia 2",
    *[f"Concepto complementario {k}" for k in range(1, 11)],
]
_CARD_LABEL = "04000022SIO                           COMPRA CON TARJETA"


def _card_row(merchant: str, cc9: str, balance: float, propio: str = "040", comun: str = "12") -> list:
    cc = [merchant, "", "", "", "", "", "", "", cc9, ""]
    return ["0599", "EUR", "2026-09-02", "2026-09-02", 0, 12.5, balance, "", comun, propio, "0", "1", *cc]


def _export(tmp_path: Path, name: str, rows: list[list]) -> dict:
    wb = Workbook()
    ws = wb.active
    ws.append(_HEADER)
    for r in rows:
        ws.append(r)
    wb.save(tmp_path / name)
    wb.close()
    cfg = {"bank_imports": {"base_directory": str(tmp_path)}, "accounts": {"cb": {"type": "shared"}}}
    return {"cfg": cfg, "spec": {"id": "caixabank_joint", "account_key": "cb", "file": name, "parser": "caixabank"}}


def _parse(tmp_path: Path, name: str, rows: list[list]) -> list[dict]:
    e = _export(tmp_path, name, rows)
    return load_and_parse_source(e["cfg"], e["spec"])


def test_new_format_card_row_gets_the_card_label(tmp_path: Path) -> None:
    (row,) = _parse(tmp_path, "new.xlsx", [_card_row("EXAMPLE SHOP", "", 100.0)])
    assert row["description"] == "example shop 04000022sio compra con tarjeta"
    assert row["cb_cc9"] is None


def test_old_and_new_format_of_the_same_card_movement_share_a_hash(tmp_path: Path) -> None:
    (old,) = _parse(tmp_path, "old.xlsx", [_card_row("EXAMPLE SHOP", _CARD_LABEL, 100.0)])
    (new,) = _parse(tmp_path, "new.xlsx", [_card_row("EXAMPLE SHOP", "", 100.0)])
    assert old["description"] == new["description"]
    assert old["hash"] == new["hash"]


def test_unmapped_pair_and_filled_cell_are_left_alone() -> None:
    assert concept_label("048", "02", "") is None
    assert concept_label("040", "12", "COUNTERPARTY NAME") is None
    assert concept_label("040", "12", "  ") == "04000022SIO COMPRA CON TARJETA"


def _store_new_format_row(conn: sqlite3.Connection, tmp_path: Path) -> None:
    """Store a card row the way the parser did before it restored the label."""
    (row,) = _parse(tmp_path, "new.xlsx", [_card_row("EXAMPLE SHOP", "", 100.0)])
    row["description"] = "example shop"
    row["manual_override"] = 0
    from src.store.database import assign_hashes

    assign_hashes([row])
    insert_transactions(conn, [row])


def test_migration_makes_a_reimport_add_nothing(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    init_db(conn)
    _store_new_format_row(conn, tmp_path)

    dry = restore_labels(conn, apply=False)
    assert (dry["candidates"], dry["rewritten"]) == (1, 1)
    assert conn.execute("SELECT description FROM transactions").fetchone()[0] == "example shop"

    assert restore_labels(conn, apply=True)["rewritten"] == 1
    assert conn.execute("SELECT description FROM transactions").fetchone()[0].endswith("compra con tarjeta")

    e = _export(tmp_path, "again.xlsx", [_card_row("EXAMPLE SHOP", "", 100.0)])
    assert insert_transactions(conn, load_and_parse_source(e["cfg"], e["spec"])) == (0, 1)
    assert restore_labels(conn, apply=True)["rewritten"] == 0
    conn.close()


def test_migration_reports_a_duplicate_instead_of_deleting_it(tmp_path: Path) -> None:
    conn = connect(tmp_path / "t.db")
    init_db(conn)
    (old,) = _parse(tmp_path, "old.xlsx", [_card_row("EXAMPLE SHOP", _CARD_LABEL, 100.0)])
    insert_transactions(conn, [old])
    _store_new_format_row(conn, tmp_path)

    result = restore_labels(conn, apply=True)
    assert result["rewritten"] == 0 and len(result["collisions"]) == 1
    assert conn.execute("SELECT count(*) FROM transactions").fetchone()[0] == 2
    conn.close()
