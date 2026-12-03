"""MQ-E-LIVE audit (#1376 @ 24494dee): pushes and reads that the queued-push check misses.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR; CTO ASSIGN 16:04Z, owner gate rules
1-7, the AUDITOR-PUSH-QUEUE additions). Builders must not edit this file.
l9-auditor-authored

The spec's GATE CHANGE covers "compound and wrapped commands" and the owner's rule 1 resolves the
push target. At this head ``queued_push_verdict`` reads pushes through
``first_publication_gate.publication_forms``, which does not peel the G35 wrappers. So
``time``, ``env NAME=v``, ``nohup`` and ``timeout`` in front of a push onto a queued PR make no
membership call and are allowed. A push that deletes the queued PR's head branch (``:<b>``,
``--delete <b>``) also ejects the entry and is allowed. ``--repo=<remote>`` (a ``git push``
option naming the remote) makes the branch read as the remote, so the push is allowed.

In the one membership command, a live-rule read that answers with something other than a list
(``null``, or an object) is read as "no live rule". That makes it not queued, which is fail-open
where the spec says every read fails closed. A head branch with two open PRs (two bases) is
resolved with ``per_page=1``, so the second, queued PR is never seen.

Harness: ``test_gate_queued_push.py`` (``repo``, ``_queues``, ``_membership``), loaded by path.
The membership seam and ``_gh_rest_json`` are replaced by recorders, so nothing reaches GitHub.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

_HARNESS = Path(__file__).with_name("test_gate_queued_push.py")
_spec = importlib.util.spec_from_file_location("_mq_e_live_gate_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

repo = _harness.repo  # fixture: a local checkout on BRANCH whose origin is github.com/o/r
gate, queue_membership, ssm = _harness.gate, _harness.queue_membership, _harness.ssm
SLUG, BRANCH = _harness.SLUG, _harness.BRANCH
PUSH = "git push"


@pytest.mark.parametrize(
    "command",
    [
        f"time {PUSH} origin {BRANCH}",
        f"env X=1 {PUSH} origin {BRANCH}",
        f"nohup {PUSH} origin {BRANCH}",
        f"timeout 30 {PUSH} origin {BRANCH}",
        f"{PUSH} origin :{BRANCH}",
        f"{PUSH} --delete origin {BRANCH}",
        f"{PUSH} --repo=origin {BRANCH}",
    ],
    ids=["time", "env", "nohup", "timeout", "delete-refspec", "delete-flag", "repo-option"],
)
def test_a_push_onto_a_queued_pr_is_denied(tmp_path, monkeypatch, repo, command) -> None:
    _harness._queues(tmp_path, monkeypatch, [SLUG])
    calls = _harness._membership(monkeypatch, 20, "o/r#7 on main: in the merge queue")
    reason = gate.queued_push_verdict(command, root=repo)
    assert reason is not None, (command, calls)


def test_a_non_queue_repository_makes_zero_calls_for_every_form(
    tmp_path, monkeypatch, repo
) -> None:  # control
    _harness._queues(tmp_path, monkeypatch, ["other/repo"])
    calls = _harness._membership(monkeypatch, 20)
    for command in (f"time {PUSH} origin {BRANCH}", f"{PUSH} origin {BRANCH}", PUSH):
        assert gate.queued_push_verdict(command, root=repo) is None, command
    assert calls == []


# --- the one membership command ------------------------------------------------------------

RULE = [{"type": "merge_queue", "parameters": {}}]


def _rest(monkeypatch, answer) -> list[str]:
    seen: list[str] = []

    def _get(path: str) -> Any:
        seen.append(path)
        return answer(path)

    monkeypatch.setattr(ssm, "_gh_rest_json", _get)
    return seen


@pytest.mark.parametrize("shape", [None, {}, {"message": "ok"}], ids=["null", "empty", "object"])
def test_a_rule_read_that_is_not_a_list_is_unreadable_not_no_rule(
    tmp_path, monkeypatch, shape
) -> None:
    _harness._queues(tmp_path, monkeypatch, [SLUG])
    _rest(monkeypatch, lambda path: shape if "/rules/" in path else [])
    code = queue_membership.main(["--repo", SLUG, "--pr", "7", "--base", "main"])
    assert code == ssm.MEMBERSHIP_RULE_UNREADABLE, code


def test_an_empty_rule_list_is_no_live_rule(tmp_path, monkeypatch) -> None:  # control
    _harness._queues(tmp_path, monkeypatch, [SLUG])
    _rest(monkeypatch, lambda path: [] if "/rules/" in path else [])
    assert queue_membership.main(["--repo", SLUG, "--pr", "7", "--base", "main"]) == 0


def test_a_second_open_pr_on_the_same_head_branch_is_seen(tmp_path, monkeypatch) -> None:
    """Two open PRs share the head branch (bases ``release`` and ``main``); #8 on main is queued."""
    _harness._queues(tmp_path, monkeypatch, [SLUG])
    pulls = [{"number": 7, "base": {"ref": "release"}}, {"number": 8, "base": {"ref": "main"}}]
    ref8 = "refs/heads/gh-readonly-queue/main/pr-8-" + "c" * 40

    def answer(path: str) -> Any:
        if "/pulls?" in path:
            return pulls[:1] if "per_page=1" in path else pulls
        if "/rules/" in path:
            return RULE
        if "matching-refs/heads/gh-readonly-queue/main/pr-8-" in path:
            return [{"ref": ref8}]
        return []

    _rest(monkeypatch, answer)
    assert queue_membership.main(["--repo", SLUG, "--branch", BRANCH]) == ssm.MEMBERSHIP_QUEUED


@pytest.mark.parametrize(
    ("refs", "events", "code"),
    [
        (["refs/heads/gh-readonly-queue/main/pr-123-" + "d" * 40], [], 0),
        ([], [{"event": "added_to_merge_queue"}, {"event": "removed_from_merge_queue"}], 0),
        (
            [],
            [
                {"event": "added_to_merge_queue"},
                {"event": "removed_from_merge_queue"},
                {"event": "added_to_merge_queue"},
            ],
            20,
        ),
        ([], [{"event": "labeled"}] * 100 + [{"event": "added_to_merge_queue"}], 20),
    ],
    ids=["pr-123-ref-is-not-pr-12", "add-remove", "add-remove-add", "add-on-page-2"],
)
def test_membership_evidence_cases(tmp_path, monkeypatch, refs, events, code) -> None:  # control
    _harness._queues(tmp_path, monkeypatch, [SLUG])

    def answer(path: str) -> Any:
        if "/rules/" in path:
            return RULE
        if "matching-refs" in path:
            return [{"ref": r} for r in refs]
        if "/timeline" in path:
            page = int(path.rsplit("page=", 1)[1])
            return events[(page - 1) * 100 : page * 100]
        return []

    _rest(monkeypatch, answer)
    assert queue_membership.main(["--repo", SLUG, "--pr", "12", "--base", "main"]) == code
