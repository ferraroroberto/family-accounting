"""Configuration > Data structure, opened in a real browser against the real app.

The app runs on a temporary database and the example config, over loopback. The
viewer's own behaviour is proven in project-scaffolding; this proves the wiring:
the section, the list, the diagram, Copy Mermaid and Try again, and that opening
it adds no file beside the database and shows no row of it.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
from playwright.sync_api import Browser, FrameLocator, Page, expect, sync_playwright

from src.store.database import connect, init_db

ROOT = Path(__file__).resolve().parents[1]
ROW_MARKER = "zz-row-marker-never-shown"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# The real app, pointed at a database and a config of the test's own.
HARNESS = """
import os
from pathlib import Path

import src.config_manager as config_manager
import src.store.database as database

database.default_db_path = lambda: Path(os.environ["APP_TEST_DB"])
config_manager.default_config_path = lambda: Path(os.environ["APP_TEST_CONFIG"])

from app.streamlit_app import main

main()
"""

# A plain-http page: the clipboard API refuses, so the copy goes through a selected
# textarea. Recorded on the copy event, which says what was actually taken.
NO_CLIPBOARD_API = """() => {
  navigator.clipboard.writeText = () => Promise.reject(new Error('not a secure context'));
  document.addEventListener('copy', () => { window.__copied = document.activeElement.value || ''; });
}"""


def _make_database(path: Path) -> None:
    with closing(connect(path)) as conn:
        init_db(conn)
        conn.execute(
            "INSERT INTO import_log (source, filename) VALUES (?, ?)", (ROW_MARKER, ROW_MARKER)
        )
        conn.commit()


def _free_port() -> int:
    with closing(socket.socket()) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_until_serving(url: str, process: subprocess.Popen, log: Path) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and process.poll() is None:
        try:
            with urllib.request.urlopen(url + "/_stcore/health", timeout=2):
                return
        except OSError:
            time.sleep(0.2)
    pytest.fail(f"the app did not start:\n{log.read_text(encoding='utf-8', errors='replace')}")


def _serve(folder: Path, database: Path) -> Iterator[str]:
    harness = folder / "harness.py"
    harness.write_text(HARNESS, encoding="utf-8")
    log = folder / "streamlit.log"
    port = _free_port()
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT),
        "APP_TEST_DB": str(database),
        "APP_TEST_CONFIG": str(ROOT / "config.example.json"),
    }
    command = [
        sys.executable, "-m", "streamlit", "run", str(harness),
        "--server.headless=true", "--server.address=127.0.0.1", f"--server.port={port}",
        "--server.fileWatcherType=none", "--browser.gatherUsageStats=false",
    ]
    with log.open("wb") as output:
        process = subprocess.Popen(
            command, cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT, creationflags=_NO_WINDOW
        )
        try:
            url = f"http://127.0.0.1:{port}"
            _wait_until_serving(url, process, log)
            yield url
        finally:
            process.terminate()
            process.wait(timeout=30)


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    yield context.new_page()
    context.close()


def _open_section(page: Page, url: str) -> FrameLocator:
    page.goto(url)
    page.get_by_role("tab", name="Configuration").click()
    page.get_by_role("tab", name="Data structure").click()
    return page.frame_locator('iframe[title="app.data_structure.data_structure"]')


def _frame_height(page: Page) -> float:
    return page.locator('iframe[title="app.data_structure.data_structure"]').bounding_box()["height"]


def test_section_shows_tables_as_list_and_diagram_and_copies_mermaid(page: Page, tmp_path: Path) -> None:
    data = tmp_path / "data"
    _make_database(data / "expenses.db")
    before = sorted(entry.name for entry in data.iterdir())

    for url in _serve(tmp_path, data / "expenses.db"):
        frame = _open_section(page, url)
        row = frame.locator(".data-structure-row")
        expect(row).to_have_count(1, timeout=30_000)
        expect(row).to_contain_text("Expenses")
        expect(row).to_contain_text("2 tables")
        closed = _frame_height(page)

        row.click()
        sheet = frame.locator(".data-structure-sheet")
        expect(sheet.locator('.schema-row[data-table="transactions"]')).to_be_visible()
        expect(sheet.locator('.schema-row[data-table="import_log"]')).to_be_visible()
        # The frame grew with the sheet, so the sheet is not cut to the row's height.
        expect(sheet.locator(".schema-done")).to_be_in_viewport()
        assert _frame_height(page) > closed

        frame.locator("body").evaluate(NO_CLIPBOARD_API)
        sheet.locator(".schema-copy").click()
        expect(sheet.locator(".schema-status")).to_have_text("Mermaid copied")
        copied = frame.locator("body").evaluate("() => window.__copied")
        assert copied.startswith("erDiagram")
        assert "import_log" in copied and "transactions" in copied

        sheet.locator('[data-view="diagram"]').click()
        expect(sheet.locator(".schema-box")).to_have_count(2)
        sheet.locator('.schema-box[data-table="transactions"]').click()
        expect(sheet.locator(".schema-title")).to_have_text("transactions")
        expect(sheet.locator(".schema-column").first).to_be_visible()
        assert ROW_MARKER not in frame.locator("body").inner_html()

        sheet.locator(".schema-done").click()
        expect(sheet).to_be_hidden()

    assert sorted(entry.name for entry in data.iterdir()) == before


def test_missing_database_reads_unknown_until_try_again(page: Page, tmp_path: Path) -> None:
    database = tmp_path / "data" / "expenses.db"

    for url in _serve(tmp_path, database):
        frame = _open_section(page, url)
        row = frame.locator(".data-structure-row")
        expect(row).to_contain_text("Unknown", timeout=30_000)
        row.click()
        sheet = frame.locator(".data-structure-sheet")
        expect(sheet).to_contain_text("does not exist yet, or was moved")
        assert not database.exists()

        _make_database(database)
        sheet.locator(".schema-retry").click()
        expect(sheet.locator('.schema-row[data-table="transactions"]')).to_be_visible()
