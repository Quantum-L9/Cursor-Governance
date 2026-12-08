"""queue_train (stack_safe_merge --train): drive PRs through the merge queue to the end.

Witness: the 2026-12-07 Cursor-Governance queue run needed a person for every eject, every
regenerated-manifest collision and every re-enqueue. The train does that loop with the
existing tools and stops, with a reason, where a person is really needed.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import merge_gate  # noqa: E402
import queue_train as qt  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"


class World:
    """A scripted GitHub: per-PR board answers, heads, and what the queue does."""

    def __init__(self) -> None:
        self.boards: dict[str, list[dict[str, Any]]] = {}
        self.heads: dict[str, str] = {}
        self.merged: set[str] = set()
        self.queue_script: dict[str, list[dict[str, Any] | None]] = {}
        self.causes: dict[str, dict[str, Any]] = {}
        self.tips: dict[str, dict[str, Any] | None] = {}
        self.refresh_result: dict[str, dict[str, Any]] = {}
        self.calls: list[str] = []
        self.stalled: set[str] = set()

    def board(self, repo: str, pr: str) -> dict[str, Any]:
        script = self.boards[pr]
        return dict(script.pop(0) if len(script) > 1 else script[0])

    def enqueue(self, repo: str, pr: str, head: str) -> dict[str, Any]:
        self.calls.append(f"enqueue {pr}@{head}")
        return {"status": "QUEUED"}

    def watch(self, repo: str, pr: str, head: str) -> dict[str, Any] | None:
        script = self.queue_script.get(pr) or [None]
        outcome = script.pop(0) if len(script) > 1 else script[0]
        if outcome and outcome.get("status") == "MERGED":
            self.merged.add(pr)
        return outcome

    def refresh(self, repo: str, pr: str) -> dict[str, Any]:
        self.calls.append(f"refresh {pr}")
        result = self.refresh_result.get(pr, {"status": "REFRESHED", "reason": "ok"})
        if result.get("status") == "REFRESHED":
            self.heads[pr] = self.heads[pr] + "'"
        return result

    def tools(self) -> qt.Tools:
        return qt.Tools(
            board=self.board,
            live_head=lambda repo, pr: self.heads[pr],
            merged=lambda repo, pr: pr in self.merged,
            precondition=lambda repo, pr, head: None,
            admit=lambda repo, pr, head: None,
            base_of=lambda repo, pr: "main",
            tip_refusal=lambda repo, pr, head, base, ahead: self.tips.get(pr),
            enqueue=self.enqueue,
            watch=self.watch,
            eject_cause=lambda repo, pr, head: dict(self.causes.get(pr, {})),
            refresh=self.refresh,
            stalled=lambda repo, pr, verdict: pr in self.stalled,
            catch_up=self.catch_up,
        )

    def catch_up(self, repo: str, pr: str) -> dict[str, Any]:
        self.calls.append(f"catch-up {pr}")
        self.heads[pr] = self.heads[pr] + "+"
        return {"status": "REFRESHED", "reason": "merged main"}


MERGE = {"board": "merge"}
WAIT = {"board": "wait"}
GEN_FIX = {"board": "fix", "generated_only_conflict": True, "reason": "generated"}
MERGED = {"status": "MERGED"}
EJECTED = {"status": "EJECTED"}


def _run(world: World, prs: list[str], *, attempts: int = 3, rounds: int = 20) -> qt.Train:
    train = qt.Train(REPO, prs, world.tools(), max_attempts=attempts)
    ticks = iter(range(rounds + 1))
    qt.run(train, timeout=rounds, poll=0, sleep=lambda _: None, clock=lambda: next(ticks))
    return train


def _states(train: qt.Train) -> dict[str, str]:
    return {pr: lane.state for pr, lane in train.lanes.items()}


def test_a_ready_pr_is_enqueued_and_merged() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [MERGE], "h1"
    world.queue_script["1"] = [None, MERGED]
    train = _run(world, ["1"])
    assert _states(train) == {"1": qt.MERGED}
    assert world.calls == ["enqueue 1@h1"]


def test_a_generated_only_conflict_is_refreshed_then_enqueued_at_the_new_head() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [GEN_FIX, WAIT, MERGE], "h1"
    world.queue_script["1"] = [MERGED]
    train = _run(world, ["1"])
    assert _states(train) == {"1": qt.MERGED}
    assert world.calls == ["refresh 1", "enqueue 1@h1'"]


def test_a_held_pr_waits_for_its_blocker_then_is_refreshed() -> None:
    """The 2026-12-07 case: #1573 behind #1585 on the same regenerated manifest."""
    world = World()
    world.boards["1585"], world.heads["1585"] = [MERGE], "a"
    world.boards["1573"], world.heads["1573"] = [MERGE, GEN_FIX, WAIT, MERGE], "b"
    world.tips["1573"] = {
        "held": True,
        "reason": "held",
        "queue_conflict": {"blocking_prs": ["1585"]},
    }
    world.queue_script["1585"] = [None, None, MERGED]
    world.queue_script["1573"] = [MERGED]
    train = qt.Train(REPO, ["1585", "1573"], world.tools(), max_attempts=3)
    train.round()  # 1585 enqueued, 1573 held behind it
    assert train.lanes["1573"].held_by == ["1585"]
    world.tips["1573"] = None
    ticks = iter(range(30))
    qt.run(train, timeout=25, poll=0, sleep=lambda _: None, clock=lambda: next(ticks))
    assert _states(train) == {"1585": qt.MERGED, "1573": qt.MERGED}
    assert world.calls == ["enqueue 1585@a", "refresh 1573", "enqueue 1573@b'"]
    assert world.calls.index("refresh 1573") > world.calls.index("enqueue 1585@a")


def test_an_eject_with_no_visible_cause_is_enqueued_again() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [MERGE], "h"
    world.queue_script["1"] = [EJECTED, MERGED]
    world.causes["1"] = {"eject_cause": "no_visible_cause", "eject_detail": "rebuilt"}
    train = _run(world, ["1"])
    assert _states(train) == {"1": qt.MERGED}
    assert world.calls == ["enqueue 1@h", "enqueue 1@h"]


def test_a_red_merge_group_check_stops_the_pr() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [MERGE], "h"
    world.queue_script["1"] = [EJECTED]
    world.causes["1"] = {"eject_cause": "check_failed", "eject_detail": "Test Suite failed"}
    train = _run(world, ["1"])
    assert _states(train) == {"1": qt.STOPPED}
    assert "Test Suite failed" in train.lanes["1"].log[-1]


def test_attempts_are_bounded() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [MERGE], "h"
    world.queue_script["1"] = [EJECTED]
    world.causes["1"] = {"eject_cause": "no_visible_cause", "eject_detail": "rebuilt"}
    train = _run(world, ["1"], attempts=2)
    assert _states(train) == {"1": qt.STOPPED}
    assert world.calls.count("enqueue 1@h") == 2


def test_a_real_conflict_stops_without_touching_the_branch() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [{"board": "fix", "reason": "code.py"}], "h"
    train = _run(world, ["1"])
    assert _states(train) == {"1": qt.STOPPED} and world.calls == []


def test_a_refused_refresh_stops_the_pr() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [GEN_FIX], "h"
    world.refresh_result["1"] = {"status": "REFUSED", "reason": "in the merge queue"}
    train = _run(world, ["1"])
    assert _states(train) == {"1": qt.STOPPED}
    assert "in the merge queue" in train.lanes["1"].log[-1]


def test_one_stopped_pr_does_not_stop_the_rest_and_exit_is_3() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [{"board": "leftover", "reason": "declared"}], "h"
    world.boards["2"], world.heads["2"] = [MERGE], "g"
    world.queue_script["2"] = [MERGED]
    train = qt.Train(REPO, ["1", "2"], world.tools(), max_attempts=3)
    ticks = iter(range(30))
    code = qt.run(train, timeout=20, poll=0, sleep=lambda _: None, clock=lambda: next(ticks))
    assert _states(train) == {"1": qt.STOPPED, "2": qt.MERGED} and code == 3


def test_timeout_reports_what_is_left() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [WAIT], "h"
    train = _run(world, ["1"], rounds=3)
    assert _states(train) == {"1": qt.WAITING}
    assert "timed out" in train.lanes["1"].log[-1]


def test_a_stalled_required_check_gets_one_catch_up_then_the_pr_merges() -> None:
    """#1557: the org-required workflow never started on its head; it read 'wait' for hours."""
    world = World()
    world.boards["1557"], world.heads["1557"] = [WAIT, WAIT, WAIT, MERGE], "h"
    world.stalled.add("1557")
    world.queue_script["1557"] = [MERGED]
    train = _run(world, ["1557"])
    assert _states(train) == {"1557": qt.MERGED}
    assert world.calls == ["catch-up 1557", "enqueue 1557@h+"], "exactly one catch-up"


def test_a_pending_check_that_did_start_is_just_waited_for() -> None:
    world = World()
    world.boards["1"], world.heads["1"] = [WAIT, MERGE], "h"
    world.queue_script["1"] = [MERGED]
    _run(world, ["1"])
    assert world.calls == ["enqueue 1@h"]


# --- merge_gate judges --train like --queue ---------------------------------------------


def _argv(*prs: str) -> list[str]:
    return ["python", "stack_safe_merge.py", "--repo", REPO, "--train", *prs]


def test_gate_allows_train_while_merge_authority_is_disabled(monkeypatch) -> None:
    monkeypatch.setattr(merge_gate.merge_authority_switch, "disabled", lambda *a, **k: True)
    assert merge_gate._stack_safe_run_reason(_argv("1", "2")) is None


def test_gate_refuses_train_under_strict_unless_every_pr_is_routine(monkeypatch) -> None:
    monkeypatch.setattr(merge_gate.merge_authority_switch, "disabled", lambda *a, **k: False)
    monkeypatch.setattr(
        merge_gate.merge_authority_switch, "routine", lambda repo, pr, *a, **k: pr == "1"
    )
    reason = merge_gate._stack_safe_run_reason(_argv("1", "2"))
    assert reason is not None and "#2" in reason and "#1" not in reason.split("not routine")[1]
    assert merge_gate._stack_safe_run_reason(_argv("1")) is None


def test_gate_reads_train_items_up_to_the_next_flag() -> None:
    assert merge_gate._train_items(_argv("1", "2") + ["--max-attempts", "4"]) == ["1", "2"]
    assert merge_gate._train_items(["stack_safe_merge.py", "--queue", "1@a"]) == []


@pytest.mark.parametrize("bad", ["abc", "1@deadbeef"])
def test_cli_rejects_non_numeric_train_items(bad: str) -> None:
    import stack_safe_merge as ssm

    with pytest.raises(SystemExit):
        ssm.main(["--repo", REPO, "--train", bad])
