"""AUDIT-LIVENESS: an auditor is never idle while a campaign head lacks a verdict.

Spec: docs/campaigns/scu-2026-12/AUDIT-LIVENESS.spec.md. `tick` re-reads every open head's
verdict on every tick, outside the delta digest, so an unchanged head that waits for audit is
reported every time (AWAITING_AUDIT), listed in ``pending_audit``, and keeps the check-in from
stopping. Every fixture is synthesised; nothing is read from GitHub.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import cto_campaign  # noqa: E402

# The campaign fixtures (workspace with a published lane spec, REST fakes) are reused from
# test_cto_campaign.py rather than duplicated.
_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh
GH = _fx.GH
MODE = REPO / "governance" / "cto-mode" / "MODE.yaml"

HEAD = "a" * 40
OLD = "b" * 40
NEW = "d" * 40


def _reader(states: dict[tuple[int, str], str]) -> Any:
    """A verdict reader keyed by (pr, head); every other head has no verdict."""
    return lambda repo, pr, head: states.get((pr, head), "MISSING")


def _open_campaign(ws: Path, gh: Any, *prs: int) -> None:
    _fx._init(ws)
    argv = ["pool", "set", "--agent", "a", "--session", "s"]
    for pr in prs:
        argv += ["--pr", str(pr)]
        gh.open(pr)
    assert _fx._cli(ws, *argv) == 0


# ---------------------------------------------------------------- tick: level-triggered


def test_unchanged_head_without_verdict_is_reported_on_every_tick(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7)
    reader = _reader({})
    first = cto_campaign.tick(ws, audit_reader=reader)
    second = cto_campaign.tick(ws, audit_reader=reader)
    third = cto_campaign.tick(ws, audit_reader=reader)
    # Nothing changed, so the delta is silent; the awaiting line is not part of the delta.
    assert second["lines"] == [] and third["lines"] == []
    for result in (first, second, third):
        assert len(result["awaiting_audit"]) == 1
        assert result["awaiting_audit"][0].startswith(f"AWAITING_AUDIT {GH}#7 head aaaaaaa since ")
        assert [entry["pr"] for entry in result["pending_audit"]] == [f"{GH}#7"]
        assert result["pending_audit"][0]["head"] == HEAD
        assert result["stoppable"] is False
        assert result["audit_liveness"] == "EVALUATED"


@pytest.mark.parametrize("verdict", ["PASS", "FAIL"])
def test_verdict_at_the_live_head_emits_nothing(ws: Path, gh: Any, verdict: str) -> None:
    _open_campaign(ws, gh, 7)
    result = cto_campaign.tick(ws, audit_reader=_reader({(7, HEAD): verdict}))
    assert result["awaiting_audit"] == []
    assert result["pending_audit"] == []
    assert result["stoppable"] is True


def test_verdict_for_an_older_head_does_not_count_for_the_live_head(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7)
    reader = _reader({(7, HEAD): "PASS"})
    assert cto_campaign.tick(ws, audit_reader=reader)["pending_audit"] == []
    gh.open(7, head=NEW)  # the PR moves; its PASS was recorded at the old head
    result = cto_campaign.tick(ws, audit_reader=reader)
    assert [entry["head"] for entry in result["pending_audit"]] == [NEW]
    assert result["awaiting_audit"][0].startswith(f"AWAITING_AUDIT {GH}#7 head ddddddd since 0m")
    assert result["stoppable"] is False


def test_only_heads_without_a_verdict_are_pending(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, 8)
    result = cto_campaign.tick(ws, audit_reader=_reader({(7, HEAD): "PASS"}))
    assert [entry["pr"] for entry in result["pending_audit"]] == [f"{GH}#8"]


def test_unreadable_verdict_is_awaiting_never_audited(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7)
    result = cto_campaign.tick(ws, audit_reader=_reader({(7, HEAD): "UNREADABLE"}))
    assert result["pending_audit"][0]["state"] == "UNREADABLE"
    assert "verdict unreadable" in result["awaiting_audit"][0]
    assert result["stoppable"] is False


def test_without_a_reader_liveness_is_not_evaluated_and_not_stoppable(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7)
    result = cto_campaign.tick(ws)
    assert result["audit_liveness"] == "NOT_EVALUATED"
    assert result["pending_audit"] is None
    assert result["stoppable"] is False


def test_waiting_age_persists_across_ticks_and_restarts_on_a_new_head(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7)
    reader = _reader({})
    cto_campaign.tick(ws, audit_reader=reader)
    snapshot = cto_campaign.snapshot_path(ws)
    document = json.loads(snapshot.read_text())
    slot = f"{GH}#7@{HEAD}"
    assert slot in document["awaiting_since"]
    document["awaiting_since"][slot] = "2020-01-01T00:00:00Z"
    snapshot.write_text(json.dumps(document))
    result = cto_campaign.tick(ws, audit_reader=reader)
    assert result["pending_audit"][0]["since"] == "2020-01-01T00:00:00Z"
    assert "since 0m" not in result["awaiting_audit"][0]
    assert "h" in result["awaiting_audit"][0].rsplit("since ", 1)[1]
    gh.open(7, head=NEW)
    moved = cto_campaign.tick(ws, audit_reader=reader)
    assert moved["pending_audit"][0]["since"] != "2020-01-01T00:00:00Z"
    assert moved["awaiting_audit"][0].endswith("since 0m")


def test_cli_tick_prints_awaiting_lines_and_not_stoppable(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _open_campaign(ws, gh, 7)
    monkeypatch.setattr(cto_campaign, "audit_state", lambda repo, pr, head, client=None: "MISSING")
    assert _fx._cli(ws, "tick") == 0
    assert _fx._cli(ws, "tick") == 0
    out = capsys.readouterr().out.splitlines()
    assert sum(line.startswith(f"AWAITING_AUDIT {GH}#7 head aaaaaaa") for line in out) == 2
    assert sum(line.startswith("CHECK-IN NOT STOPPABLE: 1 campaign head(s)") for line in out) == 2


# ---------------------------------------------------------------- audit_state: the real verifier

LANE_SPEC_PATH = "docs/lanes/EXAMPLE.md"
LANE_SPEC_SHA = "f" * 40


def _body(verdict: str, sha: str) -> str:
    return (
        f"AUDIT {verdict} {GH}#7@{sha}\n\nAuditor: session_auditorEXAMPLE01\n"
        f"Lane spec: {GH}:{LANE_SPEC_PATH}@{LANE_SPEC_SHA}\n"
        f"Required CI at {sha}: 6/6 success\n"
    )


class _Client:
    def __init__(
        self, head: str, bodies: Sequence[str] = (), *, comments_error: bool = False
    ) -> None:
        self.head = head
        self.comments: list[Mapping[str, Any]] = [
            {
                "id": 100 + index,
                "created_at": "2030-01-01T00:00:00Z",
                "issue_url": f"https://api.github.com/repos/{GH}/issues/7",
                "body": body,
            }
            for index, body in enumerate(bodies)
        ]
        self.comments_error = comments_error

    def pull_head(self, repo: str, pr: int) -> str:
        return self.head

    def issue_comments(self, repo: str, pr: int) -> list[Mapping[str, Any]]:
        if self.comments_error:
            raise RuntimeError("comments unreadable")
        return self.comments

    def has_commit(self, repo: str, sha: str) -> bool:
        return repo == GH and sha == LANE_SPEC_SHA

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return self.has_commit(repo, sha) and path == LANE_SPEC_PATH


# --- verified skill evidence for the accepted PASS fixture (CTO REMEDIATE 1920) ----------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so the PASS fixture below cites a
# marked synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
EVIDENCE_PATH = f"evidence/pr-7/{HEAD}/swarm-audit.json"


def _accepted(body: str) -> str:
    return (
        f"{body}Audit evidence: {GH}:{EVIDENCE_PATH}@{EVIDENCE_COMMIT} sha256:{EVIDENCE_DIGEST}\n"
    )


@pytest.fixture()
def verified_skill_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = json.dumps(
        {
            "fixture": SYNTHETIC_MARK,
            "repository": GH,
            "pr_number": 7,
            "head_sha": HEAD,
            "evidence_binding": {"files": {}, "digest": EVIDENCE_DIGEST},
            "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
        }
    ).encode()
    real_skill = av._swarm_audit()

    class Origin:
        def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
            return doc if (sha, path) == (EVIDENCE_COMMIT, EVIDENCE_PATH) else None

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            marked = json.loads((root / "swarm-audit.json").read_text()).get("fixture")
            return [] if marked == SYNTHETIC_MARK else real_skill.verify(root)

    monkeypatch.setattr(av, "_reader_for", lambda client, reader: Origin())
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


@pytest.mark.usefixtures("verified_skill_evidence")
def test_audit_state_reads_pass_and_fail_at_the_live_head() -> None:
    pass_body = _accepted(_body("PASS", HEAD))
    assert cto_campaign.audit_state(GH, 7, HEAD, _Client(HEAD, [pass_body])) == "PASS"
    assert cto_campaign.audit_state(GH, 7, HEAD, _Client(HEAD, [_body("FAIL", HEAD)])) == "FAIL"


def test_audit_state_ignores_a_verdict_for_an_older_head() -> None:
    client = _Client(HEAD, [_body("PASS", OLD)])
    assert cto_campaign.audit_state(GH, 7, HEAD, client) == "MISSING"
    assert cto_campaign.audit_state(GH, 7, HEAD, _Client(HEAD)) == "MISSING"


def test_audit_state_reports_an_unreadable_verdict_as_unreadable() -> None:
    client = _Client(HEAD, comments_error=True)
    assert cto_campaign.audit_state(GH, 7, HEAD, client) == "UNREADABLE"
    assert isinstance(av.verify(GH, 7, HEAD, client, require_pass=False), av.Refusal)


# ---------------------------------------------------------------- MODE.yaml conformance


def _mode() -> dict[str, Any]:
    return yaml.safe_load(MODE.read_text(encoding="utf-8"))


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_cto_wakeup_no_activity_stop_is_blocked_by_pending_audit_and_open_lanes() -> None:
    wakeup = _flat(_mode()["operating_protocol"]["transport"]["claude-code"]["cto_wakeup"])
    assert "stop after three consecutive check-ins with no activity" in wakeup
    assert (
        "the no-activity stop never applies while any campaign PR head lacks an AUDIT verdict "
        "at its live head (tick pending_audit non-empty, the check-in not stoppable) or while "
        "any lane is open; the 7-minute cadence holds"
    ) in wakeup


def test_audit_relay_is_event_driven_and_level_triggered() -> None:
    relay = _flat(_mode()["operating_protocol"]["transport"]["claude-code"]["audit_relay"])
    for clause in (
        "event-driven plus level-triggered",
        "immediately when a campaign PR is published, reported ready for audit, or moves to a "
        "new head",
        "every check-in re-relays CTO AUDIT <pr> <head> for any head in tick pending_audit",
        "one cadence after its relay, when the auditor is idle (read with list_sessions or "
        "get_session)",
        "A failed or archived auditor is reported as CTO-BLOCKER to the master in the same turn",
        "The auditor never schedules itself and never calls send_later",
    ):
        assert clause in relay, clause


def test_check_in_has_the_auditor_liveness_step_and_master_read() -> None:
    steps = [_flat(step) for step in _mode()["operating_protocol"]["check_in"]]
    liveness = [step for step in steps if step.startswith("Auditor liveness, every check-in.")]
    assert len(liveness) == 1
    step = liveness[0]
    for clause in (
        "Read tick's AWAITING_AUDIT lines and its pending_audit list",
        "the auditor's status with list_sessions or get_session",
        "A failed or archived auditor is a CTO-BLOCKER to the master in the same turn",
        "A non-empty pending_audit makes the check-in non-stoppable",
        "Master protocol: the master's check-in reads each CTO's pending_audit and auditor "
        "status, and wakes the CTO when its auditor is idle with a backlog",
    ):
        assert clause in step, clause
