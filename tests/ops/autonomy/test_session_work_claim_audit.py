"""WORK-CLAIM audit: a lane keeps its newest step, and a silent State is asked once.

F2568-1: a session that comes back to a lane another session carried on since does not replace
that session's next step with its own older one.
F2568-2: after a prompt that State did not answer, the next prompt does not wait for State again.
F2568-3: a session that comes back does not reopen what the other session finished.
F2568-4: a prompt whose binding cannot be used is told so, also when the renewal is due.
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "ops" / "autonomy"), str(HERE.parent)]

import session_state  # noqa: E402
from test_session_work_claim import (  # noqa: E402, F401
    BRIEF,
    Clock,
    Sessions,
    clock,
    homes,
    pass_time,
    run,
    state,
)


def _carried_on_by_s2(run: Sessions, clock: type[Clock]) -> None:  # noqa: F811
    """s1 leaves a step and an item; its claim lapses; s2 finishes them, notes its own, ends."""
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--next", "step two", "--unfinished", "write the test")
    run.stop("s1")
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    run.cli(
        "s2", "note", "--next", "step five", "--unfinished", "ask for review", "--done",
        "write the test",
    )  # fmt: skip
    run.hook("s2", "SessionEnd", reason="other")
    left = run.work()
    assert (left["next_action"], left["unfinished_work"]) == ("step five", ["ask for review"])


@pytest.mark.parametrize("wake", ["prompt", "stop"])
def test_a_session_that_comes_back_keeps_the_newer_next_step(
    run: Sessions,  # noqa: F811
    clock: type[Clock],  # noqa: F811
    wake: str,
) -> None:
    _carried_on_by_s2(run, clock)
    run.prompt("s1") if wake == "prompt" else run.stop("s1")
    held = run.work()
    assert held["session"] == "s1" and "ask for review" in held["unfinished_work"]
    assert held["next_action"] == "step five"


def test_a_session_that_comes_back_does_not_reopen_finished_work(
    run: Sessions,  # noqa: F811
    clock: type[Clock],  # noqa: F811
) -> None:
    _carried_on_by_s2(run, clock)
    run.prompt("s1")
    assert run.work()["unfinished_work"] == ["ask for review"]


def test_a_silent_state_is_not_waited_for_at_every_prompt(
    run: Sessions,  # noqa: F811
    clock: type[Clock],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run.prompt("s1", BRIEF)
    pass_time(clock, 40)
    monkeypatch.setattr(session_state, "CONTINUE_BUDGET_SECONDS", 0.5)
    asked: list[str] = []
    over = threading.Event()

    def silent(action: str, request: dict[str, Any]) -> dict[str, Any]:
        asked.append(action)
        over.wait(20)
        raise ConnectionError("the test is over")

    run.state.call = silent
    run.prompt("s1")
    assert len(asked) == 1, "the renewal is due, so State is asked"
    started = time.monotonic()
    run.prompt("s1")
    waited = time.monotonic() - started
    over.set()
    assert len(asked) == 1 and waited < 0.4


@pytest.mark.parametrize("minutes", [0, 40, 61])
def test_a_prompt_with_an_unusable_binding_is_always_told(
    run: Sessions,  # noqa: F811
    clock: type[Clock],  # noqa: F811
    minutes: int,
) -> None:
    run.prompt("s1", BRIEF)
    run.stop("s1")
    pass_time(clock, minutes)
    said = run.prompt("s1", "Campaign: OTHER-01\nCampaign: OTHER-02\n\nGo on.")
    assert "NOT BOUND by this prompt" in said
