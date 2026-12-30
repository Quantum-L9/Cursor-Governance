"""CANONICAL_LAW §6.2.26: a Quantum-L9/.github pull request that touches an owner-authorized
path merges only on the operator's recorded instruction, whatever the switch says.

The merge tool is driven through ``main --queue`` with the queue suite's fake GitHub; the rule
itself reads a ``gh`` process that serves the changed files
(``dotgithub_fake_gh``). The gate half drives ``merge_gate.evaluate`` on the direct transports.
"""

from __future__ import annotations

import json
import re
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dotgithub_fake_gh  # noqa: E402
import dotgithub_protected_paths as protected  # noqa: E402
import merge_authority_switch  # noqa: E402
import merge_gate  # noqa: E402
import operator_merge_instruction as omi  # noqa: E402
import stack_safe_merge  # noqa: E402
from dotgithub_fake_gh import REPO, FakeGh  # noqa: E402
from test_dotgithub_queue import GREEN, HEAD, MOVED, _record  # noqa: E402
from test_stack_safe_merge_queue import FakeGitHub  # noqa: E402

LISTED = (
    ".claude/skills/l9-projection-admission/scripts/**",
    "ops/registry-admission.py",
    "ops/admission_suite_scope.py",
    "ops/register-birth.py",
    "ops/register-org-repository.py",
    "Repo.mk",
    "policies/admission-delegation.yaml",
    "semantics/authority_model*.yaml",
    "GNUmakefile",
    "makefile",
    "Makefile",
    ".venv/**",
    ".l9/repo-workflow.json",
    "ops/fetch-composer.sh",
)
OTHER = "Quantum-L9/Cursor-Governance"
EVENT = {"session_id": "not-a-swarm-child"}


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeGh:
    monkeypatch.delenv(merge_authority_switch.ENV_OVERRIDE, raising=False)
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    return dotgithub_fake_gh.install(monkeypatch, tmp_path)


def _queue(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    *items: str,
    repo: str = REPO,
    live: str = HEAD,
) -> tuple[int, dict[int, dict], FakeGitHub]:
    """``main --queue`` with every other gate green: (exit, outcome by PR, the fake)."""
    items = items or (f"7@{HEAD}",)
    authorization = stack_safe_merge.authorization_status
    fake = FakeGitHub(
        {
            item.partition("@")[0]: {"head": live, "board": "merge", "script": [{"merged": True}]}
            for item in items
        }
    )
    fake.install(monkeypatch, tmp_path)
    monkeypatch.setattr(stack_safe_merge, "authorization_status", authorization)
    monkeypatch.setattr(stack_safe_merge, "find_grant", lambda *a, **k: None)
    monkeypatch.setattr(stack_safe_merge, "_check_identity_states", lambda repo, sha: GREEN)
    code = stack_safe_merge.main(["--repo", repo, "--queue", *items])
    out = capsys.readouterr().out
    report = json.loads(out[: out.rindex("}") + 1])
    return code, {outcome["pr"]: outcome for outcome in report["queue"]}, fake


def _refused(result: tuple[int, dict[int, dict], FakeGitHub], *paths: str) -> dict:
    code, outcomes, fake = result
    assert code == stack_safe_merge.MERGE_PENDING_EXIT
    outcome = outcomes[7]
    assert outcome["status"] == "MERGE_PENDING" and outcome["code"] == protected.CODE
    assert outcome["invariant"] == "L9-ORG-007" and "L9-ORG-007" in outcome["reason"]
    assert outcome["protected_paths"] == sorted(paths)
    assert all(path in outcome["reason"] for path in paths)
    assert fake.calls == [], "nothing was enqueued"
    return outcome


# --- the merge tool -------------------------------------------------------------------------------


def test_an_unprotected_pr_queues_with_no_instruction(gh, monkeypatch, tmp_path, capsys) -> None:
    gh.set_pull(
        7,
        [
            "docs/README.md",
            "semantics/vocabulary.yaml",
            "semantics/nested/authority_model.yaml",
            "ops/Repo.mk",
            "ops/test-register-birth.py",
            # Left out on purpose (CANONICAL_LAW §6.2.26 item 4).
            "scripts/validate-semantics.py",
            ".github/workflows/governance.yml",
            ".github/CODEOWNERS",
            "policies/ORG_INVARIANTS.yaml",
            "docs/Makefile",
            ".venvrc",
        ],
    )
    code, outcomes, fake = _queue(monkeypatch, tmp_path, capsys)
    assert code == 0 and outcomes[7]["status"] == "MERGED"
    assert fake.calls == [("enqueue", "7")]


@pytest.mark.parametrize(
    "path",
    [
        ".claude/skills/l9-projection-admission/scripts/packet_gate.py",
        ".claude/skills/l9-projection-admission/scripts/legacy/reader.py",
        "ops/registry-admission.py",
        "ops/admission_suite_scope.py",
        "ops/register-birth.py",
        "ops/register-org-repository.py",
        "Repo.mk",
        "policies/admission-delegation.yaml",
        "semantics/authority_model.yaml",
        "semantics/authority_model_v2.yaml",
        "makefile",
        "Makefile",
    ],
)
def test_a_protected_path_without_an_instruction_is_refused(
    gh, monkeypatch, tmp_path, capsys, path
) -> None:
    gh.set_pull(7, ["docs/README.md", path])
    outcome = _refused(_queue(monkeypatch, tmp_path, capsys), path)
    assert "docs/README.md" not in outcome["reason"]
    assert f'"merge {REPO}#7"' in outcome["reason"], "the refusal names what the operator types"


@pytest.mark.parametrize(
    "path",
    [
        "GNUmakefile",
        ".venv/bin/python3",
        ".venv",
        ".l9/repo-workflow.json",
        "ops/fetch-composer.sh",
    ],
)
def test_a_pr_that_only_adds_what_switches_the_admission_gate_off_is_refused(
    gh, monkeypatch, tmp_path, capsys, path
) -> None:
    """CI runs plain ``make check``: a GNUmakefile with an empty check target skips the gate and
    touches none of its files. ``.venv`` itself is a committed symlink."""
    gh.set_pull(7, [{"filename": path, "status": "added"}])
    _refused(_queue(monkeypatch, tmp_path, capsys), path)


def test_the_operators_recorded_instruction_lets_a_protected_pr_queue(
    gh, monkeypatch, tmp_path, capsys
) -> None:
    gh.set_pull(7, ["semantics/authority_model.yaml"])
    _record(omi.account_store_path(), tmp_path, f"merge {REPO}#7")
    code, outcomes, fake = _queue(monkeypatch, tmp_path, capsys)
    assert code == 0 and outcomes[7]["status"] == "MERGED"
    assert fake.calls == [("enqueue", "7")]


def test_an_instruction_with_a_moved_head_enqueues_nothing(
    gh, monkeypatch, tmp_path, capsys
) -> None:
    gh.set_pull(7, ["semantics/authority_model.yaml"])
    _record(omi.account_store_path(), tmp_path, f"merge {REPO}#7")
    code, outcomes, fake = _queue(monkeypatch, tmp_path, capsys, live=MOVED)
    assert code == stack_safe_merge.MERGE_PENDING_EXIT
    assert "head moved" in outcomes[7]["reason"] and fake.calls == []


@pytest.mark.parametrize(
    ("prompt", "origin"),
    [
        (f"merge {REPO}#8", "human"),
        (f"merge {OTHER}#7", "human"),
        (f"merge {REPO}#7", "task_notification"),
        (f"review {REPO}#7", "human"),
    ],
    ids=["another-pr", "another-repository", "relayed", "not-a-merge"],
)
def test_an_instruction_that_does_not_cover_the_pr_is_refused(
    gh, monkeypatch, tmp_path, capsys, prompt, origin
) -> None:
    gh.set_pull(7, ["Repo.mk"])
    _record(omi.account_store_path(), tmp_path, prompt, origin=origin)
    _refused(_queue(monkeypatch, tmp_path, capsys), "Repo.mk")


def test_a_grant_or_a_github_authorization_does_not_stand_in_for_the_instruction(
    gh, monkeypatch, tmp_path, capsys
) -> None:
    """While the switch is off an agent can write both with the operator's own credential."""
    gh.set_pull(7, ["Repo.mk"])
    monkeypatch.setattr(
        stack_safe_merge,
        "_github_authorization",
        lambda *a: {"authorized": True, "channel": "github_comment"},
    )
    _refused(_queue(monkeypatch, tmp_path, capsys), "Repo.mk")
    refusal = stack_safe_merge.protected_path_refusal(REPO, "7", HEAD)
    assert refusal is not None and refusal["code"] == protected.CODE


def test_a_set_with_a_protected_pr_is_enqueued_whole_or_not_at_all(
    gh, monkeypatch, tmp_path, capsys
) -> None:
    gh.set_pull(6, ["docs/a.md"])
    gh.set_pull(7, ["Repo.mk"])
    result = _queue(monkeypatch, tmp_path, capsys, f"6@{HEAD}", f"7@{HEAD}")
    _refused(result, "Repo.mk")
    assert result[1][6]["status"] == "MERGE_PENDING"


def test_admission_itself_refuses_when_the_files_change_after_the_first_look(
    gh, monkeypatch, tmp_path, capsys
) -> None:
    """The files are judged again right before the live-head recheck, not only up front."""
    gh.set_pull(7, ["docs/a.md"])
    looks = []
    real = protected.refusal

    def refusal(*args, **kwargs):
        looks.append(args)
        if len(looks) == 2:
            gh.set_pull(7, ["Repo.mk"])
        return real(*args, **kwargs)

    monkeypatch.setattr(protected, "refusal", refusal)
    _refused(_queue(monkeypatch, tmp_path, capsys), "Repo.mk")
    assert len(looks) == 2


@pytest.mark.parametrize(
    "row",
    [
        {
            "filename": "docs/old-policy.yaml",
            "previous_filename": "policies/admission-delegation.yaml",
            "status": "renamed",
        },
        {
            "filename": "policies/admission-delegation.yaml",
            "previous_filename": "docs/new-policy.yaml",
            "status": "renamed",
        },
    ],
    ids=["out-of", "into"],
)
def test_a_rename_out_of_or_into_a_protected_path_is_refused(
    gh, monkeypatch, tmp_path, capsys, row
) -> None:
    gh.set_pull(7, [row])
    _refused(_queue(monkeypatch, tmp_path, capsys), "policies/admission-delegation.yaml")


# --- doubt is protected ---------------------------------------------------------------------------


def _unreadable(gh: FakeGh, case: str) -> None:
    many = [f"docs/{n}.md" for n in range(150)]
    if case == "no-pull":
        return
    if case == "no-files":
        gh.set_pull(7, ["docs/a.md"])
        del gh.answers[f"repos/{REPO}/pulls/7/files?per_page=100&page=1"]
    elif case == "second-page-fails":
        gh.set_pull(7, many)
        del gh.answers[f"repos/{REPO}/pulls/7/files?per_page=100&page=2"]
    elif case == "short-page":
        gh.set_pull(7, many[:60], count=150)
    elif case == "no-count":
        gh.set_pull(7, ["docs/a.md"])
        gh.answers[f"repos/{REPO}/pulls/7"] = {"number": 7}
    elif case == "not-a-list":
        gh.set_pull(7, ["docs/a.md"])
        gh.answers[f"repos/{REPO}/pulls/7/files?per_page=100&page=1"] = {"message": "x"}
    elif case == "row-without-a-name":
        gh.set_pull(7, [{"status": "modified"}])
    elif case == "not-json":
        gh.set_pull(7, ["docs/a.md"])
        gh.answers[f"repos/{REPO}/pulls/7/files?per_page=100&page=1"] = "<html>"
    elif case == "api-cap":
        gh.set_pull(7, [f"docs/{n}.md" for n in range(3000)], count=3000)
    gh.write()


CASES = (
    "no-pull",
    "no-files",
    "second-page-fails",
    "short-page",
    "no-count",
    "not-a-list",
    "row-without-a-name",
    "not-json",
    "api-cap",
)


@pytest.mark.parametrize("case", CASES)
def test_a_file_list_that_cannot_be_read_whole_is_refused(
    gh, monkeypatch, tmp_path, capsys, case
) -> None:
    _unreadable(gh, case)
    outcome = _refused(_queue(monkeypatch, tmp_path, capsys))
    assert outcome["unreadable"] and "changed files" in outcome["reason"]


def test_every_page_is_read(gh, monkeypatch, tmp_path, capsys) -> None:
    gh.set_pull(7, [*(f"docs/{n}.md" for n in range(200)), "Repo.mk"])
    _refused(_queue(monkeypatch, tmp_path, capsys), "Repo.mk")


@pytest.mark.parametrize("text", [None, "{", "[]", '{"paths": []}', '{"paths": [7]}'])
def test_an_unreadable_list_is_doubt_too(gh, monkeypatch, tmp_path, capsys, text) -> None:
    declared = tmp_path / "paths.json"
    if text is not None:
        declared.write_text(text, encoding="utf-8")
    monkeypatch.setattr(protected, "PATHS_FILE", declared)
    gh.set_pull(7, ["docs/README.md"])
    outcome = _refused(_queue(monkeypatch, tmp_path, capsys))
    assert "paths.json" in outcome["reason"]


def test_doubt_yields_to_the_operators_instruction(gh, monkeypatch, tmp_path, capsys) -> None:
    _unreadable(gh, "no-pull")
    _record(omi.account_store_path(), tmp_path, f"merge {REPO}#7")
    code, _, fake = _queue(monkeypatch, tmp_path, capsys)
    assert code == 0 and fake.calls == [("enqueue", "7")]


# --- the list -------------------------------------------------------------------------------------


def test_the_list_is_exactly_these_fourteen_patterns() -> None:
    """A silent edit fails here. CANONICAL_LAW §6.2.26 and its addendum name the same list."""
    assert tuple(protected.owner_authorized_paths()) == LISTED
    law = (ROOT / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    section = law.partition("\n## 6.2.26 ")[2].partition("\n## ")[0]
    first = section.partition("The list is exactly:\n")[2].partition("\n4. ")[0]
    added = section.partition("and is item 3 plus these:\n")[2].partition("\n\n")[0]
    named = [re.findall(r"^   - `([^`]+)`$", part, re.M) for part in (first, added)]
    assert [len(part) for part in named] == [8, 6]
    assert (*named[0], *named[1]) == LISTED


def test_the_list_is_never_read_from_the_repository_it_guards(
    gh, monkeypatch, tmp_path, capsys
) -> None:
    gh.set_pull(7, ["Repo.mk"])
    _refused(_queue(monkeypatch, tmp_path, capsys), "Repo.mk")
    assert {call[1].partition("?")[0] for call in gh.calls()} == {
        f"repos/{REPO}/pulls/7",
        f"repos/{REPO}/pulls/7/files",
    }


# --- nothing else changes -------------------------------------------------------------------------


def test_other_repositories_are_unaffected(gh, monkeypatch, tmp_path, capsys) -> None:
    code, _, fake = _queue(monkeypatch, tmp_path, capsys, repo=OTHER)
    assert code == 0 and fake.calls == [("enqueue", "7")]
    assert gh.calls() == [], "the rule reads nothing for another repository"
    for repo in (OTHER, "other/.github", "Quantum-L9/.github-private", ""):
        assert not protected.applies(repo)
    for repo in ("quantum-l9/.GITHUB", "Quantum-L9/.github/", "Quantum-L9/.github.git"):
        assert protected.applies(repo)


def test_the_global_switch_stays_disabled() -> None:
    shipped = json.loads(merge_authority_switch.SWITCH_FILE.read_text(encoding="utf-8"))
    assert shipped["enforcement"] == "disabled"


@pytest.mark.parametrize("mode", ["disabled", "scoped", "strict"])
def test_no_mode_of_the_switch_waives_the_rule(gh, monkeypatch, mode) -> None:
    monkeypatch.setenv(merge_authority_switch.ENV_OVERRIDE, mode)
    gh.set_pull(7, ["Repo.mk"])
    assert stack_safe_merge.protected_path_refusal(REPO, "7", HEAD) is not None


# --- the direct transports (merge_gate) -----------------------------------------------------------

ROUTE = f"repos/{REPO}/pulls/7/merge"
NODE = "PR_kwDOAbc123"
MUTATION = 'mutation{{{name}(input:{{pullRequestId:"' + NODE + '"}}){{clientMutationId}}}}'
SHELL_MERGES = {
    "gh-api": f"gh api -X PUT {ROUTE} -f merge_method=merge",
    "gh-api-method": f"gh api --method=PUT /{ROUTE}",
    "gh-api-glued": f"gh api -XPUT {ROUTE}",
    "gh-api-encoded": "gh api -X PUT repos/Quantum-L9/%2Egithub/pulls/7/merge",
    "gh-api-case": "gh api -X put repos/quantum-l9/.GitHub/pulls/7/merge",
    "gh-api-placeholder": f"GH_REPO={REPO} gh api -X PUT 'repos/{{owner}}/{{repo}}/pulls/7/merge'",
    "gh-api-exported": (
        f"export GH_REPO={REPO}; gh api -X PUT 'repos/{{owner}}/{{repo}}/pulls/7/merge'"
    ),
    "gh-api-variable": f'R={REPO}; gh api -X PUT "repos/$R/pulls/7/merge"',
    "wrapped": f"bash -lc 'gh api -X PUT {ROUTE}'",
    "curl": f"curl -X PUT https://api.github.com/{ROUTE}",
    "curl-glued": f"curl -sXPUT https://api.github.com/{ROUTE}",
    "curl-upload": f"curl -T body.json https://api.github.com/{ROUTE}",
    "second-command": f"git status && gh api -X PUT {ROUTE}",
    "python": f"python3 -c \"import subprocess as s; s.run(['gh','api','-X','PUT','{ROUTE}'])\"",
    "graphql": f"gh api graphql -f query='{MUTATION.format(name='mergePullRequest')}'",
    "graphql-auto": (
        f"gh api graphql -f query='{MUTATION.format(name='enablePullRequestAutoMerge')}'"
    ),
}
MCP_MERGES = {
    "github-mcp": (
        "mcp__github__merge_pull_request",
        {"owner": "Quantum-L9", "repo": ".github", "pullNumber": 7},
    ),
    "other-server": ("mcp__forge__merge_pr", {"repo": REPO, "number": 7}),
    "cursor": ("MergePullRequest", {"repository": REPO, "pull_number": 7}),
}
CALLS = {name: ("Bash", {"command": command}) for name, command in SHELL_MERGES.items()}
CALLS |= MCP_MERGES


def _node(gh: FakeGh, repo: str) -> None:
    gh.answers["graphql"] = {"data": {"node": {"number": 7, "repository": {"nameWithOwner": repo}}}}
    gh.write()


@pytest.mark.parametrize("name", sorted(CALLS))
def test_a_direct_merge_of_a_protected_pr_is_denied(gh, tmp_path, name) -> None:
    gh.set_pull(7, ["Repo.mk"])
    _node(gh, REPO)
    tool, tool_input = CALLS[name]
    reason = merge_gate.evaluate(tool, tool_input, event=EVENT)
    assert reason is not None and protected.CODE in reason and "Repo.mk" in reason
    store = Path(merge_gate._instruction_file_path())
    _record(store, tmp_path, f"merge {REPO}#7")
    assert merge_gate.evaluate(tool, tool_input, event=EVENT) is None


@pytest.mark.parametrize("name", sorted(CALLS))
def test_a_direct_merge_of_an_unprotected_pr_keeps_todays_decision(gh, name) -> None:
    gh.set_pull(7, ["docs/README.md"])
    _node(gh, REPO)
    tool, tool_input = CALLS[name]
    assert merge_gate.evaluate(tool, tool_input, event=EVENT) is None


@pytest.mark.parametrize("name", sorted(CALLS))
def test_another_repositorys_direct_merge_is_unaffected(gh, name) -> None:
    _node(gh, OTHER)
    tool, tool_input = CALLS[name]
    text = json.dumps(tool_input)
    for spelled in (REPO, "Quantum-L9/%2Egithub", "quantum-l9/.GitHub"):
        text = text.replace(spelled, OTHER)
    tool_input = json.loads(text.replace('".github"', '"Cursor-Governance"'))
    assert merge_gate.evaluate(tool, tool_input, event=EVENT) is None
    assert all(call[:2] == ["api", "graphql"] for call in gh.calls())


@pytest.mark.parametrize(
    "command",
    [
        f"for n in 7 8; do gh api -X PUT repos/{REPO}/pulls/$n/merge; done",
        f"gh api -X PUT repos/{REPO}/pulls/${{N}}/merge",
        "gh api graphql -f query='mutation($id:ID!){mergePullRequest(input:{pullRequestId:$id})"
        f"{{clientMutationId}}}}' -f id=$ID # {REPO}",
        f"gh api graphql -f query='{MUTATION.format(name='mergePullRequest')}'",
    ],
    ids=["loop", "variable-number", "variable-node", "node-github-cannot-name"],
)
def test_a_merge_whose_pull_request_cannot_be_told_is_denied(gh, command) -> None:
    reason = merge_gate.evaluate("Bash", {"command": command}, event=EVENT)
    assert reason is not None and protected.CODE in reason


@pytest.mark.parametrize(
    "command",
    [
        f"gh api {ROUTE}",
        f"gh api -X GET {ROUTE}",
        f"gh api repos/{REPO}/pulls/7/files",
        f"grep -rn 'pulls/7/merge' docs # {REPO}",
        f"git commit -m 'docs: PUT {ROUTE} is refused'",
    ],
)
def test_reading_or_naming_the_route_is_not_a_merge(gh, command) -> None:
    assert merge_gate._direct_merge_targets("Bash", {"command": command}, EVENT) == []


@pytest.mark.parametrize(
    "command",
    [
        f"gh pr merge 7 --repo {REPO} --merge",
        f"gh pr merge 7 --repo {REPO} --auto --merge",
        f"gh api -X PUT repos/{REPO}/pulls/7/ccr/auto_merge",
        f"gh api -X PUT repos/{REPO}/pulls/7/merge-async -f merge_action=merge_queue",
        "gh api graphql -f query='mutation{enqueuePullRequest(input:{pullRequestId:\"X\"}){id}}'",
    ],
    ids=["cli", "cli-auto", "rest-auto-merge", "merge-async", "graphql-enqueue"],
)
def test_the_remaining_transports_stay_refused_whatever_they_touch(gh, tmp_path, command) -> None:
    """These never reach the path rule: §6.2.17 refuses them outside the merge tool already."""
    gh.set_pull(7, ["docs/README.md"])
    _record(Path(merge_gate._instruction_file_path()), tmp_path, f"merge {REPO}#7")
    reason = merge_gate.evaluate("Bash", {"command": command}, event=EVENT)
    assert reason is not None and "MERGE_QUEUE_ROUTE_DENIED" in reason
    assert protected.CODE not in reason


def test_the_session_breakglass_does_not_waive_the_rule(gh, monkeypatch) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORIZED", "standing")
    gh.set_pull(7, ["Repo.mk"])
    reason = merge_gate.evaluate("Bash", {"command": SHELL_MERGES["gh-api"]}, event=EVENT)
    assert reason is not None and protected.CODE in reason


def test_the_gate_leaves_the_merge_tool_to_judge_its_own_enqueue(gh) -> None:
    gh.set_pull(7, ["Repo.mk"])
    command = f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue 7@{HEAD}"
    assert merge_gate.evaluate("Bash", {"command": command}, event=EVENT) is None


def test_a_verdict_github_is_too_slow_to_give_is_a_denial(gh, monkeypatch) -> None:
    """The host kills a hook past its timeout and may let the call through."""
    monkeypatch.setattr(merge_gate, "_PROTECTED_PATH_SECONDS", 0.05)
    release = threading.Event()
    monkeypatch.setattr(protected, "refusal", lambda *a, **k: release.wait(30) and None)
    try:
        reason = merge_gate.evaluate("Bash", {"command": SHELL_MERGES["gh-api"]}, event=EVENT)
    finally:
        release.set()
    assert reason is not None and protected.CODE in reason and "did not answer" in reason


def test_a_fault_while_judging_reaches_the_failing_closed_wrapper(gh, monkeypatch) -> None:
    def broken(*args, **kwargs):
        raise OSError("disk")

    monkeypatch.setattr(protected, "refusal", broken)
    with pytest.raises(OSError, match="disk"):
        merge_gate.evaluate("Bash", {"command": SHELL_MERGES["gh-api"]}, event=EVENT)
