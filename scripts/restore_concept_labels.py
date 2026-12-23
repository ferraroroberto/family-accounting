"""One-off: restore the concept-9 label into stored CaixaBank rows the newer export left without it.

The newer CaixaBank export omits the label that the older one carried in complementary
concept 9 (``04000022SIO COMPRA CON TARJETA`` on a card purchase). The parser now puts
the label back for the pairs in ``CONCEPT_LABELS``, so a row already stored without it
would hash differently from a re-import of its own file. This rewrites ``description`` and
``hash`` of those stored rows to what the parser produces today, then reclassifies
(pinned rows keep their category).

Dry run by default. ``--apply`` first copies the database next to itself, because the
hashes change. A row whose new hash already belongs to another row is reported and left
alone: that is a duplicate import to delete by hand, never something to delete here.

    & .\\.venv\\Scripts\\python.exe -m scripts.restore_concept_labels
    & .\\.venv\\Scripts\\python.exe -m scripts.restore_concept_labels --apply
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config_manager import load_config
from src.ingest import reclassify_database
from src.logger import get_logger
from src.parsers.caixabank import _description_from_cc, concept_label
from src.store.database import (
    _discriminator_source,
    _utc_now_iso,
    connect,
    default_db_path,
    init_db,
    transaction_hash,
)

log = get_logger(__name__)


def _stored_cells(row: sqlite3.Row) -> dict[str, str]:
    return {f"cc{k}": row[f"cb_cc{k}"] or "" for k in range(1, 11)}


def restore_labels(conn: sqlite3.Connection, apply: bool) -> dict[str, Any]:
    """Rewrite description and hash of stored rows missing their label; returns counts and collisions."""
    candidates = [
        r for r in conn.execute(
            "SELECT * FROM transactions WHERE source LIKE 'caixabank%' AND trim(coalesce(cb_cc9, '')) = ''"
        )
        if concept_label(r["cb_concepto_propio"], r["cb_concepto_comun"], r["cb_cc9"])
    ]
    new_desc: dict[int, str] = {}
    for r in candidates:
        label = concept_label(r["cb_concepto_propio"], r["cb_concepto_comun"], r["cb_cc9"])
        new_desc[r["id"]] = _description_from_cc({**_stored_cells(r), "cc9": label or ""}).strip().lower()

    # Rehash with the same occurrence counting a fresh import uses: all rows of an
    # affected (source, date), in id order, so identical same-day rows stay told apart.
    days = sorted({(r["source"], r["date"]) for r in candidates})
    existing_hashes = {h for (h,) in conn.execute("SELECT hash FROM transactions")}
    updates: list[tuple[str, str, int]] = []
    collisions: list[int] = []
    for source, day in days:
        next_discriminator = _discriminator_source()
        day_rows = conn.execute(
            "SELECT id, source, date, amount, description, balance, hash FROM transactions "
            "WHERE source = ? AND date = ? ORDER BY id", (source, day),
        ).fetchall()
        # A candidate that now matches a stored row in everything the hash sees, running
        # balance included, is that row's own earlier import: a person decides, not the script.
        settled = {
            (r["amount"], r["description"], r["balance"]) for r in day_rows if r["id"] not in new_desc
        }
        for r in day_rows:
            desc = new_desc.get(r["id"], r["description"])
            h = transaction_hash(
                r["source"], r["date"], r["amount"], desc,
                next_discriminator(r["source"], r["date"], r["amount"], desc, r["balance"]),
            )
            if r["id"] not in new_desc:
                continue
            if (r["amount"], desc, r["balance"]) in settled or (h in existing_hashes and h != r["hash"]):
                collisions.append(r["id"])
                continue
            if desc == r["description"] and h == r["hash"]:
                continue
            existing_hashes.add(h)
            updates.append((desc, h, r["id"]))

    if apply and updates:
        now = _utc_now_iso()
        conn.executemany(
            "UPDATE transactions SET description = ?, hash = ?, updated_at = ? WHERE id = ?",
            [(d, h, now, i) for d, h, i in updates],
        )
        conn.commit()
    return {"candidates": len(candidates), "rewritten": len(updates), "collisions": collisions}


def _backup(db_path: Path) -> Path:
    target = db_path.with_name(f"{db_path.stem}.pre-labels-{datetime.now():%Y%m%d-%H%M%S}{db_path.suffix}")
    src, dst = connect(db_path), connect(target)
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    return target


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="write the changes (default is a dry run)")
    ap.add_argument("--db", type=Path, default=None, help="database path (default: data/expenses.db)")
    args = ap.parse_args()

    db_path = args.db or default_db_path()
    if args.apply:
        print(f"backup: {_backup(db_path)}")
    conn = connect(db_path)
    init_db(conn)
    result = restore_labels(conn, args.apply)
    conn.close()
    verb = "rewrote" if args.apply else "would rewrite"
    print(f"{result['candidates']} stored rows lack their label; {verb} {result['rewritten']}")
    if result["collisions"]:
        print(f"hash already taken (duplicate rows, ids): {result['collisions']}")
    if args.apply:
        res = reclassify_database(load_config(), db_path)
        print(f"reclassified: {res['rows_touched']} rows touched, {res['rows_changed']} changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
