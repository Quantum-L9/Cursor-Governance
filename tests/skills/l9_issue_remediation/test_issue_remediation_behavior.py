"""Behavioral tests for the repaired l9-issue-remediation modules."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "skills" / "l9-issue-remediation" / "scripts"))

import close_resolved_issue  # noqa: E402
import cluster_rank  # noqa: E402
import converge_action  # noqa: E402
import issue_ingest  # noqa: E402
import open_issues_gate  # noqa: E402
import post_issue_comment  # noqa: E402
import pr_landing  # noqa: E402
import secret_redact  # noqa: E402

TIP = "c" * 40


def _confirmation(issue: str, sha: str = TIP, **extra: object) -> dict:
    payload = {
        "issue": issue,
        "default_branch_sha": sha,
        "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
        "defect_gone": True,
        "observed": {"revision": "6fa635d", "version": "0.18.0"},
    }
    payload.update(extra)
    return payload


def _row(
    number: int,
    owner: str | None = None,
    repo: str = "Quantum-L9/a",
    severity: str = "low",
    links: tuple[str, ...] = (),
    **extra: object,
) -> dict:
    row: dict = {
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


def test_string_severity_labels_are_critical() -> None:
    rows = issue_ingest.ingest_rows(
        "Quantum-L9/a", [{"number": 1, "labels": ["P0"], "title": "defect"}]
    )
    assert rows[0]["severity"] == "critical"


def test_object_severity_labels_are_critical() -> None:
    rows = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [{"number": 1, "labels": [{"name": "P0"}], "title": "defect"}],
    )
    assert rows[0]["severity"] == "critical"


def test_issue_2075_is_not_low() -> None:
    rows = issue_ingest.ingest_rows(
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
    assert rows[0]["severity"] != "low"
    assert rows[0]["severity"] == "critical"
    assert rows[0]["credential_exposure"] is True


def test_unknown_ownership_is_not_automatable() -> None:
    clusters = cluster_rank.cluster_issues([_row(1)])
    assert clusters[0]["automatable"] is False
    assert clusters[0]["ownership"] == "UNKNOWN"


def test_ci_pipeline_is_not_automatable() -> None:
    clusters = cluster_rank.cluster_issues([_row(1, "CI_PIPELINE")])
    assert clusters[0]["automatable"] is False


def test_linked_human_and_external_are_not_automatable() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(1, "HUMAN", links=("Quantum-L9/b#2",)),
            _row(2, "EXTERNAL", repo="Quantum-L9/b"),
        ]
    )
    assert all(cluster["automatable"] is False for cluster in clusters)


def test_mixed_human_and_codebase_is_not_automatable() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(1, "HUMAN", links=("Quantum-L9/a#2",)),
            _row(2, "CODEBASE"),
        ]
    )
    human = next(cluster for cluster in clusters if cluster["ownership"] == "HUMAN")
    assert human["automatable"] is False
    assert human["ownership"] == "HUMAN"


def test_singleton_critical_outranks_linked_low() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(1, "CODEBASE", links=("Quantum-L9/a#2",)),
            _row(2, "CODEBASE"),
            _row(3, "CODEBASE", severity="critical"),
        ]
    )
    assert clusters[0]["severity"] == "critical"
    assert clusters[0]["issues"] == ["Quantum-L9/a#3"]


def test_cluster_id_stays_stable_after_unrelated_removal() -> None:
    before = cluster_rank.cluster_issues([_row(1), _row(2)])
    remaining = next(c["id"] for c in before if c["issues"] == ["Quantum-L9/a#2"])
    after = cluster_rank.cluster_issues([_row(2)])
    assert after[0]["id"] == remaining
    assert remaining.startswith("cluster-")


def test_unverified_proof_does_not_close() -> None:
    with pytest.raises(SystemExit):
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


def test_open_pr_does_not_close() -> None:
    with pytest.raises(SystemExit):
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


def test_diagnose_refuses_weak_close() -> None:
    assert (
        close_resolved_issue.diagnose_may_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr=None,
            commit=None,
            proof="unverified",
            on_pr=None,
            issue="Quantum-L9/a#1",
        )
        is False
    )


def test_unrelated_keyword_plus_mention_does_not_match() -> None:
    assert (
        pr_landing.pr_matches_issue(
            {"body": "Fixes #9; unrelated discussion #5", "repo": "Quantum-L9/a"},
            "Quantum-L9/a#5",
            None,
        )
        is False
    )


def test_issue_number_boundary() -> None:
    assert (
        pr_landing.pr_matches_issue(
            {"body": "Fixes #50", "repo": "Quantum-L9/a"}, "Quantum-L9/a#5", None
        )
        is False
    )
    assert (
        pr_landing.pr_matches_issue(
            {"body": "Fixes #5", "repo": "Quantum-L9/a"}, "Quantum-L9/a#5", None
        )
        is True
    )
    assert pr_landing.pr_matches_issue({"body": "Fixes #5"}, "Quantum-L9/a#5", None) is False
    assert (
        pr_landing.pr_matches_issue(
            {"body": "Fixes #9; see Quantum-L9/a#5", "repo": "Quantum-L9/a"},
            "Quantum-L9/a#5",
            None,
        )
        is False
    )


def test_file_overlap_alone_does_not_match() -> None:
    assert (
        pr_landing.pr_matches_issue(
            {"body": "unrelated", "files": ["shared.py"]},
            "Quantum-L9/a#5",
            ["shared.py"],
        )
        is False
    )


def test_unmatched_landing_opens_against_origin_main() -> None:
    decision = pr_landing.decide_landing(
        "Quantum-L9/a#5",
        [{"number": 20, "body": "unrelated", "createdAt": "2026-08-20T00:00:00Z"}],
    )
    assert decision["action"] == "first_pr"
    assert decision["base"] == "origin/main"


def test_bearer_value_is_redacted() -> None:
    redacted = secret_redact.redact_secrets("Authorization: Bearer SYNTHETIC_TEST_VALUE")
    assert "SYNTHETIC_TEST_VALUE" not in redacted


def test_failed_inventory_is_not_empty(tmp_path: Path) -> None:
    path = tmp_path / "issues.json"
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
    with pytest.raises(SystemExit):
        open_issues_gate._count_from_issues_json(path)
    assert (
        open_issues_gate.inventory_refusal(
            {"errors": ["BLOCKED: inaccessible repository"], "issue_count": 0}
        )
        == "inventory_errors"
    )


def test_partial_inventory_with_errors_is_not_handoff_eligible() -> None:
    decision = open_issues_gate.may_chain_pr_remediation(
        0,
        "converge",
        inventory_complete=False,
        errors=["BLOCKED: inaccessible repository"],
        created_prs=1,
    )
    assert decision["chain"] is False
    assert decision["status"] == "PARTIAL_INVENTORY"


def test_comment_ingestion_keeps_bodies() -> None:
    rows = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [{"number": 8, "labels": [{"name": "bug"}], "title": "friction"}],
        comments_by_number={8: [{"id": 1, "body": "friction still present"}]},
    )
    assert rows[0]["comments_fetched"] is True
    assert rows[0]["comments"][0]["body"] == "friction still present"


def test_comment_retry_is_idempotent() -> None:
    body = (
        "## l9-issue-remediation unblock\n"
        "<!-- l9-issue-remediation: cluster=c; cycle=1; status=fixed -->"
    )
    assert post_issue_comment.comment_already_posted([body], body) is True
    assert post_issue_comment.comment_already_posted(["different"], body) is False


def test_created_prs_may_chain_while_leftovers_remain() -> None:
    decision = open_issues_gate.may_chain_pr_remediation(
        3, "converge", created_prs=2, leftover_only=True
    )
    assert decision["chain"] is True
    blocked = open_issues_gate.may_chain_pr_remediation(3, "converge", created_prs=2)
    assert blocked["chain"] is False
    diagnose = open_issues_gate.may_chain_pr_remediation(0, "diagnose", created_prs=2)
    assert diagnose["chain"] is False


def test_names_issue_flag_does_not_bypass_identity() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr="https://github.com/Quantum-L9/a/pull/9",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/a#1",
            merged=True,
            names_issue=True,
            addresses_issue=True,
        )


def test_addresses_issue_flag_does_not_close_on_proof_text() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr=None,
            commit=None,
            proof="fixed Quantum-L9/a#1",
            on_pr=None,
            issue="Quantum-L9/a#1",
            addresses_issue=True,
        )


def test_merged_pr_must_address_the_issue() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr="merged https://github.com/Quantum-L9/a/pull/9 for Quantum-L9/a#1",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/a#1",
            merged=True,
        )
    named_without_keyword = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="already-fixed",
        merged_pr="merged https://github.com/Quantum-L9/a/pull/9 names (#1)",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/a#1",
        merged=True,
        current_code_confirmation=_confirmation("Quantum-L9/a#1"),
        observed_default_branch_sha=TIP,
    )
    assert named_without_keyword == "already-fixed"
    reason = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="already-fixed",
        merged_pr="merged https://github.com/Quantum-L9/a/pull/9 Fixes #1",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/a#1",
        merged=True,
        current_code_confirmation=_confirmation("Quantum-L9/a#1"),
        observed_default_branch_sha=TIP,
    )
    assert reason == "already-fixed"


def test_missing_completeness_flag_is_refused() -> None:
    assert (
        open_issues_gate.inventory_refusal({"issue_count": 0, "issues": [], "errors": []})
        == "inventory_incomplete"
    )


def test_severity_tokens_do_not_match_inside_words() -> None:
    assert issue_ingest._severity(["bug"], "highlight the parser output") != "high"
    assert issue_ingest._severity(["bug"], "noncritical display glitch") != "critical"
    assert issue_ingest._severity(["P0"], "defect") == "critical"


def test_comment_workflow_mention_does_not_reclassify_bug() -> None:
    import ownership

    assert (
        ownership.classify_ownership(
            {
                "title": "parser crash",
                "labels": ["bug"],
                "body": "",
                "comments": [{"body": "also see .github/workflows/ci.yml"}],
            }
        )
        == "CODEBASE"
    )


def test_changed_breadcrumb_is_not_treated_as_duplicate() -> None:
    first = (
        "## l9-issue-remediation unblock\n**Evidence:** a\n"
        "<!-- l9-issue-remediation: cluster=c; cycle=1; status=fixed -->"
    )
    second = (
        "## l9-issue-remediation unblock\n**Evidence:** b\n"
        "<!-- l9-issue-remediation: cluster=c; cycle=1; status=fixed -->"
    )
    assert post_issue_comment.comment_already_posted([first], second) is False
    assert post_issue_comment.comment_already_posted([first], first) is True


def test_comment_listing_pages_until_short() -> None:
    import inspect

    import pack_io

    assert "gh_pages" in inspect.getsource(post_issue_comment._list_comment_bodies)
    source = inspect.getsource(pack_io.gh_pages)
    assert "page" in source
    assert "per_page" in source


def test_refresh_changed_keeps_stable_id() -> None:
    previous = cluster_rank.cluster_issues(
        [
            {
                "id": "Quantum-L9/a#2",
                "repo": "Quantum-L9/a",
                "severity": "low",
                "ownership": "CODEBASE",
                "linked_issues": [],
                "updated_at": "2026-08-01T00:00:00Z",
            }
        ]
    )
    refreshed = cluster_rank.refresh_changed(
        previous,
        [
            {
                "id": "Quantum-L9/a#2",
                "repo": "Quantum-L9/a",
                "severity": "low",
                "ownership": "CODEBASE",
                "linked_issues": [],
                "updated_at": "2026-08-02T00:00:00Z",
            }
        ],
    )
    assert refreshed[0]["id"] == previous[0]["id"]


def test_close_requires_closed_state_after_reread(monkeypatch: pytest.MonkeyPatch) -> None:
    import inspect

    monkeypatch.setattr(close_resolved_issue, "_reread_issue", lambda *_: {"state": "open"})
    monkeypatch.setattr(close_resolved_issue, "_gh_close", lambda *_: None)
    monkeypatch.setattr(post_issue_comment, "post_once", lambda *_: {"duplicate": False})
    with pytest.raises(SystemExit, match="issue remained open after close"):
        close_resolved_issue.close_with_evidence("acme", "app", 1, "body")
    source = inspect.getsource(close_resolved_issue.main)
    assert "close_with_evidence" in source
    assert "observe_merged_pr" in source
    assert "observe_default_branch_commit" in source


def _inventory(path: Path, issues: list[dict], **extra: object) -> Path:
    payload = {
        "complete": True,
        "partial": False,
        "errors": [],
        "issues": issues,
        "issue_count": len(issues),
        "open_issues": len(issues),
    }
    payload.update(extra)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _gate(tmp_path: Path, *args: str) -> tuple[int, dict]:
    import subprocess

    script = REPO / "skills" / "l9-issue-remediation" / "scripts" / "open_issues_gate.py"
    result = subprocess.run(
        [sys.executable, str(script), *args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


def test_count_override_cannot_manufacture_completeness(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(missing),
        "--open-issues",
        "0",
        "--created-prs",
        "1",
    )
    assert code == 2
    assert decision["chain"] is False

    partial = _inventory(
        tmp_path / "partial.json",
        [],
        complete=False,
        partial=True,
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(partial),
        "--open-issues",
        "0",
        "--created-prs",
        "1",
    )
    assert code == 2
    assert decision["chain"] is False

    errored = _inventory(
        tmp_path / "errored.json",
        [],
        complete=False,
        errors=["BLOCKED: inaccessible repository"],
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(errored),
        "--open-issues",
        "0",
        "--created-prs",
        "1",
    )
    assert code == 2
    assert decision["chain"] is False

    complete = _inventory(tmp_path / "complete.json", [])
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(complete),
        "--open-issues",
        "1",
    )
    assert code == 2
    assert decision["reason"] == "count_inconsistent_with_inventory"

    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(complete),
        "--open-issues",
        "0",
    )
    assert code == 0
    assert decision["chain"] is True
    assert decision["reason"] == "open_issues_zero"


def test_corrective_pr_coverage_allows_handoff_without_closing(tmp_path: Path) -> None:
    issue = _row(5, "CODEBASE")
    inventory = _inventory(tmp_path / "open.json", [issue])
    uncovered_code, uncovered = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(inventory),
        "--created-prs",
        "1",
    )
    assert uncovered_code == 2
    assert uncovered["chain"] is False
    assert uncovered["reason"] == "automatable_issues_remain"

    covering = tmp_path / "covering.json"
    covering.write_text(
        json.dumps(
            [
                {
                    "number": 9,
                    "state": "OPEN",
                    "repo": "Quantum-L9/a",
                    "title": "Fix hydration",
                    "body": "Fixes Quantum-L9/a#5",
                    "url": "https://github.com/Quantum-L9/a/pull/9",
                }
            ]
        ),
        encoding="utf-8",
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(inventory),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(covering),
    )
    assert code == 0
    assert decision["chain"] is True
    assert decision["reason"] == "corrective_prs_awaiting_landing"

    unrelated = tmp_path / "unrelated.json"
    unrelated.write_text(
        json.dumps(
            [
                {
                    "number": 10,
                    "state": "OPEN",
                    "repo": "Quantum-L9/a",
                    "title": "Other",
                    "body": "Fixes Quantum-L9/a#99",
                    "url": "https://github.com/Quantum-L9/a/pull/10",
                }
            ]
        ),
        encoding="utf-8",
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(inventory),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(unrelated),
    )
    assert code == 2
    assert decision["chain"] is False

    closed = tmp_path / "closed.json"
    closed.write_text(
        json.dumps(
            [
                {
                    "number": 9,
                    "state": "CLOSED",
                    "repo": "Quantum-L9/a",
                    "title": "Fix hydration",
                    "body": "Fixes Quantum-L9/a#5",
                    "url": "https://github.com/Quantum-L9/a/pull/9",
                }
            ]
        ),
        encoding="utf-8",
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(inventory),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(closed),
    )
    assert code == 2
    assert decision["chain"] is False

    leftovers = _inventory(
        tmp_path / "leftovers.json",
        [_row(8, "HUMAN"), issue],
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(leftovers),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(covering),
        "--leftover-only",
    )
    assert code == 0
    assert decision["chain"] is True

    code, decision = _gate(
        tmp_path,
        "--intent",
        "diagnose",
        "--issues",
        str(inventory),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(covering),
    )
    assert decision["chain"] is False
    assert decision["status"] == "DIAGNOSE_NO_CHAIN"

    partial = _inventory(tmp_path / "partial-cover.json", [issue], complete=False, partial=True)
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(partial),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(covering),
    )
    assert code == 2
    assert decision["chain"] is False


def test_caller_prose_is_not_commit_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    observed = {
        "sha": "a" * 40,
        "commit": {"message": "unrelated maintenance"},
        "html_url": "https://github.com/Quantum-L9/a/commit/" + ("a" * 40),
    }

    def fake_gh(args: list[str]) -> object:
        joined = " ".join(args)
        if joined.endswith("repos/Quantum-L9/a") or joined == "api repos/Quantum-L9/a":
            return {"default_branch": "main"}
        if "/commits/" in joined:
            return observed
        if "/compare/" in joined:
            return {"status": "identical"}
        raise AssertionError(args)

    monkeypatch.setattr(close_resolved_issue, "_gh_json", fake_gh)
    with pytest.raises(SystemExit):
        close_resolved_issue.observe_default_branch_commit(
            ("b" * 40) + " Fixes #1",
            "Quantum-L9/a#1",
        )
    result = close_resolved_issue.observe_default_branch_commit("b" * 40, "Quantum-L9/a#1")
    assert result["names"] is False
    assert result["addresses"] is False
    assert "Fixes #1" not in result["text"]

    with pytest.raises(SystemExit):
        close_resolved_issue.observe_default_branch_commit(
            "https://github.com/Quantum-L9/other/commit/" + ("b" * 40),
            "Quantum-L9/a#1",
        )

    observed["commit"] = {"message": "Fixes #1"}
    mentioned = close_resolved_issue.observe_default_branch_commit("b" * 40, "Quantum-L9/a#1")
    assert mentioned["names"] is True
    assert mentioned["addresses"] is True

    observed["commit"] = {"message": "mentions Quantum-L9/a#1 without a closing keyword"}
    weak = close_resolved_issue.observe_default_branch_commit("b" * 40, "Quantum-L9/a#1")
    assert weak["names"] is True
    assert weak["addresses"] is False


def test_merged_pr_title_and_body_are_observed_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_gh(args: list[str]) -> object:
        if "/commits" in args[1]:
            return [{"commit": {"message": "Repair bug"}}]
        return {
            "state": "closed",
            "merged_at": "2026-12-12T00:00:00Z",
            "title": "Repair hydration (#1)",
            "body": "Names Quantum-L9/a#1 after the defect is gone.",
        }

    monkeypatch.setattr(close_resolved_issue, "_gh_json", fake_gh)
    result = close_resolved_issue.observe_merged_pr(
        "https://github.com/Quantum-L9/a/pull/9",
        "Quantum-L9/a#1",
    )
    assert result["merged"] is True
    assert result["names"] is True
    assert "Repair hydration (#1)" in result["text"]
    assert "Repair bug" in result["text"]

    def failing_gh(args: list[str]) -> object:
        raise SystemExit("BLOCKED: gh lookup failed")

    monkeypatch.setattr(close_resolved_issue, "_gh_json", failing_gh)
    with pytest.raises(SystemExit):
        close_resolved_issue.observe_default_branch_commit("b" * 40, "Quantum-L9/a#1")


def test_foreign_unqualified_close_reference_does_not_name_this_issue() -> None:
    text = "Fixes #5"
    assert close_resolved_issue.evidence_names_issue(text, "Quantum-L9/a#5") is True
    assert (
        close_resolved_issue.evidence_names_issue(
            text, "Quantum-L9/a#5", observed_repo="Quantum-L9/other"
        )
        is False
    )
    assert (
        close_resolved_issue.evidence_addresses_issue(
            text, "Quantum-L9/a#5", observed_repo="Quantum-L9/other"
        )
        is False
    )
    qualified = "Fixes Quantum-L9/a#5"
    assert (
        close_resolved_issue.evidence_addresses_issue(
            qualified, "Quantum-L9/a#5", observed_repo="Quantum-L9/other"
        )
        is True
    )
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr="https://github.com/Quantum-L9/other/pull/19\nFixes #5",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/a#5",
            merged=True,
            observed_repo="Quantum-L9/other",
        )


def test_fully_qualified_issue_url_is_closure_evidence() -> None:
    url = "Fixes https://github.com/Quantum-L9/a/issues/5"
    assert close_resolved_issue.evidence_names_issue(url, "Quantum-L9/a#5") is True
    assert close_resolved_issue.evidence_addresses_issue(url, "Quantum-L9/a#5") is True
    assert (
        close_resolved_issue.evidence_addresses_issue(
            "Fixes https://github.com/Quantum-L9/other/issues/5", "Quantum-L9/a#5"
        )
        is False
    )
    assert (
        close_resolved_issue.evidence_addresses_issue(
            "Fixes https://github.com/Quantum-L9/a/issues/50", "Quantum-L9/a#5"
        )
        is False
    )


def test_rest_page_size_is_clamped_before_completeness() -> None:
    assert issue_ingest.effective_page_size(200) == 100
    assert issue_ingest.effective_page_size(50) == 50
    assert issue_ingest.page_complete([100], 200) is False
    assert issue_ingest.page_complete([40], 200) is True


def test_unmerged_corrective_commit_is_not_closure() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason=None,
            merged_pr=None,
            commit="Fixes Quantum-L9/a#1",
            proof=None,
            on_pr=None,
            issue="Quantum-L9/a#1",
            on_default_branch=False,
            addresses_issue=True,
        )


def _verified(number: int, **extra: object) -> dict:
    row = _row(number, extra.pop("ownership", "UNKNOWN"), **extra)
    return row


def test_unlabeled_source_bug_becomes_automatable_after_verification() -> None:
    row = _verified(
        82,
        title="Factory semantic-compiler pin cannot reproduce locks",
        body="scripts/birth-runner/semantic-compiler.pin.json admits one engine",
        labels=[],
        verification={
            "verdict": "already-fixed",
            "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "defect_gone": True,
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
        },
    )
    assert row["ownership"] == "UNKNOWN"
    clusters = cluster_rank.cluster_issues([row])
    assert row["ownership"] == "CODEBASE"
    assert row["ownership_source"] == "verification"
    assert clusters[0]["automatable"] is True


def test_workflow_mention_with_source_defect_stays_codebase() -> None:
    row = _verified(
        83,
        ownership="CI_PIPELINE",
        title="engine-resolved target binding",
        body=(
            "see .github/workflows/repo-birth-dispatch.yml and "
            "scripts/birth-runner/product_resolution.py"
        ),
        labels=["workflow"],
        verification={
            "verdict": "already-fixed",
            "inspected_paths": ["scripts/birth-runner/product_resolution.py"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "defect_gone": True,
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["scripts/birth-runner/product_resolution.py"],
        },
    )
    clusters = cluster_rank.cluster_issues([row])
    assert row["ownership"] == "CODEBASE"
    assert clusters[0]["automatable"] is True


def test_workflow_edit_stays_ci_pipeline() -> None:
    row = _verified(
        90,
        title="required workflow change",
        body="scripts/birth-runner/product_resolution.py",
        verification={
            "verdict": "exists",
            "inspected_paths": [".github/workflows/ci.yml"],
            "repair_requires_workflow_edit": True,
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": [".github/workflows/ci.yml"],
        },
    )
    clusters = cluster_rank.cluster_issues([row])
    assert row["ownership"] == "CI_PIPELINE"
    assert clusters[0]["automatable"] is False


def test_standing_registry_stays_non_automatable() -> None:
    row = _verified(
        84,
        title="lane registry",
        body="scripts/birth-runner/product_resolution.py",
        labels=["l9-cto-registry"],
        verification={
            "verdict": "exists",
            "inspected_paths": ["scripts/birth-runner/product_resolution.py"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["scripts/birth-runner/product_resolution.py"],
        },
    )
    clusters = cluster_rank.cluster_issues([row])
    assert row["standing"] is True
    assert clusters[0]["automatable"] is False


def test_nightly_findings_stay_non_automatable() -> None:
    row = _verified(
        108,
        title="Nightly findings (Core central scan)",
        body="<!-- l9-nightly-findings -->\nscripts/birth-runner/new_repo.py",
        verification={
            "verdict": "exists",
            "inspected_paths": ["scripts/birth-runner/new_repo.py"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["scripts/birth-runner/new_repo.py"],
        },
    )
    clusters = cluster_rank.cluster_issues([row])
    assert row["standing"] is True
    assert clusters[0]["automatable"] is False


def test_merged_pr_parenthetical_name_with_confirmation_closes() -> None:
    parenthetical = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="already-fixed",
        merged_pr="feat(pins): engine pin 6fa635d (#82)",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/l9-repo-template#82",
        merged=True,
        current_code_confirmation=_confirmation("Quantum-L9/l9-repo-template#82"),
        observed_default_branch_sha=TIP,
    )
    assert parenthetical == "already-fixed"
    reason = close_resolved_issue.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="already-fixed",
        merged_pr="feat(pins): engine pin 6fa635d Fixes #82",
        commit=None,
        proof=None,
        on_pr=None,
        issue="Quantum-L9/l9-repo-template#82",
        merged=True,
        current_code_confirmation=_confirmation("Quantum-L9/l9-repo-template#82"),
        observed_default_branch_sha=TIP,
    )
    assert reason == "already-fixed"


def test_complete_inventory_without_issues_list_is_refused() -> None:
    assert (
        open_issues_gate.inventory_refusal(
            {"complete": True, "partial": False, "errors": [], "open_issues": 0}
        )
        == "inventory_incomplete"
    )


def test_merged_pr_without_confirmation_cannot_close() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            observed_default_branch_sha=TIP,
        )


def test_stale_confirmation_sha_cannot_close() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            current_code_confirmation=_confirmation("Quantum-L9/l9-repo-template#82", sha="d" * 40),
            observed_default_branch_sha=TIP,
        )


def test_confirmation_defect_present_cannot_close() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            current_code_confirmation=_confirmation(
                "Quantum-L9/l9-repo-template#82", defect_gone=False
            ),
            observed_default_branch_sha=TIP,
        )


def test_bare_confirmation_flag_cannot_close() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            current_code_confirmed=True,
            observed_default_branch_sha=TIP,
        )


def test_issue_number_boundary_does_not_match_longer_number() -> None:
    assert close_resolved_issue.evidence_names_issue("repair (#820)", "Quantum-L9/a#82") is False
    assert close_resolved_issue.evidence_names_issue("repair (#82)", "Quantum-L9/a#82") is True


def test_linked_issues_are_fetched_and_clustered() -> None:
    findings = issue_ingest.ingest_rows(
        "Quantum-L9/l9-repo-template",
        [
            {
                "number": 82,
                "labels": [],
                "title": "pin lag",
                "body": "see Quantum-L9/.github#305 and Quantum-L9/l9-semantic-compiler-engine#103",
            }
        ],
    )

    def fetch_issue(repo: str, number: int) -> dict:
        if repo == "Quantum-L9/l9-semantic-compiler-engine" and number == 103:
            return {
                "number": 103,
                "title": "engine pull",
                "body": "",
                "state": "closed",
                "labels": [],
                "pull_request": {"url": "https://example.invalid/pull/103"},
            }
        return {
            "number": number,
            "title": "binding",
            "body": "dependency binding",
            "state": "open",
            "labels": [],
        }

    fetched, errors = issue_ingest.fetch_linked_issues(
        findings,
        fetch_issue=fetch_issue,
        fetch_comments=lambda repo, number: [],
    )
    assert errors == []
    assert findings[0]["linked_pull_requests"] == ["Quantum-L9/l9-semantic-compiler-engine#103"]
    ids = {row["id"] for row in fetched}
    assert "Quantum-L9/.github#305" in ids
    assert "Quantum-L9/l9-semantic-compiler-engine#103" not in ids
    clusters = cluster_rank.cluster_issues(fetched)
    owners = {issue_id: cluster["issues"] for cluster in clusters for issue_id in cluster["issues"]}
    assert "Quantum-L9/.github#305" in owners
    assert "Quantum-L9/l9-repo-template#82" in owners
    assert owners["Quantum-L9/.github#305"] != owners["Quantum-L9/l9-repo-template#82"]


def test_closed_linked_issue_stays_out_of_mutation_queue() -> None:
    findings = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [
            {
                "number": 1,
                "labels": ["bug"],
                "title": "source defect",
                "body": "see Quantum-L9/b#2",
            }
        ],
    )

    def fetch_issue(repo: str, number: int) -> dict:
        return {
            "number": number,
            "title": "already closed",
            "body": "",
            "state": "closed",
            "labels": [],
        }

    fetched, errors = issue_ingest.fetch_linked_issues(
        findings,
        fetch_issue=fetch_issue,
        fetch_comments=lambda repo, number: [],
    )
    assert errors == []
    closed = next(row for row in fetched if row["id"] == "Quantum-L9/b#2")
    assert closed["open_mutation"] is False
    clusters = cluster_rank.cluster_issues(fetched)
    queued = {issue_id for cluster in clusters for issue_id in cluster["issues"]}
    assert "Quantum-L9/b#2" not in queued
    assert "Quantum-L9/a#1" in queued


def test_linked_fetch_error_marks_the_linkage_unreadable() -> None:
    findings = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [{"number": 1, "labels": [], "title": "pin", "body": "see Quantum-L9/b#2"}],
    )

    def fetch_issue(repo: str, number: int) -> dict:
        raise SystemExit("BLOCKED: linked issue fetch failed")

    _fetched, errors = issue_ingest.fetch_linked_issues(
        findings,
        fetch_issue=fetch_issue,
        fetch_comments=lambda repo, number: [],
    )
    assert errors
    assert any("Quantum-L9/b#2" in item for item in errors)
    assert findings[0]["linkage"] == "UNREADABLE"


def test_cross_repo_owner_is_owning_source_not_alphabetical() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(
                1,
                "CODEBASE",
                repo="Quantum-L9/a-consumer",
                links=("Quantum-L9/z-owner#2",),
                verification={
                    "verdict": "exists",
                    "inspected_paths": ["scripts/owner.py"],
                    "repair_requires_workflow_edit": False,
                    "owning_repo": "Quantum-L9/z-owner",
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["scripts/owner.py"],
                },
                body="scripts/owner.py",
            ),
            _row(
                2,
                "CODEBASE",
                repo="Quantum-L9/z-owner",
                verification={
                    "verdict": "exists",
                    "inspected_paths": ["scripts/owner.py"],
                    "repair_requires_workflow_edit": False,
                    "owning_repo": "Quantum-L9/z-owner",
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["scripts/owner.py"],
                },
                body="scripts/owner.py",
            ),
        ]
    )
    shared = next(cluster for cluster in clusters if cluster["issue_count"] == 2)
    assert shared["owner_repo"] == "Quantum-L9/z-owner"
    assert shared["ownership"] == "CROSS_REPO"


def test_next_action_for_exists_codebase_is_patch() -> None:
    assert (
        converge_action.next_action(
            {"verdict": "exists", "ownership": "CODEBASE", "automatable": True}
        )
        == "patch"
    )


def test_next_action_for_already_fixed_82_is_close() -> None:
    assert (
        converge_action.next_action(
            {
                "verdict": "already-fixed",
                "ownership": "CODEBASE",
                "qualifying_evidence": True,
                "current_code_confirmed": True,
            }
        )
        == "close"
    )


def test_report_only_automatable_exists_is_incomplete() -> None:
    result = converge_action.converge_complete(
        [{"id": "cluster-exists", "automatable": True, "verdict": "exists"}],
        {},
    )
    assert result["complete"] is False
    assert result["status"] == "INCOMPLETE_CONVERGE"
    assert result["exit_code"] == 2
    allowed = converge_action.converge_complete(
        [{"id": "cluster-exists", "automatable": True, "verdict": "exists"}],
        {},
        dry_run=True,
    )
    assert allowed["status"] == "REPORT_ALLOWED"


def test_linked_issues_with_different_defects_stay_separate() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(
                82,
                "CODEBASE",
                repo="Quantum-L9/l9-repo-template",
                links=("Quantum-L9/l9-repo-template#83", "Quantum-L9/.github#305"),
                verification={
                    "verdict": "already-fixed",
                    "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
                    "owning_repo": "Quantum-L9/l9-repo-template",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
                },
            ),
            _row(
                83,
                "CODEBASE",
                repo="Quantum-L9/l9-repo-template",
                links=("Quantum-L9/l9-repo-template#82",),
                verification={
                    "verdict": "already-fixed",
                    "inspected_paths": ["scripts/birth-runner/product_resolution.py"],
                    "owning_repo": "Quantum-L9/l9-repo-template",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["scripts/birth-runner/product_resolution.py"],
                },
            ),
            _row(
                305,
                "CODEBASE",
                repo="Quantum-L9/.github",
                verification={
                    "verdict": "already-fixed",
                    "inspected_paths": ["ops/build-seed-payload.js"],
                    "owning_repo": "Quantum-L9/.github",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["ops/build-seed-payload.js"],
                },
            ),
        ]
    )
    assert len(clusters) == 3
    by_issue = {issue_id: cluster for cluster in clusters for issue_id in cluster["issues"]}
    assert by_issue["Quantum-L9/l9-repo-template#82"]["issue_count"] == 1
    assert by_issue["Quantum-L9/l9-repo-template#83"]["issue_count"] == 1
    assert by_issue["Quantum-L9/.github#305"]["issue_count"] == 1
    assert by_issue["Quantum-L9/.github#305"]["owner_repo"] == "Quantum-L9/.github"


def test_linked_issues_with_shared_defect_still_cluster() -> None:
    shared = {
        "verdict": "exists",
        "inspected_paths": ["scripts/shared.py"],
        "owning_repo": "Quantum-L9/a",
        "repair_requires_workflow_edit": False,
        "tip_sha": TIP,
        "observed": {"inspected": True},
        "existing_paths": ["scripts/shared.py"],
    }
    clusters = cluster_rank.cluster_issues(
        [
            _row(1, "CODEBASE", links=("Quantum-L9/a#2",), verification=dict(shared)),
            _row(2, "CODEBASE", verification=dict(shared)),
        ]
    )
    assert len(clusters) == 1
    assert clusters[0]["issue_count"] == 2
    assert clusters[0]["owner_repo"] == "Quantum-L9/a"


def test_cluster_owner_stays_on_member_owning_repository() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(
                305,
                "CODEBASE",
                repo="Quantum-L9/.github",
                verification={
                    "verdict": "exists",
                    "inspected_paths": ["ops/build-seed-payload.js"],
                    "owning_repo": "Quantum-L9/.github",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["ops/build-seed-payload.js"],
                },
            )
        ]
    )
    assert clusters[0]["owner_repo"] == "Quantum-L9/.github"


def test_linked_pull_request_is_recorded_on_every_naming_seed() -> None:
    findings = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [
            {
                "number": 1,
                "labels": [],
                "title": "first",
                "body": "see Quantum-L9/engine#103",
            },
            {
                "number": 2,
                "labels": [],
                "title": "second",
                "body": "also Quantum-L9/engine#103",
            },
        ],
    )

    def fetch_issue(repo: str, number: int) -> dict:
        return {
            "number": number,
            "title": "engine pull",
            "body": "",
            "state": "closed",
            "labels": [],
            "pull_request": {"url": "https://example.invalid/pull/103"},
        }

    issue_ingest.fetch_linked_issues(
        findings,
        fetch_issue=fetch_issue,
        fetch_comments=lambda repo, number: [],
    )
    assert findings[0]["linked_pull_requests"] == ["Quantum-L9/engine#103"]
    assert findings[1]["linked_pull_requests"] == ["Quantum-L9/engine#103"]


def test_shorthand_without_repository_stays_unresolved() -> None:
    rows = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [{"number": 1, "labels": [], "title": "pin", "body": "blocked by SCE#167"}],
    )
    assert "SCE#167" in rows[0]["unresolved_refs"]
    assert "SCE#167" not in rows[0]["linked_issues"]


def test_hold_comment_without_done_criteria_refuses_close() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            current_code_confirmation=_confirmation("Quantum-L9/l9-repo-template#82"),
            observed_default_branch_sha=TIP,
            issue_text="This issue stays open until the pin is admitted.",
        )


def test_confirmation_without_observed_facts_refuses_close() -> None:
    confirmation = _confirmation("Quantum-L9/l9-repo-template#82")
    confirmation.pop("observed")
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            current_code_confirmation=confirmation,
            observed_default_branch_sha=TIP,
        )


def test_missing_inspected_path_refuses_close() -> None:
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_close(
            ownership="CODEBASE",
            status="fixed",
            reason="already-fixed",
            merged_pr="feat(pins): engine pin 6fa635d (#82)",
            commit=None,
            proof=None,
            on_pr=None,
            issue="Quantum-L9/l9-repo-template#82",
            merged=True,
            current_code_confirmation=_confirmation("Quantum-L9/l9-repo-template#82"),
            observed_default_branch_sha=TIP,
            existing_paths=set(),
        )


def test_close_comment_includes_tip_paths_and_observed_facts() -> None:
    text = close_resolved_issue.confirmation_evidence(
        "https://github.com/Quantum-L9/l9-repo-template/pull/87",
        _confirmation("Quantum-L9/l9-repo-template#82"),
    )
    assert TIP in text
    assert "scripts/birth-runner/semantic-compiler.pin.json" in text
    assert "revision=6fa635d" in text
    assert "version=0.18.0" in text


def test_missing_todo_skips_and_existing_without_checkout_is_deferred() -> None:
    import session_ref

    skipped = session_ref.plan_session_ref("Quantum-L9/l9-repo-template", False, None)
    assert skipped["action"] == "skip"
    deferred = session_ref.plan_session_ref("Quantum-L9/.github", True, None)
    assert deferred["action"] == "todo_update_deferred"
    assert deferred["path"] == "TODO.md"


def test_nightly_tracker_stays_standing_and_yields_candidates() -> None:
    row = _verified(
        108,
        title="Nightly findings (Core central scan)",
        body=(
            "<!-- l9-nightly-findings -->\n"
            "- [#73](https://example.invalid/73) `L9-PYTHON-BROAD-EXCEPT` "
            "in `scripts/birth-runner/new_repo.py`\n"
            "- [#74](https://example.invalid/74) `L9-PYTHON-BROAD-EXCEPT` "
            "in `scripts/birth-runner/canonical_ci.py`\n"
        ),
        verification={
            "verdict": "exists",
            "inspected_paths": ["scripts/birth-runner/new_repo.py"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/l9-repo-template",
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["scripts/birth-runner/new_repo.py"],
        },
    )
    clusters = cluster_rank.cluster_issues([row])
    assert row["standing"] is True
    assert clusters[0]["automatable"] is False
    findings = row.get("candidate_findings") or []
    paths = {item["path"] for item in findings}
    assert "scripts/birth-runner/new_repo.py" in paths
    assert "scripts/birth-runner/canonical_ci.py" in paths
    assert all(item["rule"] == "L9-PYTHON-BROAD-EXCEPT" for item in findings)


def test_unclosed_already_fixed_close_is_incomplete() -> None:
    result = converge_action.converge_complete(
        [
            {
                "id": "cluster-close",
                "automatable": True,
                "verdict": "already-fixed",
                "next_action": "close",
            }
        ],
        {},
    )
    assert result["complete"] is False
    assert result["status"] == "INCOMPLETE_CONVERGE"


def test_unclassified_unknown_is_not_leftover_only() -> None:
    assert (
        open_issues_gate.leftover_only_from_payload(
            {"issues": [{"id": "Quantum-L9/a#1", "ownership": "UNKNOWN"}]}
        )
        is False
    )
    standing = {
        "issues": [
            {
                "id": "Quantum-L9/a#84",
                "ownership": "UNKNOWN",
                "ownership_source": "verification",
                "standing": True,
            }
        ]
    }
    assert open_issues_gate.leftover_only_from_payload(standing) is True
    assert open_issues_gate.standing_leftovers(standing) == ["Quantum-L9/a#84"]


def test_authority_revision_survives_redaction() -> None:
    revision = "dcd9d0092740756c19ac681d399bd438409bdc52"
    assert revision in secret_redact.redact_secrets(f"authority_revision {revision}")


def test_blocking_language_raises_low_severity_to_high() -> None:
    row = _verified(
        82,
        title="Factory semantic-compiler pin cannot reproduce locks",
        body="scripts/birth-runner/semantic-compiler.pin.json admits one engine",
        severity="low",
        verification={
            "verdict": "already-fixed",
            "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
            "owning_repo": "Quantum-L9/a",
            "repair_requires_workflow_edit": False,
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
        },
    )
    cluster_rank.cluster_issues([row])
    assert row["severity"] == "low"
    raised = _verified(
        82,
        title="Factory semantic-compiler pin cannot reproduce locks",
        body="scripts/birth-runner/semantic-compiler.pin.json admits one engine",
        severity="low",
        verification={
            "verdict": "already-fixed",
            "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
            "owning_repo": "Quantum-L9/a",
            "repair_requires_workflow_edit": False,
            "tip_sha": TIP,
            "observed": {"blocking_impact": True, "held_publication": True},
            "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
        },
    )
    cluster_rank.cluster_issues([raised])
    assert raised["severity"] == "high"


def test_runner_default_mode_writes_actions_without_github_mutation(tmp_path: Path) -> None:
    import subprocess

    issues = tmp_path / "issues.json"
    verification = tmp_path / "verification.json"
    issues.write_text(
        json.dumps(
            {
                "issues": [
                    _row(
                        82,
                        "UNKNOWN",
                        title="Factory semantic-compiler pin cannot reproduce locks",
                        body="scripts/birth-runner/semantic-compiler.pin.json",
                        verification={
                            "verdict": "already-fixed",
                            "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
                            "owning_repo": "Quantum-L9/a",
                            "repair_requires_workflow_edit": False,
                            "qualifying_evidence": True,
                            "current_code_confirmed": True,
                            "tip_sha": TIP,
                            "observed": {"inspected": True},
                            "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
                        },
                    )
                ]
            }
        ),
        encoding="utf-8",
    )
    verification.write_text("{}", encoding="utf-8")
    script = REPO / "skills" / "l9-issue-remediation" / "scripts" / "converge_run.py"
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--issues",
            str(issues),
            "--verification",
            str(verification),
            "--output",
            "actions.json",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2, result.stderr
    payload = json.loads((tmp_path / "actions.json").read_text(encoding="utf-8"))
    assert payload["mutated"] is False
    assert payload["clusters"][0]["members"][0]["next_action"] == "close"
    assert payload["completeness"]["status"] == "INCOMPLETE_CONVERGE"
    assert "gh issue close" not in result.stdout
    assert payload["memory"][0]["namespace_used"] == "pending"
    dry = subprocess.run(
        [
            sys.executable,
            str(script),
            "--issues",
            str(issues),
            "--verification",
            str(verification),
            "--output",
            "actions-dry.json",
            "--dry-run",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert dry.returncode == 0, dry.stderr
    dry_payload = json.loads((tmp_path / "actions-dry.json").read_text(encoding="utf-8"))
    assert dry_payload["completeness"]["status"] == "REPORT_ALLOWED"
    assert dry_payload["mutated"] is False


FIXTURES = Path(__file__).resolve().parent / "fixtures" / "meta_injector"


def _fixture_issues() -> list[dict]:
    payload = json.loads((FIXTURES / "issues.json").read_text(encoding="utf-8"))
    return [dict(row) for row in payload["issues"]]


def _fixture_verification() -> dict:
    return json.loads((FIXTURES / "bound_verification.json").read_text(encoding="utf-8"))


def test_stale_pack_version_is_refused(tmp_path: Path) -> None:
    import ownership

    ownership.refuse_stale_pack(REPO / "skills" / "l9-issue-remediation" / "SKILL.md")
    stale = tmp_path / "SKILL.md"
    stale.write_text("version: 1.3.0\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="stale pack"):
        ownership.refuse_stale_pack(stale)


def test_full_redacted_body_keeps_scope_decision_past_excerpt() -> None:
    import ownership

    rows = issue_ingest.ingest_rows(
        "Quantum-L9/l9-meta-injector",
        [
            {
                "number": 218,
                "labels": [],
                "title": "owner_ids never promoted",
                "body": next(row["body"] for row in _fixture_issues() if row["number"] == 218),
            }
        ],
    )
    assert len(rows[0]["body_redacted"]) > 800
    assert rows[0]["body_excerpt"] == rows[0]["body_redacted"][:800]
    assert "M-ANS-MEM-02" not in rows[0]["body_excerpt"]
    assert "M-ANS-MEM-02" in ownership.issue_text(rows[0])
    assert "leave the entity held" in ownership.issue_text(rows[0])


def test_unbound_verification_is_refused() -> None:
    import ownership

    row = _verified(
        82,
        title="pin",
        body="scripts/birth-runner/semantic-compiler.pin.json",
        verification={
            "verdict": "exists",
            "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
            "owning_source_class": "source",
        },
    )
    ownership.apply_verification(row, row["verification"])
    assert row["verification_bound"] is False
    assert row.get("ownership_source") != "verification"


def test_owning_source_class_alone_does_not_prove_codebase() -> None:
    import ownership

    row = {
        "id": "Quantum-L9/a#9",
        "repo": "Quantum-L9/a",
        "title": "unrelated note",
        "body": "no source path here",
        "labels": [],
        "ownership": "UNKNOWN",
    }
    ownership.apply_verification(
        row,
        {
            "issue": "Quantum-L9/a#9",
            "verdict": "exists",
            "inspected_paths": ["README.md"],
            "owning_source_class": "source",
            "tip_sha": TIP,
            "observed": {"note": "inspected"},
            "existing_paths": ["README.md"],
        },
    )
    assert row["ownership"] != "CODEBASE"


def test_architecture_flag_does_not_create_a_hold() -> None:
    assert (
        converge_action.next_action(
            {
                "verdict": "exists",
                "ownership": "CODEBASE",
                "architecture": True,
            }
        )
        == "patch"
    )


def test_derived_architecture_hold_returns_ask_human_without_flag() -> None:
    import ownership

    row = next(item for item in _fixture_issues() if item["number"] == 218)
    ownership.apply_verification(row, _fixture_verification()[row["id"]])
    assert row.get("architecture") is not True
    assert row.get("architecture_hold") is True
    assert "M-ANS-MEM-02" in str(row.get("architecture_reason") or "")
    assert (
        converge_action.next_action(
            {
                "verdict": "exists",
                "ownership": row.get("ownership"),
                "architecture_hold": row.get("architecture_hold"),
                "architecture_reason": row.get("architecture_reason"),
            }
        )
        == "ask_human"
    )
    clusters = cluster_rank.cluster_issues([row])
    assert clusters[0]["automatable"] is False


def test_contract_hold_returns_leave_contract() -> None:
    assert (
        converge_action.next_action(
            {
                "verdict": "exists",
                "ownership": "CODEBASE",
                "contract_holds": ["DEC-RC-093"],
            }
        )
        == "leave_contract"
    )


def test_finding_units_split_independent_defects() -> None:
    import converge_run
    import ownership

    row = next(item for item in _fixture_issues() if item["number"] == 220)
    ownership.apply_verification(row, _fixture_verification()[row["id"]])
    units = converge_run.split_finding_units(row)
    assert [unit["unit_id"] for unit in units] == ["M-1", "M-2", "M-3"]
    by_id = {unit["unit_id"]: unit for unit in units}
    assert by_id["M-1"]["next_action"] == "leave_contract"
    assert by_id["M-2"]["next_action"] == "leave_contract"
    assert by_id["M-1"]["automatable"] is False
    assert by_id["M-2"]["automatable"] is False


def test_held_actions_are_drained() -> None:
    blocker = {"name": "no owner", "owner": "founder", "unblock_action": "name one"}
    for action in ("ask_human", "leave_standing", "leave_ci", "leave_contract"):
        result = converge_action.converge_complete(
            [
                {
                    "id": "cluster-held",
                    "automatable": True,
                    "verdict": "exists",
                    "next_action": action,
                    "verification": {"blocker": blocker},
                }
            ],
            {},
        )
        assert result["status"] == "COMPLETE"


def test_lint_advisory_notes_are_omitted_from_candidates() -> None:
    import ownership

    row = next(item for item in _fixture_issues() if item["number"] == 219)
    findings = ownership.candidate_findings(row)
    assert findings
    assert all(not str(item["rule"]).startswith("lint/") for item in findings)
    assert any(item["rule"] == "js/insecure-temporary-file" for item in findings)
    credential = [item for item in findings if item["rule"] == "generic-api-key"]
    assert credential
    assert set(credential[0]) == {"rule", "path", "alert_id"}


def test_bare_blocks_phrase_does_not_raise_severity() -> None:
    row = _verified(
        220,
        title="Extraction gaps",
        body="Questions it blocks remain open in src/extractors/structured.ts",
        severity="low",
        verification={
            "verdict": "exists",
            "inspected_paths": ["src/extractors/structured.ts"],
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"inspected": True},
            "existing_paths": ["src/extractors/structured.ts"],
        },
    )
    cluster_rank.cluster_issues([row])
    assert row["severity"] == "low"


def test_standing_clusters_rank_after_held_defects() -> None:
    held = _verified(
        218,
        title="held entity",
        body="src/repository_model.ts owner_ids by policy",
        verification={
            "verdict": "exists",
            "inspected_paths": ["src/repository_model.ts"],
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"decision": "M-ANS-MEM-02", "held": "leave the entity held"},
            "existing_paths": ["src/repository_model.ts"],
        },
    )
    standing = _verified(
        185,
        title="L9 CTO lane registry",
        body="Advisory lane registry",
        labels=["l9-cto-registry"],
        verification={
            "verdict": "unresolved",
            "inspected_paths": ["src/repository_model.ts"],
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"standing": True},
            "existing_paths": ["src/repository_model.ts"],
        },
    )
    clusters = cluster_rank.cluster_issues([standing, held])
    assert clusters[0]["issues"] == ["Quantum-L9/a#218"]
    assert clusters[-1]["standing"] is True


def test_workflow_read_stays_codebase() -> None:
    row = _verified(
        83,
        title="workflow run invocation claims",
        body="no workflow run: invocation claims in src/extractors/workflows.ts",
        verification={
            "verdict": "exists",
            "inspected_paths": ["src/extractors/workflows.ts"],
            "repair_requires_workflow_edit": False,
            "owning_repo": "Quantum-L9/a",
            "tip_sha": TIP,
            "observed": {"read": "workflow files"},
            "existing_paths": ["src/extractors/workflows.ts"],
        },
    )
    cluster_rank.cluster_issues([row])
    assert row["ownership"] == "CODEBASE"


def test_observation_owners_are_recorded_without_linked_issue() -> None:
    rows = issue_ingest.ingest_rows(
        "Quantum-L9/l9-meta-injector",
        [
            {
                "number": 218,
                "labels": [],
                "title": "owner_ids never promoted",
                "body": next(row["body"] for row in _fixture_issues() if row["number"] == 218),
            }
        ],
    )
    assert "Quantum-L9/l9-constellation-topology" in rows[0]["observation_owners"]
    assert rows[0]["linked_issues"] == []


def test_shorthand_refs_stay_unresolved_on_registry() -> None:
    rows = issue_ingest.ingest_rows(
        "Quantum-L9/l9-meta-injector",
        [
            {
                "number": 185,
                "labels": ["l9-cto-registry"],
                "title": "L9 CTO lane registry",
                "body": "blocked by CG#1716 CEG#742 Cursor-Governance#1848 CG#1855 CG#1623",
            }
        ],
    )
    for token in ("CG#1716", "CEG#742", "CG#1855", "CG#1623"):
        assert token in rows[0]["unresolved_refs"]
    assert "Cursor-Governance#1848" in rows[0]["unresolved_refs"] or any(
        "1848" in item for item in rows[0]["unresolved_refs"]
    )


def test_leave_standing_skips_comment_and_evidence_block_renders() -> None:
    import post_issue_comment as pic

    assert pic.should_comment("leave_standing") is False
    assert pic.should_comment("leave_standing", closed=True) is True
    assert pic.should_comment("ask_human") is True
    block = pic.render_evidence_block(
        {
            "tip_sha": "67fccdbd9542962e4b5eff50dd1a6ca8955e53dc",
            "inspected_paths": ["src/repository_model.ts"],
            "observed": {"decision": "M-ANS-MEM-02"},
            "architecture_reason": "M-ANS-MEM-02 leave the entity held",
            "contract_holds": ["DEC-RC-093"],
            "citations": ["ADR-082"],
        }
    )
    assert "tip_sha" in block
    assert "src/repository_model.ts" in block
    assert "DEC-RC-093" in block


def test_memory_closeout_requires_receipt_namespace() -> None:
    import converge_run

    pending = converge_run.memory_breadcrumb("Quantum-L9/l9-meta-injector")
    assert pending["namespace_used"] == "pending"
    assert pending["write_command"] == "l9-memory write"
    assert pending["write_mcp"] == "memory.write_agent"
    written = converge_run.apply_memory_receipt(
        dict(pending),
        {
            "status": "admitted",
            "receipt_id": "rcpt-1",
            "record_id": "rec-1",
            "namespace": "Quantum-L9/l9-meta-injector",
        },
    )
    assert written["namespace_used"] == "Quantum-L9/l9-meta-injector"
    assert written["closeout"] == "written"
    assert written["record_id"] == "rec-1"
    # IR-07: a namespace alone, or a refused native receipt, is never "written".
    bare = converge_run.apply_memory_receipt(
        dict(pending), {"namespace": "Quantum-L9/l9-meta-injector", "ok": True}
    )
    assert bare["closeout"] == "unwritten"
    for status in ("rejected", "quarantined", "REJECTED", "QUARANTINED", "failed"):
        refused = converge_run.apply_memory_receipt(
            dict(pending),
            {
                "status": status,
                "receipt_id": "rcpt-2",
                "record_id": "rec-2",
                "namespace": "Quantum-L9/l9-meta-injector",
                "ok": True,
            },
        )
        assert refused["closeout"] == "failed", status
    no_record = converge_run.apply_memory_receipt(
        dict(pending),
        {"status": "admitted", "receipt_id": "rcpt-3", "namespace": "Quantum-L9/l9-meta-injector"},
    )
    assert no_record["closeout"] == "unwritten"
    missing = converge_run.apply_memory_receipt(dict(pending), None)
    assert missing["closeout"] == "unwritten"
    assert missing["missing_receipt"] is True


def test_meta_injector_qualification_is_read_only(tmp_path: Path) -> None:
    import subprocess

    issues = tmp_path / "issues.json"
    verification = tmp_path / "verification.json"
    issues.write_text((FIXTURES / "issues.json").read_text(encoding="utf-8"), encoding="utf-8")
    verification.write_text(
        (FIXTURES / "bound_verification.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    script = REPO / "skills" / "l9-issue-remediation" / "scripts" / "converge_run.py"
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--issues",
            str(issues),
            "--verification",
            str(verification),
            "--output",
            "qualification.json",
            "--dry-run",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    payload = json.loads((tmp_path / "qualification.json").read_text(encoding="utf-8"))
    assert payload["mutated"] is False
    members = {
        str(member["id"]): member
        for cluster in payload["clusters"]
        for member in cluster.get("members") or []
    }
    held = members["Quantum-L9/l9-meta-injector#218"]
    assert held["next_action"] == "ask_human"
    assert "M-ANS-MEM-02" in str(held.get("architecture_reason") or "")
    split = members["Quantum-L9/l9-meta-injector#220"]
    units = {unit["unit_id"]: unit for unit in split.get("finding_units") or []}
    assert set(units) == {"M-1", "M-2", "M-3"}
    assert units["M-1"]["next_action"] == "leave_contract"
    assert units["M-2"]["next_action"] == "leave_contract"
    for number in (185, 186, 219):
        member = members[f"Quantum-L9/l9-meta-injector#{number}"]
        assert member["next_action"] == "leave_standing"
    comments = {row["id"]: row["comment"] for row in payload.get("comment_plan") or []}
    assert comments["Quantum-L9/l9-meta-injector#185"] is False
    assert comments["Quantum-L9/l9-meta-injector#186"] is False
    assert comments["Quantum-L9/l9-meta-injector#219"] is False
    nightly = next(
        row for row in payload["issues"] if row["id"] == "Quantum-L9/l9-meta-injector#219"
    )
    findings = nightly.get("candidate_findings") or []
    assert findings
    assert all(not str(item["rule"]).startswith("lint/") for item in findings)
    held_cluster = next(
        cluster
        for cluster in payload["clusters"]
        if "Quantum-L9/l9-meta-injector#218" in cluster.get("issues", [])
    )
    assert held_cluster["automatable"] is False
    # IR-02: held siblings M-1/M-2 never suppress the independently patchable M-3.
    assert units["M-3"]["next_action"] == "patch"
    assert units["M-3"]["automatable"] is True
    assert not split.get("contract_holds")
    split_cluster = next(
        cluster
        for cluster in payload["clusters"]
        if "Quantum-L9/l9-meta-injector#220" in cluster.get("issues", [])
    )
    assert split_cluster["automatable"] is True
    assert split_cluster["next_action"] == "patch"
    # Read-only: the committed golden is compared, never rewritten by the test.
    golden = json.loads((FIXTURES / "qualification.json").read_text(encoding="utf-8"))
    assert {key: payload[key] for key in golden} == golden
    # Pack 1.9.0 adds one row per counted finding and the handoff work orders.
    assert set(payload) - set(golden) == {"findings", "pr_handoff_items", "pr_references"}
    assert [row["finding"] for row in payload["findings"]] == findings
    assert payload["pr_handoff_items"] == []


def test_meta_injector_converge_without_patch_is_incomplete() -> None:
    """IR-02: a held sibling cannot let an unpatched M-3 report completion."""
    import converge_run

    plan = converge_run.run_converge(
        _fixture_issues(), _fixture_verification(), intent="converge", dry_run=False
    )
    assert plan["completeness"]["status"] == "INCOMPLETE_CONVERGE"
    assert plan["completeness"]["complete"] is False


def test_repo_template_clusters_stay_separate() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(
                82,
                "CODEBASE",
                repo="Quantum-L9/l9-repo-template",
                links=("Quantum-L9/l9-repo-template#83", "Quantum-L9/.github#305"),
                verification={
                    "verdict": "already-fixed",
                    "inspected_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
                    "owning_repo": "Quantum-L9/l9-repo-template",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["scripts/birth-runner/semantic-compiler.pin.json"],
                },
            ),
            _row(
                83,
                "CODEBASE",
                repo="Quantum-L9/l9-repo-template",
                links=("Quantum-L9/l9-repo-template#82",),
                verification={
                    "verdict": "already-fixed",
                    "inspected_paths": ["scripts/birth-runner/product_resolution.py"],
                    "owning_repo": "Quantum-L9/l9-repo-template",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["scripts/birth-runner/product_resolution.py"],
                },
            ),
            _row(
                305,
                "CODEBASE",
                repo="Quantum-L9/.github",
                verification={
                    "verdict": "already-fixed",
                    "inspected_paths": ["ops/build-seed-payload.js"],
                    "owning_repo": "Quantum-L9/.github",
                    "repair_requires_workflow_edit": False,
                    "tip_sha": TIP,
                    "observed": {"inspected": True},
                    "existing_paths": ["ops/build-seed-payload.js"],
                },
            ),
            _row(
                84,
                title="lane registry",
                body="scripts/birth-runner/product_resolution.py",
                labels=["l9-cto-registry"],
                repo="Quantum-L9/l9-repo-template",
                verification={
                    "verdict": "exists",
                    "inspected_paths": ["scripts/birth-runner/product_resolution.py"],
                    "owning_repo": "Quantum-L9/l9-repo-template",
                    "tip_sha": TIP,
                    "observed": {"standing": True},
                    "existing_paths": ["scripts/birth-runner/product_resolution.py"],
                },
            ),
        ]
    )
    by_issue = {issue_id: cluster for cluster in clusters for issue_id in cluster["issues"]}
    assert by_issue["Quantum-L9/l9-repo-template#82"]["issue_count"] == 1
    assert by_issue["Quantum-L9/l9-repo-template#83"]["issue_count"] == 1
    assert by_issue["Quantum-L9/.github#305"]["issue_count"] == 1
    assert by_issue["Quantum-L9/l9-repo-template#84"]["automatable"] is False


def test_foreign_qualified_reference_does_not_name_this_issue() -> None:
    assert (
        close_resolved_issue.evidence_names_issue(
            "Fixes Quantum-L9/other#5",
            "Quantum-L9/a#5",
            observed_repo="Quantum-L9/a",
        )
        is False
    )
    with pytest.raises(SystemExit):
        close_resolved_issue.validate_current_code_confirmation(
            _confirmation("Quantum-L9/other#5"),
            "Quantum-L9/a#5",
            TIP,
        )


def test_closed_context_issue_does_not_block_corrective_handoff(tmp_path: Path) -> None:
    open_issue = _row(5, "CODEBASE")
    closed = _row(8, "CODEBASE", state="CLOSED", open_mutation=False, cluster_context=True)
    inventory = _inventory(tmp_path / "mixed.json", [open_issue, closed])
    covering = tmp_path / "covering-closed.json"
    covering.write_text(
        json.dumps(
            [
                {
                    "number": 9,
                    "state": "OPEN",
                    "repo": "Quantum-L9/a",
                    "title": "Fix hydration",
                    "body": "Fixes Quantum-L9/a#5",
                    "url": "https://github.com/Quantum-L9/a/pull/9",
                }
            ]
        ),
        encoding="utf-8",
    )
    code, decision = _gate(
        tmp_path,
        "--intent",
        "converge",
        "--issues",
        str(inventory),
        "--created-prs",
        "1",
        "--corrective-prs",
        str(covering),
    )
    assert code == 0
    assert decision["chain"] is True
    assert decision["open_issues"] == 1


def test_incomplete_linked_comments_are_reported() -> None:
    findings = issue_ingest.ingest_rows(
        "Quantum-L9/a",
        [{"number": 1, "labels": [], "title": "pin", "body": "see Quantum-L9/b#2"}],
    )

    def fetch_issue(repo: str, number: int) -> dict:
        return {
            "number": number,
            "title": "linked",
            "body": "",
            "state": "open",
            "labels": [],
        }

    _fetched, errors = issue_ingest.fetch_linked_issues(
        findings,
        fetch_issue=fetch_issue,
        fetch_comments=lambda repo, number: ([], False, "unexpected payload"),
    )
    assert any("incomplete" in item or "unexpected payload" in item for item in errors)
