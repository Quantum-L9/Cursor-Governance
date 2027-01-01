"""Audit criteria for Quantum-L9/Cursor-Governance#2500 at 41fc6738 (lane REPO-DROP).

The lane spec: "Afterwards the campaign tools write nothing more to that repository", and a
State restore does not bring it back.

F2500-1: the refusal in ``cto_claims.py`` reads a file of the workspace the removal ran in. A
restored successor (every replaced cloud container) and any other directory do not have it, so
``cto_claims.py --repo <removed>`` opens the issue and writes there again.
F2500-2: a repository listed under two spellings is reported removed and is still written to.

A repository that was never listed stays open to a claim, as before (the last test).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "_cto_repo_drop_fixtures_audit", Path(__file__).with_name("test_cto_repo_drop.py")
)
assert _SPEC and _SPEC.loader
_drop = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _drop
_SPEC.loader.exec_module(_drop)

ws, gh, built = _drop.ws, _drop.gh, _drop.built
rest, campaign, state = _drop.rest, _drop.campaign, _drop.state
KEEP, DROP, OWNER = _drop.KEEP, _drop.DROP, _drop.OWNER

WRITERS = {
    "register": ("--lane", "L9", "--paths", "ops/z.py"),
    "notice": ("--kind", "base-change", "--paths", "ops/**", "--text", "t"),
    "label": ("--pr", "3"),
}


@pytest.mark.parametrize("command", sorted(WRITERS))
@pytest.mark.parametrize("where", ["restored successor", "another directory"])
def test_f2500_1_no_claims_command_writes_to_a_removed_repository_from_elsewhere(
    campaign: Path,
    rest: Any,
    state: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    where: str,
    command: str,
) -> None:
    assert _drop._ask(campaign, "D2") == 0  # State holds the campaign
    assert _drop._remove(campaign) == 0
    before = _drop._writes(rest, DROP)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    if where == "restored successor":
        assert _drop._cli(elsewhere, "state-restore", "--campaign", "c1") == 0
        assert _drop._repos(elsewhere) == [KEEP]
    code = _drop._claims_cli(rest, command, DROP, *WRITERS[command])
    assert _drop._writes(rest, DROP) == before
    assert code == 2


def test_f2500_2_a_repository_listed_in_two_spellings_is_removed_whole(
    ws: Path, rest: Any, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _drop._as(monkeypatch, OWNER)
    monkeypatch.delenv(_drop.backend.SWITCH_ENV, raising=False)
    monkeypatch.chdir(ws)
    spellings = ("--repo", KEEP, "--repo", DROP, "--repo", DROP.title())
    assert _drop._cli(ws, "init", "--campaign", "c1", "--cto-session", OWNER, *spellings) == 0
    assert _drop._remove(ws) == 0
    assert [repo for repo in _drop._repos(ws) if repo.casefold() == DROP] == []


def test_a_repository_that_was_never_listed_stays_open_to_a_claim(
    campaign: Path, rest: Any, state: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _drop._ask(campaign, "D2") == 0
    assert _drop._remove(campaign) == 0
    successor = tmp_path / "successor"
    successor.mkdir()
    monkeypatch.chdir(successor)
    assert _drop._cli(successor, "state-restore", "--campaign", "c1") == 0
    assert _drop._register(rest, "o/outside") == 0
