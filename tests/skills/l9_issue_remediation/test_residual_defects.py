"""Regression tests for the residual issue-remediation defects IR-01..IR-08.

Each test drives the real executor or validator and proves the failure path
cannot report success: an unsafe preview cannot mutate, a partial cluster cannot
complete, missing hold evidence cannot close, and so on. IR-02 and IR-07 are
covered beside the Meta-Injector fixture in test_issue_remediation_behavior.py.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-issue-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import close_resolved_issue  # noqa: E402
import converge_action  # noqa: E402
import converge_run  # noqa: E402
import ownership  # noqa: E402
import secret_redact  # noqa: E402

ISSUE_A = "acme/app#1"
ISSUE_B = "acme/app#2"


def _plan(members: list[dict], **cluster: Any) -> dict:
    return {
        "clusters": [
            {
                "id": "cluster-x",
                "automatable": True,
                "issues": [m["id"] for m in members],
                "members": members,
                **cluster,
            }
        ]
    }


# --- IR-01: a preview never reaches the live close path -------------------------


@pytest.mark.parametrize("extra", [["--dry-run"], ["--intent", "diagnose"]])
def test_apply_with_preview_flags_is_refused(tmp_path: Path, extra: list[str]) -> None:
    issues = tmp_path / "issues.json"
    issues.write_text("[]", encoding="utf-8")
    verification = tmp_path / "verification.json"
    verification.write_text("{}", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "converge_run.py"),
            "--issues",
            str(issues),
            "--verification",
            str(verification),
            "--output",
            "out.json",
            "--apply",
            *extra,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "cannot run with --dry-run or diagnose" in result.stderr
    assert not (tmp_path / "out.json").exists()


def test_apply_closes_refuses_diagnose_before_any_subprocess(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(converge_run.subprocess, "run", lambda cmd, **_: calls.append(cmd))
    plan = _plan([{"id": ISSUE_A, "next_action": "close", "verdict": "already-fixed"}])
    with pytest.raises(SystemExit, match="diagnose never closes"):
        converge_run._apply_closes(plan, {ISSUE_A: {"confirmation": {}}}, intent="diagnose")
    assert calls == []


# --- IR-03 / IR-08: per-member closure and verdict-bound evidence ----------------


class _Completed:
    def __init__(self, returncode: int) -> None:
        self.returncode = returncode
        self.stderr = ""


def _recording_run(outcomes: dict[str, int], calls: list[list[str]]):
    def run(cmd: list[str], **_: Any) -> _Completed:
        calls.append(cmd)
        issue = cmd[cmd.index("--issue") + 1]
        return _Completed(outcomes[issue])

    return run


def test_one_closed_member_does_not_complete_the_cluster(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(
        converge_run.subprocess, "run", _recording_run({ISSUE_A: 0, ISSUE_B: 1}, calls)
    )
    members = [
        {"id": ISSUE_A, "next_action": "close", "verdict": "already-fixed"},
        {"id": ISSUE_B, "next_action": "close", "verdict": "already-fixed"},
    ]
    plan = _plan(members, next_action="close", verdict="already-fixed")
    evidence = {
        i: {"confirmation": {"x": 1}, "merged_pr": "acme/app#9"} for i in (ISSUE_A, ISSUE_B)
    }
    results = converge_run._apply_closes(plan, evidence)
    assert [r["closed"] for r in results] == [True, False]
    assert plan["recorded"] == {ISSUE_A: {"closed": True}}
    verdict = converge_action.converge_complete(plan["clusters"], plan["recorded"])
    assert verdict["status"] == "INCOMPLETE_CONVERGE"
    assert verdict["outstanding"] == [ISSUE_B]


def test_closed_member_does_not_drain_a_patchable_sibling() -> None:
    members = [
        {"id": ISSUE_A, "next_action": "close", "verdict": "already-fixed"},
        {"id": ISSUE_B, "next_action": "patch", "verdict": "exists"},
    ]
    clusters = _plan(members, next_action="patch", verdict="exists")["clusters"]
    recorded = {ISSUE_A: {"closed": True}}
    assert converge_action.converge_complete(clusters, recorded)["outstanding"] == [ISSUE_B]
    recorded[ISSUE_B] = {"landed_pr": "acme/app#10"}
    assert converge_action.converge_complete(clusters, recorded)["status"] == "COMPLETE"


def test_a_recorded_close_covers_only_its_own_issue() -> None:
    members = [
        {"id": ISSUE_A, "next_action": "close"},
        {"id": ISSUE_B, "next_action": "close"},
    ]
    clusters = _plan(members, next_action="close", verdict="already-fixed")["clusters"]
    assert (
        converge_action.converge_complete(clusters, {ISSUE_A: {"closed": True}})["status"]
        == "INCOMPLETE_CONVERGE"
    )
    single = _plan(members[:1], next_action="close", verdict="already-fixed")["clusters"]
    assert (
        converge_action.converge_complete(single, {ISSUE_A: {"closed": True}})["status"]
        == "COMPLETE"
    )


def test_proof_verdict_travels_to_the_closure_executor(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(converge_run.subprocess, "run", _recording_run({ISSUE_A: 0}, calls))
    plan = _plan([{"id": ISSUE_A, "next_action": "close", "verdict": "duplicate"}])
    evidence = {
        ISSUE_A: {
            "confirmation": {"x": 1},
            "proof": "duplicate of acme/app#5",
            "disproof_verified": True,
        }
    }
    converge_run._apply_closes(plan, evidence)
    cmd = calls[0]
    assert cmd[cmd.index("--reason") + 1] == "duplicate"
    assert cmd[cmd.index("--proof") + 1] == "duplicate of acme/app#5"
    assert "--disproof-verified" in cmd
    assert cmd[cmd.index("--intent") + 1] == "converge"


def test_proof_verdict_without_proof_is_not_attempted(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(converge_run.subprocess, "run", _recording_run({ISSUE_A: 0}, calls))
    plan = _plan([{"id": ISSUE_A, "next_action": "close", "verdict": "not-reproducible"}])
    results = converge_run._apply_closes(plan, {ISSUE_A: {"confirmation": {"x": 1}}})
    assert calls == []
    assert results == [{"id": ISSUE_A, "closed": False, "reason": "missing proof"}]
    assert plan["mutated"] is False


# --- IR-04: hold conditions come from the live issue ----------------------------


def _fake_gh(issue: dict, pages: list[list[dict]]):
    def gh_json(args: list[str]) -> object:
        path = args[1]
        if path.endswith("/comments") or "/comments?" in path:
            page = int(path.rsplit("page=", 1)[1])
            return pages[page - 1] if page <= len(pages) else []
        return issue

    return gh_json


def test_live_issue_text_reads_body_and_every_comment_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = [{"body": f"note {i}"} for i in range(100)]
    second = [{"body": "This stays open until the nightly run is green."}]
    monkeypatch.setattr(
        close_resolved_issue, "_gh_json", _fake_gh({"title": "t", "body": "b"}, [first, second])
    )
    text = close_resolved_issue.observe_issue_text("acme", "app", 1)
    assert "stays open until" in text
    assert close_resolved_issue._hold_required(text)


def test_live_issue_text_refuses_an_unreadable_comment_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def gh_json(args: list[str]) -> object:
        return {"title": "t", "body": "b"} if "comments" not in args[1] else {"message": "x"}

    monkeypatch.setattr(close_resolved_issue, "_gh_json", gh_json)
    with pytest.raises(SystemExit, match="non-list page"):
        close_resolved_issue.observe_issue_text("acme", "app", 1)


def test_live_close_without_caller_text_still_enforces_the_hold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The caller omits --issue-text; the live comment's hold still blocks closure."""
    monkeypatch.setattr(
        close_resolved_issue,
        "observe_issue_text",
        lambda *_: "Fixed upstream.\nThis issue stays open until the release ships.",
    )
    mutations: list[str] = []
    monkeypatch.setattr(close_resolved_issue, "_gh_close", lambda *a: mutations.append("close"))
    monkeypatch.setattr(
        close_resolved_issue, "_reread_issue", lambda *a: mutations.append("reread") or {}
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "close_resolved_issue.py",
            "--issue",
            ISSUE_A,
            "--cluster-id",
            "cluster-x",
            "--ownership",
            "CODEBASE",
            "--owning-repo",
            "acme/app",
            "--change",
            "duplicate",
            "--resume",
            "none",
            "--reason",
            "duplicate",
            "--proof",
            "duplicate of acme/app#5 (acme/app#1)",
            "--disproof-verified",
        ],
    )
    with pytest.raises(SystemExit, match="hold condition requires satisfied done criteria"):
        close_resolved_issue.main()
    assert mutations == []


def test_proof_close_without_named_hold_is_unaffected() -> None:
    resolved = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="duplicate",
        merged_pr=None,
        commit=None,
        proof="duplicate of acme/app#5 (acme/app#1)",
        on_pr=None,
        issue=ISSUE_A,
        disproof_verified=True,
        issue_text="Plain report with no hold condition.",
    )
    assert resolved == "duplicate"


# --- IR-05: revisions survive, secrets and numbers do not ------------------------


@pytest.mark.parametrize(
    "secret",
    [
        "sk-" + "0123456789abcdef" * 2,
        "sk-" + "a" * 30,
        # Synthetic values only, built by concatenation so no credential-shaped
        # literal is committed (repo-hygiene and gitleaks scan the source).
        "sk-" + "abcdef0123456789" + "ABCDEFGHIJ",
        "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2",
        "github_pat_" + "0a1b2c3d4e5f" * 3,
    ],
)
def test_prefixed_credentials_are_fully_redacted(secret: str) -> None:
    cleaned = secret_redact.redact_secrets(f"value {secret} end")
    assert secret not in cleaned
    assert secret[6:20] not in cleaned
    assert "[REDACTED]" in cleaned


def test_revisions_survive_and_numeric_pii_does_not() -> None:
    sha = "3a6f5297356d11c1f2fb74eb396dee422946b7f7"
    cleaned = secret_redact.redact_secrets(
        f"fixed in {sha} (short aa10386); call 415-555-1234 or 4155551234; ssn 123-45-6789"
    )
    assert sha in cleaned
    assert "aa10386" in cleaned
    assert "4155551234" not in cleaned
    assert "415-555-1234" not in cleaned
    assert "123-45-6789" not in cleaned


# --- IR-06: prose never creates a hold; verified observation does ----------------


@pytest.mark.parametrize(
    "body,comment",
    [
        ("This is not an architecture decision; fix src/a.py.", ""),
        ("Fix src/a.py.", "Historically ADR-082 required this; superseded, no longer applies."),
        ("Fix src/a.py.", "Unrelated: our docs mention a required contract for the API."),
        ("Previously we said make no change; that is reverted.", ""),
    ],
)
def test_prose_policy_language_is_a_hint_not_a_hold(body: str, comment: str) -> None:
    issue = {"body_redacted": body, "comments": [{"body": comment}] if comment else []}
    holds = ownership.derive_holds(issue, {"observed": {"inspected": True}})
    assert holds["architecture_hold"] is False
    assert holds["contract_holds"] == []
    assert holds["hold_hints"]


def test_verified_observation_still_holds() -> None:
    issue = {"body_redacted": "Fix src/a.py."}
    arch = ownership.derive_holds(
        issue, {"observed": {"decision": "M-ANS-MEM-02", "held": "leave the entity held"}}
    )
    assert arch["architecture_hold"] is True
    contract = ownership.derive_holds(
        issue, {"observed": {"contract_hold": True, "contract": "DEC-RC-093"}}
    )
    assert contract["contract_holds"] == ["DEC-RC-093"]


def test_unit_keyed_observation_holds_only_its_own_unit() -> None:
    issue = {"body_redacted": "| M-1 | held | \n| M-3 | patch |"}
    verification = {
        "observed": {"M-1": {"contract_hold": True, "contract": "DEC-RC-093"}, "M-3": {}}
    }
    assert ownership.derive_holds(issue, verification)["contract_holds"] == []
    assert ownership.derive_holds(issue, verification, text="M-1 held")["contract_holds"] == [
        "DEC-RC-093"
    ]
    assert ownership.derive_holds(issue, verification, text="M-3 patch")["contract_holds"] == []


def test_dry_run_converge_plan_mutates_nothing(tmp_path: Path) -> None:
    """Default and dry-run Converge never call GitHub."""
    plan = converge_run.run_converge([], {}, intent="converge", dry_run=True)
    assert plan["mutated"] is False
    assert json.loads(json.dumps(plan))["completeness"]["status"] == "REPORT_ALLOWED"


# --- Unverified issues are remaining work, never a completed Converge -------------

BLOCKER = {"name": "no owner", "owner": "founder", "unblock_action": "name one"}


def test_converge_with_unverified_issues_is_incomplete() -> None:
    """Found by the live read-only qualification: zero verification reported COMPLETE."""
    rows = [
        {"id": ISSUE_A, "number": 1, "repo": "acme/app", "state": "open", "body": "bug"},
        {"id": ISSUE_B, "number": 2, "repo": "acme/app", "state": "open", "body": "bug"},
    ]
    plan = converge_run.run_converge(rows, {}, intent="converge", dry_run=False)
    assert {m["next_action"] for c in plan["clusters"] for m in c["members"]} == {"report"}
    assert plan["completeness"]["status"] == "INCOMPLETE_CONVERGE"
    assert plan["completeness"]["reason"] == "unverified"
    assert plan["completeness"]["outstanding"] == [ISSUE_A, ISSUE_B]
    # Diagnose and previews still only report.
    preview = converge_run.run_converge(rows, {}, intent="converge", dry_run=True)
    assert preview["completeness"]["status"] == "REPORT_ALLOWED"


def test_converge_with_every_member_drained_is_complete() -> None:
    members = [
        {"id": ISSUE_A, "next_action": "leave_standing"},
        {"id": ISSUE_B, "next_action": "ask_human", "verification": {"blocker": BLOCKER}},
    ]
    clusters = _plan(members, automatable=False, next_action="ask_human")["clusters"]
    assert converge_action.converge_complete(clusters, {})["status"] == "COMPLETE"


def test_held_cluster_still_owes_its_verified_patch_member() -> None:
    """Codex P2 on #2108: a non-automatable cluster cannot hide a CODEBASE patch."""
    members = [
        {"id": ISSUE_A, "next_action": "patch", "verdict": "exists"},
        {"id": ISSUE_B, "next_action": "ask_human", "verification": {"blocker": BLOCKER}},
    ]
    clusters = _plan(members, automatable=False, next_action="patch")["clusters"]
    verdict = converge_action.converge_complete(clusters, {})
    assert verdict["status"] == "INCOMPLETE_CONVERGE"
    assert verdict["outstanding"] == [ISSUE_A]
    done = converge_action.converge_complete(clusters, {ISSUE_A: {"landed_pr": "acme/app#9"}})
    assert done["status"] == "COMPLETE"
