"""SSM-FRICTION: the six operator-friction fixes in stack_safe_merge.py (2026-12-18 campaign).

1. ``--json`` without ``--head-sha`` names no human step while enforcement is disabled.
2. ``--json`` reports the base's merge queue and the command that will actually run.
3. ``--queue`` prints per-PR state changes and heartbeats; report-mode precondition is one line.
4. An earlier removal from the queue is reported, and blocks when it would repeat.
5. A merged stack parent's children are retargeted onto its base.
6. A hidden stack is flagged, and a container listed before what it contains is refused.

Every GitHub read is faked; the conftest offline switch is unset here so the reads run.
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

import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
A = "a" * 40
B = "b" * 40


@pytest.fixture(autouse=True)
def _extras_online(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ssm.EXTRAS_OFFLINE_ENV, raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)


# --- 1. authorization text -------------------------------------------------------------------


def _auth_env(monkeypatch: pytest.MonkeyPatch, *, disabled: bool, tmp_path: Path) -> None:
    monkeypatch.setattr(ssm.merge_authority_switch, "disabled", lambda path=None: disabled)
    monkeypatch.setattr(ssm.merge_authority_switch, "routine", lambda repo, pr: False)
    monkeypatch.setattr(ssm, "live_head_sha", lambda repo, pr: A)
    monkeypatch.setattr(ssm, "_account_grant_path", lambda: tmp_path / "grants.json")
    monkeypatch.setattr(
        ssm, "_github_authorization", lambda repo, pr, sha: {"authorized": False, "reason": "none"}
    )


def test_disabled_switch_without_head_names_no_human_step(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _auth_env(monkeypatch, disabled=True, tmp_path=tmp_path)
    record = ssm.authorization_status(REPO, "7", "")
    assert record["status"] == ssm.UNBOUND_STATUS
    assert record["channel"] == "enforcement_disabled"
    assert record["head_sha"] == A
    assert "grant_command" not in record
    assert "missing_prerequisite" not in record
    assert record["reason"].startswith(
        "enforcement disabled: --run/--queue authorize the live head; pass --head-sha to bind"
    )


def test_disabled_switch_with_head_still_authorizes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _auth_env(monkeypatch, disabled=True, tmp_path=tmp_path)
    assert ssm.authorization_status(REPO, "7", A)["status"] == "AUTHORIZED"


def test_strict_switch_without_head_keeps_the_human_prerequisite(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _auth_env(monkeypatch, disabled=False, tmp_path=tmp_path)
    record = ssm.authorization_status(REPO, "7", "")
    assert record["status"] == "MERGE_PENDING"
    assert record["grant_command"] == f"authorize merge {REPO}#7@{A}"
    assert "missing_prerequisite" in record


# --- 2 / 6. --json view ----------------------------------------------------------------------


def _selection(**extra: Any) -> dict[str, Any]:
    return {
        "method": "squash",
        "argv": ["gh", "pr", "merge", "7", "--squash"],
        "rest_argv": ["gh", "api", "-X", "PUT", f"repos/{REPO}/pulls/7/merge"],
        "authorization": {"head_sha": A},
        "containers": [],
        **extra,
    }


def test_json_view_on_a_queue_base_shows_the_enqueue_that_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(
        ssm,
        "queue_rule",
        lambda repo, base, pr="": {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}},
    )
    view = ssm.json_queue_view(REPO, "7", _selection())
    assert view["merge_queue"] == {
        "queued_base": True,
        "base": "main",
        "queue_method": "MERGE",
        "effective_method": "merge",
    }
    assert view["effective_method"] == "merge"
    assert view["argv"][-2:] == ["--queue", f"7@{A}"]
    assert view["direct_argv"] == ["gh", "pr", "merge", "7", "--squash"]
    assert "not used: base is queue-protected" in view["direct_note"]
    assert "applies only to a direct merge" in view["note"]


def test_json_view_without_a_queue_changes_no_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    view = ssm.json_queue_view(REPO, "7", _selection())
    assert view == {"merge_queue": {"queued_base": False, "base": "main"}}


def test_json_view_with_an_unreadable_rule_guesses_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")

    def _boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("rules unreadable")

    monkeypatch.setattr(ssm, "queue_rule", _boom)
    view = ssm.json_queue_view(REPO, "7", _selection())
    assert view == {"merge_queue": {"queued_base": None, "error": "rules unreadable"}}


def test_json_view_flags_a_hidden_stack(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    monkeypatch.setattr(ssm, "open_pulls", lambda repo: [{"number": 9, "base": {"ref": "main"}}])
    view = ssm.json_queue_view(REPO, "7", _selection(containers=[9], method="merge"))
    assert view["hidden_stack"] is True


# --- 3-6. the queue run ----------------------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _queue_env(
    monkeypatch: pytest.MonkeyPatch,
    *,
    merge_after: int = 2,
    prior: dict[str, Any] | None = None,
    groups: list[dict[str, Any] | None] | None = None,
) -> list[str]:
    enqueued: list[str] = []
    polls: dict[str, int] = {}
    monkeypatch.setattr(ssm, "unbound_blockers", lambda repo, path=None: [])
    monkeypatch.setattr(ssm, "admit_for_queue", lambda repo, pr, head, **k: None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_tip_refusal", lambda *a, **k: None)
    monkeypatch.setattr(ssm, "containment_order_refusal", lambda repo, items: None)
    monkeypatch.setattr(ssm, "containers_outside", lambda repo, items: None)
    monkeypatch.setattr(ssm, "prior_eject", lambda repo, pr, head: prior)
    monkeypatch.setattr(ssm, "retarget_children", lambda repo, pr: [])

    def _enqueue(repo: str, pr: str, head: str) -> dict[str, Any]:
        enqueued.append(pr)
        return {"status": "QUEUED", "repo": repo, "pr": int(pr), "granted_head": head}

    def _watch(repo: str, pr: str, head: str) -> dict[str, Any] | None:
        polls[pr] = polls.get(pr, 0) + 1
        if polls[pr] <= merge_after:
            return None
        return {
            "status": "MERGED",
            "repo": repo,
            "pr": int(pr),
            "granted_head": head,
            "merge_commit_sha": "e" * 40,
        }

    sequence = list(groups or [{"group": None, "group_sha": None}])

    def _group(repo: str, base: str, pr: str) -> dict[str, Any] | None:
        return sequence.pop(0) if len(sequence) > 1 else sequence[0]

    monkeypatch.setattr(ssm, "enqueue_one", _enqueue)
    monkeypatch.setattr(ssm, "watch_step", _watch)
    monkeypatch.setattr(ssm, "group_progress", _group)
    monkeypatch.setattr(
        ssm, "group_checks_summary", lambda repo, sha: "2 pending, 0 failed, 3 passed"
    )
    return enqueued


def test_queue_run_prints_state_changes_and_heartbeats(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(ssm.QUEUE_HEARTBEAT_ENV, "30")
    _queue_env(
        monkeypatch,
        merge_after=3,
        groups=[{"group": None, "group_sha": None}, {"group": "pr-7-abc", "group_sha": B}],
    )
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("7", A)], poll=30, sleep=clock.sleep, clock=clock)
    assert outcomes[0]["status"] == "MERGED"
    err = capsys.readouterr().err
    assert f"QUEUE {REPO}#7: QUEUED at {A[:12]}" in err
    assert f"WATCH {REPO}#7: queued, no merge group yet" in err
    assert f"WATCH {REPO}#7: in merge group pr-7-abc" in err
    assert "group pr-7-abc: 2 pending, 0 failed, 3 passed" in err
    assert f"QUEUE {REPO}#7: MERGED as eeeeeeeeeeee" in err


def test_unreadable_progress_never_changes_the_outcome(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(ssm.QUEUE_HEARTBEAT_ENV, "30")
    _queue_env(monkeypatch, merge_after=2)

    def _boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("refs unreadable")

    monkeypatch.setattr(ssm, "group_progress", _boom)
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("7", A)], poll=30, sleep=clock.sleep, clock=clock)
    assert outcomes[0]["status"] == "MERGED"
    assert "progress unreadable" in capsys.readouterr().err


def test_earlier_check_failure_at_the_same_head_blocks_without_requeue(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prior = {
        "at": "2026-12-18T20:08:22Z",
        "actor": "github-merge-queue[bot]",
        "eject_cause": "check_failed",
        "eject_detail": "merge-group check failed: L9 Lint and Test",
        "blocks": True,
    }
    enqueued = _queue_env(monkeypatch, prior=prior)
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("7", A)], sleep=clock.sleep, clock=clock)
    assert enqueued == []
    assert outcomes[0]["status"] == "MERGE_PENDING"
    assert outcomes[0]["earlier_queue_removal"] == prior
    assert outcomes[0]["previous_eject"] == prior
    err = capsys.readouterr().err
    assert (
        "NOTE #7 was removed from the queue at 2026-12-18T20:08:22Z by github-merge-queue[bot]:"
        in err
    )


def test_earlier_check_failure_is_enqueued_with_requeue(monkeypatch: pytest.MonkeyPatch) -> None:
    prior = {"eject_cause": "check_failed", "eject_detail": "x", "blocks": True}
    enqueued = _queue_env(monkeypatch, prior=prior)
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("7", A)], sleep=clock.sleep, clock=clock, requeue=1)
    assert enqueued == ["7"]
    assert outcomes[0]["status"] == "MERGED"


def test_earlier_removal_without_visible_cause_is_noted_and_enqueued(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prior = {"eject_cause": "no_visible_cause", "eject_detail": "group rebuilt", "blocks": False}
    enqueued = _queue_env(monkeypatch, prior=prior)
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("7", A)], sleep=clock.sleep, clock=clock)
    assert enqueued == ["7"]
    assert outcomes[0]["status"] == "MERGED"
    err = capsys.readouterr().err
    assert "NOTE #7 was removed from the queue" in err
    assert "no_visible_cause: group rebuilt" in err


def _timeline(monkeypatch: pytest.MonkeyPatch, events: list[dict[str, Any]]) -> None:
    monkeypatch.setattr(ssm, "_gh_rest_json", lambda path: events)


def test_last_queue_removal_reads_the_latest_removal(monkeypatch: pytest.MonkeyPatch) -> None:
    _timeline(
        monkeypatch,
        [
            {"event": "added_to_merge_queue"},
            {
                "event": "removed_from_merge_queue",
                "created_at": "t1",
                "actor": {"login": "github-merge-queue[bot]"},
            },
            {"event": "added_to_merge_queue"},
        ],
    )
    assert ssm.last_queue_removal(REPO, "7") == {
        "at": "t1",
        "actor": "github-merge-queue[bot]",
        "head_pushed_since": False,
    }


def test_a_push_after_the_removal_supersedes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    _timeline(
        monkeypatch,
        [
            {"event": "removed_from_merge_queue", "created_at": "t1", "actor": {"login": "bot"}},
            {"event": "committed"},
        ],
    )
    called: list[str] = []
    monkeypatch.setattr(ssm, "eject_cause", lambda *a: called.append("cause") or {})
    prior = ssm.prior_eject(REPO, "7", A)
    assert prior is not None
    assert prior["eject_cause"] == "superseded"
    assert prior["blocks"] is False
    assert called == []


def test_no_removal_means_no_note(monkeypatch: pytest.MonkeyPatch) -> None:
    _timeline(monkeypatch, [{"event": "added_to_merge_queue"}])
    assert ssm.prior_eject(REPO, "7", A) is None


def test_merged_parent_children_are_retargeted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        ssm, "_pull", lambda repo, pr: {"head": {"ref": "feat/parent"}, "base": {"ref": "main"}}
    )
    monkeypatch.setattr(ssm, "_gh_rest_json", lambda path: [{"number": 9}])
    calls: list[list[str]] = []

    def _run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(ssm.subprocess, "run", _run)
    done = ssm.retarget_children(REPO, "7")
    assert done == [{"pr": 9, "from": "feat/parent", "to": "main", "rc": 0}]
    assert calls == [ssm.retarget_argv(REPO, "9", "main")]
    assert f"RETARGETED {REPO}#9: feat/parent -> main" in capsys.readouterr().err


def test_retarget_dry_run_prints_and_calls_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("L9_STACK_SAFE_MERGE_DRY_RUN", "1")
    monkeypatch.setattr(
        ssm, "_pull", lambda repo, pr: {"head": {"ref": "feat/parent"}, "base": {"ref": "main"}}
    )
    monkeypatch.setattr(ssm, "_gh_rest_json", lambda path: [{"number": 9}])
    monkeypatch.setattr(ssm.subprocess, "run", lambda *a, **k: pytest.fail("called"))
    done = ssm.retarget_children(REPO, "7")
    assert done[0]["dry_run"] is True
    assert "pulls/9" in capsys.readouterr().out


def test_failed_retarget_read_is_reported_not_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(repo: str, pr: str) -> None:
        raise RuntimeError("pull unreadable")

    monkeypatch.setattr(ssm, "_pull", _boom)
    assert ssm.retarget_children(REPO, "7") == [{"error": "pull unreadable"}]


def test_queue_run_records_retargeted_children(monkeypatch: pytest.MonkeyPatch) -> None:
    _queue_env(monkeypatch, merge_after=0)
    retargeted = [{"pr": 9, "from": "feat/parent", "to": "main", "rc": 0}]
    monkeypatch.setattr(ssm, "retarget_children", lambda repo, pr: retargeted)
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("7", A)], sleep=clock.sleep, clock=clock)
    assert outcomes[0]["children_retargeted"] == retargeted


def test_container_listed_before_its_contained_pr_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #8's head (B) contains #7's head (A): compare(A...B) is "ahead".
    monkeypatch.setattr(
        ssm,
        "compare_status",
        lambda repo, base, head: "ahead" if (base, head) == (A, B) else "diverged",
    )
    reason = ssm.containment_order_refusal(REPO, [("8", B), ("7", A)])
    assert reason is not None
    assert "enqueue #7 before #8" in reason
    assert ssm.containment_order_refusal(REPO, [("7", A), ("8", B)]) is None


def test_out_of_order_set_enqueues_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    enqueued = _queue_env(monkeypatch)
    monkeypatch.setattr(
        ssm, "containment_order_refusal", lambda repo, items: "#8 contains #7's head"
    )
    clock = Clock()
    outcomes = ssm.run_queue(REPO, [("8", B), ("7", A)], sleep=clock.sleep, clock=clock)
    assert enqueued == []
    assert {o["status"] for o in outcomes} == {"MERGE_PENDING"}


# --- 3b. report-mode precondition -----------------------------------------------------------


def test_report_mode_precondition_prints_one_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Finding:
        code = "VERDICT_MISSING"
        detail = "no verdict"

    class Result:
        met = False
        findings = [Finding()]

    monkeypatch.setattr(ssm.merge_policy, "mode_for", lambda repo: ("report", None))
    monkeypatch.setattr(ssm.merge_policy, "evaluate", lambda *a, **k: Result())
    monkeypatch.setattr(ssm.merge_authority_switch, "routine", lambda repo, pr: False)
    monkeypatch.setattr(ssm, "_verdict_client", lambda: None)
    monkeypatch.setattr(ssm, "_checks_client", lambda: None)
    monkeypatch.setattr(ssm.merge_policy, "GhMergeFacts", lambda: None)
    assert ssm.merge_precondition(REPO, "7", A) is None
    lines = [line for line in capsys.readouterr().err.splitlines() if line]
    assert lines == [
        "precondition report: would refuse (VERDICT_MISSING); report mode, merging"
        f" — {REPO}#7@{A}: VERDICT_MISSING: no verdict; merges as before"
    ]


def test_run_without_head_under_disabled_switch_is_unbound_and_never_merges(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    probe = tmp_path / "probe.json"
    probe.write_text(
        json.dumps(
            {
                f"{REPO}#7": {
                    "head": "feat/leaf",
                    "children": [],
                    "sha": A,
                    "base": "main",
                    "merge_queue": True,
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(probe))
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    monkeypatch.setenv(ssm.EXTRAS_OFFLINE_ENV, "1")
    monkeypatch.setattr(ssm, "live_head_sha", lambda repo, pr: A)
    ran: list[object] = []
    monkeypatch.setattr(ssm, "_execute", lambda *a, **k: ran.append(a) or 0)
    code = ssm.main(["--repo", REPO, "--pr", "7", "--run"])
    assert code == ssm.MERGE_PENDING_EXIT
    assert ran == []
    record = json.loads(capsys.readouterr().out)
    assert record["status"] == ssm.UNBOUND_STATUS
    assert "grant_command" not in record
    assert "missing_prerequisite" not in record


def test_containers_outside_prints_follow_note(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [9])
    ssm.containers_outside(REPO, [("7", A)])
    err = capsys.readouterr().err
    assert "NOTE #7 is contained in open PR(s) #9" in err
    assert "must follow" in err


def test_json_output_is_still_one_document(tmp_path: Path) -> None:
    """--json prints one JSON object on stdout with the queue view merged in (offline probe)."""
    probe = tmp_path / "probe.json"
    probe.write_text(
        json.dumps(
            {
                f"{REPO}#7": {
                    "head": "feat/leaf",
                    "children": [],
                    "sha": A,
                    "base": "main",
                    "merge_queue": True,
                }
            }
        ),
        encoding="utf-8",
    )
    import os  # noqa: PLC0415

    env = {**os.environ, "L9_STACK_PROBE_FILE": str(probe), ssm.EXTRAS_OFFLINE_ENV: "1"}
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "ops/autonomy/stack_safe_merge.py"),
            "--repo",
            REPO,
            "--pr",
            "7",
            "--json",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    record = json.loads(proc.stdout)
    assert record["merge_queue"]["queued_base"] is True
    assert record["argv"][-2] == "--queue"
