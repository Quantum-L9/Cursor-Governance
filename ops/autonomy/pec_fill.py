#!/usr/bin/env python3
"""Work-conserving PEC container fill for an /lcto-pec CTO (lane PEC-VELOCITY).

Operator directive (2026-12-08), verbatim: "cto-pec protocol still lacks the
correct high velocity dicipline i expect … identify the best way to harden the
cto-pec protocol so that concurrency is prioritized and that if parallel work can
be executed then it must be executed in parallel... increase container cap to 8
for higher velocity and concurrent production using PEC - it's slower so running
more containers concurrently compensates for it's lack of coding speed - but the
tortoise won the race - so steady progress is the key - but don't let work that
can be done sit in que needlessly EVER".

The CTO keeps a pre-staged lane queue (``l9.pec-lane-queue/v1``, a JSON file the
CTO writes; local state, never committed). At every check-in and at every
container exit the READY set is computed and lanes are launched until the
running containers equal the per-host cap
(``EXECUTION_CONCURRENCY_POLICY.yaml`` ``campaign_host.max_concurrent_containers``).

A lane is READY when its state is ``queued``, its spec file is written, every
lane it depends on is ``done``, and its write paths are disjoint from every
running lane and every open pull request of the queue's repository. A queued
lane that is not ready gets its wait reason recorded (``wait_reason``): only a
dependency or a path overlap may hold ready work back (``serial:``); anything
else is named ``not ready:`` so the CTO fixes it (for example a spec not yet
written).

``IDLE_CAPACITY`` is emitted whenever running < cap while the ready set is not
empty: a ready lane waiting while a slot is free is a protocol violation.

A halt stops every launch (PE-COMPILER finding (f), FACTORY-RELIABILITY-01): after
operator HALT [M-163] the queue-exit refill auto-launched a lane because nothing
here read the halt. Three sources halt the fill, checked on every path (check-in,
container exit, observe): the queue's own ``halt`` field (a non-empty reason the
CTO writes), a ``HALT`` file beside the queue (the operator's switch; its text is
the reason, an empty file still halts), and the ``L9_PEC_HALT`` environment
variable. A halted fill still records an exit and releases a lost runner, so the
queue stays true, but launches nothing and reports no IDLE_CAPACITY.

A continuation lane names its own open pull request (``own_pr``:
``<owner>/<repo>#<n>`` of the queue's repository, finding (e)); that one pull
request's footprint is the lane's own work, not a collision. Every other open
pull request still serialises it.

Everything here is advisory coordination state: it grants no permission, holds
no repository lock (rules/96 E7/E8/E10), and never pushes, publishes or merges.
Launching runs the governed PEC container runner
(``make -f ops/make/program-execution.mk pec-container``), which itself enforces
the cap, the host resource floor, budgets and scope.
"""

from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

_HERE = Path(__file__).resolve().parent
GOV_ROOT = _HERE.parent.parent
PE_ROOT = GOV_ROOT / "environment" / "program-execution"
CONCURRENCY_POLICY = PE_ROOT / "registry" / "EXECUTION_CONCURRENCY_POLICY.yaml"
CAMPAIGN_HOST_MODULE = PE_ROOT / "peer_execution" / "autonomy" / "campaign_host.py"
PEC_CONTAINER_MODULE = PE_ROOT / "container" / "pec_container.py"
PEC_MAKEFILE = GOV_ROOT / "ops" / "make" / "program-execution.mk"

QUEUE_SCHEMA = "l9.pec-lane-queue/v1"
FILL_SCHEMA = "l9.pec-fill/v1"
LANE_STATES = ("queued", "running", "done", "failed")
#: Exit statuses that end a lane's work (pec_container receipt statuses).
DONE_STATUSES = frozenset({"succeeded"})
#: The launch was refused before a container started (cap or host floor), so no
#: slot was freed: the lane goes back to the queue and nothing is refilled.
REQUEUE_STATUS = "refused"
#: Environment variables the launcher hands the runner, read back on container exit.
QUEUE_ENV = "L9_PEC_QUEUE"
LANE_ENV = "L9_PEC_LANE"
_GLOB_CHARS = ("*", "?", "[")
#: The operator's halt switch: a file of this name beside the queue file.
HALT_FILE = "HALT"
#: Environment halt (any non-empty value is the reason).
HALT_ENV = "L9_PEC_HALT"
_OWN_PR = re.compile(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#([1-9][0-9]*)")


class PecFillError(RuntimeError):
    """The queue or the policy cannot be read or is malformed."""


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _load_module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise PecFillError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses resolve their module through sys.modules
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------ policy
def container_cap(policy_path: Path = CONCURRENCY_POLICY) -> int:
    """The per-host cap, judged by the same function the runner and validator apply."""
    try:
        policy = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise PecFillError(f"concurrency policy unreadable: {policy_path}: {exc}") from exc
    host = _load_module(CAMPAIGN_HOST_MODULE, "pec_fill_campaign_host")
    try:
        return host.container_cap(policy)
    except ValueError as exc:
        raise PecFillError(f"PEC_CONTAINER_POLICY_INVALID: {exc}") from exc


def docker_running_count() -> int:
    """Running pec-campaign containers on this host; PecFillError when unknown."""
    pec = _load_module(PEC_CONTAINER_MODULE, "pec_fill_pec_container")
    names = pec.running_campaign_containers()
    if names is None:
        raise PecFillError("PEC_CONTAINER_COUNT_UNKNOWN: docker ps failed")
    return len(names)


# ------------------------------------------------------------------- queue
def load_queue(path: Path) -> dict[str, Any]:
    try:
        queue = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PecFillError(f"queue unreadable: {path}: {exc}") from exc
    problems = queue_findings(queue)
    if problems:
        raise PecFillError(f"queue malformed: {path}: " + "; ".join(problems))
    return queue


def queue_findings(queue: Any) -> list[str]:
    if not isinstance(queue, Mapping):
        return ["queue must be a JSON object"]
    out: list[str] = []
    if queue.get("schema") != QUEUE_SCHEMA:
        out.append(f"schema must be {QUEUE_SCHEMA}")
    if queue.get("grants_permission") is not False:
        out.append("grants_permission must be false")
    if not isinstance(queue.get("root"), str) or not queue.get("root"):
        out.append("root (the directory relative spec paths resolve against) is required")
    lanes = queue.get("lanes")
    if not isinstance(lanes, list):
        return [*out, "lanes must be a list"]
    seen: set[str] = set()
    for index, lane in enumerate(lanes):
        where = f"lanes[{index}]"
        if not isinstance(lane, Mapping):
            out.append(f"{where} must be an object")
            continue
        lane_id = lane.get("lane")
        if not isinstance(lane_id, str) or not lane_id:
            out.append(f"{where}.lane is required")
        elif lane_id in seen:
            out.append(f"{where}.lane {lane_id!r} is duplicated")
        else:
            seen.add(lane_id)
        if lane.get("state") not in LANE_STATES:
            out.append(f"{where}.state must be one of {list(LANE_STATES)}")
        for key in ("campaign_source", "ws"):
            if not isinstance(lane.get(key), str) or not lane.get(key):
                out.append(f"{where}.{key} is required")
        paths = lane.get("paths")
        if (
            not isinstance(paths, list)
            or not paths
            or not all(isinstance(p, str) and p for p in paths)
        ):
            out.append(f"{where}.paths must be a non-empty list of write paths")
        if not isinstance(lane.get("depends_on", []), list):
            out.append(f"{where}.depends_on must be a list")
        if "config" in lane and not _is_text(lane["config"]):
            out.append(f"{where}.config, when present, must be a non-empty path")
        if "own_pr" in lane:
            out.extend(_own_pr_findings(where, lane.get("own_pr"), queue.get("repo")))
    if "config" in queue and not _is_text(queue["config"]):
        out.append("config, when present, must be a non-empty path")
    if "halt" in queue and (not isinstance(queue["halt"], str) or not queue["halt"].strip()):
        out.append("halt, when present, must be a non-empty reason string")
    return out


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _own_pr_findings(where: str, own_pr: Any, repo: Any) -> list[str]:
    """``own_pr`` is one spelling: ``<owner>/<repo>#<n>`` of the queue's repository."""
    match = _OWN_PR.fullmatch(own_pr) if isinstance(own_pr, str) else None
    if match is None:
        return [f"{where}.own_pr must be '<owner>/<repo>#<n>' (got {own_pr!r})"]
    if match.group(1) != repo:
        return [f"{where}.own_pr {own_pr!r} is not a pull request of the queue repo {repo!r}"]
    return []


def halt_reason(
    queue: Mapping[str, Any], queue_path: Path | None, environ: Mapping[str, str] | None = None
) -> str | None:
    """The active halt's reason, or None. Any one source halts every launch."""
    env = os.environ if environ is None else environ
    from_env = str(env.get(HALT_ENV) or "").strip()
    if from_env:
        return from_env
    if queue_path is not None:
        marker = queue_path.parent / HALT_FILE
        if marker.is_file():
            try:
                text = marker.read_text(encoding="utf-8").strip()
            except OSError:
                text = ""
            return text or f"operator halt file {marker}"
    halt = queue.get("halt")
    if isinstance(halt, str) and halt.strip():
        return halt.strip()
    return None


@contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Serialize queue writers: several containers can exit at once."""
    lock = path.with_name(path.name + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def save_queue(path: Path, queue: Mapping[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(queue, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


# ------------------------------------------------------------------- paths
def _anchor(path: str) -> str:
    """The literal directory prefix of a write path (a glob widens to its directory)."""
    text = path.strip().removeprefix("./")
    cuts = [text.index(c) for c in _GLOB_CHARS if c in text]
    if cuts:
        text = text[: min(cuts)]
        text = text[: text.rfind("/") + 1] if "/" in text else ""
    return text


def paths_overlap(a: str, b: str) -> bool:
    """True when two write paths can name the same file (conservative)."""
    left, right = _anchor(a).rstrip("/"), _anchor(b).rstrip("/")
    if not left or not right:
        return True  # a whole-repository pattern overlaps everything
    return left == right or right.startswith(left + "/") or left.startswith(right + "/")


def first_overlap(paths: Sequence[str], others: Sequence[str]) -> tuple[str, str] | None:
    for mine in paths:
        for theirs in others:
            if paths_overlap(mine, theirs):
                return mine, theirs
    return None


# ------------------------------------------------------------------- ready
def _spec_written(queue: Mapping[str, Any], lane: Mapping[str, Any]) -> bool:
    spec = lane.get("spec")
    if not isinstance(spec, str) or not spec:
        return False
    path = Path(spec)
    if not path.is_absolute():
        path = Path(queue["root"]) / path
    return path.is_file() and path.stat().st_size > 0


def compute(
    queue: Mapping[str, Any],
    *,
    running: int,
    cap: int,
    open_pr_paths: Mapping[str, Sequence[str]] | None = None,
    halted: str | None = None,
    dependency_states: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """The READY set, each waiting lane's reason, and the idle-capacity verdict.

    ``dependency_states`` (C4, ADR-0063): the campaign lane graph's verdict per lane
    (``lane_graph.dependency_states``). When given it is the only dependency authority: a
    dependency is met only when the lane graph says it is satisfied (qualified), whatever the
    queue's own state says. Path disjointness, the cap and the halt stay this module's.
    Without it (a container-exit refill outside a campaign tick) the queue's ``done`` decides,
    and ``dependency_authority`` says so.

    ``running`` is the host's running pec-campaign containers (raised to at least
    the queue's own running lanes). ``open_pr_paths`` maps "repo#n" to that open
    pull request's changed files; None means they could not be read, and then no
    lane is proven disjoint from open PRs, so each waits with that reason named.
    ``halted`` (a reason) empties the launch set and silences IDLE_CAPACITY; the
    READY set and wait reasons are still computed so the CTO can read them.
    """
    lanes = list(queue.get("lanes") or [])
    by_id = {lane["lane"]: lane for lane in lanes}
    running_lanes = [lane for lane in lanes if lane.get("state") == "running"]
    running = max(int(running), len(running_lanes))
    ready: list[str] = []
    waiting: dict[str, str] = {}
    claimed: list[tuple[str, Sequence[str]]] = [
        (lane["lane"], lane.get("paths") or []) for lane in running_lanes
    ]
    for lane in lanes:
        if lane.get("state") != "queued":
            continue
        lane_id = lane["lane"]
        if not _spec_written(queue, lane):
            waiting[lane_id] = f"not ready: spec not written ({lane.get('spec') or 'none named'})"
            continue
        deps = [str(d) for d in lane.get("depends_on") or []]
        if dependency_states is not None:
            unknown = [d for d in deps if d not in dependency_states]
            if unknown:
                waiting[lane_id] = (
                    f"not ready: dependency {', '.join(unknown)} unknown to the lane graph"
                )
                continue
            unmet = [d for d in deps if not dependency_states[d].get("satisfied")]
            if unmet:
                states = ", ".join(f"{d} ({dependency_states[d].get('state')})" for d in unmet)
                waiting[lane_id] = f"serial: dependency {states} (lane graph)"
                continue
        else:
            unknown = [d for d in deps if d not in by_id]
            if unknown:
                waiting[lane_id] = f"not ready: unknown dependency {', '.join(unknown)}"
                continue
            unmet = [d for d in deps if by_id[d].get("state") != "done"]
            if unmet:
                states = ", ".join(f"{d} ({by_id[d].get('state')})" for d in unmet)
                waiting[lane_id] = f"serial: dependency {states}"
                continue
        clash = None
        for other_id, other_paths in claimed:
            hit = first_overlap(lane.get("paths") or [], other_paths)
            if hit:
                clash = f"serial: path overlap with lane {other_id} ({hit[0]} ~ {hit[1]})"
                break
        if clash is None and open_pr_paths is None:
            why = "queue names no repo" if not queue.get("repo") else "unreadable"
            clash = f"not ready: open pull request paths unknown ({why}); disjointness not proven"
        if clash is None:
            own = lane.get("own_pr")
            for pr, files in sorted((open_pr_paths or {}).items()):
                if own is not None and pr == own:
                    continue  # a continuation lane's own PR is its footprint
                hit = first_overlap(lane.get("paths") or [], list(files))
                if hit:
                    clash = f"serial: path overlap with open PR {pr} ({hit[0]} ~ {hit[1]})"
                    break
        if clash:
            waiting[lane_id] = clash
            continue
        ready.append(lane_id)
        # Two ready lanes that overlap each other cannot both launch.
        claimed.append((lane_id, lane.get("paths") or []))
    free = max(cap - running, 0)
    return {
        "schema": FILL_SCHEMA,
        "grants_permission": False,
        "cap": cap,
        "running": running,
        "free": free,
        "ready": ready,
        "waiting": waiting,
        "halted": halted,
        "idle_capacity": halted is None and running < cap and bool(ready),
        "launch": [] if halted is not None else ready[:free],
        "dependency_authority": "lane_graph" if dependency_states is not None else "queue",
    }


def idle_capacity_lines(result: Mapping[str, Any], queue_path: Path | str) -> list[str]:
    """IDLE_CAPACITY when running < cap and the ready set is not empty; quiet otherwise."""
    if not result["idle_capacity"]:
        return []
    return [
        f"IDLE_CAPACITY running={result['running']} cap={result['cap']} "
        f"free={result['free']} ready={len(result['ready'])}: lanes "
        f"{', '.join(result['ready'])} wait while slots are free (protocol violation); "
        f"run cto_campaign.py pec-fill --queue {queue_path}"
    ]


def wait_lines(result: Mapping[str, Any]) -> list[str]:
    head = [f"PEC-HALTED: no lane launches ({result['halted']})"] if result.get("halted") else []
    return head + [
        f"PEC-WAIT lane {lane}: {why}" for lane, why in sorted(result["waiting"].items())
    ]


def observe(
    queue_path: Path,
    *,
    counter: Callable[[], int] | None = None,
    cap: int | None = None,
    open_prs: Callable[[str], Mapping[str, Sequence[str]] | None] | None = None,
    dependency_states: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Read-only check-in view: the READY set and IDLE_CAPACITY, nothing launched."""
    queue = load_queue(queue_path.expanduser().absolute())
    cap = container_cap() if cap is None else cap
    counter = counter or docker_running_count
    repo = queue.get("repo")
    # No repo is not "no open PRs": it proves nothing (pe-pec-fill-overlap-open-pr).
    pr_paths = (open_prs or gh_open_pr_paths)(repo) if repo else None
    halted = halt_reason(queue, queue_path.expanduser().absolute())
    result = compute(
        queue,
        running=counter(),
        cap=cap,
        open_pr_paths=pr_paths,
        halted=halted,
        dependency_states=dependency_states,
    )
    result["idle_lines"] = idle_capacity_lines(result, queue_path)
    # Read-only: a lost runner is named here; pec-fill releases it.
    result["lost_lines"] = [
        f"PEC-LOST lane {lane}: runner pid {pid} is gone with no exit recorded; "
        f"run cto_campaign.py pec-fill --queue {queue_path} to release its slot"
        for lane, pid in lost_runners(queue)
    ]
    return result


# ------------------------------------------------------------------ open PRs
def gh_open_pr_paths(repo: str) -> dict[str, list[str]] | None:
    """Changed files of every open PR of ``repo`` over REST; None when unreadable."""

    def get(path: str) -> Any:
        proc = subprocess.run(
            ["gh", "api", "--method", "GET", path],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            raise PecFillError(proc.stderr.strip()[-300:])
        return json.loads(proc.stdout or "null")

    try:
        out: dict[str, list[str]] = {}
        page = 1
        while True:
            pulls = get(f"repos/{repo}/pulls?state=open&per_page=100&page={page}")
            for pull in pulls or []:
                number = int(pull["number"])
                files: list[str] = []
                fpage = 1
                while True:
                    batch = get(f"repos/{repo}/pulls/{number}/files?per_page=100&page={fpage}")
                    for item in batch or []:
                        files.append(str(item["filename"]))
                        # A rename's old path is in the PR's footprint too.
                        if item.get("previous_filename"):
                            files.append(str(item["previous_filename"]))
                    if not batch or len(batch) < 100:
                        break
                    fpage += 1
                out[f"{repo}#{number}"] = files
            if not pulls or len(pulls) < 100:
                break
            page += 1
        return out
    except (PecFillError, OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return None


# ------------------------------------------------------------------ launch
Launcher = Callable[[Mapping[str, Any], Path], Mapping[str, Any]]


def lane_config(lane: Mapping[str, Any], queue: Mapping[str, Any] | None = None) -> str | None:
    """The pec-container config a lane runs under: its own, else the queue's, else none.

    SCE-REL friction #2 (#1711): the launcher passed no ``CONFIG=``, so a lane whose
    target needs a non-default ``pec-container.yaml`` ran under the default one.
    """
    for source in (lane, queue or {}):
        value = source.get("config")
        if _is_text(value):
            return str(value).strip()
    return None


def make_launcher(
    lane: Mapping[str, Any], queue_path: Path, queue: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Start the governed runner for one lane, detached; its exit refills the queue."""
    logs = queue_path.parent / "pec-fill-logs"
    logs.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    log = logs / f"{lane['lane']}-{stamp}.log"
    argv = [
        "make",
        "-f",
        str(PEC_MAKEFILE),
        f"PYTHON={sys.executable}",
        "pec-container",
        f"CAMPAIGN={lane['campaign_source']}",
        f"WS={lane['ws']}",
    ]
    if lane.get("workers"):
        argv.append(f"WORKERS={lane['workers']}")
    config = lane_config(lane, queue)
    if config:
        argv.append(f"CONFIG={config}")
    env = {**os.environ, QUEUE_ENV: str(queue_path), LANE_ENV: str(lane["lane"])}
    with log.open("ab") as handle:
        proc = subprocess.Popen(
            argv,
            cwd=GOV_ROOT,
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    return {"pid": proc.pid, "log": str(log)}


def pid_alive(pid: int) -> bool:
    """True while a process with this pid exists on this host (signal 0 probe)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # it exists; another user owns it
    return True


#: Exit status recorded for a lane whose runner process is gone without recording one.
LOST_STATUS = "runner_lost"


def lost_runners(
    queue: Mapping[str, Any], alive: Callable[[int], bool] | None = None
) -> list[tuple[str, int]]:
    """Running lanes whose recorded runner pid no longer exists (PEC-VELOCITY audit).

    A runner killed outside its own exit handling (SIGKILL, a host restart) records no
    exit, and a ``running`` lane holds a slot and its write paths for good. A lane
    launched without a recorded pid cannot be judged and is left as it is.
    """
    alive = alive or pid_alive
    out: list[tuple[str, int]] = []
    for lane in queue.get("lanes") or []:
        pid = lane.get("runner_pid")
        if lane.get("state") == "running" and isinstance(pid, int) and not isinstance(pid, bool):
            if not alive(pid):
                out.append((str(lane["lane"]), pid))
    return out


def fill(
    queue_path: Path,
    *,
    launcher: Launcher | None = None,
    counter: Callable[[], int] | None = None,
    cap: int | None = None,
    open_prs: Callable[[str], Mapping[str, Sequence[str]] | None] | None = None,
    exited: str | None = None,
    status: str | None = None,
    dry_run: bool = False,
    alive: Callable[[int], bool] | None = None,
    dependency_states: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Record an exit (when named), compute READY, and launch up to the cap.

    A running lane whose runner process is gone is released first (``runner_lost``),
    so a runner that died without recording its exit cannot hold a slot forever.

    Called at every check-in (``cto_campaign.py pec-fill``) and at every container
    exit (``pec_container.py`` with ``L9_PEC_QUEUE`` set), so free slots refill on
    each exit rather than in waves.
    """
    queue_path = queue_path.expanduser().absolute()
    cap = container_cap() if cap is None else cap
    launcher = launcher or make_launcher
    counter = counter or docker_running_count
    open_prs = open_prs or gh_open_pr_paths
    with _locked(queue_path):
        queue = load_queue(queue_path)
        refill = True
        if exited is not None:
            lane = next((x for x in queue["lanes"] if x["lane"] == exited), None)
            if lane is None:
                raise PecFillError(f"exited lane {exited!r} is not in the queue")
            lane["exited_at"] = now_iso()
            lane["exit_status"] = status
            if status == REQUEUE_STATUS:
                # Refused before start (cap or host floor): no slot was freed.
                lane["state"] = "queued"
                refill = False
            else:
                lane["state"] = "done" if status in DONE_STATUSES else "failed"
        released = lost_runners(queue, alive)
        by_id = {lane["lane"]: lane for lane in queue["lanes"]}
        for lane_id, _pid in released:
            by_id[lane_id].update(
                {"state": "failed", "exit_status": LOST_STATUS, "exited_at": now_iso()}
            )
        repo = queue.get("repo")
        pr_paths = open_prs(repo) if repo else None
        # Read the halt on every path, the exit refill included (finding (f)).
        halted = halt_reason(queue, queue_path)
        if halted is not None:
            refill = False
        result = compute(
            queue,
            running=counter(),
            cap=cap,
            open_pr_paths=pr_paths,
            halted=halted,
            dependency_states=dependency_states,
        )
        for lane in queue["lanes"]:
            if lane["lane"] in result["waiting"]:
                lane["wait_reason"] = result["waiting"][lane["lane"]]
            else:
                lane.pop("wait_reason", None)
        launched: list[dict[str, Any]] = []
        if refill and not dry_run:
            by_id = {lane["lane"]: lane for lane in queue["lanes"]}
            for lane_id in result["launch"]:
                lane = by_id[lane_id]
                # The queue's config reaches the launcher on the lane it launches.
                config = lane_config(lane, queue)
                launch = {**lane, "config": config} if config else lane
                handle = dict(launcher(launch, queue_path))
                lane["state"] = "running"
                lane["launched_at"] = now_iso()
                if isinstance(handle.get("pid"), int):
                    lane["runner_pid"] = handle["pid"]
                for stale in ("exit_status", "exited_at"):
                    lane.pop(stale, None)
                launched.append({"lane": lane_id, **handle})
        queue["updated_at"] = now_iso()
        save_queue(queue_path, queue)
    still_idle = result["idle_capacity"] and len(launched) < min(
        result["free"], len(result["ready"])
    )
    result.update(
        {
            "queue": str(queue_path),
            "exited": exited,
            "exit_status": status,
            "refilled": refill and not dry_run,
            "launched": launched,
            "released": [{"lane": lane, "pid": pid} for lane, pid in released],
            "idle_lines": idle_capacity_lines(result, queue_path) if still_idle else [],
        }
    )
    return result


def on_container_exit(status: str, environ: Mapping[str, str] | None = None) -> dict | None:
    """The runner's exit hook: record the exit and refill when launched from a queue."""
    env = os.environ if environ is None else environ
    queue = env.get(QUEUE_ENV)
    if not queue:
        return None
    return fill(Path(queue), exited=env.get(LANE_ENV) or None, status=status)


# Qualification run; removed before this merges (see #2410).
