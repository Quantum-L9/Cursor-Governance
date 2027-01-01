"""MQ-a: the merge tool's queue path reports what happened and uses the declared method.

One failing case per objective item of ``lanes/MQa_QUEUE_TOOL_FIXES.md`` (red against the pre-MQ-a
tree, G34 #1302 at ``66f3b75ad4db11bee0b1dc8729f190c6e7bf57d7``), plus controls that pass before and
after. Every GitHub read and write goes through the module's own seams (``_gh_rest_json``,
``_rest_only``, ``queue_state``, ``enqueue_call``, ``dequeue_call``, ``disarm_call``, ...), so no
network is touched and no real queue is entered.

1. A dequeue that does not remove the PR is reported as ``DEQUEUE_UNSUPPORTED``, never success.
2. Unknown queue membership (``queued=None``) is not "withdrawn".
3. ``queue_state`` reads the whole issue timeline and re-reads once before deciding.
4. Every ``MERGED`` record carries ``merge_commit_sha`` and ``merged_by`` read back from the API.
5. ``--run`` on the queue path ends its output with one status line.
6. A SQUASH queue never squashes a stack parent: admission goes through ``select_merge_method``.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = "53"
A = "a" * 40
B = "b" * 40
MERGE_COMMIT = "e" * 40
STATUS_WORDS = ("QUEUED", "MERGED", "REFUSED", "DEQUEUE_UNSUPPORTED")


def _authorized(repo: str, pr: str, sha: str, **_: Any) -> dict[str, Any]:
    return {"status": "AUTHORIZED", "repo": repo, "pr": int(pr), "head_sha": sha, "reason": "ok"}


@pytest.fixture
def queue_base(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """A queue-protected ``main`` with a granted, board=merge leaf PR at head A."""
    calls: dict[str, Any] = {"enqueue": 0, "dequeue": 0, "disarm": 0}
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(ssm, "_unbound_ledger_path", lambda: tmp_path / ssm.UNBOUND_LEDGER_NAME)
    monkeypatch.setattr(ssm, "QUEUE_POLL_SECONDS", 0)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(
        ssm,
        "queue_rule",
        lambda repo, base, pr="": {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}},
    )
    monkeypatch.setattr(ssm, "authorization_status", _authorized)
    monkeypatch.setattr(ssm, "board_verdict", lambda repo, pr: {"board": "merge"})
    monkeypatch.setattr(ssm, "live_head_sha", lambda repo, pr: A)
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        ssm, "long_lived_head", lambda repo, pr, head: {"long_lived": False, "reasons": []}
    )
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [])
    # Queue-tip probe and eject diagnosis read git and GitHub; covered on their own in
    # test_stack_safe_merge_queue_tip.py.
    monkeypatch.setattr(ssm, "queue_tip_refusal", lambda *a, **k: None)
    # board=merge means every check at A is green; the FIX-FIRST read of GitHub is covered
    # in test_stack_safe_merge_fix_first.py.
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(
        ssm,
        "eject_cause",
        lambda *a, **k: {"eject_cause": "undetermined", "retryable": False, "eject_detail": ""},
    )

    def _count(name: str):
        def call(*args: Any, **kwargs: Any) -> None:
            calls[name] += 1

        return call

    monkeypatch.setattr(ssm, "enqueue_call", _count("enqueue"))
    monkeypatch.setattr(ssm, "dequeue_call", _count("dequeue"))
    monkeypatch.setattr(ssm, "disarm_call", _count("disarm"))
    return calls


def _states(monkeypatch: pytest.MonkeyPatch, *states: dict[str, Any]) -> None:
    """``queue_state`` answers these in order, repeating the last one."""
    seq = list(states)

    def _state(repo: str, pr: str) -> dict[str, Any]:
        return dict(seq.pop(0) if len(seq) > 1 else seq[0])

    monkeypatch.setattr(ssm, "queue_state", _state)


def _last_line(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1].strip() if lines else ""


# --- 1. a dequeue that does not dequeue is reported, never success ------------------------


def test_withdraw_reports_dequeue_unsupported_when_the_pr_stays_queued(
    queue_base, monkeypatch
) -> None:
    # REST surface: DELETE ccr/auto_merge returns success but the PR is still in the queue.
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    _states(monkeypatch, {"queued": True, "head": B, "armed": False, "merged": False})
    outcome = ssm.withdraw(REPO, PR, A, "head moved to " + B, observed_head=B)
    assert outcome["status"] == "DEQUEUE_UNSUPPORTED", outcome


def test_queue_run_exits_non_zero_with_dequeue_unsupported_last(
    queue_base, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    _states(
        monkeypatch,
        {"queued": True, "head": A, "entry_head": None, "armed": False, "merged": False},
        {"queued": True, "head": B, "entry_head": None, "armed": False, "merged": False},
    )
    code = ssm.main(["--repo", REPO, "--queue", f"{PR}@{A}"])
    out = capsys.readouterr().out
    assert code != 0
    assert _last_line(out) == "DEQUEUE_UNSUPPORTED", out


# --- 2. unknown membership is not "withdrawn" ---------------------------------------------


def test_unknown_membership_is_not_withdrawn() -> None:
    # pulls/{n}.auto_merge is null while a PR sits in a merge queue: armed=False says nothing.
    assert ssm._withdrawn({"queued": None, "armed": False}) is False


def test_known_removal_is_still_withdrawn() -> None:  # control
    assert ssm._withdrawn({"queued": False, "armed": False}) is True


# --- 3. the whole timeline, re-read once before a decision ----------------------------------


def _timeline_router(pages_per_read: list[list[list[dict[str, Any]]]], log: list[str]):
    """REST answers: pulls/{n}, and the timeline paged; each full re-read gets the next set."""
    reads = {"n": 0}

    def _get(path: str) -> Any:
        log.append(path)
        parsed = urllib.parse.urlsplit(path)
        if parsed.path == f"repos/{REPO}/pulls/{PR}":
            return {"head": {"sha": A}, "merged": False, "auto_merge": None}
        if parsed.path == f"repos/{REPO}/issues/{PR}/timeline":
            page = int((urllib.parse.parse_qs(parsed.query).get("page") or ["1"])[0])
            pages = pages_per_read[min(reads["n"], len(pages_per_read) - 1)]
            chunk = pages[page - 1] if page - 1 < len(pages) else []
            if not chunk:
                reads["n"] += 1
            return chunk
        raise RuntimeError(f"unexpected REST path {path}")

    return _get


def test_queue_state_reads_every_timeline_page(monkeypatch) -> None:
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    filler = [{"event": "commented"} for _ in range(100)]
    full = [filler, [{"event": "added_to_merge_queue"}]]
    log: list[str] = []
    monkeypatch.setattr(ssm, "_gh_rest_json", _timeline_router([full, full], log))
    state = ssm.queue_state(REPO, PR)
    assert state["queued"] is True, (state, log)


def test_queue_state_decides_on_a_re_read(monkeypatch) -> None:
    # The first full read is stale (removed); the re-read before deciding shows it re-added.
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    stale = [[{"event": "added_to_merge_queue"}, {"event": "removed_from_merge_queue"}]]
    fresh = [
        [
            {"event": "added_to_merge_queue"},
            {"event": "removed_from_merge_queue"},
            {"event": "added_to_merge_queue"},
        ]
    ]
    log: list[str] = []
    monkeypatch.setattr(ssm, "_gh_rest_json", _timeline_router([stale, fresh], log))
    state = ssm.queue_state(REPO, PR)
    assert state["queued"] is True, (state, log)


# --- 4. MERGED records carry merge_commit_sha and merged_by ---------------------------------


def _merged_pull(monkeypatch) -> None:
    def _get(path: str) -> Any:
        if urllib.parse.urlsplit(path).path == f"repos/{REPO}/pulls/{PR}":
            return {
                "head": {"sha": A},
                "base": {"ref": "main"},
                "merged": True,
                "state": "closed",
                "merge_commit_sha": MERGE_COMMIT,
                "merged_by": {"login": "operator"},
            }
        raise RuntimeError(f"unexpected REST path {path}")

    monkeypatch.setattr(ssm, "_gh_rest_json", _get)


def test_queue_merged_record_carries_sha_and_merged_by(queue_base, monkeypatch) -> None:
    _merged_pull(monkeypatch)
    _states(monkeypatch, {"queued": False, "head": A, "armed": False, "merged": True})
    outcome = ssm.watch_step(REPO, PR, A)
    assert outcome is not None and outcome["status"] == "MERGED", outcome
    assert outcome.get("merge_commit_sha") == MERGE_COMMIT, outcome
    assert outcome.get("merged_by") == "operator", outcome


def test_direct_merged_record_carries_merged_by(monkeypatch, capsys) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        ssm, "long_lived_head", lambda repo, pr, head: {"long_lived": False, "reasons": []}
    )
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [])
    monkeypatch.setattr(ssm, "dead_base", lambda repo, pr, long_lived_bases=(): None)
    monkeypatch.setattr(ssm, "authorization_status", _authorized)
    monkeypatch.setattr(ssm, "branch_rules_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "_execute", lambda selection, delete_branch, head_sha="": 0)
    _merged_pull(monkeypatch)
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", A])
    out = capsys.readouterr().out
    assert code == 0, out
    record, _ = json.JSONDecoder().raw_decode(out.lstrip())
    assert record["status"] == "MERGED"
    assert record.get("merge_commit_sha") == MERGE_COMMIT, record
    assert record.get("merged_by") == "operator", record


# --- 5. --run on the queue path ends with one status line -----------------------------------


def _run_on_queue(queue_base, monkeypatch, capsys, outcome: dict[str, Any]) -> tuple[int, str]:
    monkeypatch.setattr(ssm, "dead_base", lambda repo, pr, long_lived_bases=(): None)
    monkeypatch.setattr(ssm, "branch_rules_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "run_queue", lambda repo, items, **kw: [dict(outcome)])
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", A])
    return code, capsys.readouterr().out


@pytest.mark.parametrize(
    ("outcome", "line"),
    [
        ({"status": "MERGED", "pr": 53, "granted_head": A}, "MERGED"),
        ({"status": "QUEUED", "pr": 53, "granted_head": A}, "QUEUED"),
        ({"status": "DEQUEUE_UNSUPPORTED", "pr": 53, "granted_head": A}, "DEQUEUE_UNSUPPORTED"),
        (
            {"status": "MERGE_PENDING", "pr": 53, "granted_head": A, "reason": "board is fix: red"},
            "REFUSED board is fix: red",
        ),
    ],
    ids=["merged", "queued", "dequeue-unsupported", "refused"],
)
def test_queue_run_prints_one_status_line_last(
    queue_base, monkeypatch, capsys, outcome, line
) -> None:
    _, out = _run_on_queue(queue_base, monkeypatch, capsys, outcome)
    assert _last_line(out) == line, out
    status_lines = [
        raw.strip() for raw in out.splitlines() if raw.strip().split(" ", 1)[0] in STATUS_WORDS
    ]
    assert status_lines == [line], out


# --- 6. a SQUASH queue never squashes a stack parent ----------------------------------------


def _queue_method(monkeypatch, method: str) -> None:
    monkeypatch.setattr(
        ssm,
        "queue_rule",
        lambda repo, base, pr="": {"type": "merge_queue", "parameters": {"merge_method": method}},
    )


def test_squash_queue_refuses_a_stack_parent(queue_base, monkeypatch) -> None:
    _queue_method(monkeypatch, "SQUASH")
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/parent", [54]))
    refusal = ssm.admit_for_queue(REPO, PR, A)
    assert refusal is not None, "a SQUASH queue would squash the stack parent #53"
    assert "squash" in str(refusal.get("reason", "")).lower(), refusal
    assert queue_base["enqueue"] == 0


def test_merge_queue_admits_a_stack_parent(queue_base, monkeypatch) -> None:  # control
    _queue_method(monkeypatch, "MERGE")
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/parent", [54]))
    assert ssm.admit_for_queue(REPO, PR, A) is None


def test_squash_queue_admits_a_leaf(queue_base, monkeypatch) -> None:  # control
    _queue_method(monkeypatch, "SQUASH")
    assert ssm.admit_for_queue(REPO, PR, A) is None


# --- non-queue amendment item 2: --queue on a non-queue base refuses --------------------------


def test_queue_on_a_non_queue_base_refuses_without_enqueue(queue_base, monkeypatch) -> None:
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    refusal = ssm.admit_for_queue(REPO, PR, A)
    assert refusal is not None and "no merge_queue rule" in refusal["reason"], refusal
    assert queue_base["enqueue"] == 0


# --- exact-head readback: a merged observation is not a grant --------------------


def _watch(monkeypatch, *, queue: dict[str, Any], readback: Any) -> dict[str, Any] | None:
    monkeypatch.setattr(ssm, "queue_state", lambda *_a, **_k: queue)

    def _read(*_a, **_k):
        if isinstance(readback, Exception):
            raise readback
        return readback

    monkeypatch.setattr(ssm, "merged_state", _read)
    return ssm.watch_step(REPO, PR, A)


def test_merged_observation_of_different_head_cannot_certify_granted_head(monkeypatch) -> None:
    result = _watch(
        monkeypatch,
        queue={"merged": True, "head": B, "queued": False, "armed": False},
        readback={"merged": True, "merge_commit_sha": "c" * 40, "merged_by": "operator"},
    )
    assert result is not None
    assert result["status"] != "MERGED"
    assert result.get("granted_head") == A


def test_merged_observation_without_a_head_cannot_certify_granted_head(monkeypatch) -> None:
    result = _watch(
        monkeypatch,
        queue={"merged": True, "head": "", "queued": False, "armed": False},
        readback={"merged": True, "merge_commit_sha": MERGE_COMMIT, "merged_by": "operator"},
    )
    assert result is not None and result["status"] != "MERGED"


def test_readback_exception_is_not_a_merged_proof(monkeypatch) -> None:
    result = _watch(
        monkeypatch,
        queue={"merged": True, "head": A, "queued": False, "armed": False},
        readback=RuntimeError("github unread"),
    )
    assert result is not None and result["status"] != "MERGED"
    assert not result.get("merge_commit_sha")


def test_readback_that_is_not_merged_is_not_a_merged_proof(monkeypatch) -> None:
    result = _watch(
        monkeypatch,
        queue={"merged": True, "head": A, "queued": False, "armed": False},
        readback={"merged": False, "merge_commit_sha": MERGE_COMMIT, "merged_by": "operator"},
    )
    assert result is not None and result["status"] != "MERGED"


def test_readback_without_a_valid_merge_sha_is_not_a_merged_proof(monkeypatch) -> None:
    result = _watch(
        monkeypatch,
        queue={"merged": True, "head": A, "queued": False, "armed": False},
        readback={"merged": True, "merge_commit_sha": "not-a-sha", "merged_by": "operator"},
    )
    assert result is not None and result["status"] != "MERGED"


def test_granted_head_with_a_valid_readback_stays_merged(monkeypatch) -> None:
    result = _watch(
        monkeypatch,
        queue={"merged": True, "head": A, "queued": False, "armed": False},
        readback={"merged": True, "merge_commit_sha": MERGE_COMMIT, "merged_by": "operator"},
    )
    assert result is not None and result["status"] == "MERGED"
    assert result["granted_head"] == A
    assert result["merge_commit_sha"] == MERGE_COMMIT
    assert result["merged_by"] == "operator"


def test_report_queue_nested_merged_exits_zero(capsys) -> None:
    row = {
        "granted_head": A,
        "merge_commit_sha": MERGE_COMMIT,
        "merged_by": "operator",
        "pr": int(PR),
        "repo": REPO,
        "status": "MERGED",
    }
    rc = ssm._report_queue(REPO, [row])
    out = capsys.readouterr().out
    assert rc == 0
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[-1] == "MERGED"
    body = json.loads("\n".join(lines[:-1]))
    assert body == {"queue": [row], "repo": REPO}


def test_report_queue_queued_exits_pending_and_is_not_merged(capsys) -> None:
    rc = ssm._report_queue(REPO, [{"granted_head": A, "pr": int(PR), "status": "QUEUED"}])
    out = capsys.readouterr().out
    assert rc == ssm.MERGE_PENDING_EXIT
    assert out.strip().splitlines()[-1] == "QUEUED"
