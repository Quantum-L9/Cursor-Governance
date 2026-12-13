"""Deterministic remediator protocol: edit axis, ingest, plan, gates, handoff."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import gate_receipt  # noqa: E402
import ingest_signals  # noqa: E402
import issue_handoff  # noqa: E402
import protocol  # noqa: E402
import validate_plan  # noqa: E402


def test_reviewer_class_closed_set() -> None:
    assert protocol.reviewer_class("github-code-quality[bot]") == "code_review_agent"
    assert protocol.reviewer_class("copilot") == "code_review_agent"
    assert protocol.reviewer_class("copilot-pull-request-reviewer[bot]") == "code_review_agent"
    assert protocol.reviewer_class("coderabbitai[bot]") == "bot"
    assert protocol.reviewer_class("github-actions[bot]") == "ci"
    assert protocol.reviewer_class("igor") == "human"
    assert protocol.reviewer_class("robot") == "human"
    assert protocol.reviewer_class("mystery[bot]") == "bot"
    assert protocol.is_code_review_agent("Copilot[bot]")
    assert protocol.ledger_source(author="github-code-quality[bot]", kind="review") == (
        "github-code-quality"
    )
    assert protocol.ledger_source(author="igor", kind="review") == "human"
    assert protocol.ledger_source(kind="sonar") == "sonar"


def test_edit_axis_path_only() -> None:
    assert protocol.edit_axis(".github/workflows/ci.yml") == "CI_PIPELINE"
    assert protocol.edit_axis(".github/actions/setup/action.yml") == "CI_PIPELINE"
    assert protocol.edit_axis("ops/secrets/openclaw.yaml") == "CI_PIPELINE"
    assert protocol.edit_axis(".env.local") == "CI_PIPELINE"
    assert protocol.edit_axis("skills/l9-pr-remediation/SKILL.md") == "CODEBASE"
    assert protocol.edit_axis(None) == "UNKNOWN"
    assert protocol.edit_axis("") == "UNKNOWN"
    # Judgment classes are never inferred from a path.
    assert protocol.edit_axis("docs/legal.md") == "CODEBASE"


def test_severity_hint_uses_required_set() -> None:
    blocking = protocol.severity_hint({"source": "ci", "gate": "lint"}, {"lint"})
    other = protocol.severity_hint({"source": "ci", "gate": "sonar"}, {"lint"})
    cra = protocol.severity_hint(
        {"source": "review_inline", "author": "github-code-quality[bot]", "severity_label": "Note"}
    )
    human = protocol.severity_hint({"source": "review_inline", "author": "igor"})
    assert blocking == "blocking"
    assert other == "actionable"
    assert cra == "discussion"
    assert human is None


def test_plan_rejects_fix_without_cause_and_finding_board() -> None:
    sha = "a" * 40
    plan = {
        "board": "fix",
        "board_reason": "required lint red",
        "head_sha": sha,
        "findings": [
            {
                "id": "ci-1",
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "fix",
                "evidence": "ruff",
                "root_cause": "Unknown",
                "confidence": "high",
                "board": "fix",
            }
        ],
        "clusters": [{"id": "ruff", "finding_ids": ["ci-1"], "files": ["x.py"], "action": "fix"}],
        "verify": {"makefile_targets": ["precommit-repo"]},
        "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
    }
    errors = protocol.validate_plan(plan)
    assert any("board field" in item for item in errors)
    assert any("root_cause" in item for item in errors)


def test_plan_requires_every_ingested_id() -> None:
    sha = "b" * 40
    plan = {
        "board": "merge",
        "board_reason": "green",
        "findings": [
            {
                "id": "ci-1",
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "already_fixed",
                "evidence": "head",
                "root_cause": "already on head",
                "confidence": "high",
            }
        ],
        "clusters": [],
        "verify": {"makefile_targets": ["precommit-repo"]},
        "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
        "head_sha": sha,
    }
    errors = protocol.validate_plan(plan, [{"id": "ci-1"}, {"id": "cq-1"}])
    assert any("cq-1" in item for item in errors)


def test_merge_keeps_thread_id_when_ci_wins() -> None:
    merged = protocol.merge_findings(
        [
            {
                "id": "thread-1",
                "source": "github-code-quality",
                "author": "github-code-quality[bot]",
                "file": "a.py",
                "line": 3,
                "raw": "note",
                "thread_id": "T1",
                "comment_id": 11,
            },
            {
                "id": "ci-1",
                "source": "ci",
                "author": "github-actions",
                "file": "a.py",
                "line": 3,
                "raw": "ruff",
            },
        ]
    )
    assert len(merged) == 2
    assert {item["id"] for item in merged} == {"thread-1", "ci-1"}
    thread = next(item for item in merged if item["id"] == "thread-1")
    assert thread["thread_id"] == "T1"
    assert thread["comment_id"] == 11


def test_gate_b_requires_clean_worktree() -> None:
    plan = {
        "board": "fix",
        "board_reason": "lint",
        "head_sha": "d" * 40,
        "findings": [
            {
                "id": "ci-1",
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "already_fixed",
                "evidence": "head",
                "root_cause": "already on head",
                "confidence": "high",
            }
        ],
        "clusters": [],
        "verify": {"makefile_targets": ["precommit-repo"]},
        "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
    }
    dirty = protocol.validate_gate("B", {"execution_plan": {"cycle_scope": []}}, plan=plan)
    assert any("worktree_dirty" in item for item in dirty)
    clean = protocol.validate_gate(
        "B",
        {
            "execution_plan": {"cycle_scope": []},
            "worktree_dirty": False,
            "classified_findings": {
                "blocking": 0,
                "actionable": 1,
                "discussion": 0,
                "deferred": 0,
                "total": 1,
            },
        },
        plan=plan,
    )
    assert clean == []


def test_leftover_needs_declaration() -> None:
    errors = protocol.validate_plan(
        {
            "board": "leftover",
            "board_reason": "human",
            "findings": [],
            "verify": {"makefile_targets": ["precommit-repo"]},
            "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
        }
    )
    assert any("board_declaration" in item for item in errors)


def test_gate_a_rejects_ceremony_verbs() -> None:
    registry = protocol.discover_gate_registry(REPO)
    assert registry["makefile"] is True
    assert registry["leftover_workflow_run"] == []
    errors = protocol.validate_gate(
        "A",
        {
            "gate_registry": registry,
            "cached_verbs": "OPEN_PR=0 make pr",
        },
    )
    assert errors


def test_gate_d_and_f() -> None:
    bound = {
        "candidate_sha": "a" * 40,
        "local_verify_log": {
            "iteration": 1,
            "command": "PR_BASE=origin/main make precommit-repo",
            "exit_code": 0,
            "result": "Passed",
            "executed": True,
            "candidate_sha": "a" * 40,
            "surface": "precommit-repo",
        },
    }
    assert not protocol.validate_gate("D", bound)
    assert protocol.validate_gate("D", {"local_verify_log": {"result": "Failed"}})
    assert protocol.validate_gate(
        "F",
        {"reply_record": {"threads_total": 2, "threads_replied": 1, "threads_resolved": 2}},
    )


def test_p08_declared_verify_without_execution_binding_is_rejected() -> None:
    errors = protocol.validate_gate(
        "D",
        {
            "local_verify_log": {
                "iteration": 1,
                "command": "PR_BASE=origin/main make precommit-repo",
                "exit_code": 0,
                "result": "Passed",
            }
        },
    )
    assert any("execution binding" in item for item in errors)


def test_p09_zero_review_threads_is_valid() -> None:
    errors = protocol.validate_gate(
        "F",
        {
            "reply_record": {
                "threads_total": 0,
                "threads_replied": 0,
                "threads_resolved": 0,
            }
        },
    )
    assert errors == []


def test_missing_thread_total_is_not_zero() -> None:
    errors = protocol.validate_gate(
        "F",
        {"reply_record": {"threads_replied": 0, "threads_resolved": 0}},
    )
    assert any("threads_total is required" in item for item in errors)


def test_ingest_fixture_keeps_cra_note(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The fixture threads are GraphQL-shaped (node id, no databaseId), so pin the
    # GraphQL transport: a REST-only surface (CLAUDE_CODE_REMOTE=true) keys the
    # ledger on comment_id and correctly refuses these threads.
    for name in ("L9_GITHUB_GRAPHQL_MODE", "CLAUDE_CODE_REMOTE", "GH_GRAPHQL_UNSUPPORTED"):
        monkeypatch.delenv(name, raising=False)
    fixture = tmp_path / "fx"
    fixture.mkdir()
    (fixture / "pr.json").write_text(json.dumps({"head": {"sha": "c" * 40}}), encoding="utf-8")
    (fixture / "reviews.json").write_text("[]", encoding="utf-8")
    (fixture / "comments.json").write_text(
        json.dumps(
            [
                {
                    "id": "1",
                    "user": {"login": "github-code-quality[bot]"},
                    "path": "src/app.py",
                    "line": 10,
                    "body": "**Note:** consider extracting this helper",
                }
            ]
        ),
        encoding="utf-8",
    )
    (fixture / "issue_comments.json").write_text("[]", encoding="utf-8")
    (fixture / "checks.json").write_text(
        json.dumps([{"name": "lint", "conclusion": "failure", "path": "src/app.py", "line": 10}]),
        encoding="utf-8",
    )
    (fixture / "threads.json").write_text(
        json.dumps(
            {
                "nodes": [
                    {
                        "id": "T1",
                        "isResolved": False,
                        "comments": {
                            "nodes": [
                                {
                                    "author": {"login": "github-code-quality[bot]"},
                                    "path": "src/app.py",
                                    "line": 12,
                                    "body": "Note: nit",
                                }
                            ]
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "semgrep.json").write_text(
        json.dumps(
            {
                "repository": "acme/app",
                "pull_request": "7",
                "head_sha": "c" * 40,
                "findings": [
                    {
                        "id": "sg-1",
                        "rule_name": "python.lang.security",
                        "path": "a.py",
                        "start_line": 3,
                        "message": "x",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "findings.json"
    rc = ingest_signals.main(
        [
            "--repo",
            "acme/app",
            "--pr",
            "7",
            "--output",
            "findings.json",
            "--required-checks",
            "lint",
            "--fixture-dir",
            str(fixture),
            "--semgrep",
            "semgrep.json",
        ]
    )
    assert rc == 0
    snap = json.loads(out.read_text(encoding="utf-8"))
    authors = {item["author"] for item in snap["findings"]}
    assert "github-code-quality[bot]" in authors
    assert snap["completeness"]["cra_comments_ingested"] is True
    ci = next(item for item in snap["findings"] if item["source"] == "ci")
    assert ci["severity_hint"] == "blocking"
    assert any(item["source"] == "semgrep" for item in snap["findings"])
    cra = [item for item in snap["findings"] if item["source"] == "github-code-quality"]
    assert cra
    assert all(item.get("source") != "review_inline" for item in snap["findings"])


def test_validate_plan_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    plan = {
        "board": "fix",
        "board_reason": "lint",
        "head_sha": "d" * 40,
        "findings": [
            {
                "id": "ci-1",
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "fix",
                "evidence": "ruff src/a.py",
                "root_cause": "unused import",
                "confidence": "high",
            }
        ],
        "clusters": [
            {
                "id": "unused",
                "finding_ids": ["ci-1"],
                "files": ["src/a.py"],
                "action": "drop import",
            }
        ],
        "verify": {"makefile_targets": ["precommit-repo"], "cited_paths": ["src/a.py"]},
        "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
    }
    (tmp_path / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (tmp_path / "findings.json").write_text(
        json.dumps({"findings": [{"id": "ci-1"}]}),
        encoding="utf-8",
    )
    assert validate_plan.main(["--plan", "plan.json", "--findings", "findings.json"]) == 0


def test_gate_receipt_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "receipt.json").write_text(
        json.dumps(
            {
                "gate_registry": {
                    "makefile": True,
                    "public": {"verify": "make precommit-repo", "publish": "git push"},
                    "leftover_workflow_run": [],
                }
            }
        ),
        encoding="utf-8",
    )
    assert gate_receipt.main(["--gate", "A", "--receipt", "receipt.json"]) == 0


def test_issue_handoff_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    rc = issue_handoff.main(
        [
            "--repo",
            "acme/app",
            "--pr",
            "9",
            "--class",
            "HUMAN",
            "--title",
            "named product decision",
            "--head",
            "e" * 40,
            "--best-effort",
            "replied and resolved the thread",
            "--why",
            "API shape is a product call",
            "--output",
            "handoff.json",
        ]
    )
    assert rc == 0
    doc = json.loads((tmp_path / "handoff.json").read_text(encoding="utf-8"))
    assert doc["created"] is False
    assert "l9-issue-remediation" in doc["body"]
    assert doc["class"] == "HUMAN"


def test_issue_handoff_validates_output_before_create(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    calls: list[list[str]] = []

    def fake(argv: list[str]) -> str:
        calls.append(argv)
        return "[]"

    monkeypatch.setattr(issue_handoff, "_run_gh", fake)
    with pytest.raises(SystemExit):
        issue_handoff.main(
            [
                "--repo",
                "acme/app",
                "--pr",
                "9",
                "--class",
                "HUMAN",
                "--title",
                "named product decision",
                "--head",
                "e" * 40,
                "--best-effort",
                "replied",
                "--why",
                "product call",
                "--output",
                "../escape.json",
                "--create",
            ]
        )
    assert calls == []


def test_issue_handoff_lock_serializes_a_second_create(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    created = {"count": 0}
    issues: list[dict] = []

    def fake(argv: list[str]) -> str:
        if "list" in argv:
            return json.dumps(issues)
        created["count"] += 1
        issues.append(
            {
                "number": 8,
                "title": "HUMAN: named product decision",
                "url": "https://github.com/acme/app/issues/8",
                "state": "OPEN",
                "body": f"**pr:** #9\n**head:** {'e' * 40}",
            }
        )
        return "https://github.com/acme/app/issues/8"

    monkeypatch.setattr(issue_handoff, "_run_gh", fake)
    argv = [
        "--repo",
        "acme/app",
        "--pr",
        "9",
        "--class",
        "HUMAN",
        "--title",
        "named product decision",
        "--head",
        "e" * 40,
        "--best-effort",
        "replied",
        "--why",
        "product call",
        "--output",
        "handoff.json",
        "--create",
    ]
    assert issue_handoff.main(argv) == 0
    assert issue_handoff.main(argv) == 0
    assert created["count"] == 1


def test_issue_handoff_reconciles_existing_issue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    calls: list[str] = []

    def fake(argv: list[str]) -> str:
        calls.append(argv[2] if len(argv) > 2 else argv[0])
        if "list" in argv:
            return json.dumps(
                [
                    {
                        "number": 4,
                        "title": "HUMAN: named product decision",
                        "url": "https://github.com/acme/app/issues/4",
                        "state": "OPEN",
                        "body": f"**pr:** #9\n**head:** {'e' * 40}",
                    }
                ]
            )
        raise AssertionError(f"unexpected create: {argv}")

    monkeypatch.setattr(issue_handoff, "_run_gh", fake)
    rc = issue_handoff.main(
        [
            "--repo",
            "acme/app",
            "--pr",
            "9",
            "--class",
            "HUMAN",
            "--title",
            "named product decision",
            "--head",
            "e" * 40,
            "--best-effort",
            "replied",
            "--why",
            "product call",
            "--output",
            "handoff.json",
            "--finding",
            "F-1",
            "--owner",
            "igor",
            "--create",
        ]
    )
    assert rc == 0
    doc = json.loads((tmp_path / "handoff.json").read_text(encoding="utf-8"))
    assert doc["created"] is False
    assert doc["reconciled"] is True
    assert doc["issue_url"].endswith("/4")
    assert "create" not in calls


def test_issue_handoff_rejects_codebase(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        issue_handoff.main(
            [
                "--repo",
                "acme/app",
                "--pr",
                "1",
                "--class",
                "CODEBASE",
                "--title",
                "x",
                "--head",
                "f" * 40,
                "--best-effort",
                "n",
                "--why",
                "n",
                "--output",
                "handoff.json",
            ]
        )


def test_ingest_auto_sonar_without_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fixture = tmp_path / "fx"
    fixture.mkdir()
    (fixture / "pr.json").write_text(json.dumps({"head": {"sha": "c" * 40}}), encoding="utf-8")
    (fixture / "reviews.json").write_text("[]", encoding="utf-8")
    (fixture / "comments.json").write_text("[]", encoding="utf-8")
    (fixture / "issue_comments.json").write_text("[]", encoding="utf-8")
    (fixture / "checks.json").write_text("[]", encoding="utf-8")
    (fixture / "threads.json").write_text(json.dumps({"nodes": []}), encoding="utf-8")
    (fixture / "sonar.json").write_text(
        json.dumps(
            {
                "repository": "acme/app",
                "branch_or_pull_request": {"pullRequest": "7"},
                "head_sha": "c" * 40,
                "issues": [{"key": "S1", "message": "unused", "component": "src:a.py"}],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "sonar-project.properties").write_text("sonar.projectKey=demo\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "findings.json"
    rc = ingest_signals.main(
        [
            "--repo",
            "acme/app",
            "--pr",
            "7",
            "--output",
            "findings.json",
            "--fixture-dir",
            str(fixture),
        ]
    )
    assert rc == 0
    snap = json.loads(out.read_text(encoding="utf-8"))
    assert any(item["id"].startswith("sonar-") for item in snap["findings"])


def test_validate_plan_requires_findings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "plan.json").write_text(json.dumps({"board": "fix"}), encoding="utf-8")
    with pytest.raises(SystemExit):
        validate_plan.main(["--plan", "plan.json"])


def test_cycle_two_rejects_plan_time_ids() -> None:
    plan = {
        "board": "fix",
        "board_reason": "lint",
        "cycle": 2,
        "cycle1_ingest_ids": ["ci-1"],
        "findings": [
            {
                "id": "ci-1",
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "fix",
                "evidence": "ruff",
                "root_cause": "unused",
                "confidence": "high",
            }
        ],
        "clusters": [{"id": "c", "finding_ids": ["ci-1"], "files": ["a.py"], "action": "drop"}],
        "verify": {"makefile_targets": ["precommit-repo"]},
        "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
    }
    errors = protocol.validate_plan(plan, [{"id": "ci-1"}])
    assert any("cycle 2 rejected" in item for item in errors)


def _cycle_two_plan(finding_ids: list[str]) -> dict:
    """A cycle-2 plan whose ingest is exactly ``finding_ids``; ci-1 existed at plan time."""
    return {
        "board": "fix",
        "board_reason": "lint",
        "cycle": 2,
        "cycle1_ingest_ids": ["ci-1"],
        "findings": [
            {
                "id": fid,
                "source": "ci",
                "ownership": "CODEBASE",
                "disposition": "fix",
                "evidence": "ruff",
                "root_cause": "unused",
                "confidence": "high",
            }
            for fid in finding_ids
        ],
        "clusters": [{"id": "c", "finding_ids": finding_ids, "files": ["a.py"], "action": "drop"}],
        "verify": {"makefile_targets": ["precommit-repo"]},
        "commit_policy": {"commits": 1, "publish": "git push", "no_verify": False},
    }


def test_cycle_two_rejects_mixed_old_and_new_ids() -> None:
    """One fresh finding must not smuggle a plan-time finding into an extra cycle.

    The contract allows a later cycle only for signals that did not exist at
    plan time; any overlap with `cycle1_ingest_ids` is a rejection, and the
    error names the stale id so the operator can drop it.
    """
    errors = protocol.validate_plan(
        _cycle_two_plan(["ci-1", "ci-2"]), [{"id": "ci-1"}, {"id": "ci-2"}]
    )
    rejected = [item for item in errors if "cycle 2 rejected" in item]
    assert rejected, errors
    assert "ci-1" in rejected[0]
    assert "ci-2" not in rejected[0]


def test_cycle_two_accepts_fresh_only_ids() -> None:
    errors = protocol.validate_plan(_cycle_two_plan(["ci-2"]), [{"id": "ci-2"}])
    assert not any("cycle 2 rejected" in item for item in errors), errors


def test_p11_recurring_finding_at_new_head_with_fresh_evidence() -> None:
    plan = _cycle_two_plan(["ci-1"])
    plan["head_sha"] = "b" * 40
    plan["cycle1_head_sha"] = "a" * 40
    plan["cycle1_evidence"] = {"ci-1": "ruff"}
    plan["findings"][0]["evidence"] = "ruff still fails at the new head"
    errors = protocol.validate_plan(plan, [{"id": "ci-1"}])
    assert not any("cycle 2 rejected" in item for item in errors), errors


def test_p11_blind_duplicate_against_unchanged_evidence_is_rejected() -> None:
    plan = _cycle_two_plan(["ci-1"])
    plan["head_sha"] = "a" * 40
    plan["cycle1_head_sha"] = "a" * 40
    plan["cycle1_evidence"] = {"ci-1": "ruff"}
    errors = protocol.validate_plan(plan, [{"id": "ci-1"}])
    assert any("cycle 2 rejected" in item for item in errors)


@pytest.mark.parametrize("publish", list(protocol.PUBLISH_COMMANDS))
def test_plan_accepts_both_sanctioned_publish_routes(publish: str) -> None:
    """CANONICAL_LAW §6.2.10: in-scope fixes push; scope expansion opens a stacked PR."""
    plan = _cycle_two_plan(["ci-2"])
    plan["cycle"] = 1
    plan["commit_policy"]["publish"] = publish
    errors = protocol.validate_plan(plan, [{"id": "ci-2"}])
    assert not any("commit_policy.publish" in item for item in errors), errors


@pytest.mark.parametrize("publish", ["make push", "gh pr create", "make pr", ""])
def test_plan_rejects_unsanctioned_publish_routes(publish: str) -> None:
    plan = _cycle_two_plan(["ci-2"])
    plan["cycle"] = 1
    plan["commit_policy"]["publish"] = publish
    errors = protocol.validate_plan(plan, [{"id": "ci-2"}])
    assert any("commit_policy.publish" in item for item in errors), errors


def test_discovered_registry_names_both_routes_and_validates() -> None:
    registry = protocol.discover_gate_registry()
    assert registry["public"]["publish"] == protocol.PUBLISH_IN_SCOPE
    assert registry["public"]["publish_scope_expansion"] == protocol.PUBLISH_SCOPE_EXPANSION
    assert protocol.validate_gate_registry(registry) == []


def test_registry_rejects_a_rewritten_scope_expansion_route() -> None:
    registry = protocol.discover_gate_registry()
    registry["public"]["publish_scope_expansion"] = "make pr"
    errors = protocol.validate_gate_registry(registry)
    assert any("publish_scope_expansion" in item for item in errors), errors


def test_gate_e_measures_git_log(tmp_path: Path) -> None:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    (tmp_path / "a.txt").write_text("one\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=tmp_path, check=True)
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True).strip()
    (tmp_path / "a.txt").write_text("two\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "fix"], cwd=tmp_path, check=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True).strip()
    ok = protocol.validate_gate(
        "E",
        {
            "base_sha": base,
            "workspace": str(tmp_path),
            "push_record": {
                "commit_sha": head,
                "publish_count_this_cycle": 1,
                "publish_command": "git push",
                "base_sha": base,
                "workspace": str(tmp_path),
            },
        },
    )
    assert ok == []
    twice = protocol.validate_gate(
        "E",
        {
            "base_sha": base,
            "workspace": str(tmp_path),
            "push_record": {
                "commit_sha": head,
                "publish_count_this_cycle": 1,
                "publish_command": "git push",
                "base_sha": base,
                "workspace": str(tmp_path),
            },
        },
    )
    (tmp_path / "a.txt").write_text("three\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "second"], cwd=tmp_path, check=True)
    two = protocol.validate_gate(
        "E",
        {
            "base_sha": base,
            "workspace": str(tmp_path),
            "push_record": {
                "commit_sha": subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True
                ).strip(),
                "publish_count_this_cycle": 1,
                "publish_command": "git push",
                "base_sha": base,
                "workspace": str(tmp_path),
            },
        },
    )
    assert any("exactly one commit" in item for item in two)
    assert twice == []


def test_gate_e_git_log_timeout_fails_fast(monkeypatch, tmp_path: Path) -> None:
    """A hung `git log` must fail Gate E with a timeout error, never stall."""
    base = "a" * 40
    calls: list[dict[str, object]] = []

    def hung_run(*args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        calls.append(dict(kwargs))
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=kwargs.get("timeout"))

    monkeypatch.setattr(protocol.subprocess, "run", hung_run)
    errors = protocol.validate_gate(
        "E",
        {
            "base_sha": base,
            "workspace": str(tmp_path),
            "push_record": {
                "commit_sha": "b" * 40,
                "publish_count_this_cycle": 1,
                "publish_command": "git push",
                "base_sha": base,
                "workspace": str(tmp_path),
            },
        },
    )
    assert calls and calls[0].get("timeout") == protocol.GIT_TIMEOUT_S
    assert any("timed out" in item for item in errors), errors


def _audit_handoff(head: str) -> dict:
    return {
        "schema_version": "l9.pr-audit.remediation-handoff.v2.0",
        "pr_bindings": [{"pr_number": 7, "head_sha": head}],
        "work_units": [
            {
                "finding_id": "audit-1",
                "mutation_eligible": True,
                "affected_prs": [7],
                "write_surfaces": ["ops/autonomy/pr_fleet.py"],
                "observed_behavior": "stale head must not become a current finding",
            }
        ],
    }


def test_audit_findings_stay_bound_to_the_live_head() -> None:
    live = "a" * 40
    current = protocol.normalize_audit_findings(_audit_handoff(live), 7, head_sha=live)
    assert [item["id"] for item in current] == ["audit-1"]
    stale = protocol.normalize_audit_findings(_audit_handoff("b" * 40), 7, head_sha=live)
    assert stale == []
    unbound = protocol.normalize_audit_findings(
        {"work_units": _audit_handoff(live)["work_units"]}, 7, head_sha=live
    )
    assert unbound == []
