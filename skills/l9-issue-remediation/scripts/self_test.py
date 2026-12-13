#!/usr/bin/env python3
"""Behavioral contract tests for l9-issue-remediation. Stdlib only."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[3]
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
REFS = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "references").glob("*.md")}

sys.path.insert(0, str(ROOT / "scripts"))
import close_resolved_issue  # noqa: E402
import cluster_rank  # noqa: E402
import converge_action  # noqa: E402
import issue_ingest  # noqa: E402
import open_issues_gate  # noqa: E402
import ownership  # noqa: E402
import post_issue_comment  # noqa: E402
import pr_landing  # noqa: E402
import secret_redact  # noqa: E402

TIP = "a" * 40


def _confirmation(issue: str, sha: str = TIP) -> dict:
    return {
        "issue": issue,
        "default_branch_sha": sha,
        "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
        "defect_gone": True,
        "observed": {"revision": "6fa635d", "version": "0.18.0"},
    }


def _fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def _row(
    number: int,
    owner: str | None = None,
    repo: str = "Quantum-L9/a",
    severity: str = "low",
    links: tuple[str, ...] = (),
    **extra: object,
) -> dict:
    row = {
        "id": f"{repo}#{number}",
        "repo": repo,
        "severity": severity,
        "linked_issues": list(links),
        "updated_at": extra.pop("updated_at", "2026-08-01T00:00:00Z"),
    }
    if owner is not None:
        row["ownership"] = owner
    row.update(extra)
    return row


def test_close_gates() -> None:
    try:
        close_resolved_issue.validate_close(
            ownership="HUMAN",
            status="fixed",
            reason=None,
            merged_pr=None,
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/a#1",
        )
        _fail("HUMAN close without proof should be blocked")
    except SystemExit as exc:
        if "evidence" not in str(exc) and "HUMAN/EXTERNAL" not in str(exc):
            _fail(f"unexpected HUMAN block: {exc}")

    try:
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="partial",
            reason=None,
            merged_pr="https://github.com/Quantum-L9/a/pull/1 Quantum-L9/a#1",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/a#1",
            merged=True,
        )
        _fail("partial status must not close")
    except SystemExit as exc:
        if "fixed" not in str(exc):
            _fail(f"unexpected partial block: {exc}")

    reason = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason=None,
        merged_pr="https://github.com/Quantum-L9/a/pull/9 Fixes Quantum-L9/a#1",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/a#1",
        merged=True,
        current_code_confirmation=_confirmation("Quantum-L9/a#1"),
        observed_default_branch_sha=TIP,
    )
    if reason != "already-fixed":
        _fail(f"merged-PR close reason={reason!r}")

    reason = close_resolved_issue.validate_close(
        ownership="HUMAN",
        status="fixed",
        reason="superseded",
        merged_pr="https://github.com/Quantum-L9/a/pull/9 Fixes Quantum-L9/a#1",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/a#1",
        merged=True,
    )
    if reason != "superseded":
        _fail(f"HUMAN superseded reason={reason!r}")

    reason = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="not-reproducible",
        merged_pr=None,
        commit=None,
        proof="ran named command for Quantum-L9/a#1; defect absent",
        on_pr=None,
        issue="Quantum-L9/a#1",
        disproof_verified=True,
    )
    if reason != "not-reproducible":
        _fail(f"not-reproducible reason={reason!r}")

    try:
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr=None,
            commit=None,
            proof="unverified",
            on_pr=None,
            issue="Quantum-L9/a#1",
        )
        _fail("unverified nonempty proof must not close")
    except SystemExit:
        pass

    try:
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr=None,
            commit=None,
            proof=None,
            on_pr="https://github.com/example/repo/pull/1",
            issue="Quantum-L9/a#1",
        )
        _fail("open PR must not close")
    except SystemExit:
        pass

    if close_resolved_issue.diagnose_may_close(
        ownership="CODEBASE",
        status="fixed",
        reason=None,
        merged_pr=None,
        commit=None,
        proof="unverified",
        on_pr=None,
        issue="Quantum-L9/a#1",
    ):
        _fail("Diagnose must refuse a weak close")

    if (
        close_resolved_issue.classify_reproduction(
            reproduced=False, missing_condition="host context"
        )
        != "unresolved"
    ):
        _fail("missing conditions must stay unresolved")
    if close_resolved_issue.classify_reproduction(reproduced=False, intermittent=True) != (
        "unresolved"
    ):
        _fail("intermittent failures must stay unresolved")
    if (
        close_resolved_issue.classify_reproduction(reproduced=False, path_inaccessible=True)
        != "unresolved"
    ):
        _fail("inaccessible paths must stay unresolved")


def test_cluster_rank_shared_cause_first() -> None:
    shared = {
        "verdict": "exists",
        "inspected_paths": ["scripts/shared.py"],
        "owning_repo": "Quantum-L9/a",
        "repair_requires_workflow_edit": False,
        "tip_sha": TIP,
        "observed": {"path": "scripts/shared.py"},
        "existing_paths": ["scripts/shared.py"],
    }
    issues = [
        _row(
            1,
            "CODEBASE",
            links=("Quantum-L9/a#2",),
            repo="Quantum-L9/a",
            verification=dict(shared),
        ),
        _row(
            2,
            "CODEBASE",
            links=("Quantum-L9/a#1",),
            repo="Quantum-L9/a",
            verification=dict(shared),
        ),
        _row(9, "CODEBASE", repo="Quantum-L9/c", updated_at="2026-01-01T00:00:00Z"),
    ]
    clusters = cluster_rank.cluster_issues(issues)
    if not clusters:
        _fail("expected clusters")
    top = clusters[0]
    if top.get("issue_count") != 2:
        _fail(
            f"shared-cause cluster should rank first among equal severity: {json.dumps(clusters)}"
        )
    if set(top.get("issues") or []) != {"Quantum-L9/a#1", "Quantum-L9/a#2"}:
        _fail(f"top cluster issues unexpected: {top}")


def test_pr_landing() -> None:
    issue = "Quantum-L9/demo#5"
    matching = [
        {
            "number": 12,
            "body": "Fixes #5\n\nIssue remediator",
            "createdAt": "2026-08-01T00:00:00Z",
            "url": "https://github.com/Quantum-L9/demo/pull/12",
            "headRefName": "feat/fix-5",
            "repo": "Quantum-L9/demo",
        },
        {
            "number": 20,
            "body": "unrelated",
            "createdAt": "2026-08-20T00:00:00Z",
            "url": "https://github.com/Quantum-L9/demo/pull/20",
            "headRefName": "feat/other",
            "repo": "Quantum-L9/demo",
        },
    ]
    decision = pr_landing.decide_landing(issue, matching)
    if decision.get("action") != "push_existing" or decision.get("pr") != 12:
        _fail(f"matching open PR should win: {decision}")
    if decision.get("make_pr") is not False:
        _fail("existing PR must not force make pr")

    newest_only = [
        {
            "number": 20,
            "body": "unrelated",
            "createdAt": "2026-08-20T00:00:00Z",
            "headRefName": "feat/other",
            "repo": "Quantum-L9/demo",
        },
        {
            "number": 11,
            "body": "older",
            "createdAt": "2026-08-01T00:00:00Z",
            "headRefName": "feat/old",
            "repo": "Quantum-L9/demo",
        },
    ]
    landed = pr_landing.decide_landing(issue, newest_only)
    if landed.get("action") != "first_pr" or landed.get("base") != "origin/main":
        _fail(f"unmatched PRs must open against origin/main: {landed}")
    if landed.get("action") == "stack_new":
        _fail(f"must not stack onto the newest unrelated PR: {landed}")

    stacked = pr_landing.decide_landing(
        issue,
        newest_only,
        depends_on={"number": 11, "headRefName": "feat/parent", "unmerged": True},
    )
    if stacked.get("action") != "stack_new" or stacked.get("base_pr") != 11:
        _fail(f"genuine unmerged parent may stack: {stacked}")

    first = pr_landing.decide_landing(issue, [])
    if first.get("action") != "first_pr" or first.get("base") != "origin/main":
        _fail(f"empty open PRs should first_pr origin/main: {first}")

    if pr_landing.pr_matches_issue({"body": "Fixes #50", "repo": "Quantum-L9/demo"}, issue, None):
        _fail("#50 must not match issue #5")
    if pr_landing.pr_matches_issue(
        {"body": "Fixes #9; unrelated discussion #5", "repo": "Quantum-L9/demo"},
        issue,
        None,
    ):
        _fail("unrelated closing keyword plus bare mention must not match")
    if pr_landing.pr_matches_issue({"body": "Fixes #5"}, issue, None):
        _fail("Fixes #5 must not match when the pull request repository is unknown")
    if pr_landing.pr_matches_issue(
        {"body": "Fixes #9; see Quantum-L9/demo#5", "repo": "Quantum-L9/demo"},
        issue,
        None,
    ):
        _fail("a repository-qualified mention must not match a PR that closes another issue")
    if pr_landing.pr_matches_issue(
        {"body": "unrelated", "files": ["shared.py"]}, issue, ["shared.py"]
    ):
        _fail("file overlap alone must not match")


def test_open_issues_gate() -> None:
    diagnose = open_issues_gate.may_chain_pr_remediation(0, "diagnose")
    if diagnose.get("chain") is not False:
        _fail("Diagnose must never chain")
    blocked = open_issues_gate.may_chain_pr_remediation(2, "converge")
    if blocked.get("chain"):
        _fail(f"open issues with no created PRs must not chain: {blocked}")
    created = open_issues_gate.may_chain_pr_remediation(
        1, "converge", created_prs=1, leftover_only=True
    )
    if not created.get("chain"):
        _fail(f"created PRs must be allowed to chain while leftovers remain: {created}")
    still_open = open_issues_gate.may_chain_pr_remediation(1, "converge", created_prs=1)
    if still_open.get("chain"):
        _fail(f"created PRs must not chain while automatable issues remain: {still_open}")
    ok = open_issues_gate.may_chain_pr_remediation(0, "converge")
    if not ok.get("chain") or ok.get("status") != "CHAIN_PR_REMEDIATION":
        _fail(f"complete empty inventory may chain: {ok}")
    partial = open_issues_gate.may_chain_pr_remediation(0, "converge", inventory_complete=False)
    if partial.get("chain"):
        _fail("partial inventory must not chain")
    errored = open_issues_gate.may_chain_pr_remediation(
        0, "converge", errors=["BLOCKED: inaccessible repository"]
    )
    if errored.get("chain"):
        _fail("errored inventory must not chain")


def test_comment_sends_user_agent() -> None:
    src = (ROOT / "scripts" / "post_issue_comment.py").read_text(encoding="utf-8")
    if "User-Agent" not in src or "Quantum-L9-l9-issue-remediation" not in src:
        _fail("post_issue_comment.py must send the skill User-Agent")


def test_skill_defaults() -> None:
    for needle in (
        "max_clusters_per_invoke: all",
        "make_pr: true",
        "close_resolved: true",
        "close_now_same_turn: true",
        "verify_before_trust: true",
        "max_autonomy: until_human_blocker",
        "recommend_letter: A",
        "issue-verify.md",
        "human-blocker-mcq.md",
        "pr-landing.md",
        "close_resolved_issue.py",
        "version: 1.7.0",
        "converge_action.py",
        "converge_run.py",
    ):
        if needle not in SKILL:
            _fail(f"SKILL.md missing required string: {needle!r}")
    if "Recreate the live issue" not in REFS["issue-verify.md"]:
        _fail("issue-verify.md must recreate the live issue")
    if "**A) [RECOMMENDED]**" not in REFS["human-blocker-mcq.md"]:
        _fail("human-blocker-mcq.md must keep recommended A")
    if "Sticky cluster ≤ 1" in REFS["validation-checklist.md"]:
        _fail("validation-checklist still requires sticky ≤ 1")


def test_counterexamples() -> None:
    labeled = issue_ingest.ingest_rows(
        "Quantum-L9/a", [{"number": 1, "labels": ["P0"], "title": "defect"}]
    )
    if labeled[0]["severity"] != "critical":
        _fail(f"string severity labels must classify as critical: {labeled[0]}")

    exposed = issue_ingest.ingest_rows(
        "Quantum-L9/Cursor-Governance",
        [
            {
                "number": 2075,
                "labels": [],
                "title": (
                    "Agent printed a secret value (TF_VAR_hcloud_token) while "
                    "listing Infisical secrets: case-sensitive redaction filter"
                ),
            }
        ],
    )
    if exposed[0]["severity"] == "low":
        _fail("#2075 title must not classify as low")

    unknown = cluster_rank.cluster_issues([_row(1)])
    if unknown[0]["automatable"]:
        _fail("unknown ownership must not be automatable")

    ci = cluster_rank.cluster_issues([_row(1, "CI_PIPELINE")])
    if ci[0]["automatable"]:
        _fail("CI_PIPELINE ownership must not be automatable")

    linked = cluster_rank.cluster_issues(
        [
            _row(1, "HUMAN", links=("Quantum-L9/b#2",)),
            _row(2, "EXTERNAL", repo="Quantum-L9/b"),
        ]
    )
    if any(cluster["automatable"] for cluster in linked):
        _fail("linked HUMAN and EXTERNAL issues across repositories must not be automatable")

    ranked = cluster_rank.cluster_issues(
        [
            _row(1, "CODEBASE", links=("Quantum-L9/a#2",)),
            _row(2, "CODEBASE"),
            _row(3, "CODEBASE", severity="critical"),
        ]
    )
    if ranked[0]["severity"] != "critical":
        _fail(f"singleton critical cluster must outrank two linked low issues: {ranked}")

    before = cluster_rank.cluster_issues([_row(1), _row(2)])
    remaining_id = next(c["id"] for c in before if c["issues"] == ["Quantum-L9/a#2"])
    after = cluster_rank.cluster_issues([_row(2)])
    if after[0]["id"] != remaining_id:
        _fail(
            "cluster id must stay stable after unrelated removal: "
            f"{remaining_id} vs {after[0]['id']}"
        )

    redacted = secret_redact.redact_secrets("Authorization: Bearer SYNTHETIC_TEST_VALUE")
    if "SYNTHETIC_TEST_VALUE" in redacted:
        _fail("bearer-shaped value must be redacted")

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "issues.json"
        path.write_text(
            json.dumps(
                {
                    "repo_count": 1,
                    "errors": ["BLOCKED: inaccessible repository"],
                    "issue_count": 0,
                    "issues": [],
                    "complete": False,
                }
            ),
            encoding="utf-8",
        )
        try:
            open_issues_gate._count_from_issues_json(path)
            _fail("failed inventory with errors must not be treated as empty")
        except SystemExit:
            pass
        if (
            open_issues_gate.inventory_refusal(
                {
                    "errors": ["BLOCKED: inaccessible repository"],
                    "issue_count": 0,
                    "issues": [],
                }
            )
            != "inventory_errors"
        ):
            _fail("inventory errors must refuse an empty reading")


def test_extra_cases() -> None:
    mixed = cluster_rank.cluster_issues(
        [
            _row(1, "HUMAN", links=("Quantum-L9/a#2",)),
            _row(2, "CODEBASE"),
        ]
    )
    human = next(cluster for cluster in mixed if cluster["ownership"] == "HUMAN")
    if human["automatable"]:
        _fail(f"mixed HUMAN plus CODEBASE must stay non-automatable: {mixed}")

    ingested = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [{"number": 8, "labels": [{"name": "bug"}], "title": "friction"}],
        comments_by_number={
            8: [{"id": 1, "body": "seen again on retry", "user": {"login": "bot"}}]
        },
    )
    comments = ingested[0].get("comments") or []
    if not comments or comments[0]["body"] != "seen again on retry":
        _fail(f"comment ingestion must keep comment bodies: {ingested}")

    if issue_ingest.page_complete([100], 100):
        _fail("a count equal to the requested limit must stay incomplete")
    if not issue_ingest.page_complete([100, 3], 100):
        _fail("a short following page must be complete")

    body = (
        "## l9-issue-remediation unblock\n"
        "<!-- l9-issue-remediation: cluster=c; cycle=1; status=fixed -->"
    )
    if not post_issue_comment.comment_already_posted([body], body):
        _fail("identical breadcrumb retry must be detected")
    if post_issue_comment.comment_already_posted(["other"], body):
        _fail("a different comment must not count as a duplicate")

    if not pr_landing.pr_matches_issue(
        {"body": "Fixes #5", "repo": "Quantum-L9/demo"}, "Quantum-L9/demo#5", None
    ):
        _fail("exact issue identity must match")
    if pr_landing.pr_matches_issue(
        {"body": "Fixes #5", "repo": "Quantum-L9/other"}, "Quantum-L9/demo#5", None
    ):
        _fail("identity match must stay in the same repository")


def test_activation_cases() -> None:
    unlabeled = {
        "id": "Quantum-L9/a#82",
        "repo": "Quantum-L9/a",
        "title": "Factory semantic-compiler pin cannot reproduce locks",
        "body": "scripts/birth-runner/semantic-compiler.pin.json admits one engine",
        "labels": [],
        "ownership": "UNKNOWN",
        "severity": "low",
        "linked_issues": [],
        "updated_at": "2026-08-01T00:00:00Z",
        "verification": {
            "verdict": "already-fixed",
            "issue": "Quantum-L9/a#82",
            "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "defect_gone": True,
            "tip_sha": TIP,
            "observed": {"revision": "6fa635d"},
            "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
        },
    }
    clusters = cluster_rank.cluster_issues([unlabeled])
    if unlabeled["ownership"] != "CODEBASE" or not clusters[0]["automatable"]:
        _fail(f"unlabeled source bug must become automatable after verification: {unlabeled}")

    workflow = {
        "id": "Quantum-L9/a#83",
        "repo": "Quantum-L9/a",
        "title": "engine-resolved target binding",
        "body": (
            "see .github/workflows/repo-birth-dispatch.yml and "
            "scripts/birth-runner/product_resolution.py"
        ),
        "labels": [],
        "ownership": "CI_PIPELINE",
        "severity": "low",
        "linked_issues": [],
        "updated_at": "2026-08-01T00:00:00Z",
        "verification": {
            "verdict": "already-fixed",
            "issue": "Quantum-L9/a#83",
            "inspected_paths": ["scripts/birth-runner/product_resolution.py"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "defect_gone": True,
            "tip_sha": TIP,
            "observed": {"path": "scripts/birth-runner/product_resolution.py"},
            "existing_paths": ["scripts/birth-runner/product_resolution.py"],
        },
    }
    workflow_clusters = cluster_rank.cluster_issues([workflow])
    if workflow["ownership"] != "CODEBASE" or not workflow_clusters[0]["automatable"]:
        _fail(f"workflow mention with a source defect must stay CODEBASE: {workflow}")

    ci_edit = dict(workflow)
    ci_edit["id"] = "Quantum-L9/a#90"
    ci_edit["verification"] = {
        "verdict": "exists",
        "issue": "Quantum-L9/a#90",
        "inspected_paths": [".github/workflows/ci.yml"],
        "repair_requires_workflow_edit": True,
        "owning_repo": "Quantum-L9/a",
        "tip_sha": TIP,
        "observed": {"path": ".github/workflows/ci.yml"},
        "existing_paths": [".github/workflows/ci.yml"],
    }
    ci_clusters = cluster_rank.cluster_issues([ci_edit])
    if ci_edit["ownership"] != "CI_PIPELINE" or ci_clusters[0]["automatable"]:
        _fail("a repair that must edit workflows must stay CI_PIPELINE")

    named = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="already-fixed",
        merged_pr="merged pull request names the repair (#82) Quantum-L9/a#82",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/a#82",
        merged=True,
        current_code_confirmation=_confirmation("Quantum-L9/a#82"),
        observed_default_branch_sha=TIP,
    )
    if named != "already-fixed":
        _fail("merged PR that names the issue with confirmation must close")

    if (
        converge_action.next_action(
            {
                "verdict": "exists",
                "ownership": "CODEBASE",
                "automatable": True,
            }
        )
        != "patch"
    ):
        _fail("exists codebase issue must patch")
    incomplete = converge_action.converge_complete(
        [{"id": "cluster-1", "automatable": True, "verdict": "exists"}],
        {},
    )
    if incomplete.get("status") != "INCOMPLETE_CONVERGE":
        _fail("report-only automatable exists issues must be incomplete")


def test_stale_pack_is_refused() -> None:
    ownership.refuse_stale_pack(ROOT / "SKILL.md")
    with tempfile.TemporaryDirectory() as tmp:
        stale = Path(tmp) / "SKILL.md"
        stale.write_text("version: 1.6.0\n", encoding="utf-8")
        try:
            ownership.refuse_stale_pack(stale)
            _fail("stale pack version 1.6.0 must be refused")
        except SystemExit as exc:
            if "stale pack" not in str(exc):
                _fail(f"unexpected stale pack refusal: {exc}")


def main() -> int:
    test_close_gates()
    test_cluster_rank_shared_cause_first()
    test_pr_landing()
    test_open_issues_gate()
    test_comment_sends_user_agent()
    test_skill_defaults()
    test_counterexamples()
    test_extra_cases()
    test_activation_cases()
    test_stale_pack_is_refused()
    print("PASS: l9-issue-remediation self_test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
