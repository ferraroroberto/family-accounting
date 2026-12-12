# Layout

Where code goes in this repo. The root folders match the `streamlit` shape declared in `.fleet.toml`; `scripts/structure_ratchet.py` checks that on every gate run.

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
│   ├── calculator.py           # share formulas and compensation math
│   ├── classifier.py           # keyword-based transaction classifier
│   ├── config_manager.py       # load / validate / save config.json
│   ├── database.py             # SQLite schema, queries, migrations
│   ├── data_structure.py       # which SQLite files the Data structure view shows
│   ├── schema_routes.py        # vendored from project-scaffolding: read-only structure reader; re-vendor, never edit
│   ├── cb_columns.py           # the cb_* CaixaBank columns, defined once for schema, insert and parser
│   ├── ingest.py               # orchestrate parse → classify → insert
│   ├── reports.py              # monthly compensation report
│   ├── tx_state.py             # the classification state of a stored transaction: TxState and derive_tx_state
│   ├── logger.py               # shared logging setup
│   ├── write_guard.py          # runtime check that a caller-supplied write path is not under a code folder
│   └── parsers/                # one module per bank export format (caixabank, revolut)
│
├── scripts/                    # CLI entry points, the gate and the vendored ratchet
│   ├── import_bank_files.py    # run the configured imports
│   ├── classify_triage.py      # unclassified report and keyword vetting
│   ├── restore_concept_labels.py # one-off: restore the concept-9 label into stored CaixaBank rows, rehash, reclassify
│   ├── verify-before-ship.ps1  # the verification gate
│   ├── structure_ratchet.py    # vendored from project-scaffolding; re-vendor, never edit
│   ├── instruction_ratchet.py  # vendored likewise; lints CLAUDE.md / AGENTS.md against .ratchets/instruction.json
│   ├── doc_refs_ratchet.py     # vendored likewise; checks doc references against .ratchets/doc-refs.json
│   ├── dead_code_ratchet.py    # vendored likewise; flags unreferenced functions against .ratchets/dead-code.json
│   ├── static_ratchet.py       # vendored likewise; flags duplicated blocks, unused names and bug/security patterns against .ratchets/static.json
│   ├── docs_ratchet.py         # vendored likewise; flags README size and history markers in docs against .ratchets/docs.json
│   ├── comment_ratchet.py      # vendored likewise; flags issue references in comments against .ratchets/comment.json
│   ├── conventions_ratchet.py  # vendored likewise; flags the enabled convention rules (the `rules` list in .fleet.toml) against .ratchets/conventions.json
│   ├── runtime_write_ratchet.py # vendored likewise; flags write targets under a code folder against .ratchets/runtime-write.json and probes what the tests leave behind
│   ├── request_budget_ratchet.py # vendored likewise; flags polling and background-loop waste against .ratchets/request-budget.json
│   ├── glossary_ratchet.py     # vendored likewise; flags words the glossaries avoid against .ratchets/glossary.json
│   ├── personal_data_ratchet.py # vendored likewise; flags personal data in tracked files against .ratchets/personal-data.json
│   ├── security_ratchet.py     # vendored likewise; runs ruff, Semgrep and pip-audit against .ratchets/security.json (rules: security_rules.yaml)
│   └── (helper modules)        # vendored modules the ratchets import (structure_*, conventions_*, request_budget_scan, runtime_write_resolve, instruction_*) and box_lock_gate.ps1; re-vendor, never edit
│
├── assets/                     # files the app ships to the browser
│   └── data_structure_view/    # the Data structure component frame: index.html, host.js, host.css and _vendored/ (re-vendor, never edit)
│
├── tests/                      # pytest suite, one test module per src/ or app/ concern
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
.\.venv\Scripts\python.exe scripts\structure_ratchet.py
.\.venv\Scripts\python.exe scripts\instruction_ratchet.py
.\.venv\Scripts\python.exe scripts\doc_refs_ratchet.py
.\.venv\Scripts\python.exe scripts\dead_code_ratchet.py
.\.venv\Scripts\python.exe scripts\static_ratchet.py
.\.venv\Scripts\python.exe scripts\docs_ratchet.py
.\.venv\Scripts\python.exe scripts\comment_ratchet.py
.\.venv\Scripts\python.exe scripts\conventions_ratchet.py
.\.venv\Scripts\python.exe scripts\request_budget_ratchet.py
.\.venv\Scripts\python.exe scripts\runtime_write_ratchet.py
.\.venv\Scripts\python.exe scripts\glossary_ratchet.py
.\.venv\Scripts\python.exe scripts\personal_data_ratchet.py
.\.venv\Scripts\python.exe scripts\security_ratchet.py
powershell -File scripts/verify-before-ship.ps1
```
