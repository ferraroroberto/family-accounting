"""The read-only query tool, against an invented fixture database."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from src.query import main, open_database
from src.store.database import (
    assign_hashes,
    connect,
    init_db,
    insert_transactions,
    log_import,
)


def _row(source: str, day: str, amount: float, description: str, **extra: object) -> dict:
    return {
        "source": source,
        "date": day,
        "amount": amount,
        "description": description,
        "yyyymm": day[:4] + day[5:7],
        **extra,
    }


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "fixture.db"
    rows = [
        _row("bank_a", "2024-03-02", -30.0, "green grocer", category="food"),
        _row("bank_a", "2024-01-10", -10.5, "toy shop", category="kids", cb_cc1="ÁRBOL GIFT"),
        _row("bank_a", "2024-01-25", -20.25, "green grocer", category="food"),
        _row("bank_a", "2024-03-15", 5.0, "green grocer refund", category="food", direction="refund"),
        _row("bank_b", "2023-12-31", -99.0, "gym fee", account_type="personal", cb_concepto_comun="17"),
    ]
    assign_hashes(rows)
    conn = connect(path)
    init_db(conn)
    insert_transactions(conn, rows)
    log_import(conn, "bank_a", "first.csv", 3, 0, "2024-01-10", "2024-03-02")
    log_import(conn, "bank_a", "second.csv", 1, 3, "2024-01-10", "2024-03-15")
    conn.close()
    return path


def _query(capsys: pytest.CaptureFixture[str], db_path: Path, *argv: str) -> dict:
    assert main([*argv, "--db", str(db_path), "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_query_connection_refuses_writes(db_path: Path) -> None:
    conn = open_database(db_path)
    for statement in ("DELETE FROM transactions", "CREATE TABLE extra (x)", "PRAGMA user_version = 9"):
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute(statement)
    conn.close()


def test_coverage_reports_range_gap_and_last_import(capsys, db_path: Path) -> None:
    result = _query(capsys, db_path, "coverage")
    bank_a, bank_b = result["accounts"]
    assert (bank_a["first_date"], bank_a["last_date"], bank_a["rows"]) == ("2024-01-10", "2024-03-15", 4)
    assert bank_a["month_gaps"] == ["2024-02"]
    assert bank_a["last_import"]["file"] == "second.csv"
    assert (bank_b["account_type"], bank_b["month_gaps"], bank_b["last_import"]) == ("personal", [], None)
    assert result["row_count"] == 5


def test_search_sorts_by_date_and_notes_cut_rows(capsys, db_path: Path) -> None:
    result = _query(capsys, db_path, "search", "--limit", "2")
    assert [r["date"] for r in result["rows"]] == ["2023-12-31", "2024-01-10"]
    assert (result["row_count"], result["shown"], result["more_rows"]) == (5, 2, True)

    assert main(["search", "--limit", "2", "--db", str(db_path)]) == 0
    assert "rows: 2 of 5 (more rows" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("argv", "dates"),
    [
        (["--text", "GROCER"], ["2024-01-25", "2024-03-02", "2024-03-15"]),
        (["--text", "árbol"], ["2024-01-10"]),
        (["--from", "2024-01-25", "--to", "2024-03-02"], ["2024-01-25", "2024-03-02"]),
        (["--min", "-30", "--max", "-20"], ["2024-01-25", "2024-03-02"]),
        (["--category", "kids"], ["2024-01-10"]),
        (["--source", "bank_b"], ["2023-12-31"]),
        (["--account-type", "personal"], ["2023-12-31"]),
        (["--direction", "refund"], ["2024-03-15"]),
        (["--text", "%"], []),
    ],
)
def test_search_filters(capsys, db_path: Path, argv: list[str], dates: list[str]) -> None:
    result = _query(capsys, db_path, "search", *argv)
    assert [r["date"] for r in result["rows"]] == dates
    assert result["row_count"] == len(dates)
    assert result["filters"]


@pytest.mark.parametrize(
    ("by", "groups"),
    [
        ("month", [("2024-01", -20.25), ("2024-03", -25.0)]),
        ("category", [("food", -45.25)]),
        ("source", [("bank_a", -45.25)]),
    ],
)
def test_totals(capsys, db_path: Path, by: str, groups: list[tuple[str, float]]) -> None:
    result = _query(capsys, db_path, "totals", "--by", by, "--text", "grocer")
    assert [(g["key"], g["total"]) for g in result["groups"]] == groups
    assert (result["total"], result["row_count"]) == (-45.25, 3)


@pytest.mark.parametrize(
    "argv",
    [["coverage"], ["search"], ["search", "--json"], ["totals", "--by", "month"]],
)
def test_repeat_runs_are_byte_identical(db_path: Path, argv: list[str]) -> None:
    command = [sys.executable, "-m", "src.query", *argv, "--db", str(db_path)]
    root = Path(__file__).resolve().parents[3]
    first, second = (
        subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            check=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        for _ in range(2)
    )
    assert first == second
    assert b"filters" in first


def test_missing_database_is_reported_and_not_created(capsys, tmp_path: Path) -> None:
    path = tmp_path / "absent.db"
    assert main(["coverage", "--db", str(path)]) == 2
    assert "no database" in capsys.readouterr().err
    assert not path.exists()


def test_bad_date_is_rejected(db_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["search", "--from", "march", "--db", str(db_path)])
