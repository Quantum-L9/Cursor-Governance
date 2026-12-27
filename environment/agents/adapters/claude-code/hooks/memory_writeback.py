#!/usr/bin/env python3
"""Stop-hook write-back — the post-publish handoff close (stage C8).

WHEN: once per publication of this session, after it — never on an ordinary
turn. The first Stop after ``make pr`` asks the agent (once) for the
comprehensive handoff (``.l9/memory/handoff.json``, l9.session_handoff.v1)
and, in the same single request, the governance handoff
(``.l9/memory/governance-handoff.json``, l9.governance_handoff.v1); the next
Stop closes the in-scope repository with the repository brief carried in its
continuation capsule and announces exactly what was written — or loudly, what
was not. The governance handoff is written by its own Stop hook,
``governance_handoff_writeback.py``, running in parallel with this one, to the
cursor-governance namespace only.

Since GV2-06 the publish writes both handoffs itself: after it opens or updates
a PR, ``ops/scripts/open_pr_after_gate.sh`` runs ``session_debt.py handoff``
for that PR, so each file names the pr_number this hook compares against
``.l9/pr/pr-summary.json``. The ask below therefore fires only when that
generation failed (the publish prints why) or a file still names another PR.

Multi-repository by construction, because hydration is. A cloud container puts
several repositories side by side and ``WORKSPACE`` then names the *container*,
not a checkout. ``memory_prefetch.py`` learned that and fans out;
``close_session`` was still called once, on the container root, where identity
resolution matches every repository and therefore returns none. The observed
result was ``status=skipped writes=0`` on a healthy store: the session read six
repositories' memory and wrote back to zero, so nothing a session learned
survived it.

The repository set comes from ``ops/scripts/lib/workspace_roots.py`` — the same
one answer SessionStart uses — but the *preferred* source is the session
receipt this session already wrote. ``roots`` records the repository roots
SessionStart put in scope, so reusing it makes close symmetric with
SessionStart by construction rather than by re-deriving a set that could drift
between the two ends of one session.

Every close crosses the memory control plane (continuation capsule admitted as
a governed candidate, then ``memory.close``); nothing here writes a provider.
A subagent or background run never owns the parent session's continuation:
its Stop is recorded as ``skipped_subagent`` and closes nothing (authority
narrowing, stage C8).
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

MEM = Path(__file__).resolve().parent.parent / "memory"


def _governance_lib() -> Path:
    """Locate ops/scripts/lib by walking up, not by counting parents.

    Same resolution as ``memory_prefetch.py``: a hard-coded ``parents[N]``
    silently binds to the wrong directory the moment this hook is moved.
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "ops" / "scripts" / "lib"
        if (candidate / "workspace_roots.py").is_file():
            return candidate
    raise ModuleNotFoundError("ops/scripts/lib/workspace_roots.py not found above this hook")


_GOV_LIB = _governance_lib()
if str(_GOV_LIB) not in sys.path:
    sys.path.insert(0, str(_GOV_LIB))

from workspace_roots import workspace_roots as _shared_workspace_roots  # noqa: E402

sys.path.insert(0, str(MEM))

import memory_bridge as mb  # noqa: E402
import memory_state as st  # noqa: E402
import post_publish as pp  # noqa: E402

#: Receipt key suffix. Reuses st.write_receipt (the existing mechanism) under a
#: distinct id so this never overwrites the SessionStart prefetch receipt that
#: memory_gate reads to authorise governed writes.
WRITEBACK_RECEIPT_SUFFIX = ".writeback"

#: Wall-clock this hook may spend in total. The Stop hook registration owns the
#: real ceiling; this stays safely under it so the loop chooses which roots go
#: unclosed instead of being killed mid-write with no record of how far it got.
DEFAULT_TOTAL_BUDGET = 75.0

#: Whether to START another root, never whether to start the first one. Below
#: this there is not enough left for a useful close (close_session's
#: PHASE_A_BUDGET alone is 8.0), so the remaining roots are deferred and NAMED
#: rather than attempted and silently truncated by the hook timeout.
MIN_ROOT_BUDGET = 9.0

#: Automatic publish-path Memory I/O (the post-publish close and the hosted
#: relay drain) runs under the PR-publish switch, default ON (operator decision
#: M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1). Off (``0``): no Memory call, the relay queue stays
#: owed; local ledgers, announcements and PR comments run.
WRITES_OFF_STATUS = "writes_off"


def _load_publish_switch() -> Any:
    """The PR-publish switch helper from ``ops/hooks/pr_publish_memory_write.py``.

    One definition of the publish-path switch (CG#1634, CANONICAL_LAW §8.18):
    loaded by path from this governance tree, never copied. ``None`` when it
    cannot be loaded, which the caller treats as off (fail-closed).
    """
    name = "pr_publish_memory_write"
    if name in sys.modules:
        return sys.modules[name]
    path = _GOV_LIB.parents[1] / "hooks" / "pr_publish_memory_write.py"
    # nosemgrep: l9.baseline.python.broad-except -- unloadable switch is off
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:  # noqa: BLE001 - fail-closed: an unloadable switch is off
        return None
    sys.modules[name] = module
    return module


_PUBLISH_SWITCH = _load_publish_switch()
#: Same switch as the PR-publish write (MEM-G11/G12; MEM3, MEM16, §8.18).
WRITES_SWITCH = getattr(_PUBLISH_SWITCH, "WRITES_SWITCH", "L9_MEMORY_PR_PUBLISH_WRITES")


def writes_enabled() -> bool:
    """The PR-publish switch as ``pr_publish_memory_write.writes_enabled`` reads it."""
    return bool(_PUBLISH_SWITCH is not None and _PUBLISH_SWITCH.writes_enabled())


def _writes_off_note(what: str) -> None:
    print(
        f"memory-writeback: {what} off ({WRITES_SWITCH}=0; CANONICAL_LAW MEMORY_ON_V1)",
        file=sys.stderr,
    )


# --- Announcement ------------------------------------------------------------
# The close writes durable memory from a Stop hook, and a Stop hook's stderr is
# seen by no one: writes and failures alike were silent, so a dead close path
# stayed dead for weeks (the receipt-key mismatch above). Every durable write
# and every failure is now ANNOUNCED — to the user, as a Stop-hook
# ``systemMessage`` (informational; it does not continue the turn) — naming
# exactly what was written, where, and how to verify it from a later session.
# Nothing new is written to memory: the announcement describes the close's own
# writes and is kept in the local write-back receipt beside them.
#
# Noise discipline: a turn whose close was an idempotent skip announces
# nothing, and a non-write outcome (a policy skip, a failure) is announced when
# it first appears or changes, not on every turn.

_ITEM_CHARS = 600
_ITEMS = 8


def _clip(value: object) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= _ITEM_CHARS else text[: _ITEM_CHARS - 1] + "…"


def _listing(values: object) -> str:
    items = [_clip(v) for v in (values or [])][:_ITEMS]
    return "; ".join(items) if items else "none"


def _verify_line(session_id: str, repo: Path) -> str:
    return (
        "verify (any later session): ~/.cursor-governance/.venv/bin/python -m "
        f"ops.memory.cli search {session_id} --tag session_continuation "
        f"--workspace {repo}"
    )


def _writes(report: dict) -> list[dict]:
    """The report's write entries that carry fields; anything else is ignored."""
    return [w for w in report.get("writes") or [] if isinstance(w, dict)]


def _repo_block(repo: Path, report: dict, session_id: str) -> list[str]:
    status = str(report.get("status") or "unknown")
    lines = [f"• {repo.name} → namespace {report.get('group_id') or 'unresolved'}: {status}"]
    for write in _writes(report):
        state = "written" if write.get("written") else f"NOT written ({write.get('status')})"
        ident = write.get("record_id") or write.get("receipt_id") or "no id"
        lines.append(f"  - {write.get('kind')}: {state}, id {ident}")
    pickup = report.get("pickup") or {}
    if pickup:
        lines.append(f"  continuation — objective: {_clip(pickup.get('active_objective') or '')}")
        lines.append(f"    next action: {_clip(pickup.get('next_action') or '')}")
        lines.append(f"    blockers: {_listing(pickup.get('blockers'))}")
        lines.append(f"    decisions: {_listing(pickup.get('decisions'))}")
        lines.append(f"    unfinished: {_listing(pickup.get('unfinished_work'))}")
    if any(w.get("written") for w in _writes(report)):
        lines.append(f"  {_verify_line(session_id, repo)}")
    return lines


#: Bound by main() after the governance tree is importable (ops.* is not on the
#: path at import time of this hook).
session_handoff: Any = None
governance_handoff: Any = None


def _bind_runtime(handoff_module: Any, governance_module: Any) -> None:
    global session_handoff, governance_handoff  # noqa: PLW0603 - bound once per hook run
    session_handoff = handoff_module
    governance_handoff = governance_module


#: Per-publication ledger: one handoff request and one close per publication.
#: The governance hook keeps its own (``.l9/memory/governance-handoffs``).
HANDOFF_LEDGER_REL = Path(".l9") / "memory" / "handoffs"


def _pending_publication(root: Path, started_at: float) -> dict | None:
    """This session's newest publication in ``root`` that has not closed yet."""
    pub = pp.publication(root, started_at)
    if pub is None or pp.ledger(root, HANDOFF_LEDGER_REL, pub["key"]).get("closed"):
        return None
    return pub


def _section(title: str, items: list, render) -> list[str]:
    if not items:
        return [f"  {title}: none"]
    return [f"  {title}:"] + [f"    - {render(i)}" for i in items]


#: ``close_session.STATUS_STATE_SESSION_OPEN``. A literal: that module is imported lazily.
STATE_SESSION_OPEN_STATUS = "state_session_open"


def compose_handoff_announcement(
    session_id: str,
    root: Path,
    pub: dict,
    report: dict,
    brief: dict | None,
    handoff_error: str,
) -> str:
    """The formal record of what the post-publish close wrote — or failed to."""
    wrote = any(w.get("written") for w in _writes(report))
    closed = str(report.get("status")) == "closed_canonically"
    if str(report.get("status")) == WRITES_OFF_STATUS:
        # Not a failure: automatic Memory writes are off by operator decision.
        title = f"OFF ({WRITES_SWITCH}=0; CANONICAL_LAW MEMORY_ON_V1)"
    elif str(report.get("status")) == STATE_SESSION_OPEN_STATUS:
        # The session is open and its State record holds the work: nothing failed, and
        # nothing was written to Memory in its place.
        title = "KEPT IN STATE"
    elif closed and brief is not None:
        title = "WRITTEN"
    elif wrote:
        title = "PARTIAL"
    else:
        title = "FAILED"
    lines = [
        f"L9 MEMORY HANDOFF — {title} ({pub['label']}, session {session_id}, "
        f"agent {os.environ.get('L9_MEMORY_AGENT_ID') or 'unknown-agent'})",
        f"publication: {pub['url'] or pub['label']}",
    ]
    lines.extend(_repo_block(root, {**report, "pickup": {}}, session_id))
    if report.get("supersedes"):
        lines.append(f"  superseded earlier continuation {report['supersedes']}")
    if brief is None:
        lines.append(
            f"  HANDOFF NOT CAPTURED: {handoff_error or 'no handoff'} — the continuation carries "
            + (
                "only what this session noted in State"
                if str(report.get("status")) == STATE_SESSION_OPEN_STATUS
                else "only the generic session capsule"
            )
        )
    else:
        lines.append(f"  objective: {_clip(brief['objective'])}")
        lines.append(f"  status: {_clip(brief['status'])}")
        for key in (
            "published",
            "completed",
            "next_actions",
            "open_questions",
            "risks",
            "verification",
        ):
            lines.extend(_section(key.replace("_", " "), brief.get(key) or [], _clip))
        lines.extend(
            _section(
                "not completed",
                brief.get("not_completed") or [],
                lambda i: _clip(f"{i['item']} — {i.get('reason', '')}"),
            )
        )
        lines.extend(
            _section(
                "blocked",
                brief.get("blocked") or [],
                lambda i: _clip(
                    f"{i['item']} — {i.get('blocker', '')} (unblock: {i.get('unblock', '?')})"
                ),
            )
        )
        lines.extend(
            _section(
                "decisions",
                brief.get("decisions") or [],
                lambda i: _clip(f"{i['decision']} — {i.get('rationale', '')}"),
            )
        )
        lines.extend(
            _section(
                "conflicts",
                brief.get("conflicts") or [],
                lambda i: _clip(f"{i['conflict']} — {i.get('resolution', '')}"),
            )
        )
        lines.extend(
            _section(
                "YOUR ACTIONS ELSEWHERE",
                brief.get("human_actions") or [],
                lambda i: _clip(
                    f"{i['action']} @ {i.get('where', '?')} — "
                    f"{i.get('why', '')}; then {i.get('then', '')}"
                ),
            )
        )
    lines.append(
        "• governance handoff → namespace cursor-governance: written separately by "
        "governance_handoff_writeback.py (its own announcement)"
    )
    return "\n".join(lines)


def _previous(contract: dict, session_id: str) -> dict:
    try:
        path = st.receipt_path(contract, f"{session_id}{WRITEBACK_RECEIPT_SUFFIX}")
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


_emit = pp.emit


def _announce_state(contract: dict, session_id: str, status: str, message: str) -> str | None:
    """Announce a non-write outcome once, when it first appears or changes."""
    if _previous(contract, session_id).get("status") == status:
        return None
    _emit(message)
    return message


def _record(contract: dict, session_id: str, **fields: object) -> None:
    """Persist the write-back outcome. Never the gate's prefetch receipt."""
    try:
        st.write_receipt(contract, f"{session_id}{WRITEBACK_RECEIPT_SUFFIX}", dict(fields))
    except OSError as exc:
        print(
            f"memory-writeback: could not persist status ({type(exc).__name__})",
            file=sys.stderr,
        )


def _runtime_failure(contract: dict, session_id: str, **fields: object) -> None:
    """Announce (once) that the close could not run, then record it."""
    announced = _announce_state(
        contract,
        session_id,
        "runtime_error",
        f"L9 MEMORY WRITE-BACK — FAILED (session {session_id}): the close could not load "
        f"({fields.get('error')}); nothing was written to memory this turn.",
    )
    _record(
        contract,
        session_id,
        status="runtime_error",
        announcement=announced or _previous(contract, session_id).get("announcement"),
        **fields,
    )


def _writeback_roots(contract: dict, receipt_id: str, workspace: Path) -> list[Path]:
    """Repositories to close, preferring the ones this session hydrated.

    Falling back to ``workspace_roots`` matters for a session whose prefetch
    receipt is missing or unreadable: without it the fallback would be the
    container root again, which is the exact defect this function exists to
    remove.
    """
    return pp.session_roots(contract, receipt_id, _shared_workspace_roots, workspace)


#: Suffix of the per-session marker that records the relay notice was printed,
#: so a session sees at most one notice line (ADR-0055 operator amendment).
RELAY_NOTICE_SUFFIX = ".relay-notice"


#: At most this many linked worktrees are added to the relay roots, and each
#: ``git worktree list`` call is bounded by this timeout, so the Stop hook's
#: latency stays bounded however many agent worktrees a repository carries.
RELAY_WORKTREE_CAP = 64
RELAY_WORKTREE_GIT_TIMEOUT_S = 5


def _linked_worktrees(root: Path) -> list[Path]:
    """Every worktree git lists for ``root``'s repository; ``[]`` on any failure.

    Agents publish from a dedicated worktree (rules 49/96), so ``make pr``
    queues its pr-publish record in that worktree's outbox, which no workspace
    root names (lane MEM-RELAY-WORKTREE, CG#1957 P6).
    """
    import subprocess  # noqa: PLC0415 - only a Stop with relay roots needs it

    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), "worktree", "list", "--porcelain"],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
            timeout=RELAY_WORKTREE_GIT_TIMEOUT_S,
        )
    except Exception:  # noqa: BLE001 - fail-open: the old roots still count
        return []
    if done.returncode != 0:
        return []
    return [
        Path(line[len("worktree ") :])
        for line in done.stdout.splitlines()
        if line.startswith("worktree ")
    ]


def _relay_roots(workspace: Path) -> list[Path]:
    """Repository roots whose outbox the gate reads, governance clone included.

    ``governance_handoff_writeback`` queues under the governance clone, which a
    consumer workspace's roots do not include. The linked worktrees of those
    repositories follow, capped at :data:`RELAY_WORKTREE_CAP`: one bounded git
    call per repository, since one listing names all of its worktrees.
    """
    candidates = list(_shared_workspace_roots(workspace, cap=64) or [workspace])
    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        candidates.append(Path(mb.find_governance_root()))
    except Exception:  # noqa: BLE001 - fail-open; the workspace roots still count
        pass
    roots: list[Path] = []
    for candidate in candidates:
        resolved = Path(candidate).resolve()
        if resolved not in roots:
            roots.append(resolved)
    listed: set[Path] = set()
    added = 0
    for base in list(roots):
        if base in listed:
            continue  # already named by a sibling's listing: same repository
        for tree in _linked_worktrees(base):
            resolved = tree.resolve()
            listed.add(resolved)
            if added >= RELAY_WORKTREE_CAP or resolved in roots or not resolved.is_dir():
                continue
            roots.append(resolved)
            added += 1
    return roots


def _hosted_carrier_active() -> bool:
    """True when this process's hook carrier is ``hosted`` (ADR-0055)."""
    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        from ops.memory.hook_carrier import HOSTED, CarrierError, resolve_carrier
    except Exception:  # noqa: BLE001 - Stop-hook contract is fail-open
        return False
    try:
        return resolve_carrier() == HOSTED
    except CarrierError:
        return False


def _hosted_transport() -> object | None:
    """One hosted transport for the whole Stop, so the token is fetched once."""
    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        from ops.memory.hosted_hook_transport import HostedHookTransport
    except Exception:  # noqa: BLE001 - Stop-hook contract is fail-open
        return None
    return HostedHookTransport()


def _drain_hosted(root: Path, transport: object) -> str | None:
    """Carry owed entries through the hosted transport; the stop reason, if any.

    Each drained entry is acknowledged with its hosted receipt or settled with
    the service's refusal; a transport failure leaves the rest owed. Only
    settled work is printed here; a failure reason is folded into the gate's
    single per-session notice. Fail-open.
    """
    if not writes_enabled():
        # Defence in depth: every caller already checks; owed entries stay owed.
        return f"{WRITES_SWITCH}=0"
    try:
        from ops.memory.hosted_hook_transport import drain

        report = drain(root, transport=transport)  # type: ignore[arg-type]
    except Exception as exc:  # noqa: BLE001 - Stop-hook contract is fail-open
        return f"hosted drain did not run ({type(exc).__name__})"
    if report["acked"] or report["rejected"]:
        print(
            f"memory-relay: hosted drain {root}: acked={len(report['acked'])} "
            f"rejected={len(report['rejected'])} remaining={report['remaining']}",
            file=sys.stderr,
        )
    return report["stopped"]


def _flush_claimed(root: Path) -> bool:
    """True when this Stop may flush ``root`` outside a close (bounded batching).

    Batched hook records wait for the session close; an ordinary Stop flushes
    only when the queue is due (20 records, or the oldest 15 min old) and no
    flush was attempted this window, so a record the service keeps failing
    cannot spend a token on every turn. Fail-closed to not flushing.
    """
    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        from ops.memory.hosted_hook_transport import claim_flush
    except Exception:  # noqa: BLE001 - Stop-hook contract is fail-open
        return False
    return claim_flush(root) is not None


def _flush_at_close(workspace: Path) -> None:
    """Flush every owed relay root through the hosted transport, at a close.

    Batched hook records wait for the session close (ADR-0055 amendment
    2026-12-01). The close above already holds this process's token, so this
    asks the issuer for nothing new; the governance clone's outbox, which no
    close of this session drains, is carried here too. Fail-open; a failure
    leaves every record owed, and :func:`_relay_gate` then announces it.
    """
    if not writes_enabled():
        return
    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        mb.ensure_importable()
        from ops.memory import relay
    except Exception:  # noqa: BLE001 - Stop-hook contract is fail-open
        return
    transport: object | None = None
    for root in _relay_roots(workspace):
        try:
            if not relay.pending(root):
                continue
        except (OSError, relay.RelayError):
            continue
        if transport is None:
            if not _hosted_carrier_active():
                return
            transport = _hosted_transport()
            if transport is None:
                return
        _drain_hosted(root, transport)


def _relay_gate(workspace: Path, notice_marker: Path | None = None) -> None:
    """Carry or announce owed relay entries; NEVER blocks a Stop (ADR-0055).

    Supersedes CANONICAL_LAW §8.11 item 4 ("The agent carries it"): account
    connector tools are permissioned per tool in claude.ai, so every relayed
    call could raise an operator approval prompt no local rule suppresses.

    - ``hosted`` carrier: owed entries are drained through the hosted transport
      (acknowledged with the hosted receipt, or settled with the refusal) only
      when the bounded batch is due (:func:`_flush_claimed`); a close flushes
      through :func:`_flush_at_close` instead.
    - otherwise (``relay``): nothing is asked of the agent. Whatever is still
      owed stays in the outbox and is announced in one non-blocking stderr line,
      at most once per session (``notice_marker``); ``python -m ops.memory.relay
      status`` keeps it visible.

    Fail-open by contract — an unreadable outbox is skipped silently.
    """

    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        mb.ensure_importable()
        from ops.memory import relay
    except Exception:  # noqa: BLE001 - Stop-hook contract is fail-open
        return None
    # Resolved only once something is owed: the carrier decision binds the hook
    # credential, which an empty outbox (the common Stop) never needs.
    hosted: list[object | None] = []
    owed_total = 0
    owed_roots: list[str] = []
    stopped: str | None = None
    draining = writes_enabled()
    for root in _relay_roots(workspace):
        try:
            if draining and relay.pending(root) and _flush_claimed(root):
                if not hosted:
                    hosted.append(_hosted_transport() if _hosted_carrier_active() else None)
                if hosted[0] is not None:
                    stopped = _drain_hosted(root, hosted[0]) or stopped
            owed = relay.pending(root)
        except (OSError, relay.RelayError):
            continue
        if owed:
            owed_total += len(owed)
            owed_roots.append(str(root))
    if not owed_total:
        return None
    if notice_marker is not None and notice_marker.exists():
        return None
    print(
        f"memory-relay: {owed_total} hook record(s) still owed to the shared store, kept in "
        f"the outbox (not asked for; python -m ops.memory.relay --workspace <repo> status): "
        f"{', '.join(owed_roots)}" + (f" [hosted drain: {stopped}]" if stopped else ""),
        file=sys.stderr,
    )
    if notice_marker is not None:
        try:
            notice_marker.parent.mkdir(parents=True, exist_ok=True)
            notice_marker.write_text("noticed\n", encoding="utf-8")
        except OSError:
            pass  # fail-open: at worst the notice repeats on a later Stop
    return None


def _relay_notice_marker(contract: dict, session_id: str) -> Path | None:
    # nosemgrep: l9.baseline.python.broad-except -- Stop hook fail-open
    try:
        return Path(st.receipt_path(contract, f"{session_id}{RELAY_NOTICE_SUFFIX}"))
    except Exception:  # noqa: BLE001 - fail-open; the notice may then repeat
        return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        event = {}
    session_id = str(event.get("session_id", "")) or "unknown-session"

    try:
        contract = st.load_contract()
    except (OSError, json.JSONDecodeError):
        return 0
    if pp.is_subagent(event):
        # Authority narrowing: the parent session owns its continuation and its
        # close. A subagent inherits read evidence only and writes nothing.
        _record(contract, session_id, status="skipped_subagent")
        return 0
    # Owed hook records (CANONICAL_LAW §8.11 as amended by ADR-0055): drained on
    # a hosted surface, otherwise announced once. Never a block, never an ask.
    # Runs before the swarm-child skip: a child queues records too (its own
    # `make pr` publication writes), and the batch's age and size triggers are
    # checked by "the next hook process that writes or stops" (ADR-0055
    # amendment 2026-12-01, item 5). Skipping it left a child's batch to
    # SessionEnd alone (lane MEM-CHILD-DRAIN).
    notice_marker = _relay_notice_marker(contract, session_id)
    _relay_gate(st.workspace_root(), notice_marker)
    if pp.is_swarm_child(event):
        # A /lcto swarm child reports to its CTO by transcript and owns its PR in its
        # own session: no handoff request, no PR handoff comment. Its continuation
        # still closes at SessionEnd.
        _record(contract, session_id, status="skipped_swarm_child")
        return 0
    # The prefetch receipt is keyed by the writer-scoped id
    # (``<writer_agent>__<chat>``, memory_state.resolve_receipt_id), the one
    # key prefetch stamps and the write gate reads. This hook looked it up by
    # the raw session id, found nothing, recorded skipped_no_prefetch on every
    # Stop, and never reached close_session — so no Claude session ever wrote
    # its continuation, and nothing on disk or in memory said so.
    try:
        receipt_id = st.resolve_receipt_id(event=event)
    except ValueError:
        receipt_id = ""
    # usable, not fresh: fresh_receipt() is False for a DEGRADED hydration, which
    # made a degraded session indistinguishable from one that never started —
    # it was never closed and was announced as "no prefetch receipt". The write
    # gate made the same move for the same reason (memory_state.usable_receipt).
    if not st.usable_receipt(contract, receipt_id):
        # A policy skip: SessionStart never stamped this session (its health
        # check did not run or found no writer identity), so there is no session
        # start to close from. Recorded so it stays distinguishable from a
        # runtime failure. The status token is kept for existing readers.
        announced = _announce_state(
            contract,
            session_id,
            "skipped_no_prefetch",
            f"L9 MEMORY WRITE-BACK — NOT WRITTEN (session {session_id}): no SessionStart "
            "session receipt for this session, so its continuation was not closed. "
            "Repair: memory_prefetch.py --session-id <id>, or /end-session.",
        )
        _record(
            contract,
            session_id,
            status="skipped_no_prefetch",
            receipt_id=receipt_id,
            announcement=announced or _previous(contract, session_id).get("announcement"),
        )
        return 0

    workspace = st.workspace_root()
    roots = _writeback_roots(contract, receipt_id, workspace)
    agent_id = st.bind_identity_env()
    if not agent_id:
        # Accountability: never close under a guessed or configured author.
        reason = st.unresolved_identity_reason()
        announced = _announce_state(
            contract,
            session_id,
            "identity_unresolved",
            f"L9 MEMORY WRITE-BACK — FAILED (session {session_id}): no memory identity "
            f"for this surface ({reason}); nothing was written. Every memory must name "
            "the surface that wrote it (ops/memory/agent_identity.py).",
        )
        _record(
            contract,
            session_id,
            status="identity_unresolved",
            reason=reason,
            announcement=announced or _previous(contract, session_id).get("announcement"),
        )
        return 0

    mb.ensure_importable()

    try:
        # ``from <full.dotted.module> import name`` resolves the module through
        # sys.modules by its full name (never a stale package attribute left by
        # an earlier import) and still goes through __import__, so an import
        # failure is raised HERE and classified below.
        from ops.graphiti.hydration.close_session import close_session
        from ops.memory.governance_handoff import GOVERNANCE_SCHEMA  # noqa: F401
        from ops.memory.session_handoff import HANDOFF_SCHEMA  # noqa: F401

        _bind_runtime(
            sys.modules["ops.memory.session_handoff"],
            sys.modules["ops.memory.governance_handoff"],
        )
    except ModuleNotFoundError as exc:
        # The F-13 failure: the hook reached this line on an interpreter without
        # the locked dependencies, so write-back never ran. Previously this was
        # printed as "skipped" and was indistinguishable from a healthy policy
        # skip, which is how a permanently dead close path stayed invisible.
        print(
            f"memory-writeback: RUNTIME FAILURE — missing module {exc.name!r}; "
            "write-back did NOT run (expected the locked governance interpreter)",
            file=sys.stderr,
        )
        _runtime_failure(
            contract,
            session_id,
            error="ModuleNotFoundError",
            missing_module=str(exc.name),
            interpreter=sys.executable,
        )
        return 0
    except Exception as exc:  # noqa: BLE001 - Stop-hook contract is fail-open
        # Narrowing the import guard to ModuleNotFoundError alone would leave a
        # SyntaxError, a circular ImportError, or an exception raised at module
        # scope inside close_session uncaught — and an uncaught exception on a
        # Stop hook is a traceback, not a receipt.
        print(
            f"memory-writeback: RUNTIME FAILURE ({type(exc).__name__}); write-back did NOT run",
            file=sys.stderr,
        )
        _runtime_failure(contract, session_id, error=type(exc).__name__, interpreter=sys.executable)
        return 0

    # --- Post-publish only ---------------------------------------------------
    # The close fires ONCE per publication, after it, carrying the agent's
    # comprehensive handoff — never on an ordinary turn. It used to fire on the
    # first Stop of a session, freeze a generic "Continue work in <repo>"
    # capsule from turn one, and idempotent-skip every turn after.
    started_at = pp.prefetch_started_at(contract, receipt_id)
    pending = [
        (root, pub) for root in roots if (pub := _pending_publication(root, started_at)) is not None
    ]
    if not pending:
        _record(contract, session_id, status="no_publication", roots=[str(r) for r in roots])
        return 0

    try:
        total_budget = float(os.environ.get("L9_MEMORY_WRITEBACK_BUDGET", DEFAULT_TOTAL_BUDGET))
    except ValueError:
        total_budget = DEFAULT_TOTAL_BUDGET
    deadline = time.monotonic() + total_budget

    announcements: list[str] = []
    statuses: list[str] = []
    for root, pub in pending:
        key = pub["key"]
        handoff, handoff_error = None, ""
        missing: dict[str, str] = {}
        try:
            handoff = session_handoff.load(root, pr_number=pub["number"])
        except session_handoff.HandoffError as exc:
            handoff_error = str(exc)
            missing[str(session_handoff.HANDOFF_REL)] = handoff_error
        try:
            governance_handoff.load(root, pr_number=pub["number"])
        except session_handoff.HandoffError as exc:
            missing[str(governance_handoff.GOVERNANCE_REL)] = str(exc)
        ledger_rel = HANDOFF_LEDGER_REL
        # ``requested`` alone bounds the ask to once per publication.
        # ``stop_hook_active`` is not consulted: Claude Code sets it when ANY
        # Stop hook caused the continuation (e.g. a cloud "please push" hook),
        # and honouring it skipped the request and closed without a brief.
        if missing and not pp.ledger(root, ledger_rel, key).get("requested"):
            # Ask ONCE, for both handoffs in one reason: this is the only hook
            # that blocks (the governance hook runs in parallel and never does).
            # Blocking hands the agent the schemas and one more turn; the next
            # Stop closes with what exists and each hook announces the rest.
            pp.write_ledger(
                root,
                ledger_rel,
                key,
                {"requested": True, "request_missing": missing},
                who="memory-writeback",
            )
            _record(contract, session_id, status="handoff_requested", publication=key)
            gov_rel = str(governance_handoff.GOVERNANCE_REL)
            print(
                json.dumps(
                    {
                        "decision": "block",
                        "reason": session_handoff.request_reason(
                            pr_label=pub["label"],
                            pr_number=pub["number"],
                            missing=missing,
                            workspace=str(root),
                            governance=(
                                gov_rel,
                                governance_handoff.GOVERNANCE_SCHEMA,
                                governance_handoff.example(pub["number"]),
                            ),
                        ),
                    },
                    ensure_ascii=False,
                )
            )
            return 0
        # Asked and the repository brief is still absent or invalid: close with
        # what the session has, and say LOUDLY that the handoff was not captured.

        left = max(MIN_ROOT_BUDGET, deadline - time.monotonic())
        if not writes_enabled():
            # No Memory call. The handoff files, the PR handoff comment and the
            # ledger still run: they are local or GitHub work, not Memory I/O.
            _writes_off_note("post-publish close")
            report = {"status": WRITES_OFF_STATUS, "writes": [], "warnings": []}
        else:
            try:
                report = close_session(
                    project_dir=root,
                    session_id=session_id,
                    reason=f"published {pub['label']}",
                    transcript_path=event.get("transcript_path") or event.get("transcriptPath"),
                    agent_id=agent_id,
                    is_background_agent=False,
                    dry_run=False,
                    budget=left,
                    surface="claude-session-end",
                    handoff=handoff,
                    publication=key,
                )
            except Exception as exc:  # noqa: BLE001 - fail-open, but never silent
                report = {"status": "error", "writes": [], "warnings": [type(exc).__name__]}
        text = compose_handoff_announcement(session_id, root, pub, report, handoff, handoff_error)
        if handoff is not None:
            # The brief, delivered as the PR's handoff comment (edited in place on
            # later publications); a local copy stays under the git dir. Nothing
            # is committed onto the PR (ops/reports/handoff_delivery.py).
            text += "\n" + pp.publish_report(
                "publish_session_handoff",
                root,
                pub,
                session_handoff.render(handoff).splitlines(),
                session_id=session_id,
                agent_id=str(agent_id or ""),
            )
        announcements.append(text)
        statuses.append(f"{root.name}={report.get('status')}")
        pp.write_ledger(
            root,
            ledger_rel,
            key,
            {
                "requested": True,
                "closed": str(report.get("status")),
                "handoff_captured": handoff is not None,
                "handoff_error": handoff_error,
                "continuation": (report.get("continuation") or {}).get("record_id"),
                "announcement": text,
            },
            who="memory-writeback",
        )

    announcement = "\n\n".join(announcements)
    # The close above may itself have queued relay records (continuation + close),
    # and batched hook records wait for this close: flush every relay root now on
    # a hosted surface, with the token the close already holds; elsewhere they
    # stay owed, unasked.
    _flush_at_close(st.workspace_root())
    _relay_gate(st.workspace_root(), notice_marker)
    _emit(announcement)
    _record(
        contract,
        session_id,
        announcement=announcement,
        status="ran",
        transport="memory-control-plane/v1",
        close_status=";".join(statuses) or "none",
        publications=[pub["key"] for _, pub in pending],
    )
    # Exit 0 either way: the Stop hook contract is fail-open and must not block
    # session termination. Observability lives in the announcement and receipt.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
