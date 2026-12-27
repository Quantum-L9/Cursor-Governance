"""pr_board.py must not call an optional red check a blocker, and must find
required checks on a ruleset-only repository.

Each case here is a real observation from the 2026-08-30 nine-repo convergence
run, where the first pass parked six PRs that the second pass merged on the
first attempt.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HELPER = REPO / "ops" / "autonomy" / "pr_board.py"
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_contract  # noqa: E402

# The org-required Core check, read from Core's contract (never a literal here).
CORE_CHECK = core_contract.required_check_name()

import pr_board  # noqa: E402
from pr_board import FIX, LEFTOVER, MERGE, WAIT, board_for, decide, required_checks  # noqa: E402

TARGET = "Quantum-L9/Cursor-Governance"
REQUIRED = ["Lint and Type Check", "Test Suite"]


def _facts(
    *,
    rollup: list[dict],
    required: list[str] | None = None,
    strict: bool = False,
    conflicts: list[str] | None = None,
    merge_state: str = "CLEAN",
    mergeable: str = "MERGEABLE",
    review_decision: str = "APPROVED",
    threads: list[dict] | None = None,
) -> dict:
    return {
        "view": {
            "number": 427,
            "headRefName": "agent/cursor/example",
            "baseRefName": "main",
            "mergeable": mergeable,
            "mergeStateStatus": merge_state,
            "reviewDecision": review_decision,
            "statusCheckRollup": rollup,
            "reviewThreads": {"nodes": threads or []},
        },
        "required": REQUIRED if required is None else required,
        "strict": strict,
        "conflicted_paths": conflicts or [],
    }


def _green() -> list[dict]:
    return [{"name": name, "conclusion": "SUCCESS"} for name in REQUIRED]


def _probe(tmp_path: Path, entry: dict, pr: str = "427") -> str:
    path = tmp_path / "board-probe.json"
    path.write_text(json.dumps({f"{TARGET}#{pr}": entry}), encoding="utf-8")
    return str(path)


def test_optional_red_check_is_fixed_first() -> None:
    """FIX-FIRST (operator directive 2026-12-08): a red non-required check is a fix, not a
    merge with a known failure. It is still not reported as a failing *required* check."""
    rollup = [*_green(), {"name": "GitGuardian Security Checks", "conclusion": "FAILURE"}]
    verdict = decide(_facts(rollup=rollup, merge_state="UNSTABLE"))
    assert verdict["board"] == FIX
    assert verdict["failing_required"] == []
    assert verdict["failing_other"] == ["GitGuardian Security Checks"]
    assert "fix-first" in verdict["reason"]


def test_unstable_with_no_named_check_waits_and_is_not_called_red() -> None:
    """l9-semantic-compiler-engine #231, 2026-12-24: read seconds after a new head, before
    GitHub listed its checks. Calling that red stopped the merge run on a failure nobody had."""
    verdict = decide(_facts(rollup=_green(), merge_state="UNSTABLE"))
    assert verdict["board"] == WAIT
    assert verdict["checks_unlisted"] is True
    assert (verdict["failing_other"], verdict["pending_other"]) == ([], [])
    assert "red" not in verdict["reason"]


def test_a_verdict_without_telemetry_carries_every_field_of_a_normal_one(monkeypatch) -> None:
    """A missing field stopped the same run at #240: absent and null are not the same answer."""
    normal = decide(_facts(rollup=_green()))

    def unreadable(*_args, **_kwargs):
        raise pr_board.BoardError("gh denied")

    monkeypatch.setattr(pr_board, "collect", unreadable)
    verdict = board_for(TARGET, "427")
    assert verdict["board"] == WAIT
    assert set(normal) <= set(verdict)
    assert verdict["merge_state_status"] is None
    assert verdict["unresolved_threads"] is None


def test_pending_optional_check_waits() -> None:
    rollup = [*_green(), {"name": "Slow Scanner", "status": "IN_PROGRESS"}]
    verdict = decide(_facts(rollup=rollup, merge_state="CLEAN"))
    assert verdict["board"] == WAIT
    assert verdict["pending_other"] == ["Slow Scanner"]


def test_generated_only_conflict_is_work_not_a_wall() -> None:
    verdict = decide(
        _facts(
            rollup=_green(),
            mergeable="CONFLICTING",
            merge_state="DIRTY",
            conflicts=["ops/generated/skill-registry.json"],
        )
    )
    assert verdict["board"] == FIX
    assert verdict["generated_only_conflict"] is True
    assert "regenerate" in verdict["reason"]


def test_source_conflict_names_paths() -> None:
    verdict = decide(
        _facts(
            rollup=_green(),
            mergeable="CONFLICTING",
            merge_state="DIRTY",
            conflicts=["ops/autonomy/pr_board.py"],
        )
    )
    assert verdict["board"] == FIX
    assert verdict["generated_only_conflict"] is False
    assert "ops/autonomy/pr_board.py" in verdict["reason"]


def test_strict_policy_behind_base_is_fix_not_leftover() -> None:
    """Strict required checks plus a stale head means catch up, never park."""
    verdict = decide(_facts(rollup=_green(), strict=True, merge_state="BEHIND"))
    assert verdict["board"] == FIX
    assert "catch up" in verdict["reason"]


def test_behind_base_names_the_catch_up_owner() -> None:
    """A BEHIND branch without a queue is owned by catch_up.py (l9-pr-remediation 6.2.0)."""
    owner = pr_board.CATCH_UP_OWNER
    for strict in (True, False):
        verdict = decide(_facts(rollup=_green(), strict=strict, merge_state="BEHIND"))
        assert verdict["board"] == FIX
        assert verdict["catch_up"] is True
        assert verdict["owner"] == owner == "skills/l9-pr-remediation/scripts/catch_up.py"
        # The reason text stays the pinned pre-6.2.0 wording (test_pr_board_queue digests).
        assert owner not in verdict["reason"]
        assert "catch up" in verdict["reason"]


def test_behind_under_a_merge_queue_waits_without_catch_up() -> None:
    """The queue rebuilds the merge group: catch_up.py never owns a queue base."""
    facts = _facts(rollup=_green(), strict=True, merge_state="BEHIND")
    facts["merge_queue"] = True
    verdict = decide(facts)
    assert verdict["board"] == WAIT
    assert "catch_up" not in verdict


def test_failing_check_verdict_carries_no_catch_up_owner() -> None:
    rollup = [{"name": "Lint and Type Check", "conclusion": "FAILURE"}]
    verdict = decide(_facts(rollup=rollup, merge_state="BEHIND", strict=True))
    assert "catch_up" not in verdict and "owner" not in verdict


def test_pending_required_waits() -> None:
    rollup = [
        {"name": "Lint and Type Check", "conclusion": "SUCCESS"},
        {"name": "Test Suite", "status": "IN_PROGRESS"},
    ]
    verdict = decide(_facts(rollup=rollup, merge_state="BLOCKED"))
    assert verdict["board"] == WAIT
    assert verdict["pending_required"] == ["Test Suite"]


def test_required_context_that_never_reported_waits() -> None:
    """A required context absent from the rollup is expected, not passing."""
    verdict = decide(_facts(rollup=[{"name": "Lint and Type Check", "conclusion": "SUCCESS"}]))
    assert verdict["board"] == WAIT
    assert verdict["pending_required"] == ["Test Suite"]


def test_failing_required_is_fix() -> None:
    rollup = [
        {"name": "Lint and Type Check", "conclusion": "FAILURE"},
        {"name": "Test Suite", "conclusion": "SUCCESS"},
    ]
    verdict = decide(_facts(rollup=rollup, merge_state="BLOCKED"))
    assert verdict["board"] == FIX
    assert verdict["failing_required"] == ["Lint and Type Check"]


def test_leftover_requires_a_declaration() -> None:
    """Leftover is an input backed by evidence, never an inference."""
    rollup = [
        {"name": "Lint and Type Check", "conclusion": "FAILURE"},
        {"name": "Test Suite", "conclusion": "SUCCESS"},
    ]
    facts = _facts(rollup=rollup, merge_state="BLOCKED")
    assert decide(facts)["board"] == FIX
    declared = decide(facts, unfixable_checks=("Lint and Type Check",))
    assert declared["board"] == LEFTOVER
    assert "unfixable without editing CI" in declared["reason"]


def test_named_human_decision_is_leftover() -> None:
    verdict = decide(_facts(rollup=_green()), human_decision="ADR needed for retention window")
    assert verdict["board"] == LEFTOVER
    assert "ADR needed" in verdict["reason"]


def test_human_decision_does_not_park_fixable_conflict() -> None:
    verdict = decide(
        _facts(
            rollup=_green(),
            mergeable="CONFLICTING",
            merge_state="DIRTY",
            conflicts=["ops/autonomy/pr_board.py"],
        ),
        human_decision="ADR needed",
    )
    assert verdict["board"] == FIX
    assert "ops/autonomy/pr_board.py" in verdict["reason"]


def test_review_required_is_leftover_not_fix() -> None:
    verdict = decide(
        _facts(rollup=_green(), merge_state="BLOCKED", review_decision="REVIEW_REQUIRED")
    )
    assert verdict["board"] == LEFTOVER
    assert "required approval" in verdict["reason"]


def test_pinned_app_id_beats_same_named_foreign_check() -> None:
    rollup = [
        {"name": "Lint and Type Check", "conclusion": "SUCCESS", "app_id": "999"},
        {"name": "Lint and Type Check", "conclusion": "FAILURE", "app_id": "42"},
        {"name": "Test Suite", "conclusion": "SUCCESS"},
    ]
    facts = _facts(rollup=rollup, merge_state="BLOCKED")
    facts["required_apps"] = {"Lint and Type Check": "42"}
    verdict = decide(facts)
    assert verdict["board"] == FIX
    assert verdict["failing_required"] == ["Lint and Type Check"]


def test_unresolved_thread_is_fix() -> None:
    verdict = decide(
        _facts(rollup=_green(), merge_state="BLOCKED", threads=[{"isResolved": False}])
    )
    assert verdict["board"] == FIX
    assert verdict["unresolved_threads"] == 1


def test_unprotected_base_with_no_required_checks_merges() -> None:
    """A PR stacked on an unprotected agent branch requires nothing.

    Observed on Cursor-Governance #426 and #427, whose bases are agent branches
    carrying neither a ruleset nor branch protection. Calling that `wait` would
    invent the blocker this module exists to delete: an empty required set here
    is an answer, because a failed protection probe degrades to WAIT upstream.
    """
    verdict = decide(_facts(rollup=[], required=[], merge_state="CLEAN"))
    assert verdict["board"] == MERGE
    assert "no required check on this base" in verdict["reason"]


def test_blocked_with_no_required_is_still_not_a_merge() -> None:
    blocked = decide(_facts(rollup=[], required=[], merge_state="BLOCKED"))
    assert blocked["board"] == FIX
    assert "unresolved conversation or a missing approval" in blocked["reason"]


def test_no_evidence_at_all_waits() -> None:
    verdict = decide(_facts(rollup=[], required=[], merge_state=""))
    assert verdict["board"] == WAIT
    assert "never merge on unknown" in verdict["reason"]


def test_blocked_with_green_required_is_not_a_merge() -> None:
    """The observed shape when a conversation is unresolved but checks are green."""
    verdict = decide(_facts(rollup=_green(), merge_state="BLOCKED"))
    assert verdict["board"] == FIX
    assert verdict["failing_required"] == []


def test_draft_is_fix() -> None:
    facts = _facts(rollup=_green())
    facts["view"]["isDraft"] = True
    assert decide(facts)["board"] == FIX


def test_unknown_merge_state_with_green_required_waits() -> None:
    """UNKNOWN is an epistemic state, not a merge verdict (fail-closed).

    Green required checks say nothing about mergeability GitHub has not yet
    computed; the watch loop re-polls until the word arrives. Skill law 17:
    unknown telemetry degrades to `wait`, never to `merge`.
    """
    verdict = decide(_facts(rollup=_green(), merge_state="UNKNOWN"))
    assert verdict["board"] == WAIT
    assert verdict["failing_required"] == []
    assert "has not finished computing mergeability" in verdict["reason"]
    assert "stack_safe_merge.py --run" not in verdict["reason"]


def test_failing_required_before_behind_does_not_say_catch_up() -> None:
    rollup = [
        {"name": "Lint and Type Check", "conclusion": "FAILURE"},
        {"name": "Test Suite", "conclusion": "SUCCESS"},
    ]
    verdict = decide(_facts(rollup=rollup, merge_state="BEHIND", strict=True))
    assert verdict["board"] == FIX
    assert verdict["failing_required"] == ["Lint and Type Check"]
    assert "catch up" not in verdict["reason"]
    assert "Lint and Type Check" in verdict["reason"]


def test_ruleset_only_repo_reports_required_checks(monkeypatch) -> None:
    """The regression that matters: no branch protection, gates in a ruleset.

    Reading protection alone returns zero contexts, and zero contexts reads as
    "nothing is blocking" — which is how an unready PR gets called mergeable.
    """
    rules = [
        {"type": "deletion"},
        {
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": True,
                "required_status_checks": [
                    {"context": "Ruff Lint & Format"},
                    {"context": "Static Analysis"},
                    {"context": "Pure Python Tests"},
                ],
            },
        },
    ]

    def fake_gh(args: list[str]):
        if args[0] == "api" and "/rules/branches/" in args[1]:
            return rules
        if args[0] == "api" and "/protection" in args[1]:
            raise RuntimeError("HTTP 404: Branch not protected")
        raise AssertionError(f"unexpected gh call: {args}")

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    contexts, strict = required_checks("cryptoxdog/IB-Odoo_19", "Staging")
    assert contexts == ["Ruff Lint & Format", "Static Analysis", "Pure Python Tests"]
    assert strict is True


def test_workflows_rule_paths_are_collected() -> None:
    """Org ruleset 21895545 shape: a required *workflow*, not a named context.

    Observed 2026-09-01 on the Quantum-L9 convergence run: the board reported
    `required_checks: []` on repos gated by the org-ci workflows rule, and the
    BLOCKED reason blamed reviews instead of the unrun required workflow.
    """
    rules = [
        {"type": "deletion"},
        {
            "type": "workflows",
            "parameters": {
                "do_not_enforce_on_create": True,
                "workflows": [
                    {
                        "repository_id": 1285564308,
                        "path": ".github/workflows/org-ci.yml",
                        "ref": "refs/heads/main",
                    }
                ],
            },
        },
    ]
    assert pr_board.ruleset_required_workflows(rules) == [
        {"path": ".github/workflows/org-ci.yml", "repository_id": "1285564308"}
    ]


def test_unmatched_required_workflow_blocked_is_pending_not_reviews() -> None:
    """BLOCKED + a workflows rule the probe could not match = pending workflow."""
    facts = _facts(rollup=_green(), merge_state="BLOCKED")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    verdict = decide(facts)
    assert verdict["board"] == WAIT
    assert "org-ci.yml" in verdict["reason"]
    assert "unresolved conversation" not in verdict["reason"]
    assert verdict["pending_workflows"] == [".github/workflows/org-ci.yml"]


def test_matched_required_workflow_failing_job_is_fix() -> None:
    rollup = [
        *_green(),
        {
            "name": CORE_CHECK,
            "conclusion": "FAILURE",
            "workflowName": "L9 Org CI",
        },
    ]
    facts = _facts(rollup=rollup, merge_state="BLOCKED")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    facts["required_workflow_names"] = {".github/workflows/org-ci.yml": "L9 Org CI"}
    verdict = decide(facts)
    assert verdict["board"] == FIX
    assert CORE_CHECK in verdict["reason"]
    assert verdict["failing_workflow_jobs"] == {".github/workflows/org-ci.yml": [CORE_CHECK]}


def test_same_named_optional_red_does_not_override_required_green() -> None:
    """Display-name collision: required SUCCESS + optional FAILURE → keep SUCCESS."""
    rollup = [
        {
            "name": CORE_CHECK,
            "conclusion": "SUCCESS",
            "workflowName": "L9 Org CI",
        },
        {
            "name": CORE_CHECK,
            "conclusion": "FAILURE",
            "workflowName": "L9 Org CI",
        },
    ]
    facts = _facts(rollup=rollup, required=[], merge_state="UNSTABLE")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    facts["required_workflow_names"] = {".github/workflows/org-ci.yml": "L9 Org CI"}
    verdict = decide(facts)
    # The required workflow job keeps its SUCCESS; the optional same-named FAILURE is
    # still red, so FIX-FIRST (2026-12-08) makes the board a fix, not a merge.
    assert verdict["failing_workflow_jobs"] == {}
    assert verdict["board"] == FIX


def test_unfixable_declaration_covers_required_workflow_job() -> None:
    rollup = [
        {
            "name": CORE_CHECK,
            "conclusion": "FAILURE",
            "workflowName": "L9 Org CI",
        }
    ]
    facts = _facts(rollup=rollup, required=[], merge_state="BLOCKED")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    facts["required_workflow_names"] = {".github/workflows/org-ci.yml": "L9 Org CI"}
    assert decide(facts)["board"] == FIX
    leftover = decide(facts, unfixable_checks=(".github/workflows/org-ci.yml",))
    assert leftover["board"] == LEFTOVER
    assert "unfixable without editing CI" in leftover["reason"]


def test_branch_rules_non_list_is_board_error(monkeypatch) -> None:
    def fake_gh(_args: list[str]):
        return {"message": "Not Found"}

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    try:
        pr_board._branch_rules(TARGET, "main")
        raise AssertionError("expected BoardError")
    except pr_board.BoardError as exc:
        assert "non-list" in str(exc)


def test_matched_required_workflow_pending_job_waits() -> None:
    rollup = [
        *_green(),
        {
            "name": CORE_CHECK,
            "status": "IN_PROGRESS",
            "workflowName": "L9 Org CI",
        },
    ]
    facts = _facts(rollup=rollup, merge_state="BLOCKED")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    facts["required_workflow_names"] = {".github/workflows/org-ci.yml": "L9 Org CI"}
    verdict = decide(facts)
    assert verdict["board"] == WAIT
    assert verdict["pending_workflows"] == [".github/workflows/org-ci.yml"]


def test_satisfied_workflow_merge_reason_never_claims_unprotected_base() -> None:
    rollup = [
        {
            "name": CORE_CHECK,
            "conclusion": "SUCCESS",
            "workflowName": "L9 Org CI",
        }
    ]
    facts = _facts(rollup=rollup, required=[], merge_state="CLEAN")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    facts["required_workflow_names"] = {".github/workflows/org-ci.yml": "L9 Org CI"}
    verdict = decide(facts)
    assert verdict["board"] == MERGE
    assert "no required check on this base" not in verdict["reason"]
    assert "org-ci.yml" in verdict["reason"]


def test_unmatched_workflow_on_merge_ready_state_still_merges() -> None:
    """CLEAN means GitHub itself says the gates are green; an unmatched workflow must not
    invent a wait, only rewrite the unprotected-base reason. (UNSTABLE, a red optional
    check, is a fix under FIX-FIRST: test_optional_red_check_is_fixed_first.)"""
    facts = _facts(rollup=[], required=[], merge_state="CLEAN")
    facts["required_workflows"] = [".github/workflows/org-ci.yml"]
    verdict = decide(facts)
    assert verdict["board"] == MERGE
    assert "no required check on this base" not in verdict["reason"]
    assert "satisfied" not in verdict["reason"]
    assert "rollup unmatched" in verdict["reason"]


def test_both_protection_sources_union_without_duplicates(monkeypatch) -> None:
    def fake_gh(args: list[str]):
        if "/rules/branches/" in args[1]:
            return [
                {
                    "type": "required_status_checks",
                    "parameters": {"required_status_checks": [{"context": "Test Suite"}]},
                }
            ]
        return {
            "required_status_checks": {"contexts": ["Test Suite", "Legacy Gate"], "strict": True}
        }

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    contexts, strict = required_checks(TARGET, "main")
    assert contexts == ["Test Suite", "Legacy Gate"]
    assert strict is True


def test_unknown_telemetry_degrades_to_wait(tmp_path: Path, monkeypatch) -> None:
    probe = tmp_path / "empty.json"
    probe.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("L9_PR_BOARD_PROBE_FILE", str(probe))
    verdict = board_for(TARGET, "427")
    assert verdict["board"] == WAIT
    assert "never merge on unknown" in verdict["reason"]


def test_cli_json_and_receipt(tmp_path: Path) -> None:
    entry = {
        "pr": {
            "number": 427,
            "headRefName": "agent/cursor/example",
            "baseRefName": "main",
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "UNSTABLE",
            "reviewDecision": "APPROVED",
            "statusCheckRollup": [*_green(), {"name": "Optional Scanner", "conclusion": "FAILURE"}],
            "reviewThreads": {"nodes": []},
        },
        "required_checks": REQUIRED,
        "strict": False,
    }
    env = {**os.environ, "L9_PR_BOARD_PROBE_FILE": _probe(tmp_path, entry)}
    proc = subprocess.run(
        [sys.executable, str(HELPER), "--repo", TARGET, "--pr", "427", "--json"],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    # FIX-FIRST (2026-12-08): the red "Optional Scanner" makes this a fix, not a merge.
    assert payload["board"] == FIX
    assert payload["failing_other"] == ["Optional Scanner"]
    receipt = tmp_path / ".l9" / "pr" / "board-427.json"
    assert receipt.is_file()
    assert json.loads(receipt.read_text(encoding="utf-8"))["board"] == FIX


def test_helper_never_merges() -> None:
    """This module advises. stack_safe_merge.py --run is the only executor."""
    source = HELPER.read_text(encoding="utf-8")
    assert "gh pr merge" not in source
    assert "stack_safe_merge.py --run" in source


# --- GraphQL-refusing surfaces -------------------------------------------
# A model-controlled surface serves REST and 403s GraphQL wholesale. `gh pr
# view` is GraphQL, so the single call that fed the whole ladder took every
# verdict to "telemetry unavailable" -> WAIT: a merge gate no correct action
# could clear. These pin the REST reconstruction that keeps the board computed.

GRAPHQL_403 = (
    "HTTP 403: This GraphQL query is not enabled for this session — only the "
    "pinned set of PR-review operations is served."
)


def _rest_only_gh(
    pull, *, check_runs=(), runs=(), statuses=(), reviews=(), threads=(), rules=None, calls=None
):
    """A gh double that answers REST and refuses every GraphQL entry point.

    ``threads`` is the whole ``ccr/review_threads`` listing, served 100 per page.
    ``rules`` (a list) scripts the base's rules endpoint and a 404 for classic
    protection; left None, both stay unscripted. ``calls`` records every endpoint.
    """

    def fake_gh(args: list[str]):
        if calls is not None:
            calls.append(args[1] if len(args) > 1 else args[0])
        if args[0] == "pr":
            raise RuntimeError(GRAPHQL_403)
        if args[0] == "api" and args[1] == "graphql":
            raise RuntimeError(GRAPHQL_403)
        endpoint = args[1] if len(args) > 1 else ""
        if endpoint.endswith("/pulls/512"):
            return pull
        if "/pulls/512/reviews" in endpoint:
            return list(reviews)
        if "/pulls/512/ccr/review_threads" in endpoint:
            page = int(endpoint.split("&page=")[1]) if "&page=" in endpoint else 1
            return list(threads)[(page - 1) * 100 : page * 100]
        if rules is not None and "/rules/branches/" in endpoint:
            return list(rules)
        if rules is not None and endpoint.endswith("/protection"):
            raise RuntimeError("HTTP 404: Branch not protected")
        if "/check-runs" in endpoint:
            return {"check_runs": list(check_runs)}
        if "/actions/runs" in endpoint:
            return {"workflow_runs": list(runs)}
        if endpoint.endswith("/status"):
            return {"statuses": list(statuses)}
        raise AssertionError(f"unexpected gh call: {args}")

    return fake_gh


_PULL = {
    "number": 512,
    "draft": False,
    "mergeable": True,
    "mergeable_state": "clean",
    "head": {"ref": "feat/x", "sha": "deadbeef"},
    "base": {"ref": "main"},
}


def test_rest_fallback_answers_when_graphql_is_refused(monkeypatch) -> None:
    """The regression: GraphQL 403 must not read as unknown telemetry."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=[
                {"name": "Test Suite", "status": "completed", "conclusion": "success"},
            ],
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert view["mergeStateStatus"] == "CLEAN"
    assert view["mergeable"] == "MERGEABLE"
    assert view["headRefOid"] == "deadbeef"
    assert view["baseRefName"] == "main"
    assert view["isDraft"] is False
    assert _rollup_states_of(view) == {"Test Suite": "SUCCESS"}


def _rollup_states_of(view) -> dict:
    return pr_board._rollup_states(view, {})


def test_rest_fallback_running_check_is_pending_not_success(monkeypatch) -> None:
    """No conclusion yet must rank pending; a blank must never read as green."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=[
                {"name": "Test Suite", "status": "in_progress", "conclusion": None},
            ],
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert _rollup_states_of(view) == {"Test Suite": "IN_PROGRESS"}
    assert "IN_PROGRESS" in pr_board.PENDING_STATES


def test_rest_fallback_carries_app_identity_and_workflow_name(monkeypatch) -> None:
    """Pinned-app matching and required-workflow matching both need identity."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=[
                {
                    "name": "gates",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"id": 15368},
                    "check_suite": {"id": 77},
                }
            ],
            runs=[{"check_suite_id": 77, "name": "org-ci"}],
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    node = view["statusCheckRollup"][0]
    assert pr_board._rollup_app_id(node) == "15368"
    assert pr_board._workflow_job_states(view, "org-ci") == {"gates": "SUCCESS"}


def test_rest_fallback_legacy_status_contexts_are_kept(monkeypatch) -> None:
    """Commit statuses are rollup nodes too; dropping them loses a gate."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(_PULL, statuses=[{"context": "semgrep/scan", "state": "success"}]),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert _rollup_states_of(view)["semgrep/scan"] == "SUCCESS"


def test_rest_fallback_conflicting_pull_is_not_mergeable(monkeypatch) -> None:
    """mergeable:false is CONFLICTING, which the ladder turns into FIX."""
    pull = {**_PULL, "mergeable": False, "mergeable_state": "dirty"}
    monkeypatch.setattr(pr_board, "_gh_json", _rest_only_gh(pull))
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert view["mergeable"] == "CONFLICTING"
    assert view["mergeStateStatus"] == "DIRTY"


def test_rest_fallback_unknown_mergeable_stays_unknown(monkeypatch) -> None:
    """GitHub computes mergeability async; null must degrade to WAIT, not MERGE."""
    pull = {**_PULL, "mergeable": None, "mergeable_state": "unknown"}
    monkeypatch.setattr(pr_board, "_gh_json", _rest_only_gh(pull))
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert view["mergeable"] == "UNKNOWN"
    assert view["mergeStateStatus"] not in pr_board.MERGE_READY_STATES


def test_rest_fallback_changes_requested_survives(monkeypatch) -> None:
    """reviewDecision is a real blocker and REST must still surface it."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            reviews=[
                {"user": {"login": "alice"}, "state": "APPROVED"},
                {"user": {"login": "bob"}, "state": "CHANGES_REQUESTED"},
            ],
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert view["reviewDecision"] == "CHANGES_REQUESTED"


def test_rest_fallback_dismissed_review_clears_that_reviewer(monkeypatch) -> None:
    """A dismissed block is the reviewer's latest word, not a standing wall."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            reviews=[
                {"user": {"login": "bob"}, "state": "CHANGES_REQUESTED"},
                {"user": {"login": "bob"}, "state": "DISMISSED"},
            ],
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert view["reviewDecision"] == ""


def test_both_transports_dead_is_still_a_board_error(monkeypatch) -> None:
    """Fail closed: no telemetry at all must never become a merge."""

    def dead_gh(args: list[str]):
        raise RuntimeError("gh not on PATH")

    monkeypatch.setattr(pr_board, "_gh_json", dead_gh)
    try:
        pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    except pr_board.BoardError as exc:
        assert "REST fallback failed" in str(exc)
    else:
        raise AssertionError("dead telemetry must raise BoardError")


def test_protection_403_is_a_silent_source_not_lost_telemetry(monkeypatch) -> None:
    """An App token cannot read classic protection; rulesets still answer.

    Failing closed here parked every PR in the repo on a token scope. The
    BLOCKED backstop above is what keeps that safe, not the protection read.
    """
    rules = [
        {
            "type": "required_status_checks",
            "parameters": {"required_status_checks": [{"context": "Test Suite"}]},
        }
    ]

    def fake_gh(args: list[str]):
        if args[0] == "api" and "/rules/branches/" in args[1]:
            return rules
        if args[0] == "api" and "/protection" in args[1]:
            raise RuntimeError("gh: Resource not accessible by integration (HTTP 403)")
        raise AssertionError(f"unexpected gh call: {args}")

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    contexts, strict = required_checks("Quantum-L9/Cursor-Governance", "main")
    assert contexts == ["Test Suite"]
    assert strict is False


def test_protection_probe_real_break_still_fails_closed(monkeypatch) -> None:
    """A 500 or a network fault is unknown telemetry and must still raise."""

    def fake_gh(args: list[str]):
        if args[0] == "api" and "/rules/branches/" in args[1]:
            return []
        raise RuntimeError("HTTP 500: Internal Server Error")

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    try:
        pr_board.protection_required("Quantum-L9/Cursor-Governance", "main")
    except pr_board.BoardError:
        pass
    else:
        raise AssertionError("a broken protection probe must raise BoardError")


# --- #797: superseded check-runs on the same SHA ---------------------------


def _run(name, conclusion, started, run_id, suite):
    return {
        "id": run_id,
        "name": name,
        "status": "completed",
        "conclusion": conclusion,
        "started_at": started,
        "app": {"id": 15368},
        "check_suite": {"id": suite},
    }


def _ci_runs(*suites):
    """The actions/runs listing GitHub returns for re-runs of one workflow: every
    Actions suite on the head is named, and all of them are the same workflow."""
    return [{"check_suite_id": suite, "name": "CI"} for suite in suites]


def test_rest_fallback_superseded_cancelled_runs_do_not_count(monkeypatch) -> None:
    """A concurrency-cancelled sibling run must not outvote the live run."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=[
                _run("Pure Python Tests", "success", "2026-10-30T10:05:00Z", 124289319462, 2),
                _run("CI Gate Result", "success", "2026-10-30T10:09:00Z", 124290761548, 2),
                _run("Pure Python Tests", "cancelled", "2026-10-30T10:00:00Z", 124287800495, 1),
                _run("CI Gate Result", "failure", "2026-10-30T10:04:00Z", 124289287795, 1),
            ],
            runs=_ci_runs(1, 2),
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert _rollup_states_of(view) == {
        "Pure Python Tests": "SUCCESS",
        "CI Gate Result": "SUCCESS",
    }


def test_rest_fallback_newer_failure_still_wins(monkeypatch) -> None:
    """Collapsing keeps the latest run, so a fresh red is never hidden."""
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=[
                _run("Test Suite", "success", "2026-10-30T10:00:00Z", 10, 1),
                _run("Test Suite", "failure", "2026-10-30T10:05:00Z", 11, 2),
            ],
            runs=_ci_runs(1, 2),
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert _rollup_states_of(view) == {"Test Suite": "FAILURE"}


def test_rest_fallback_queued_rerun_ranks_newest(monkeypatch) -> None:
    """A re-run not yet started outranks the old red: it is pending, never green."""
    queued = {
        "id": 12,
        "name": "Test Suite",
        "status": "queued",
        "conclusion": None,
        "started_at": None,
        "app": {"id": 15368},
        "check_suite": {"id": 3},
    }
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=[_run("Test Suite", "failure", "2026-10-30T10:00:00Z", 10, 1), queued],
            runs=_ci_runs(1, 3),
        ),
    )
    view = pr_board._pr_view("Quantum-L9/Cursor-Governance", "512")
    assert _rollup_states_of(view) == {"Test Suite": "QUEUED"}


# --- Review threads on a REST-only surface (2026-12-18) ---------------------
# On a surface that refuses GraphQL the thread count came back None, the board
# counted 0 unresolved threads, and a PR with open conversations read `merge`.
# The count is now read over REST `ccr/review_threads` there, and a count no
# transport can give is unknown telemetry (`wait`), never zero.

_TEST_SUITE_RULES = [
    {
        "type": "required_status_checks",
        "parameters": {"required_status_checks": [{"context": "Test Suite"}]},
    }
]
_TEST_SUITE_GREEN = [{"name": "Test Suite", "status": "completed", "conclusion": "success"}]


def _thread(resolved: bool) -> dict:
    return {"resolved": resolved, "comment_ids": [1]}


def test_rest_three_unresolved_threads_is_a_fix(monkeypatch) -> None:
    """The regression: a clean, green PR with 3 open threads is `fix`, not `merge`."""
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    calls: list[str] = []
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=_TEST_SUITE_GREEN,
            threads=[_thread(False), _thread(True), _thread(False), _thread(False)],
            rules=_TEST_SUITE_RULES,
            calls=calls,
        ),
    )
    verdict = board_for(TARGET, "512")
    assert verdict["board"] == FIX
    assert verdict["unresolved_threads"] == 3
    assert "3 unresolved review thread(s)" in verdict["reason"]
    # REST-only: the REST route answered, GraphQL was never asked for threads.
    assert any("/pulls/512/ccr/review_threads" in call for call in calls)
    assert "graphql" not in calls


def test_rest_all_threads_resolved_is_a_merge(monkeypatch) -> None:
    """The same PR with every thread resolved merges: the count is read, not assumed."""
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    monkeypatch.setattr(
        pr_board,
        "_gh_json",
        _rest_only_gh(
            _PULL,
            check_runs=_TEST_SUITE_GREEN,
            threads=[_thread(True), _thread(True)],
            rules=_TEST_SUITE_RULES,
        ),
    )
    verdict = board_for(TARGET, "512")
    assert verdict["board"] == MERGE
    assert verdict["unresolved_threads"] == 0


def test_both_thread_transports_failing_is_a_wait(monkeypatch) -> None:
    """No transport can count the threads: `wait` on unknown telemetry, never `merge`."""
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    rest = _rest_only_gh(_PULL, check_runs=_TEST_SUITE_GREEN, rules=_TEST_SUITE_RULES)

    def fake_gh(args: list[str]):
        if len(args) > 1 and "ccr/review_threads" in args[1]:
            raise RuntimeError("HTTP 502: Bad Gateway")
        return rest(args)

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    verdict = board_for(TARGET, "512")
    assert verdict["board"] == WAIT
    assert "telemetry unavailable" in verdict["reason"]
    assert "review threads unreadable" in verdict["reason"]
    assert "REST: HTTP 502" in verdict["reason"]
    assert "GraphQL: HTTP 403" in verdict["reason"]


def test_malformed_thread_listing_is_unknown_not_zero(monkeypatch) -> None:
    """A non-list REST answer is not an empty listing."""
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    rest = _rest_only_gh(_PULL)

    def fake_gh(args: list[str]):
        if len(args) > 1 and "ccr/review_threads" in args[1]:
            return {"message": "Not Found"}
        return rest(args)

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    try:
        pr_board.fetch_review_threads(TARGET, "512")
    except pr_board.BoardError as exc:
        assert "expected a list" in str(exc)
    else:
        raise AssertionError("a malformed thread listing must raise BoardError")


def test_rest_threads_past_one_hundred_are_counted(monkeypatch) -> None:
    """The 101st thread is on page 2; it is the unresolved one."""
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    calls: list[str] = []
    threads = [_thread(True)] * 100 + [_thread(False)]
    monkeypatch.setattr(pr_board, "_gh_json", _rest_only_gh(_PULL, threads=threads, calls=calls))
    view = {"reviewThreads": pr_board.fetch_review_threads(TARGET, "512")}
    assert pr_board._unresolved_threads(view) == 1
    assert len(view["reviewThreads"]["nodes"]) == 101
    assert [c for c in calls if "ccr/review_threads" in c] == [
        f"repos/{TARGET}/pulls/512/ccr/review_threads?per_page=100",
        f"repos/{TARGET}/pulls/512/ccr/review_threads?per_page=100&page=2",
    ]


def test_rest_server_that_ignores_page_does_not_loop(monkeypatch) -> None:
    """A route that repeats the same full page for every `page` ends the listing."""
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    full = [{"resolved": i % 2 == 0, "comment_ids": [i]} for i in range(100)]

    def fake_gh(args: list[str]):
        assert "ccr/review_threads" in args[1]
        return list(full)

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    threads = pr_board.fetch_review_threads(TARGET, "512")
    assert pr_board._unresolved_threads({"reviewThreads": threads}) == 50


def test_graphql_threads_follow_the_cursor_past_one_hundred(monkeypatch) -> None:
    """On a GraphQL surface the second page is requested with the end cursor."""
    monkeypatch.setattr(pr_board, "_rest_only", lambda: False)
    seen: list[list[str]] = []

    def fake_gh(args: list[str]):
        assert args[:2] == ["api", "graphql"], args
        seen.append(args)
        second = "cursor=CUR1" in args
        block = {
            "nodes": [{"isResolved": False}] if second else [{"isResolved": True}] * 100,
            "pageInfo": {"hasNextPage": not second, "endCursor": "" if second else "CUR1"},
        }
        return {"data": {"repository": {"pullRequest": {"reviewThreads": block}}}}

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    threads = pr_board.fetch_review_threads(TARGET, "512")
    assert len(threads["nodes"]) == 101
    assert pr_board._unresolved_threads({"reviewThreads": threads}) == 1
    assert len(seen) == 2
    assert "cursor=CUR1" not in seen[0]


def test_graphql_surface_falls_back_to_rest_threads(monkeypatch) -> None:
    """Off a REST-only surface GraphQL is asked first and REST is the fallback."""
    monkeypatch.setattr(pr_board, "_rest_only", lambda: False)
    calls: list[str] = []
    monkeypatch.setattr(
        pr_board, "_gh_json", _rest_only_gh(_PULL, threads=[_thread(False)], calls=calls)
    )
    threads = pr_board.fetch_review_threads(TARGET, "512")
    assert pr_board._unresolved_threads({"reviewThreads": threads}) == 1
    assert calls[0] == "graphql"
    assert "ccr/review_threads" in calls[1]


# --- Batch mode: --prs for board verdicts -----------------------------------


def _batch_gh(numbers, calls, *, base="main"):
    """REST-only double for several clean, green PRs on one base."""

    def fake_gh(args: list[str]):
        if args[0] == "pr" or args[1] == "graphql":
            raise RuntimeError(GRAPHQL_403)
        endpoint = args[1]
        calls.append(endpoint)
        for number in numbers:
            stem = f"repos/{TARGET}/pulls/{number}"
            if endpoint == stem:
                return {
                    **_PULL,
                    "number": number,
                    "head": {"ref": f"feat/{number}", "sha": f"sha{number}"},
                    "base": {"ref": base},
                }
            if endpoint.startswith(stem + "/reviews"):
                return []
            if endpoint.startswith(stem + "/ccr/review_threads"):
                return [_thread(False)] if number == numbers[-1] else []
        if "/check-runs" in endpoint:
            return {"check_runs": _TEST_SUITE_GREEN}
        if "/actions/runs" in endpoint:
            return {"workflow_runs": []}
        if endpoint.endswith("/status"):
            return {"statuses": []}
        if endpoint == f"repos/{TARGET}/rules/branches/{base}":
            return _TEST_SUITE_RULES
        if endpoint == f"repos/{TARGET}/branches/{base}/protection":
            raise RuntimeError("HTTP 404: Branch not protected")
        raise AssertionError(f"unexpected gh call: {args}")

    return fake_gh


def test_prs_batch_fetches_base_rules_once(monkeypatch, tmp_path, capsys) -> None:
    """Three PRs on one base: one rules fetch, one protection fetch, a line and a receipt each."""
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    monkeypatch.chdir(tmp_path)
    calls: list[str] = []
    monkeypatch.setattr(pr_board, "_gh_json", _batch_gh([601, 602, 603], calls))
    assert pr_board.main(["--repo", TARGET, "--prs", "601, 602,603"]) == 0
    assert calls.count(f"repos/{TARGET}/rules/branches/main") == 1
    assert calls.count(f"repos/{TARGET}/branches/main/protection") == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 3
    assert lines[0].startswith("board=merge pr=601 reason=")
    assert lines[1].startswith("board=merge pr=602 reason=")
    assert lines[2].startswith("board=fix pr=603 reason=1 unresolved review thread(s)")
    for number, board in ((601, MERGE), (602, MERGE), (603, FIX)):
        receipt = tmp_path / ".l9" / "pr" / f"board-{number}.json"
        saved = json.loads(receipt.read_text(encoding="utf-8"))
        assert saved["board"] == board
        assert saved["pr"] == number


def test_prs_batch_json_is_one_object_per_line(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pr_board, "_gh_json", _batch_gh([601, 602], []))
    assert pr_board.main(["--repo", TARGET, "--prs", "601,602", "--json", "--no-receipt"]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(row["pr"], row["board"]) for row in rows] == [(601, MERGE), (602, FIX)]
    assert not (tmp_path / ".l9").exists()


def test_without_a_shared_cache_each_pr_fetches_its_own_rules(monkeypatch) -> None:
    """The reuse comes from the shared cache, not from hidden module state."""
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(pr_board, "_rest_only", lambda: True)
    calls: list[str] = []
    monkeypatch.setattr(pr_board, "_gh_json", _batch_gh([601, 602], calls))
    board_for(TARGET, "601")
    board_for(TARGET, "602")
    assert calls.count(f"repos/{TARGET}/rules/branches/main") == 2
    calls.clear()
    cache = pr_board.BaseFactsCache()
    board_for(TARGET, "601", cache=cache)
    board_for(TARGET, "602", cache=cache)
    assert calls.count(f"repos/{TARGET}/rules/branches/main") == 1


def test_cache_does_not_keep_a_failed_rules_probe(monkeypatch) -> None:
    """A rules probe that raised is retried by the next PR, never remembered as empty."""
    answers: list[object] = [RuntimeError("HTTP 502"), _TEST_SUITE_RULES]

    def fake_gh(args: list[str]):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    cache = pr_board.BaseFactsCache()
    try:
        cache.branch_rules(TARGET, "main")
    except pr_board.BoardError:
        pass
    else:
        raise AssertionError("a failed rules probe must raise BoardError")
    assert cache.branch_rules(TARGET, "main") == _TEST_SUITE_RULES
    assert cache.branch_rules(TARGET, "main") == _TEST_SUITE_RULES
    assert answers == []


def test_cache_resolves_a_required_workflow_name_once_per_base(monkeypatch) -> None:
    """The display name of a required workflow is a base fact: looked up once."""
    calls: list[str] = []
    workflows = [{"path": ".github/workflows/ci.yml", "repository_id": ""}]

    def fake_gh(args: list[str]):
        calls.append(args[1])
        assert args[1] == f"repos/{TARGET}/actions/workflows/ci.yml", args
        return {"name": "CI"}

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    cache = pr_board.BaseFactsCache()
    expected = ({".github/workflows/ci.yml": "CI"}, {})
    assert cache.workflow_names(TARGET, "main", workflows, "sha1") == expected
    assert cache.workflow_names(TARGET, "main", workflows, "sha2") == expected
    assert len(calls) == 1


def test_receipt_carries_freshness_fields(tmp_path: Path, monkeypatch) -> None:
    entry = {
        "pr": {
            "number": 427,
            "headRefName": "agent/cursor/example",
            "baseRefName": "main",
            "headRefOid": "a" * 40,
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "reviewDecision": "APPROVED",
            "statusCheckRollup": _green(),
            "reviewThreads": {"nodes": []},
            "state": "OPEN",
            "merged": False,
        },
        "required_checks": REQUIRED,
        "strict": False,
        "conflicted_paths": [],
    }
    env_path = _probe(tmp_path, entry)
    monkeypatch.setenv("L9_PR_BOARD_PROBE_FILE", env_path)
    monkeypatch.chdir(tmp_path)
    assert pr_board.main(["--repo", TARGET, "--pr", "427", "--json"]) == 0
    receipt = json.loads((tmp_path / ".l9" / "pr" / "board-427.json").read_text(encoding="utf-8"))
    assert receipt["source"] == pr_board.RECEIPT_SOURCE
    assert receipt["head_sha"] == "a" * 40
    assert receipt["observed_at"]
    assert pr_board.receipt_is_current(receipt, "a" * 40) is True
    assert pr_board.receipt_is_current(receipt, "b" * 40) is False


def test_stale_pending_receipt_is_not_current() -> None:
    receipt = {
        "board": WAIT,
        "pending_required": ["Analyze"],
        "head_sha": "a" * 40,
        "source": pr_board.RECEIPT_SOURCE,
        "observed_at": "2026-12-20T10:24:40+00:00",
    }
    later = pr_board.datetime.fromisoformat("2026-12-20T15:31:53+00:00")
    assert pr_board.receipt_is_current(receipt, "a" * 40, now=later) is False
    receipt["source"] = "local_file"
    assert pr_board.receipt_is_current(receipt, "a" * 40) is False


def test_load_receipt_treats_stale_pending_as_wait(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "board-504.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "pr": 504,
                "board": WAIT,
                "pending_required": ["Analyze"],
                "head_sha": "a" * 40,
                "source": pr_board.RECEIPT_SOURCE,
                "observed_at": "2026-12-20T10:24:40+00:00",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    later = pr_board.datetime.fromisoformat("2026-12-20T15:31:53+00:00")
    loaded = pr_board.load_receipt(504, "a" * 40, root=tmp_path, now=later)
    assert loaded["board"] == WAIT
    assert "re-probe" in loaded["reason"]
    assert loaded.get("pending_required") != ["Analyze"]


def test_pr_and_prs_are_mutually_exclusive(capsys) -> None:
    try:
        pr_board.main(["--repo", TARGET, "--pr", "601", "--prs", "602,603"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("--pr with --prs must be refused")
    assert "mutually exclusive" in capsys.readouterr().err
