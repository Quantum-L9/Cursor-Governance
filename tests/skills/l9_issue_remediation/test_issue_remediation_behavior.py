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
import issue_ingest  # noqa: E402
import open_issues_gate  # noqa: E402
import post_issue_comment  # noqa: E402
import pr_landing  # noqa: E402
import secret_redact  # noqa: E402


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
    assert clusters[0]["automatable"] is False


def test_mixed_human_and_codebase_is_not_automatable() -> None:
    clusters = cluster_rank.cluster_issues(
        [
            _row(1, "HUMAN", links=("Quantum-L9/a#2",)),
            _row(2, "CODEBASE"),
        ]
    )
    assert clusters[0]["automatable"] is False
    assert clusters[0]["ownership"] == "HUMAN"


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

    source = inspect.getsource(post_issue_comment._list_comment_bodies)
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


def test_close_requires_closed_state_after_reread() -> None:
    import inspect

    source = inspect.getsource(close_resolved_issue.main)
    assert "issue remained open after close" in source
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
    assert weak["addresses"] is False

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
