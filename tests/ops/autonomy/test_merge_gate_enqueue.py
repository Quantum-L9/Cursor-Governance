"""MQ-c acceptance: merge_gate denies every enqueue route except stack_safe_merge.py.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQc_GATE_DENIES_OTHER_ENQUEUE.md, its 2026-12-01 amendment (non-queue merging stays
byte-identical) and the CTO rulings of 2026-12-01 (master-approved):

- The gate's only queue source is the committed file ops/config/merge-queue.json
  (``{"queues": [{"repo": ..., "base": ...}]}``), shipped empty; tests point the gate at a temp
  copy through ``L9_MERGE_QUEUE_FILE``.
- An unreadable or malformed file denies that merge, and the reason names the file.
- A repo-less command takes its repo from the local origin remote; if origin cannot be resolved,
  deny only when the list is non-empty.
- With an empty list every decision is byte-identical to a60a2abd.
- On a queue base, L9_MERGE_AUTHORIZED does not allow the raw ccr/auto_merge PUT; on a plain base
  that is unchanged. The strict-mode reason keeps "auto-merge".

The PR's base comes from the gate's existing offline probe (``L9_STACK_PROBE_FILE`` entry
``base``, the field ``stack_safe_merge.pr_base`` reads), and a human grant file covers o/r#12 at
SHA, so nothing here reaches GitHub.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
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
PROBE = {f"{REPO}#{PR}": {"sha": SHA, "head": "feat/x", "base": "main", "children": []}}
QUEUE_LIST = {"queues": [{"repo": REPO, "base": "main"}]}
EMPTY_LIST = {"queues": []}
OTHER_LISTS = {
    "other-repo": {"queues": [{"repo": "x/y", "base": "main"}]},
    "other-base": {"queues": [{"repo": REPO, "base": "release"}]},
}
ENQUEUE_MUTATION = (
    'mutation{enqueuePullRequest(input:{pullRequestId:"PR_kwDOx",expectedHeadOid:"'
    + SHA
    + '"}){mergeQueueEntry{id}}}'
)


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(tmp_path / "no-instructions.json"))
    for name in ("L9_MERGE_AUTHORIZED", "L9_STACK_CHECK_BYPASS", "L9_MERGE_QUEUE_FILE"):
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
    probe = tmp_path / "stack-probe.json"
    probe.write_text(json.dumps(PROBE), encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(probe))


def _queues(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: dict | str) -> Path:
    path = tmp_path / "merge-queue.json"
    text = payload if isinstance(payload, str) else json.dumps(payload)
    path.write_text(text, encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(path))
    return path


def _judge(monkeypatch: pytest.MonkeyPatch, mode: str, command: str) -> str | None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    return merge_gate.evaluate("Bash", {"command": command}, event=EVENT)


def _names_the_sanctioned_route(reason: str | None) -> bool:
    return bool(reason) and "stack_safe_merge.py" in reason and "--queue" in reason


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


CLI_MERGES = [
    f"gh pr merge {PR} --repo {REPO} --merge --match-head-commit {SHA}",
    f"gh pr merge {PR} -R {REPO} --merge --match-head-commit {SHA}",
    f"gh pr merge {PR} --repo {REPO} --squash --match-head-commit {SHA}",
    f"gh pr merge {PR} --repo {REPO} --auto --merge",
]
AUTO_MERGE_PUTS = [
    f"gh api -X PUT repos/{REPO}/pulls/{PR}/ccr/auto_merge -f merge_method=merge",
    f"gh api --method PUT repos/{REPO}/pulls/{PR}/ccr/auto_merge",
    f"curl -X PUT https://api.github.com/repos/{REPO}/pulls/{PR}/ccr/auto_merge",
    f"curl --request PUT https://api.github.com/repos/{REPO}/pulls/{PR}/ccr/auto_merge "
    '-d \'{"merge_method":"merge"}\'',
]
SANCTIONED = [
    f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue {PR}@{SHA}",
    f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --pr {PR} --head-sha {SHA} --run",
]


# --- the shipped file -----------------------------------------------------------------


def test_the_shipped_queue_list_names_exactly_the_activated_queues() -> None:
    # MQ-d activation (decisions OC, MQC-1) plus Quantum-L9/.github main ([M-90]
    # DOTGITHUB-QUEUE-ACTIVATE): exactly these queue bases are listed.
    shipped = json.loads((ROOT / "ops" / "config" / "merge-queue.json").read_text("utf-8"))
    assert shipped["queues"] == [
        {"repo": "Quantum-L9/Cursor-Governance", "base": "main"},
        {"repo": "Quantum-L9/.github", "base": "main"},
    ]


# --- queue base (the list names o/r:main): every enqueue route is denied ---------------


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("index", range(4))
def test_graphql_enqueue_is_denied_while_a_queue_is_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, index: int
) -> None:
    _queues(tmp_path, monkeypatch, QUEUE_LIST)
    command = _graphql_commands(tmp_path)[index]
    reason = _judge(monkeypatch, mode, command)
    assert _names_the_sanctioned_route(reason), (mode, command, reason)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("command", CLI_MERGES)
def test_gh_pr_merge_onto_a_queue_base_is_denied_even_when_authorized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _queues(tmp_path, monkeypatch, QUEUE_LIST)
    reason = _judge(monkeypatch, mode, command)
    assert _names_the_sanctioned_route(reason), (mode, command, reason)


@pytest.mark.parametrize("breakglass", [False, True], ids=["no-breakglass", "breakglass"])
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("command", AUTO_MERGE_PUTS)
def test_rest_auto_merge_put_onto_a_queue_base_is_denied(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    command: str,
    breakglass: bool,
) -> None:
    _queues(tmp_path, monkeypatch, QUEUE_LIST)
    if breakglass:
        monkeypatch.setenv("L9_MERGE_AUTHORIZED", "human enabled auto-merge for o/r#12")
    reason = _judge(monkeypatch, mode, command)
    assert _names_the_sanctioned_route(reason), (mode, command, breakglass, reason)
    if mode == "strict":
        assert "auto-merge" in reason


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("command", SANCTIONED)
def test_stack_safe_merge_queue_and_run_stay_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _queues(tmp_path, monkeypatch, QUEUE_LIST)
    assert _judge(monkeypatch, mode, command) is None


# --- detection: an unreadable list, and a repo-less command -----------------------------


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("broken", ["{not json", '{"queues": "o/r"}', "[]"])
def test_a_malformed_queue_list_denies_and_names_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, broken: str
) -> None:
    path = _queues(tmp_path, monkeypatch, broken)
    reason = _judge(monkeypatch, mode, CLI_MERGES[0])
    assert reason is not None
    assert path.name in reason, reason


@pytest.mark.parametrize("mode", MODES)
def test_a_missing_queue_list_denies_and_names_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    missing = tmp_path / "absent-merge-queue.json"
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(missing))
    reason = _judge(monkeypatch, mode, CLI_MERGES[0])
    assert reason is not None
    assert missing.name in reason, reason


def _origin(tmp_path: Path, url: str | None) -> Path:
    work = tmp_path / "checkout"
    work.mkdir()
    subprocess.run(["git", "init", "-q", str(work)], check=True)
    if url:
        subprocess.run(["git", "-C", str(work), "remote", "add", "origin", url], check=True)
    return work


@pytest.mark.parametrize("mode", MODES)
def test_a_repo_less_merge_takes_its_repo_from_origin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    _queues(tmp_path, monkeypatch, QUEUE_LIST)
    monkeypatch.chdir(_origin(tmp_path, f"https://github.com/{REPO}.git"))
    reason = _judge(monkeypatch, mode, f"gh pr merge {PR} --merge --match-head-commit {SHA}")
    assert _names_the_sanctioned_route(reason), reason


@pytest.mark.parametrize("mode", MODES)
def test_a_repo_less_merge_without_origin_is_denied_when_a_queue_is_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    _queues(tmp_path, monkeypatch, QUEUE_LIST)
    monkeypatch.chdir(_origin(tmp_path, None))
    assert _judge(monkeypatch, mode, f"gh pr merge {PR} --merge") is not None


# --- empty list (the shipped state), other repos, other bases: byte-identical ------------
#
# Expected values were generated by the auditor from the pre-change tree
# (origin/main a60a2abdc9ab15752ef33232a604691536ecabce) with this file's fixtures:
# None = allowed; otherwise sha256 of the exact deny reason. The pre-change gate ignores
# L9_MERGE_QUEUE_FILE, so the same values hold for every list that does not name o/r:main.


def _unchanged_cases(tmp_path: Path) -> dict[str, str]:
    cases = {f"graphql-enqueue-{i}": c for i, c in enumerate(_graphql_commands(tmp_path))}
    cases.update({f"cli-merge-{i}": c for i, c in enumerate(CLI_MERGES)})
    cases.update({f"auto-merge-put-{i}": c for i, c in enumerate(AUTO_MERGE_PUTS)})
    cases.update(
        {
            "rest-merge": f"gh api -X PUT repos/{REPO}/pulls/{PR}/merge "
            f"-f merge_method=merge -f sha={SHA}",
            "auto-merge-delete": f"gh api -X DELETE repos/{REPO}/pulls/{PR}/ccr/auto_merge",
            "auto-merge-get": f"gh api repos/{REPO}/pulls/{PR}/ccr/auto_merge",
            "graphql-read": "gh api graphql -f query='query{viewer{login}}'",
            "graphql-dequeue": "gh api graphql -f query='mutation{dequeuePullRequest("
            'input:{id:"PR_kwDOx"}){mergeQueueEntry{id}}}\'',
            "pr-read": f"gh api repos/{REPO}/pulls/{PR}",
            "repo-less-merge": f"gh pr merge {PR} --merge",
        }
    )
    return cases


CASE_NAMES = (
    *(f"graphql-enqueue-{i}" for i in range(4)),
    *(f"cli-merge-{i}" for i in range(4)),
    *(f"auto-merge-put-{i}" for i in range(4)),
    "rest-merge",
    "auto-merge-delete",
    "auto-merge-get",
    "graphql-read",
    "graphql-dequeue",
    "pr-read",
    "repo-less-merge",
)

EXPECTED: dict[tuple[str, bool, str], str | None] = {
    ("disabled", False, "graphql-enqueue-0"): None,
    ("disabled", False, "graphql-enqueue-1"): None,
    ("disabled", False, "graphql-enqueue-2"): None,
    ("disabled", False, "graphql-enqueue-3"): None,
    ("disabled", False, "cli-merge-0"): None,
    ("disabled", False, "cli-merge-1"): None,
    ("disabled", False, "cli-merge-2"): None,
    # D-02 F19: auto-merge is gated in every switch mode (the strict row's reason).
    (
        "disabled",
        False,
        "cli-merge-3",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    # D-02 F19: auto-merge is gated in every switch mode (the strict row's reason).
    (
        "disabled",
        False,
        "auto-merge-put-0",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    # D-02 F19: auto-merge is gated in every switch mode (the strict row's reason).
    (
        "disabled",
        False,
        "auto-merge-put-1",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    # D-02 F19: auto-merge is gated in every switch mode (the strict row's reason).
    (
        "disabled",
        False,
        "auto-merge-put-2",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    ("disabled", False, "auto-merge-put-3"): None,
    ("disabled", False, "rest-merge"): None,
    ("disabled", False, "auto-merge-delete"): None,
    ("disabled", False, "auto-merge-get"): None,
    ("disabled", False, "graphql-read"): None,
    ("disabled", False, "graphql-dequeue"): None,
    ("disabled", False, "pr-read"): None,
    ("disabled", False, "repo-less-merge"): None,
    ("disabled", True, "graphql-enqueue-0"): None,
    ("disabled", True, "graphql-enqueue-1"): None,
    ("disabled", True, "graphql-enqueue-2"): None,
    ("disabled", True, "graphql-enqueue-3"): None,
    ("disabled", True, "cli-merge-0"): None,
    ("disabled", True, "cli-merge-1"): None,
    ("disabled", True, "cli-merge-2"): None,
    ("disabled", True, "cli-merge-3"): None,
    ("disabled", True, "auto-merge-put-0"): None,
    ("disabled", True, "auto-merge-put-1"): None,
    ("disabled", True, "auto-merge-put-2"): None,
    ("disabled", True, "auto-merge-put-3"): None,
    ("disabled", True, "rest-merge"): None,
    ("disabled", True, "auto-merge-delete"): None,
    ("disabled", True, "auto-merge-get"): None,
    ("disabled", True, "graphql-read"): None,
    ("disabled", True, "graphql-dequeue"): None,
    ("disabled", True, "pr-read"): None,
    ("disabled", True, "repo-less-merge"): None,
    ("strict", False, "graphql-enqueue-0"): None,
    ("strict", False, "graphql-enqueue-1"): None,
    ("strict", False, "graphql-enqueue-2"): None,
    ("strict", False, "graphql-enqueue-3"): None,
    ("strict", False, "cli-merge-0"): None,
    ("strict", False, "cli-merge-1"): None,
    ("strict", False, "cli-merge-2"): None,
    (
        "strict",
        False,
        "cli-merge-3",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    (
        "strict",
        False,
        "auto-merge-put-0",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    (
        "strict",
        False,
        "auto-merge-put-1",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    (
        "strict",
        False,
        "auto-merge-put-2",
    ): "eb1b681b60c6f16a398efde86f379065419ac3fc9735dedb21abce1e3b952de5",
    ("strict", False, "auto-merge-put-3"): None,
    ("strict", False, "rest-merge"): None,
    ("strict", False, "auto-merge-delete"): None,
    ("strict", False, "auto-merge-get"): None,
    ("strict", False, "graphql-read"): None,
    ("strict", False, "graphql-dequeue"): None,
    ("strict", False, "pr-read"): None,
    (
        "strict",
        False,
        "repo-less-merge",
    ): "126e45bb178788d2428f71e44b919982b8b188b6c342db95d34a1b844b9c8106",
    ("strict", True, "graphql-enqueue-0"): None,
    ("strict", True, "graphql-enqueue-1"): None,
    ("strict", True, "graphql-enqueue-2"): None,
    ("strict", True, "graphql-enqueue-3"): None,
    ("strict", True, "cli-merge-0"): None,
    ("strict", True, "cli-merge-1"): None,
    ("strict", True, "cli-merge-2"): None,
    ("strict", True, "cli-merge-3"): None,
    ("strict", True, "auto-merge-put-0"): None,
    ("strict", True, "auto-merge-put-1"): None,
    ("strict", True, "auto-merge-put-2"): None,
    ("strict", True, "auto-merge-put-3"): None,
    ("strict", True, "rest-merge"): None,
    ("strict", True, "auto-merge-delete"): None,
    ("strict", True, "auto-merge-get"): None,
    ("strict", True, "graphql-read"): None,
    ("strict", True, "graphql-dequeue"): None,
    ("strict", True, "pr-read"): None,
    ("strict", True, "repo-less-merge"): None,
}


@pytest.mark.parametrize("case", CASE_NAMES)
@pytest.mark.parametrize("breakglass", [False, True], ids=["no-breakglass", "breakglass"])
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("listing", ["empty", *OTHER_LISTS])
def test_decisions_are_byte_identical_unless_the_base_is_listed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    listing: str,
    mode: str,
    breakglass: bool,
    case: str,
) -> None:
    _queues(tmp_path, monkeypatch, EMPTY_LIST if listing == "empty" else OTHER_LISTS[listing])
    monkeypatch.chdir(_origin(tmp_path, f"https://github.com/{REPO}.git"))
    if breakglass:
        monkeypatch.setenv("L9_MERGE_AUTHORIZED", "human enabled auto-merge for o/r#12")
    reason = _judge(monkeypatch, mode, _unchanged_cases(tmp_path)[case])
    digest = None if reason is None else hashlib.sha256(reason.encode("utf-8")).hexdigest()
    assert digest == EXPECTED[(mode, breakglass, case)], (listing, mode, breakglass, case, reason)
