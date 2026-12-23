"""Remote-control security contract: this app's redirect, replay and ticket behaviour.

The app is a Streamlit page over a local SQLite file and bank-statement imports. It fetches no URL,
receives no webhook and mints no socket ticket, so each control is exempt below with the reason, and
``test_the_exempt_surfaces_stay_absent`` fails the day one of those surfaces appears, so an exemption
cannot outlive the fact it rests on. Contract: docs/ratchets/safety/security-ratchet.md ("Safe remote control").
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# security-contract-exempt: redirect: the app never fetches a URL that a request, a payload or a stored setting names; its only network use is the local Streamlit server
# security-contract-exempt: replay: the app exposes no webhook or signed-delivery route; Streamlit's own endpoints are the framework's and take no signed deliveries
# security-contract-exempt: ticket: the app opens no WebSocket of its own and mints no ticket; the browser session socket belongs to Streamlit

# Vendored helpers that exist for an adopter to wire in and that the app does not call.
VENDORED = {"src/safe_outbound.py", "src/webhook_replay.py", "src/schema_routes.py"}

# Modules whose import means an outbound fetch, an inbound route or a socket server.
NETWORK_MODULES = {
    "requests", "httpx", "aiohttp", "urllib3", "websockets", "websocket", "fastapi", "starlette",
    "flask", "http.client", "http.server", "urllib.request", "socket", "smtplib", "ftplib",
}


def _imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_the_exempt_surfaces_stay_absent() -> None:
    offenders: dict[str, list[str]] = {}
    for folder in ("app", "src"):
        for path in sorted((ROOT / folder).rglob("*.py")):
            relative = path.relative_to(ROOT).as_posix()
            if relative in VENDORED:
                continue
            hits = sorted(NETWORK_MODULES & _imported_modules(path))
            if hits:
                offenders[relative] = hits
    assert not offenders, (
        "a network surface appeared, so the redirect, replay or ticket control is no longer exempt: "
        f"call its check in this file and drop the exempt marker: {offenders}"
    )
