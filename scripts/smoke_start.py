"""Disposable start of the app for the clean tree ratchet (``[clean_tree_ratchet]``).

Runs the Streamlit page once through ``AppTest`` against a scratch folder that holds a
copy of ``config.example.json`` and an empty database, so the run never reads or writes
this machine's ``config.json`` or ``data/expenses.db``. Exits 1 on a page exception, an
``st.error`` or a page that rendered nothing.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

from src import config_manager  # noqa: E402
from src.logger import get_logger  # noqa: E402
from src.store import database  # noqa: E402
from src.write_guard import outside_code_folders  # noqa: E402

log = get_logger("smoke_start")


def run_page(data_dir: Path) -> list[str]:
    """Run the app page on scratch files under ``data_dir``; return what went wrong."""
    config_path = outside_code_folders(data_dir / "config.json")
    db_path = outside_code_folders(data_dir / "expenses.db")
    shutil.copyfile(ROOT / "config.example.json", config_path)
    # Replaced before the page imports the app modules, which bind these names on import.
    config_manager.default_config_path = lambda: config_path
    database.default_db_path = lambda: db_path
    # An existing database takes the page through the schema, sidebar and query code.
    conn = database.connect(db_path)
    database.init_db(conn)
    conn.close()

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60).run()
    problems = [e.message for e in at.exception] + [e.value for e in at.error]
    if not at.tabs:
        problems.append("the page rendered no tabs")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="empty scratch folder")
    problems = run_page(parser.parse_args().data_dir)
    for problem in problems:
        log.error("❌ %s", problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
