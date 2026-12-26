# Layout

Where code goes in this repo. The root folders match the `streamlit` shape declared in `.fleet.toml`; `fleet_ratchets.structure_ratchet` checks that on every gate run.

```
family-accounting/
├── app/                        # Streamlit UI — the only place that imports streamlit
│   ├── streamlit_app.py        # entry point: page config, sidebar, tab routing
│   ├── dashboard.py            # Dashboard tab: charts and transaction table
│   ├── import_data.py          # Import tab: ingest bank files, reclassify
│   ├── configuration.py        # Configuration tab: keywords and transactions
│   ├── data_loader.py          # Streamlit-cached config and transaction-frame helpers
│   ├── data_structure.py       # Configuration > Data structure: hosts the viewer as a Streamlit component
│   ├── _reclass_view.py        # reclassify-result renderer shared by the Import and Configuration tabs
│   └── _tx_view.py             # transaction-view helpers shared by the Dashboard and Configuration tabs
│
├── src/                        # business logic — never imports streamlit or app
│   ├── config_manager.py       # load / validate / save config.json
│   ├── ingest.py               # orchestrate parse → classify → insert
│   ├── query.py                # read-only transaction queries, run as `python -m src.query`
│   ├── logger.py               # shared logging setup
│   ├── write_guard.py          # runtime check that a caller-supplied write path is not under a code folder
│   ├── store/                  # stored data: database, schema and row state
│   │   ├── database.py             # SQLite schema, queries, migrations
│   │   ├── cb_columns.py           # the cb_* CaixaBank columns, defined once for schema, insert and parser
│   │   ├── data_structure.py       # which SQLite files the Data structure view shows
│   │   └── tx_state.py             # the classification state of a stored transaction: TxState and derive_tx_state
│   ├── rules/                  # classification, share formulas and the monthly report
│   │   ├── calculator.py           # share formulas and compensation math
│   │   ├── classifier.py           # keyword-based transaction classifier
│   │   └── reports.py              # monthly compensation report
│   └── parsers/                # one module per bank export format (caixabank, revolut)
│
├── scripts/                    # CLI entry points, the gate and the vendored ratchet
│   ├── import_bank_files.py    # run the configured imports
│   ├── classify_triage.py      # unclassified report and keyword vetting
│   ├── restore_concept_labels.py # one-off: restore the concept-9 label into stored CaixaBank rows, rehash, reclassify
│   ├── smoke_start.py          # one scratch-data page run, the clean tree ratchet's start smoke
│   ├── verify-before-ship.ps1  # the verification gate
│   └── (helper modules)        # vendored modules the ratchets import (structure_*, conventions_*, request_budget_scan, runtime_write_resolve, instruction_*) and box_lock_gate.ps1; re-vendor, never edit
│
├── assets/                     # files the app ships to the browser
│   └── data_structure_view/    # the Data structure component frame: index.html, host.js, host.css and _vendored/ (re-vendor, never edit)
│
├── tests/                      # pytest suite, one module per concern, in tests/unit/<domain>/
└── docs/                       # durable reference: start-here, quick-reference, this file, tx-state, the fleet glossary and architecture.mmd
```

## Rules

- A new UI tab is a new `app/<tab>.py` exposing `render(...)`, routed from `app/streamlit_app.py`. A helper two tabs share goes in a neutral module next to `app/_tx_view.py`, not in either tab.
- Anything that is not rendering goes in `src/`. `src` never imports `app`; the ratchet fails on it.
- A new bank format is one module in `src/parsers/`.
- A new command-line entry point goes in `scripts/` and imports from `src/` only.
- Data files (`config.json`, `data/expenses.db`) are gitignored and never appear in the tree.

## Exceptions

None declared: `extra_roots` in `.fleet.toml` is empty because every tracked root folder is in the `streamlit` preset.

## Baselined offenders

None: `.ratchets/structure.json` is empty, so every file, function and directory is inside the limits. A UI tab stays under the function limit by keeping `render` a thin orchestrator over named `_render_*` helpers in the same module.

## Verify

```powershell
.\.venv\Scripts\python.exe -m fleet_ratchets.structure_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.instruction_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.doc_refs_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.dead_code_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.static_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.docs_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.comment_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.conventions_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.request_budget_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.runtime_write_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.glossary_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.personal_data_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.security_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.port_host_ratchet
.\.venv\Scripts\python.exe -m fleet_ratchets.clean_tree_ratchet
powershell -File scripts/verify-before-ship.ps1
```
