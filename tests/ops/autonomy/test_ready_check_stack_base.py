"""A PR whose base is not the default branch is never ready on its own (AUD-FRICTION F6).

CTO ANSWER (F6): a stack base, or a PR stacked on an unmerged PR, has no ruleset and no
required checks. ``ready-check`` reports it NOT READY with STACKED_ON_UNMERGED_BASE, and
the verdict records ``required CI: none declared (stack base)``. It becomes eligible once
its base has merged and it has merged the default branch in, with required CI green on
the default branch's ruleset. Spec: docs/campaigns/ci-core-analyze-01/lanes/AUD-FRICTION.md.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import merge_policy  # noqa: E402

HEAD = "a" * 40


class _Met:
    findings: list[Any] = []
    met = True
    verdict_comment = 99


def _stub_met(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(merge_policy, "evaluate", lambda *_a, **_k: _Met())


def _green(_repo: str, _head: str) -> list[dict[str, str]]:
    return [{"name": "Analyze", "kind": "check", "result": "success"}]


def _pull(base: str, default: str = "main"):  # type: ignore[no-untyped-def]
    return lambda _repo, _pr: {
        "state": "open",
        "head": HEAD,
        "mergeable_state": "clean",
        "base": base,
        "default_branch": default,
    }


def test_a_pr_stacked_on_an_unmerged_branch_is_not_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_met(monkeypatch)
    verdict = cto_campaign.ready_check(
        "o/r",
        7,
        fetch=_pull("agent/claude-code/PARENT"),
        verdict_client=object(),
        checks_client=object(),
        all_checks=_green,
    )
    assert verdict["ready"] is False
    stacked = [f for f in verdict["findings"] if f.startswith("STACKED_ON_UNMERGED_BASE")]
    assert stacked, verdict["findings"]
    assert "agent/claude-code/PARENT" in stacked[0]
    assert "required CI: none declared (stack base)" in stacked[0]
    assert "main" in stacked[0]


def test_a_pr_on_the_default_branch_is_unaffected(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_met(monkeypatch)
    verdict = cto_campaign.ready_check(
        "o/r",
        7,
        fetch=_pull("main"),
        verdict_client=object(),
        checks_client=object(),
        all_checks=_green,
    )
    assert verdict["ready"] is True, verdict["findings"]


def test_fetch_pull_reads_the_base_and_the_default_branch(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "state": "open",
        "head": {"sha": HEAD},
        "base": {"ref": "agent/claude-code/PARENT", "repo": {"default_branch": "main"}},
        "mergeable_state": "clean",
    }
    monkeypatch.setattr(cto_campaign, "_gh_api", lambda _path: payload)
    pull = cto_campaign.fetch_pull("o/r", 7)
    assert pull["base"] == "agent/claude-code/PARENT"
    assert pull["default_branch"] == "main"


def test_an_unreadable_base_is_not_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    """fetch_pull reports a base it cannot read as empty; ready-check refuses it (fail closed)."""
    payload = {"state": "open", "head": {"sha": HEAD}, "mergeable_state": "clean"}
    monkeypatch.setattr(cto_campaign, "_gh_api", lambda _path: payload)
    _stub_met(monkeypatch)
    verdict = cto_campaign.ready_check(
        "o/r", 7, verdict_client=object(), checks_client=object(), all_checks=_green
    )
    assert verdict["ready"] is False
    assert any(f.startswith("STACK_BASE_UNREADABLE") for f in verdict["findings"]), verdict
