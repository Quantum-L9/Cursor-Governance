#!/usr/bin/env python3
"""PreToolUse gate: a registered /lcto swarm child never reaches across sessions.

The CTO operating protocol (governance/cto-mode/MODE.yaml ``invariants``) says swarm
agents never call cross-session messaging tools: they report by ``CTO-STATUS:`` /
``CTO-QUESTION:`` / ``CTO-BLOCKER:`` lines in their own transcript, which the CTO reads,
and a cross-session call from a child would need an operator approval the protocol rules
out. Until this gate only the launch prompt said so.

A session registered as a child (``ops/autonomy/session_role.py``) is denied every tool
that sends to, creates, schedules into or steers another session. Read-only session
tools (``get_session``, ``list_*``) stay allowed. Every other session is unaffected: the
role only narrows authority (L9-MONOTONIC-001).

Registration is the child's own first action, so a child launched with a hand-written
brief never registers and was never gated. The launch side closes that gap: any
``create_session`` whose ``append_system_prompt`` lacks the CTO child prompt's REPORTING
rule (the verbatim ``cto_mode.py child-prompt`` output) is denied. Every launched coding
agent therefore carries "never message any session; report only in your own
transcript" from its first turn. Human breakglass:
``L9_UNBRIEFED_LAUNCH_AUTHORIZED=<reason>`` (a reason, not a bare flag).

A CTO that reports to a master CTO (operator ruling 2026-11-30) is a CTO and keeps
these tools, because it runs its own swarm. Its reporting line adds two denials: it never
steers its master (interrupt, archive, unarchive, retitle, retag), and it never launches
another CTO. It may send its master a report line (operator ruling 2026-11-30); its
transcript stays the record. Its launches are an allowlist, never a denylist: the
``append_system_prompt`` must be exactly the canonical coding-agent prompt
(``cto_mode.py child-prompt`` / ``launch-spec``, rendered from the mode contract), and
a launch carrying ``register-cto`` or the ``role:cto`` tag is denied whatever its prompt
says. The unbriefed-launch breakglass does not lift this rule.

G13 role gates (amendment 2026-12-02):

* A session registered as ``auditor`` is denied every cross-session tool, like a child;
  a session whose role record exists but cannot be read is denied them too (fail closed).
* An auditor launch (``register-auditor`` in ``append_system_prompt``, with the REPORTING
  rule and no ``register-cto``) is admitted for any CTO, a reporting CTO included; a
  second one is refused while the CTO's pool records an auditor.
* Pool (D6): when the calling CTO has a pool record (``session_role.read_pool``), steering
  (interrupt, archive, unarchive, retitle, retag) a target outside the pool and the CTO's
  master is refused; an unreadable pool record refuses steering. Messaging is not
  steering: a CTO may ``send_message`` to any session, for example another repository's
  CTO (operator ruling 2026-12-03 retiring the D6 messaging restriction, which the
  operator never asked for and which blocked a cross-campaign handoff). Swarm children
  and auditors stay denied every cross-session tool, as above.
* HOLD: while ``.l9/cto-mode/campaign.json`` exists in the session's workspace,
  ``create_session`` and a ``send_message`` carrying ``CTO ASSIGN`` are refused when the
  campaign's registry record (G04b) says held, or when any repository's record cannot be
  read. A hold is released only by ``cto_campaign.py release --decision <answered id>``.

/lcto-pec (governance/lcto-pec-mode/MODE.yaml): a session whose workspace holds its own
``.l9/lcto-pec-mode/session.json`` receipt (``cto_mode.py on --mode lcto-pec``) is a sub-CTO
whose workers are PEC container coding agents; its ``create_session`` is denied, except its
auditors (TWO AUDITORS PER CTO, at most two live): a launch whose prompt is exactly
``cto_mode.py launch-spec --role auditor`` for its own session. That launch then meets the
reporting-CTO, G13 two-live-auditors-per-pool and HOLD checks unchanged. The mode is read from
that receipt, never from session_role; without a receipt nothing changes.

Contract: stdin is the Claude PreToolUse payload; a deny prints the standard
``permissionDecision: deny`` document and exits 0; no decision exits 0 silently.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import session_role  # noqa: E402

REMOTE_PREFIX = "mcp__claude-code-remote__"
#: Tools that send to, create, schedule into or steer another session.
CROSS_SESSION_TOOLS = frozenset(
    {
        "send_message",
        "create_session",
        "send_later",
        "create_trigger",
        "update_trigger",
        "delete_trigger",
        "fire_trigger",
        "interrupt_session",
        "archive_session",
        "unarchive_session",
        "set_session_tags",
        "set_session_title",
    }
)
REASON = (
    "denied: this session is a registered /lcto swarm child "
    "(ops/autonomy/session_role.py). Swarm agents never call cross-session tools "
    "(governance/cto-mode/MODE.yaml invariants.swarm_never_pings_operator); report to "
    "the CTO with CTO-STATUS:, CTO-QUESTION: or CTO-BLOCKER: lines in your own reply."
)


#: First words of the REPORTING rule in governance/cto-mode/MODE.yaml child_prompt.
#: tests/ops/autonomy/test_swarm_role_gate_launch.py fails if the two drift apart.
CHILD_REPORTING_SENTINEL = (
    "REPORTING (this rule overrides any other reporting instruction you receive)"
)
LAUNCH_REASON = (
    "denied: create_session without the CTO child prompt. Every launched coding agent "
    "must carry the REPORTING rule (never message any session; report only in its own "
    "transcript, which the CTO reads). Build the launch with "
    "`cto_mode.py launch-spec --cto-session <self> --model <m> --lane-repo <owner/name> "
    "--brief <path>` (--brief is required for a coding-agent launch) and pass "
    "append_system_prompt unchanged "
    "(commands/lcto.md, governance/cto-mode/MODE.yaml child_launch_rules)."
)
#: First words of the ROLE line in MODE.yaml reporting_cto_system_prompt. That prompt
#: carries the same REPORTING sentinel, so the launch rule above admits it unchanged.
REPORTING_CTO_ROLE_SENTINEL = "ROLE: CTO reporting to a master CTO"
#: Signals of a CTO launch, denied to a reporting CTO independently of the prompt text.
CTO_REGISTRATION_MARKER = "register-cto"
CTO_ROLE_TAG = "role:cto"
#: Where the canonical child prompt names its CTO; the prompt is re-rendered from it.
_CHILD_CTO_SESSION = re.compile(r"register-child --cto-session ([A-Za-z0-9_-]+)")
#: Tools that steer one other session by ``session_id``. A reporting CTO may send its
#: master a message (operator ruling 2026-11-30), so ``send_message`` is not one of them.
STEERING_TOOLS = frozenset(
    {
        "interrupt_session",
        "archive_session",
        "unarchive_session",
        "set_session_title",
        "set_session_tags",
    }
)
CTO_UPWARD_REASON = (
    "denied: this CTO reports to a master CTO (ops/autonomy/session_role.py) and the "
    "target is that master. It never steers the master (interrupt, archive, unarchive, "
    "retitle, retag); it reports with CTO-STATUS:, CTO-QUESTION: or CTO-BLOCKER: lines "
    "in its own reply and may send the master the same line "
    "(governance/cto-mode/MODE.yaml invariants.cto_reports_to_master)."
)
CTO_TIER_REASON = (
    "denied: a CTO that reports to a master CTO launches coding agents only. Only the "
    "master launches CTOs "
    "(governance/cto-mode/MODE.yaml invariants.cto_reports_to_master)."
)
AUDITOR_REGISTRATION_MARKER = "register-auditor"
AUDITOR_REASON = (
    "denied: this session is a registered /lcto auditor (ops/autonomy/session_role.py). "
    "An auditor never calls cross-session tools; it reports with CTO-STATUS:, CTO-QUESTION: "
    "or CTO-BLOCKER: lines in its own reply."
)
UNKNOWN_ROLE_REASON = (
    "denied: this session's role record exists but cannot be read "
    "(ops/autonomy/session_role.py), so its authority is Unknown; cross-session tools fail "
    "closed. Re-register (register-child / register-cto / register-auditor) and retry."
)
#: Refusal of an auditor above ``session_role.MAX_POOL_AUDITORS``. The name dates from the limit
#: of one (operator 2026-12-08), raised to two on 2026-12-31 (TWO AUDITORS PER CTO).
SECOND_AUDITOR_REASON = (
    "denied: a CTO's pool holds at most two live auditors (G13), and this call would exceed "
    "that, or the archive record that tells an auditor from a coding agent cannot be read. "
    "Archive one auditor first (its pool entry is removed on archive)."
)
POOL_REASON = (
    "denied: the target is not in this CTO's pool or its master (G13, D6). A CTO steers only "
    "the sessions it launched (pool record {pool}); report anything else to the master. A "
    "session you launched that the record misses (an archived child included) is recorded "
    "from the host's parent_session_id by list_sessions(children: true) or get_session on it."
)
ARCHIVED_MEMBER_REASON = (
    "denied: the target is not in this CTO's pool record: {targets} was archived from it "
    "(pool record {pool}), and an archived session is not re-recorded until the host proves "
    "parentage. Remedy: call mcp__claude-code-remote__get_session with session_id={first} "
    "(or list_sessions with children: true); a host parent_session_id equal to this CTO "
    "re-records it, then retry unarchive_session (G13, POOL-UNARCHIVE)."
)
POOL_UNREADABLE_REASON = (
    "denied: this CTO's pool record cannot be read ({detail}); steering fails closed (G13)."
)
CAP_LIFT = re.compile(r"^cap:(?P<owner>[^:]+):(?P<role>cto|coding):(?P<n>\d+)$")
CAP_REASON = (
    "denied: pool cap for {kind}: count {count} exceeds cap {cap}. "
    "Reclaim a slot by standing down a completed agent, or record a lift with "
    "cto_campaign.py decide ask and decide answer --conditions cap:{owner}:{kind}:<n>."
)
HOLD_REASON = (
    "denied: campaign {campaign} is on HOLD in its registry record (G04b) on {repo}. No "
    "launch or CTO ASSIGN until the operator's answered decision releases it "
    "(cto_campaign.py release --decision <id>)."
)
HOLD_UNREADABLE_REASON = (
    "denied: a campaign record exists in this workspace but its HOLD state cannot be read "
    "({detail}); launches and CTO ASSIGN fail closed (G13)."
)
CTO_ASSIGN_MARKER = "CTO ASSIGN"
#: Steering for the pool rule: everything that changes another session's state. Messaging
#: (``send_message``) is deliberately absent (operator ruling 2026-12-03).
POOL_STEERING_TOOLS = frozenset(STEERING_TOOLS)
_BREAKGLASS_ENV = "L9_UNBRIEFED_LAUNCH_AUTHORIZED"
_NOT_A_REASON = frozenset({"", "1", "0", "true", "false", "yes", "no", "on", "off"})


def _launch_authorized() -> bool:
    return os.environ.get(_BREAKGLASS_ENV, "").strip().lower() not in _NOT_A_REASON


def _launch_reason(tool_name: str, event: dict[str, Any] | None) -> str | None:
    """Deny a session launch whose system prompt lacks the child REPORTING rule."""
    if tool_name != REMOTE_PREFIX + "create_session":
        return None
    tool_input = (event or {}).get("tool_input")
    prompt = tool_input.get("append_system_prompt") if isinstance(tool_input, dict) else None
    if isinstance(prompt, str) and CHILD_REPORTING_SENTINEL in prompt:
        return None
    return None if _launch_authorized() else LAUNCH_REASON


def _targets(tool_input: Any) -> set[str]:
    """Session ids a call addresses (``session_id`` and ``session_ids``)."""
    if not isinstance(tool_input, dict):
        return set()
    ids = tool_input.get("session_ids")
    values = [tool_input.get("session_id"), *(ids if isinstance(ids, list) else [])]
    return {value.strip() for value in values if isinstance(value, str) and value.strip()}


def _is_canonical_child_prompt(prompt: str) -> bool:
    """True only when ``prompt`` is the rendered coding-agent prompt, byte for byte.

    The CTO session is read from the prompt's own registration line and the prompt is
    re-rendered from the mode contract with it; any edit fails the comparison. A contract
    that cannot be loaded admits nothing (fail closed).
    """
    match = _CHILD_CTO_SESSION.search(prompt)
    if match is None:
        return False
    # nosemgrep: l9.baseline.python.broad-except -- unreadable: no launch
    try:
        import cto_mode  # noqa: PLC0415 - loaded only for a reporting CTO's launch
        import projection_mode  # noqa: PLC0415

        expected = projection_mode.render_child_prompt(cto_mode.load_contract(), match.group(1))
    except Exception:  # noqa: BLE001 - an unreadable contract admits no launch
        return False
    return prompt == expected


def _is_auditor_launch(tool_input: Any) -> bool:
    prompt = tool_input.get("append_system_prompt") if isinstance(tool_input, dict) else None
    return (
        isinstance(prompt, str)
        and AUDITOR_REGISTRATION_MARKER in prompt
        and CHILD_REPORTING_SENTINEL in prompt
        and CTO_REGISTRATION_MARKER not in prompt
    )


def _is_cto_launch(tool_input: Any) -> bool:
    if not isinstance(tool_input, dict):
        return False
    tags = tool_input.get("tags")
    tag_values = tags if isinstance(tags, list) else [tags]
    if any(isinstance(tag, str) and tag.strip().lower() == CTO_ROLE_TAG for tag in tag_values):
        return True
    prompt = tool_input.get("append_system_prompt")
    return isinstance(prompt, str) and CTO_REGISTRATION_MARKER in prompt


def _pool_role_counts(pool: dict[str, Any] | None) -> tuple[int, int]:
    """Live CTO and coding counts. Auditors omitted; unknown roles count as coding."""
    cto = coding = 0
    if not pool:
        return 0, 0
    for member in pool.get("members") or []:
        if not isinstance(member, dict):
            coding += 1
            continue
        role = member.get("role")
        if role == session_role.ROLE_AUDITOR:
            continue
        if role == session_role.ROLE_CTO:
            cto += 1
        else:
            coding += 1
    return cto, coding


def _default_caps(is_reporting: bool, n_cto: int, n_coding: int) -> tuple[int, int]:
    if is_reporting:
        return 0, 5
    if n_cto == 0:
        return (5 if n_coding else 10), 5
    if n_coding == 0:
        return 10, 0
    return 5, 10


def _lifted_cap(workspace: Path, owner: str, kind: str) -> int | None:
    try:
        import cto_campaign  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - no lift without a readable decision record
        return None
    try:
        document = cto_campaign.load_decisions(workspace)
    except Exception:  # noqa: BLE001
        return None
    lifted: int | None = None
    for decision in document.get("decisions") or []:
        if not isinstance(decision, dict) or decision.get("state") != "answered":
            continue
        match = CAP_LIFT.match(str(decision.get("conditions") or ""))
        if match is None:
            continue
        if match.group("owner") != owner or match.group("role") != kind:
            continue
        lifted = int(match.group("n"))
    return lifted


def _cap_reason(
    event: dict[str, Any] | None, session_id: str | None, pool: dict[str, Any] | None
) -> str | None:
    """Deny a /lcto CTO launch that would put the pool above its D-1 D-7 cap."""
    if not session_id:
        return None
    cwd = str((event or {}).get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    workspace = Path(cwd)
    if session_role.cto_session_mode(session_id, workspace) != "lcto":
        return None
    tool_input = (event or {}).get("tool_input")
    if _is_auditor_launch(tool_input):
        return None
    launching_cto = _is_cto_launch(tool_input)
    n_cto, n_coding = _pool_role_counts(pool)
    if launching_cto:
        n_cto += 1
    else:
        n_coding += 1
    reporting = bool(session_role.reporting_cto_record(session_id))
    cto_cap, coding_cap = _default_caps(reporting, n_cto, n_coding)
    lifted_cto = _lifted_cap(workspace, session_id, "cto")
    lifted_coding = _lifted_cap(workspace, session_id, "coding")
    if lifted_cto is not None:
        cto_cap = lifted_cto
    if lifted_coding is not None:
        coding_cap = lifted_coding
    if n_cto <= cto_cap and n_coding <= coding_cap:
        return None
    if n_cto > cto_cap:
        return CAP_REASON.format(kind="cto", count=n_cto, cap=cto_cap, owner=session_id)
    return CAP_REASON.format(kind="coding", count=n_coding, cap=coding_cap, owner=session_id)


def _reporting_cto_launch_reason(tool_input: Any) -> str | None:
    """A reporting CTO launches coding agents and its auditor only."""
    if not isinstance(tool_input, dict):
        return CTO_TIER_REASON
    tags = tool_input.get("tags")
    tag_values = tags if isinstance(tags, list) else [tags]
    if any(isinstance(tag, str) and tag.strip().lower() == CTO_ROLE_TAG for tag in tag_values):
        return CTO_TIER_REASON
    prompt = tool_input.get("append_system_prompt")
    if not isinstance(prompt, str):
        return LAUNCH_REASON
    if CTO_REGISTRATION_MARKER in prompt:
        return CTO_TIER_REASON
    if _is_auditor_launch(tool_input):
        return None
    if _is_canonical_child_prompt(prompt):
        return None
    # Without the REPORTING rule this is an unbriefed launch; with it, a non-canonical
    # prompt is not a coding agent's. Either way it is denied, and no breakglass lifts it.
    return LAUNCH_REASON if CHILD_REPORTING_SENTINEL not in prompt else CTO_TIER_REASON


def _reporting_cto_reason(tool_name: str, event: dict[str, Any] | None, master: str) -> str | None:
    """What a CTO that reports to a master may not do: steer it, or launch a CTO."""
    short = tool_name[len(REMOTE_PREFIX) :]
    tool_input = (event or {}).get("tool_input")
    if short == "create_session":
        return _reporting_cto_launch_reason(tool_input)
    if short in STEERING_TOOLS:
        if master and master in _targets(tool_input):
            return CTO_UPWARD_REASON
    return None


def _pool_reason(
    short: str, event: dict[str, Any] | None, session_id: str | None, master: str
) -> str | None:
    """At most two auditors per pool, and steering only inside the pool (or toward the master)."""
    tool_input = (event or {}).get("tool_input")
    try:
        pool = session_role.read_pool(session_id or "")
    except session_role.PoolUnreadable as exc:
        if short == "create_session" or short in POOL_STEERING_TOOLS:
            return POOL_UNREADABLE_REASON.format(detail=exc)
        return None
    if pool is None:
        if short == "create_session":
            return _cap_reason(event, session_id, None)
        return None
    if short == "create_session":
        if (
            _is_auditor_launch(tool_input)
            and len(session_role.pool_auditors(pool)) >= session_role.MAX_POOL_AUDITORS
        ):
            return SECOND_AUDITOR_REASON
        return _cap_reason(event, session_id, pool)
    if short in POOL_STEERING_TOOLS:
        targets = _targets(tool_input)
        allowed = session_role.pool_member_ids(pool) | ({master} if master else set())
        if short == "unarchive_session":
            return _unarchive_reason(targets, allowed, pool, session_id or "")
        if targets - allowed:
            return POOL_REASON.format(pool=session_role.pool_path(session_id or ""))
    return None


def _unarchive_reason(
    targets: set[str], allowed: set[str], pool: dict[str, Any], cto: str
) -> str | None:
    """Unarchive only inside the pool, never above two live auditors (G13).

    Archiving removes a child from the pool record, so its unarchive is refused until the
    host proves parentage: ``get_session`` on it (or a ``list_sessions(children: true)``
    sweep) whose ``parent_session_id`` is this CTO re-records it (``swarm_pool_posttool``).
    When every refused target is one this CTO archived (``pool_archive``), the refusal names
    that remedy (POOL-UNARCHIVE); a foreign session, or an unreadable archive record, gets
    the plain pool refusal. Nothing here admits a session the pool does not list.
    """
    import pool_archive  # noqa: PLC0415 - sibling module

    try:
        archived: dict[str, str] | None = pool_archive.archived_roles(cto)
    except pool_archive.ArchiveUnreadable:
        archived = None
    outside = targets - allowed
    if outside:
        if archived is not None and outside <= set(archived):
            return ARCHIVED_MEMBER_REASON.format(
                targets=", ".join(sorted(outside)),
                first=sorted(outside)[0],
                pool=session_role.pool_path(cto),
            )
        return POOL_REASON.format(pool=session_role.pool_path(cto))
    # An archived auditor recovered into the pool as a child counts as an auditor again. The
    # whole request is judged at once: every auditor it brings back, beside the live ones.
    live = session_role.pool_auditors(pool)
    if archived is None:
        # Unreadable: any target may be an auditor, so beside a live one this fails closed.
        if live or len(targets) > session_role.MAX_POOL_AUDITORS:
            return SECOND_AUDITOR_REASON
        return None
    returning = {t for t in targets if archived.get(t) == session_role.ROLE_AUDITOR} - live
    if returning and len(live | returning) > session_role.MAX_POOL_AUDITORS:
        return SECOND_AUDITOR_REASON
    return None


HoldReader = Any


#: read_hold's whole wall-clock budget (#1667). The gate decides inside the 5 s launch budget
#: (FACTORY-RELIABILITY-01 SWARM-LAUNCH): this deadline plus interpreter start-up and the
#: launcher stays under 5 s. The hook's registered timeout (15 s) stays larger, so the host
#: never kills the hook first; a killed hook is a non-blocking error to the host, which runs the
#: tool (fail open), so main()'s watchdog (WATCHDOG_S) answers deny for any stall. A read
#: past the deadline is a deny, never an allow: a slow registry (live reads measured
#: 1.5-5.6 s on 2026-12-08) costs a retried launch, not an unjudged one.
HOLD_DEADLINE_S = 3.5
#: How long one repository's read hold state is reused (#1667). Only a read that succeeded is
#: kept; an unreadable state is never cached, so it is read again on the next call.
HOLD_CACHE_TTL_S = 30.0
_HOLD_CACHE_SCHEMA = "l9.swarm-hold-cache/v1"
#: CTO ANSWER [M-80] (b): a cached entry may only ever make the gate MORE restrictive. Only a
#: `held` answer is cached, and a cached `held` short-circuits to deny. A `clear` or `absent`
#: is never cached, so it always comes from a live read inside the deadline, and no live read
#: inside the deadline is a deny. A forged cache entry can therefore only deny a launch, never
#: admit one: the cache is not a trust source for an allow.
_CACHEABLE = frozenset({"held"})


def hold_cache_dir() -> Path:
    override = os.environ.get("L9_HOLD_CACHE_DIR", "").strip()
    return Path(override) if override else Path.home() / ".l9" / "cto" / "hold-cache"


def _cache_path(campaign: str, repo: str) -> Path:
    key = hashlib.sha256(f"{campaign}\0{repo}".encode()).hexdigest()[:32]
    return hold_cache_dir() / f"{key}.json"


def _cached(campaign: str, repo: str, now: float) -> str | None:
    """The fresh cached state of ``repo`` for ``campaign`` ("absent"|"clear"|"held"), else None.

    Wall-clock time (``time.time``) ages the entry, because it outlives this process. An entry
    from the future, for another key, or in any unexpected shape is not a hit."""
    try:
        entry = json.loads(_cache_path(campaign, repo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(entry, dict) or entry.get("schema") != _HOLD_CACHE_SCHEMA:
        return None
    if entry.get("campaign") != campaign or entry.get("repo") != repo:
        return None
    state, at = entry.get("state"), entry.get("at")
    if state not in _CACHEABLE or not isinstance(at, (int, float)):
        return None
    if not 0 <= now - at <= HOLD_CACHE_TTL_S:
        return None
    return str(state)


def _remember(campaign: str, repo: str, state: str, now: float) -> None:
    """Best effort: a cache that cannot be written only costs the next call a read."""
    if state not in _CACHEABLE:
        return
    path = _cache_path(campaign, repo)
    entry: dict[str, str | float] = {
        "schema": _HOLD_CACHE_SCHEMA,
        "campaign": campaign,
        "repo": repo,
        "state": state,
        "at": now,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(entry), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        return


def _classify(record: dict[str, Any]) -> tuple[str, str]:
    """One repository's registry record as (state, detail): absent, clear, held or unknown."""
    status = record.get("status")
    if status == "absent":
        return "absent", ""
    if status != "ok":
        return "unknown", f"{status} {record.get('reason') or ''}".strip()
    hold = record.get("hold") or {}
    return ("held", "") if hold.get("held") else ("clear", "")


def read_hold(
    workspace: Path,
    *,
    deadline_s: float = HOLD_DEADLINE_S,
    clock: Callable[[], float] = time.monotonic,
    wall: Callable[[], float] = time.time,
    use_cache: bool = False,
) -> tuple[str, str] | None:
    """None when no campaign is recorded here; else ("held"|"unknown"|"clear", detail).

    Every repository not answered by a fresh cache entry is read concurrently, each read
    bounded by what is left of ``deadline_s`` (#1667). Answers are then judged in the
    campaign's repository order, exactly as the sequential reader did, so the first held or
    unreadable repository decides. A repository with no answer when the deadline passes is
    unreadable: the caller denies (fail closed), never allows by default.

    ``use_cache`` reuses a repository's state read in the last HOLD_CACHE_TTL_S seconds and
    records fresh reads; the hook's own path (``hook_read_hold``) turns it on."""
    if not (workspace / ".l9" / "cto-mode" / "campaign.json").exists():
        return None
    deadline = clock() + deadline_s
    try:
        import cto_campaign  # noqa: PLC0415 - loaded only when a campaign exists
        import cto_claims  # noqa: PLC0415

        campaign = cto_campaign.load_campaign(workspace)
        name = str(campaign["campaign"])
        repos = [str(repo) for repo in campaign["repos"]]
        client = cto_claims.GhRest()
        try:
            client.deadline = deadline
        except AttributeError:
            pass  # a client without a deadline still runs under the join below
        now = wall()
        answers: dict[str, tuple[str, str]] = {}
        for repo in repos if use_cache else ():
            state = _cached(name, repo, now)
            if state is not None:
                answers[repo] = (state, "")
        lock = threading.Lock()
        done = threading.Event()
        pending = [repo for repo in repos if repo not in answers]

        def read(repo: str) -> None:
            try:
                answer = _classify(cto_claims.read_records(client, repo=repo, campaign=name))
            except Exception as exc:  # noqa: BLE001 - an unreadable hold is a held launch
                answer = ("unknown", f"{type(exc).__name__}: {exc}"[:300])
            with lock:
                answers[repo] = answer
                if all(r in answers for r in repos):
                    done.set()

        if pending:
            for repo in pending:
                # Daemon threads: a read still running at the deadline never holds the hook
                # open; its gh call is bounded by the same deadline anyway.
                threading.Thread(target=read, args=(repo,), daemon=True).start()
            done.wait(max(0.0, deadline - clock()))
        with lock:
            settled = dict(answers)
        for repo in pending if use_cache else ():
            if repo in settled:
                _remember(name, repo, settled[repo][0], now)
        for repo in repos:
            if repo not in settled:
                unread = len([r for r in repos if r not in settled])
                return (
                    "unknown",
                    f"deadline: {unread} of {len(repos)} campaign repositories unread after "
                    f"{deadline_s:g}s (first: {repo})",
                )
            state, detail = settled[repo]
            if state == "held":
                return "held", f"{name}|{repo}"
            if state == "unknown":
                return "unknown", f"{repo}: {detail}".strip()
    except Exception as exc:  # noqa: BLE001 - an unreadable hold is a held launch
        return "unknown", f"{type(exc).__name__}: {exc}"[:300]
    return "clear", ""


def hook_read_hold(workspace: Path) -> tuple[str, str] | None:
    """The hook's reader: read_hold with the short-TTL cache (#1667)."""
    return read_hold(workspace, use_cache=True)


def _hold_reason(short: str, event: dict[str, Any] | None, reader: HoldReader) -> str | None:
    tool_input = (event or {}).get("tool_input")
    if short == "send_message":
        message = tool_input.get("message") if isinstance(tool_input, dict) else None
        if not (isinstance(message, str) and CTO_ASSIGN_MARKER in message):
            return None
    elif short != "create_session":
        return None
    cwd = str((event or {}).get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    state = reader(Path(cwd))
    if state is None:
        return None
    verdict, detail = state
    if verdict == "held":
        campaign, _, repo = detail.partition("|")
        return HOLD_REASON.format(campaign=campaign, repo=repo)
    if verdict == "unknown":
        return HOLD_UNREADABLE_REASON.format(detail=detail)
    return None


#: The /lcto-pec sub-CTO receipt (governance/lcto-pec-mode/MODE.yaml), written by
#: ``cto_mode.py on --mode lcto-pec``. Mirrors ``cto_mode.LCTO_PEC_STATE_REL``; a test pins it.
LCTO_PEC_RECEIPT_REL = Path(".l9") / "lcto-pec-mode" / "session.json"
LCTO_PEC_REASON = (
    "denied: this session is a /lcto-pec sub-CTO (receipt {receipt}). Its workers are "
    "exclusively PEC coding agents in Docker containers started with "
    "make -f ops/make/program-execution.mk pec-container; it "
    "launches no session but its auditors, exactly as cto_mode.py launch-spec --role auditor "
    "prints it (governance/lcto-pec-mode/MODE.yaml workers.cloud_coding_agents). "
    "Ask the master CTO with a CTO-QUESTION line instead."
)


def _lcto_pec_session_path(session_id: str) -> Path:
    """Mirrors ``cto_mode.lcto_pec_session_path`` without importing it; a test pins the two."""
    override = os.environ.get("L9_LCTO_PEC_SESSION_DIR", "").strip()
    base = Path(override) if override else Path.home() / ".l9" / "lcto-pec-mode" / "sessions"
    digest = hashlib.sha256(session_id.strip().encode("utf-8")).hexdigest()[:32]
    return base / f"{digest}.json"


#: Mirrors ``projection_mode.SESSION_ENVS`` (resolution order); a test pins the two.
LCTO_PEC_SESSION_ENVS = (
    "CURSOR_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_SESSION_ID",
    "CURSOR_CONVERSATION_ID",
    "CLAUDE_CODE_REMOTE_SESSION_ID",
)


def _resolved_session() -> str | None:
    for name in LCTO_PEC_SESSION_ENVS:
        value = os.environ.get(name, "").strip()
        if value and value != "default":
            return value
    return None


def _lcto_pec_reason(
    short: str, event: dict[str, Any] | None, session_id: str | None
) -> str | None:
    """Mode-selected: a /lcto-pec sub-CTO launches no session; /lcto is untouched.

    Read from the sub-CTO's own receipt in its workspace, never from session_role. No
    receipt, no change. A receipt that cannot be read, or whose session cannot be told
    apart from this one, refuses (fail closed); a readable receipt of another session does
    not.
    """
    if short != "create_session":
        return None
    cwd = str((event or {}).get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    workspace = Path(cwd)
    receipt = workspace / LCTO_PEC_RECEIPT_REL
    session = session_id or _resolved_session()
    if not receipt.exists() and not (session and _lcto_pec_session_path(session).exists()):
        return None
    # nosemgrep: l9.baseline.python.broad-except -- unreadable state refuses
    try:
        import cto_mode  # noqa: PLC0415 - loaded only when a receipt or record exists

        # The session-keyed record follows the session wherever it runs (a ``cd`` does not
        # shed the restriction); the workspace receipt covers an unresolved session.
        held = cto_mode.lcto_pec_receipt(workspace, session_id)
    except Exception:  # noqa: BLE001 - an unreadable restriction state refuses the launch
        held = {"path": str(receipt), "state": "UNREADABLE"}
    if held is None:
        return None
    if _is_lcto_pec_auditor_launch((event or {}).get("tool_input"), held, session):
        # TWO AUDITORS PER CTO: the sub-CTO's auditors are admitted here; the reporting-CTO,
        # G13 two-live-auditors-per-pool and HOLD checks after this still apply unchanged.
        return None
    return LCTO_PEC_REASON.format(receipt=held.get("path") or receipt)


def _is_lcto_pec_auditor_launch(tool_input: Any, held: dict[str, Any], session: str | None) -> bool:
    """True only for the sub-CTO's own auditor, launched exactly as launch-spec prints it.

    The receipt must be readable and name this session (the host id PreToolUse sends), the
    prompt must be byte for byte ``cto_mode.auditor_launch_prompt`` for the receipt's CTO
    address (``cto_mode.lcto_pec_cto_address``: the cross-session id on cloud), and no
    ``role:cto`` tag may ride on it. Anything else (a coding agent, a CTO, an edited prompt,
    another CTO's auditor) stays denied. A contract that cannot be loaded admits nothing
    (fail closed).
    """
    if not isinstance(tool_input, dict) or not _is_auditor_launch(tool_input):
        return False
    owner = held.get("session_id")
    if held.get("state") == "UNREADABLE" or not isinstance(owner, str) or not owner.strip():
        return False
    if not session or session.strip() != owner.strip():
        return False
    tags = tool_input.get("tags")
    tag_values = tags if isinstance(tags, list) else [tags]
    if any(isinstance(tag, str) and tag.strip().lower() == CTO_ROLE_TAG for tag in tag_values):
        return False
    # nosemgrep: l9.baseline.python.broad-except -- unreadable: no launch
    try:
        import cto_mode  # noqa: PLC0415 - loaded only for a /lcto-pec auditor launch

        # The auditor registers against the sub-CTO's canonical address: its cross-session id
        # on cloud (what create_session makes the parent), else its host id.
        address = cto_mode.lcto_pec_cto_address(held, session)
        if address is None:
            return False
        expected = cto_mode.auditor_launch_prompt(cto_mode.load_contract(), address)
    except Exception:  # noqa: BLE001 - an unreadable contract admits no launch
        return False
    return tool_input.get("append_system_prompt") == expected


def is_cross_session_tool(tool_name: str) -> bool:
    return tool_name.startswith(REMOTE_PREFIX) and (
        tool_name[len(REMOTE_PREFIX) :] in CROSS_SESSION_TOOLS
    )


def evaluate(
    tool_name: str, event: dict[str, Any] | None = None, *, hold_reader: HoldReader = None
) -> str | None:
    if not is_cross_session_tool(tool_name):
        return None
    session_id = str((event or {}).get("session_id") or "") or None
    role = session_role.role_of(session_id)
    if role == session_role.ROLE_CHILD:
        return REASON
    if role == session_role.ROLE_AUDITOR:
        return AUDITOR_REASON
    if role == session_role.ROLE_UNKNOWN:
        return UNKNOWN_ROLE_REASON
    short = tool_name[len(REMOTE_PREFIX) :]
    denied = _lcto_pec_reason(short, event, session_id)
    if denied:
        return denied
    reporting = session_role.reporting_cto_record(session_id)
    master = str(reporting.get("cto_session") or "") if reporting else ""
    if reporting:
        denied = _reporting_cto_reason(tool_name, event, master)
        if denied:
            return denied
    denied = _pool_reason(short, event, session_id, master)
    if denied:
        return denied
    denied = _hold_reason(short, event, hold_reader or hook_read_hold)
    if denied:
        return denied
    denied = _ledger_dispatch_reason(short, event, session_id)
    if denied:
        return denied
    if _is_auditor_launch((event or {}).get("tool_input")):
        return None
    denied = _launch_reason(tool_name, event)
    if denied:
        return denied
    return _record_ledger_attempt(short, event, session_id)


def _ledger_workspace(event: dict[str, Any] | None, session_id: str | None) -> Path | None:
    """The workspace whose campaign ledger this call belongs to: a root /lcto CTO's, else None."""
    if session_role.role_of(session_id) is not None:
        return None
    if session_role.reporting_cto_record(session_id):
        return None
    cwd = str((event or {}).get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    workspace = Path(cwd)
    if session_role.cto_session_mode(session_id, workspace) != "lcto":
        return None
    receipt = workspace / LCTO_PEC_RECEIPT_REL
    if receipt.exists() or (session_id and _lcto_pec_session_path(session_id).exists()):
        return None
    return workspace


def ledger_message_target(
    short: str, event: dict[str, Any] | None, session_id: str | None
) -> dict[str, Any] | None:
    """The DIRECTIVE or REMEDIATE this ``send_message`` carries, or None.

    Read only by the PostToolUse observer, which records it. This gate never judges one: an
    ASSIGN in the same message is judged and recorded as an ASSIGN.
    """
    tool_input = (event or {}).get("tool_input")
    message = tool_input.get("message") if isinstance(tool_input, dict) else None
    if short != "send_message" or not isinstance(message, str) or CTO_ASSIGN_MARKER in message:
        return None
    import cto_campaign  # noqa: PLC0415 - sibling on the autonomy path

    if cto_campaign.ledger_message_kind(message) is None:
        return None
    workspace = _ledger_workspace(event, session_id)
    if workspace is None:
        return None
    return {
        "workspace": workspace,
        "text": message,
        "recipient": str(tool_input.get("session_id") or ""),
    }


def ledger_dispatch_target(
    short: str, event: dict[str, Any] | None, session_id: str | None
) -> dict[str, Any] | None:
    """The ledger dispatch this tool call carries out, or None when it is not ledger-gated.

    Ledger-gated: a root /lcto CTO's ``send_message`` carrying ``CTO ASSIGN`` (kind ASSIGN,
    its first ``L-n`` and send id, recipient the tool's ``session_id``) and its non-auditor
    ``create_session`` (kind LAUNCH, its first ``L-n``, and the dispatch named as
    ``[send-id]`` when the prompt names one). Shared by this gate and the PostToolUse observer
    that confirms the dispatch on the host result.
    """
    workspace = _ledger_workspace(event, session_id)
    if workspace is None:
        return None
    tool_input = (event or {}).get("tool_input")
    inputs = tool_input if isinstance(tool_input, dict) else {}
    if short == "send_message":
        message = inputs.get("message")
        if not (isinstance(message, str) and CTO_ASSIGN_MARKER in message):
            return None
        return {
            "workspace": workspace,
            "kind": "ASSIGN",
            "text": message,
            "recipient": str(inputs.get("session_id") or ""),
        }
    if short == "create_session":
        if _is_auditor_launch(tool_input):
            return None
        prompt = str(inputs.get("prompt") or inputs.get("task") or "")
        return {"workspace": workspace, "kind": "LAUNCH", "text": prompt, "recipient": None}
    return None


def _target_ids(cto_campaign: Any, target: dict[str, Any]) -> tuple[str | None, str | None]:
    items, sends = cto_campaign.ledger_named_ids(target["text"])
    if target["kind"] == "LAUNCH":
        # A launch names its dispatch only as a [send-id] token; bare words in a brief are prose.
        sends = cto_campaign._LEDGER_SEND_TOKEN.findall(target["text"])
    return (items[0] if items else None), (sends[0] if sends else None)


def _ledger_dispatch_reason(
    short: str, event: dict[str, Any] | None, session_id: str | None
) -> str | None:
    """Root /lcto CTO: a new-task ASSIGN or launch needs a committed, current, unconsumed
    ledger intent for exactly this dispatch, from this coordinator (C2)."""
    target = ledger_dispatch_target(short, event, session_id)
    if target is None:
        return None
    try:
        import cto_campaign  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - unreadable ledger path refuses
        return "denied: campaign ledger unreadable; ops/autonomy/cto_campaign.py does not load"
    _allow_state_ledger_time(cto_campaign, target["workspace"])
    item_id, send_id = _target_ids(cto_campaign, target)
    return cto_campaign.ledger_gate_denial(
        target["workspace"],
        item_id=item_id,
        send_id=send_id,
        kind=target["kind"],
        recipient=target["recipient"],
        caller=session_id,
    )


def _record_ledger_attempt(
    short: str, event: dict[str, Any] | None, session_id: str | None
) -> str | None:
    """Last step before the host call: record the attempt in the ledger, or refuse.

    A dispatch whose attempt cannot be recorded is not delegated (fail closed): without the
    record an interrupted call could be retried into a duplicate execution.
    """
    target = ledger_dispatch_target(short, event, session_id)
    if target is None or not session_id:
        return None
    try:
        import cto_campaign  # noqa: PLC0415

        item_id, send_id = _target_ids(cto_campaign, target)
        if not item_id:
            return None
        cto_campaign.ledger_record_attempt(
            target["workspace"],
            item_id=item_id,
            send_id=send_id,
            kind=target["kind"],
            caller=session_id,
            notify=_notices.append,
        )
    except Exception as exc:  # noqa: BLE001 - not recorded means not delegated
        text = str(exc)
        return (
            text
            if text.startswith("denied:")
            else (
                f"denied: the dispatch attempt could not be recorded in the campaign ledger "
                f"({text}); "
                "nothing was sent"
            )
        )
    return None


MALFORMED_EVENT_REASON = (
    "denied: the PreToolUse event is malformed ({detail}); the swarm role gate cannot "
    "tell which tool or session this is, so it fails closed (INV-1, #1667)."
)


def _event_tool_name(event: dict[str, Any]) -> str | None:
    """The event's tool name, or None when it is missing, empty or not a string.

    The gate is registered only for remote tools, so every event it receives names one. An
    event without a usable name is incomplete and must be denied, never read as "some other
    tool" (#1684, FW-D6 criterion 4)."""
    name = event.get("tool_name")
    if not isinstance(name, str) or not name.strip():
        return None
    return name


#: #1667's killed-hook gap: the host treats a killed hook as a non-blocking error and runs the
#: tool. Whatever stalls the decision, main() answers deny once this many seconds have passed
#: since it started, so the gate always answers inside the 5 s launch budget (SWARM-LAUNCH) and
#: long before the registered 15 s timeout. It exceeds HOLD_DEADLINE_S, so a hold read that
#: ends at its own deadline still answers with its own reason.
WATCHDOG_S = 4.5
WATCHDOG_REASON = (
    "denied: the swarm role gate did not decide within {seconds:g}s; it answers deny rather "
    "than let the host kill it and run the tool unjudged (#1667, fail closed)."
)
#: The deadline while the campaign ledger is read from State. One decision opens a signed Gate
#: connection, reads the ledger, records the attempt and reads it back (5 to 6 s measured on
#: 2026-12-23), so under WATCHDOG_S no State-held launch or ASSIGN could ever be decided. It
#: counts from the start of the hook process, not of main(): the launcher may first wait for a
#: governance venv install, and the host's registered 15 s timeout covers that wait too. No
#: deadline ends later than this, so the gate answers before the host could kill it, and a
#: decision that misses it is still a deny.
LEDGER_WATCHDOG_S = 11.0
#: What an allowed call must still say (OIC-G1: a launch made while State was unreachable).
#: It is shown to the operator and to the CTO; it decides nothing.
_notices: list[str] = []
_ANSWER_LOCK = threading.Lock()
_answered = False
_deadline_s = WATCHDOG_S
_hook_started_at: float | None = None
_timer: threading.Timer | None = None


def hook_age_s() -> float | None:
    """Seconds since this process was created, or None when the host cannot tell.

    ``l9_hook_exec.sh`` waits for the venv lock in the process that then becomes this
    interpreter (``uv_environment_lock.py exec-shared``), and an exec keeps the process start
    time, so the age includes that wait. Linux only: elsewhere a State-held ledger keeps
    WATCHDOG_S, which denies rather than risk outliving the hook.
    """
    try:
        fields = Path("/proc/self/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
        ticks = int(fields[19])  # starttime, field 22; the text after ")" begins at field 3
        age = time.clock_gettime(time.CLOCK_BOOTTIME) - ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, AttributeError, IndexError, ValueError):
        return None
    return age if ticks > 0 and age >= 0 else None


def _answer(reason: str | None) -> bool:
    """Print the hook's one answer; False when another answer was already printed."""
    global _answered  # noqa: PLW0603 - one answer per process, shared with the watchdog
    with _ANSWER_LOCK:
        if _answered:
            return False
        _answered = True
        if reason:
            payload = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
            sys.stdout.write(json.dumps(payload) + "\n")
        elif _notices:
            notice = "\n".join(_notices)
            payload = {
                "systemMessage": notice,
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "additionalContext": notice,
                },
            }
            sys.stdout.write(json.dumps(payload) + "\n")
        sys.stdout.flush()
        return True


def _watchdog() -> None:
    if _answer(WATCHDOG_REASON.format(seconds=_deadline_s)):
        os._exit(0)  # the decision is printed; nothing still running may change it


def _arm_watchdog(seconds: float, since: float) -> None:
    """(Re)start the watchdog: ``seconds`` after ``since``, never past the hook's own limit."""
    global _timer, _deadline_s  # noqa: PLW0603 - one watchdog per process
    if _timer is not None:
        _timer.cancel()
    fires_at = since + seconds
    if _hook_started_at is not None and _hook_started_at + LEDGER_WATCHDOG_S < fires_at:
        seconds, fires_at = LEDGER_WATCHDOG_S, _hook_started_at + LEDGER_WATCHDOG_S
    _deadline_s = seconds
    _timer = threading.Timer(max(0.0, fires_at - time.monotonic()), _watchdog)
    _timer.daemon = True
    _timer.start()


def _allow_state_ledger_time(cto_campaign: Any, workspace: Path) -> None:
    """Give a State-held ledger LEDGER_WATCHDOG_S from the start of the hook.

    Only main() arms a watchdog to extend, and only a known hook start can be extended from.
    """
    if _timer is None or _hook_started_at is None:
        return
    try:
        held_by_state = cto_campaign.ledger_authority(workspace) == "state"
    except cto_campaign.LedgerError:
        return  # unreadable: the ledger check itself denies, inside the usual deadline
    if held_by_state:
        _arm_watchdog(LEDGER_WATCHDOG_S, _hook_started_at)


def main(hook_age: float | None = None) -> int:
    """Answer one event. ``hook_age``: how long the hook had been running when main() began."""
    global _answered, _hook_started_at, _timer  # noqa: PLW0603 - main() owes exactly one answer
    with _ANSWER_LOCK:
        _answered = False
    _notices.clear()
    started_at = time.monotonic()
    _hook_started_at = None if hook_age is None else started_at - hook_age
    _arm_watchdog(WATCHDOG_S, started_at)
    raw = sys.stdin.read()
    reason: str | None
    try:
        event = json.loads(raw) if raw.strip() else None
        if event is None:
            raise ValueError("empty event")
    except (json.JSONDecodeError, ValueError) as exc:
        event, reason = None, MALFORMED_EVENT_REASON.format(detail=f"unparseable: {exc}"[:200])
    else:
        if not isinstance(event, dict):
            reason = MALFORMED_EVENT_REASON.format(
                detail=f"a {type(event).__name__}, not a JSON object"
            )
        else:
            tool_name = _event_tool_name(event)
            if tool_name is None:
                reason = MALFORMED_EVENT_REASON.format(
                    detail="tool_name is missing, empty or not a string"
                )
            else:
                reason = evaluate(tool_name, event)
    if _timer is not None:
        _timer.cancel()
        _timer = None
    _answer(reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(hook_age_s()))
