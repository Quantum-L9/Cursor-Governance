#!/usr/bin/env python3
"""Legacy direct-worker compatibility shim.

The live `make campaign` path executes through Peer Execution Core. This module
is retained only for deterministic embedding/tests that intentionally own the
write seam; it is not a canonical production dispatcher.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

WORKER_COMMAND_ENV = "L9_PE_WORKER_CMD"
#: A contract task id becomes a file name and an argv element: letters, digits,
#: ".", "_" and "-", starting alphanumeric, so it can be neither an option nor a path.
TASK_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
WORKER_TIMEOUT_ENV = "L9_PE_WORKER_TIMEOUT_S"
DEFAULT_WORKER_TIMEOUT_S = 1800
INSPECTION_KINDS = {"analysis", "inspection", "decision", "program_control", "review"}


class WorkerError(RuntimeError):
    pass


@dataclass(frozen=True)
class WorkerOutcome:
    invoked: bool
    changed: bool
    reason: str
    duration_s: float = 0.0
    exit_code: int | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "invoked": self.invoked,
            "changed": self.changed,
            "reason": self.reason,
            "duration_s": round(self.duration_s, 3),
            "exit_code": self.exit_code,
            "detail": self.detail[-2000:],
        }


def is_inspection_only(task: dict[str, Any]) -> bool:
    """True when verifying an unmodified worktree is the task's actual intent."""
    return str(task.get("execution_kind") or "").strip().lower() in INSPECTION_KINDS


def worktree_already_implements(worktree: Path, contract: dict[str, Any]) -> bool:
    """True when cursor-foreground (or any prior worker) already mutated this tree.

    L9_PE_WORKER_CMD is a subprocess adapter. The bound Cursor peer is this
    session, so a tree that already diverged from base_sha is work done, not
    an unmodified implementation defect.
    """
    base = str(contract.get("base_sha") or "").strip()
    head = subprocess.run(
        ["git", "-C", str(worktree), "rev-parse", "HEAD"],
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    dirty = subprocess.run(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "--untracked-files=all"],
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
    )
    if dirty.returncode == 0 and dirty.stdout.strip():
        return True
    current = (head.stdout or "").strip()
    return bool(base and current and current != base)


def worktree_fingerprint(worktree: Path) -> str:
    """Cheap signal for 'did anything change here', tracked or not."""
    status = subprocess.run(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "--untracked-files=all"],
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
    )
    head = subprocess.run(
        ["git", "-C", str(worktree), "rev-parse", "HEAD"],
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    return f"{head.stdout.strip()}|{status.stdout.strip()}"


def render_worker_brief(task: dict[str, Any], contract: dict[str, Any], worktree: Path) -> str:
    """A concise brief a worker can act on without reading the whole blueprint."""
    writable = [str(path) for path in (contract.get("writable_paths") or []) if path]
    commands = [str(item) for item in (contract.get("validation_commands") or []) if item]
    acceptance = task.get("acceptance") or []
    lines = [
        f"# {task.get('id')} — {task.get('title') or task.get('id')}",
        "",
        f"Worktree: {worktree}",
        f"Base SHA: {contract.get('base_sha')}",
        "",
        "## Objective",
        str(task.get("objective") or "").strip() or "(none declared)",
        "",
        "## Writable paths (nothing outside this list)",
        *([f"- {path}" for path in writable] or ["- (none declared)"]),
        "",
        "## Done when these pass",
        *([f"- `{command}`" for command in commands] or ["- (no executable validation declared)"]),
    ]
    if acceptance:
        lines += ["", "## Acceptance"]
        lines += [
            f"- {item.get('statement') if isinstance(item, dict) else item}" for item in acceptance
        ]
    lines += _prior_attempt_lines(contract.get("prior_attempt_evidence"))
    return "\n".join(lines) + "\n"


def _prior_attempt_lines(evidence: Any) -> list[str]:
    """The Rendered Contract's prior-attempt evidence, for a retry (#1451)."""
    if not isinstance(evidence, dict):
        return []
    lines = ["", "## Prior attempt evidence (this is a retry)"]
    if evidence.get("status") != "AVAILABLE":
        return [*lines, f"- UNAVAILABLE: {evidence.get('reason') or 'not recorded'}"]
    lines.append(
        f"- attempt {evidence.get('attempt_number')}: verdict {evidence.get('verdict')}, "
        f"evidence `{evidence.get('evidence_id')}`, receipt `{evidence.get('receipt_digest')}`"
    )
    lines += [
        f"- gate `{name}`: {value}" for name, value in (evidence.get("failing_gates") or {}).items()
    ]
    for item in evidence.get("failing_validations") or []:
        lines.append(
            f"- `{item.get('command')}`: {item.get('status')} (exit {item.get('exit_code')})"
        )
        tail = str(item.get("stderr_tail") or item.get("stdout_tail") or "").strip()
        if tail:
            lines += ["  ```", *[f"  {row}" for row in tail.splitlines()], "  ```"]
    return lines


def worker_argv(command: str, *, task_id: str, worktree: Path, brief: Path) -> list[str]:
    """Expand the configured worker command template.

    Placeholders keep the operator's command shape intact instead of imposing a
    calling convention: {task_id}, {worktree}, {brief}.

    The template is split into argv *before* substitution, so a value carrying
    quotes or spaces stays one argument instead of becoming extra ones.
    """
    fields = {"task_id": task_id, "worktree": str(worktree), "brief": str(brief)}
    for name, value in fields.items():
        # Defence in depth: a substituted value that starts with "-" would reach
        # the worker as an option even though it stays one argument.
        if value.startswith("-"):
            raise WorkerError(
                f"refusing to pass {name} {value!r} to the worker: it starts with '-'"
            )
    argv = [token.format(**fields) for token in shlex.split(command)]
    if not argv:
        raise WorkerError(f"{WORKER_COMMAND_ENV} expands to an empty command: {command!r}")
    resolved = shutil.which(argv[0], path=os.environ.get("PATH"))
    if resolved is None:
        raise WorkerError(
            f"{WORKER_COMMAND_ENV} names a worker that is not executable on PATH: {argv[0]!r}"
        )
    return [resolved, *argv[1:]]


def validated_task_id(raw: object) -> str:
    """Return the contract task id, or raise WorkerError when it is not a plain id.

    The id comes from campaign contract data, not operator configuration, and is
    used both as a file name under runtime/worker and as a worker argument.
    """
    task_id = str(raw or "TASK")
    if TASK_ID_PATTERN.fullmatch(task_id) is None or ".." in task_id:
        raise WorkerError(
            f"contract task id {task_id!r} is not a plain id "
            "(letters, digits, '.', '_', '-'; starting alphanumeric; no '..')"
        )
    return task_id


def configured_worker_command() -> str:
    """The operator's worker command template from the environment ("" when unset)."""
    return os.environ.get(WORKER_COMMAND_ENV, "").strip()


#: Seconds of task lease a worker must leave unused (lane P-LEASE). The worker's
#: window is capped at the remaining lease minus this margin, so it ends -- and
#: its claim is recorded -- before the lease it runs under expires; past that
#: point every effect is refused with PROGRAM_PARENT_EXPIRED.
LEASE_SAFETY_MARGIN_S = 120


class LeaseExhausted(WorkerError):
    """The task lease has too little time left to dispatch a worker at all."""


def lease_capped_timeout_s(
    timeout_s: int,
    lease_expires_at: str | None,
    *,
    now: Any = None,
    margin_s: int = LEASE_SAFETY_MARGIN_S,
) -> int:
    """The worker timeout capped so the worker never outlives its task lease.

    Lower-only: the result is ``min(timeout_s, remaining lease - margin)`` and is
    never above ``timeout_s``; the lease itself is not touched. With no lease
    expiry known, ``timeout_s`` is returned unchanged. A lease whose remaining
    time is not above the margin raises ``LeaseExhausted`` naming the lease: the
    task fails closed before dispatch rather than starting a worker that the
    lease will cut off.
    """
    from datetime import UTC, datetime  # noqa: PLC0415

    if not lease_expires_at:
        return int(timeout_s)
    try:
        expires = datetime.fromisoformat(str(lease_expires_at).replace("Z", "+00:00"))
    except ValueError as exc:
        raise LeaseExhausted(
            f"LEASE_EXHAUSTED: the task lease expiry {lease_expires_at!r} is unreadable"
        ) from exc
    if expires.tzinfo is None:
        raise LeaseExhausted(
            f"LEASE_EXHAUSTED: the task lease expiry {lease_expires_at!r} has no timezone"
        )
    current = now if now is not None else datetime.now(UTC)
    remaining = (expires - current).total_seconds()
    if remaining <= margin_s:
        raise LeaseExhausted(
            f"LEASE_EXHAUSTED: the task lease expires at {lease_expires_at} "
            f"({max(0, int(remaining))}s left), not more than the {margin_s}s safety "
            "margin; no worker is dispatched"
        )
    return max(1, min(int(timeout_s), int(remaining - margin_s)))


def task_lease_expires_at(workspace: Path, task_id: str) -> str | None:
    """When the task lease the worker runs under expires, from the task's grant receipt.

    The grant receipt records the Program parent -- the Controller's task lease --
    whose expiry is exactly what PROGRAM_PARENT_EXPIRED is judged against. None
    when the task has no grant receipt (no root autonomy), so nothing is capped.
    """
    import importlib.util  # noqa: PLC0415

    grant_path = (
        Path(__file__).resolve().parents[1] / "integrations/autonomy-control-plane/grant.py"
    )
    spec = importlib.util.spec_from_file_location("pe_worker_grant", grant_path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _generation, receipt = module.latest_grant_receipt(workspace, task_id)
    parent = (receipt or {}).get("program_parent") or {}
    expires = parent.get("expires_at") if isinstance(parent, dict) else None
    return str(expires) if expires else None


def worker_timeout_s(workspace: Path, task_id: str, *, lease_expires_at: str | None = None) -> int:
    """The worker's cap: the task's declared dispatch_seconds, else the default.

    The declared value was checked against the registry ceiling when the
    campaign resolved its budgets. `L9_PE_WORKER_TIMEOUT_S` may only lower the
    cap, never raise it past the declared or default value: it is not a way
    around the ceiling. A malformed override is refused, not ignored. The cap is
    then held under the task lease (``lease_capped_timeout_s``), lower-only.
    """
    return lease_capped_timeout_s(_configured_timeout_s(workspace, task_id), lease_expires_at)


def _configured_timeout_s(workspace: Path, task_id: str) -> int:
    """The declared or default cap, lowered by `L9_PE_WORKER_TIMEOUT_S` when set."""
    pe_root = Path(__file__).resolve().parents[1]
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    from peer_execution.imports import pe_script  # noqa: PLC0415

    declared = pe_script("provider_loader").task_budgets(workspace, task_id)
    cap = int(declared.get("dispatch_seconds", DEFAULT_WORKER_TIMEOUT_S))
    raw = os.environ.get(WORKER_TIMEOUT_ENV, "").strip()
    if not raw:
        return cap
    try:
        override = int(raw)
    except ValueError:
        override = 0
    if override <= 0:
        raise WorkerError(f"{WORKER_TIMEOUT_ENV}={raw!r} is not a positive integer")
    return min(override, cap)


def invoke_worker(
    task: dict[str, Any],
    contract: dict[str, Any],
    worktree: Path,
    *,
    workspace: Path,
    command: str | None = None,
    env: dict[str, str] | None = None,
) -> WorkerOutcome:
    """Hand the task to a worker and report whether the worktree changed.

    Returns rather than raises for "no worker configured": the caller decides
    whether an untouched worktree is a defect for this task kind.
    """
    task_id = validated_task_id(task.get("id"))
    brief_path = workspace / "runtime" / "worker" / f"{task_id}.BRIEF.md"
    brief_path.parent.mkdir(parents=True, exist_ok=True)
    brief_path.write_text(render_worker_brief(task, contract, worktree), encoding="utf-8")

    configured = command if command is not None else configured_worker_command()
    if not configured:
        if worktree_already_implements(worktree, contract):
            return WorkerOutcome(
                invoked=False,
                changed=True,
                reason="worktree_already_modified",
                detail=f"brief written to {brief_path}; worktree already diverged from base",
            )
        return WorkerOutcome(
            invoked=False,
            changed=False,
            reason="no_worker_configured",
            detail=f"brief written to {brief_path}",
        )

    argv = worker_argv(configured, task_id=task_id, worktree=worktree, brief=brief_path)
    child_env = dict(os.environ if env is None else env)
    child_env.update(
        {
            "L9_PE_TASK_ID": task_id,
            "L9_PE_WORKTREE": str(worktree),
            "L9_PE_BRIEF": str(brief_path),
            "L9_PE_CONTRACT": json.dumps(contract, sort_keys=True),
        }
    )
    timeout = worker_timeout_s(
        workspace, task_id, lease_expires_at=task_lease_expires_at(workspace, task_id)
    )
    before = worktree_fingerprint(worktree)
    started = time.monotonic()
    try:
        # argv form, no shell; argv[0] is PATH-resolved and interpolated values
        # cannot split into extra arguments. The command itself is operator
        # configuration: whoever sets it already controls this process.
        completed = subprocess.run(  # noqa: S603
            argv,
            cwd=str(worktree),
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
            env=child_env,
        )
    except subprocess.TimeoutExpired:
        return WorkerOutcome(
            invoked=True,
            changed=worktree_fingerprint(worktree) != before,
            reason="worker_timeout",
            duration_s=time.monotonic() - started,
            exit_code=124,
            detail=f"worker exceeded {timeout}s",
        )
    duration = time.monotonic() - started
    changed = worktree_fingerprint(worktree) != before
    detail = ((completed.stdout or "") + (completed.stderr or "")).strip()
    if completed.returncode != 0:
        return WorkerOutcome(
            invoked=True,
            changed=changed,
            reason="worker_failed",
            duration_s=duration,
            exit_code=completed.returncode,
            detail=detail,
        )
    return WorkerOutcome(
        invoked=True,
        changed=changed,
        reason="worker_completed" if changed else "worker_made_no_change",
        duration_s=duration,
        exit_code=0,
        detail=detail,
    )


def unexecuted_task_message(task: dict[str, Any], outcome: WorkerOutcome, worktree: Path) -> str:
    """Say why an implementation task reached verification with no work done."""
    task_id = str(task.get("id") or "TASK")
    if not outcome.invoked:
        return (
            f"{task_id} is an implementation task ({task.get('execution_kind')}) but no worker "
            f"is configured, so its worktree at {worktree} is unmodified. Verifying it now would "
            "certify zero implementation. Set "
            f"{WORKER_COMMAND_ENV} to a command template (placeholders: {{task_id}}, "
            "{worktree}, {brief}), or declare the task as an inspection kind if verifying an "
            f"unmodified tree is the intent. Worker brief: {outcome.detail}. Retry is safe."
        )
    if outcome.reason == "worker_failed":
        return (
            f"{task_id} worker exited {outcome.exit_code} after {outcome.duration_s:.1f}s "
            f"in {worktree}. Expected: worker edits the declared writable paths and exits 0. "
            f"Worker output tail: {outcome.detail[-800:]}. Retry is safe after the worker is fixed."
        )
    return (
        f"{task_id} worker ran for {outcome.duration_s:.1f}s and exited 0 but changed nothing in "
        f"{worktree}. Either the task is already satisfied at this base — in which case declare it "
        "as an inspection kind — or the worker did not receive the brief."
    )
