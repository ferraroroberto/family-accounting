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

## Gate ratchets

Each is a stage of `scripts/verify-before-ship.ps1` (its header lists every stage) running a vendored script, configured in its `.fleet.toml` table; the rule, its exit codes and how to fix a hit are in `docs/<name>-ratchet.md`. Every baseline except the personal data one is empty: fix a finding rather than recording it.

- `[static_ratchet]` (`fleet_ratchets.static_ratchet`): `docs/ratchets/code/static-ratchet.md`. Needs Node (`npx`) and `ruff` in `.venv`.
- `[comment_ratchet]` (`fleet_ratchets.comment_ratchet`): `docs/ratchets/code/comment-ratchet.md`.
- `[docs_ratchet]` (`fleet_ratchets.docs_ratchet`): `docs/ratchets/writing/docs-ratchet.md`.
- `[structure_ratchet]` (`fleet_ratchets.structure_ratchet`): `docs/ratchets/code/structure-ratchet.md`. Shape `streamlit`; split a long function into named helpers in the same module. Where code goes: `docs/layout.md`.
- `[instruction_ratchet]` (`fleet_ratchets.instruction_ratchet`): `docs/ratchets/writing/instruction-ratchet.md`.
- `[doc_refs_ratchet]` (`fleet_ratchets.doc_refs_ratchet`): `docs/ratchets/writing/doc-refs-ratchet.md`.
- `[dead_code_ratchet]` (`fleet_ratchets.dead_code_ratchet`): `docs/ratchets/code/dead-code-ratchet.md`.
- `[conventions_ratchet]` (`fleet_ratchets.conventions_ratchet`): `docs/ratchets/code/conventions-ratchet.md`. Enabled rules: `no-window`, `logging-not-print`, `no-drive-path`, `subprocess-timeout`, `browser-per-iteration`, `state-literal`, `state-set-repeat`, `state-write`, `path-sep`, `launcher-tmp-ignored`. The state rules keep the classification state derived and written only in `src/store/tx_state.py` (`docs/tx-state.md`); command-line modules are exempt from `logging-not-print`; `secret-compare` and `git-wrapper` stay off because the repo has no such helper.
- `[runtime_write_ratchet]` (`fleet_ratchets.runtime_write_ratchet`): `docs/ratchets/safety/runtime-write-ratchet.md`. The gate brackets pytest with its `--snapshot` and `--probe` stages.
- `[design_lint_ratchet]` (`fleet_ratchets.design_lint_ratchet`): `docs/ratchets/web/design-lint-ratchet.md`. Streamlit profile over `app/`: no new hard-coded colour or font beside the theme.
- `[request_budget_ratchet]` (`fleet_ratchets.request_budget_ratchet`): `docs/ratchets/web/request-budget-ratchet.md`. A Streamlit app whose only browser JavaScript is the Data structure frame, which does not poll: the baseline is empty and `scan-per-request` is off.
- `[personal_data_ratchet]` (`fleet_ratchets.personal_data_ratchet`): `docs/ratchets/safety/personal-data-ratchet.md`. The baseline records existing hits and may only shrink; `LICENSE` is excluded.
- `[glossary_ratchet]` (`fleet_ratchets.glossary_ratchet`): `docs/ratchets/writing/glossary-ratchet.md`.
- `[port_host_ratchet]` (`fleet_ratchets.port_host_ratchet`): `docs/ratchets/machine/port-host-ratchet.md`.
- `[clean_tree_ratchet]` (`fleet_ratchets.clean_tree_ratchet`): `docs/ratchets/machine/clean-tree-ratchet.md`. Its start smoke is `scripts/smoke_start.py`, on scratch config and database.
- `[security_ratchet]` (`fleet_ratchets.security_ratchet`): `docs/ratchets/safety/security-ratchet.md`. semgrep, pip-audit and gitleaks are isolated tools on `PATH`.
## Internal architecture

[`docs/architecture.mmd`](docs/architecture.mmd) is a hand-authored Mermaid diagram of this repo's own internal structure (the `app/` UI package, the `src/` business logic, the two bank parsers, `config.json`/`data/expenses.db` as data stores, `tests/`) — the per-repo counterpart to `ferraroroberto/fleet-config`'s fleet-wide `/system-map`. Update it in the same PR as any material structural change (a module added/moved/renamed, a new parser, a new table/column, a new UI tab) — same anti-staleness contract as a `.fleet.toml` `description` field. It is not auto-generated and not covered by the `pytest` suite.

## UX surface

The static web pages beside the Streamlit app; the design lint judges them.

- design spec applies: yes
- paths:
  - assets/data_structure_view/static/**/*.{html,css,js}
- key views:
  - data-structure frame
