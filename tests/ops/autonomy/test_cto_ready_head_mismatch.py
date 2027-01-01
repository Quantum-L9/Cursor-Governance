"""A ready line is void when the live head differs: tick emits READY_HEAD_MISMATCH.

Lane PROTO-SWARM (campaign FACTORY-RELIABILITY-01), item 4. A child's
``CTO-STATUS: ready-to-merge <pr> <head sha>`` binds that head only. When the PR's live
head has moved since, the line no longer stands, and every tick that reads the child's
events says so, so a master never drains READY on a stale line. A head that could not
be read is named (READY_HEAD_UNKNOWN), never taken as a match.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh
GH = _fx.GH
SHA_A = _fx.SHA_A
SHA_B = _fx.SHA_B

T0 = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def _open_campaign(ws: Path, gh: Any, pr: int, head: str) -> None:
    _fx._init(ws)
    gh.open(pr, head=head)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", str(pr)) == 0


def _events(*texts: str) -> dict[str, Any]:
    return {
        "session_builder01": {
            "data": [
                {"created_at": f"2026-12-08T09:{50 + i:02d}:00Z", "text": text}
                for i, text in enumerate(texts)
            ]
        }
    }


def _tick(ws: Path, events: Any) -> dict[str, Any]:
    return cto_campaign.tick(ws, events=events, now=T0)


def _mismatch(result: dict[str, Any]) -> list[str]:
    return [line for line in result["liveness"] if line.startswith("READY_HEAD_")]


def test_a_ready_line_for_a_moved_head_is_void(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_B)
    result = _tick(ws, _events(f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A}"))
    lines = _mismatch(result)
    assert len(lines) == 1, result["liveness"]
    assert lines[0].startswith(f"READY_HEAD_MISMATCH {GH}#7 ready@{SHA_A[:12]} live@{SHA_B[:12]}")


def test_a_ready_line_at_the_live_head_stands(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_A)
    result = _tick(ws, _events(f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A[:8]}"))
    assert _mismatch(result) == []


def test_a_bare_pr_number_resolves_to_the_campaign_pr(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_B)
    result = _tick(ws, _events(f"CTO-STATUS: ready-to-merge #7 {SHA_A[:7]}"))
    assert [line.split()[0:2] for line in _mismatch(result)] == [["READY_HEAD_MISMATCH", f"{GH}#7"]]


def test_only_the_latest_ready_line_for_a_pr_is_judged(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_B)
    result = _tick(
        ws,
        _events(
            f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A}",
            f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_B}",
        ),
    )
    assert _mismatch(result) == []


def test_an_unreadable_live_head_is_named_not_matched(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_A)
    result = cto_campaign.tick(
        ws,
        events=_events(f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A}"),
        now=T0,
        observer=lambda repo, pr: {"key": f"{repo}#{pr}", "state": "unknown", "error": "x"},
    )
    lines = _mismatch(result)
    assert len(lines) == 1 and lines[0].startswith(f"READY_HEAD_UNKNOWN {GH}#7"), lines


# --- ready-check: a CTO HOLD and the campaign auditor's verdict (CTO ANSWER M-FR01-003) -------
#
# #1654 merged at 21:41Z while HOLD [M-160] was active, and #1718 was queued with an AUDIT PASS
# from a session that was not the campaign's auditor. ready-check now refuses the ready line
# while the campaign's registry record is HELD (or its hold cannot be read), and, when the
# campaign auditor is named, unless that auditor's AUDIT PASS is at the live head and none of
# its verdicts there is a FAIL.

import merge_policy  # noqa: E402

FULL = "c" * 40
CAMPAIGN_AUDITOR = "session_campaign_auditor"


class _Met:
    findings: list[Any] = []
    met = True
    verdict_comment = 1


class _Comments:
    def __init__(self, *verdicts: tuple[str, str]):
        self.rows = [
            {
                "id": index + 1,
                "created_at": f"2026-12-08T23:5{index}:00Z",
                "body": f"AUDIT {verdict} {GH}#7@{FULL}\n\nAuditor: {auditor}\n",
            }
            for index, (verdict, auditor) in enumerate(verdicts)
        ]

    def pull_head(self, repo: str, pr: int) -> str:
        return FULL

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.rows


def _ready(monkeypatch: Any, client: Any, **kwargs: Any) -> dict[str, Any]:
    monkeypatch.setattr(merge_policy, "evaluate", lambda *a, **k: _Met())
    verdict = cto_campaign.ready_check(
        GH,
        7,
        fetch=lambda repo, pr: {"state": "open", "head": FULL},
        verdict_client=client,
        checks_client=object(),
        merge_facts=object(),
        all_checks=lambda repo, head: [],
    )
    return cto_campaign.campaign_ready_gate(verdict, client=client, **kwargs)


def _codes(verdict: dict[str, Any]) -> list[str]:
    return [finding.split(":")[0] for finding in verdict["findings"]]


def test_a_held_campaign_refuses_the_ready_line(monkeypatch: Any) -> None:
    held = {"status": "ok", "hold": {"held": True, "since": "2026-12-08T21:00:00Z"}}
    verdict = _ready(monkeypatch, _Comments(("PASS", CAMPAIGN_AUDITOR)), hold=lambda: held)
    assert verdict["ready"] is False and "CAMPAIGN_HOLD" in _codes(verdict)


def test_an_unreadable_hold_refuses_the_ready_line(monkeypatch: Any) -> None:
    unknown = {"status": "unknown", "reason": "registry unreadable", "hold": None}
    verdict = _ready(monkeypatch, _Comments(("PASS", CAMPAIGN_AUDITOR)), hold=lambda: unknown)
    assert verdict["ready"] is False and "CAMPAIGN_HOLD_UNKNOWN" in _codes(verdict)


def test_a_released_or_absent_hold_leaves_the_ready_line(monkeypatch: Any) -> None:
    for record in (
        {"status": "ok", "hold": {"held": False, "since": None, "released_by": "D1"}},
        {"status": "absent", "hold": None},
    ):
        verdict = _ready(
            monkeypatch, _Comments(("PASS", CAMPAIGN_AUDITOR)), hold=lambda r=record: r
        )
        assert verdict["ready"] is True, verdict


def test_a_pass_from_another_auditor_is_not_the_campaign_auditors(monkeypatch: Any) -> None:
    client = _Comments(("PASS", "session_someone_else"))
    verdict = _ready(monkeypatch, client, auditors=[CAMPAIGN_AUDITOR])
    assert verdict["ready"] is False and "CAMPAIGN_AUDITOR_PASS_MISSING" in _codes(verdict)


def test_a_campaign_auditor_fail_at_the_head_refuses(monkeypatch: Any) -> None:
    client = _Comments(("PASS", "session_someone_else"), ("FAIL", CAMPAIGN_AUDITOR))
    verdict = _ready(monkeypatch, client, auditors=[CAMPAIGN_AUDITOR])
    assert verdict["ready"] is False and "CAMPAIGN_AUDITOR_FAIL" in _codes(verdict)


def test_the_campaign_auditors_pass_at_the_head_stands(monkeypatch: Any) -> None:
    verdict = _ready(
        monkeypatch, _Comments(("PASS", CAMPAIGN_AUDITOR)), auditors=[CAMPAIGN_AUDITOR]
    )
    assert verdict["ready"] is True, verdict


def _capture_gate(monkeypatch: Any) -> dict[str, Any]:
    """Replace ready_check with one that records the campaign gate the CLI set for it."""
    seen: dict[str, Any] = {}

    def fake(repo: str, pr: int) -> dict[str, Any]:
        seen.update(cto_campaign.READY_GATE.get() or {})
        return {"repo": repo, "pr": pr, "head": FULL, "ready": True, "findings": []}

    monkeypatch.setattr(cto_campaign, "ready_check", fake)
    return seen


def test_the_cli_passes_the_campaign_auditor_and_hold(ws: Path, gh: Any, monkeypatch: Any) -> None:
    _open_campaign(ws, gh, 7, FULL)
    seen = _capture_gate(monkeypatch)
    argv = ["ready-check", "--repo", GH, "--pr", "7", "--auditor", CAMPAIGN_AUDITOR, "--json"]
    _fx._cli(ws, *argv)
    assert seen["auditors"] == [CAMPAIGN_AUDITOR] and callable(seen["hold"])
    assert cto_campaign.READY_GATE.get() is None  # set for that one call only


# --- master M-FR01-011: mergeable state, and the campaign's registered auditor ----------------
#
# ready-check reported #1717 READY on another account's PASS at an older head (taken as a pure
# base merge) while GitHub showed mergeable_state "dirty". A dirty, behind, blocked or unknown
# mergeable state refuses the ready line, and the campaign's registered auditor applies
# without being passed by hand on every call.


@pytest.mark.parametrize("state", ["dirty", "behind", "blocked", "unknown"])
def test_a_dirty_behind_blocked_or_unknown_pr_is_not_ready(monkeypatch: Any, state: str) -> None:
    monkeypatch.setattr(merge_policy, "evaluate", lambda *a, **k: _Met())
    verdict = cto_campaign.ready_check(
        GH,
        7,
        fetch=lambda repo, pr: {"state": "open", "head": FULL, "mergeable_state": state},
        verdict_client=object(),
        checks_client=object(),
        merge_facts=object(),
        all_checks=lambda repo, head: [],
    )
    assert verdict["ready"] is False
    assert f"MERGEABLE_STATE_{state.upper()}" in _codes(verdict), verdict


@pytest.mark.parametrize("state", ["clean", "unstable", "has_hooks"])
def test_a_mergeable_pr_keeps_its_ready_line(monkeypatch: Any, state: str) -> None:
    monkeypatch.setattr(merge_policy, "evaluate", lambda *a, **k: _Met())
    verdict = cto_campaign.ready_check(
        GH,
        7,
        fetch=lambda repo, pr: {"state": "open", "head": FULL, "mergeable_state": state},
        verdict_client=object(),
        checks_client=object(),
        merge_facts=object(),
        all_checks=lambda repo, head: [],
    )
    assert verdict["ready"] is True, verdict


def test_the_registered_campaign_auditor_applies_without_a_flag(
    ws: Path, gh: Any, monkeypatch: Any
) -> None:
    _open_campaign(ws, gh, 7, FULL)
    assert _fx._cli(ws, "auditor", "set", "--session", CAMPAIGN_AUDITOR) == 0
    assert cto_campaign.registered_auditors(ws) == [CAMPAIGN_AUDITOR]
    seen = _capture_gate(monkeypatch)
    _fx._cli(ws, "ready-check", "--repo", GH, "--pr", "7", "--json")
    assert seen["auditors"] == [CAMPAIGN_AUDITOR]


def test_an_unregistered_auditor_pass_is_refused_through_the_cli(
    ws: Path, gh: Any, monkeypatch: Any
) -> None:
    _open_campaign(ws, gh, 7, FULL)
    assert _fx._cli(ws, "auditor", "set", "--session", CAMPAIGN_AUDITOR) == 0
    client = _Comments(("PASS", "session_another_account"))
    monkeypatch.setattr(merge_policy, "evaluate", lambda *a, **k: _Met())
    real = cto_campaign.ready_check
    monkeypatch.setattr(
        cto_campaign,
        "ready_check",
        lambda repo, pr: real(
            repo,
            pr,
            fetch=lambda r, n: {"state": "open", "head": FULL, "mergeable_state": "clean"},
            verdict_client=client,
            checks_client=object(),
            merge_facts=object(),
            all_checks=lambda r, h: [],
        ),
    )
    assert _fx._cli(ws, "ready-check", "--repo", GH, "--pr", "7") != 0


def test_the_registry_hold_is_read_through_the_cli(ws: Path, gh: Any, monkeypatch: Any) -> None:
    _open_campaign(ws, gh, 7, FULL)
    seen = _capture_gate(monkeypatch)
    _fx._cli(ws, "ready-check", "--repo", GH, "--pr", "7", "--json")
    # The fixture's in-memory registry holds no record for the campaign: no home record, so
    # nobody knows whether it is held (HOME-REPO rule 2).
    assert seen["hold"]()["status"] == "unknown"
    (finding,) = cto_campaign.hold_findings(seen["hold"])
    assert finding.startswith("CAMPAIGN_HOLD_UNKNOWN") and "decide push" in finding
