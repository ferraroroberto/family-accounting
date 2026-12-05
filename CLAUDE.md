# Project Instructions

Canonical instructions for AI coding agents working in this repository. Claude Code reads this file directly as project memory. Other agents (Cursor, Codex, etc.) reach it via the one-line `AGENTS.md` pointer.

## Streamlit conventions
*Apply only if this project uses Streamlit.*

- `st.set_page_config(layout="wide", page_title="...")` MUST be the first Streamlit call.
- Use `width="stretch"` (and `width="content"` where appropriate) in new and modified code. **Never** introduce new `use_container_width=True` — it is deprecated. When you touch existing code that uses `use_container_width`, migrate it.
- All mutable state in `st.session_state`. No module-level globals.
- `@st.cache_data` for DataFrames/files; `@st.cache_resource` for DB clients/models.
- Every widget needs a stable, explicit `key=`.
- UI code only in the UI directory (e.g. `app/`). Data logic stays in the non-UI package (e.g. `src/`). Never import `streamlit` from non-UI code.
- User feedback via `st.error()` / `st.warning()` / `st.success()`, not `st.write()`.
- **App layout:** main file (e.g. `app.py`) handles only page config, shared state, sidebar, and tab/radio routing. Each tab/mode lives in its own file exposing a `main(...)` (or `render_*`) function. Default to `st.tabs()`; use a sidebar radio only when asked.

## This repository
Streamlit app for tracking shared household expenses between two partners and computing monthly compensation balances.
See `README.md` for setup, layout, and usage.

## Ratchets

- **Twelve vendored ratchets gate `scripts/verify-before-ship.ps1`; the script header lists every stage.** Each script is byte-for-byte from project-scaffolding: re-vendor with `/propagate-vendored <name>_ratchet`, never edit. Exit 3 means "not confirmed" and fails the gate. Every baseline except the personal data one is empty: fix a finding rather than recording it; only `--allow-additions` raises a baseline, and that shows in the diff.
- **Instruction** (`scripts/instruction_ratchet.py`): fails when a prompt-audit lint rule's hit count in `CLAUDE.md`, `AGENTS.md` or a skill rises above `.ratchets/instruction.json`, or a file passes its size cap.
- **Doc refs** (`scripts/doc_refs_ratchet.py`): fails when `README.md`, `CLAUDE.md` or a `docs/**/*.md` file names a repo path, module or relative link that does not exist and is not in `.ratchets/doc-refs.json`.
- **Dead code** (`scripts/dead_code_ratchet.py`): fails when a function, class or method that nothing refers to is not in `.ratchets/dead-code.json`.
- **Runtime write** (`scripts/runtime_write_ratchet.py`): fails when a Python file gains a write target that resolves under a code folder beyond `.ratchets/runtime-write.json`. The gate also brackets pytest with its `--snapshot` and `--probe` stages, which fail on any untracked or ignored file the tests leave under a code folder.
- **Structure** (`scripts/structure_ratchet.py`): fails when a file passes 1,000 lines, a function 100 lines or a flat directory 40 modules and is new or above its entry in `.ratchets/structure.json`, when `src` imports `app`, or when the root folders do not match `shape = "streamlit"` plus `extra_roots` in `.fleet.toml`. Split a long function into named helpers in the same module. Where code goes: [`docs/layout.md`](docs/layout.md).
- **Static** (`scripts/static_ratchet.py`): fails on a duplicated block, an unused import or variable, or a likely-bug or security pattern not in `.ratchets/static.json`. Needs Node (`npx`) and `ruff` in `.venv`.
- **Docs** (`scripts/docs_ratchet.py`): fails when the root `README.md` passes 40 KiB, or when `README.md` or a `docs/**/*.md` file carries an issue reference, a dated heading or a changelog heading not in `.ratchets/docs.json`. State the present-tense why in words instead of citing an issue.
- **Comment** (`scripts/comment_ratchet.py`): fails when a product-code file carries more `#NNN` issue references in comments than `.ratchets/comment.json` records. A comment states the present-tense why; history lives in the issue and `git log`.
- **Conventions** (`scripts/conventions_ratchet.py`): fails when a file has more hits than `.ratchets/conventions.json` records for an enabled rule. The enabled rules are the `rules` list under `[conventions_ratchet]` in `.fleet.toml`: `no-window` (a subprocess spawn without `CREATE_NO_WINDOW`), `logging-not-print` (a `print()` in `app/` or `src/`; command-line modules are exempt), `no-drive-path` (a string literal starting with a drive letter), `subprocess-timeout` (a blocking subprocess call without `timeout=`), `browser-per-iteration` (a Playwright browser or context opened inside a loop), `path-sep` (text a regex parsed out of another format joined onto a path without normalising its backslashes), and `state-literal`, `state-set-repeat` and `state-write` (code outside `src/tx_state.py` that re-derives or writes the classification state; see [`docs/tx-state.md`](docs/tx-state.md)). `launcher-tmp-ignored` fails a `.gitignore` that leaves `.launcher-tmp/` unignored. `secret-compare` and `git-wrapper` stay off because the repo has no such helper. Mark a deliberate exception with a reasoned `# <rule>-exempt: <why>` comment.
- **Request budget** (`scripts/request_budget_ratchet.py`, with its sibling reader `scripts/request_budget_scan.py`): fails when a file has more hits than `.ratchets/request-budget.json` records for a polling or background-loop rule (a fixed-rate browser poll, a poll under 2 s, a server loop that sleeps under 5 s or spawns a program each pass, a directory scan in a request handler, work on the shared default thread pool, a web app without the timing middleware). This is a Streamlit app whose only browser JavaScript is the Data structure frame, which does not poll, with no FastAPI app, so the baseline is empty and `scan-per-request` is off. Mark a deliberate exception with a reasoned `request-budget-exempt: <why>` comment, or declare a loop that must run while nobody is viewing under `[[request_budget.loops]]` in `.fleet.toml`.
- **Glossary** (`scripts/glossary_ratchet.py`): Before naming anything, read the fleet glossary (`docs/fleet-glossary.md`) and this repo's `GLOSSARY.md`. The stage fails on a new use of a word either lists under _Avoid_, beyond `.ratchets/glossary.json`.
- **Personal data** (`scripts/personal_data_ratchet.py`): fails when a tracked file gains a local user path, an email address, the owner's handle used as a value, or a word from the machine-local term list, beyond `.ratchets/personal-data.json`; that baseline records existing hits and may only shrink. `LICENSE` is excluded. A machine with no term list gets exit 3. Reports name file, line and rule only: never write a listed term into a file, commit or comment.

## Internal architecture

[`docs/architecture.mmd`](docs/architecture.mmd) is a hand-authored Mermaid diagram of this repo's own internal structure (the `app/` UI package, the `src/` business logic, the two bank parsers, `config.json`/`data/expenses.db` as data stores, `tests/`) — the per-repo counterpart to `ferraroroberto/fleet-config`'s fleet-wide `/system-map`. Update it in the same PR as any material structural change (a module added/moved/renamed, a new parser, a new table/column, a new UI tab) — same anti-staleness contract as a `.fleet.toml` `description` field. It is not auto-generated and not covered by the `pytest` suite.
