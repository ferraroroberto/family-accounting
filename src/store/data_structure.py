"""Which of this app's SQLite files the Data structure view shows, and their structure.

The reading is the vendored ``src/schema_routes.py``'s: read-only, structure only,
never a row. This app has no HTTP routes of its own, so the view takes the payload
from here instead of from ``schema_router``.
"""

from __future__ import annotations

from typing import Any

from src.schema_routes import SchemaDatabase, database_payload
from src.store.database import default_db_path


def schema_databases() -> list[SchemaDatabase]:
    """The databases this app keeps, each resolved exactly as its writer resolves it."""
    return [SchemaDatabase("expenses", "Expenses", default_db_path())]


def schema_payload() -> list[dict[str, Any]]:
    """Each database's tables and links, or ``unknown`` and why."""
    return [database_payload(database) for database in schema_databases()]
