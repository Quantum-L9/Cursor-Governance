"""PR-P B1/B2: cto_campaign.py tick reports stalled children, usage-limit wakes,
unacknowledged sends, and (with --audit) whether a PASS verdict comment sits at each
open PR's exact head.

Witnesses (Quantum-L9/Cursor-Governance#1518 end-session briefs):
- B1: session_01FYrDGZqNxLcMEnYvoD6VhW 03 item 1 ("Nothing woke them at the 07:00Z
  reset"); session_01FYrDGZ1WdUuF6P9Arng2BZ 03 §2.2 (`CTO ASSIGN M2-L7` never reached the
  builder, idle ~40 min); session_013kCcgKZEFHPYF58bB9JC5X 03 §5 (a DIRECTIVE acted on
  ~30 min late).
- B2: session_01FYrDGZqNxLcMEnYvoD6VhW 03 item 2 ("verdicts existed only in the auditor's
  transcript. The master merged #81 before checking").
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

POOL = [
    {"agent": "a", "session": "s_work", "lane": "L1", "state": "working", "prs": [7]},
    {"agent": "b", "session": "s_done", "lane": "L2", "state": "ready-to-merge", "prs": [8]},
    {"agent": "c", "session": "s_fail", "lane": "L3", "state": "working", "prs": []},
    {"agent": "d", "session": "s_gone", "lane": "L4", "state": "assigned", "prs": []},
]


def test_stalled_children_names_failed_disconnected_and_idle_with_open_work() -> None:
    dump = {
        "data": [
            {"id": "s_work", "status": "idle", "status_bucket": "completed"},
            {"id": "s_done", "status": "idle", "status_bucket": "review_ready"},
            {"id": "s_fail", "status": "idle", "status_bucket": "failed"},
            {"id": "s_gone", "status": "running", "connection_status": "disconnected"},
            {"id": "s_stray", "status": "idle", "status_bucket": "completed"},
        ]
    }
    lines = cto_campaign.stalled_children(dump, POOL)
    assert "STALLED s_work idle with open work (lane L1, state working); wake it" in lines
    assert "STALLED s_fail failed (lane L3); wake it" in lines
    assert "STALLED s_gone disconnected (lane L4); wake it" in lines
    assert any(line.startswith("UNPOOLED s_stray") for line in lines)
    # A child waiting on merge is not stalled.
    assert not any("s_done" in line for line in lines)


def test_stalled_children_refuses_an_unreadable_dump() -> None:
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.stalled_children({"nope": 1}, POOL)


def test_usage_reset_wakes_two_minutes_after_the_reset_in_operator_time() -> None:
    lines, wakes = cto_campaign.usage_wake_lines(["s_work=2026-12-06T12:00:00Z"])
    assert lines == [
        "WAKE s_work at 2026-12-06 07:02 EST (usage-limit reset + 2 min): schedule send_later"
    ]
    assert wakes == [{"session": "s_work", "wake_at_utc": "2026-12-06T12:02:00Z"}]
    assert "UTC" not in lines[0]


def test_usage_reset_needs_a_zone() -> None:
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.usage_wake_lines(["s_work=2026-12-06T12:00:00"])


def test_unacknowledged_send_is_flagged_after_one_cadence(tmp_path: Path) -> None:
    cto_campaign.record_send(tmp_path, send_id="M-1", to="s_work", kind="ANSWER")
    sent = datetime.now(UTC)
    early = cto_campaign.unacked_lines(tmp_path, cadence_min=20, now=sent + timedelta(minutes=5))
    assert early == []
    late = cto_campaign.unacked_lines(tmp_path, cadence_min=20, now=sent + timedelta(minutes=25))
    assert len(late) == 1 and late[0].startswith("UNACKED M-1 ANSWER to s_work sent ")
    assert ("EST" in late[0] or "EDT" in late[0]) and "UTC" not in late[0]


def test_a_send_echoed_in_the_receivers_cto_line_is_acked(tmp_path: Path) -> None:
    cto_campaign.record_send(tmp_path, send_id="M-2", to="s_work", kind="DIRECTIVE")
    cto_campaign.record_send(tmp_path, send_id="M-3", to="s_work", kind="DIRECTIVE")
    later = datetime.now(UTC) + timedelta(hours=1)
    events = [
        "s_work 2026-12-06T12:00:00Z CTO-STATUS: ack M-2, rebased plan",
        "s_other 2026-12-06T12:00:00Z CTO-STATUS: ack M-3",  # another session's echo
    ]
    lines = cto_campaign.unacked_lines(tmp_path, cadence_min=20, event_lines=events, now=later)
    assert [line.split()[1] for line in lines] == ["M-3"]
    ledger = json.loads(cto_campaign.sends_path(tmp_path).read_text())
    acked = {s["id"]: s["acked"] for s in ledger["sends"]}
    assert acked["M-2"]["how"] == "echoed in a CTO-* line" and acked["M-3"] is None


def test_send_ledger_refuses_duplicates_and_bad_input(tmp_path: Path) -> None:
    cto_campaign.record_send(tmp_path, send_id="M-1", to="s", kind="ANSWER")
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.record_send(tmp_path, send_id="M-1", to="s", kind="ANSWER")
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.record_send(tmp_path, send_id="M 9", to="s", kind="ANSWER")
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.record_send(tmp_path, send_id="M-9", to="s", kind="CHAT")


def test_manual_ack(tmp_path: Path) -> None:
    cto_campaign.record_send(tmp_path, send_id="M-4", to="s", kind="ASSIGN")
    assert cto_campaign.ack_send(tmp_path, "M-4", how="by hand")
    assert not cto_campaign.ack_send(tmp_path, "M-4", how="by hand")


def test_audit_lines_report_each_open_pr_at_its_exact_head() -> None:
    observations = {
        "o/r#7": {"state": "open", "head": "a" * 40},
        "o/r#8": {"state": "open", "head": "b" * 40},
        "o/r#9": {"state": "merged", "head": "c" * 40},
    }
    seen = []

    def checker(repo: str, pr: int, head: str) -> str:
        seen.append((repo, pr, head))
        return "yes" if pr == 7 else "no"

    lines = cto_campaign.audit_lines(observations, checker)
    assert lines == [
        "AUDIT o/r#7 head=aaaaaaa audit_comment_at_head=yes",
        "AUDIT o/r#8 head=bbbbbbb audit_comment_at_head=no",
    ]
    assert ("o/r", 7, "a" * 40) in seen and all(pr != 9 for _, pr, _ in seen)


def test_audit_at_head_unreadable_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    import audit_verdict

    def boom(*_a: object, **_k: object) -> None:
        raise RuntimeError("no network")

    monkeypatch.setattr(audit_verdict, "verify", boom)
    assert cto_campaign.audit_at_head("o/r", 7, "a" * 40) == "unknown"


# --- B2: the auditor launch carries the verdict comment template -----------------------

import subprocess  # noqa: E402

import audit_verdict  # noqa: E402
import cto_mode  # noqa: E402

HEAD = "a" * 40
SPEC_COMMIT = "b" * 40


def test_filled_verdict_template_is_a_valid_pass_record() -> None:
    body = (
        cto_mode.AUDIT_VERDICT_TEMPLATE.replace("PASS|FAIL", "PASS")
        .replace("<owner>/<repo>#<n>@<40-hex head sha>", f"o/r#7@{HEAD}")
        .replace("<your session id>", "session_aud")
        .replace(
            "Required CI at <40-hex head sha>: <n>/<m> success",
            f"Required CI at {HEAD}: 3/3 success",
        )
        .replace(
            "<owner>/<repo>:<spec path>@<40-hex commit on origin>",
            f"o/r:docs/spec.md@{SPEC_COMMIT}",
        )
    )
    comment = {
        "id": 1,
        "body": body,
        "issue_url": "https://api.github.com/repos/o/r/issues/7",
        "created_at": "2026-12-06T22:00:00Z",
    }
    record = audit_verdict.parse_comment(comment)
    assert isinstance(record, audit_verdict.VerdictRecord), record
    assert record.verdict == "PASS" and record.head_sha == HEAD and record.auditor == "session_aud"


def _launch(tmp_path: Path, kind: str) -> dict:
    brief = tmp_path / f"{kind}.md"
    if kind == "auditor":
        brief.write_text("Brief-Kind: auditor\n\n# Audit lane X\n", encoding="utf-8")
    else:
        brief.write_text("Brief-Kind: docs\n\n## WRITE PATHS\n- `docs/x.md`\n", encoding="utf-8")
    out = subprocess.run(
        [
            sys.executable,
            str(ROOT / "ops" / "autonomy" / "cto_mode.py"),
            "launch-spec",
            "--cto-session",
            "s_cto",
            "--lane-repo",
            "Quantum-L9/Cursor-Governance",
            "--model",
            "m",
            "--brief",
            str(brief),
            "--workspace",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        env=_launch_env(),
    )
    assert out.returncode == 0, out.stdout + out.stderr
    return json.loads(out.stdout)


def _launch_env() -> dict[str, str]:
    """Control the launch preflight's host stub as the existing launch-spec tests do
    (test_lcto_pec_mode._env): pin L9_STUB_REVISION to the revision it expects, and drop
    the host session ids, so the result never depends on the machine running the test."""
    import os

    import projection_mode

    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (*projection_mode.SESSION_ENVS, "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID"):
        env.pop(name, None)
    return env


def test_auditor_launch_spec_emits_the_template_in_spec_and_prompt(tmp_path: Path) -> None:
    spec = _launch(tmp_path, "auditor")
    assert spec["audit_verdict_template"] == cto_mode.AUDIT_VERDICT_TEMPLATE
    prompt = spec["create_session"]["append_system_prompt"]
    assert prompt.endswith(cto_mode.AUDIT_VERDICT_INSTRUCTION)


def test_non_auditor_launch_spec_carries_no_template(tmp_path: Path) -> None:
    spec = _launch(tmp_path, "docs")
    assert "audit_verdict_template" not in spec
    assert "AUDIT VERDICT (B2)" not in spec["create_session"]["append_system_prompt"]


# --- Item 2: ready-to-merge is refused without AUDIT PASS at the live head + green CI -----

import merge_policy  # noqa: E402


class _Result:
    def __init__(self, findings: list[tuple[str, str]], comment: int | None) -> None:
        self.findings = [type("F", (), {"code": c, "detail": d})() for c, d in findings]
        self.met = not findings
        self.verdict_comment = comment


def _stub(monkeypatch: pytest.MonkeyPatch, result: _Result, seen: list) -> None:
    def evaluate(repo, pr, head, *, verdict_client, checks_client, merge_facts):  # type: ignore[no-untyped-def]
        # B2: ready-check reads the same pure-merge facts the merge path does.
        assert isinstance(merge_facts, merge_policy.GhMergeFacts)
        seen.append((repo, pr, head))
        return result

    monkeypatch.setattr(merge_policy, "evaluate", evaluate)


def _all_green(repo: str, head: str) -> list[dict[str, str]]:
    """FIX-FIRST: ready-check also reads every check at the head; these fixtures are green."""
    return [{"name": "Analyze", "kind": "check", "result": "success"}]


def _open(head: str):  # type: ignore[no-untyped-def]
    return lambda repo, pr: {"state": "open", "head": head, "mergeable_state": "clean"}


def test_ready_check_passes_only_with_pass_at_the_live_head(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list = []
    _stub(monkeypatch, _Result([], 4242), seen)
    verdict = cto_campaign.ready_check(
        "o/r",
        7,
        fetch=_open(HEAD),
        verdict_client=object(),
        checks_client=object(),
        all_checks=_all_green,
    )
    assert verdict["ready"] is True and verdict["verdict_comment"] == 4242
    assert seen == [("o/r", 7, HEAD)] and verdict["grants_permission"] is False


def test_ready_check_refuses_and_names_each_finding(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list = []
    findings = [
        ("VERDICT_EARLIER_HEAD", "PASS is at an earlier head"),
        ("LIVE_CHECKS_NOT_GREEN", "2/3 required checks pass"),
    ]
    _stub(monkeypatch, _Result(findings, None), seen)
    verdict = cto_campaign.ready_check(
        "o/r",
        7,
        fetch=_open(HEAD),
        verdict_client=object(),
        checks_client=object(),
        all_checks=_all_green,
    )
    assert verdict["ready"] is False
    assert verdict["findings"] == [
        "VERDICT_EARLIER_HEAD: PASS is at an earlier head",
        "LIVE_CHECKS_NOT_GREEN: 2/3 required checks pass",
    ]


def test_ready_check_refuses_a_closed_pr_without_evaluating(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list = []
    _stub(monkeypatch, _Result([], 1), seen)
    verdict = cto_campaign.ready_check(
        "o/r",
        7,
        fetch=lambda repo, pr: {"state": "merged", "head": HEAD},
        verdict_client=object(),
        checks_client=object(),
    )
    assert verdict["ready"] is False and verdict["findings"][0].startswith("PR_NOT_OPEN")
    assert seen == []
