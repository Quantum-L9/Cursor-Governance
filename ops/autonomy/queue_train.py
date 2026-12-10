#!/usr/bin/env python3
"""Drive a set of PRs through the merge queue until each has merged or needs a person.

``stack_safe_merge.py --queue`` enqueues and watches. It cannot fix anything, by design.
A queue run on 2026-12-07 still needed a person all afternoon: re-enqueue ejected entries,
wait for CI on refreshed heads, notice that two PRs collide on a regenerated manifest,
refresh one after the other merged, enqueue it again. This driver does that loop with the
existing tools and adds no authority of its own:

* ``pr_board.board_for`` decides what each PR needs (merge / fix / wait / leftover).
* ``regen_refresh.refresh`` repairs a conflict that is generated-only, and only that.
* ``stack_safe_merge`` admits (merge precondition, authorization, board, live head,
  queue-tip probe), enqueues at the exact head, watches, and diagnoses an eject.

Per round, for every PR still open:

    merged ........................... done
    board=merge ...................... enqueue, unless it collides with the queue tip
                                       (held: tried again once the blocker leaves)
    board=fix, generated-only ........ regen_refresh, then wait for CI on the new head
    board=wait ....................... next round, unless a required check never started
                                       on a head older than STALL_MINUTES: then one
                                       catch-up merge of the base (regen_refresh
                                       --catch-up) re-triggers it
    anything else, a refused regen,
    a red merge-group check .......... stopped, with the reason; nothing more is tried

An entry ejected with no visible cause is re-boarded and enqueued again, at most
``--max-attempts`` times per PR. A head that moves under a granted entry is withdrawn by
stack_safe_merge itself. The train ends when every PR is merged or stopped, or at
``--timeout``; the report lists each PR's final state.

It is a library, not a command: CANONICAL_LAW §6.2.17 keeps ``stack_safe_merge.py`` the
only enqueue route, so the train runs as

    stack_safe_merge.py --repo <owner/name> --train <pr> [<pr> ...] [--max-attempts N]

which merge_gate judges like ``--queue``. Exit 0 when every PR merged, 3 when any stopped
or timed out.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

POLL_SECONDS = 60
DEFAULT_TIMEOUT = 6 * 3600
DEFAULT_ATTEMPTS = 3
#: A required check with no run at all on a head this old is stalled, not pending.
STALL_MINUTES = 20

MERGED = "MERGED"
STOPPED = "STOPPED"
QUEUED = "QUEUED"
WAITING = "WAITING"


@dataclass
class Lane:
    """One PR's progress through the train."""

    pr: str
    state: str = WAITING
    head: str = ""
    attempts: int = 0
    refreshes: int = 0
    catch_ups: int = 0
    held_by: list[str] = field(default_factory=list)
    log: list[str] = field(default_factory=list)

    def note(self, line: str) -> None:
        self.log.append(line)
        print(f"#{self.pr}: {line}", file=sys.stderr)


@dataclass
class Tools:
    """Everything the train touches, injectable for tests."""

    board: Callable[[str, str], dict[str, Any]]
    live_head: Callable[[str, str], str]
    merged: Callable[[str, str], bool]
    precondition: Callable[[str, str, str], dict[str, Any] | None]
    admit: Callable[[str, str, str], dict[str, Any] | None]
    base_of: Callable[[str, str], str]
    tip_refusal: Callable[..., dict[str, Any] | None]
    enqueue: Callable[[str, str, str], dict[str, Any]]
    watch: Callable[[str, str, str], dict[str, Any] | None]
    eject_cause: Callable[[str, str, str], dict[str, Any]]
    refresh: Callable[[str, str], dict[str, Any]]
    #: True when a pending required check never started on the PR's head (and the head is
    #: older than STALL_MINUTES). Default: never.
    stalled: Callable[[str, str, dict[str, Any]], bool] = lambda repo, pr, verdict: False
    catch_up: Callable[[str, str], dict[str, Any]] = lambda repo, pr: {"status": "NOTHING_TO_DO"}


def _stalled_live(repo: str, pr: str, verdict: dict[str, Any]) -> bool:
    """A required check that has no check run or status at all on a head this old."""
    import datetime as dt  # noqa: PLC0415

    import stack_safe_merge as ssm  # noqa: PLC0415

    pending = [str(name) for name in verdict.get("pending_required") or []]
    if not pending:
        return False
    # nosemgrep: l9.baseline.python.broad-except -- unknown is not stalled
    try:
        head = ssm.live_head_sha(repo, pr)
        commit = ssm._gh_rest_json(f"repos/{repo}/commits/{head}")
        runs = ssm._gh_rest_json(f"repos/{repo}/commits/{head}/check-runs?per_page=100")
        statuses = ssm._gh_rest_json(f"repos/{repo}/commits/{head}/status")
    except Exception:  # noqa: BLE001 - unknown is not stalled
        return False
    started = {str(r.get("name")) for r in (runs or {}).get("check_runs") or []}
    started |= {str(s.get("context")) for s in (statuses or {}).get("statuses") or []}
    if not [name for name in pending if name not in started]:
        return False
    stamp = str((((commit or {}).get("commit") or {}).get("committer") or {}).get("date") or "")
    try:
        when = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return False
    return dt.datetime.now(dt.UTC) - when > dt.timedelta(minutes=STALL_MINUTES)


def live_tools() -> Tools:
    import pr_board  # noqa: PLC0415
    import regen_refresh  # noqa: PLC0415
    import stack_safe_merge as ssm  # noqa: PLC0415

    def _refresh(repo: str, pr: str, *, catch_up: bool = False) -> dict[str, Any]:
        clone = ssm.queue_repo_clone(repo)
        if clone is None:
            return {"status": "REFUSED", "reason": f"no local clone of {repo}"}
        try:
            return regen_refresh.refresh(repo, pr, clone=clone, catch_up=catch_up).to_dict()
        except regen_refresh.Refused as exc:
            return {"status": "REFUSED", "reason": str(exc)}
        except Exception as exc:  # noqa: BLE001 - one PR's failure must not stop the train
            return {"status": "ERROR", "reason": str(exc)}

    return Tools(
        board=lambda repo, pr: pr_board.board_for(repo, pr),
        live_head=ssm.live_head_sha,
        merged=lambda repo, pr: bool(ssm._pull(repo, pr).get("merged")),
        precondition=ssm.merge_precondition,
        admit=ssm.admit_for_queue,
        base_of=ssm.pr_base,
        tip_refusal=ssm.queue_tip_refusal,
        enqueue=ssm.enqueue_one,
        watch=ssm.watch_step,
        eject_cause=ssm.eject_cause,
        refresh=_refresh,
        stalled=_stalled_live,
        catch_up=lambda repo, pr: _refresh(repo, pr, catch_up=True),
    )


class Train:
    def __init__(self, repo: str, prs: list[str], tools: Tools, *, max_attempts: int) -> None:
        self.repo = repo
        self.lanes = {pr: Lane(pr) for pr in prs}
        self.tools = tools
        self.max_attempts = max_attempts

    # -- one round -------------------------------------------------------------------

    def round(self) -> None:
        queued = [lane for lane in self.lanes.values() if lane.state == QUEUED]
        for lane in queued:
            self._watch(lane)
        for lane in self.lanes.values():
            if lane.state == WAITING:
                self._advance(lane)

    def done(self) -> bool:
        return all(lane.state in (MERGED, STOPPED) for lane in self.lanes.values())

    def _ahead(self) -> list[tuple[str, str]]:
        return [(lane.pr, lane.head) for lane in self.lanes.values() if lane.state == QUEUED]

    def _stop(self, lane: Lane, why: str) -> None:
        lane.state = STOPPED
        lane.note("STOPPED: " + why)

    def _advance(self, lane: Lane) -> None:
        repo, pr = self.repo, lane.pr
        if lane.held_by and any(
            self.lanes.get(b) and self.lanes[b].state == QUEUED for b in lane.held_by
        ):
            return  # its blocker is still in the queue: nothing can change yet
        if self.tools.merged(repo, pr):
            lane.state = MERGED
            lane.note("merged")
            return
        verdict = self.tools.board(repo, pr)
        board = str(verdict.get("board") or "")
        if board == "fix" and verdict.get("generated_only_conflict"):
            if lane.refreshes >= self.max_attempts:
                self._stop(lane, f"regenerated {lane.refreshes} times and still conflicts")
                return
            result = self.tools.refresh(repo, pr)
            lane.refreshes += 1
            status = str(result.get("status"))
            if status == "REFRESHED":
                lane.note("refreshed: " + str(result.get("reason")))
            elif status != "NOTHING_TO_DO":
                self._stop(lane, f"regen_refresh {status}: {result.get('reason')}")
            return
        if board != "merge":
            if board == "wait":
                if lane.catch_ups < 1 and self.tools.stalled(repo, pr, verdict):
                    lane.catch_ups += 1
                    result = self.tools.catch_up(repo, pr)
                    status = str(result.get("status"))
                    lane.note(
                        f"required check never started; catch-up {status}: "
                        + str(result.get("reason"))
                    )
                    if status not in ("REFRESHED", "NOTHING_TO_DO"):
                        self._stop(lane, f"catch-up {status}: {result.get('reason')}")
                return
            self._stop(lane, f"board={board}: {verdict.get('reason')}")
            return
        head = self.tools.live_head(repo, pr)
        refusal = self.tools.precondition(repo, pr, head) or self.tools.admit(repo, pr, head)
        if refusal is None:
            refusal = self.tools.tip_refusal(
                repo, pr, head, self.tools.base_of(repo, pr), self._ahead()
            )
        if refusal is not None:
            if refusal.get("held"):
                conflict = refusal.get("queue_conflict") or {}
                lane.held_by = [str(b) for b in conflict.get("blocking_prs") or []]
                lane.note("held: " + str(refusal.get("reason")))
                return
            self._stop(lane, str(refusal.get("reason")))
            return
        if lane.attempts >= self.max_attempts:
            self._stop(lane, f"enqueued {lane.attempts} times without merging")
            return
        outcome = self.tools.enqueue(repo, pr, head)
        lane.attempts += 1
        if outcome.get("status") == "QUEUED":
            lane.state, lane.head, lane.held_by = QUEUED, head, []
            lane.note(f"enqueued at {head[:12]} (attempt {lane.attempts})")
        else:
            self._stop(lane, f"enqueue {outcome.get('status')}: {outcome.get('reason')}")

    def _watch(self, lane: Lane) -> None:
        outcome = self.tools.watch(self.repo, lane.pr, lane.head)
        if outcome is None:
            return
        status = str(outcome.get("status"))
        if status == "MERGED":
            lane.state = MERGED
            lane.note("merged by the queue")
            return
        if status == "EJECTED":
            cause = self.tools.eject_cause(self.repo, lane.pr, lane.head)
            lane.note(f"ejected [{cause.get('eject_cause')}]: {cause.get('eject_detail')}")
            if cause.get("eject_cause") in ("conflict", "no_visible_cause"):
                lane.state = WAITING  # re-board: a generated conflict is refreshed next round
                return
            self._stop(lane, "ejected: " + str(cause.get("eject_detail")))
            return
        self._stop(lane, f"{status}: {outcome.get('reason')}")

    def report(self) -> dict[str, Any]:
        return {
            "repo": self.repo,
            "lanes": [
                {
                    "pr": int(lane.pr),
                    "state": lane.state,
                    "attempts": lane.attempts,
                    "refreshes": lane.refreshes,
                    "catch_ups": lane.catch_ups,
                    "log": lane.log,
                }
                for lane in self.lanes.values()
            ],
        }


def run(
    train: Train,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    poll: float = POLL_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    deadline = clock() + timeout
    while True:
        train.round()
        if train.done():
            break
        if clock() >= deadline:
            for lane in train.lanes.values():
                if lane.state not in (MERGED, STOPPED):
                    lane.note(f"timed out while {lane.state.lower()}")
            break
        sleep(poll)
    states = {lane.state for lane in train.lanes.values()}
    return 0 if states == {MERGED} else 3
