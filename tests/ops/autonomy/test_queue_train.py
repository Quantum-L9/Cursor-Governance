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


# --- --batch: a base without a merge queue ------------------------------------------------


def _sha(n: int) -> str:
    return f"{n:040x}"


class Plain:
    """A repository whose base has no queue. Anything that is not a merge is a read."""

    def __init__(self, *prs: int, stacked: dict[int, int] | None = None) -> None:
        self.stacked = stacked or {}
        self.pulls: dict[str, dict[str, Any]] = {}
        for n in prs:
            base = f"feat/{self.stacked[n]}" if n in self.stacked else "main"
            self.pulls[str(n)] = {
                "state": "open",
                "merged": False,
                "head": {"ref": f"feat/{n}", "sha": _sha(n)},
                "base": {"ref": base},
            }
        self.boards: dict[str, list[dict[str, Any]]] = {}
        self.queue_bases: set[str] = set()
        self.compare_answers: dict[tuple[str, str], str] = {}
        self.conflicts: dict[str, str] = {}
        self.releases: dict[str, bool] = {}
        self.outcomes: dict[str, tuple[int, dict[str, Any]]] = {}
        self.merges: list[str] = []
        self.probed: list[tuple[str, list[str]]] = []

    def _is_above(self, child: int, parent: int) -> bool:
        while child in self.stacked:
            child = self.stacked[child]
            if child == parent:
                return True
        return False

    def compare(self, repo: str, first: str, second: str) -> str:
        if (first, second) in self.compare_answers:
            return self.compare_answers[(first, second)]
        a, b = int(first, 16), int(second, 16)
        return "ahead" if self._is_above(b, a) else "behind" if self._is_above(a, b) else "diverged"

    def board(self, repo: str, pr: str) -> dict[str, Any]:
        live = self.pulls[pr]["head"]["sha"]
        script = self.boards.get(pr) or [{"board": "merge"}]
        verdict = script.pop(0) if len(script) > 1 else script[0]
        return {"head_sha": live, **verdict}

    def conflict(self, repo, pr, head, base, ahead) -> dict[str, Any] | None:
        self.probed.append((pr, [n for n, _ in ahead]))
        return {"reason": self.conflicts[pr]} if pr in self.conflicts else None

    def release(self, repo: str, head: str, base: str) -> tuple[bool, str]:
        pr = str(int(head, 16))
        if pr in self.releases and self.releases[pr] is None:
            raise RuntimeError("release plan failed (exit 2)")
        return bool(self.releases.get(pr)), "untagged version bump to v2"

    def merge(self, repo: str, pr: str, head: str) -> tuple[int, dict[str, Any]]:
        self.merges.append(pr)
        if pr in self.outcomes:
            return self.outcomes[pr]
        self.pulls[pr]["merged"] = True
        return 0, {"status": "MERGED", "merge_commit_sha": _sha(int(pr) + 1000)}

    def has_queue(self, repo: str, base: str) -> bool:
        return base in self.queue_bases

    def tools(self) -> qt.BatchTools:
        return qt.BatchTools(
            pull=lambda repo, pr: self.pulls[pr],
            has_queue=self.has_queue,
            compare=self.compare,
            conflict=self.conflict,
            board=self.board,
            release=self.release,
            merge=self.merge,
            landed=lambda repo, head, sha: {
                "checks_passed": ["Governance"],
                "base_has_the_checked_tree": True,
            },
            tests=lambda repo, sha: {"status": "not_proven", "reason": "no nightly run yet"},
        )

    def run(self, *prs: int, timeout: float = 5) -> tuple[int, dict[str, Any], dict[str, str]]:
        batch = qt.Batch(REPO, [(str(n), _sha(n)) for n in prs], self.tools())
        ticks = iter(range(100000))
        code = qt.run_batch(
            batch, timeout=timeout, poll=0, sleep=lambda _: None, clock=lambda: next(ticks)
        )
        report = batch.report()
        return code, report, {str(x["pr"]): x["state"] for x in report["lanes"]}


def _why(report: dict[str, Any], pr: int) -> str:
    return next(x["log"][-1] for x in report["lanes"] if x["pr"] == pr)


def test_a_stack_merges_in_order_and_the_report_names_its_evidence() -> None:
    world = Plain(1, 2, 3, stacked={2: 1, 3: 2})
    code, report, states = world.run(1, 2, 3)
    assert code == 0 and set(states.values()) == {"MERGED"}
    assert world.merges == ["1", "2", "3"]
    assert world.probed == [("1", []), ("2", ["1"]), ("3", ["1", "2"])]
    first = report["lanes"][0]
    assert first["merge_commit_sha"] == _sha(1001)
    assert first["checks_passed"] == ["Governance"]
    # Never "tested": the nightly receipt says so or it does not.
    assert report["tests"]["main"]["status"] == "not_proven"
    assert report["tests"]["main"]["sha"] == _sha(1003)


def test_the_batch_has_no_way_to_change_a_branch_run_a_test_or_start_ci() -> None:
    names = set(qt.BatchTools.__dataclass_fields__)
    assert names == {
        "pull",
        "has_queue",
        "compare",
        "conflict",
        "board",
        "release",
        "merge",
        "landed",
        "tests",
    }
    source = Path(qt.__file__).read_text(encoding="utf-8").split("# --- --batch", 1)[1]
    code = source.split("BATCH_POLL_SECONDS", 1)[1]
    for word in ("update-branch", "pytest", "dispatches", "rerun", "--admin", "push"):
        assert word not in code, word


def test_a_red_parent_leaves_out_its_children_and_nothing_else() -> None:
    world = Plain(1, 2, 3, 4, stacked={2: 1, 3: 2})
    world.boards["1"] = [{"board": "fix", "reason": "check red: lint"}]
    code, report, states = world.run(1, 2, 3, 4)
    assert code == 3
    assert states == {"1": "LEFT_OUT", "2": "LEFT_OUT", "3": "LEFT_OUT", "4": "MERGED"}
    assert "check red: lint" in _why(report, 1)
    assert "stacked on #1" in _why(report, 2)
    assert world.merges == ["4"]


def test_a_hidden_stack_is_a_stack() -> None:
    """#2 targets main but its head carries #1: merging it would land #1 unseen."""
    world = Plain(1, 2)
    world.compare_answers[(_sha(1), _sha(2))] = "ahead"
    world.boards["1"] = [{"board": "fix", "reason": "red"}]
    _, report, states = world.run(1, 2)
    assert states == {"1": "LEFT_OUT", "2": "LEFT_OUT"} and world.merges == []


@pytest.mark.parametrize("answer", ["identical", "unknown"])
def test_an_undecidable_relation_leaves_out_the_later_one(answer: str) -> None:
    world = Plain(1, 2)
    world.compare_answers[(_sha(1), _sha(2))] = answer
    _, report, states = world.run(1, 2)
    assert states == {"1": "MERGED", "2": "LEFT_OUT"}
    assert answer in _why(report, 2)


def test_a_child_listed_before_its_parent_is_refused_before_anything_merges() -> None:
    world = Plain(1, 2, stacked={2: 1})
    with pytest.raises(qt.BatchRefused, match="list #1 before #2"):
        world.run(2, 1)
    assert world.merges == []


def test_a_queue_base_is_refused_and_the_message_names_train() -> None:
    world = Plain(1, 2)
    world.queue_bases.add("main")
    with pytest.raises(qt.BatchRefused, match=r"use --train 1 2"):
        world.run(1, 2)
    assert world.merges == []


def test_unreadable_rules_refuse_the_batch() -> None:
    world = Plain(1)

    def unreadable(repo: str, base: str) -> bool:
        raise RuntimeError("HTTP 502")

    world.has_queue = unreadable  # type: ignore[method-assign]
    with pytest.raises(qt.BatchRefused, match="HTTP 502"):
        world.run(1)


def test_a_head_that_moved_is_never_merged() -> None:
    before = Plain(1, 2)
    before.pulls["1"]["head"]["sha"] = _sha(99)
    _, report, states = before.run(1, 2)
    assert states == {"1": "LEFT_OUT", "2": "MERGED"} and "head moved" in _why(report, 1)
    during = Plain(1)
    during.boards["1"] = [{"board": "merge", "head_sha": _sha(99)}]
    _, report, states = during.run(1)
    assert states == {"1": "LEFT_OUT"} and during.merges == []


def test_a_conflict_is_left_out_and_is_not_ahead_of_the_rest() -> None:
    world = Plain(1, 2, 3)
    world.conflicts["2"] = "held: would conflict (textual) with #1 on a.py"
    code, report, states = world.run(1, 2, 3)
    assert code == 3 and states == {"1": "MERGED", "2": "LEFT_OUT", "3": "MERGED"}
    assert world.probed[-1] == ("3", ["1"])


@pytest.mark.parametrize(("answer", "why"), [(True, "start a release"), (None, "is unknown")])
def test_a_merge_that_starts_a_release_is_left_to_the_operator(answer, why: str) -> None:
    world = Plain(1, 2)
    world.releases["1"] = answer
    _, report, states = world.run(1, 2)
    assert states == {"1": "LEFT_OUT", "2": "MERGED"}
    assert why in _why(report, 1) and world.merges == ["2"]


@pytest.mark.parametrize(
    "outcome",
    [
        (3, {"status": "MERGE_PENDING", "reason": "no human grant covers this head"}),
        (4, {"reason": "UNVERIFIED: GitHub does not show it merged"}),
        (0, {"status": "QUEUED"}),
    ],
)
def test_what_run_refuses_is_not_merged(outcome: tuple[int, dict[str, Any]]) -> None:
    """Strict mode's missing grant arrives here: --run refuses it, the batch reports it."""
    world = Plain(1, 2, stacked={2: 1})
    world.outcomes["1"] = outcome
    code, _, states = world.run(1, 2)
    assert code == 3 and states == {"1": "LEFT_OUT", "2": "LEFT_OUT"}
    assert world.merges == ["1"]


def test_running_checks_are_waited_for_and_the_others_go_ahead() -> None:
    world = Plain(1, 2)
    world.boards["1"] = [
        {"board": "wait", "reason": "checks not listed yet"},
        {"board": "wait", "reason": "checks not listed yet"},
        {"board": "merge"},
    ]
    code, report, _ = world.run(1, 2)
    assert code == 0 and world.merges == ["2", "1"]
    # One line per reason, not one per poll.
    assert sum("not listed" in line for line in report["lanes"][0]["log"]) == 1


def test_a_wait_that_never_ends_is_bounded_and_says_why() -> None:
    world = Plain(1)
    world.boards["1"] = [{"board": "wait", "reason": "checks not listed yet"}]
    code, report, states = world.run(1, timeout=20)
    assert code == 3 and states == {"1": "LEFT_OUT"}
    assert "timed out" in _why(report, 1) and "not listed" in _why(report, 1)


def test_an_already_merged_parent_does_not_stop_its_child() -> None:
    world = Plain(1, 2, stacked={2: 1})
    world.pulls["1"].update(state="closed", merged=True)
    code, _, states = world.run(1, 2)
    assert code == 0 and world.merges == ["2"]


def test_the_last_document_of_run_is_the_outcome() -> None:
    text = 'RETARGETED x\n{"status": "NOTE"}\n{\n "status": "MERGED",\n "a": {"b": 1}\n}\n'
    assert qt._last_document(text) == {"status": "MERGED", "a": {"b": 1}}
    assert qt._last_document("no json {here") is None


def test_gate_requires_a_grant_for_every_batch_head_under_strict(monkeypatch) -> None:
    argv = ["stack_safe_merge.py", "--repo", REPO, "--batch", f"1@{_sha(1)}", f"2@{_sha(2)}"]
    monkeypatch.setattr(merge_gate.merge_authority_switch, "routine", lambda repo, pr: False)
    monkeypatch.setattr(merge_gate, "_github_authorizes", lambda *_a: False)
    monkeypatch.setattr(merge_gate, "_missing_detail", lambda *_a: "no grant")
    monkeypatch.setattr(merge_gate, "_file_authorizes", lambda repo, pr, sha: pr == "1")
    refusal = merge_gate._stack_safe_run_reason(argv)
    assert refusal is not None and f"#2@{_sha(2)}" in refusal
    monkeypatch.setattr(merge_gate, "_file_authorizes", lambda repo, pr, sha: True)
    assert merge_gate._stack_safe_run_reason(argv) is None


@pytest.mark.parametrize("flag", ["--batch", "--queue"])
def test_gate_reads_pinned_items_in_both_spellings(flag: str) -> None:
    read = merge_gate._batch_items if flag == "--batch" else merge_gate._queue_items
    expected = [("1", _sha(1))]
    assert read(["x", flag, f"1@{_sha(1)}", "--keep-branch"]) == expected
    assert read(["x", f"{flag}=1@{_sha(1)}"]) == expected
    assert read(["x", "--run"]) == []


def test_cli_batch_needs_exact_heads(capsys) -> None:
    import stack_safe_merge as ssm

    assert ssm.main(["--repo", REPO, "--batch", "1@abc"]) == 2
    assert "40-hex head sha" in capsys.readouterr().err


def test_cli_train_without_any_queue_names_batch(monkeypatch, capsys) -> None:
    import stack_safe_merge as ssm

    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    assert ssm.main(["--repo", REPO, "--train", "1", "2"]) == 3
    assert "use --batch" in capsys.readouterr().err


def test_cli_batch_is_refused_in_the_excluded_repository(monkeypatch, capsys) -> None:
    import stack_safe_merge as ssm

    code = ssm.main(["--repo", "Quantum-L9/.github", "--batch", f"1@{_sha(1)}"])
    assert code == ssm.EXCLUDED_REPOSITORY_EXIT
    assert "REFUSED" in capsys.readouterr().err
