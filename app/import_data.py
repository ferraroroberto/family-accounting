"""Import data tab."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app._reclass_view import render_reclass_summary
from app.data_loader import clear_data_caches, get_config
from src.config_manager import default_config_path, load_config, resolve_source_file
from src.ingest import import_all_configured, load_and_parse_source, reclassify_database
from src.logger import get_logger

log = get_logger(__name__)

_NO_MATCH_HINT = (
    "Download the export into the source folder, or fix the pattern in `config.json`."
)


def _show_import_summary(res: dict) -> None:
    st.write(
        f"Inserted **{res['added']}** rows · skipped **{res['skipped']}** duplicates "
        f"(parsed from files, before dedup)."
    )
    if res.get("categories_total"):
        st.caption("Classified category counts (all parsed rows)")
        st.dataframe(
            pd.DataFrame(
                [
                    {"category": k, "rows": v}
                    for k, v in res["categories_total"].items()
                ]
            ),
            width="stretch",
            hide_index=True,
        )
    if res.get("directions_total"):
        st.caption("Direction (expense vs contribution)")
        st.write(res["directions_total"])
    rows = []
    for d in res.get("sources", []):
        row = {
            "source": d["source_id"],
            "file": d.get("file", ""),
            "added": d["added"],
            "skipped": d["skipped"],
            "parsed": d["parsed"],
        }
        if d.get("categories"):
            row["categories"] = ", ".join(f"{k}:{v}" for k, v in d["categories"].items())
        rows.append(row)
    if rows:
        st.caption("Per source")
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def _render_preview(cfg: dict, sources: list[dict]) -> None:
    st.subheader("Preview (local file)")
    which = st.selectbox("Source", options=[s["id"] for s in sources], key="prev_src")
    spec = next(x for x in sources if x["id"] == which)
    try:
        p = resolve_source_file(cfg, spec["file"])
    except FileNotFoundError:
        log.warning("No file for source %s", spec["id"], exc_info=True)
        st.warning(f"`{spec['file']}` — no match. {_NO_MATCH_HINT}")
        return
    st.caption(f"Would parse `{p.name}`")
    if p.is_file() and st.button("Preview", key="btn_preview"):
        with st.spinner("Parsing…"):
            rows = load_and_parse_source(cfg, spec)
        st.write(f"{len(rows)} rows (classified in memory).")
        st.dataframe(
            [
                {
                    "date": r["date"],
                    "amount": r["amount"],
                    "category": r["category"],
                    "description": r["description"][:80],
                }
                for r in rows[:50]
            ],
            width="stretch",
        )


def render() -> None:
    st.header("Import data")

    cfg_path = default_config_path()
    if not cfg_path.is_file():
        st.error("Missing `config.json` in the project root.")
        return

    cfg = get_config()
    bi = cfg.get("bank_imports") or {}
    sources = bi.get("sources") or []
    if not sources:
        st.warning("No `bank_imports.sources` in configuration.")
        return

    st.subheader("Configured sources")
    base = (cfg.get("bank_imports") or {}).get("base_directory")
    if base:
        st.caption(f"Reading from `{base}`")
    for s in sources:
        try:
            p = resolve_source_file(cfg, s["file"])
        except FileNotFoundError:
            log.warning("No file for source %s", s["id"], exc_info=True)
            st.warning(f"**{s['id']}** → `{s['file']}` — no match")
            st.caption(_NO_MATCH_HINT)
            continue
        if p.is_file():
            st.write(f"- **{s['id']}** → `{p.name}`")
        else:
            st.warning(f"**{s['id']}** → `{s['file']}` — file not found")

    st.subheader("Import from configuration")
    if st.button("Import all files", type="primary", key="btn_import_all"):
        with st.spinner("Importing…"):
            try:
                res = import_all_configured(cfg=load_config(cfg_path))
            except FileNotFoundError:
                log.exception("Import failed: a source file is missing")
                st.error(f"Import failed: a configured source has no file. {_NO_MATCH_HINT}")
                return
            except Exception:
                log.exception("Import failed")
                st.error("Import failed. The cause is in the app's console log.")
                return
        clear_data_caches()
        st.session_state.last_import_summary = res
        st.success(
            f"Inserted: **{res['added']}** · Skipped (duplicate): **{res['skipped']}**"
        )
        st.toast("Import finished", icon="✅")
        st.rerun()

    if st.session_state.get("last_import_summary"):
        st.subheader("Last import summary")
        _show_import_summary(st.session_state.last_import_summary)

    st.subheader("Reclassify")
    st.caption("Apply `config.json` rules to rows without a manual override.")
    if st.button("Reclassify all", key="btn_reclass"):
        cfg_for_reclass = load_config(cfg_path)
        res = reclassify_database(cfg_for_reclass)
        clear_data_caches()
        st.session_state.last_reclass_summary = res
        st.success(
            f"Touched **{res['rows_touched']}** rows · "
            f"**{res['rows_changed']}** category/direction changes."
        )
        st.toast("Reclassification done", icon="✅")
        st.rerun()

    if st.session_state.get("last_reclass_summary"):
        st.subheader("Last reclassify summary")
        render_reclass_summary(st.session_state.last_reclass_summary)

    _render_preview(cfg, sources)
