"""Auditor criteria for ``repo remove`` (PR #2500): what a person and a report are told.

AUD-DROP-1: with State out of reach and no ledger here, six writing commands go on. The accepted
limit needs a clear warning, but the warning says "Stopped; nothing was written" while the
command writes to the repository.
AUD-DROP-2: the removal is an entry in the decision ledger. Taking a repository off a second time
is counted as asking the operator the same question again.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _load(path: Path, alias: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(alias, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


_drop = _load(Path(__file__).with_name("test_cto_repo_drop.py"), "_cto_repo_drop_fixtures_reads")
_metrics = _load(
    _drop.REPO_ROOT / "ops" / "scripts" / "cto_operating_metrics.py", "_cto_operating_metrics_reads"
)

ws, gh, built = _drop.ws, _drop.gh, _drop.built
rest, campaign, state = _drop.rest, _drop.campaign, _drop.state

CALLS = {
    "label": ("--pr", "3"),
    "notice": ("--kind", "base-change", "--paths", "ops/**", "--text", "t"),
}


@pytest.mark.parametrize("command", sorted(CALLS))
def test_aud_drop_1_the_warning_does_not_deny_the_write_that_follows(
    campaign: Path,
    rest: Any,
    state: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
    command: str,
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(_drop.cto_claims, "STATE_PORT_FACTORY", _drop._down)
    before = len(_drop._writes(rest, _drop.KEEP))
    capsys.readouterr()
    assert _drop._claims_cli(rest, command, _drop.KEEP, *CALLS[command]) == 0
    assert len(_drop._writes(rest, _drop.KEEP)) > before, "the command went on and wrote"
    warning = capsys.readouterr().err
    assert "UNKNOWN" in warning and "c1" in warning
    assert "Stopped" not in warning and "nothing was written" not in warning, warning


def test_aud_drop_2_a_second_removal_is_no_repeated_question_to_the_operator(
    campaign: Path, rest: Any
) -> None:
    add = ("repo", "add", "--repo", _drop.DROP, "--reason", "the operator asked for it")
    assert _drop._remove(campaign) == 0
    assert _drop._cli(campaign, *add) == 0
    assert _drop._remove(campaign) == 0
    report = _metrics.compute(campaign / ".l9" / "cto-mode")
    assert report["repeated_authorization_requests"]["items"] == []
