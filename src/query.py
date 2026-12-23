"""Read-only search over the stored bank transactions: ``python -m src.query``."""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from src.store.cb_columns import CB_COLUMN_NAMES
from src.store.database import connect_readonly, default_db_path

DEFAULT_LIMIT = 50

# Filter name -> command-line flag, in the order the applied filters are reported.
_FILTERS: tuple[tuple[str, str], ...] = (
    ("text", "--text"),
    ("date_from", "--from"),
    ("date_to", "--to"),
    ("min_amount", "--min"),
    ("max_amount", "--max"),
    ("category", "--category"),
    ("source", "--source"),
    ("account_type", "--account-type"),
    ("direction", "--direction"),
)

_CONCEPT_COLUMNS = tuple(c for c in CB_COLUMN_NAMES if c.startswith(("cb_concepto_", "cb_cc")))

# One static statement: a filter that is not set binds NULL and matches every row.
_SEARCH_SQL = """
SELECT *
FROM transactions
WHERE (:text IS NULL OR text_match(
          :text, description, cb_concepto_comun, cb_concepto_propio,
          cb_cc1, cb_cc2, cb_cc3, cb_cc4, cb_cc5, cb_cc6, cb_cc7, cb_cc8, cb_cc9, cb_cc10))
  AND (:date_from IS NULL OR date >= :date_from)
  AND (:date_to IS NULL OR date <= :date_to)
  AND (:min_amount IS NULL OR amount >= :min_amount)
  AND (:max_amount IS NULL OR amount <= :max_amount)
  AND (:category IS NULL OR category = :category)
  AND (:source IS NULL OR source = :source)
  AND (:account_type IS NULL OR account_type = :account_type)
  AND (:direction IS NULL OR direction = :direction)
ORDER BY date, id
"""

_ROW_FIELDS = (
    "id", "date", "value_date", "amount", "balance", "source", "account_type",
    "category", "direction", "partner", "description",
)

_GROUP_KEYS = {
    "month": lambda row: row["date"][:7],
    "category": lambda row: row["category"],
    "source": lambda row: row["source"],
}


def _money(value: float) -> float:
    """Two decimals, never ``-0.0``."""
    return round(value, 2) + 0.0


def _text_match(needle: str, *values: str | None) -> bool:
    # SQLite's own lower() and LIKE fold ASCII only, which misses accented capitals.
    return any(needle in v.casefold() for v in values if v)


def open_database(db_path: Path | None = None) -> sqlite3.Connection:
    """A read-only connection with the text matcher the search statement calls."""
    conn = connect_readonly(db_path)
    conn.create_function("text_match", -1, _text_match, deterministic=True)
    return conn


def _matching_rows(conn: sqlite3.Connection, filters: dict[str, Any]) -> list[sqlite3.Row]:
    params = {name: filters.get(name) for name, _ in _FILTERS}
    if params["text"] is not None:
        params["text"] = params["text"].casefold()
    return conn.execute(_SEARCH_SQL, params).fetchall()


def _month_gaps(months: set[str]) -> list[str]:
    """Calendar months (``YYYY-MM``) missing between the first and last of *months*."""
    first, last = min(months), max(months)
    year, month = int(first[:4]), int(first[5:7])
    gaps: list[str] = []
    while (current := f"{year:04d}-{month:02d}") < last:
        if current not in months:
            gaps.append(current)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return gaps


def coverage(conn: sqlite3.Connection) -> dict[str, Any]:
    """Dates, row count, month gaps and last import for each source and account type."""
    last_import = {
        row["source"]: {"time": row["timestamp"], "file": row["filename"]}
        for row in conn.execute("SELECT source, filename, timestamp FROM import_log ORDER BY timestamp, id")
    }
    dates: dict[tuple[str, str], list[str]] = {}
    for row in conn.execute("SELECT source, account_type, date FROM transactions ORDER BY date"):
        dates.setdefault((row["source"], row["account_type"] or ""), []).append(row["date"])
    accounts = [
        {
            "source": source,
            "account_type": account_type,
            "first_date": days[0],
            "last_date": days[-1],
            "rows": len(days),
            "month_gaps": _month_gaps({d[:7] for d in days}),
            # The import log is kept per source, so both account types of one source share it.
            "last_import": last_import.get(source),
        }
        for (source, account_type), days in sorted(dates.items())
    ]
    return {"row_count": sum(a["rows"] for a in accounts), "accounts": accounts}


def search(conn: sqlite3.Connection, filters: dict[str, Any], limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
    """The first *limit* matching transactions by date; ``row_count`` counts every match."""
    rows = _matching_rows(conn, filters)
    shown = [
        {
            **{field: row[field] for field in _ROW_FIELDS},
            "concepts": {c: row[c] for c in _CONCEPT_COLUMNS if row[c]},
        }
        for row in rows[:limit]
    ]
    return {"row_count": len(rows), "shown": len(shown), "more_rows": len(rows) > len(shown), "rows": shown}


def totals(conn: sqlite3.Connection, filters: dict[str, Any], by: str) -> dict[str, Any]:
    """Signed amount sums of the matching transactions, grouped by month, category or source."""
    rows = _matching_rows(conn, filters)
    groups: dict[str, list[float]] = {}
    for row in rows:
        groups.setdefault(str(_GROUP_KEYS[by](row)), []).append(row["amount"])
    return {
        "by": by,
        "row_count": len(rows),
        "total": _money(math.fsum(row["amount"] for row in rows)),
        "groups": [
            {"key": key, "total": _money(math.fsum(amounts)), "rows": len(amounts)}
            for key, amounts in sorted(groups.items())
        ],
    }


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _coverage_lines(result: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for a in result["accounts"]:
        gaps = ", ".join(a["month_gaps"]) or "none"
        lines.append(
            f"{a['source']}  {a['account_type']}  {a['first_date']}..{a['last_date']}"
            f"  rows={a['rows']}  month gaps: {gaps}"
        )
        last = a["last_import"]
        lines.append(f"  last import: {last['time']} UTC  {last['file'] or '-'}" if last else "  last import: none")
    lines.append(f"rows: {result['row_count']}")
    return lines


def _search_lines(result: dict[str, Any]) -> list[str]:
    lines = [
        f"{r['date']}  {r['amount']:.2f}  {r['source']}  {r['account_type']}"
        f"  {r['category']}  {r['direction']}  {_one_line(r['description'])}"
        for r in result["rows"]
    ]
    if result["more_rows"]:
        lines.append(
            f"rows: {result['shown']} of {result['row_count']} (more rows: raise --limit or narrow the filters)"
        )
    else:
        lines.append(f"rows: {result['row_count']}")
    return lines


def _totals_lines(result: dict[str, Any]) -> list[str]:
    lines = [f"{g['key']}  {g['total']:.2f}  rows={g['rows']}" for g in result["groups"]]
    lines.append(f"total: {result['total']:.2f}")
    lines.append(f"rows: {result['row_count']}")
    return lines


_RENDERERS = {"coverage": _coverage_lines, "search": _search_lines, "totals": _totals_lines}


def format_output(result: dict[str, Any], as_json: bool) -> str:
    """The output of one command: compact text, or JSON for scripts."""
    if as_json:
        return json.dumps(result, ensure_ascii=False, indent=2)
    flags = dict(_FILTERS)
    applied = " ".join(f"{flags[k]}={json.dumps(v, ensure_ascii=False)}" for k, v in result["filters"].items())
    return "\n".join([f"filters: {applied or 'none'}", *_RENDERERS[result["command"]](result)])


def _iso_date(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a YYYY-MM-DD date: {value}") from None


def _amount(value: str) -> float:
    try:
        number = float(value)
    except ValueError:
        number = math.nan
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError(f"not an amount: {value}")
    return number


def _positive_int(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"not a positive whole number: {value}")
    return int(value)


def _build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="JSON output")
    common.add_argument("--db", type=Path, help="database file (default: data/expenses.db)")

    filtering = argparse.ArgumentParser(add_help=False)
    types = {"date_from": _iso_date, "date_to": _iso_date, "min_amount": _amount, "max_amount": _amount}
    helps = {
        "text": "case-insensitive, over the description and concept columns",
        "date_from": "first date, YYYY-MM-DD",
        "date_to": "last date, YYYY-MM-DD",
        "min_amount": "lowest signed amount (spending is negative)",
        "max_amount": "highest signed amount",
    }
    for name, flag in _FILTERS:
        filtering.add_argument(flag, dest=name, type=types.get(name, str), help=helps.get(name, "exact value"))

    parser = argparse.ArgumentParser(prog="python -m src.query", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("coverage", parents=[common], help="dates, row counts and month gaps per account")
    search_cmd = commands.add_parser("search", parents=[common, filtering], help="matching transactions")
    search_cmd.add_argument("--limit", type=_positive_int, default=DEFAULT_LIMIT, help="rows shown (default 50)")
    totals_cmd = commands.add_parser("totals", parents=[common, filtering], help="grouped sums")
    totals_cmd.add_argument("--by", choices=sorted(_GROUP_KEYS), required=True)
    return parser


def _run(args: argparse.Namespace, conn: sqlite3.Connection) -> dict[str, Any]:
    filters = {name: value for name, _ in _FILTERS if (value := getattr(args, name, None)) is not None}
    if args.command == "coverage":
        result = coverage(conn)
    elif args.command == "search":
        result = search(conn, filters, args.limit)
    else:
        result = totals(conn, filters, args.by)
    return {"command": args.command, "filters": filters, **result}


def main(argv: Sequence[str] | None = None) -> int:
    """Run one query command; returns the process exit code."""
    args = _build_parser().parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    path = args.db or default_db_path()
    if not path.is_file():
        print(f"no database at {path}", file=sys.stderr)
        return 2
    try:
        conn = open_database(path)
        try:
            result = _run(args, conn)
        finally:
            conn.close()
    except sqlite3.Error as exc:
        print(f"cannot read the database {path}: {exc}", file=sys.stderr)
        return 2
    print(format_output(result, args.json))
    return 0


if __name__ == "__main__":
    sys.exit(main())
