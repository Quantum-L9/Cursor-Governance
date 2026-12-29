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

import json
import subprocess
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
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


# --- --batch: the same job where the base has no merge queue ----------------------------
#
#     stack_safe_merge.py --repo <owner/name> --batch <pr>@<head sha> [...]
#
# CANONICAL_LAW 6.2.20 item 3: pull requests green at the same time merge as one train with
# one CI run, not one by one. A queue does that for its base; this loop does it for the rest.
#
# It never changes a branch, runs a test or asks for a CI run (founder rule, 2026-12-24): it
# takes exact heads and relies on the CI results already on them. Every merge is the existing
# ``stack_safe_merge.py --run``, so each refusal and grant check there still decides. One
# thing GitHub does by itself: a child retargeted after its parent merged is an "edited"
# pull request, and a workflow that listens for that runs again. The loop waits for it.

BATCH_POLL_SECONDS = 15
RELATION_WORKERS = 8


@dataclass
class BatchTools:
    """Everything the batch touches, injectable for tests."""

    #: ``GET pulls/{n}``.
    pull: Callable[[str, str], dict[str, Any]]
    #: Whether the base's rules carry a merge queue. Raises when unreadable.
    has_queue: Callable[[str, str], bool]
    #: GitHub's compare status of the second sha against the first. Raises when unknown.
    compare: Callable[[str, str, str], str]
    #: A refusal when ``head`` conflicts with ``base`` + ``ahead``, else None. Git only.
    conflict: Callable[[str, str, str, str, list[tuple[str, str]]], dict[str, Any] | None]
    board: Callable[[str, str], dict[str, Any]]
    #: ``(starts a release, why)`` for merging this head into this base. Raises when unknown.
    release: Callable[[str, str, str], tuple[bool, str]]
    #: ``stack_safe_merge.py --run``: its exit code and its last JSON document.
    merge: Callable[[str, str, str], tuple[int, dict[str, Any]]]
    #: What CI had proved about the merged head, and whether the base now has its tree.
    landed: Callable[[str, str, str], dict[str, Any]]
    #: The nightly test receipt of the final base commit.
    tests: Callable[[str, str], dict[str, Any]]


def _run_one(repo: str, pr: str, head: str) -> tuple[int, dict[str, Any]]:
    """One merge through the one merge command, in its own process."""
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [
            sys.executable,
            str(_HERE / "stack_safe_merge.py"),
            "--repo",
            repo,
            "--pr",
            pr,
            "--head-sha",
            head,
            "--run",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    sys.stderr.write(done.stderr)
    return done.returncode, _last_document(done.stdout) or {
        "reason": (done.stderr.strip().splitlines() or ["no output"])[-1]
    }


def _last_document(text: str) -> dict[str, Any] | None:
    """The last top-level JSON object ``--run`` printed (it prints one per outcome)."""
    decoder, found, at = json.JSONDecoder(), None, text.find("{")
    while at != -1:
        try:
            value, end = decoder.raw_decode(text, at)
        except ValueError:
            at = text.find("{", at + 1)
            continue
        found = value if isinstance(value, dict) else found
        at = text.find("{", end)
    return found


def _landed(repo: str, head: str, merge_sha: str) -> dict[str, Any]:
    import ci_receipts  # noqa: PLC0415
    import stack_safe_merge as ssm  # noqa: PLC0415

    def tree(sha: str) -> str:
        commit = ssm._gh_rest_json(f"repos/{repo}/commits/{sha}")
        return str((((commit or {}).get("commit") or {}).get("tree") or {}).get("sha") or "")

    try:
        trees = (tree(head), tree(merge_sha))
        same: bool | None = bool(trees[0]) and trees[0] == trees[1] if all(trees) else None
    except RuntimeError:
        same = None
    return {
        "checks_passed": ci_receipts.checks(repo, head)["passed"],
        #: True: the base now holds exactly the code those checks saw. False: main had moved.
        "base_has_the_checked_tree": same,
    }


def live_batch_tools() -> BatchTools:
    import ci_receipts  # noqa: PLC0415
    import merge_release_dispatch  # noqa: PLC0415
    import pr_board  # noqa: PLC0415
    import stack_safe_merge as ssm  # noqa: PLC0415

    return BatchTools(
        pull=ssm._pull,
        has_queue=lambda repo, base: ssm.queue_rule(repo, base) is not None,
        compare=ssm.compare_status,
        conflict=ssm.queue_tip_refusal,
        board=lambda repo, pr: pr_board.board_for(repo, pr),
        release=merge_release_dispatch.would_release,
        merge=_run_one,
        landed=_landed,
        tests=ci_receipts.tests,
    )


class BatchRefused(Exception):
    """The batch as given cannot start; nothing was merged."""


class Batch:
    """Merge a set of exact heads into a base without a queue, parents before children."""

    def __init__(self, repo: str, items: list[tuple[str, str]], tools: BatchTools) -> None:
        self.repo = repo
        self.tools = tools
        self.lanes = {pr: Lane(pr, head=head) for pr, head in items}
        if len(self.lanes) != len(items):
            raise BatchRefused("a pull request is listed twice")
        self.parents: dict[str, set[str]] = {pr: set() for pr in self.lanes}
        self.results: dict[str, dict[str, Any]] = {}
        self.final_base: dict[str, str] = {}
        self._prepare()

    # -- before the first merge ------------------------------------------------------------

    def _stop(self, lane: Lane, why: str) -> None:
        lane.state = STOPPED
        lane.note("LEFT OUT: " + why)

    def _prepare(self) -> None:
        pulls: dict[str, dict[str, Any]] = {}
        for pr in self.lanes:
            try:
                pulls[pr] = self.tools.pull(self.repo, pr)
            except RuntimeError as exc:
                raise BatchRefused(f"#{pr} could not be read: {exc}") from exc
        refs = {str((pulls[pr].get("head") or {}).get("ref") or ""): pr for pr in self.lanes}
        for pr, lane in self.lanes.items():
            pull = pulls[pr]
            base = str((pull.get("base") or {}).get("ref") or "")
            live = str((pull.get("head") or {}).get("sha") or "").lower()
            if base in refs and refs[base] != pr:
                self.parents[pr].add(refs[base])
            if pull.get("merged"):
                lane.state = MERGED
                lane.note("merged before this run")
            elif str(pull.get("state") or "") != "open":
                self._stop(lane, f"it is {pull.get('state') or 'in an unknown state'}")
            elif live != lane.head:
                self._stop(lane, f"its head moved: named {lane.head[:12]}, live {live[:12]}")
        self._contained()
        self._order()
        self._targets(pulls, refs)
        self._conflicts()

    def _contained(self) -> None:
        """A head that contains another one's head is its child, whatever its base says."""
        lanes = [lane for lane in self.lanes.values() if lane.state == WAITING]
        pairs = [(a, b) for i, a in enumerate(lanes) for b in lanes[i + 1 :]]

        def relate(pair: tuple[Lane, Lane]) -> str:
            try:
                return self.tools.compare(self.repo, pair[0].head, pair[1].head)
            except RuntimeError as exc:
                return f"unreadable: {exc}"

        with ThreadPoolExecutor(max_workers=RELATION_WORKERS) as pool:
            statuses = list(pool.map(relate, pairs))
        for (first, second), status in zip(pairs, statuses, strict=True):
            if status == "ahead":
                self.parents[second.pr].add(first.pr)
            elif status == "behind":
                self.parents[first.pr].add(second.pr)
            elif status != "diverged" and second.state == WAITING:
                # identical heads, or an answer nobody could read: merging one could carry
                # the other, so the later one is left out rather than guessed about.
                self._stop(second, f"its relation to #{first.pr} is {status}")

    def _order(self) -> None:
        position = {pr: i for i, pr in enumerate(self.lanes)}
        for pr, parents in self.parents.items():
            late = sorted((p for p in parents if position[p] > position[pr]), key=int)
            if late:
                raise BatchRefused(f"#{pr} is stacked on #{late[0]}: list #{late[0]} before #{pr}")

    def _targets(self, pulls: dict[str, dict[str, Any]], refs: dict[str, str]) -> None:
        """The branch each lane finally lands on. A queue base belongs to ``--train``."""
        self.targets: dict[str, str] = {}
        for pr in self.lanes:
            base = str((pulls[pr].get("base") or {}).get("ref") or "")
            seen = {pr}
            while base in refs and refs[base] not in seen:
                seen.add(refs[base])
                base = str((pulls[refs[base]].get("base") or {}).get("ref") or "")
            self.targets[pr] = base
        for base in sorted(set(self.targets.values())):
            try:
                queued = self.tools.has_queue(self.repo, base)
            except RuntimeError as exc:
                raise BatchRefused(f"the rules of {base} could not be read: {exc}") from exc
            if queued:
                raise BatchRefused(
                    f"base '{base}' has a merge queue: use --train "
                    + " ".join(pr for pr in self.lanes if self.targets[pr] == base)
                )

    def _conflicts(self) -> None:
        ahead: list[tuple[str, str]] = []
        for pr, lane in self.lanes.items():
            if lane.state != WAITING or self._without_parent(lane):
                continue
            group = [item for item in ahead if self.targets[item[0]] == self.targets[pr]]
            refusal = self.tools.conflict(self.repo, pr, lane.head, self.targets[pr], group)
            if refusal is not None:
                self._stop(lane, str(refusal.get("reason") or "it conflicts"))
                continue
            ahead.append((pr, lane.head))

    # -- the loop --------------------------------------------------------------------------

    def _without_parent(self, lane: Lane) -> bool:
        """Leave out a lane whose parent was left out. True when it was."""
        gone = sorted((p for p in self.parents[lane.pr] if self.lanes[p].state == STOPPED), key=int)
        if gone:
            self._stop(lane, f"it is stacked on #{gone[0]}, which was left out")
        return bool(gone)

    def done(self) -> bool:
        return all(lane.state in (MERGED, STOPPED) for lane in self.lanes.values())

    def round(self) -> bool:
        """One pass in order. True when something merged or was left out."""
        moved = False
        for lane in self.lanes.values():
            if lane.state != WAITING:
                continue
            if self._without_parent(lane):
                moved = True
            elif all(self.lanes[p].state == MERGED for p in self.parents[lane.pr]):
                moved = self._advance(lane) or moved
        return moved

    def _advance(self, lane: Lane) -> bool:
        verdict = self.tools.board(self.repo, lane.pr)
        board, live = str(verdict.get("board") or ""), str(verdict.get("head_sha") or "")
        if live and live != lane.head:
            self._stop(lane, f"its head moved: named {lane.head[:12]}, live {live[:12]}")
            return True
        if board == "wait":
            reason = "waiting: " + str(verdict.get("reason") or "")
            if not lane.log or lane.log[-1] != reason:
                lane.note(reason)
            return False
        if board != "merge":
            self._stop(lane, f"board={board or 'unknown'}: {verdict.get('reason')}")
            return True
        try:
            starts, why = self.tools.release(self.repo, lane.head, self.targets[lane.pr])
        except Exception as exc:  # noqa: BLE001 - unknown is not "no release"
            self._stop(lane, f"whether its merge starts a release is unknown: {exc}")
            return True
        if starts:
            self._stop(lane, f"its merge would start a release ({why}): the operator's decision")
            return True
        self._merge(lane)
        return True

    def _merge(self, lane: Lane) -> None:
        lane.attempts += 1
        code, said = self.tools.merge(self.repo, lane.pr, lane.head)
        if code != 0 or said.get("status") != "MERGED":
            self._stop(lane, f"--run exit {code}: {said.get('reason') or said.get('status')}")
            return
        lane.state = MERGED
        sha = str(said.get("merge_commit_sha") or "")
        lane.note(f"merged as {sha[:12]}")
        self.final_base[self.targets[lane.pr]] = sha
        self.results[lane.pr] = {
            "merge_commit_sha": sha,
            **self.tools.landed(self.repo, lane.head, sha),
        }

    def report(self) -> dict[str, Any]:
        return {
            "repo": self.repo,
            "lanes": [
                {
                    "pr": int(lane.pr),
                    "head_sha": lane.head,
                    "state": "LEFT_OUT" if lane.state == STOPPED else lane.state,
                    "log": lane.log,
                    **self.results.get(lane.pr, {}),
                }
                for lane in self.lanes.values()
            ],
            #: The full suite is Core's nightly. This run neither ran nor started it.
            "tests": {
                base: {"sha": sha, **self.tools.tests(self.repo, sha)}
                for base, sha in self.final_base.items()
            },
        }


def run_batch(
    batch: Batch,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    poll: float = BATCH_POLL_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Exit 0 when every pull request merged, 3 when any was left out or timed out."""
    deadline = clock() + timeout
    while not batch.done():
        if batch.round():
            continue
        if clock() >= deadline:
            for lane in batch.lanes.values():
                if lane.state == WAITING:
                    batch._stop(lane, "timed out " + (lane.log[-1] if lane.log else "waiting"))
            break
        sleep(poll)
    return 0 if {lane.state for lane in batch.lanes.values()} == {MERGED} else 3


# Qualification run; removed before this merges (see #2410).
