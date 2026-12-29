"""Tests for database migration and backfill helpers."""

from __future__ import annotations

from pathlib import Path

from src.ingest import _build_source_account_type_map
from src.store.database import (
    backfill_account_type_from_config,
    connect,
    init_db,
    insert_transactions,
    transaction_hash,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_row(source: str, date: str = "2024-01-01", amount: float = -10.0, desc: str = "test") -> dict:
    return {
        "source": source,
        "date": date,
        "description": desc,
        "amount": amount,
        "hash": transaction_hash(source, date, amount, desc, "n0"),
    }


# ---------------------------------------------------------------------------
# backfill_account_type_from_config
# ---------------------------------------------------------------------------

def test_backfill_sets_joint_for_joint_source(tmp_path: Path) -> None:
    """Historical joint rows (defaulted to 'joint') stay 'joint' after backfill."""
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    insert_transactions(conn, [_make_row("caixabank_joint")])

    n = backfill_account_type_from_config(conn, {"caixabank_joint": "joint"})
    assert n == 0  # already correct — no rows needed updating

    row = conn.execute("SELECT account_type FROM transactions").fetchone()
    assert row["account_type"] == "joint"
    conn.close()


def test_backfill_corrects_personal_source(tmp_path: Path) -> None:
    """Rows from a source now configured as personal must be updated."""
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    # Simulate historical import: row was inserted with account_type='joint' (the default)
    insert_transactions(conn, [_make_row("caixabank_personal")])

    row_before = conn.execute("SELECT account_type FROM transactions").fetchone()
    assert row_before["account_type"] == "joint"

    n = backfill_account_type_from_config(conn, {"caixabank_personal": "personal"})
    assert n == 1

    row_after = conn.execute("SELECT account_type FROM transactions").fetchone()
    assert row_after["account_type"] == "personal"
    conn.close()


def test_backfill_handles_multiple_sources(tmp_path: Path) -> None:
    """Mixed joint/personal sources are each backfilled correctly."""
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    rows = [
        _make_row("caixabank_joint", desc="joint tx"),
        _make_row("caixabank_personal", date="2024-01-02", desc="personal tx"),
    ]
    insert_transactions(conn, rows)

    source_map = {"caixabank_joint": "joint", "caixabank_personal": "personal"}
    n = backfill_account_type_from_config(conn, source_map)
    # joint row already correct (0 updates), personal row needs correction (1 update)
    assert n == 1

    joint_row = conn.execute(
        "SELECT account_type FROM transactions WHERE source = 'caixabank_joint'"
    ).fetchone()
    personal_row = conn.execute(
        "SELECT account_type FROM transactions WHERE source = 'caixabank_personal'"
    ).fetchone()
    assert joint_row["account_type"] == "joint"
    assert personal_row["account_type"] == "personal"
    conn.close()


def test_backfill_empty_map_returns_zero(tmp_path: Path) -> None:
    """An empty source map is a no-op."""
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    insert_transactions(conn, [_make_row("some_source")])
    assert backfill_account_type_from_config(conn, {}) == 0
    conn.close()


def test_backfill_idempotent(tmp_path: Path) -> None:
    """Calling backfill twice with the same map only updates rows once."""
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    insert_transactions(conn, [_make_row("caixabank_personal")])

    n1 = backfill_account_type_from_config(conn, {"caixabank_personal": "personal"})
    n2 = backfill_account_type_from_config(conn, {"caixabank_personal": "personal"})
    assert n1 == 1
    assert n2 == 0  # second call: already correct, nothing to update
    conn.close()


# ---------------------------------------------------------------------------
# _build_source_account_type_map
# ---------------------------------------------------------------------------

def test_build_source_map_joint() -> None:
    cfg = {
        "accounts": {"acct_joint": {"type": "shared"}},
        "bank_imports": {
            "sources": [{"id": "caixabank_joint", "account_key": "acct_joint", "file": "f.xls", "parser": "caixabank"}]
        },
    }
    m = _build_source_account_type_map(cfg)
    assert m == {"caixabank_joint": "joint"}


def test_build_source_map_personal() -> None:
    cfg = {
        "accounts": {"acct_personal": {"type": "personal"}},
        "bank_imports": {
            "sources": [{"id": "caixabank_personal", "account_key": "acct_personal", "file": "f.xls", "parser": "caixabank"}]
        },
    }
    m = _build_source_account_type_map(cfg)
    assert m == {"caixabank_personal": "personal"}


def test_build_source_map_mixed() -> None:
    cfg = {
        "accounts": {
            "acct_joint": {"type": "shared"},
            "acct_personal": {"type": "personal"},
        },
        "bank_imports": {
            "sources": [
                {"id": "src_joint", "account_key": "acct_joint", "file": "j.xls", "parser": "caixabank"},
                {"id": "src_personal", "account_key": "acct_personal", "file": "p.xls", "parser": "caixabank"},
            ]
        },
    }
    m = _build_source_account_type_map(cfg)
    assert m == {"src_joint": "joint", "src_personal": "personal"}


def test_build_source_map_no_sources() -> None:
    cfg = {"accounts": {}, "bank_imports": {}}
    assert _build_source_account_type_map(cfg) == {}


def test_build_source_map_missing_account_key_defaults_to_joint() -> None:
    """Source without account_key or with unknown key defaults to 'joint'."""
    cfg = {
        "accounts": {},
        "bank_imports": {
            "sources": [{"id": "unknown_src", "file": "f.xls", "parser": "caixabank"}]
        },
    }
    m = _build_source_account_type_map(cfg)
    assert m == {"unknown_src": "joint"}


def test_manual_override_pins_a_row_against_reclassification(tmp_path) -> None:
    """A pinned row keeps its category no matter what the classifier would say."""
    from src.store.database import (
        clear_manual_override,
        connect,
        init_db,
        insert_transactions,
        list_manual_overrides,
        reclassify_all,
        set_manual_override,
        transaction_hash,
    )

    conn = connect(tmp_path / "t.db")
    init_db(conn)
    desc = "transfer from an account holder"
    insert_transactions(conn, [{
        "source": "revolut_joint", "date": "2026-05-19", "description": desc,
        "amount": 5000.0, "category": "contribution", "direction": "contribution",
        "partner": "partner_a", "manual_override": 0, "yyyymm": "202605",
        "rule": "contribution", "account_type": "joint",
        "hash": transaction_hash("revolut_joint", "2026-05-19", 5000.0, desc, "n0"),
    }])
    tx_id = conn.execute("SELECT id FROM transactions").fetchone()["id"]

    # Everything the classifier sees says "contribution".
    always_contribution = lambda d, a, t="joint": ("contribution", "contribution", "contribution", "partner_a")

    assert set_manual_override(conn, tx_id, "other") is True
    res = reclassify_all(conn, always_contribution)
    assert res["rows_touched"] == 0, "a pinned row must not be reclassified"
    assert conn.execute("SELECT category FROM transactions").fetchone()["category"] == "other"

    listed = list_manual_overrides(conn)
    assert [o["id"] for o in listed] == [tx_id]

    # Releasing it hands the row back to the classifier.
    assert clear_manual_override(conn, tx_id) is True
    assert clear_manual_override(conn, tx_id) is False, "releasing twice is a no-op"
    reclassify_all(conn, always_contribution)
    assert conn.execute("SELECT category FROM transactions").fetchone()["category"] == "contribution"
    conn.close()


def test_manual_override_on_missing_row_returns_false(tmp_path) -> None:
    from src.store.database import connect, init_db, set_manual_override

    conn = connect(tmp_path / "t.db")
    init_db(conn)
    assert set_manual_override(conn, 99999, "other") is False
    conn.close()


def test_cb_columns_have_one_source_for_schema_insert_and_null_skeleton(tmp_path) -> None:
    """The DDL, the INSERT column list and the parser skeleton all follow CB_DETAIL_COLS."""
    from src.store.cb_columns import CB_COLUMN_NAMES, CB_DETAIL_COLS, cb_null_row
    from src.store.database import _INSERT_COLS, _INSERT_SQL, connect, init_db

    conn = connect(tmp_path / "t.db")
    init_db(conn)
    table = {r[1]: r[2] for r in conn.execute("PRAGMA table_info(transactions)")}
    conn.close()

    assert {name: typ for name, typ in CB_DETAIL_COLS}.items() <= table.items()
    assert set(cb_null_row()) == set(CB_COLUMN_NAMES)
    assert all(v is None for v in cb_null_row().values())
    assert _INSERT_SQL.count("?") == len(_INSERT_COLS)
    assert set(_INSERT_COLS) <= set(table)


def test_manual_override_direction_matches_the_classifier(tmp_path) -> None:
    """A pinned row gets the direction classify_direction gives, for joint and personal accounts."""
    from src.rules.classifier import classify_direction
    from src.store.database import (
        connect,
        init_db,
        insert_transactions,
        set_manual_override,
        transaction_hash,
    )

    conn = connect(tmp_path / "t.db")
    init_db(conn)
    cases = [
        ("joint", -10.0, "other"), ("joint", 10.0, "other"), ("joint", 10.0, "food"),
        ("personal", -10.0, "food"), ("personal", 10.0, "other"), ("joint", 10.0, "contribution"),
    ]
    for i, (acct, amount, category) in enumerate(cases):
        desc = f"row {i}"
        insert_transactions(conn, [{
            "source": "s", "date": "2026-05-19", "description": desc, "amount": amount,
            "account_type": acct, "hash": transaction_hash("s", "2026-05-19", amount, desc, "n0"),
        }])
        tx_id = conn.execute("SELECT id FROM transactions WHERE description = ?", (desc,)).fetchone()["id"]
        assert set_manual_override(conn, tx_id, category) is True
        got = conn.execute("SELECT direction FROM transactions WHERE id = ?", (tx_id,)).fetchone()["direction"]
        assert got == classify_direction(amount, category, acct)
    conn.close()


_LEGACY_SCHEMA = """
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, date TEXT NOT NULL,
    value_date TEXT, description TEXT NOT NULL, amount REAL NOT NULL, balance REAL,
    category TEXT DEFAULT 'other', direction TEXT DEFAULT 'expense', partner TEXT,
    manual_override INTEGER DEFAULT 0, yyyymm TEXT, extra_json TEXT,
    hash TEXT UNIQUE NOT NULL, created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);
"""


def test_init_db_upgrades_a_legacy_table_in_one_pass(tmp_path) -> None:
    """A table from before rule, account_type and the cb_* columns gains all of them, data intact."""
    from src.store.cb_columns import CB_COLUMN_NAMES
    from src.store.database import connect, init_db, transaction_hash

    conn = connect(tmp_path / "legacy.db")
    conn.executescript(_LEGACY_SCHEMA)
    conn.execute("PRAGMA user_version = 2")
    h = transaction_hash("cb", "2024-01-05", -10.0, "coffee", "n#0")
    conn.execute(
        "INSERT INTO transactions (source, date, description, amount, hash)"
        " VALUES ('cb', '2024-01-05', 'coffee', -10.0, ?)",
        (h,),
    )
    conn.commit()

    init_db(conn)
    init_db(conn)  # idempotent

    cols = {r[1] for r in conn.execute("PRAGMA table_info(transactions)")}
    assert {"rule", "account_type", *CB_COLUMN_NAMES} <= cols
    row = conn.execute("SELECT rule, account_type, cb_oficina FROM transactions").fetchone()
    assert (row["rule"], row["account_type"], row["cb_oficina"]) == ("default", "joint", None)
    conn.close()


def test_new_schema_has_no_extra_json_and_a_legacy_one_still_accepts_inserts(tmp_path) -> None:
    """Nothing writes extra_json: a fresh DB omits it, an old DB keeps the unused NULL column."""
    from src.store.database import connect, init_db, insert_transactions

    row = {
        "source": "cb", "date": "2024-01-05", "description": "coffee", "amount": -10.0,
        "hash": "h1",
    }
    fresh = connect(tmp_path / "fresh.db")
    init_db(fresh)
    assert "extra_json" not in {r[1] for r in fresh.execute("PRAGMA table_info(transactions)")}
    assert insert_transactions(fresh, [row]) == (1, 0)
    fresh.close()

    legacy = connect(tmp_path / "legacy.db")
    legacy.executescript(_LEGACY_SCHEMA)
    init_db(legacy)
    assert insert_transactions(legacy, [row]) == (1, 0)
    assert legacy.execute("SELECT extra_json FROM transactions").fetchone()[0] is None
    legacy.close()
