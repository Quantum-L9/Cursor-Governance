"""Read-only canonical Program parent authority for subordinate root leases.

Program Execution Controller (PEC) is the sole owner of Program state. A root
autonomy lease issued for a Program task is *subordinate*: it exists only while
the Program parent lease that justifies it is live, and it may never outlive it.

This module is the one place that reads that parent state. It is deliberately
read-only:

* every call re-reads the canonical PEC SQLite state, so a caller can never act
  on a cached parent that was revoked a second ago;
* the connection is opened read-only (``mode=ro``, or ``PRAGMA query_only`` when
  the URI form is unavailable), so a defect here cannot create or mutate
  Program truth;
* no Program transition is ever performed, requested, or implied.

A workspace without a canonical PEC state database is reported as *unbound*
rather than silently treated as live: the caller records `bound: false` in its
authority evidence instead of claiming a parent it never read.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

#: Canonical PEC durable state, relative to the Program workspace.
PROGRAM_STATE_RELATIVE = Path("runtime") / "state.sqlite"

#: Task runtime states in which a Program parent may carry live work authority.
#: COMPLETED/FAILED/STALE/CANCELLED are terminal for the attempt and therefore
#: never authorize a subordinate effect.
LIVE_TASK_STATES = frozenset(
    {
        "LEASED",
        "PREPARED",
        "CONTRACTED",
        "EXECUTING",
        "SUBMITTED",
        "VERIFYING",
    }
)


class ProgramAuthorityError(RuntimeError):
    """The canonical Program parent does not authorize this subordinate."""


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


@dataclass(frozen=True)
class ProgramParent:
    """One immutable read of the canonical Program parent for a task."""

    workspace: str
    task_id: str
    bound: bool
    runtime_state: str | None = None
    lease_id: str | None = None
    lease_active: bool = False
    base_sha: str | None = None
    branch: str | None = None
    worktree: str | None = None
    contract_digest: str | None = None
    expires_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace": self.workspace,
            "task_id": self.task_id,
            "bound": self.bound,
            "runtime_state": self.runtime_state,
            "lease_id": self.lease_id,
            "lease_active": self.lease_active,
            "base_sha": self.base_sha,
            "branch": self.branch,
            "worktree": self.worktree,
            "contract_digest": self.contract_digest,
            "expires_at": self.expires_at,
        }

    def remaining_seconds(self, *, now: datetime | None = None) -> float | None:
        """Seconds of parent authority left, or None when no expiry is bound."""
        expiry = _parse_timestamp(self.expires_at)
        if expiry is None:
            return None
        moment = now or datetime.now(tz=UTC)
        return (expiry - moment).total_seconds()


class ProgramAuthorityVerifier:
    """Read-only resolver for the canonical PEC parent of one Program task."""

    def __init__(self, workspace: str | Path) -> None:
        self.workspace = Path(workspace).expanduser().resolve()

    @property
    def state_path(self) -> Path:
        return self.workspace / PROGRAM_STATE_RELATIVE

    def is_bound(self) -> bool:
        """Whether this workspace carries canonical PEC durable state."""
        return self.state_path.is_file()

    def resolve_parent(self, contract: Mapping[str, Any]) -> ProgramParent:
        """Read the canonical parent for one rendered contract. Never cached."""
        task_id = _text(contract.get("task_id") or contract.get("id")) or "task"
        if not self.is_bound():
            return ProgramParent(
                workspace=str(self.workspace),
                task_id=task_id,
                bound=False,
                base_sha=_text(contract.get("base_sha")),
                branch=_text(contract.get("branch")),
                worktree=_text(contract.get("worktree")),
                contract_digest=_text(contract.get("contract_digest")),
                lease_id=_text(contract.get("lease_id")),
            )
        connection = self._connect()
        try:
            task_row = connection.execute(
                "SELECT runtime_state, base_sha, branch, worktree, lease_id, "
                "rendered_contract_digest FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
            lease_row = connection.execute(
                "SELECT lease_id, base_sha, branch, worktree, contract_digest, expires_at, active "
                "FROM leases WHERE task_id = ? AND active = 1",
                (task_id,),
            ).fetchone()
        finally:
            connection.close()
        if task_row is None:
            raise ProgramAuthorityError(
                f"PROGRAM_PARENT_UNKNOWN: canonical Program state has no task {task_id!r}"
            )
        # The active lease is the live parent binding; the task row is the
        # fallback for a task whose lease has already been released.
        source = lease_row if lease_row is not None else task_row
        return ProgramParent(
            workspace=str(self.workspace),
            task_id=task_id,
            bound=True,
            runtime_state=_text(task_row["runtime_state"]),
            lease_id=_text(lease_row["lease_id"]) if lease_row is not None else None,
            lease_active=lease_row is not None,
            base_sha=_text(source["base_sha"]),
            branch=_text(source["branch"]),
            worktree=_text(source["worktree"]),
            contract_digest=_text(
                (lease_row["contract_digest"] if lease_row is not None else None)
                or task_row["rendered_contract_digest"]
            ),
            expires_at=_text(lease_row["expires_at"]) if lease_row is not None else None,
        )

    def require_live_parent(
        self,
        contract: Mapping[str, Any],
        *,
        now: datetime | None = None,
    ) -> ProgramParent:
        """Resolve the parent and fail closed unless it is live and matching.

        An unbound workspace carries no canonical parent to contradict, so the
        contract's own binding is returned as-is. Every bound parent must be in
        a live runtime state, hold an active unexpired lease, and match the
        contract's lease/base/contract binding where the contract declares one.
        """
        parent = self.resolve_parent(contract)
        if not parent.bound:
            return parent
        if parent.runtime_state not in LIVE_TASK_STATES:
            raise ProgramAuthorityError(
                "PROGRAM_PARENT_NOT_LIVE: task "
                f"{parent.task_id!r} runtime_state={parent.runtime_state!r}"
            )
        if not parent.lease_active or not parent.lease_id:
            raise ProgramAuthorityError(
                f"PROGRAM_PARENT_LEASE_INACTIVE: task {parent.task_id!r} has no active lease"
            )
        declared_lease = _text(contract.get("lease_id"))
        if declared_lease and declared_lease != parent.lease_id:
            raise ProgramAuthorityError(
                "PROGRAM_PARENT_LEASE_DRIFT: contract lease "
                f"{declared_lease!r} != active lease {parent.lease_id!r}"
            )
        declared_base = _text(contract.get("base_sha"))
        if declared_base and parent.base_sha and declared_base != parent.base_sha:
            raise ProgramAuthorityError(
                "PROGRAM_PARENT_BASE_DRIFT: contract base "
                f"{declared_base!r} != parent base {parent.base_sha!r}"
            )
        declared_digest = _text(contract.get("contract_digest"))
        if declared_digest and parent.contract_digest and declared_digest != parent.contract_digest:
            raise ProgramAuthorityError(
                "PROGRAM_PARENT_CONTRACT_DRIFT: contract digest "
                f"{declared_digest!r} != parent digest {parent.contract_digest!r}"
            )
        remaining = parent.remaining_seconds(now=now)
        if remaining is not None and remaining <= 0:
            raise ProgramAuthorityError(
                f"PROGRAM_PARENT_EXPIRED: task {parent.task_id!r} lease expired at "
                f"{parent.expires_at}"
            )
        return parent

    def subordinate_ttl_seconds(
        self,
        parent: ProgramParent,
        *,
        default_ttl_seconds: int,
        now: datetime | None = None,
    ) -> int:
        """Root TTL, capped so the child can never outlive the Program parent."""
        if default_ttl_seconds <= 0:
            raise ValueError("default_ttl_seconds must be positive")
        remaining = parent.remaining_seconds(now=now)
        if remaining is None:
            return int(default_ttl_seconds)
        bounded = int(remaining)
        if bounded <= 0:
            raise ProgramAuthorityError(
                f"PROGRAM_PARENT_EXPIRED: task {parent.task_id!r} has no remaining authority"
            )
        return max(1, min(int(default_ttl_seconds), bounded))

    def parent_from_authority(self, authority: Mapping[str, Any]) -> ProgramParent:
        """The live parent for an authority sidecar, checked against its record.

        The sidecar records the parent the grant was issued beneath. This
        re-reads canonical state and refuses any drift from that record, so an
        effect can never run under an authority whose parent has been replaced,
        re-leased, re-based, or re-rendered since the grant.
        """
        recorded = dict(authority.get("program_parent") or {})
        binding = {
            "task_id": authority.get("task_id") or recorded.get("task_id"),
            "lease_id": recorded.get("lease_id"),
            "base_sha": recorded.get("base_sha"),
            "branch": recorded.get("branch"),
            "contract_digest": recorded.get("contract_digest"),
            "worktree": recorded.get("worktree"),
        }
        recorded_workspace = _text(recorded.get("workspace"))
        if recorded_workspace and recorded_workspace != str(self.workspace):
            raise ProgramAuthorityError(
                "PROGRAM_PARENT_WORKSPACE_DRIFT: authority workspace "
                f"{recorded_workspace!r} != {str(self.workspace)!r}"
            )
        parent = self.require_live_parent(binding)
        if bool(recorded.get("bound")) and not parent.bound:
            raise ProgramAuthorityError(
                "PROGRAM_PARENT_UNBOUND: canonical Program state disappeared for task "
                f"{parent.task_id!r}"
            )
        for field_name in ("branch", "worktree"):
            declared = _text(recorded.get(field_name))
            actual = _text(getattr(parent, field_name))
            if declared and actual and declared != actual:
                raise ProgramAuthorityError(
                    f"PROGRAM_PARENT_{field_name.upper()}_DRIFT: authority "
                    f"{declared!r} != parent {actual!r}"
                )
        return parent

    def require_not_halted(self) -> None:
        """Refuse while the Controller's own record says this campaign is halted.

        The record is the ``global_halt`` entry `pec halt` and `pec resume`
        write. It is read again for every action and every grant. Only a stored
        ``false`` lets work go on: a record that is missing or cannot be read
        refuses. An unbound workspace has no record; its callers refuse it.
        """
        if not self.is_bound():
            return
        try:
            connection = self._connect()
            try:
                row = connection.execute(
                    "SELECT value FROM meta WHERE key = 'global_halt'"
                ).fetchone()
            finally:
                connection.close()
            halted = None if row is None else json.loads(row["value"])
        except (sqlite3.Error, ValueError, TypeError) as exc:
            raise ProgramAuthorityError(
                f"PROGRAM_HALT_UNREADABLE: cannot read the halt record of {self.workspace}: {exc}"
            ) from exc
        if halted is True:
            raise ProgramAuthorityError(
                f"PROGRAM_HALTED: the campaign at {self.workspace} is halted; "
                "nothing is authorized until `pec resume`"
            )
        if halted is not False:
            raise ProgramAuthorityError(
                f"PROGRAM_HALT_UNREADABLE: {self.workspace} has no usable halt record"
            )

    def _connect(self) -> sqlite3.Connection:
        """A connection that cannot write, whichever SQLite build is present."""
        path = self.state_path
        try:
            connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        except sqlite3.OperationalError:
            # A build without URI filenames still gets a query-only handle: the
            # point is that this module never writes Program truth.
            connection = sqlite3.connect(str(path))
            connection.execute("PRAGMA query_only = ON")
        connection.row_factory = sqlite3.Row
        return connection


# ---------------------------------------------------------------------------
# Effect authorization
#
# Everything above answers "is the Program parent live?". Everything below is
# the single PE-to-root authorizer for one *effect*: the worker is about to run
# a tool, and nothing may reach the filesystem until the root gateway has
# allowed that exact capability on that exact resource under this task's
# subordinate lease.
# ---------------------------------------------------------------------------

#: Tools whose argument is a shell command rather than a path.
SHELL_TOOLS = frozenset({"Bash", "Shell", "run_terminal_cmd"})

#: The longest shell command a decision records (lane P1-B, E4).
RECORDED_COMMAND_LIMIT = 512
_REDACTOR: Any = None


def recorded_shell_command(command: object) -> str | None:
    """A shell command as a decision may record it: secret-redacted, head-capped.

    Redaction is the adapters' existing `redacted_excerpt`, never a private
    copy of its patterns. When that redactor cannot be loaded nothing is
    recorded: an unredacted command is never stored.
    """
    import importlib.util  # noqa: PLC0415 -- local, so this lane leaves the import block alone

    global _REDACTOR
    if not isinstance(command, str) or not command.strip():
        return None
    if _REDACTOR is None:
        path = Path(__file__).resolve().parents[2] / "adapters" / "claude-code" / "excerpts.py"
        try:
            spec = importlib.util.spec_from_file_location("pe_effect_command_redaction", path)
            if spec is None or spec.loader is None:
                return None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _REDACTOR = module.redacted_excerpt
        except (OSError, ImportError, AttributeError, SyntaxError):
            return None
    redacted = _REDACTOR(command, limit=len(command) + 1)
    if not redacted:
        return None
    if len(redacted) > RECORDED_COMMAND_LIMIT:
        return redacted[: RECORDED_COMMAND_LIMIT - 1] + "…"
    return redacted


#: Capabilities the gateway resolves against a repository-relative path.
PATH_CAPABILITY_PREFIXES = ("repository.", "file.", "git.diff")

#: The only capabilities a worker window may exercise as an effect. Everything
#: a worker legitimately does inside its worktree is one of these. Root-side
#: terminalization (`artifact.*`), Controller-owned transitions and every
#: publication capability are never a worker tool call, so a tool that maps to
#: any other capability is refused here -- before the gateway is asked -- even
#: when the subordinate lease happens to hold that capability. A non-path
#: capability would also skip the gateway's path confinement, which is exactly
#: how a worker used to name `artifact.write_execution_result` on a `Write` and
#: be allowed to write outside its worktree.
WORKER_EFFECT_CAPABILITIES = frozenset(
    {
        "repository.read",
        "repository.search",
        "repository.write_scoped",
        "git.diff",
        "test.run",
    }
)

# Authorization phases recorded in a gateway decision's metadata. This module
# owns the vocabulary because it is the one loaded standalone by the live
# PreToolUse hook; `grant.py` imports these rather than restating them.
#
# Both phases are genuine gateway decisions under the same subordinate lease,
# so only the caller can tell them apart:
#
# * `effect` -- taken here, immediately before a real tool call.
# * `grant_probe` -- taken by `grant.py` while issuing the lease, to prove it
#   holds the capability it claims. No effect follows it.
#
# Mediation coverage counts only `effect`. Letting a `grant_probe` satisfy it
# would mean one probe on the task's first writable path silently vouching for
# every unmediated write a provider then made to that path.
#: Capabilities a worker may exercise inside its task-private scratch (P1-F):
#: reading and writing files there, nothing else.
SCRATCH_CAPABILITIES = frozenset({"repository.read", "repository.write_scoped"})

AUTHORIZATION_PHASE_EFFECT = "effect"
AUTHORIZATION_PHASE_GRANT_PROBE = "grant_probe"


@dataclass(frozen=True)
class EffectDecision:
    """One root authorization verdict for one worker tool call."""

    allowed: bool
    code: str
    message: str
    tool_name: str
    capability: str | None = None
    resource: str | None = None
    lease_id: str | None = None
    parent: ProgramParent | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "code": self.code,
            "message": self.message,
            "tool_name": self.tool_name,
            "capability": self.capability,
            "resource": self.resource,
            "lease_id": self.lease_id,
            "program_parent": self.parent.to_dict() if self.parent is not None else None,
        }


def _ensure_import_paths() -> None:
    """Make root autonomy and Peer Execution importable from any host process.

    The hook that calls this authorizer runs from the governance clone, not
    from a Python package rooted here.
    """
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    # APPEND the subsystem and governance roots, never insert(0): `scripts` is a
    # top-level name Program Execution SHARES with the repository root, and a
    # prepend of either root decides that name for the whole host process (see
    # peer_execution.imports.pe_script). Sibling modules here have no
    # competing basename anywhere on the path, so the directory stays first.
    for candidate in (here.parents[1], here.parents[3]):
        if str(candidate) not in sys.path:
            sys.path.append(str(candidate))


def normalize_effect_resource(worktree: str | Path | None, resource: str | None) -> str:
    """One repository-relative resource for the gateway, or fail closed.

    The gateway authorizes repository-relative paths against campaign and action
    scope. A worker hands over whatever its host tool reported — usually an
    absolute path inside the task worktree. Anything that leaves the worktree,
    by absolute path, by traversal, or through a symlink, is not this task's
    resource and is refused here rather than normalized into something the
    gateway would accept.
    """
    raw = (resource or "").strip()
    if not raw:
        raise ProgramAuthorityError("RESOURCE_REQUIRED: this effect has no resource to authorize")
    if "\x00" in raw:
        raise ProgramAuthorityError("RESOURCE_INVALID: resource contains a NUL byte")
    if worktree is None or not str(worktree).strip():
        raise ProgramAuthorityError("WORKTREE_UNBOUND: no worktree to normalize this resource in")
    root = Path(str(worktree)).expanduser()
    candidate = Path(raw).expanduser()
    if candidate.is_absolute():
        try:
            relative = candidate.resolve(strict=False).relative_to(root.resolve(strict=False))
        except ValueError as exc:
            raise ProgramAuthorityError(
                f"RESOURCE_OUTSIDE_WORKTREE: absolute path {raw!r} is outside {str(root)!r}"
            ) from exc
    else:
        if ".." in candidate.parts:
            raise ProgramAuthorityError(
                f"RESOURCE_TRAVERSAL: {raw!r} traverses out of the worktree"
            )
        try:
            relative = (
                (root / candidate).resolve(strict=False).relative_to(root.resolve(strict=False))
            )
        except ValueError as exc:
            raise ProgramAuthorityError(
                f"RESOURCE_OUTSIDE_WORKTREE: {raw!r} resolves outside {str(root)!r}"
            ) from exc
    normalized = relative.as_posix()
    if not normalized or normalized == ".":
        raise ProgramAuthorityError("RESOURCE_INVALID: resource must name a path in the worktree")
    # A symlinked parent or target is an escape the resolved path already hid:
    # `resolve()` followed the link, so the check has to be on the links
    # themselves, walked from the worktree root.
    cursor = root
    for part in relative.parts[:-1]:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ProgramAuthorityError(f"RESOURCE_SYMLINK_PARENT: {str(cursor)!r} is a symlink")
    target = root / relative
    if target.is_symlink():
        raise ProgramAuthorityError(f"RESOURCE_SYMLINK: {str(target)!r} is a symlink")
    return normalized


def canonical_shell_capability(command: str, declared: tuple[str, ...] = ()) -> str:
    """`test.run`, but only for a command the canonical PE grammar admits.

    Root autonomy maps a shell tool to `test.run`. Without this check any shell
    string at all would inherit the capability a validation command was granted,
    so the existing peer_execution grammar — one operation, no substitution, no
    inline interpreter, read-only git — is what decides.

    A composite joined by `&&` (P1-F) is admitted only when every component
    passes that same grammar on its own *and* is one of the components the
    task's contract declared in `allowed_commands`. `&&` is the only operator
    split on: any other (`;`, `|`, `||`, `&`, substitution, redirect) stays
    inside a component, where the grammar refuses it.
    """
    _ensure_import_paths()
    from peer_execution.validation_command import (  # noqa: PLC0415
        ValidationCommandError,
        validate_validation_command,
    )

    parts = command.split(COMPOSITE_OPERATOR)
    if len(parts) == 1:
        try:
            validate_validation_command(command)
        except ValidationCommandError as exc:
            raise ProgramAuthorityError(f"SHELL_COMMAND_NOT_CANONICAL: {exc}") from exc
        return "test.run"
    components = declared_command_components(declared)
    for part in parts:
        component = part.strip()
        if not component:
            raise ProgramAuthorityError(
                f"SHELL_COMMAND_NOT_CANONICAL: {command!r} has an empty composite component"
            )
        try:
            validate_validation_command(component)
        except ValidationCommandError as exc:
            raise ProgramAuthorityError(
                f"SHELL_COMMAND_NOT_CANONICAL: component {component!r}: {exc}"
            ) from exc
        if component not in components:
            raise ProgramAuthorityError(
                f"SHELL_COMPONENT_UNDECLARED: {component!r} is not a component of this "
                "task's declared allowed_commands"
            )
    return "test.run"


#: The one composite operator a declared command may use (P1-F).
COMPOSITE_OPERATOR = "&&"


def declared_command_components(declared: Any) -> frozenset[str]:
    """Every exact component of a task's declared `allowed_commands`."""
    if not isinstance(declared, (list, tuple)):
        return frozenset()
    components: set[str] = set()
    for entry in declared:
        if not isinstance(entry, str):
            continue
        for part in entry.split(COMPOSITE_OPERATOR):
            if part.strip():
                components.add(part.strip())
    return frozenset(components)


#: Task-private scratch, relative to the Program workspace (P1-F).
WORKER_SCRATCH_RELATIVE = Path("runtime") / "worker-scratch"


def _scratch_part(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in value).strip(".") or "_"


def worker_scratch_path(workspace: str | Path, task_id: str, attempt_number: int) -> Path:
    """The scratch directory bound to one task attempt, from recorded authority only.

    Every input is a field of the digested grant sidecar, so the provider that
    creates the directory and the authorizer that admits writes into it derive
    the same path, and no worker-supplied value can name another one.
    """
    return (
        Path(workspace).expanduser().resolve()
        / WORKER_SCRATCH_RELATIVE
        / _scratch_part(str(task_id))
        / f"attempt-{int(attempt_number):03d}"
    )


def task_scratch_resource(scratch: Path, resource: str | None) -> str | None:
    """`resource` as a path inside this task's scratch, or None when it is not one.

    Only an absolute path is considered. It must resolve inside `scratch` with
    no `..` component and no symlink on the way, from the Program workspace
    root down to the target, so neither another task's scratch, nor `/tmp`,
    nor a link pointing out of scratch qualifies.
    """
    raw = (resource or "").strip()
    if not raw or "\x00" in raw:
        return None
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute() or ".." in candidate.parts:
        return None
    root = Path(scratch)
    try:
        relative = candidate.relative_to(root)
    except ValueError:
        return None
    try:
        candidate.resolve(strict=False).relative_to(root.resolve(strict=False))
    except ValueError:
        return None
    # The scratch root sits at workspace/runtime/worker-scratch/<task>/<attempt>;
    # none of the directories from the workspace down may be a link.
    for ancestor in (*reversed(root.parents[: len(WORKER_SCRATCH_RELATIVE.parts) + 1]), root):
        if ancestor.is_symlink():
            return None
    cursor = root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            return None
    return candidate.as_posix()


class ProgramBoundEffectAuthorizer:
    """Authorize one worker effect under a live Program parent, or refuse.

    Order matters and is fail-closed at every step:

    1. refuse while the campaign is halted, then re-read the canonical Program
       parent (no cache, no transition);
    2. resolve the capability, admitting `test.run` only for a shell command
       the canonical validation grammar accepts;
    3. normalize the resource inside the bound worktree, refusing escapes;
    4. heartbeat the subordinate lease against the worktree's *actual* HEAD, so
       a drifted base revokes the lease instead of authorizing over it;
    5. ask the root gateway, through the live orchestrator, for this exact
       capability on this exact resource.
    """

    def __init__(
        self,
        authority: Mapping[str, Any],
        *,
        orchestrator: Any = None,
        head_reader: Any = None,
    ) -> None:
        self.authority = dict(authority)
        for field_name in ("task_id", "adapter_session_id", "lease_id", "agent_id"):
            if not _text(self.authority.get(field_name)):
                raise ProgramAuthorityError(
                    f"AUTONOMY_AUTHORITY_INCOMPLETE: missing {field_name!r}"
                )
        self._orchestrator = orchestrator
        self._head_reader = head_reader or _worktree_head
        workspace = _text(self.authority.get("workspace")) or _text(
            (self.authority.get("program_parent") or {}).get("workspace")
        )
        if not workspace:
            raise ProgramAuthorityError("AUTONOMY_AUTHORITY_INCOMPLETE: missing 'workspace'")
        self.verifier = ProgramAuthorityVerifier(workspace)

    @property
    def orchestrator(self) -> Any:
        if self._orchestrator is None:
            self._orchestrator = self._default_orchestrator()
        return self._orchestrator

    def authorize(
        self,
        *,
        tool_name: str,
        arguments: Mapping[str, Any] | None = None,
    ) -> EffectDecision:
        arguments = dict(arguments or {})
        try:
            self.verifier.require_not_halted()
            parent = self.verifier.parent_from_authority(self.authority)
        except ProgramAuthorityError as exc:
            return self._denied(tool_name, exc)
        if not parent.bound:
            # An effect authorizer exists only for Program worker windows, and
            # every one of those has canonical Program state to answer to.
            # With no state there is nothing to check expiry, revocation or
            # lease drift against, so "unbound" is not "unconstrained": it is
            # a missing authority source, and a missing source denies.
            return self._denied(
                tool_name,
                ProgramAuthorityError(
                    "PROGRAM_PARENT_UNBOUND: no canonical Program state at "
                    f"{self.verifier.state_path}; effects cannot be authorized"
                ),
                parent=parent,
            )
        try:
            capability = self._capability_for(tool_name, arguments, parent)
            scratch = self._scratch_resource_for(capability, tool_name, arguments)
            if scratch is not None:
                # Task-private scratch (P1-F) is not repository content and has
                # no campaign scope for the gateway to confine it to; it is
                # admitted here, under the same live parent and heartbeat, and
                # only for this task attempt's own directory.
                self._heartbeat(parent)
                return EffectDecision(
                    allowed=True,
                    code="TASK_SCRATCH",
                    message="path is inside this task attempt's scratch directory",
                    tool_name=tool_name,
                    capability=capability,
                    resource=scratch,
                    lease_id=str(self.authority["lease_id"]),
                    parent=parent,
                )
            resource = self._resource_for(capability, parent, tool_name, arguments)
            self._heartbeat(parent)
        except ProgramAuthorityError as exc:
            return self._denied(tool_name, exc, parent=parent)
        _ensure_import_paths()
        from autonomy.adapters import tool_hook  # noqa: PLC0415
        from autonomy.errors import PolicyViolation  # noqa: PLC0415

        try:
            decision = tool_hook.pre_tool_use(
                tool_name=tool_name,
                arguments={key: value for key, value in arguments.items() if key != "capability"},
                orchestrator=self.orchestrator,
                session_id=str(self.authority["adapter_session_id"]),
                lease_id=str(self.authority["lease_id"]),
                agent_id=str(self.authority["agent_id"]),
                capability=capability,
                resource=resource,
                require_allowed=False,
                metadata=self._effect_metadata(parent, tool_name=tool_name, arguments=arguments),
            )
        except (PolicyViolation, KeyError, ValueError, OSError, RuntimeError) as exc:
            return self._denied(
                tool_name,
                ProgramAuthorityError(f"ROOT_AUTHORIZATION_UNAVAILABLE: {exc}"),
                parent=parent,
                capability=capability,
                resource=resource,
            )
        return EffectDecision(
            allowed=bool(decision.get("allowed")),
            code=str(decision.get("code") or "UNKNOWN"),
            message=str(decision.get("message") or ""),
            tool_name=tool_name,
            capability=capability,
            resource=resource,
            lease_id=str(self.authority["lease_id"]),
            parent=parent,
        )

    def _effect_metadata(
        self,
        parent: ProgramParent,
        *,
        tool_name: str = "",
        arguments: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Annotation proving this decision was taken to authorize an effect.

        Recorded with the decision so campaign reconciliation can ask the one
        question that matters: did *this* change carry a pre-effect
        authorization, or only the probe the grant took on its way in?

        A shell decision also records its command (lane P1-B, E4), so a
        mediation refusal can name the process that wrote an unmediated file.
        The text is secret-redacted and length-capped; see
        `recorded_shell_command`.
        """
        metadata = {
            "authorization_phase": AUTHORIZATION_PHASE_EFFECT,
            "program_task_id": _text(self.authority.get("task_id")),
            "program_lease_id": parent.lease_id,
        }
        if tool_name in SHELL_TOOLS:
            raw = (arguments or {}).get("command") or (arguments or {}).get("cmd")
            recorded = recorded_shell_command(raw)
            if recorded:
                metadata["command"] = recorded
        return metadata

    def _capability_for(
        self, tool_name: str, arguments: Mapping[str, Any], parent: ProgramParent
    ) -> str:
        _ensure_import_paths()
        from autonomy.adapters import tool_hook  # noqa: PLC0415

        if tool_name in SHELL_TOOLS:
            command = arguments.get("command") or arguments.get("cmd") or ""
            if not isinstance(command, str) or not command.strip():
                raise ProgramAuthorityError("SHELL_COMMAND_MISSING: no command to validate")
            declared: tuple[str, ...] = ()
            if COMPOSITE_OPERATOR in command:
                declared = self._declared_commands(parent)
            return canonical_shell_capability(command, declared)
        # The capability is derived from the tool's identity alone. The root
        # `infer_capability` honours an explicit `arguments["capability"]` for
        # trusted in-process callers; a worker window is not one. Its tool
        # input is untrusted host data, so the claim is stripped before
        # inference and can never name the authority it is asking for.
        untrusted = {key: value for key, value in arguments.items() if key != "capability"}
        if tool_name not in tool_hook.TOOL_CAPABILITY_MAP:
            # The root inference falls back to `repository.read` for any name it
            # does not know. A read default on an unknown tool is fail-open: an
            # unmapped mutating tool would be authorized as a read. Unknown
            # tools are refused, never guessed.
            raise ProgramAuthorityError(
                f"TOOL_UNMAPPED: {tool_name!r} has no root capability mapping; "
                "an unmapped tool is refused, never defaulted to a read"
            )
        capability = tool_hook.infer_capability(tool_name, untrusted)
        if capability == "test.run":
            # Only the validated shell path above may reach test.run.
            raise ProgramAuthorityError(
                f"SHELL_CAPABILITY_NOT_VALIDATED: {tool_name!r} may not claim test.run"
            )
        if capability not in WORKER_EFFECT_CAPABILITIES:
            raise ProgramAuthorityError(
                f"CAPABILITY_NOT_EFFECT_AUTHORIZABLE: {tool_name!r} maps to {capability!r}, "
                "which a worker window may not exercise as an effect"
            )
        return capability

    def _declared_commands(self, parent: ProgramParent) -> tuple[str, ...]:
        """The task's `allowed_commands`, read from its digest-verified rendered contract.

        The rendered contract is the one the canonical Program state recorded
        (`parent.contract_digest`); a file that does not hash to that digest is
        not this task's contract, and nothing it declares is honoured.
        """
        task_id = _text(self.authority.get("task_id")) or ""
        if not task_id or "/" in task_id or "\\" in task_id or task_id in {".", ".."}:
            raise ProgramAuthorityError(f"CONTRACT_UNREADABLE: unusable task id {task_id!r}")
        expected = _text(parent.contract_digest)
        if not expected:
            raise ProgramAuthorityError(
                "CONTRACT_DIGEST_UNBOUND: the Program parent records no contract digest"
            )
        path = self.verifier.workspace / "contracts" / "rendered" / f"{task_id}.json"
        try:
            rendered = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProgramAuthorityError(f"CONTRACT_UNREADABLE: {path}: {exc}") from exc
        if not isinstance(rendered, dict):
            raise ProgramAuthorityError(f"CONTRACT_UNREADABLE: {path} is not an object")
        body = {key: value for key, value in rendered.items() if key != "contract_digest"}
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if hashlib.sha256(encoded.encode("utf-8")).hexdigest() != expected:
            raise ProgramAuthorityError(
                f"CONTRACT_DIGEST_MISMATCH: {path} does not hash to the recorded contract digest"
            )
        declared = rendered.get("allowed_commands") or []
        if not isinstance(declared, list):
            return ()
        return tuple(entry for entry in declared if isinstance(entry, str))

    def _scratch_resource_for(
        self, capability: str, tool_name: str, arguments: Mapping[str, Any]
    ) -> str | None:
        """A path in this task attempt's scratch, for a read or scoped write only."""
        if capability not in SCRATCH_CAPABILITIES:
            return None
        try:
            attempt_number = int(str(self.authority.get("attempt_number")))
        except ValueError:
            return None
        task_id = _text(self.authority.get("task_id"))
        if not task_id:
            return None
        _ensure_import_paths()
        from autonomy.adapters import tool_hook  # noqa: PLC0415

        scratch = worker_scratch_path(self.verifier.workspace, task_id, attempt_number)
        return task_scratch_resource(scratch, tool_hook.infer_resource(tool_name, arguments))

    def _resource_for(
        self,
        capability: str,
        parent: ProgramParent,
        tool_name: str,
        arguments: Mapping[str, Any],
    ) -> str | None:
        _ensure_import_paths()
        from autonomy.adapters import tool_hook  # noqa: PLC0415

        if not capability.startswith(PATH_CAPABILITY_PREFIXES):
            return None
        worktree = self._worktree(parent)
        return normalize_effect_resource(worktree, tool_hook.infer_resource(tool_name, arguments))

    def _worktree(self, parent: ProgramParent) -> str | None:
        recorded = (self.authority.get("program_parent") or {}).get("worktree")
        return _text(parent.worktree) or _text(recorded)

    def _heartbeat(self, parent: ProgramParent) -> None:
        """Prove the worktree still stands on the authorized base."""
        worktree = self._worktree(parent)
        if not worktree:
            return
        observed = self._head_reader(worktree)
        if observed is None:
            raise ProgramAuthorityError(
                f"WORKTREE_HEAD_UNREADABLE: cannot read the actual HEAD of {worktree!r}"
            )
        _ensure_import_paths()
        from autonomy.errors import PolicyViolation  # noqa: PLC0415

        try:
            self.orchestrator.heartbeat(
                session_id=str(self.authority["adapter_session_id"]),
                lease_id=str(self.authority["lease_id"]),
                agent_id=str(self.authority["agent_id"]),
                base_sha=observed,
                status="RUNNING",
                progress={"task_id": self.authority.get("task_id")},
            )
        except (PolicyViolation, KeyError, ValueError) as exc:
            raise ProgramAuthorityError(f"ROOT_HEARTBEAT_REFUSED: {exc}") from exc

    def _denied(
        self,
        tool_name: str,
        exc: ProgramAuthorityError,
        *,
        parent: ProgramParent | None = None,
        capability: str | None = None,
        resource: str | None = None,
    ) -> EffectDecision:
        message = str(exc)
        code = message.split(":", 1)[0] if ":" in message else "PROGRAM_AUTHORITY_DENIED"
        return EffectDecision(
            allowed=False,
            code=code,
            message=message,
            tool_name=tool_name,
            capability=capability,
            resource=resource,
            lease_id=_text(self.authority.get("lease_id")),
            parent=parent,
        )

    def _default_orchestrator(self) -> Any:
        _ensure_import_paths()
        from autonomy.adapters.orchestrator import AdapterOrchestrator  # noqa: PLC0415
        from autonomy.runtime.engine import AutonomyRuntime  # noqa: PLC0415

        root = _text(self.authority.get("repository_root")) or "."
        database = _text(self.authority.get("runtime_database"))
        if not database:
            raise ProgramAuthorityError("AUTONOMY_AUTHORITY_INCOMPLETE: missing 'runtime_database'")
        runtime = AutonomyRuntime.from_repository(
            repository_root=root,
            database_path=database,
        )
        return AdapterOrchestrator(runtime, repository_root=root)


def _worktree_head(worktree: str | Path) -> str | None:
    """The worktree's actual current HEAD, or None when it cannot be read."""
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(worktree), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    head = completed.stdout.strip()
    return head or None
