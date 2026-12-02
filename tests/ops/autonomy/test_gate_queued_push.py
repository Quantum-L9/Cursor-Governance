"""MQ-E-LIVE gate change (owner-approved 2026-12-02): no raw git push onto an enqueued PR.

Lane spec ``docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/MQ_E_LIVE.md``.
Builder-authored tests. A real local repository supplies the remote URL and current branch; the
committed queue source is ``L9_MERGE_QUEUE_FILE``; the one membership command is the gate's
``_queue_membership`` seam, replaced by a recorder so no test reaches GitHub. The command itself
(``queue_membership.py`` over ``stack_safe_merge.queue_membership``) is tested at
``_gh_rest_json``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import local_execution_gate as gate  # noqa: E402
import queue_membership  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

SLUG = "o/r"
BRANCH = "agent/x/lane"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "ws"
    root.mkdir()
    for args in (
        ["init", "-q", "-b", BRANCH],
        ["config", "user.email", "t@example.com"],
        ["config", "user.name", "t"],
        ["remote", "add", "origin", f"https://github.com/{SLUG}.git"],
        ["commit", "-q", "--allow-empty", "-m", "x"],
    ):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)
    return root


def _queues(tmp_path: Path, monkeypatch, repos: list[str]) -> None:
    path = tmp_path / "merge-queue.json"
    path.write_text(
        json.dumps(
            {"schema": "l9.merge-queue.v1", "queues": [{"repo": r, "base": "main"} for r in repos]}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(path))


def _membership(monkeypatch, code: int, line: str = "o/r#7 on main: x") -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def _run(slug: str, branch: str) -> tuple[int, str]:
        calls.append((slug, branch))
        return code, line

    monkeypatch.setattr(gate, "_queue_membership", _run)
    return calls


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        f"git push origin {BRANCH}",
        f"git push origin HEAD:{BRANCH}",
        f"git push origin deadbeef:{BRANCH}",
        f"git push origin HEAD:refs/heads/{BRANCH}",
        f"git push -u origin {BRANCH}",
        f"git push --set-upstream origin {BRANCH}",
        f"make test && git push origin {BRANCH}",
        f"bash -c 'git push origin {BRANCH}'",
    ],
    ids=[
        "bare",
        "branch",
        "head-dst",
        "src-dst",
        "refs-heads",
        "-u",
        "--set-upstream",
        "compound",
        "wrapped",
    ],
)
def test_every_push_form_onto_a_queued_pr_is_denied(tmp_path, monkeypatch, repo, command) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    calls = _membership(monkeypatch, 20, "o/r#7 on main: in the merge queue (refs/heads/q)")
    reason = gate.queued_push_verdict(command, root=repo)
    assert reason is not None, command
    assert "o/r#7" in reason and "dequeue it through stack_safe_merge.py first" in reason
    assert "re-audit at the new head" in reason
    assert calls == [(SLUG, BRANCH)]


def test_a_branch_with_no_open_pr_is_left_to_the_first_publication_plane(
    tmp_path, monkeypatch, repo
) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    calls = _membership(monkeypatch, 0, f"no open PR for {SLUG}:{BRANCH}")
    assert gate.queued_push_verdict(f"git push origin {BRANCH}", root=repo) is None
    assert calls == [(SLUG, BRANCH)]


def test_a_not_queued_pr_on_a_queue_repository_is_allowed(tmp_path, monkeypatch, repo) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _membership(monkeypatch, 0, "o/r#7 on main: not in the merge queue")
    assert gate.queued_push_verdict(f"git push origin {BRANCH}", root=repo) is None


def test_a_repository_without_a_queue_base_makes_zero_membership_calls(
    tmp_path, monkeypatch, repo
) -> None:
    _queues(tmp_path, monkeypatch, ["Quantum-L9/Cursor-Governance"])

    def _never(slug: str, branch: str) -> tuple[int, str]:
        raise AssertionError("a non-queue repository must not reach the membership command")

    monkeypatch.setattr(gate, "_queue_membership", _never)
    monkeypatch.setattr(ssm, "_gh_rest_json", _never)
    assert gate.queued_push_verdict(f"git push origin {BRANCH}", root=repo) is None
    assert gate.queued_push_verdict("git push", root=repo) is None


@pytest.mark.parametrize("code", [1, 21, 22, 23, 24, 25])
def test_each_failed_read_denies(tmp_path, monkeypatch, repo, code: int) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _membership(monkeypatch, code, "o/r#7 on main: something is unreadable")
    reason = gate.queued_push_verdict(f"git push origin {BRANCH}", root=repo)
    assert reason is not None and f"exit {code}" in reason


def test_an_unreadable_queue_file_denies(tmp_path, monkeypatch, repo) -> None:
    path = tmp_path / "merge-queue.json"
    path.write_text("{broken", encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(path))
    _membership(monkeypatch, 0)
    reason = gate.queued_push_verdict(f"git push origin {BRANCH}", root=repo)
    assert reason is not None and "merge-queue file unreadable" in reason


def test_a_url_remote_is_resolved_to_its_repository(tmp_path, monkeypatch, repo) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    calls = _membership(monkeypatch, 20)
    command = f"git push https://github.com/{SLUG}.git HEAD:{BRANCH}"
    assert gate.queued_push_verdict(command, root=repo) is not None
    assert calls == [(SLUG, BRANCH)]


def test_a_non_push_git_command_is_not_judged(tmp_path, monkeypatch, repo) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    calls = _membership(monkeypatch, 20)
    assert gate.queued_push_verdict("git status && git fetch origin", root=repo) is None
    assert calls == []


def test_the_shell_plane_and_the_payload_plane_both_ask(tmp_path, monkeypatch, repo) -> None:
    """Wired at both first-publication call sites: Claude/Cursor payloads and _evaluate."""
    _queues(tmp_path, monkeypatch, [SLUG])
    _membership(monkeypatch, 20)
    monkeypatch.setattr(gate, "first_publication_verdict", lambda command, root: None)
    monkeypatch.setattr(gate, "command_requires_human", lambda command, root: None)
    command = f"git push origin {BRANCH}"
    shell = gate._evaluate("Bash", {"command": command}, root=repo)
    assert shell is not None and "queued PR" in shell
    payload = json.dumps({"tool_input": {"command": command}, "cwd": str(repo)})
    monkeypatch.setattr(gate, "workspace_from_event", lambda event: repo)
    monkeypatch.setattr(gate, "resolve_pwd_workspace", lambda command, event: command)
    monkeypatch.setattr(gate, "effective_root", lambda command, root: root)
    via_payload = gate._first_publication_from_payload(payload)
    assert via_payload is not None and "queued PR" in via_payload


# --- the one membership command -----------------------------------------------------------


def _rest(monkeypatch, answers: dict[str, Any]) -> list[str]:
    seen: list[str] = []

    def _get(path: str) -> Any:
        seen.append(path)
        for prefix, answer in answers.items():
            if path.startswith(prefix):
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise RuntimeError(f"unexpected read {path}")

    monkeypatch.setattr(ssm, "_gh_rest_json", _get)
    return seen


def test_membership_by_branch_with_no_open_pr_is_not_queued(tmp_path, monkeypatch, capsys) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _rest(monkeypatch, {f"repos/{SLUG}/pulls?head=o:{BRANCH}": []})
    assert queue_membership.main(["--repo", SLUG, "--branch", BRANCH]) == 0
    assert "no open PR" in capsys.readouterr().out


def test_membership_by_branch_resolves_the_pr_and_reads_the_live_evidence(
    tmp_path, monkeypatch, capsys
) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    ref = "refs/heads/gh-readonly-queue/main/pr-7-" + "a" * 40
    seen = _rest(
        monkeypatch,
        {
            f"repos/{SLUG}/pulls?head=o:{BRANCH}": [{"number": 7, "base": {"ref": "main"}}],
            f"repos/{SLUG}/rules/branches/main": [{"type": "merge_queue", "parameters": {}}],
            f"repos/{SLUG}/git/matching-refs/heads/gh-readonly-queue/main/pr-7-": [{"ref": ref}],
        },
    )
    assert queue_membership.main(["--repo", SLUG, "--branch", BRANCH]) == ssm.MEMBERSHIP_QUEUED
    assert ref in capsys.readouterr().out
    assert not any("timeline" in path for path in seen), "a ref is enough; no timeline read"


def test_membership_on_a_base_the_file_does_not_list_reads_nothing_more(
    tmp_path, monkeypatch, capsys
) -> None:
    _queues(tmp_path, monkeypatch, ["other/repo"])
    seen = _rest(monkeypatch, {})
    assert queue_membership.main(["--repo", SLUG, "--pr", "7", "--base", "main"]) == 0
    assert seen == []
    assert "not a merge-queue base" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("answers", "code"),
    [
        ({f"repos/{SLUG}/pulls?head": RuntimeError("HTTP 502")}, ssm.MEMBERSHIP_PR_UNREADABLE),
        ({f"repos/{SLUG}/rules": RuntimeError("HTTP 502")}, ssm.MEMBERSHIP_RULE_UNREADABLE),
        (
            {
                f"repos/{SLUG}/rules": [{"type": "merge_queue", "parameters": {}}],
                f"repos/{SLUG}/git/matching-refs": RuntimeError("HTTP 502"),
            },
            ssm.MEMBERSHIP_REFS_UNREADABLE,
        ),
        (
            {
                f"repos/{SLUG}/rules": [{"type": "merge_queue", "parameters": {}}],
                f"repos/{SLUG}/git/matching-refs": [],
                f"repos/{SLUG}/issues/7/timeline": RuntimeError("HTTP 502"),
            },
            ssm.MEMBERSHIP_TIMELINE_UNREADABLE,
        ),
    ],
    ids=["pr", "rule", "refs", "timeline"],
)
def test_membership_read_failures_have_distinct_codes(tmp_path, monkeypatch, answers, code) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _rest(monkeypatch, answers)
    argv = (
        ["--repo", SLUG, "--branch", BRANCH]
        if code == ssm.MEMBERSHIP_PR_UNREADABLE
        else ["--repo", SLUG, "--pr", "7", "--base", "main"]
    )
    assert queue_membership.main(argv) == code


def test_membership_with_an_unreadable_queue_file_has_its_own_code(tmp_path, monkeypatch) -> None:
    path = tmp_path / "merge-queue.json"
    path.write_text("{broken", encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(path))
    _rest(monkeypatch, {})
    code = queue_membership.main(["--repo", SLUG, "--pr", "7", "--base", "main"])
    assert code == ssm.MEMBERSHIP_QUEUE_FILE_UNREADABLE


# --- review 4772530796: a refspec-less push may update a differently named branch -----------


def _git_config(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "config", *args], check=True, capture_output=True)


def test_a_refspec_less_push_checks_the_upstream_branch_too(tmp_path, monkeypatch, repo) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _git_config(repo, f"branch.{BRANCH}.remote", "origin")
    _git_config(repo, f"branch.{BRANCH}.merge", "refs/heads/queued-pr")
    _git_config(repo, "push.default", "upstream")
    calls: list[tuple[str, str]] = []

    def _run(slug: str, branch: str) -> tuple[int, str]:
        calls.append((slug, branch))
        return (20, "o/r#9 on main: in the merge queue") if branch == "queued-pr" else (0, "no PR")

    monkeypatch.setattr(gate, "_queue_membership", _run)
    reason = gate.queued_push_verdict("git push", root=repo)
    assert reason is not None and "o/r#9" in reason
    assert calls == [(SLUG, BRANCH), (SLUG, "queued-pr")]


def test_an_explicit_branch_is_not_widened_by_the_upstream(tmp_path, monkeypatch, repo) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _git_config(repo, f"branch.{BRANCH}.merge", "refs/heads/queued-pr")
    calls = _membership(monkeypatch, 0, "not queued")
    assert gate.queued_push_verdict(f"git push origin {BRANCH}", root=repo) is None
    assert calls == [(SLUG, BRANCH)]


def test_a_configured_remote_push_mapping_fails_closed_for_a_refspec_less_push(
    tmp_path, monkeypatch, repo
) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _git_config(repo, "remote.origin.push", "refs/heads/*:refs/heads/mirror/*")
    calls = _membership(monkeypatch, 0)
    reason = gate.queued_push_verdict("git push", root=repo)
    assert reason is not None and "remote.origin.push" in reason
    assert calls == []


# --- review 4772530806: every open PR on the pushed branch is checked ----------------------


def _open_prs(*bases: str) -> list[dict[str, Any]]:
    return [{"number": 7 + i, "base": {"ref": base}} for i, base in enumerate(bases)]


def test_a_branch_with_a_queued_pr_on_a_second_base_is_queued(
    tmp_path, monkeypatch, capsys
) -> None:
    path = tmp_path / "merge-queue.json"
    path.write_text(
        json.dumps(
            {
                "schema": "l9.merge-queue.v1",
                "queues": [{"repo": SLUG, "base": "main"}, {"repo": SLUG, "base": "release"}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(path))
    rule = [{"type": "merge_queue", "parameters": {}}]
    ref = "refs/heads/gh-readonly-queue/release/pr-8-" + "c" * 40
    _rest(
        monkeypatch,
        {
            f"repos/{SLUG}/pulls?head=o:{BRANCH}": _open_prs("main", "release"),
            f"repos/{SLUG}/rules/branches/": rule,
            f"repos/{SLUG}/git/matching-refs/heads/gh-readonly-queue/main/pr-7-": [],
            f"repos/{SLUG}/git/matching-refs/heads/gh-readonly-queue/release/pr-8-": [{"ref": ref}],
            f"repos/{SLUG}/issues/7/timeline": [],
        },
    )
    assert queue_membership.main(["--repo", SLUG, "--branch", BRANCH]) == ssm.MEMBERSHIP_QUEUED
    assert "#8" in capsys.readouterr().out


def test_a_branch_with_one_unreadable_pr_is_unreadable(tmp_path, monkeypatch) -> None:
    _queues(tmp_path, monkeypatch, [SLUG])
    _rest(
        monkeypatch,
        {
            f"repos/{SLUG}/pulls?head=o:{BRANCH}": _open_prs("main", "main"),
            f"repos/{SLUG}/rules/branches/main": RuntimeError("HTTP 502"),
        },
    )
    code = queue_membership.main(["--repo", SLUG, "--branch", BRANCH])
    assert code == ssm.MEMBERSHIP_RULE_UNREADABLE


def test_every_page_of_open_prs_is_read(tmp_path, monkeypatch) -> None:
    _queues(tmp_path, monkeypatch, ["other/repo"])
    first = [{"number": n, "base": {"ref": "dev"}} for n in range(1, 101)]
    seen = _rest(
        monkeypatch,
        {
            f"repos/{SLUG}/pulls?head=o:{BRANCH}&state=open&per_page=100&page=1": first,
            f"repos/{SLUG}/pulls?head=o:{BRANCH}&state=open&per_page=100&page=2": [],
        },
    )
    assert queue_membership.main(["--repo", SLUG, "--branch", BRANCH]) == 0
    assert any("page=2" in path for path in seen)
