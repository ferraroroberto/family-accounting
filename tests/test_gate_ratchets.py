"""Pins that every adopted scaffold ratchet is enabled and run by the ship gate."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# The ratchets this repo runs as gate stages beyond the structure ratchet's own tests.
RATCHETS = ["static_ratchet", "docs_ratchet", "comment_ratchet", "conventions_ratchet"]


@pytest.fixture(scope="module")
def fleet() -> dict:
    return tomllib.loads((ROOT / ".fleet.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", RATCHETS)
def test_ratchet_is_enabled(fleet: dict, name: str) -> None:
    table = fleet[name]
    assert table["enabled"] is True
    assert (ROOT / table["baseline"]).is_file()


def _gate_ratchets() -> list[str]:
    """Every ratchet module the ship gate runs as a stage, read from the gate itself."""
    gate = (ROOT / "scripts" / "verify-before-ship.ps1").read_text(encoding="utf-8")
    return sorted(set(re.findall(r"-m fleet_ratchets\.(\w+_ratchet)\b", gate)))


@pytest.mark.parametrize("name", _gate_ratchets())
def test_docs_name_every_gate_ratchet(name: str) -> None:
    # A ship that fails on a ratchet the docs never mention is undiagnosable, so the
    # agent rubric must point at the rule page of every stage the gate runs.
    stem = name.removesuffix('_ratchet').replace('_', '-')
    page = next((ROOT / "docs" / "ratchets").glob(f"*/{stem}-ratchet.md")).relative_to(ROOT).as_posix()
    assert page in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")

def test_claude_md_names_every_enabled_convention_rule(fleet: dict) -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    missing = [rule for rule in fleet["conventions_ratchet"]["rules"] if f"`{rule}`" not in text]
    assert not missing, f"CLAUDE.md does not name enabled conventions rules: {missing}"


@pytest.mark.parametrize("name", RATCHETS)
def test_gate_runs_ratchet_and_fails_on_any_nonzero_exit(name: str) -> None:
    gate = (ROOT / "scripts" / "verify-before-ship.ps1").read_text(encoding="utf-8")
    assert f"-m fleet_ratchets.{name} " in gate
    # Invoke-Stage fails the gate on every non-zero exit, so exit 3 (not confirmed) cannot pass.
    assert "$LASTEXITCODE -ne 0" in gate


# A baseline named in prose: a file under .ratchets/, or a root-level *-baseline.json.
_BASELINE_NAME = re.compile(r"\.ratchets/[\w-]+\.json|\.[\w-]+-baseline\.json")


def test_prose_names_only_baselines_that_exist() -> None:
    # The doc refs ratchet does not read these dotfile names, so a moved baseline
    # would otherwise leave the prose pointing at nothing.
    dangling = [
        f"{path.relative_to(ROOT).as_posix()}:{number} {name}"
        for path in [
            *(ROOT / name for name in ("README.md", "CLAUDE.md", ".fleet.toml")),
            *sorted(ROOT.glob("docs/**/*.md")),
        ]
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        for name in _BASELINE_NAME.findall(line)
        if not (ROOT / name).is_file()
    ]
    assert not dangling, "baseline files named but absent:\n" + "\n".join(dangling)
