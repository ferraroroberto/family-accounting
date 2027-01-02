"""Configuration > Data structure: the vendored viewer, hosted as a Streamlit component.

The viewer is plain browser JavaScript, so it runs in a component frame served
from ``assets/data_structure_view/static/``. The structure is read on each script run and handed
to the frame as an argument: no route and no poll.
"""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from src.config_manager import project_root
from src.store.data_structure import schema_payload

_FRONTEND = project_root() / "assets" / "data_structure_view" / "static"
_KEY = "data_structure_view"

_viewer = components.declare_component("data_structure", path=str(_FRONTEND))


def render() -> None:
    st.caption(
        "How this app's database is built: its tables, columns and links. "
        "Read-only, and no row of data is shown."
    )
    # The frame's value numbers its "Try again" asks; echoing it back tells the
    # frame that this payload was read after the ask.
    _viewer(databases=schema_payload(), answered=st.session_state.get(_KEY, 0), key=_KEY, default=0)
