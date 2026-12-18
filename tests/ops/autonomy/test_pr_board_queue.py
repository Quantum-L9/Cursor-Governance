"""MQ-e acceptance, items 3 and 5: pr_board is queue-aware and never reports a false wait.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQe_QUEUE_AWARE_PUBLISH_AND_BOARD.md, with its 2026-12-01 amendments.

Every case goes through the live path (``board_for`` -> ``collect`` -> ``decide``) with GitHub
replaced by a scripted ``pr_board._gh_json`` (the seam ``test_pr_board.py`` already uses). Queue
detection reads the base branch's live rules (``repos/{repo}/rules/branches/{base}``, a
``merge_queue`` rule), the same source ``stack_safe_merge.queue_rule`` reads. Any other GitHub
call fails the test, so a detection that cannot be scripted here is a finding.
"""

from __future__ import annotations

import copy
import hashlib
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_contract  # noqa: E402
import pr_board  # noqa: E402
from pr_board import FIX, MERGE, WAIT, board_for  # noqa: E402

CORE_CHECK = core_contract.required_check_name()
ORG_WORKFLOW_PATH = ".github/workflows/org-ci.yml"
ORG_WORKFLOW_REPO_ID = 1285564308
ORG_WORKFLOW_NAME = "Organization CI (Core)"
ORG_WORKFLOW_REPO = "Quantum-L9/l9-ci-core"
# The session proxy refuses `repositories/{id}/...`; the board matches the
# ruleset's id against the PR's own repository and Core's, then reads the
# workflow through `repos/{owner}/{name}/...`.
WORKFLOW_LOOKUP = f"repos/{ORG_WORKFLOW_REPO}/actions/workflows/org-ci.yml"
NUMERIC_WORKFLOW_LOOKUP = f"repositories/{ORG_WORKFLOW_REPO_ID}/actions/workflows/org-ci.yml"
PROXY_REFUSAL = "gh: Resource not accessible by integration (HTTP 403)"
PR = "7"

# Organization ruleset 21895545, as read live from Cursor-Governance main on 2026-12-01.
ORG_RULES = [
    {
        "type": "workflows",
        "ruleset_id": 21895545,
        "ruleset_source_type": "Organization",
        "parameters": {
            "do_not_enforce_on_create": True,
            "workflows": [
                {
                    "path": ORG_WORKFLOW_PATH,
                    "ref": "refs/heads/main",
                    "repository_id": ORG_WORKFLOW_REPO_ID,
                }
            ],
        },
    },
    {
        "type": "required_status_checks",
        "ruleset_id": 21895545,
        "ruleset_source_type": "Organization",
        "parameters": {
            "do_not_enforce_on_create": True,
            "required_status_checks": [{"context": CORE_CHECK}],
            "strict_required_status_checks_policy": False,
        },
    },
]


def _repo_checks(contexts: list[str], strict: bool, integration_id: int | None = None) -> dict:
    checks = [
        {"context": c, **({"integration_id": integration_id} if integration_id else {})}
        for c in contexts
    ]
    return {
        "type": "required_status_checks",
        "ruleset_source_type": "Repository",
        "parameters": {
            "do_not_enforce_on_create": False,
            "required_status_checks": checks,
            "strict_required_status_checks_policy": strict,
        },
    }


def _pull_request_rule(*, thread_resolution: bool, dismiss_stale: bool, extra: bool) -> dict:
    return {
        "type": "pull_request",
        "ruleset_source_type": "Repository",
        "parameters": {
            "allowed_merge_methods": ["merge", "squash", "rebase"],
            "dismiss_stale_reviews_on_push": dismiss_stale,
            "require_extra_approval_for_unattributed_changes": extra,
            "required_approving_review_count": 0,
            "required_review_thread_resolution": thread_resolution,
        },
    }


CG_CONTEXTS = [
    "Lint and Type Check",
    "Test Suite",
    "Root-file append-only gate",
    "governance-self-check",
    "repo-hygiene",
]
CG_RULES = [
    *ORG_RULES,
    {"type": "deletion", "ruleset_source_type": "Repository", "parameters": None},
    {"type": "non_fast_forward", "ruleset_source_type": "Repository", "parameters": None},
    _pull_request_rule(thread_resolution=True, dismiss_stale=True, extra=True),
    _repo_checks(CG_CONTEXTS, strict=True),
]
SDK_CONTEXT = "Lint, type-check, test, coverage"
SDK_APP_ID = 15368
_DELETION = {"type": "deletion", "ruleset_source_type": "Repository", "parameters": None}
_NO_FF = {"type": "non_fast_forward", "ruleset_source_type": "Repository", "parameters": None}
_LINEAR = {
    "type": "required_linear_history",
    "ruleset_source_type": "Repository",
    "parameters": None,
}

# Non-queue repository shapes (amendment item 5), from the master's rule reads of
# 2026-12-01T19:59:33Z (classic protection 404 on all seven repositories):
# organization rules only covers CEG, Constellation.Gate, .github and Gate_SDK.
SHAPES: dict[str, tuple[list[dict], list[str]]] = {
    "org-rules-only": (ORG_RULES, [CORE_CHECK]),
    "eie": (
        [
            *ORG_RULES,
            _DELETION,
            _NO_FF,
            _LINEAR,
            _pull_request_rule(thread_resolution=True, dismiss_stale=True, extra=True),
        ],
        [CORE_CHECK],
    ),
    "l9-ci-core": (
        [
            *ORG_RULES,
            _DELETION,
            _NO_FF,
            _pull_request_rule(thread_resolution=False, dismiss_stale=False, extra=False),
        ],
        [CORE_CHECK],
    ),
    "l9-ci-sdk-strict-two": (
        [*ORG_RULES, _repo_checks([SDK_CONTEXT], strict=True, integration_id=SDK_APP_ID)],
        [CORE_CHECK, SDK_CONTEXT],
    ),
    "cursor-governance-strict-several": (CG_RULES, [CORE_CHECK, *CG_CONTEXTS]),
}

QUEUE_RULE = {
    "type": "merge_queue",
    "ruleset_source_type": "Repository",
    "parameters": {
        "merge_method": "MERGE",
        "grouping_strategy": "ALLGREEN",
        "max_entries_to_build": 5,
        "max_entries_to_merge": 5,
        "min_entries_to_merge": 1,
        "min_entries_to_merge_wait_minutes": 5,
        "check_response_timeout_minutes": 60,
    },
}


def _node(name: str, conclusion: str | None, workflow: str = "") -> dict:
    node: dict = {"name": name, "status": "COMPLETED" if conclusion else "IN_PROGRESS"}
    if conclusion:
        node["conclusion"] = conclusion
    if workflow:
        node["workflowName"] = workflow
    return node


def _rollup(contexts: list[str], *, override: dict[str, str | None] | None = None) -> list[dict]:
    override = override or {}
    nodes = []
    for context in contexts:
        conclusion = override.get(context, "SUCCESS")
        workflow = ORG_WORKFLOW_NAME if context == CORE_CHECK else ""
        node = _node(context, conclusion, workflow)
        if context == SDK_CONTEXT:
            node["app"] = {"databaseId": SDK_APP_ID}
        nodes.append(node)
    return nodes


def _view(contexts: list[str], scenario: str) -> dict:
    merge_state, mergeable, draft = "CLEAN", "MERGEABLE", False
    rollup = _rollup(contexts)
    if scenario == "unstable":
        merge_state = "UNSTABLE"
        rollup.append(_node("optional-lint", "FAILURE"))
    elif scenario == "behind":
        merge_state = "BEHIND"
    elif scenario == "blocked":
        merge_state = "BLOCKED"
    elif scenario == "failing":
        merge_state = "BLOCKED"
        rollup = _rollup(contexts, override={contexts[-1]: "FAILURE"})
    elif scenario == "pending":
        merge_state = "BLOCKED"
        rollup = _rollup(contexts, override={contexts[-1]: None})
    elif scenario == "workflow-running":
        merge_state = "BLOCKED"
        rollup.append(_node("org-ci / sdk", None, ORG_WORKFLOW_NAME))
    elif scenario == "draft":
        draft = True
    elif scenario == "unknown":
        merge_state, mergeable = "UNKNOWN", "UNKNOWN"
    return {
        "number": int(PR),
        "headRefName": "agent/x/lane",
        "baseRefName": "main",
        "headRefOid": "c" * 40,
        "isDraft": draft,
        "mergeable": mergeable,
        "mergeStateStatus": merge_state,
        "reviewDecision": "",
        "statusCheckRollup": rollup,
    }


def _install(
    monkeypatch: pytest.MonkeyPatch,
    repo: str,
    rules: list[dict],
    view: dict,
    *,
    workflow_lookup_fails: bool = False,
) -> None:
    def fake_gh(args: list[str]):
        if args[:2] == ["pr", "view"]:
            return copy.deepcopy(view)
        if args[:2] == ["api", "graphql"]:
            return {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": []}}}}}
        if args == ["api", f"repos/{repo}/rules/branches/main"]:
            return copy.deepcopy(rules)
        if args == ["api", f"repos/{repo}/branches/main/protection"]:
            raise RuntimeError("HTTP 404: Branch not protected")
        if args == ["api", f"repos/{ORG_WORKFLOW_REPO}"]:
            return {"id": ORG_WORKFLOW_REPO_ID, "full_name": ORG_WORKFLOW_REPO}
        if args == ["api", f"repos/{repo}"]:
            return {"id": ORG_WORKFLOW_REPO_ID + 1, "full_name": repo}
        if args == ["api", WORKFLOW_LOOKUP]:
            if workflow_lookup_fails:
                raise RuntimeError(PROXY_REFUSAL)
            return {"name": ORG_WORKFLOW_NAME, "path": ORG_WORKFLOW_PATH}
        raise AssertionError(f"unexpected gh call: {args}")

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    # This double answers review threads over GraphQL: the GraphQL surface, whatever the host.
    monkeypatch.setattr(pr_board, "_rest_only", lambda: False)
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)


SCENARIOS = (
    "clean",
    "unstable",
    "behind",
    "blocked",
    "failing",
    "pending",
    "workflow-running",
    "draft",
    "unknown",
)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- amendment item 5: non-queue bases are byte-identical -------------------------------
#
# (board, sha256(reason)) generated by the auditor from the pre-change tree. The five
# "unstable" rows (a red non-required check) moved from merge to fix with FIX-FIRST
# (operator directive 2026-12-08); every other row is unchanged.
# (origin/main a60a2abdc9ab15752ef33232a604691536ecabce) with these fixtures.

EXPECTED: dict[tuple[str, str], tuple[str, str]] = {
    ("cursor-governance-strict-several", "clean"): (
        "merge",
        "a7ea03996af3e7ab044758d4743d04fbc64d20ded49d0803400eebaa50dc8efb",
    ),
    ("cursor-governance-strict-several", "unstable"): (
        "fix",
        "10a7a6b86578c41fd78550c06074f7c9824d752b627d9afc9edc12b95f376fcb",
    ),
    ("cursor-governance-strict-several", "behind"): (
        "fix",
        "374715f098c1302294539d5fc907fd81723c512116b9f674ae8f2f3fbb93fee1",
    ),
    ("cursor-governance-strict-several", "blocked"): (
        "fix",
        "e494ce7eba64ed626ff75000783d47b435f551360316fb392ab897c4d6f9d0cd",
    ),
    ("cursor-governance-strict-several", "failing"): (
        "fix",
        "c285e4acdc8e9d895f841e1dda17a752909ff6381579a02b911e6ae8c8c57397",
    ),
    ("cursor-governance-strict-several", "pending"): (
        "wait",
        "a1efce5344b3faec5867a550fb36546d157ebcf74555be0b83d449a381fba75e",
    ),
    ("cursor-governance-strict-several", "workflow-running"): (
        "wait",
        "4e5b2d04926e048fb38bc3f641a090010ee023951af8b8ef5560ba8d3c2eaa93",
    ),
    ("cursor-governance-strict-several", "draft"): (
        "fix",
        "8ff16ea40b3bd06b89c06d92425f41d2d93005e9a3f3acc03aa548da91fc7110",
    ),
    ("cursor-governance-strict-several", "unknown"): (
        "wait",
        "199dbdb5131c4990e23ebb5129267a5cc88d1afb43c61dbd8ee518635638852c",
    ),
    ("eie", "clean"): ("merge", "a7ea03996af3e7ab044758d4743d04fbc64d20ded49d0803400eebaa50dc8efb"),
    ("eie", "unstable"): (
        "fix",
        "10a7a6b86578c41fd78550c06074f7c9824d752b627d9afc9edc12b95f376fcb",
    ),
    ("eie", "behind"): ("fix", "6a6999b4f8688d68bc6b99fc6bbd38e3f42321206c84fd7152f3306e7a8ad914"),
    ("eie", "blocked"): ("fix", "e494ce7eba64ed626ff75000783d47b435f551360316fb392ab897c4d6f9d0cd"),
    ("eie", "failing"): ("fix", "62582ce81b91fb0202604898328f3ed8a3dd1cd4ff280f135e8f4f9d5396b8bf"),
    ("eie", "pending"): (
        "wait",
        "87da1f8423019453d236400f24b0851329bd2f08f05058c950b9ed731b858e91",
    ),
    ("eie", "workflow-running"): (
        "wait",
        "4e5b2d04926e048fb38bc3f641a090010ee023951af8b8ef5560ba8d3c2eaa93",
    ),
    ("eie", "draft"): ("fix", "8ff16ea40b3bd06b89c06d92425f41d2d93005e9a3f3acc03aa548da91fc7110"),
    ("eie", "unknown"): (
        "wait",
        "199dbdb5131c4990e23ebb5129267a5cc88d1afb43c61dbd8ee518635638852c",
    ),
    ("l9-ci-core", "clean"): (
        "merge",
        "a7ea03996af3e7ab044758d4743d04fbc64d20ded49d0803400eebaa50dc8efb",
    ),
    ("l9-ci-core", "unstable"): (
        "fix",
        "10a7a6b86578c41fd78550c06074f7c9824d752b627d9afc9edc12b95f376fcb",
    ),
    ("l9-ci-core", "behind"): (
        "fix",
        "6a6999b4f8688d68bc6b99fc6bbd38e3f42321206c84fd7152f3306e7a8ad914",
    ),
    ("l9-ci-core", "blocked"): (
        "fix",
        "e494ce7eba64ed626ff75000783d47b435f551360316fb392ab897c4d6f9d0cd",
    ),
    ("l9-ci-core", "failing"): (
        "fix",
        "62582ce81b91fb0202604898328f3ed8a3dd1cd4ff280f135e8f4f9d5396b8bf",
    ),
    ("l9-ci-core", "pending"): (
        "wait",
        "87da1f8423019453d236400f24b0851329bd2f08f05058c950b9ed731b858e91",
    ),
    ("l9-ci-core", "workflow-running"): (
        "wait",
        "4e5b2d04926e048fb38bc3f641a090010ee023951af8b8ef5560ba8d3c2eaa93",
    ),
    ("l9-ci-core", "draft"): (
        "fix",
        "8ff16ea40b3bd06b89c06d92425f41d2d93005e9a3f3acc03aa548da91fc7110",
    ),
    ("l9-ci-core", "unknown"): (
        "wait",
        "199dbdb5131c4990e23ebb5129267a5cc88d1afb43c61dbd8ee518635638852c",
    ),
    ("l9-ci-sdk-strict-two", "clean"): (
        "merge",
        "a7ea03996af3e7ab044758d4743d04fbc64d20ded49d0803400eebaa50dc8efb",
    ),
    ("l9-ci-sdk-strict-two", "unstable"): (
        "fix",
        "10a7a6b86578c41fd78550c06074f7c9824d752b627d9afc9edc12b95f376fcb",
    ),
    ("l9-ci-sdk-strict-two", "behind"): (
        "fix",
        "374715f098c1302294539d5fc907fd81723c512116b9f674ae8f2f3fbb93fee1",
    ),
    ("l9-ci-sdk-strict-two", "blocked"): (
        "fix",
        "e494ce7eba64ed626ff75000783d47b435f551360316fb392ab897c4d6f9d0cd",
    ),
    ("l9-ci-sdk-strict-two", "failing"): (
        "fix",
        "a85bdd40db182103aeefc67c19634293172d1763481bcd34ea2a994d790918a1",
    ),
    ("l9-ci-sdk-strict-two", "pending"): (
        "wait",
        "5516950432b4acf2508ef8e1c8a61a7f8194d8ad6475c344a4b0ad2e9d0898d4",
    ),
    ("l9-ci-sdk-strict-two", "workflow-running"): (
        "wait",
        "4e5b2d04926e048fb38bc3f641a090010ee023951af8b8ef5560ba8d3c2eaa93",
    ),
    ("l9-ci-sdk-strict-two", "draft"): (
        "fix",
        "8ff16ea40b3bd06b89c06d92425f41d2d93005e9a3f3acc03aa548da91fc7110",
    ),
    ("l9-ci-sdk-strict-two", "unknown"): (
        "wait",
        "199dbdb5131c4990e23ebb5129267a5cc88d1afb43c61dbd8ee518635638852c",
    ),
    ("org-rules-only", "clean"): (
        "merge",
        "a7ea03996af3e7ab044758d4743d04fbc64d20ded49d0803400eebaa50dc8efb",
    ),
    ("org-rules-only", "unstable"): (
        "fix",
        "10a7a6b86578c41fd78550c06074f7c9824d752b627d9afc9edc12b95f376fcb",
    ),
    ("org-rules-only", "behind"): (
        "fix",
        "6a6999b4f8688d68bc6b99fc6bbd38e3f42321206c84fd7152f3306e7a8ad914",
    ),
    ("org-rules-only", "blocked"): (
        "fix",
        "e494ce7eba64ed626ff75000783d47b435f551360316fb392ab897c4d6f9d0cd",
    ),
    ("org-rules-only", "failing"): (
        "fix",
        "62582ce81b91fb0202604898328f3ed8a3dd1cd4ff280f135e8f4f9d5396b8bf",
    ),
    ("org-rules-only", "pending"): (
        "wait",
        "87da1f8423019453d236400f24b0851329bd2f08f05058c950b9ed731b858e91",
    ),
    ("org-rules-only", "workflow-running"): (
        "wait",
        "4e5b2d04926e048fb38bc3f641a090010ee023951af8b8ef5560ba8d3c2eaa93",
    ),
    ("org-rules-only", "draft"): (
        "fix",
        "8ff16ea40b3bd06b89c06d92425f41d2d93005e9a3f3acc03aa548da91fc7110",
    ),
    ("org-rules-only", "unknown"): (
        "wait",
        "199dbdb5131c4990e23ebb5129267a5cc88d1afb43c61dbd8ee518635638852c",
    ),
}


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_non_queue_board_is_byte_identical(
    monkeypatch: pytest.MonkeyPatch, shape: str, scenario: str
) -> None:
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(monkeypatch, repo, rules, _view(contexts, scenario))
    verdict = board_for(repo, PR)
    assert (verdict["board"], _digest(verdict["reason"])) == EXPECTED[(shape, scenario)], (
        shape,
        scenario,
        verdict["board"],
        verdict["reason"],
    )


# --- item 3: under a merge queue, BEHIND is wait (the queue rebuilds the group) ---------


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_behind_under_a_merge_queue_is_wait(monkeypatch: pytest.MonkeyPatch, shape: str) -> None:
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(monkeypatch, repo, [*rules, QUEUE_RULE], _view(contexts, "behind"))
    verdict = board_for(repo, PR)
    assert verdict["board"] == WAIT, verdict
    assert "merge queue" in verdict["reason"].lower(), verdict["reason"]


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_behind_without_a_queue_is_still_fix(monkeypatch: pytest.MonkeyPatch, shape: str) -> None:
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(monkeypatch, repo, rules, _view(contexts, "behind"))
    verdict = board_for(repo, PR)
    assert verdict["board"] == FIX, verdict
    assert "merge queue" not in verdict["reason"].lower()


# --- item 5: an unresolvable required workflow is a named state, never pending ----------


NAMED_STATE = "cannot resolve required workflow:"


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_unresolvable_required_workflow_is_named_not_a_false_wait(
    monkeypatch: pytest.MonkeyPatch, shape: str
) -> None:
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(monkeypatch, repo, rules, _view(contexts, "blocked"), workflow_lookup_fails=True)
    verdict = board_for(repo, PR)
    assert NAMED_STATE in verdict["reason"], verdict["reason"]
    assert "403" in verdict["reason"], verdict["reason"]
    assert ORG_WORKFLOW_PATH not in (verdict.get("pending_workflows") or []), verdict
    assert verdict["board"] not in (WAIT, MERGE), verdict


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_unresolvable_workflow_on_a_green_non_queue_base_still_merges(
    monkeypatch: pytest.MonkeyPatch, shape: str
) -> None:
    """GitHub reports clean with the required contexts green: merge."""
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(monkeypatch, repo, rules, _view(contexts, "clean"), workflow_lookup_fails=True)
    assert board_for(repo, PR)["board"] == MERGE


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_unresolvable_workflow_with_a_red_optional_check_is_fixed_first(
    monkeypatch: pytest.MonkeyPatch, shape: str
) -> None:
    """FIX-FIRST (2026-12-08): unstable (required green, an optional check red) is a fix."""
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(monkeypatch, repo, rules, _view(contexts, "unstable"), workflow_lookup_fails=True)
    verdict = board_for(repo, PR)
    assert verdict["board"] == FIX, verdict
    assert "fix-first" in verdict["reason"], verdict["reason"]


@pytest.mark.parametrize("shape", sorted(SHAPES))
def test_unresolvable_workflow_under_a_queue_base_refuses_with_the_reason(
    monkeypatch: pytest.MonkeyPatch, shape: str
) -> None:
    rules, contexts = SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _install(
        monkeypatch,
        repo,
        [*rules, QUEUE_RULE],
        _view(contexts, "clean"),
        workflow_lookup_fails=True,
    )
    verdict = board_for(repo, PR)
    assert verdict["board"] != MERGE, verdict
    assert NAMED_STATE in verdict["reason"], verdict["reason"]


# --- the ruleset's numeric repository id is read over repos/{owner}/{name} -----------
#
# 2026-12-03: every enqueue from a cloud session was refused because the board read
# the required workflow at `repositories/{id}/...`, which the session proxy refuses
# while it serves `repos/{owner}/{name}/...` (and refuses an organization listing).


def _scripted(monkeypatch: pytest.MonkeyPatch, answers: dict[str, object]) -> list[str]:
    calls: list[str] = []

    def fake_gh(args: list[str]):
        endpoint = args[1]
        calls.append(endpoint)
        answer = answers.get(endpoint)
        if answer is None:
            raise RuntimeError(PROXY_REFUSAL)
        return answer

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh)
    return calls


def test_a_core_required_workflow_is_read_through_core_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _scripted(
        monkeypatch,
        {
            "repos/Quantum-L9/Cursor-Governance": {"id": 1},
            f"repos/{ORG_WORKFLOW_REPO}": {"id": ORG_WORKFLOW_REPO_ID},
            WORKFLOW_LOOKUP: {"name": ORG_WORKFLOW_NAME},
        },
    )
    names, unresolved = pr_board.resolve_workflow_names(
        "Quantum-L9/Cursor-Governance",
        [{"path": ORG_WORKFLOW_PATH, "repository_id": str(ORG_WORKFLOW_REPO_ID)}],
    )
    assert names == {ORG_WORKFLOW_PATH: ORG_WORKFLOW_NAME}
    assert unresolved == {}
    assert NUMERIC_WORKFLOW_LOOKUP not in calls


def test_an_id_matching_no_known_repository_keeps_the_numeric_route_and_its_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _scripted(
        monkeypatch,
        {
            "repos/Quantum-L9/Cursor-Governance": {"id": 1},
            f"repos/{ORG_WORKFLOW_REPO}": {"id": 2},
        },
    )
    names, unresolved = pr_board.resolve_workflow_names(
        "Quantum-L9/Cursor-Governance",
        [{"path": ORG_WORKFLOW_PATH, "repository_id": str(ORG_WORKFLOW_REPO_ID)}],
    )
    assert names == {}
    assert unresolved[ORG_WORKFLOW_PATH].startswith(NUMERIC_WORKFLOW_LOOKUP)
    assert "403" in unresolved[ORG_WORKFLOW_PATH]


def test_a_workflow_in_the_pull_requests_own_repository_needs_no_id_probe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _scripted(
        monkeypatch,
        {"repos/Quantum-L9/x/actions/workflows/ci.yml": {"name": "CI"}},
    )
    names, _ = pr_board.resolve_workflow_names(
        "Quantum-L9/x", [{"path": ".github/workflows/ci.yml", "repository_id": ""}]
    )
    assert names == {".github/workflows/ci.yml": "CI"}
    assert calls == ["repos/Quantum-L9/x/actions/workflows/ci.yml"]
