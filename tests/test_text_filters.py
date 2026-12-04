"""Free-text filters match what the user typed, never a regular expression."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def _rule_filter_app() -> None:
    import pandas as pd
    import streamlit as st

    from app.dashboard import _render_rule_filters

    rules = ["card *0573", "gym (annual)", "A+ store", "Bakery"]
    rule_df = pd.DataFrame(
        {
            "account_type": ["joint"] * len(rules),
            "category": ["other"] * len(rules),
            "rule": rules,
            "date": ["2026-01-15"] * len(rules),
        }
    )
    _, filtered, _ = _render_rule_filters(rule_df)
    st.session_state["shown_rules"] = filtered["rule"].tolist()


@pytest.mark.parametrize(
    ("keyword", "expected"),
    [
        ("*0573", ["card *0573"]),
        ("(", ["gym (annual)"]),
        ("+", ["A+ store"]),
        ("BAKERY", ["Bakery"]),
    ],
)
def test_dashboard_rule_filter_is_a_plain_substring(keyword: str, expected: list[str]) -> None:
    at = AppTest.from_function(_rule_filter_app, default_timeout=30).run()
    at.text_input(key="rule_summary_rule_filter").input(keyword).run()

    assert not at.exception, [e.message for e in at.exception]
    assert at.session_state["shown_rules"] == expected


def test_every_str_contains_states_regex_explicitly() -> None:
    """``.str.contains`` treats its pattern as a regex unless told otherwise."""
    implicit: list[str] = []
    for path in sorted([*ROOT.glob("app/**/*.py"), *ROOT.glob("src/**/*.py")]):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "contains"
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "str"
                and not any(kw.arg == "regex" for kw in node.keywords)
            ):
                implicit.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")

    assert not implicit, f"pass regex= (False for anything a user typed): {implicit}"
