"""Merge-queue mode of stack_safe_merge.py and its merge_gate admission.

The queue path binds the grant to the head in code: enqueue only a granted
``board=merge`` head into a queue-protected base, accept it only when observed
queued at that head (else disarm), and dequeue -- or report UNBOUND_QUEUE_ENTRY
-- when the head moves while queued. GitHub's own behaviour on a push is UNKNOWN
and is never relied on here.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
GATE = REPO_ROOT / "ops" / "autonomy" / "merge_gate.py"
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
A = "a" * 40
B = "b" * 40
C = "c" * 40


class FakeGitHub:
    """Per-PR live state; every call the queue path makes goes through here."""

    def __init__(self, prs: dict[str, dict[str, Any]], *, queue_base: bool = True) -> None:
        self.prs = prs
        self.queue_base = queue_base
        self.calls: list[tuple[str, str]] = []

    def install(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
        monkeypatch.setattr(
            ssm,
            "queue_rule",
            lambda repo, base, pr="": (
                {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}
                if self.queue_base
                else None
            ),
        )
        monkeypatch.setattr(ssm, "authorization_status", self._auth)
        monkeypatch.setattr(ssm, "board_verdict", lambda repo, pr: {"board": self.prs[pr]["board"]})
        monkeypatch.setattr(ssm, "live_head_sha", lambda repo, pr: self.prs[pr]["head"])
        monkeypatch.setattr(ssm, "enqueue_call", self._enqueue)
        monkeypatch.setattr(ssm, "disarm_call", self._disarm)
        monkeypatch.setattr(ssm, "dequeue_call", self._dequeue)
        monkeypatch.setattr(ssm, "queue_state", self._state)
        monkeypatch.setattr(ssm, "merged_state", self._merged)
        # The queue-tip probe and the eject diagnosis read git and GitHub; this fake has
        # neither. Their own behaviour is covered in test_stack_safe_merge_queue_tip.py.
        monkeypatch.setattr(ssm, "queue_tip_refusal", lambda *a, **k: None)
        monkeypatch.setattr(
            ssm,
            "eject_cause",
            lambda *a, **k: {"eject_cause": "undetermined", "retryable": False, "eject_detail": ""},
        )
        ledger = tmp_path / ssm.UNBOUND_LEDGER_NAME
        monkeypatch.setattr(ssm, "_unbound_ledger_path", lambda: ledger)

    def _auth(self, repo: str, pr: str, sha: str, **_: Any) -> dict[str, Any]:
        granted = self.prs[pr].get("granted")
        if granted == sha:
            return {"status": "AUTHORIZED", "head_sha": sha}
        return {"status": "MERGE_PENDING", "reason": f"no authorization for {sha}"}

    def _enqueue(self, repo: str, pr: str, sha: str) -> None:
        self.calls.append(("enqueue", pr))
        pr_state = self.prs[pr]
        pr_state["queued"] = pr_state.get("enters_queue", True)
        pr_state["armed"] = True
        # The next read is enqueue_one proving membership; the watch script starts after it.
        pr_state["proving"] = True

    def _disarm(self, repo: str, pr: str) -> None:
        self.calls.append(("disarm", pr))
        if self.prs[pr].get("disarm_fails"):
            raise RuntimeError("disarm refused")
        self.prs[pr]["armed"] = False
        if not self.prs[pr].get("sticky"):
            self.prs[pr]["queued"] = False

    def _dequeue(self, repo: str, pr: str) -> None:
        self.calls.append(("dequeue", pr))
        if self.prs[pr].get("sticky"):
            raise RuntimeError("dequeue refused")
        self.prs[pr]["queued"] = False
        self.prs[pr]["armed"] = False

    def _merged(self, repo: str, pr: str) -> dict[str, Any]:
        pr_state = self.prs[pr]
        if pr_state.get("merged") and pr_state.get("head"):
            return {
                "merged": True,
                "merge_commit_sha": pr_state.get("merge_commit_sha") or ("d" * 40),
                "merged_by": "operator",
            }
        return {"merged": False, "merge_commit_sha": None, "merged_by": None}

    def _state(self, repo: str, pr: str) -> dict[str, Any]:
        pr_state = self.prs[pr]
        script = pr_state.get("script")
        if pr_state.pop("proving", False):
            pass
        elif script and pr_state.get("queued") is True and self.calls[-1][0] == "enqueue":
            pr_state.update(script.pop(0))
        return {
            "queued": pr_state.get("queued", False),
            "head": pr_state["head"],
            "entry_head": None,
            "merged": pr_state.get("merged", False),
            "armed": pr_state.get("armed"),
        }


def _run(fake: FakeGitHub, items: list[tuple[str, str]]) -> list[dict[str, Any]]:
    return ssm.run_queue(REPO, items, poll=0, timeout=60, sleep=lambda _: None)


def _green(head: str, **extra: Any) -> dict[str, Any]:
    return {"head": head, "granted": head, "board": "merge", **extra}


# -- detection ---------------------------------------------------------------


def test_queue_rule_is_read_from_the_base_branch_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def rest(path: str) -> Any:
        seen.append(path)
        return [{"type": "pull_request"}, {"type": "merge_queue", "parameters": {}}]

    monkeypatch.setattr(ssm, "_gh_rest_json", rest)
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    assert ssm.queue_rule(REPO, "main") == {"type": "merge_queue", "parameters": {}}
    assert seen == [f"repos/{REPO}/rules/branches/main"]
    monkeypatch.setattr(ssm, "_gh_rest_json", lambda path: [{"type": "pull_request"}])
    assert ssm.queue_rule(REPO, "main") is None


def test_run_on_a_queue_base_hands_the_pr_to_the_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = tmp_path / "probe.json"
    probe.write_text(
        json.dumps(
            {
                f"{REPO}#7": {
                    "head": "feat/x",
                    "children": [],
                    "base": "main",
                    "merge_queue": True,
                    "sha": A,
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(probe))
    monkeypatch.setattr(
        ssm,
        "authorization_status",
        lambda repo, pr, sha, **_: {"status": "AUTHORIZED", "head_sha": A},
    )
    handed: list[Any] = []
    monkeypatch.setattr(
        ssm,
        "run_queue",
        lambda repo, items, **_: handed.append(items) or [{"status": "MERGED", "pr": 7}],
    )
    monkeypatch.setattr(
        ssm, "_execute", lambda *a, **k: pytest.fail("direct merge on a queue base")
    )
    assert ssm.main(["--repo", REPO, "--pr", "7", "--run", "--head-sha", A]) == 0
    assert handed == [[("7", A)]]


# -- enqueue ---------------------------------------------------------------


def test_the_whole_set_is_enqueued_in_the_given_order_and_watched_to_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub(
        {
            "3": _green(A, script=[{"merged": True}]),
            "1": _green(B, script=[{"merged": True}]),
            "2": _green(C, script=[{"merged": True}]),
        }
    )
    fake.install(monkeypatch, tmp_path)
    outcomes = _run(fake, [("3", A), ("1", B), ("2", C)])
    assert [c for c in fake.calls if c[0] == "enqueue"] == [
        ("enqueue", "3"),
        ("enqueue", "1"),
        ("enqueue", "2"),
    ]
    assert [o["status"] for o in outcomes] == ["MERGED", "MERGED", "MERGED"]


@pytest.mark.parametrize(
    "state",
    [
        {"head": A, "granted": None, "board": "merge"},  # no authorization
        {"head": B, "granted": A, "board": "merge"},  # head moved since the grant
        {"head": A, "granted": A, "board": "fix"},  # not green
    ],
)
def test_ungranted_moved_or_red_heads_are_never_enqueued(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: dict[str, Any]
) -> None:
    fake = FakeGitHub({"5": state})
    fake.install(monkeypatch, tmp_path)
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "MERGE_PENDING"
    assert fake.calls == []


def test_a_pr_that_does_not_enter_the_queue_at_once_is_disarmed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub({"5": _green(A, enters_queue=False)})
    fake.install(monkeypatch, tmp_path)
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "MERGE_PENDING"
    assert outcome["withdrawn"] is True
    assert fake.calls == [("enqueue", "5"), ("dequeue", "5"), ("disarm", "5")]
    assert fake.prs["5"]["armed"] is False


def test_unobservable_membership_is_disarmed_not_assumed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub({"5": _green(A, enters_queue=None)})
    fake.install(monkeypatch, tmp_path)
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "MERGE_PENDING"
    assert "could not be observed" in outcome["reason"]
    assert ("disarm", "5") in fake.calls
    assert outcome["withdrawn"] is True


def test_no_auto_merge_on_a_base_without_a_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub({"5": _green(A)}, queue_base=False)
    fake.install(monkeypatch, tmp_path)
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "MERGE_PENDING"
    assert "no merge_queue rule" in outcome["reason"]
    assert fake.calls == []


# -- watcher -----------------------------------------------------------------


def test_the_watcher_dequeues_a_moved_head(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeGitHub({"5": _green(A, script=[{"head": B}])})
    fake.install(monkeypatch, tmp_path)
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "MERGE_PENDING"
    assert outcome["moved_head"] == B
    assert ("dequeue", "5") in fake.calls
    assert fake.prs["5"]["queued"] is False


def test_a_failed_dequeue_is_an_unbound_entry_that_stops_the_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub({"5": _green(A, sticky=True, script=[{"head": B}]), "6": _green(C)})
    fake.install(monkeypatch, tmp_path)
    monkeypatch.setattr(ssm, "_rest_only", lambda: False)  # the GraphQL surface this asserts
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "UNBOUND_QUEUE_ENTRY"
    assert (outcome["granted_head"], outcome["moved_head"]) == (A, B)
    ledger = json.loads((tmp_path / ssm.UNBOUND_LEDGER_NAME).read_text(encoding="utf-8"))
    assert REPO in ledger

    calls_before = len(fake.calls)
    [blocked] = _run(fake, [("6", C)])
    assert blocked["status"] == "MERGE_PENDING"
    assert "unbound queue entry outstanding" in blocked["reason"]
    assert len(fake.calls) == calls_before

    # Once the entry is gone from the queue the repository is enqueueable again.
    fake.prs["5"]["queued"] = False
    fake.prs["6"]["script"] = [{"merged": True}]
    [freed] = _run(fake, [("6", C)])
    assert freed["status"] == "MERGED"


def test_an_ejected_pr_is_re_enqueued_once_green_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub({"5": _green(A, script=[{"queued": False}])})
    fake.install(monkeypatch, tmp_path)
    [ejected] = _run(fake, [("5", A)])
    assert ejected["status"] == "EJECTED"

    # Remediation pushes a fix; the same instruction covers the new head.
    fake.prs["5"].update(_green(B, script=[{"merged": True}]))
    [merged] = _run(fake, [("5", B)])
    assert merged["status"] == "MERGED"
    assert [c for c in fake.calls if c[0] == "enqueue"] == [("enqueue", "5"), ("enqueue", "5")]


def test_a_failed_disarm_is_unbound_and_stops_the_rest_of_the_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Codex P1: an entry that cannot be proven disarmed must fail closed."""
    fake = FakeGitHub(
        {"5": _green(A, enters_queue=False, disarm_fails=True, sticky=True), "6": _green(C)}
    )
    fake.install(monkeypatch, tmp_path)
    first, second = _run(fake, [("5", A), ("6", C)])
    assert first["status"] == "UNBOUND_QUEUE_ENTRY"
    assert second["status"] == "MERGE_PENDING"
    assert "earlier item is unbound" in second["reason"]
    assert ("enqueue", "6") not in fake.calls
    assert REPO in json.loads((tmp_path / ssm.UNBOUND_LEDGER_NAME).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("sticky", "status"), [(False, "MERGE_PENDING"), (True, "UNBOUND_QUEUE_ENTRY")]
)
def test_a_watcher_timeout_withdraws_the_entry_or_records_it_unbound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sticky: bool, status: str
) -> None:
    """Codex P1: no queue entry outlives its watcher."""
    fake = FakeGitHub({"5": _green(A, sticky=sticky)})
    fake.install(monkeypatch, tmp_path)
    monkeypatch.setattr(ssm, "_rest_only", lambda: False)  # the GraphQL surface this asserts
    ticks = iter([0.0, 0.0, 120.0, 120.0])
    [outcome] = ssm.run_queue(
        REPO, [("5", A)], poll=0, timeout=60, sleep=lambda _: None, clock=lambda: next(ticks)
    )
    assert outcome["status"] == status
    assert "timed out" in outcome["reason"]
    assert ("dequeue", "5") in fake.calls


def test_a_revoked_authorization_withdraws_a_queued_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Codex P1: the latest instruction wins, also after the enqueue."""
    fake = FakeGitHub({"5": _green(A, script=[{"granted": None}])})
    fake.install(monkeypatch, tmp_path)
    [outcome] = _run(fake, [("5", A)])
    assert outcome["status"] == "MERGE_PENDING"
    assert "authorization withdrawn while queued" in outcome["reason"]
    assert outcome["withdrawn"] is True
    assert ("dequeue", "5") in fake.calls


def test_queue_items_must_name_a_full_head() -> None:
    assert ssm.parse_items([f"12@{A}"]) == [("12", A)]
    with pytest.raises(ValueError):
        ssm.parse_items(["12@abc"])


# -- merge_gate ------------------------------------------------------------------


def _hook(command: str, env: dict[str, str]) -> str:
    base = {**os.environ, "L9_MERGE_AUTHORITY_MODE": "strict", **env}
    base.pop("L9_MERGE_AUTHORIZED", None)
    proc = subprocess.run(
        [sys.executable, str(GATE)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        text=True,
        capture_output=True,
        env=base,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _grant(tmp_path: Path, pr: int, sha: str) -> Path:
    import time

    path = tmp_path / "merge-authorization.json"
    entry = {
        "repo": REPO,
        "pr": pr,
        "head_sha": sha,
        "issuer": "human",
        "expires_at": time.time() + 3600,
    }
    path.write_text(json.dumps({"authorizations": [entry]}), encoding="utf-8")
    return path


def _no_reviews(tmp_path: Path) -> Path:
    path = tmp_path / "reviews.json"
    path.write_text("{}", encoding="utf-8")
    return path


QUEUE_CMD = "python3 ops/autonomy/stack_safe_merge.py --repo " + REPO + " --queue "


def test_gate_admits_a_queue_run_only_for_granted_heads(tmp_path: Path) -> None:
    env = {
        "L9_MERGE_AUTHORIZATION_FILE": str(_grant(tmp_path, 7, A)),
        "L9_MERGE_REVIEW_FILE": str(_no_reviews(tmp_path)),
    }
    assert _hook(QUEUE_CMD + f"7@{A}", env).strip() == ""
    denied = _hook(QUEUE_CMD + f"7@{A} 8@{B}", env)
    assert "deny" in denied and "8" in denied
    assert "deny" in _hook(QUEUE_CMD + f"7@{B}", env)


def test_gate_still_denies_ad_hoc_auto_merge(tmp_path: Path) -> None:
    env = {
        "L9_MERGE_AUTHORIZATION_FILE": str(_grant(tmp_path, 7, A)),
        "L9_MERGE_REVIEW_FILE": str(_no_reviews(tmp_path)),
    }
    out = _hook(f"gh api --method PUT repos/{REPO}/pulls/7/ccr/auto_merge", env)
    assert "auto-merge" in out
    assert "deny" in _hook(f"gh pr merge 7 --repo {REPO} --auto --merge", env)


def test_rest_membership_without_a_queue_event_stays_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GitHub documents queue membership only over GraphQL; REST never guesses it."""
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    pulls = {"head": {"sha": A}, "merged": False, "auto_merge": {"enabled_by": {}}}

    def rest(path: str) -> Any:
        if "/timeline" in path:
            # Page 1 is the fixture's timeline; any later page is empty (the list has ended).
            query = dict(p.split("=", 1) for p in path.partition("?")[2].split("&") if "=" in p)
            return timeline if query.get("page", "1") == "1" else []
        return pulls

    monkeypatch.setattr(ssm, "_gh_rest_json", rest)
    timeline: list[dict[str, Any]] = [{"event": "labeled"}]
    assert ssm.queue_state(REPO, "5")["queued"] is None
    timeline = [{"event": "added_to_merge_queue"}]
    assert ssm.queue_state(REPO, "5")["queued"] is True
    timeline = [{"event": "added_to_merge_queue"}, {"event": "removed_from_merge_queue"}]
    assert ssm.queue_state(REPO, "5")["queued"] is False


# -- CIR-L11: the REST enqueue transport is merge-async, bound to the granted head ----------


class FakeGh:
    """Scripted ``gh api`` replies: (exit code, stdout JSON, stderr) per call, in order."""

    def __init__(self, replies: list[tuple[int, Any, str]]) -> None:
        self.replies = replies
        self.argvs: list[list[str]] = []

    def __call__(self, argv: list[str], **_kw: Any) -> Any:
        self.argvs.append(argv)
        code, body, err = self.replies.pop(0)

        class Proc:
            returncode = code
            stdout = json.dumps(body)
            stderr = err

        return Proc()


def _pending_body(uuid: str = "u-1", head: str = A) -> dict[str, Any]:
    return {
        "status": "pending",
        "details": {"uuid": uuid, "merge_action": "merge_queue", "expected_head_sha": head},
    }


def _rest(monkeypatch: pytest.MonkeyPatch, fake: FakeGh, base: str = "main") -> None:
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    monkeypatch.setattr(ssm.subprocess, "run", fake)
    monkeypatch.setattr(ssm, "MERGE_ASYNC_POLL_SECONDS", 0)
    monkeypatch.setattr(
        ssm,
        "_pull",
        lambda repo, pr: {"base": {"ref": base, "repo": {"default_branch": "main"}}},
    )


@pytest.mark.parametrize("base", ["agent/parent-branch", ""])
def test_merge_async_refuses_a_pr_that_may_carry_downstack_members(
    monkeypatch: pytest.MonkeyPatch, base: str
) -> None:
    """GitHub includes open downstack PRs in merge-async; only a trunk-based PR has none."""
    fake = FakeGh([])
    _rest(monkeypatch, fake, base=base)
    with pytest.raises(RuntimeError, match="downstack"):
        ssm.enqueue_call(REPO, "8", B)
    assert fake.argvs == []  # nothing was sent


def test_a_pending_request_blocker_survives_until_the_request_settles(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ledger = tmp_path / ssm.UNBOUND_LEDGER_NAME
    entry = {"status": "UNBOUND_QUEUE_ENTRY", "pr": 7, "merge_async": {"uuid": "u-1"}}
    ledger.write_text(json.dumps({REPO: {"7": entry}}), encoding="utf-8")
    monkeypatch.setattr(ssm, "queue_state", lambda repo, pr: {"queued": False, "head": A})
    fake = FakeGh([(0, _pending_body(), ""), (0, {"status": "failed", "details": {}}, "")])
    monkeypatch.setattr(ssm.subprocess, "run", fake)
    assert ssm.unbound_blockers(REPO, path=ledger) == [entry]  # not queued is not settled
    assert ssm.unbound_blockers(REPO, path=ledger) == []  # the request failed: settled
    assert fake.argvs[0] == ["gh", "api", f"repos/{REPO}/pulls/7/merge-async/u-1"]


def test_rest_enqueue_is_merge_async_bound_to_the_granted_head(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeGh(
        [
            (0, _pending_body(), ""),
            (0, {"status": "enqueued", "details": {"expected_head_sha": A}}, ""),
        ]
    )
    _rest(monkeypatch, fake)
    outcome = ssm.enqueue_call(REPO, "7", A)
    put = fake.argvs[0]
    assert put[:5] == ["gh", "api", "--method", "PUT", f"repos/{REPO}/pulls/7/merge-async"]
    fields = put[5:]
    assert ["-f", f"sha={A}"] == fields[0:2]
    assert ["-f", "merge_action=merge_queue"] == fields[2:4]
    assert ["-F", "bypass_rules=false"] == fields[4:6]
    # The 202 is reconciled through the documented result route, never taken as the entry.
    assert fake.argvs[1] == ["gh", "api", f"repos/{REPO}/pulls/7/merge-async/u-1"]
    assert outcome["status"] == "enqueued" and outcome["expected_head_sha"] == A
    # The retired auto-merge enqueue is never sent, and no other pull request is named.
    assert not any("ccr/auto_merge" in " ".join(argv) for argv in fake.argvs)
    assert all("pulls/7/" in " ".join(argv) for argv in fake.argvs)


@pytest.mark.parametrize(
    ("code", "body", "err", "detail"),
    [
        (
            1,
            {"status": "failed", "details": {"message": "Pull request is closed."}},
            "gh: HTTP 400",
            "HTTP 400",
        ),
        (1, {"message": "Validation Failed"}, "gh: Validation Failed (HTTP 422)", "HTTP 422"),
        (1, {"message": "Not Found"}, "gh: Not Found (HTTP 404)", "HTTP 404"),
    ],
)
def test_a_refused_merge_async_is_merge_pending_not_queued(
    monkeypatch: pytest.MonkeyPatch, code: int, body: Any, err: str, detail: str
) -> None:
    fake = FakeGh([(code, body, err)])
    _rest(monkeypatch, fake)
    with pytest.raises(RuntimeError, match=detail):
        ssm.enqueue_call(REPO, "7", A)
    assert len(fake.argvs) == 1  # no fallback transport is tried


def test_a_failed_request_result_is_a_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeGh(
        [
            (0, _pending_body(), ""),
            (0, {"status": "failed", "details": {"message": "Head moved"}}, ""),
        ]
    )
    _rest(monkeypatch, fake)
    with pytest.raises(RuntimeError, match="Head moved"):
        ssm.enqueue_call(REPO, "7", A)


def test_a_409_pending_request_is_reconciled_not_success(monkeypatch: pytest.MonkeyPatch) -> None:
    replies = [(1, _pending_body("u-9"), "gh: HTTP 409")]
    replies += [(0, _pending_body("u-9"), "")] * ssm.MERGE_ASYNC_POLLS
    fake = FakeGh(replies)
    _rest(monkeypatch, fake)
    outcome = ssm.enqueue_call(REPO, "7", A)
    assert outcome["status"] == "pending" and outcome["uuid"] == "u-9"
    assert len(fake.argvs) == 1 + ssm.MERGE_ASYNC_POLLS  # bounded


def _enqueue_one_with(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, outcome: dict[str, Any], state: dict[str, Any]
) -> dict[str, Any]:
    monkeypatch.setattr(ssm, "enqueue_call", lambda repo, pr, sha: outcome)
    monkeypatch.setattr(ssm, "queue_state", lambda repo, pr: dict(state))
    monkeypatch.setattr(ssm, "dequeue_call", lambda repo, pr: None)
    monkeypatch.setattr(ssm, "disarm_call", lambda repo, pr: None)
    monkeypatch.setattr(ssm, "_unbound_ledger_path", lambda: tmp_path / ssm.UNBOUND_LEDGER_NAME)
    return ssm.enqueue_one(REPO, "7", A)


def _async(status: str, head: str = A) -> dict[str, Any]:
    return {"transport": "merge-async", "status": status, "uuid": "u-1", "expected_head_sha": head}


def test_an_enqueued_request_at_the_granted_head_is_queued(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    unknown = {"queued": None, "head": A, "entry_head": None, "merged": False, "armed": False}
    record = _enqueue_one_with(monkeypatch, tmp_path, _async("enqueued"), unknown)
    assert record["status"] == "QUEUED" and "merge-async" in record["membership"]


def test_a_request_bound_to_another_head_is_never_accepted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    queued = {"queued": True, "head": A, "entry_head": None, "merged": False, "armed": False}
    record = _enqueue_one_with(monkeypatch, tmp_path, _async("enqueued", head=B), queued)
    assert record["status"] == "UNBOUND_QUEUE_ENTRY"


def test_an_unresolved_request_is_unbound_and_stops_the_repository(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    unknown = {"queued": None, "head": A, "entry_head": None, "merged": False, "armed": False}
    record = _enqueue_one_with(monkeypatch, tmp_path, _async("pending"), unknown)
    assert record["status"] == "UNBOUND_QUEUE_ENTRY" and "still pending" in record["reason"]
    assert (tmp_path / ssm.UNBOUND_LEDGER_NAME).exists()


def test_an_enqueued_request_whose_head_moved_is_withdrawn(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    moved = {"queued": False, "head": B, "entry_head": None, "merged": False, "armed": False}
    record = _enqueue_one_with(monkeypatch, tmp_path, _async("enqueued"), moved)
    assert record["status"] == "MERGE_PENDING" and record.get("withdrawn") is True


def test_enqueuing_a_parent_never_enqueues_an_unauthorized_stack_member(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#8 is stacked on #7 and has no grant at its head: only #7 is ever enqueued."""
    fake = FakeGitHub(
        {
            "7": _green(A, script=[{"queued": False, "merged": True}]),
            "8": {"head": B, "granted": None, "board": "merge", "base_pr": "7"},
        }
    )
    fake.install(monkeypatch, tmp_path)
    results = _run(fake, [("7", A), ("8", B)])
    assert ("enqueue", "8") not in fake.calls
    assert ("enqueue", "7") in fake.calls
    assert any(r.get("pr") == 8 and r["status"] != "QUEUED" for r in results)


# -- CIR-L11 audit F1: inline interpreter programs are read too ----------------------------

_MA_ROUTE = f"repos/{REPO}/pulls/7/merge-async"
_AM_ROUTE = f"repos/{REPO}/pulls/7/ccr/auto_merge"


@pytest.fixture()
def gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import merge_gate  # noqa: PLC0415

    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    empty = tmp_path / "merge-queue.json"
    empty.write_text(json.dumps({"queues": []}), encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(empty))
    return merge_gate


_EVENT = {"session_id": "not-a-child"}


@pytest.mark.parametrize("mode", ["disabled", "strict"])
@pytest.mark.parametrize(
    "command",
    [
        "node -e \"require('child_process').execFileSync('gh', "
        f"['api', '-X', 'PUT', '{_MA_ROUTE}'])\"",
        f'perl -e \'system("gh", "api", "--method", "PUT", "{_MA_ROUTE}")\'',
        f"bash <<'SH'\ngh api --method PUT {_MA_ROUTE} -f merge_action=merge_queue\nSH",
        "python3 -c \"import subprocess; subprocess.run(['gh', 'api', "
        f"'{_MA_ROUTE}', '-f', 'sha=x'])\"",
        f"python3 -c \"import requests; requests.put('https://api.github.com/{_MA_ROUTE}')\"",
    ],
)
def test_other_inline_merge_async_writes_are_denied(
    gate, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    assert gate.evaluate("Bash", {"command": command}, event=_EVENT) == gate.MERGE_ASYNC_DENY_REASON


@pytest.mark.parametrize("mode", ["disabled", "strict"])
@pytest.mark.parametrize(
    "command",
    [
        "python3 -c \"import subprocess; subprocess.run(['gh', 'api', '-X', 'PUT', "
        f"'{_AM_ROUTE}'])\"",
        f"python3 - <<'PY'\nimport subprocess\nsubprocess.run(['gh', 'api', '--method', 'PUT', "
        f"'{_AM_ROUTE}'])\nPY",
    ],
)
def test_an_inline_auto_merge_enqueue_is_denied(
    gate, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    """Fix-first: the pre-existing ccr/auto_merge denial had the same inline gap."""
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    reason = gate.evaluate("Bash", {"command": command}, event=_EVENT)
    assert reason == gate.AUTO_MERGE_DENY_REASON, (command, reason)


def test_an_inline_auto_merge_onto_a_queue_base_is_denied_under_breakglass(
    gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed = tmp_path / "queues.json"
    listed.write_text(json.dumps({"queues": [{"repo": REPO, "base": "main"}]}), encoding="utf-8")
    monkeypatch.setenv("L9_MERGE_QUEUE_FILE", str(listed))
    monkeypatch.setenv("L9_MERGE_AUTHORIZED", "human breakglass")
    command = (
        f"python3 -c \"import subprocess; subprocess.run(['gh','api','-X','PUT','{_AM_ROUTE}'])\""
    )
    reason = gate.evaluate("Bash", {"command": command}, event=_EVENT)
    assert reason is not None and reason.startswith("MERGE_QUEUE_ROUTE_DENIED"), reason


@pytest.mark.parametrize("mode", ["disabled", "strict"])
@pytest.mark.parametrize(
    "command",
    [
        f"python3 -c \"import subprocess; subprocess.run(['gh', 'api', '{_MA_ROUTE}/0b3c'])\"",
        f"python3 - <<'PY'\nimport subprocess\nsubprocess.run(['gh', 'api', '-X', 'GET', "
        f"'{_MA_ROUTE}/0b3c'])\nPY",
        f"python3 -c \"print('{_AM_ROUTE}')\"",
    ],
)
def test_an_inline_program_that_only_reads_stays_allowed(
    gate, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    reason = gate.evaluate("Bash", {"command": command}, event=_EVENT)
    assert reason not in (gate.MERGE_ASYNC_DENY_REASON, gate.AUTO_MERGE_DENY_REASON), reason


def test_graphql_variables_take_their_type_from_the_caller(monkeypatch) -> None:
    """An Int! goes typed (-F); a numeric-looking String! (repo "123") stays -f."""
    import stack_safe_merge as ssm  # noqa: PLC0415

    seen: list[list[str]] = []

    class Proc:
        returncode = 0
        stdout = '{"data": {}}'
        stderr = ""

    def fake_run(argv, **_kw):
        seen.append(argv)
        return Proc()

    monkeypatch.setattr(ssm.subprocess, "run", fake_run)
    ssm._gh_graphql("query", o="example", n="123", p=7)
    argv = seen[0]
    pairs = {argv[i + 1]: argv[i] for i in range(5, len(argv), 2)}
    assert pairs == {"o=example": "-f", "n=123": "-f", "p=7": "-F"}
