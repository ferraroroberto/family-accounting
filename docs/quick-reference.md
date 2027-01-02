# Quick reference: how Family Expense Tracker works

A local Streamlit app that two partners use to track shared household expenses: it reads bank export files, classifies each transaction into a category, stores it in SQLite and computes what one partner owes the other each month. Installing it: [start-here.md](start-here.md).

## Processes

| Process | Started by | Does |
|---|---|---|
| Streamlit server | `launch_app.bat`, or `streamlit run` (see [step 7](start-here.md#7-start-the-app)) | serves the web app; reads and writes the database and `config.json` |
| `scripts.import_bank_files` | you, from a terminal | imports the configured exports, then exits |
| `scripts.classify_triage` | you, from a terminal | reports unclassified rows and the compensation table, then exits |
| `scripts.restore_concept_labels` | you, from a terminal | rewrites description and hash of stored CaixaBank rows missing their concept-9 label (dry run unless `--apply`), then exits |

There is no tray app, scheduled job or background worker. The server stops with Ctrl+C in its terminal, or by closing that window.

## Ports

| Port | Serves | Notes |
|---|---|---|
| 8501 | the web app, over plain HTTP | Streamlit's default; the repo sets none. When it is taken, the server picks another and prints it |

The server listens on every network interface and the app has no sign-in, so any device that can reach this computer on that port can read and change the data. Adding `--server.address=localhost` to the `streamlit run` command limits it to this computer. `http://localhost:8501/_stcore/health` answers `ok` while the server is up.

## Where state lives

All paths are relative to the repo root. The first three are gitignored, so updating the code leaves them alone; back them up yourself.

| State | Location |
|---|---|
| Settings, household values, keywords | `config.json` |
| Transactions and import log | `data/expenses.db`, created by the first import |
| Bank exports | the `bank_imports.base_directory` folder in `config.json`, `tmp/input` in the example; it may be an absolute path outside the repo |
| Theme | `app/.streamlit/config.toml` (tracked) |
| Logs | the server's terminal only; no log file |

The app has no `.env` file and holds no secrets or bank credentials.

## Restart matrix

"Restart" means Ctrl+C in the server's terminal, then [step 7](start-here.md#7-start-the-app) again.

| You changed | Do |
|---|---|
| Python under `app/` or `src/` | restart |
| `requirements.txt` | stop, install the packages ([step 4](start-here.md#4-install-the-packages)), start |
| `config.json` in an editor | restart, because the running app caches it |
| Keywords on the **Configuration** tab | nothing; saving applies them and reclassifies |
| `app/.streamlit/config.toml` | restart |
| `assets/data_structure_view/static/` | nothing to restart; hard-reload the page (Ctrl+F5) |
| The database, through a command-line script | nothing to restart; reload the page |
| Python under `scripts/` | nothing; the next run uses it |

To update: `git pull`, install the packages if `requirements.txt` changed, then restart. The app reports no build version, so a server started before the pull may still run the old code.

## Go deeper

- [Configuration Schema](../README.md#configuration-schema): every section of `config.json`.
- [Application Tabs](../README.md#application-tabs): what each tab does.
- [Data Model](../README.md#data-model): the two database tables.
- [Compensation Logic](../README.md#compensation-logic): how the monthly balance is computed.
- [tx-state.md](tx-state.md): the classification state of a stored transaction.
- [layout.md](layout.md): where code goes.
- [architecture.mmd](architecture.mmd): the internal structure as a diagram.
