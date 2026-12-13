"""The worker process the controller launched for an attempt, and who descends from it.

Ledger A5 (#1443). The session-debt Stop gate may defer to the controller only
inside a genuine PEC worker. Files and digests alone cannot prove that: every
one of them sits at a path the window's environment names and can be copied,
re-pointed and re-digested by any process of the same user. What such a process
cannot do is become a descendant of a process the controller started.

So the controller records, at launch, the worker process it started for the
attempt -- its PID and its kernel start time -- beside that attempt's grant
receipt, together with the workspace, worktree, task, attempt and authority
digest it was started for. ``launched_ancestor`` then holds only when:

* the record names exactly the authority being verified (a record copied with
  its workspace, or left over from another attempt, names something else), and
* a strict ancestor of the calling process has that PID **and** that start time
  (a recycled PID has a different start time), and
* that ancestor was started as the worker the provider launches (A5b): its
  ``/proc/<pid>/environ`` -- the environment it was exec'd with, which no
  running session can change for its ancestor -- carries
  ``L9_AUTONOMY_AUTHORITY_DIGEST`` equal to the grant's, and its cmdline carries
  the ``--settings`` the provider launches with, registering this checkout's
  ``worker_effect_hook.py``.

A record a session rewrites to name one of its own ancestors therefore fails:
that ancestor was not started with this grant's digest and settings.

The process table is read from ``/proc``. Where it cannot be read, nothing is
an ancestor: the gate fails closed and keeps blocking, never defers.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

RECORD_SCHEMA = "l9.pec.worker-process.v1"
_PROC = Path("/proc")
#: Deep enough for any hook chain (hook <- sh <- launcher <- claude <- node ...),
#: bounded so a corrupt table cannot loop.
_MAX_DEPTH = 64
DIGEST_VARIABLE = "L9_AUTONOMY_AUTHORITY_DIGEST"
#: Repository-relative path of the effect hook the provider's ``--settings`` registers.
WORKER_EFFECT_HOOK = (
    "environment/program-execution/integrations/autonomy-control-plane/worker_effect_hook.py"
)


def _stat_fields(pid: int) -> list[str] | None:
    """``/proc/<pid>/stat`` fields after the command name, or None."""
    try:
        raw = (_PROC / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    _, sep, rest = raw.rpartition(")")
    if not sep:
        return None
    fields = rest.split()
    # rest starts at field 3 (state); field 4 is ppid, field 22 is starttime.
    return fields if len(fields) >= 20 else None


def _ps_field(pid: int, field: str) -> str | None:
    """One ``ps`` field for ``pid``, used where ``/proc`` is absent."""
    try:
        raw = subprocess.check_output(
            ["ps", "-o", f"{field}=", "-p", str(pid)],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return raw or None


def process_start(pid: int) -> str | None:
    """The kernel start time of ``pid`` (clock ticks since boot), or None."""
    fields = _stat_fields(pid)
    if fields is not None:
        return fields[19]
    if _PROC.is_dir():
        return None
    return _ps_field(pid, "lstart")


def parent_pid(pid: int) -> int | None:
    fields = _stat_fields(pid)
    if fields is not None:
        try:
            return int(fields[1])
        except ValueError:
            return None
    if _PROC.is_dir():
        return None
    raw = _ps_field(pid, "ppid")
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _proc_strings(pid: int, name: str) -> list[str] | None:
    """A NUL-separated ``/proc/<pid>/<name>`` file, or None when unreadable."""
    try:
        raw = (_PROC / str(pid) / name).read_bytes()
    except OSError:
        return None
    return [item.decode("utf-8", errors="replace") for item in raw.split(b"\0") if item]


def launched_environment(pid: int) -> dict[str, str] | None:
    """The environment ``pid`` was started with, or None when unreadable."""
    items = _proc_strings(pid, "environ")
    if items is None:
        return None
    environment: dict[str, str] = {}
    for item in items:
        key, sep, value = item.partition("=")
        if sep:
            environment[key] = value
    return environment


def _settings_register_hook(settings: str, hook: Path) -> bool:
    """Whether a ``--settings`` value registers ``hook`` as a PreToolUse command."""
    try:
        parsed = json.loads(settings)
        groups = parsed["hooks"]["PreToolUse"]
        commands = [
            str(entry["command"])
            for group in groups
            for entry in group.get("hooks", [])
            if isinstance(entry, dict) and "command" in entry
        ]
    except (TypeError, KeyError, ValueError, AttributeError):
        return False
    for command in commands:
        try:
            words = shlex.split(command)
        except ValueError:
            continue
        if any(Path(word).resolve() == hook for word in words if word.endswith(".py")):
            return True
    return False


def launched_as_worker(pid: int, authority: Mapping[str, Any]) -> bool:
    """Whether ``pid`` was started as the worker for this grant (A5b).

    Its exec-time environment names this grant's digest, and its command line
    carries the provider's ``--settings`` registering this checkout's effect
    hook. Unreadable ``/proc`` is False: fail closed.
    """
    environment = launched_environment(pid)
    if environment is None:
        return False
    digest = str(authority.get("authority_digest") or "")
    if not digest or environment.get(DIGEST_VARIABLE) != digest:
        return False
    argv = _proc_strings(pid, "cmdline")
    if not argv:
        return False
    hook = (Path(str(authority["repository_root"])) / WORKER_EFFECT_HOOK).resolve()
    return any(
        flag == "--settings" and _settings_register_hook(value, hook)
        for flag, value in zip(argv, argv[1:], strict=False)
    )


def record_path(workspace: str, task_id: str, attempt_number: int) -> Path:
    """Beside the attempt's grant receipt (``worker_effect_hook._receipt_path``)."""
    safe_task = re.sub(r"[^a-zA-Z0-9._-]+", "-", task_id).strip("-") or "task"
    return (
        Path(workspace).resolve()
        / "runtime"
        / "autonomy-grants"
        / f"{safe_task}.attempt-{attempt_number:03d}.worker.json"
    )


def _binding(authority: Mapping[str, Any]) -> dict[str, Any]:
    """What a record must name to belong to this authority."""
    parent = authority.get("program_parent") or {}
    worktree = parent.get("worktree") if isinstance(parent, Mapping) else None
    if not worktree:
        raise ValueError("WORKER_RECORD_UNBOUND: the authority names no leased worktree")
    return {
        "workspace": str(Path(str(authority["workspace"])).resolve()),
        "worktree": str(Path(str(worktree)).resolve()),
        "task_id": str(authority["task_id"]),
        "attempt_number": int(authority["attempt_number"]),
        "authority_digest": str(authority["authority_digest"]),
    }


def record_worker_process(authority: Mapping[str, Any], pid: int) -> Path:
    """Record the process the controller just started for this attempt.

    Called by the controller's provider immediately after it starts the worker,
    before the worker can reach a Stop hook. Raises when the process cannot be
    identified, so a launch that cannot be recorded is visible, not silent.
    """
    start = process_start(pid)
    if start is None:
        raise OSError(f"WORKER_PROCESS_UNREADABLE: cannot read the start time of pid {pid}")
    binding = _binding(authority)
    path = record_path(binding["workspace"], binding["task_id"], binding["attempt_number"])
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": RECORD_SCHEMA, "pid": pid, "start_time": start, **binding}
    staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    staging.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    os.replace(staging, path)
    return path


def launched_ancestor(authority: Mapping[str, Any], *, start_pid: int | None = None) -> int | None:
    """The recorded worker PID if it is a strict ancestor of ``start_pid``, else None.

    ``start_pid`` defaults to this process; only its ancestors count, never the
    process itself.
    """
    try:
        binding = _binding(authority)
        path = record_path(binding["workspace"], binding["task_id"], binding["attempt_number"])
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("schema") != RECORD_SCHEMA:
            return None
        if any(record.get(key) != value for key, value in binding.items()):
            return None
        pid = int(record["pid"])
        start = str(record["start_time"])
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        return None
    current = parent_pid(os.getpid() if start_pid is None else start_pid)
    for _ in range(_MAX_DEPTH):
        if current is None or current <= 0:
            return None
        if current == pid:
            if process_start(pid) != start:
                return None
            try:
                return pid if launched_as_worker(pid, authority) else None
            except (KeyError, TypeError, ValueError, OSError):
                return None
        current = parent_pid(current)
    return None
