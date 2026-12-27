#!/usr/bin/env python3
"""SessionStart memory: health, then one bounded hydrate injected as context.

Memory is ON (operator decision M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1, superseding
the §8.9 health-only rule). SessionStart reports whether the canonical memory
runtime is bound and healthy (``MemoryControlPlaneClient.health``) and which
repository namespaces this session resolves to locally; when health is OK and
the ``claude-session-start`` envelope admits ``hydrate``, it runs ONE hydrate
across those namespaces (40 records, 2000 tokens) and injects the sections
through ``additionalContext`` (bounded by the envelope's ``max_read_records`` and
``max_token_budget``). An envelope that does not admit ``hydrate`` skips the
resume and reports it as such.
On the hosted carrier the hydrate reads the hosted store, not container scratch.
A failed or empty hydrate is reported, never fatal. ``L9_MEMORY_ENABLED=0``
disables it.

The receipt this hook writes marks that the session started and what memory
health was observed. It is no longer a precondition for repository writes
(``memory_gate.py`` contract): Stop / post-publish hooks read it as the
session-start timestamp and the repository roots in scope. A receipt records
what happened — ``prefetched`` when a resume was injected, ``health_only`` when
the runtime answered healthy but nothing was injected, ``degraded`` when it did
not answer healthy.

Mid-session repair: when the automatic SessionStart stamp is missing, run with
an explicit session id instead of guessing:

    python3 memory_prefetch.py --session-id <uuid> --workspace <owning-clone>

Find your session id as the newest
``~/.claude/projects/<project>/<uuid>.jsonl`` for this conversation.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import NamedTuple

MEM = Path(__file__).resolve().parent.parent / "memory"

#: Receipt transport tag: the contract the health probe crossed, not a tool name.
TRANSPORT = "memory-control-plane/v1"


def _governance_lib() -> Path:
    """Locate ops/scripts/lib by walking up, not by counting parents.

    A hard-coded parents[N] silently binds to the wrong directory the moment
    this hook is moved or re-nested, and the failure mode is an ImportError at
    SessionStart on a fail-open path — i.e. a silently degraded session.
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "ops" / "scripts" / "lib"
        if (candidate / "workspace_roots.py").is_file():
            return candidate
    raise ModuleNotFoundError("ops/scripts/lib/workspace_roots.py not found above this hook")


_GOV_LIB = _governance_lib()
_GOV_SCRIPTS = _GOV_LIB.parent
_GOV_AUTONOMY = _GOV_LIB.parent.parent / "autonomy"
for _path in (_GOV_LIB, _GOV_SCRIPTS, _GOV_AUTONOMY):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from surface_detect import is_claude_gate_surface  # noqa: E402
from workspace_roots import DEFAULT_MAX_ROOTS, DROPPED_CAP  # noqa: E402
from workspace_roots import select_workspace_roots as _shared_select_workspace_roots  # noqa: E402


def prefetch_agent_id(env: dict[str, str] | None = None) -> str:
    """Writer id for this prefetch run.

    The hook is Claude-owned, but ``--session-id`` is a repair override that
    also runs on Cursor. Hard-coding ``claude-code`` stamped the wrong
    surface onto Cursor hydrate blocks (SESSION_START_SPEC: a Cursor session
    contains zero ``agent_id=claude-code`` hydrate blocks).     The identity is
    DERIVED from host markers by ops/memory/agent_identity.py (``cursor`` or
    ``claude-code``). A missing or unrecognized entrypoint leaves the surface
    unknown and does not clear the actor. A configured value never overrides
    host evidence. "" when this process has no derivable actor.
    """
    return st.writer_identity(dict(os.environ if env is None else env))


#: Cloud containers put several repositories side by side. The roots in scope
#: are capped rather than unbounded — and the cap is reported in the emitted
#: text, because a silent truncation reads as "everything was covered".
#: One source: the shared selector's default (workspace_roots.DEFAULT_MAX_ROOTS),
#: so this hook and the bootstrap report can never disagree on the cap.
_MAX_HYDRATION_ROOTS = DEFAULT_MAX_ROOTS


def _repo_count(workspace: Path) -> int:
    try:
        return sum(1 for child in workspace.iterdir() if (child / ".git").exists())
    except OSError:
        return 0


def _resolves_to_own_namespace(root: Path) -> bool:
    """True when this repository resolves to a write namespace of its OWN.

    An unresolved identity has nothing to hydrate from, and filtering here
    rather than after compiling stops an unusable root from consuming a slot
    under the cap. The namespace context is the sole identity producer since
    stage C2; the shared read namespace it may add is never a write target.
    """
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        from ops.memory.namespace_context import resolve_namespace_context

        return bool(resolve_namespace_context(root).write_namespace_hint)
    except Exception:  # noqa: BLE001 — a resolver fault must not drop a root
        return True


def _hydration_roots(workspace: Path) -> list[Path]:
    """Repository roots to hydrate, in resolution order.

    A namespace identifies a REPOSITORY (rules/96, §3). Resolving one from a
    multi-repo container root matches all of them and returns none, so the
    session hydrated zero facts and every memory write was refused — while the
    store itself was healthy. When the workspace is a repository this returns
    it unchanged; when it is a container of repositories it returns the
    repositories that resolve to their own namespace, each hydrated under it.
    """
    return _hydration_selection(workspace).selected


def _hydration_selection(workspace: Path):
    """`_hydration_roots`, keeping the roots it dropped and why.

    One selection for hydration and for the bootstrap readiness report
    (``namespace_context.select_namespace_roots``), so a repository is never
    reported in scope without being hydrated. It admits one root per
    namespace: a second checkout of one repository never takes a slot under
    the cap. Falls back to the own-namespace predicate alone only when the
    shared selector cannot be imported.
    """
    # Broad by design: an import fault must not empty the selection.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        from ops.memory.namespace_context import select_namespace_roots

        return select_namespace_roots(workspace, cap=_MAX_HYDRATION_ROOTS)
    except Exception:  # noqa: BLE001
        return _shared_select_workspace_roots(
            workspace,
            cap=_MAX_HYDRATION_ROOTS,
            predicate=_resolves_to_own_namespace,
        )


def _dropped_summary(dropped: list[tuple[Path, str]]) -> str:
    """Name every excluded repository and the rule that excluded it."""
    if not dropped:
        return ""
    by_cap = [p.name for p, reason in dropped if reason == DROPPED_CAP]
    by_dup = [p.name for p, reason in dropped if reason == "duplicate_namespace"]
    by_ns = [p.name for p, reason in dropped if reason not in (DROPPED_CAP, "duplicate_namespace")]
    parts = []
    if by_cap:
        parts.append(
            f"beyond the cap of {_MAX_HYDRATION_ROOTS}, so not in scope this "
            f"session: {', '.join(by_cap)}"
        )
    if by_ns:
        parts.append(f"no namespace of their own: {', '.join(by_ns)}")
    if by_dup:
        parts.append(f"second checkout of a repository already in scope: {', '.join(by_dup)}")
    return "; ".join(parts)


sys.path.insert(0, str(MEM))

import memory_bridge as mb  # noqa: E402
import memory_state as st  # noqa: E402


def hook_session_start_payload(
    context: str, system_message: str | None = None
) -> dict[str, object]:
    """SessionStart envelope.

    ``additionalContext`` is a **string**. SESSION_START_SPEC.md §3 and the
    Claude Code provider contract both define it that way, and the host reads
    it as one: an array is not concatenated, it is not injected at all, so the
    prefetch can hydrate successfully and still deliver nothing.

    An earlier revision split the context on newlines to make stdout readable
    one field per line. That traded the wire type for presentation. The
    readability it was after is in the *content* — the context keeps its own
    newlines and its non-ASCII intact (``ensure_ascii=False`` at the emit
    site), which is what a human reading the log needs.
    """
    payload: dict[str, object] = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": context,
        }
    }
    if system_message:
        # Shown to the USER, not only the model: a memory read that failed or
        # degraded must never be discoverable only by reading the model context.
        payload["systemMessage"] = system_message
    return payload


def _emit(context: str, system_message: str | None = None) -> None:
    print(
        json.dumps(
            hook_session_start_payload(context, system_message), ensure_ascii=False, indent=2
        )
    )


def _loud_status(detail: str) -> str:
    return f"L9 MEMORY — {detail}"


def _local_namespaces(roots: list[Path]) -> list[str]:
    """Write namespaces the in-scope repositories resolve to, locally.

    ``resolve_namespace_context`` reads the namespace registry and git
    identity; it does not call memory. A root that resolves none is omitted.
    """
    from ops.memory.namespace_context import resolve_namespace_context

    namespaces: list[str] = []
    for root in roots:
        hint = resolve_namespace_context(root).write_namespace_hint
        if hint and hint != "unresolved" and hint not in namespaces:
            namespaces.append(hint)
    return namespaces


def _memory_health(session_id: str) -> dict[str, str]:
    """One bounded ``health`` call: binding, store and projection status only.

    Reads no records. ``UNBOUND`` when the runtime binding fails (the call never
    reached memory), the outcome status otherwise.
    """
    client = mb.memory_client(session_id)
    binding = getattr(client, "binding", None)
    if binding is not None and not getattr(binding, "ok", True):
        reasons = "; ".join(str(r) for r in (getattr(binding, "reasons", None) or []))
        return {"status": "UNBOUND", "detail": reasons or "memory runtime not bound"}
    outcome = client.health()
    status = "OK" if outcome.ok else str(outcome.status.value)
    detail = "" if outcome.ok else str(outcome.error or "")
    return {"status": status, "detail": detail[:300]}


#: SessionStart hydrate bounds (CANONICAL_LAW MEMORY_ON_V1 item 2). Equal to the
#: ``claude-session-start`` envelope's ``max_read_records`` / ``max_token_budget``,
#: which refuses a larger request before any call.
SESSION_HYDRATE_MAX_RECORDS = 40
SESSION_HYDRATE_TOKEN_BUDGET = 2000
#: Hard cap on injected characters, whatever the receipt carries.
SESSION_HYDRATE_MAX_CHARS = 12000
SESSION_HYDRATE_TASK = "session start: resume prior work, decisions and open items"
#: Health statuses under which canonical memory answers reads. A degraded
#: projection is not a fault (``control_plane_client._NO_FAULT_STATUSES``), so the
#: resume still runs and the user is told it is partial, not that memory is down.
_HEALTH_SERVES_READS = frozenset({"OK", "PARTIAL_PROJECTION_DEGRADED"})
_NOT_REPORTED = object()
#: Classes that carry legacy operational continuation (pickup_context and
#: session_continuation are episodic; session-end summaries are meta).
_LEGACY_CONTINUATION_CLASSES = frozenset({"episodic", "meta"})
#: What the resume asks for with State on (CANONICAL_LAW MEMORY_BEFORE_WORK_V1). On 2026-12-25
#: 26 of the 28 records served were "Continue work in <repo>" session closes, and 12 matching
#: records were dropped for the budget they used. State holds current work, so they are not asked
#: for. ``MemoryClass`` minus the two classes above.
_KNOWLEDGE_CLASSES = (
    "constraint",
    "decision",
    "procedural",
    "identity",
    "preference",
    "semantic",
    "insight",
    "observation",
)
_HISTORICAL_LABEL = " — historical; State holds current work, not current instructions"


def _state_backend_on() -> bool:
    """The CTO State backend switch (State enabled for Claude Code only)."""
    value = os.environ.get("L9_CTO_STATE_BACKEND") or ""
    return value.strip().lower() in {"1", "on", "true", "yes"}


def _hydrate_enabled() -> bool:
    """On unless memory is disabled outright (``L9_MEMORY_ENABLED=0``)."""
    memory = os.environ.get("L9_MEMORY_ENABLED") or os.environ.get("GRAPHITI_MEMORY_ENABLED")
    return (memory or "1").strip() != "0"


class _HookCarrier(NamedTuple):
    """One SessionStart resolution of the hook carrier.

    ``relay`` / ``hosted`` classify the resolved carrier against
    ``ops.memory.hook_carrier``'s own constants; ``error`` is the
    ``CarrierError`` text of an invalid one. All falsy means a local carrier,
    or a resolver that could not be imported (fail-open: a local surface).
    """

    relay: bool = False
    hosted: bool = False
    error: str | None = None


def _resolve_hook_carrier() -> _HookCarrier:
    """Resolve the hook carrier once; the resume skip and carrier lines both read it."""
    # nosemgrep: l9.baseline.python.broad-except -- SessionStart fail-open
    try:
        mb.ensure_importable()
        from ops.memory.hook_carrier import HOSTED, RELAY, CarrierError, resolve_carrier
    except Exception:  # noqa: BLE001 - SessionStart is fail-open
        return _HookCarrier()
    try:
        name = resolve_carrier()
    except CarrierError as exc:
        return _HookCarrier(error=str(exc))
    return _HookCarrier(relay=name == RELAY, hosted=name == HOSTED)


def _resume_carrier(carrier: _HookCarrier | None = None) -> str | None:
    """A skip status when the hook carrier must not serve the resume; ``None`` otherwise.

    ``relay`` reads container scratch, and an invalid carrier names no store at
    all, so both skip the hydrate. ``hosted`` and ``local`` proceed.
    """
    if carrier is None:
        carrier = _resolve_hook_carrier()
    if carrier.error is not None:
        return "skipped (invalid carrier)"
    if carrier.relay:
        return "skipped (relay carrier)"
    return None


#: The closing record of a session that had nothing of its own to say (written by
#: ops/graphiti/hydration/close_session.py from its default objective and next action). Matched
#: whole, so a record that carries anything more is kept.
_GENERIC_CLOSE = re.compile(
    r"session \S+ session_end:\S+: Continue work in \S+ "
    r"\| next: Resume from the canonical continuation and the user request "
    r"\| continuation=\S+ \| transcript=\S+ \| project=\S+"
)


def _without_generic_closes(content: str) -> tuple[str, int]:
    """``content`` minus its boilerplate session closes, and how many were left out."""
    records = [part.strip() for part in re.split(r"\n\s*\n", content) if part.strip()]
    kept = [part for part in records if not _GENERIC_CLOSE.fullmatch(part)]
    if len(kept) == len(records):
        return content, 0
    return "\n\n".join(kept), len(records) - len(kept)


def _session_resume(
    session_id: str,
    workspace: Path,
    group_ids: list[str],
    client: object | None = None,
    carrier: _HookCarrier | None = None,
) -> tuple[str, list[str]]:
    """One bounded hydrate across this session's namespaces (MEMORY_ON_V1 item 2).

    Returns ``(status, lines)``: ``status`` is ``hydrated``, ``empty``,
    ``skipped`` or the outcome status of a failed read; ``lines`` is the
    resume block to inject (empty unless hydrated). Never raises. A session bound to a
    campaign resumes that campaign's knowledge instead (``_campaign_resume``).
    """
    if not group_ids or not _hydrate_enabled():
        return "skipped", []
    # On the relay carrier a hook read would answer from this container's
    # scratch runtime, not the shared store; MEMORY_ON_V1 forbids injecting
    # that as resume. Decided before any client is built, so no call is made.
    skip = _resume_carrier(carrier)
    if skip is not None:
        return skip, []
    try:
        if client is None:
            client = mb.memory_client(session_id)
        # The claude-session-start envelope must admit ``hydrate`` before this
        # read runs; until it does, the resume is skipped, never refused noisily.
        envelope = getattr(client, "envelope", None)
        if envelope is not None and not envelope.permits("hydrate"):
            return "skipped (envelope does not admit hydrate)", []
        # A session bound to a campaign gets that work's knowledge back, not the generic
        # resume. Unbound, or nothing retrieved yet, it answers None and nothing changes.
        campaign = _campaign_resume(session_id, client, workspace)
        if campaign is not None:
            return campaign
        outcome = client.hydrate(  # type: ignore[attr-defined]
            SESSION_HYDRATE_TASK,
            workspace=str(workspace),
            write_namespace_hint=group_ids[0],
            read_namespace_hints=group_ids,
            token_budget=SESSION_HYDRATE_TOKEN_BUDGET,
            max_records=SESSION_HYDRATE_MAX_RECORDS,
            memory_classes=_KNOWLEDGE_CLASSES if _state_backend_on() else (),
        )
    except Exception as exc:  # noqa: BLE001 - fail-open, reported
        return f"error:{type(exc).__name__}", []
    if not outcome.ok:
        detail = str(getattr(outcome, "error", "") or "")[:200]
        return f"{outcome.status.value}" + (f" ({detail})" if detail else ""), []
    receipt = outcome.receipt
    sections = [s for s in getattr(receipt, "sections", ()) if str(s.content).strip()]
    if not sections:
        return "empty", []
    lines = [
        f"### memory resume (SessionStart hydrate; namespaces={', '.join(group_ids)}; "
        f"max_records={SESSION_HYDRATE_MAX_RECORDS}; "
        f"token_budget={SESSION_HYDRATE_TOKEN_BUDGET})",
        "Advisory memory, not repository truth: verify against the code before acting.",
    ]
    used = 0
    generic = 0
    state_on = _state_backend_on()
    for section in sections:
        content, left_out = _without_generic_closes(str(section.content).strip())
        generic += left_out
        if not content:
            continue
        label = str(section.memory_class)
        if state_on and label in _LEGACY_CONTINUATION_CLASSES:
            # State–Memory Integration M4 (CTO ANSWER CC-22, Q5a): with State on,
            # State says what work is current. Pickups and session continuations
            # stay visible as evidence, labelled so they are never read as the
            # current task or next action.
            label += _HISTORICAL_LABEL
        block = f"[{label}]\n{content}"
        if used + len(block) > SESSION_HYDRATE_MAX_CHARS:
            lines.append("[truncated: injection cap reached]")
            break
        lines.append(block)
        used += len(block)
    if generic:
        lines.append(
            f"[{generic} session-close record(s) left out: each says only to continue work in "
            "its repository]"
        )
    # Served is not the same as complete (L9-UNKNOWN-001): say when memory matched
    # records it did not serve, or did not report whether it left any out. A
    # receipt type without the field (an older client) says nothing either way.
    dropped = getattr(receipt, "dropped_record_ids", _NOT_REPORTED)
    if dropped is None:
        lines.append(
            "[coverage unknown: the hydrate receipt did not report records left out; "
            "hydrate the task on demand before relying on absence]"
        )
    elif dropped is not _NOT_REPORTED and dropped:
        lines.append(
            f"[partial: {len(dropped)} matching record(s) not served within the "
            f"{SESSION_HYDRATE_TOKEN_BUDGET}-token budget; hydrate the task on demand]"
        )
    return "hydrated", lines


def _campaign_resume(
    session_id: str, client: object, workspace: Path
) -> tuple[str, list[str]] | None:
    """``ops.memory.state_task.resume``; a fault there leaves the generic resume in place."""
    # nosemgrep: l9.baseline.python.broad-except -- SessionStart fail-open
    try:
        mb.ensure_importable()
        from ops.memory import state_task

        return state_task.resume(session_id, client, str(workspace))
    except Exception:  # noqa: BLE001 - SessionStart is fail-open
        return None


def _close_status(roots: list[Path], session_id: str) -> tuple[list[str], list[str], list[str]]:
    """Open this session per root; name prior sessions left unclosed, those whose
    close was switched off on purpose, and those skipped because Graphiti was disabled.

    Local receipts only — this check makes no memory call (the one SessionStart
    read is ``_session_resume``, MEMORY_ON_V1). Writing the open latch rotates the previous session
    into ``previous_opened.json``; a prior session with no successful close
    receipt is a lifecycle CLOSE_GAP (ADR-0032), repaired by ``/end-session``.
    A close that did not run because it is off (``skipped_disabled``,
    CANONICAL_LAW §8.18) failed nothing and owes no repair, so it is reported
    separately and never as a gap. A close skipped because Graphiti itself was
    disabled (``skipped_graphiti_disabled``) is a different cause again, reported
    under its own status. ``.l9/`` is git-excluded in every governed workspace
    (``ops/scripts/lib/session_git_excludes.sh``).
    """
    # nosemgrep: l9.baseline.python.broad-except -- SessionStart fail-open
    try:
        from ops.graphiti.hydration.session_latches import (
            close_disabled_reason,
            close_gap_reason,
            graphiti_disabled_reason,
            write_open_latch,
        )
    except Exception:  # noqa: BLE001 - visibility aid, never a SessionStart failure
        return [], [], []
    gaps: list[str] = []
    disabled: list[str] = []
    graphiti_off: list[str] = []
    for root in roots:
        try:
            write_open_latch(root, session_id)
            reason = close_gap_reason(root, session_id)
            off = "" if reason else close_disabled_reason(root, session_id)
            no_graphiti = "" if reason or off else graphiti_disabled_reason(root, session_id)
        except (OSError, ValueError):
            continue
        if reason:
            gaps.append(f"{root.name}: {reason}")
        elif off:
            disabled.append(f"{root.name}: {off}")
        elif no_graphiti:
            graphiti_off.append(f"{root.name}: {no_graphiti}")
    return gaps, disabled, graphiti_off


def _close_report(roots: list[Path], session_id: str) -> tuple[list[str], list[str]]:
    """The prior sessions left unclosed and those switched off; see ``_close_status``."""
    gaps, disabled, _graphiti_off = _close_status(roots, session_id)
    return gaps, disabled


def _close_gaps(roots: list[Path], session_id: str) -> list[str]:
    """The prior sessions left unclosed (CLOSE_GAP); see ``_close_report``."""
    return _close_report(roots, session_id)[0]


def close_lines(
    gaps: list[str], disabled: list[str], graphiti_off: list[str] | tuple[str, ...] = ()
) -> list[str]:
    """SessionStart lines for the prior close: a gap asks for repair; a disabled close and a
    Graphiti-disabled skip do not, and each has its own status."""
    lines = [f"CLOSE_GAP {gap}" for gap in gaps]
    if gaps:
        lines.append("REPAIR: /end-session")
    lines.extend(f"CLOSE_DISABLED {item}" for item in disabled)
    lines.extend(f"CLOSE_GRAPHITI_DISABLED {item}" for item in graphiti_off)
    return lines


def _carrier_lines(namespaces: list[str], carrier: _HookCarrier | None = None) -> list[str]:
    """SessionStart lines for the relay / hosted carrier; empty on a local surface."""
    if carrier is None:
        carrier = _resolve_hook_carrier()
    if carrier.error is not None:
        return [f"hook_carrier=INVALID ({carrier.error}); hook-lane writes are refused"]
    if not (carrier.relay or carrier.hosted):
        return []
    targets = json.dumps(namespaces or ["<namespace>"])
    hydrate_line = (
        f'hydrate_shared=call memory_hydrate {{"task": "<task>", "namespaces": {targets}}} '
        + "on the account connector (not the operator CLI)"
    )
    if carrier.hosted:
        return [
            "hook_carrier=hosted — hook records go straight to the shared Memory 3.0 store as "
            + "the hook principal (ADR-0055); the local runtime health above is container "
            + "scratch, not that store",
            hydrate_line,
            "relay_writes=only records the hosted transport could not carry are queued; the "
            + "Stop hook drains them itself and never asks you for them",
        ]
    carrier_line = (
        "hook_carrier=relay — the shared Memory 3.0 store is the account-managed L9 Memory "
        + "connector; the local runtime health above is container scratch, not that store"
    )
    relay_line = (
        "relay_writes=hook records are kept in the relay outbox (no hook credential bound); "
        + "nothing is asked of you and the Stop hook never blocks for them (ADR-0055) — "
        + "`python -m ops.memory.relay status` shows what is owed"
    )
    return [carrier_line, hydrate_line, relay_line]


def main() -> int:
    parser = argparse.ArgumentParser(prog="memory_prefetch")
    parser.add_argument(
        "--session-id",
        default=None,
        help=(
            "repair: the RAW chat id for the writer receipt (and the session id "
            "when stdin has none) — exactly what memory_gate.py names in its "
            "denial. The receipt key is composed here, once; a precomposed "
            "<writer>__<chat> key for this writer is reduced, never doubled. "
            "Newest ~/.claude/projects/<project>/<uuid>.jsonl"
        ),
    )
    parser.add_argument(
        "--workspace",
        default=None,
        help=(
            "git root of the repository being mutated. Repair from a session "
            "opened in a different clone MUST pass this so the receipt and "
            "hydrate namespace match the edited repo, not the session cwd."
        ),
    )
    args = parser.parse_args()

    # Canonical surface guard. --session-id is the explicit repair override;
    # ordinary hook execution must never infer Claude identity from a private
    # marker list.
    if not is_claude_gate_surface() and not args.session_id:
        print(
            "memory_prefetch: skipped — canonical surface detector says this is not Claude",
            file=sys.stderr,
        )
        return 0
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        event = {}
    try:
        session_id = st.resolve_session_id(event=event, cli_arg=args.session_id)
    except ValueError:
        session_id = args.session_id or os.environ.get("CURSOR_SESSION_ID") or "unknown-session"
    # One composition of the writer receipt key, from the same raw identity the
    # gate names in its denial hint (audit P573-F1): the file stamped here is
    # the file the gate looks up.
    try:
        writer_agent, receipt_chat = st.receipt_identity(event=event, cli_arg=args.session_id)
        receipt_id = st.compose_receipt_id(writer_agent, receipt_chat)
    except ValueError:
        receipt_id = ""
    chat_id, _chat_key = st.extract_chat_id(event)

    try:
        contract = st.load_contract()
    except (OSError, json.JSONDecodeError):
        return 0

    session_ws = st.workspace_root()
    if args.workspace:
        workspace = Path(args.workspace).expanduser().resolve()
    else:
        workspace = session_ws
    # Derived identity overwrites a configured value (the health probe's hook
    # principal reads it). The later receipt uses the in-scope namespaces, so
    # this site does not resolve them early.
    st.bind_identity_env()

    # BEFORE root selection: the namespace predicate imports ops.memory from the
    # governance root, and its except-branch fails OPEN so a resolver fault can
    # never cost the session its memory. Selected before the path was set, that
    # open failure was silent and unconditional — every root looked eligible.
    mb.ensure_importable()
    selection = _hydration_selection(workspace)
    roots, dropped = selection.selected, selection.dropped

    try:
        group_ids = _local_namespaces(roots)
        health = _memory_health(session_id)
        serves_reads = health["status"] in _HEALTH_SERVES_READS
        partial = serves_reads and health["status"] != "OK"
        degraded = not serves_reads or not group_ids
        # One carrier resolution per SessionStart: the resume skip and the
        # carrier lines below both read it, so the two can never disagree.
        hook_carrier = _resolve_hook_carrier()
        resume_status, resume_lines = (
            _session_resume(session_id, workspace, group_ids, carrier=hook_carrier)
            if serves_reads
            else ("skipped", [])
        )
        # Requested = the in-scope repositories' own namespaces (explicit
        # L9_MEMORY_NAMESPACES aside), never a governance-repo constant.
        namespaces = st.resolve_namespaces(contract, group_ids)
        if not receipt_id:
            raise ValueError("refused to stamp a session receipt without a writer identity")
        st.write_receipt(
            contract,
            receipt_id,
            {
                "session_id": session_id,
                "agent_id": st.extract_writer_agent_id(event),
                "conversation_id": chat_id,
                "namespaces": namespaces,
                "transport": TRANSPORT,
                "group_id": group_ids[0] if len(group_ids) == 1 else "",
                "group_ids": group_ids,
                # Repository roots in scope for this session. Nothing was read
                # from memory for them; Stop hooks use them to place write-back.
                "roots": [str(r) for r in roots],
                "memory_health": health,
                "session_hydrate": resume_status,
                # A receipt records what HAPPENED: ``prefetched`` when SessionStart
                # injected a bounded resume (MEMORY_ON_V1), ``health_only`` when the
                # hydrate returned nothing to inject, ``degraded`` when memory did
                # not answer healthy or no repository resolved a namespace.
                "status": (
                    "degraded"
                    if degraded
                    else ("prefetched" if resume_status == "hydrated" else "health_only")
                ),
                "degraded": degraded,
                "exclusive_bind": bool(args.workspace),
            },
            workspace=session_ws,
        )
        resolved = ", ".join(group_ids) if group_ids else "unresolved"
        lines = [
            f"L9 memory: ON at SessionStart (CANONICAL_LAW MEMORY_ON_V1); hydrate={resume_status}",
            f"health={health['status']}"
            + (f" ({health['detail']})" if health.get("detail") else ""),
            f"transport={TRANSPORT}",
            f"namespace={resolved}",
            f"requested={', '.join(namespaces) or 'none'}",
            'on_demand=python -m ops.memory.cli hydrate "<task>" --workspace <repo>',
            "rule=03-graphiti-memory",
            "skill=l9-graphiti-memory",
            "law=CANONICAL_LAW §8",
            "note=Repository writes do not require memory hydration.",
            "isolation=dedicated worktree + branch off origin/main + publication gate",
            "phase_lock=not required",
        ]
        carrier_lines = _carrier_lines(group_ids, hook_carrier)
        if carrier_lines:
            # Relay carrier (CANONICAL_LAW §8.11): health above is the LOCAL
            # runtime's, which is container scratch here, not the shared store.
            lines[1:1] = carrier_lines
        gaps, disabled, graphiti_off = _close_status(roots, session_id)
        lines[1:1] = close_lines(gaps, disabled, graphiti_off)
        if len(roots) > 1:
            dropped_note = _dropped_summary(dropped)
            lines.insert(
                1,
                f"multi_repo={len(roots)} of {_repo_count(workspace)} repositories under "
                f"{workspace} in scope" + (f"; excluded={dropped_note}" if dropped_note else ""),
            )
        loud = None
        if degraded:
            loud = _loud_status(
                "DEGRADED at session start: "
                + (
                    f"memory health {health['status']}"
                    + (f" ({health['detail']})" if health.get("detail") else "")
                    if not serves_reads
                    else f"namespace unresolved for {', '.join(r.name for r in roots) or workspace}"
                )
                + ". Repository work is unaffected; memory reads and writes may fail. "
                "Repair: make memory-readiness."
            )
        elif partial:
            # Not an outage: canonical memory answered and the resume ran.
            loud = _loud_status(
                f"PARTIAL at session start: memory health {health['status']}"
                + (f" ({health['detail']})" if health.get("detail") else "")
                + ". Canonical memory answered and the resume was read; graph or "
                "projection results may be incomplete."
            )
        if gaps:
            loud = (loud + " " if loud else "") + _loud_status(
                f"CLOSE_GAP: {len(gaps)} prior session(s) left unclosed "
                f"({'; '.join(gaps)}). Repair: /end-session."
            )
        if dropped:
            loud = (loud + " " if loud else "") + _loud_status(
                f"OUT OF SCOPE this session: {_dropped_summary(dropped)}."
            )
        lines.extend(resume_lines)
        _emit("\n".join(line for line in lines if line), loud)
    except Exception as exc:  # fail-open, never silent
        _emit(
            "L9 memory: health check FAILED at SessionStart ("
            f"{exc}). No session receipt written. Repository work is unaffected; "
            "memory reads and writes may fail until the canonical memory runtime is bound "
            "(make memory-readiness).",
            _loud_status(
                f"health check FAILED at session start ({type(exc).__name__}). "
                "Repair: make memory-readiness."
            ),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
