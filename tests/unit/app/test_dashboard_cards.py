"""The Dashboard's raw-HTML metric card shows its values as text, never as markup."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest


def _card_app() -> None:
    from app.dashboard import _metric_card

    _metric_card("<img src=x> & co", "<b>50%</b>", "caption")


def test_metric_card_escapes_label_and_value() -> None:
    at = AppTest.from_function(_card_app, default_timeout=30).run()

    assert not at.exception
    body = at.markdown[0].value
    assert "&lt;img src=x&gt; &amp; co" in body
    assert "&lt;b&gt;50%&lt;/b&gt;" in body
    assert "<img" not in body and "<b>" not in body
