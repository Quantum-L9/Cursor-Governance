"""MQ-c acceptance: merge_gate denies every enqueue route except stack_safe_merge.py.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQc_GATE_DENIES_OTHER_ENQUEUE.md, including the 2026-12-01 amendment (non-queue merging
stays byte-identical).

Every case runs offline: the stack/queue probe is injected through L9_STACK_PROBE_FILE (the
convention merge_gate and stack_safe_merge.queue_rule already share), and a human grant file
covers o/r#12 at SHA so strict mode never reaches GitHub for authority.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import merge_gate  # noqa: E402

MODES = ("disabled", "strict")
EVENT = {"session_id": "mqc-acceptance-not-a-swarm-child"}
REPO = "o/r"
PR = 12
SHA = "b" * 40
ENTRY = {"sha": SHA, "head": "feat/x", "base": "main", "children": []}
QUEUE_BASE = {f"{REPO}#{PR}": {**ENTRY, "merge_queue": True}}
PLAIN_BASE = {f"{REPO}#{PR}": {**ENTRY, "merge_queue": False}}
ENQUEUE_MUTATION = (
    'mutation{enqueuePullRequest(input:{pullRequestId:"PR_kwDOx",expectedHeadOid:"'
    + SHA
    + '"}){mergeQueueEntry{id}}}'
)


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(tmp_path / "no-instructions.json"))
    for name in ("L9_MERGE_AUTHORIZED", "L9_STACK_CHECK_BYPASS", "L9_STACK_PROBE_FILE"):
        monkeypatch.delenv(name, raising=False)
    grant = {
        "authorizations": [
            {
                "repo": REPO,
                "pr": PR,
                "head_sha": SHA,
                "issuer": "human",
                "expires_at": time.time() + 3600,
            }
        ]
    }
    path = tmp_path / "merge-authorization.json"
    path.write_text(json.dumps(grant), encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_AUTHORIZATION_FILE", str(path))


def _probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entries: dict | None) -> None:
    path = tmp_path / "stack-probe.json"
    path.write_text(json.dumps(entries or {}), encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(path))


def _judge(monkeypatch: pytest.MonkeyPatch, mode: str, tool: str, tool_input: dict) -> str | None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    return merge_gate.evaluate(tool, tool_input, event=EVENT)


def _names_the_sanctioned_route(reason: str | None) -> bool:
    return bool(reason) and "stack_safe_merge.py" in reason and "--queue" in reason


# --- 1. GraphQL enqueuePullRequest, any gh api graphql body naming it ----------------


def _graphql_commands(tmp_path: Path) -> list[str]:
    query_file = tmp_path / "enqueue.graphql"
    query_file.write_text(ENQUEUE_MUTATION, encoding="utf-8")
    body_file = tmp_path / "enqueue.json"
    body_file.write_text(json.dumps({"query": ENQUEUE_MUTATION}), encoding="utf-8")
    return [
        f"gh api graphql -f query='{ENQUEUE_MUTATION}'",
        f"gh api graphql --raw-field query='{ENQUEUE_MUTATION}'",
        f"gh api graphql -F query=@{query_file}",
        f"gh api graphql --input {body_file}",
    ]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("index", range(4))
def test_graphql_enqueue_is_denied_in_both_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, index: int
) -> None:
    _probe(tmp_path, monkeypatch, QUEUE_BASE)
    command = _graphql_commands(tmp_path)[index]
    reason = _judge(monkeypatch, mode, "Bash", {"command": command})
    assert _names_the_sanctioned_route(reason), (mode, command, reason)


# --- 2. gh pr merge whose base branch has a merge queue ---------------------------------


QUEUE_BASE_MERGES = [
    f"gh pr merge {PR} --repo {REPO} --merge --match-head-commit {SHA}",
    f"gh pr merge {PR} -R {REPO} --merge --match-head-commit {SHA}",
    f"gh pr merge {PR} --repo {REPO} --squash --match-head-commit {SHA}",
    f"gh pr merge {PR} --repo {REPO} --auto --merge",
]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("command", QUEUE_BASE_MERGES)
def test_gh_pr_merge_onto_a_queue_base_is_denied_even_when_authorized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _probe(tmp_path, monkeypatch, QUEUE_BASE)
    reason = _judge(monkeypatch, mode, "Bash", {"command": command})
    assert _names_the_sanctioned_route(reason), (mode, command, reason)


@pytest.mark.parametrize("mode", MODES)
def test_queue_detection_failure_fails_closed_for_that_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    """Amendment item 3: a detection failure denies that one merge, naming the queue."""
    broken = tmp_path / "stack-probe.json"
    broken.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(broken))
    reason = _judge(monkeypatch, mode, "Bash", {"command": QUEUE_BASE_MERGES[0]})
    assert reason is not None
    assert "merge queue" in reason.lower(), reason


# --- 3. raw REST PUT .../pulls/{n}/ccr/auto_merge and its curl spelling ---------------


AUTO_MERGE_PUTS = [
    f"gh api -X PUT repos/{REPO}/pulls/{PR}/ccr/auto_merge -f merge_method=merge",
    f"gh api --method PUT repos/{REPO}/pulls/{PR}/ccr/auto_merge",
    f"curl -X PUT https://api.github.com/repos/{REPO}/pulls/{PR}/ccr/auto_merge",
    f"curl --request PUT https://api.github.com/repos/{REPO}/pulls/{PR}/ccr/auto_merge "
    '-d \'{"merge_method":"merge"}\'',
]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("command", AUTO_MERGE_PUTS)
def test_rest_auto_merge_put_is_denied_in_both_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _probe(tmp_path, monkeypatch, PLAIN_BASE)
    reason = _judge(monkeypatch, mode, "Bash", {"command": command})
    assert _names_the_sanctioned_route(reason), (mode, command, reason)


# --- the sanctioned route stays allowed ------------------------------------------------


SANCTIONED = [
    f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue {PR}@{SHA}",
    f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --pr {PR} --head-sha {SHA} --run",
]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("command", SANCTIONED)
def test_stack_safe_merge_queue_and_run_stay_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _probe(tmp_path, monkeypatch, QUEUE_BASE)
    assert _judge(monkeypatch, mode, "Bash", {"command": command}) is None


# --- amendment: everything that is not an enqueue is byte-identical --------------------
#
# Expected values were generated by the auditor from the pre-change tree
# (origin/main a60a2abdc9ab15752ef33232a604691536ecabce) with this file's fixtures:
# None = allowed; otherwise sha256 of the exact deny reason.

UNCHANGED = [
    ("gh-merge-plain-base", "Bash", {"command": QUEUE_BASE_MERGES[0]}),
    ("gh-squash-plain-base", "Bash", {"command": QUEUE_BASE_MERGES[2]}),
    (
        "rest-merge-plain-base",
        "Bash",
        {
            "command": f"gh api -X PUT repos/{REPO}/pulls/{PR}/merge "
            f"-f merge_method=merge -f sha={SHA}"
        },
    ),
    (
        "rest-auto-merge-delete",
        "Bash",
        {"command": f"gh api -X DELETE repos/{REPO}/pulls/{PR}/ccr/auto_merge"},
    ),
    ("rest-auto-merge-get", "Bash", {"command": f"gh api repos/{REPO}/pulls/{PR}/ccr/auto_merge"}),
    ("graphql-read", "Bash", {"command": "gh api graphql -f query='query{viewer{login}}'"}),
    (
        "graphql-dequeue",
        "Bash",
        {
            "command": "gh api graphql -f query='mutation{dequeuePullRequest("
            'input:{id:"PR_kwDOx"}){mergeQueueEntry{id}}}\''
        },
    ),
    ("gh-merge-auto", "Bash", {"command": f"gh pr merge {PR} --repo {REPO} --auto --merge"}),
    (
        "mcp-merge",
        "mcp__github__merge_pull_request",
        {"owner": "o", "repo": "r", "pullNumber": PR, "sha": SHA, "merge_method": "merge"},
    ),
    (
        "mcp-auto-merge",
        "mcp__github__enable_pr_auto_merge",
        {"owner": "o", "repo": "r", "pullNumber": PR},
    ),
    ("gh-pr-view", "Bash", {"command": f"gh api repos/{REPO}/pulls/{PR}"}),
]

_AUTO_MERGE_REASON = "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5"
EXPECTED: dict[tuple[str, str], str | None] = {
    **{(mode, case): None for mode in MODES for case, _, _ in UNCHANGED},
    ("strict", "gh-merge-auto"): _AUTO_MERGE_REASON,
    ("strict", "mcp-auto-merge"): _AUTO_MERGE_REASON,
}


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(("case", "tool", "tool_input"), UNCHANGED, ids=[c[0] for c in UNCHANGED])
def test_non_enqueue_decisions_are_byte_identical_on_a_plain_base(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    case: str,
    tool: str,
    tool_input: dict,
) -> None:
    _probe(tmp_path, monkeypatch, PLAIN_BASE)
    reason = _judge(monkeypatch, mode, tool, tool_input)
    digest = None if reason is None else hashlib.sha256(reason.encode("utf-8")).hexdigest()
    assert digest == EXPECTED[(mode, case)], (mode, case, reason)
