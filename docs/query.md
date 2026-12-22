# Querying the stored transactions

`python -m src.query` searches the transactions in `data/expenses.db` from the command line, so a script or an agent can answer a question without the Streamlit app or a new bank export. Run it from the repo root with the project's Python:

```powershell
.\.venv\Scripts\python.exe -m src.query coverage
.\.venv\Scripts\python.exe -m src.query search --text grocer --from 2024-03-01 --to 2024-03-31
.\.venv\Scripts\python.exe -m src.query totals --by month --category food --json
```

The database is opened read-only (`file:...?mode=ro`): the tool never writes, migrates or reclassifies, and a missing file is reported instead of created.

## Commands

| Command | Output |
|---------|--------|
| `coverage` | For each `source` and `account_type`: first and last transaction date, row count, month gaps inside that range, and the last import time (UTC) and file. The import log is kept per source. |
| `search` | Matching transactions sorted by date, oldest first. `--limit` (default 50) cuts the list, and the output then says how many rows matched. |
| `totals` | Sums of the matching transactions, grouped by `--by month`, `category` or `source`. |

## Filters

`search` and `totals` take the same filters, combined with AND:

| Flag | Matches |
|------|---------|
| `--text` | A substring of the description or a concept column, ignoring case. |
| `--from`, `--to` | Transaction date (`YYYY-MM-DD`), both ends included. |
| `--min`, `--max` | Signed amount, both ends included. Spending is negative, so "spent 100 or more" is `--max -100`. |
| `--category`, `--source`, `--account-type`, `--direction` | The stored value, exactly. |

## Output

Compact text by default; `--json` for scripts. Both state the filters applied and the row count, and the same query on the same database gives the same bytes. JSON rows also carry the balance, value date, partner and concept columns. Totals are signed sums over every matching row, so filter by `--account-type` or `--direction` when joint and personal accounts, or contributions and spending, should not be added together.

`--db <file>` reads another database file. The exit code is 2 when the database is missing or unreadable, or an argument is invalid.
