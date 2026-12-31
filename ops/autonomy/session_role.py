#!/usr/bin/env python3
"""Session role in a /lcto swarm: is this host session a swarm child?

The CTO operating protocol (governance/cto-mode/MODE.yaml ``operating_protocol``) gives a
swarm agent no CTO, coordination, integration or merge authority, forbids it cross-session
messaging, requires coding-agent mode ACTIVE before any code change, and ends its work at
publication. Until this module, nothing outside the child's launch prompt knew a session
was a child, so every hook treated it as an operator-attended solo session.

A child registers itself as its first action (the rendered child launch prompt tells it
to): ``session_role.py register-child --cto-session <id>``. The record lives at
``$HOME/.l9/cto/roles/<host session id>.json`` (``l9.session-role/v1``) and is keyed by the
same id Claude Code puts in every hook payload (``session_id`` == ``CLAUDE_CODE_SESSION_ID``).

Trust model: a role record only NARROWS what a session may do (L9-MONOTONIC-001: a
subordinate policy may narrow permissions within its delegation). A session that declares
itself a child loses merge, cross-session messaging and handoff duties; it gains nothing.
So self-registration needs no authority, and an unregistered session is unaffected.
Hooks read it through :func:`is_child`; it never raises.

A CTO that a master CTO launched (operator ruling 2026-11-30) is the same role as any
CTO; it only reports to the master instead of the operator. It records that reporting line
with ``register-cto --reports-to <master id>``. It runs its own swarm, so it keeps the
cross-session tools a child loses; the record still only narrows: no call toward the
master (it reports by transcript) and no launch of another CTO.

An auditor (G13) is a swarm member that audits a lane's code and commits failing tests to
the lane's pull request. It registers with ``register-auditor --cto-session <id>``, which
narrows it like a child (no cross-session tools) and confines its file writes to test
paths. Its test commits carry ``L9-Session-Role: auditor`` (``trailer`` prints it), and
any path such a commit touched is auditor-authored: no other session may write it except
as a byte-identical apply (:func:`auditor_authored`, ``coding_agent_binding_gate.py``).

Pools (G13, D6): a CTO's pool record ``$HOME/.l9/cto/pools/<CTO session id>.json``
(``l9.cto-pool/v1``) lists the sessions it launched, written by the PostToolUse observer
``swarm_pool_posttool.py``. ``swarm_role_gate.py`` refuses steering outside it.

CLI: ``register-child --cto-session ID [--session-id ID]`` |
``register-cto --reports-to ID [--directive-digest SHA256] [--instruction-id ID]
[--session-id ID]`` |
``register-auditor --cto-session ID [--session-id ID]`` | ``trailer [--session-id ID]`` |
``status [--session-id ID]`` | ``clear [--session-id ID]``. ``status`` exits 0 for a
registered child, auditor or reporting CTO, 1 otherwise; ``trailer`` exits 1 for any
session that is not a registered auditor.
"""

from __future__ import annotations

import argparse
import ast
import datetime as _dt
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

SCHEMA = "l9.session-role/v1"
ROLE_CHILD = "swarm_child"
ROLE_CTO = "cto"
ROLE_AUDITOR = "auditor"
#: A role record exists but cannot be read: the gates treat it as no authority at all.
ROLE_UNKNOWN = "unknown"
_EFFECTS = {
    ROLE_CHILD: "narrowing only: no merge, no cross-session messaging, no handoff duty",
    ROLE_CTO: (
        "narrowing only: a CTO that reports to a master CTO; sends the master its "
        "CTO-STATUS / CTO-QUESTION / CTO-BLOCKER line, never steers it, no launch of "
        "another CTO"
    ),
    ROLE_AUDITOR: (
        "narrowing only: no cross-session messaging; file writes confined to test paths"
    ),
}
#: Trailer an auditor adds to every test commit; a path such a commit touched is
#: auditor-authored. Only narrows: a builder that adds it protects the file from itself.
AUDITOR_TRAILER = "L9-Session-Role: auditor"
#: Header marker (first lines of a file) that also makes a file auditor-authored.
AUDITOR_MARKER = "l9-auditor-authored"
_MARKER_LINES = 10
#: Machine form of the AUDITOR HOLD (governance/cto-mode/MODE.yaml
#: ``operating_protocol.invariants.one_auditor_per_cto``). While it says active, the
#: auditor is disabled and an auditor test is an ordinary test: the G13 builder
#: protection does not apply (FO-8, founder 2026-12-21: "I already disabled it. I
#: already said it's not blocking."). Read from this module's own governance tree.
AUDITOR_HOLD_PATH = Path(__file__).resolve().parents[2] / "ops" / "config" / "auditor-hold.json"
AUDITOR_HOLD_SCHEMA = "l9.auditor-hold/v1"
#: A second hold record that can only narrow: when set, the hold is active only if BOTH
#: the shipped record and this one say active. Tests point it at a missing file so the
#: G13 suites keep proving the protection; it can never turn a hold on.
AUDITOR_HOLD_NARROW_ENV = "L9_AUDITOR_HOLD_FILE"


def _hold_record_active(source: Path) -> bool:
    try:
        record = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    return (
        isinstance(record, dict)
        and record.get("schema") == AUDITOR_HOLD_SCHEMA
        and record.get("active") is True
    )


def auditor_hold_active(path: Path | None = None) -> bool:
    """True only when the recorded hold carries its schema and ``"active": true``.

    A missing, unreadable or malformed record reads False, so the auditor-test protection
    keeps applying: an undeterminable hold never removes a protection. When
    ``L9_AUDITOR_HOLD_FILE`` names a record, that record must say active too."""
    if not _hold_record_active(AUDITOR_HOLD_PATH if path is None else path):
        return False
    narrowing = os.environ.get(AUDITOR_HOLD_NARROW_ENV)
    return True if not narrowing else _hold_record_active(Path(narrowing))


POOL_SCHEMA = "l9.cto-pool/v1"
#: Same order as ops/autonomy/projection_mode.py SESSION_ENVS. The Claude hook
#: payload's ``session_id`` equals CLAUDE_CODE_SESSION_ID. Cursor agent shells
#: and Claude cloud fall through to CURSOR_CONVERSATION_ID and
#: CLAUDE_CODE_REMOTE_SESSION_ID so a mode and a role bind the same host.
SESSION_ENVS = (
    "CURSOR_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_SESSION_ID",
    "CURSOR_CONVERSATION_ID",
    "CLAUDE_CODE_REMOTE_SESSION_ID",
)
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def roles_dir(home: Path | None = None) -> Path:
    override = os.environ.get("L9_SESSION_ROLE_DIR", "").strip()
    if override:
        return Path(override)
    return (home or Path.home()) / ".l9" / "cto" / "roles"


def current_session_id(explicit: str | None = None) -> str:
    for candidate in (explicit, *(os.environ.get(name) for name in SESSION_ENVS)):
        if isinstance(candidate, str) and candidate.strip() and candidate.strip() != "default":
            return candidate.strip()
    return ""


def remote_session_id() -> str:
    """The id cross-session tools address (``session_<suffix>``), or "".

    Cloud sessions expose ``CLAUDE_CODE_REMOTE_SESSION_ID=cse_<suffix>``; create_session,
    send_message and get_session name the same session ``session_<suffix>``.
    """
    raw = os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID", "").strip()
    if raw.startswith("cse_") and len(raw) > 4:
        return "session_" + raw[4:]
    return raw if raw.startswith("session_") else ""


def record_path(session_id: str, home: Path | None = None) -> Path:
    name = _SAFE.sub("_", session_id)[:160]
    return roles_dir(home) / f"{name}.json"


def read_role(session_id: str, home: Path | None = None) -> dict[str, Any] | None:
    if not session_id:
        return None
    try:
        data = json.loads(record_path(session_id, home).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return None
    if data.get("session_id") != session_id:
        return None
    return data


def is_child(session_id: str | None = None, home: Path | None = None) -> bool:
    """True only for a session that registered as a swarm child. Never raises."""
    # nosemgrep: l9.baseline.python.broad-except -- role probe never raises
    try:
        record = read_role(current_session_id(session_id), home)
    except Exception:  # noqa: BLE001 - a role probe never breaks a hook
        return False
    return bool(record and record.get("role") == ROLE_CHILD)


def child_record(session_id: str | None = None, home: Path | None = None) -> dict[str, Any]:
    # nosemgrep: l9.baseline.python.broad-except -- role probe never raises
    try:
        record = read_role(current_session_id(session_id), home)
    except Exception:  # noqa: BLE001
        return {}
    return record if record and record.get("role") == ROLE_CHILD else {}


def reporting_cto_record(session_id: str | None = None, home: Path | None = None) -> dict[str, Any]:
    """The record of a CTO that reports to a master CTO, or {}. Never raises."""
    # nosemgrep: l9.baseline.python.broad-except -- role probe never raises
    try:
        record = read_role(current_session_id(session_id), home)
    except Exception:  # noqa: BLE001 - a role probe never breaks a hook
        return {}
    return record if record and record.get("role") == ROLE_CTO else {}


def role_of(session_id: str | None = None, home: Path | None = None) -> str | None:
    """``swarm_child`` | ``cto`` | ``auditor``, ``None`` when unregistered, ``unknown``
    when a record file exists but cannot be read as this session's record. Never raises."""
    # nosemgrep: l9.baseline.python.broad-except -- role probe never raises
    try:
        sid = current_session_id(session_id)
        if not sid:
            return None
        path = record_path(sid, home)
        if not path.exists():
            return None
        record = read_role(sid, home)
    except Exception:  # noqa: BLE001 - a role probe never breaks a hook
        return ROLE_UNKNOWN
    if not record:
        return ROLE_UNKNOWN
    role = record.get("role")
    return role if role in _EFFECTS else ROLE_UNKNOWN


def is_auditor(session_id: str | None = None, home: Path | None = None) -> bool:
    return role_of(session_id, home) == ROLE_AUDITOR


def cto_session_mode(
    session_id: str | None = None, workspace: Path | None = None, home: Path | None = None
) -> str | None:
    """``lcto-pec``, ``lcto`` or None: whether this session is a CTO, and in which mode.

    The one CTO-role answer end-session reads (A1). A session is a CTO when its role
    record says ``cto`` (a CTO a master launched), or when ``workspace`` holds this
    session's existing /lcto mode marker (``.l9/cto-mode/session.json``; a root CTO
    registers no role). It is ``lcto-pec`` when the session holds the /lcto-pec receipt
    (``cto_mode.lcto_pec_receipt``, fail closed). Never raises; an unreadable probe is not
    a CTO.
    """
    sid = current_session_id(session_id)
    # nosemgrep: l9.baseline.python.broad-except -- role probe never raises
    try:
        import cto_mode  # noqa: PLC0415 - cto_mode imports this module; loaded lazily

        if workspace is not None and cto_mode.lcto_pec_receipt(workspace, sid or None):
            return "lcto-pec"
        if role_of(sid or None, home) == ROLE_CTO:
            return "lcto"
        if workspace is None or not sid:
            return None
        state = json.loads(cto_mode.MODE.state_path(workspace).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a role probe never breaks end-session
        return None
    if (
        isinstance(state, dict)
        and state.get("schema") == cto_mode.MODE.state_schema
        and state.get("session_id") == sid
    ):
        return "lcto"
    return None


def register_auditor(
    cto_session: str, session_id: str | None = None, home: Path | None = None
) -> Path:
    """Record this session as its CTO's auditor (narrowing only)."""
    return _register(ROLE_AUDITOR, cto_session, session_id, home)


# --------------------------------------------------------------------------
# auditor-authored test files (G13 amendment 2026-12-02)

_TEST_DIR = re.compile(r"(^|/)tests/")
_TEST_FILE = re.compile(r"(^|/)test_[^/]*\.py$")


def is_test_path(path: str | Path) -> bool:
    """The auditor's write scope: ``tests/**``, ``**/tests/**``, ``**/test_*.py``."""
    text = str(path).replace("\\", "/")
    return bool(_TEST_DIR.search(text) or _TEST_FILE.search(text))


# --------------------------------------------------------------------------
# auditor contribution scope (A3, conformance-auditor-2026-12-08)
#
# What an assigned auditor may add OUTSIDE a lane PR's file footprint: new
# repository-native regression test files and nothing else. A path under tests/
# is not by itself a verification contribution (advisory source §6), so the
# classifier also refuses every file that configures or disables collection and
# every added test that skips or neutralises itself. It judges changes only; who
# may contribute is a separate identity decision (SPEC §2) this function never
# makes. Pure: no git, no network, no clock.

#: A collected test module: ``tests/**/test_*.py`` (any depth of ``tests``).
_CONTRIBUTION_TEST = re.compile(r"(^|/)tests/([^/]+/)*test_[^/]+\.py$")
#: Path components pytest never collects here (pyproject ``norecursedirs``).
_UNCOLLECTED_PARTS = frozenset(
    {"_archived", "_archive", "archive", "archived", "current_work", "C_GOV_FILES"}
)
#: Files that configure, widen or disable test collection or CI requiredness.
_COLLECTION_CONFIG_NAMES = frozenset(
    {
        "conftest.py",
        "__init__.py",
        "pytest.ini",
        "pyproject.toml",
        "setup.cfg",
        "setup.py",
        "tox.ini",
        "noxfile.py",
        ".coveragerc",
        "python-contract.json",
    }
)
#: Constructs by which an added test file would skip or neutralise itself.
_SELF_DISABLING = re.compile(
    r"\bpytest\s*\.\s*(?:skip|importorskip|exit)\b"
    r"|\bpytest\s*\.\s*mark\s*\.\s*(?:skip|skipif|xfail)\b"
    r"|\b(?:skip|skipif|xfail|importorskip)\s*\("
    r"|\bunittest\s*\.\s*skip"
    r"|\bcollect_ignore(?:_glob)?\b"
    r"|^\s*pytestmark\s*="
    r"|\b__test__\s*=\s*False\b",
    re.M,
)


def contribution_path_reason(status: str, path: str) -> str | None:
    """Why one out-of-footprint change is not a verification contribution, or None.

    ``status`` is git's ``--name-status`` letter against the PR's remote tip. Only an
    added (``A``) collected test module qualifies; a modify, delete, rename or copy
    outside the footprint is an implementation-scope change, whatever the path.
    """
    text = path.replace("\\", "/").lstrip("/")
    parts = text.split("/")
    name = parts[-1]
    if status[:1] != "A":
        return f"{text}: {status[:1] or '?'} outside the PR footprint (only new test files)"
    if name in _COLLECTION_CONFIG_NAMES:
        return f"{text}: collection or test configuration"
    if text.startswith(".github/") or any(p.startswith(".") for p in parts[:-1]):
        return f"{text}: CI or hidden path"
    if any(p in _UNCOLLECTED_PARTS for p in parts):
        return f"{text}: under a directory pytest does not collect"
    if not _CONTRIBUTION_TEST.search(text):
        return f"{text}: not a collected test module (tests/**/test_*.py)"
    return None


def contribution_scope_reasons(
    changes: list[tuple[str, str]], read_bytes: Callable[[str], bytes | None]
) -> list[str]:
    """Every reason the out-of-footprint ``changes`` are not admissible; [] admits.

    ``changes`` is ``[(status, path)]``; ``read_bytes(path)`` returns the outgoing bytes
    of an added path, or None when they cannot be read (refused: unknown is not a pass).
    An empty ``changes`` list is no contribution at all and is refused as such.
    """
    if not changes:
        return ["no out-of-footprint change to judge"]
    reasons: list[str] = []
    for status, path in changes:
        reason = contribution_path_reason(status, path)
        if reason:
            reasons.append(reason)
            continue
        data = read_bytes(path)
        if data is None:
            reasons.append(f"{path}: outgoing bytes unreadable")
            continue
        match = _SELF_DISABLING.search(data.decode("utf-8", errors="replace"))
        if match:
            reasons.append(f"{path}: disables or skips itself ({match.group(0).strip()!r})")
    return reasons


#: A3 assignment receipt (SPEC §2.4, master ruling CA-Q3 / M-A3-5). Written only by the
#: host PostToolUse observer (``session_assignment_posttool.py``) from the tool RESPONSES
#: of this session's own get_session and get_event; every reader re-checks it against the
#: host-written transcript, so a receipt file alone proves nothing.
ASSIGNMENT_SCHEMA = "l9.session-assignment/v1"
ASSIGNMENT_RECORDER = "host_posttooluse_observer"
ASSIGNMENT_TOOL = "mcp__claude-code-remote__get_event"
SESSION_TOOL = "mcp__claude-code-remote__get_session"
SEED_ORIGIN = "mcp_create_session"
_ASSIGN_LINE = re.compile(r"^CTO ASSIGN (?P<lane>[A-Za-z0-9._-]+)\b", re.M)
_BRIEF_KIND = re.compile(r"^Brief-Kind:[ \t]*(?P<kind>\S+)[ \t]*$", re.M)
_LANE_PR = re.compile(r"^Lane-PR:[ \t]*(?P<pr>[\w.-]+/[\w.-]+#\d+)[ \t]*$", re.M)


def assignment_dir(home: Path | None = None) -> Path:
    override = os.environ.get("L9_SESSION_ASSIGNMENT_DIR", "").strip()
    if override:
        return Path(override)
    return (home or Path.home()) / ".l9" / "cto" / "assignments"


def assignment_path(session_id: str, home: Path | None = None, suffix: str = "") -> Path:
    return assignment_dir(home) / f"{_SAFE.sub('_', session_id)[:160]}{suffix}.json"


# Evidence locations for the publication decision (A3b audit F1, #1646). The
# decision runs inside processes an agent launches (``make pr``, a raw push), whose
# HOME and L9_* variables the agent sets. So the role record, the receipt store and
# the host transcript it reads are located from the account's home in the password
# database (``account_home``, as the merge-authority stores are), never from HOME or
# an environment override. Tests patch ``_account_home`` in-process.


def _account_home() -> Path:
    try:
        from account_home import account_home
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.account_home import account_home
    return account_home()


def evidence_role_path(session_id: str) -> Path:
    return _account_home() / ".l9" / "cto" / "roles" / f"{_SAFE.sub('_', session_id)[:160]}.json"


def evidence_assignment_path(session_id: str, suffix: str = "") -> Path:
    name = f"{_SAFE.sub('_', session_id)[:160]}{suffix}.json"
    return _account_home() / ".l9" / "cto" / "assignments" / name


def _evidence_role(session_id: str) -> dict[str, Any] | None:
    """This session's role record at the account-anchored location, or None."""
    if not session_id:
        return None
    try:
        data = json.loads(evidence_role_path(session_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return None
    return data if data.get("session_id") == session_id else None


def assigned_lane_pr(session_id: str | None = None) -> str | None:
    """The ``owner/name#n`` this session's assignment receipt names, or None.

    AUD-SUCC-RETIRE: it only SELECTS which lane PR the contribution decision reads; it
    proves nothing (``assignment_decision`` re-derives the assignment from host evidence).
    Located from the account home like every other evidence read (audit F1, #1646)."""
    sid = current_session_id(session_id)
    if not sid:
        return None
    try:
        receipt = json.loads(evidence_assignment_path(sid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    lane_pr = receipt.get("lane_pr") if isinstance(receipt, dict) else None
    return lane_pr if isinstance(lane_pr, str) and _LANE_PR_ID.fullmatch(lane_pr) else None


_LANE_PR_ID = re.compile(r"[\w.-]+/[\w.-]+#\d+")


#: CG#2192: the host returns another session's record inside one untrusted envelope:
#:
#:     <other-session nonce="<hex>" untrusted="true">
#:     <host preamble, ending in a colon>
#:         <JSON>
#:     </other-session nonce="<hex>">
#:
#: The envelope is the host's; everything inside it stays untrusted data and is judged only
#: on its shape, as an unwrapped response is.
_UNTRUSTED_OPEN = re.compile(
    r'\A\s*<other-session nonce="(?P<nonce>[0-9a-f]{16,})" untrusted="true">\n'
)
_UNTRUSTED_TAG = "<other-session"


def unwrap_untrusted(text: str) -> str | None:
    """The JSON text inside the host's one untrusted envelope; ``text`` itself when it is not
    enveloped; None when the envelope is malformed, unclosed, repeated, closed early, carries
    text outside it, or its preamble is not the host's colon-terminated prose (CG#2192)."""
    opening = _UNTRUSTED_OPEN.match(text)
    if opening is None:
        return None if text.lstrip().startswith(_UNTRUSTED_TAG) else text
    nonce = opening.group("nonce")
    close = f'</other-session nonce="{nonce}">'
    body = text[opening.end() :].rstrip()
    if not body.endswith(close):
        return None
    inner = body[: -len(close)]
    if close in inner or f'<other-session nonce="{nonce}"' in inner:
        return None  # a second envelope, or one closed inside the payload: ambiguous
    starts = [i for i in (inner.find("{"), inner.find("[")) if i >= 0]
    if not starts:
        return None
    preamble, payload = inner[: min(starts)], inner[min(starts) :]
    if "<" in preamble or not preamble.strip().endswith(":"):
        return None
    return payload


def _as_json(response: Any) -> Any:
    """A tool response as JSON: MCP text blocks, the host's untrusted envelope (CG#2192) and
    JSON strings are unwrapped."""
    if isinstance(response, dict) and isinstance(response.get("content"), list):
        response = response["content"]
    if isinstance(response, list):
        texts = [b.get("text") for b in response if isinstance(b, dict) and b.get("type") == "text"]
        response = texts[0] if len(texts) == 1 else None
    if isinstance(response, str):
        unwrapped = unwrap_untrusted(response)
        if unwrapped is None:
            return None
        try:
            return json.loads(unwrapped)
        except ValueError:
            return None
    return response


def _seed_event(response: Any) -> dict[str, str] | None:
    """{uuid, origin, text} from a get_event tool response holding exactly one event."""
    response = _as_json(response)
    if not isinstance(response, dict):
        return None
    nested = response.get("ccr")
    ccr: dict[str, Any] = nested if isinstance(nested, dict) else response
    data = ccr.get("data")
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        return None
    user = data[0].get("user")
    catchall = user.get("internal_anthropic_catchall") if isinstance(user, dict) else None
    message = catchall.get("message") if isinstance(catchall, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    origin = catchall.get("inbound_origin") if isinstance(catchall, dict) else None
    uuid = user.get("uuid") if isinstance(user, dict) else None
    if not all(isinstance(v, str) and v for v in (origin, content, uuid)):
        return None
    return {"uuid": str(uuid), "origin": str(origin), "text": str(content)}


def _session_record(response: Any) -> tuple[str, str] | None:
    """(id, parent_session_id) from a get_session tool response, or None."""
    response = _as_json(response)
    if not isinstance(response, dict):
        return None
    nested = response.get("ccr")
    ccr: dict[str, Any] = nested if isinstance(nested, dict) else response
    sid, parent = ccr.get("id"), ccr.get("parent_session_id")
    if isinstance(sid, str) and sid and isinstance(parent, str) and parent:
        return sid, parent
    return None


def _digest(text: str) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def seed_assignment(text: str) -> dict[str, str] | None:
    """{lane, lane_pr} when ``text`` is an auditor assignment seed, else None."""
    kind, lane, pr = _BRIEF_KIND.search(text), _ASSIGN_LINE.search(text), _LANE_PR.search(text)
    if not (kind and kind.group("kind") == "auditor" and lane and pr):
        return None
    return {"lane": lane.group("lane"), "lane_pr": pr.group("pr")}


# --- CG#1623: the CTO launch record ---------------------------------------------------
# Equality of the server parent with the ``cto_session`` the auditor registered under does
# not prove the parent is a commissioned CTO: any session can launch a child, and the child
# chooses what it registers. ``cto_mode.py launch-spec --commission-event`` (from a session in
# CTO mode) appends one ``L9-Launch-Record:`` line to the auditor's seed. It binds the seed
# body (sha256), lane, Lane-PR and parent, and names the parent's commissioning event: the
# operator's own typed ``/lcto`` in the parent session. The child re-reads that event from
# the server (``get_event`` on the parent) and accepts only a human-typed ``/lcto``. A model
# can write a record but cannot type an operator message into its own session.

LAUNCH_RECORD_SCHEMA = "l9.cto-launch-record/v1"
LAUNCH_RECORD_PREFIX = "L9-Launch-Record:"
COMMISSION_COMMAND = "/lcto"
#: inbound origins of events a session or tool produced, never an operator typing.
_MACHINE_ORIGINS = frozenset({SEED_ORIGIN, "send_message", "mcp_send_message", "trigger"})
#: Keys the server records on a user event the session itself produced (a tool result).
_TOOL_RESULT_KEYS = ("tool_use_result", "tool_result_meta", "parent_tool_use_id")
_COMMISSION = re.compile(
    r"(?:^|<command-name>)" + re.escape(COMMISSION_COMMAND) + r"(?:\s|</command-name>|$)"
)


def encode_launch_record(record: dict[str, Any]) -> str:
    """The seed line carrying ``record`` (canonical JSON, base64url, no padding)."""
    import base64  # noqa: PLC0415

    raw = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"{LAUNCH_RECORD_PREFIX} {base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')}"


def build_launch_record(
    *,
    cto_session: str,
    lane: str,
    lane_pr: str,
    body: str,
    commission_event: str,
    nonce: str,
    delegation: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """The launch record. ``delegation`` (AUD-SUCC-COMMISSION) is the commission chain above
    a CTO that a CTO launched: hop 1 is the session that launched ``cto_session`` and the
    event that commissioned it, each next hop the issuer above. Without it the record is
    byte-identical to the operator-typed ``/lcto`` form."""
    commission: dict[str, Any] = {"session": cto_session, "event_uuid": commission_event}
    if delegation:
        commission["delegation"] = [
            {"session": str(hop["session"]), "event_uuid": str(hop["event_uuid"])}
            for hop in delegation
        ]
    return {
        "schema": LAUNCH_RECORD_SCHEMA,
        "role": ROLE_AUDITOR,
        "cto_session": cto_session,
        "lane": lane,
        "lane_pr": lane_pr,
        "body_sha256": _digest(body),
        "commission": commission,
        "nonce": nonce,
    }


def launch_delegation(
    issuer_commission_event: str,
    *,
    upstream: list[dict[str, str]] | None = None,
    session_id: str | None = None,
    home: Path | None = None,
    adoption_event: str | None = None,
) -> list[dict[str, Any]]:
    """The ``delegation`` a CTO that reports to a master puts in its auditor's launch record.

    Hop 1 comes from this session's own registered role: it must be ``cto`` with a
    ``--reports-to`` master (:func:`register_cto`), and that master is the issuer. Its
    commissioning event is ``issuer_commission_event``; ``upstream`` continues the chain
    above the master. This only states the claim: the auditor re-verifies every hop from
    server records (:func:`delegation_reasons`)."""
    sid = current_session_id(session_id)
    record = read_role(sid, home) if sid else None
    if not record or record.get("role") != ROLE_CTO or not record.get("cto_session"):
        raise ValueError("DELEGATION_CALLER_NOT_REPORTING_CTO: register-cto --reports-to first")
    hop: dict[str, Any] = {
        "session": str(record["cto_session"]),
        "event_uuid": issuer_commission_event.strip(),
    }
    if adoption_event is not None:
        # An adopted CTO: the operator typed the reparent in this session. The role record must
        # say the reporting line was moved (a bound --instruction-id), never a claim from an arg.
        if not record.get("reparented_from"):
            raise ValueError("ADOPTION_NOT_REPARENTED: register-cto --instruction-id first")
        hop["adoption"] = {"event_uuid": adoption_event.strip()}
    return [hop, *(upstream or [])]


def split_launch_record(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    """(record, body, error) from a seed. The record is the seed's last non-empty line and
    the only ``L9-Launch-Record:`` line; the body is everything before it."""
    import base64  # noqa: PLC0415

    lines = text.rstrip("\n").split("\n")
    marked = [i for i, line in enumerate(lines) if line.startswith(LAUNCH_RECORD_PREFIX)]
    if not marked:
        return None, text, "seed carries no L9-Launch-Record (CG#1623)"
    if len(marked) != 1 or marked[0] != len(lines) - 1:
        return None, text, "L9-Launch-Record must be the seed's single last line"
    body = "\n".join(lines[:-1])
    token = lines[-1][len(LAUNCH_RECORD_PREFIX) :].strip()
    try:
        record = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    except (ValueError, TypeError):
        return None, body, "L9-Launch-Record does not decode"
    if not isinstance(record, dict) or record.get("schema") != LAUNCH_RECORD_SCHEMA:
        return None, body, f"L9-Launch-Record is not {LAUNCH_RECORD_SCHEMA}"
    return record, body, None


def launch_record_reasons(seed_text: str, *, parent: str) -> tuple[list[str], dict[str, Any]]:
    """Why the seed's launch record does not bind this seed to ``parent`` (the server parent).

    Returns (reasons, commission) where commission is the record's {session, event_uuid}."""
    record, body, error = split_launch_record(seed_text)
    if record is None:
        return [str(error)], {}
    reasons: list[str] = []
    if record.get("role") != ROLE_AUDITOR:
        reasons.append("launch record is not an auditor launch")
    if not parent or record.get("cto_session") != parent:
        reasons.append("launch record names another parent than the server's")
    if record.get("body_sha256") != _digest(body):
        reasons.append("launch record body digest differs from the seed body")
    assigned = seed_assignment(body)
    if assigned is None or (
        record.get("lane") != assigned["lane"]
        or str(record.get("lane_pr") or "").lower() != assigned["lane_pr"].lower()
    ):
        reasons.append("launch record lane or Lane-PR differs from the seed's")
    raw = record.get("commission")
    commission: dict[str, Any] = raw if isinstance(raw, dict) else {}
    if commission.get("session") != parent or not commission.get("event_uuid"):
        reasons.append("launch record commission does not name the parent's own event")
    if "delegation" in commission:
        malformed = _delegation_shape_reason(commission.get("delegation"), parent)
        if malformed:
            reasons.append(malformed)
    return reasons, commission


def _event_text(content: Any) -> str | None:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        raw = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        texts = [t for t in raw if isinstance(t, str)]
        if texts and len(texts) == len(raw):
            return "\n".join(texts)
    return None


def commission_event_reason(response: Any, event_uuid: str) -> str | None:
    """None when ``response`` (a get_event result) is the operator's own typed ``/lcto``."""
    text, reason = _operator_typed_text(response, event_uuid)
    if reason:
        return reason
    if not text or not _COMMISSION.search(text.strip()):
        return f"commission event does not invoke {COMMISSION_COMMAND}"
    return None


def adoption_event_reason(response: Any, event_uuid: str, issuer: str) -> str | None:
    """None when ``response`` (a get_event result of the CTO's own session) is the operator's
    typed instruction that this session report to exactly ``issuer``.

    The same typed-by-the-operator evidence as the ``/lcto`` root, with the reparent grammar
    ``register-cto --reports-to`` is bound to (``operator_merge_instruction``)."""
    text, reason = _operator_typed_text(response, event_uuid)
    if reason:
        return reason
    import operator_merge_instruction as omi  # noqa: PLC0415 - heavy; only an adopted hop reads it

    items, _notes = omi.parse_reparent_instructions(text or "")
    if [item.get("reports_to") for item in items] != [issuer]:
        return f"adoption event does not instruct the session to report to {issuer}"
    return None


def _operator_typed_text(response: Any, event_uuid: str) -> tuple[str | None, str | None]:
    """``(text, None)`` for a get_event result that is one operator-typed message, else
    ``(None, reason)``: the evidence every operator-rooted event shares."""
    response = _as_json(response)
    ccr = response.get("ccr") if isinstance(response, dict) else None
    ccr = ccr if isinstance(ccr, dict) else response
    data = ccr.get("data") if isinstance(ccr, dict) else None
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        return None, "commission result is not one server event"
    user = data[0].get("user")
    if not isinstance(user, dict):
        return None, "commission result is not the named event"
    catchall = user.get("internal_anthropic_catchall")
    if not isinstance(catchall, dict) or user.get("uuid") != event_uuid:
        return None, "commission result is not the named event"
    if catchall.get("text_not_typed") or catchall.get("inbound_origin") in _MACHINE_ORIGINS:
        return None, "commission event was not typed by the operator"
    if catchall.get("inbound_origin"):
        return None, f"commission event origin {catchall['inbound_origin']!r} is not an operator's"
    message = catchall.get("message")
    blocks = message.get("content") if isinstance(message, dict) else None
    tool_made = any(catchall.get(key) for key in _TOOL_RESULT_KEYS) or (
        isinstance(blocks, list)
        and any(not isinstance(b, dict) or b.get("type") != "text" for b in blocks)
    )
    if tool_made:
        return None, "commission event is a tool result, not an operator's message"
    platform = catchall.get("client_platform")
    if not isinstance(platform, str) or not platform.strip():
        return None, "commission event carries no operator client evidence"
    text = _event_text(message.get("content")) if isinstance(message, dict) else None
    return text, None


def _transcript_tool_calls(transcript: Path, tool_name: str) -> list[tuple[Any, Any]]:
    """Every (input, result content) pair the host transcript records for ``tool_name``:
    an assistant ``tool_use`` answered by a non-error user ``tool_result``."""
    uses: dict[str, Any] = {}
    results: dict[str, Any] = {}
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        message = record.get("message") if isinstance(record, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if record.get("type") == "assistant" and block.get("type") == "tool_use":
                if block.get("name") == tool_name and isinstance(block.get("id"), str):
                    uses[block["id"]] = block.get("input")
            elif (
                record.get("type") == "user"
                and block.get("type") == "tool_result"
                and not block.get("is_error")
                and isinstance(block.get("tool_use_id"), str)
            ):
                results[block["tool_use_id"]] = block.get("content")
    return [(uses[k], results[k]) for k in uses if k in results]


def commission_reasons(transcript: Path, commission: dict[str, Any]) -> list[str]:
    """[] when this session's host transcript holds a ``get_event`` of the parent's
    commissioning event and the server returned the operator's typed ``/lcto``."""
    session, uuid = str(commission.get("session") or ""), str(commission.get("event_uuid") or "")
    last = "host transcript holds no get_event of the parent's commissioning event"
    for tool_input, content in _transcript_tool_calls(transcript, ASSIGNMENT_TOOL):
        if not isinstance(tool_input, dict) or tool_input.get("session_id") != session:
            continue
        if tool_input.get("event_uuid") != uuid:
            continue
        reason = commission_event_reason(content, uuid)
        if reason is None:
            return []
        last = reason
    return [last]


# --- AUD-SUCC-COMMISSION: the verified transitive commission chain ----------------------
# A CTO that a master launched has no operator-typed /lcto of its own: its commissioning
# event is the create_session seed the master sent. That seed alone proves nothing, so each
# hop issuer -> recipient is verified from server records the auditor read itself:
#   * get_event(recipient, event): an mcp_create_session seed (no tool result) whose
#     ``register-cto --reports-to`` names the issuer, and only the issuer;
#   * get_session(recipient): the server's parent_session_id is the issuer, so a claimed
#     reporting line the server did not record is a forged reports-to;
# and the chain must end at an operator-typed /lcto (:func:`commission_event_reason`).
# No new record: the chain rides in the existing launch record's ``commission``.

#: Operator -> Master CTO -> sub-CTO -> Auditor needs one hop; a bound stops a cycle walk.
DELEGATION_MAX_HOPS = 4
#: A session id never carries a dot; the rendered prompts end that sentence with one.
_REPORTS_TO = re.compile(r"register-cto[ \t]+--reports-to[ \t]+(?P<master>[A-Za-z0-9_-]+)")


def _delegation_shape_reason(hops: Any, parent: str) -> str | None:
    """None when ``hops`` is a well-formed delegation chain above ``parent``."""
    if not isinstance(hops, list) or not hops:
        return "launch record delegation is not a non-empty list of hops"
    if len(hops) > DELEGATION_MAX_HOPS:
        return f"launch record delegation exceeds {DELEGATION_MAX_HOPS} hops"
    seen = {parent}
    for hop in hops:
        session = hop.get("session") if isinstance(hop, dict) else None
        event = hop.get("event_uuid") if isinstance(hop, dict) else None
        if not (isinstance(session, str) and session and isinstance(event, str) and event):
            return "launch record delegation hop does not name a session and an event"
        if session in seen:
            return f"launch record delegation revisits session {session}"
        seen.add(session)
        if "adoption" in hop:
            adoption = hop["adoption"]
            uuid = adoption.get("event_uuid") if isinstance(adoption, dict) else None
            if not (isinstance(uuid, str) and uuid.strip()):
                return "launch record delegation hop adoption does not name an event_uuid"
    return None


def seed_commission_event_reason(response: Any, event_uuid: str, issuer: str) -> str | None:
    """None when ``response`` (a get_event result) is the create_session seed that commissioned
    its session as a CTO reporting to ``issuer``."""
    response = _as_json(response)
    ccr = response.get("ccr") if isinstance(response, dict) else None
    ccr = ccr if isinstance(ccr, dict) else response
    data = ccr.get("data") if isinstance(ccr, dict) else None
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        return "commission result is not one server event"
    user = data[0].get("user")
    catchall = user.get("internal_anthropic_catchall") if isinstance(user, dict) else None
    if not isinstance(catchall, dict) or user.get("uuid") != event_uuid:
        return "commission result is not the named event"
    if catchall.get("inbound_origin") != SEED_ORIGIN:
        return f"commission event is not a {SEED_ORIGIN} launch seed"
    message = catchall.get("message")
    blocks = message.get("content") if isinstance(message, dict) else None
    if any(catchall.get(key) for key in _TOOL_RESULT_KEYS) or (
        isinstance(blocks, list)
        and any(not isinstance(b, dict) or b.get("type") != "text" for b in blocks)
    ):
        return "commission event is a tool result, not a launch seed"
    text = _event_text(blocks) or ""
    named = {m.group("master") for m in _REPORTS_TO.finditer(text)}
    if not named:
        return "launch seed carries no register-cto --reports-to line"
    if named != {issuer}:
        return f"launch seed reports to {sorted(named)}, not {issuer}"
    return None


def _adoption_reason(transcript: Path, recipient: str, issuer: str, adoption_event: str) -> str:
    """ "" when this host transcript holds the operator's typed instruction, in ``recipient``'s own
    session, that ``recipient`` report to ``issuer``: the adoption of a CTO the issuer did not
    launch (``register-cto --reports-to <issuer> --instruction-id <id>`` is bound to exactly
    that typed instruction). Otherwise the first thing missing, named."""
    reason = f"host transcript holds no get_event of {recipient}'s adoption instruction"
    for tool_input, content in _transcript_tool_calls(transcript, ASSIGNMENT_TOOL):
        if not isinstance(tool_input, dict) or tool_input.get("session_id") != recipient:
            continue
        if tool_input.get("event_uuid") != adoption_event:
            continue
        reason = adoption_event_reason(content, adoption_event, issuer) or ""
        if not reason:
            break
    return reason


def _hop_reason(
    transcript: Path,
    recipient: str,
    event: str,
    issuer: str,
    adoption: dict[str, Any] | None = None,
) -> str | None:
    """None when this host transcript proves ``issuer`` commissioned ``recipient`` by ``event``,
    or, for an adopted CTO, that the operator typed the instruction that it report to ``issuer``
    (the server parent is then the original launcher's, so neither the launch seed nor the
    server parent is the evidence)."""
    if adoption is not None:
        return _adoption_reason(transcript, recipient, issuer, str(adoption["event_uuid"])) or None
    seed_reason = f"host transcript holds no get_event of {recipient}'s commissioning seed"
    for tool_input, content in _transcript_tool_calls(transcript, ASSIGNMENT_TOOL):
        if not isinstance(tool_input, dict) or tool_input.get("session_id") != recipient:
            continue
        if tool_input.get("event_uuid") != event:
            continue
        seed_reason = seed_commission_event_reason(content, event, issuer) or ""
        if not seed_reason:
            break
    if seed_reason:
        return seed_reason
    parent_reason = f"host transcript holds no get_session of {recipient}"
    for tool_input, content in _transcript_tool_calls(transcript, SESSION_TOOL):
        if not isinstance(tool_input, dict) or tool_input.get("session_id") != recipient:
            continue
        observed = _session_record(content)
        if observed is None or observed[0] != recipient:
            parent_reason = f"get_session result does not describe {recipient}"
            continue
        if observed[1] != issuer:
            return (
                f"server parent of {recipient} is {observed[1]}, not {issuer}: "
                "the claimed reporting line is forged"
            )
        return None
    return parent_reason


def delegation_reasons(transcript: Path, commission: dict[str, Any]) -> list[str]:
    """[] when every hop of ``commission['delegation']`` is verified and the chain ends at an
    operator-typed ``/lcto``; otherwise the first broken hop, named. Fails closed."""
    recipient = str(commission.get("session") or "")
    event = str(commission.get("event_uuid") or "")
    hops = commission.get("delegation")
    malformed = _delegation_shape_reason(hops, recipient)
    if malformed:
        return [malformed]
    for index, hop in enumerate(hops, start=1):
        issuer = str(hop["session"])
        reason = _hop_reason(transcript, recipient, event, issuer, hop.get("adoption"))
        if reason:
            return [f"delegation hop {index} ({issuer} -> {recipient}): {reason}"]
        recipient, event = issuer, str(hop["event_uuid"])
    root = commission_reasons(transcript, {"session": recipient, "event_uuid": event})
    return [f"delegation root ({recipient}): {reason}" for reason in root]


def commission_chain_reasons(transcript: Path, commission: dict[str, Any]) -> list[str]:
    """The commission check: the operator-typed ``/lcto`` path unchanged when the launch
    record carries no delegation, the verified transitive chain when it does."""
    if "delegation" in commission:
        return delegation_reasons(transcript, commission)
    return commission_reasons(transcript, commission)


def _targets_own_session(tool_input: Any, remote_id: str, *, required: bool) -> bool:
    """The tool call addressed this session: its ``session_id`` argument, compared against
    the id the host gives this session (never taken from the argument itself)."""
    named = tool_input.get("session_id") if isinstance(tool_input, dict) else None
    if named in (None, ""):
        return not required
    return bool(remote_id) and named == remote_id


def observe_assignment(
    event: dict[str, Any], *, remote_id: str | None = None, home: Path | None = None
) -> str | None:
    """Apply one PostToolUse payload; returns what was recorded, or None.

    The observing session is the payload's ``session_id`` (host id) and the host's remote id
    for it (``remote_session_id``, from the hook process environment); a tool argument never
    names it. Recorded, and nothing else:

    * ``get_session`` of this session, whose server ``id`` is this session: the parent the
      server reports (``<sid>.parent.json``);
    * ``get_event`` of this session, when the event is the ``mcp_create_session`` seed with
      ``Brief-Kind: auditor``, a ``CTO ASSIGN`` line and a ``Lane-PR:``, and a parent was
      already observed that equals this session's registered CTO: the receipt (``<sid>.json``).
    """
    if event.get("hook_event_name") != "PostToolUse":
        return None
    sid = str(event.get("session_id") or "").strip()
    tool = str(event.get("tool_name") or "")
    use_id = str(event.get("tool_use_id") or "")
    transcript = str(event.get("transcript_path") or "")
    own = remote_id if remote_id is not None else remote_session_id()
    if not (sid and own and use_id and transcript):
        return None
    provenance = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "session_id": sid,
        "transcript_path": transcript,
        "tool_use_id": use_id,
    }
    if tool == SESSION_TOOL:
        if not _targets_own_session(event.get("tool_input"), own, required=False):
            return None
        observed = _session_record(event.get("tool_response"))
        if observed is None or observed[0] != own:
            return None
        _write_json(
            evidence_assignment_path(sid, ".parent"),
            {
                "schema": ASSIGNMENT_SCHEMA + "#parent",
                "recorder": ASSIGNMENT_RECORDER,
                "session_id": sid,
                "remote_session_id": own,
                "parent_session_id": observed[1],
                "provenance": provenance,
            },
        )
        return f"parent {observed[1]}"
    if tool != ASSIGNMENT_TOOL:
        return None
    if not _targets_own_session(event.get("tool_input"), own, required=True):
        return None
    seed = _seed_event(event.get("tool_response"))
    if seed is None or seed["origin"] != SEED_ORIGIN:
        return None
    assignment = seed_assignment(seed["text"])
    if assignment is None:
        return None
    try:
        parent = json.loads(evidence_assignment_path(sid, ".parent").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    role = _evidence_role(sid)
    cto = str(role.get("cto_session") or "") if role and role.get("role") == ROLE_AUDITOR else ""
    if not cto or parent.get("parent_session_id") != cto or parent.get("session_id") != sid:
        return None
    _write_json(
        evidence_assignment_path(sid),
        {
            "schema": ASSIGNMENT_SCHEMA,
            "recorder": ASSIGNMENT_RECORDER,
            "session_id": sid,
            "remote_session_id": own,
            "parent_session_id": cto,
            "seed_event_uuid": seed["uuid"],
            "seed_sha256": _digest(seed["text"]),
            **assignment,
            "recorded_at": _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "provenance": {
                **provenance,
                "parent_tool_use_id": str((parent.get("provenance") or {}).get("tool_use_id")),
            },
        },
    )
    return f"assignment {assignment['lane']} {assignment['lane_pr']}"


def _write_json(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def _transcript_tool_call(transcript: Path, tool_use_id: str) -> tuple[str, Any, Any] | None:
    """(tool name, tool input, tool result content) the host transcript records for
    ``tool_use_id``. Only an assistant ``tool_use`` and the non-error user ``tool_result``
    answering it count; text a model wrote or relayed into a turn is never a tool result."""
    name: str | None = None
    tool_input: Any = None
    result: Any = None
    found = False
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        message = record.get("message") if isinstance(record, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if (
                record.get("type") == "assistant"
                and block.get("type") == "tool_use"
                and block.get("id") == tool_use_id
            ):
                name, tool_input = str(block.get("name") or ""), block.get("input")
            elif (
                record.get("type") == "user"
                and block.get("type") == "tool_result"
                and block.get("tool_use_id") == tool_use_id
                and not block.get("is_error")
            ):
                result, found = block.get("content"), True
    return (name, tool_input, result) if name and found else None


def host_transcript(session_id: str, home: Path | None = None) -> Path | None:
    """This host session's own transcript, derived from the host, never from a receipt.

    Claude Code writes it at ``~/.claude/projects/<project slug>/<host session id>.jsonl``.
    Exactly one such file, resolved through symlinks and still inside the projects
    directory, is accepted; none, several, or one that resolves elsewhere is None.
    """
    if not session_id or _SAFE.sub("_", session_id) != session_id:
        return None
    projects = (home or Path.home()) / ".claude" / "projects"
    try:
        root = projects.resolve(strict=True)
        found = {p.resolve(strict=True) for p in projects.glob(f"*/{session_id}.jsonl")}
    except OSError:
        return None
    found = {p for p in found if p.is_file() and root in p.parents}
    return found.pop() if len(found) == 1 else None


def assignment_reasons(
    receipt: Any,
    *,
    session_id: str,
    cto_session: str,
    lane_pr: str,
    transcript: Path | None,
    remote_id: str,
) -> list[str]:
    """Why ``receipt`` does not attest that this session is ``lane_pr``'s assigned auditor.

    [] attests. Nothing is taken from what the receipt SAYS. ``transcript`` and
    ``remote_id`` are the host's own (``host_transcript``, ``remote_session_id``), never the
    receipt's: a receipt pointing at a JSONL file of the model's choosing proves nothing
    (audit F1, #1637). Every call re-derives from that transcript this session's own
    ``get_event`` tool call and result (the ``mcp_create_session`` seed with
    ``Brief-Kind: auditor``, a ``CTO ASSIGN`` line and ``Lane-PR``, uuid- and digest-equal
    to the receipt) and its own ``get_session`` call and result (server parent == the CTO).
    A model-written receipt, a relayed transcript line, a self-posted comment, a
    ``send_message`` ASSIGN or any other agent-generated approval presented as a CTO or
    human authorization has no such tool result and fails (M-A3-4).
    """
    if not isinstance(receipt, dict) or receipt.get("schema") != ASSIGNMENT_SCHEMA:
        return [f"not a {ASSIGNMENT_SCHEMA} receipt"]
    reasons: list[str] = []
    raw = receipt.get("provenance")
    provenance: dict[str, Any] = raw if isinstance(raw, dict) else {}
    remote = remote_id
    if receipt.get("recorder") != ASSIGNMENT_RECORDER:
        reasons.append(f"recorder is not the {ASSIGNMENT_RECORDER}")
    if provenance.get("hook_event_name") != "PostToolUse":
        reasons.append("not recorded by a PostToolUse hook")
    if provenance.get("tool_name") != ASSIGNMENT_TOOL:
        reasons.append(f"evidence tool is not {ASSIGNMENT_TOOL}")
    if not session_id or receipt.get("session_id") != session_id:
        reasons.append("receipt names another host session")
    if provenance.get("session_id") != session_id:
        reasons.append("hook provenance names another host session")
    if not remote:
        reasons.append("the host gives this session no remote session id")
    elif receipt.get("remote_session_id") != remote:
        reasons.append("receipt names another remote session than the host's")
    if transcript is None:
        reasons.append("this session's host transcript cannot be located")
    if reasons or transcript is None:
        return reasons
    use_id = str(provenance.get("tool_use_id") or "")
    observed = _transcript_tool_call(transcript, use_id) if use_id else None
    if observed is None:
        return ["host transcript holds no matching get_event tool result"]
    name, tool_input, content = observed
    if name != ASSIGNMENT_TOOL:
        return [f"host transcript tool is {name!r}, not {ASSIGNMENT_TOOL}"]
    seed = _seed_event(content)
    if seed is None:
        return ["host tool result is not one server event"]
    if not _targets_own_session(tool_input, remote, required=True):
        reasons.append("the get_event call addressed another session")
    if seed["origin"] != SEED_ORIGIN:
        reasons.append(f"event inbound_origin {seed['origin']!r} is not {SEED_ORIGIN!r}")
    if receipt.get("seed_event_uuid") != seed["uuid"]:
        reasons.append("receipt seed uuid differs from the host-observed event")
    if receipt.get("seed_sha256") != _digest(seed["text"]):
        reasons.append("receipt seed digest differs from the host-observed seed")
    assigned = seed_assignment(seed["text"])
    if assigned is None:
        reasons.append("seed is not a Brief-Kind: auditor assignment with CTO ASSIGN and Lane-PR")
    elif assigned["lane_pr"].lower() != lane_pr.lower():
        reasons.append(f"seed does not assign {lane_pr}")
    # The parent comes from a second host-observed tool result, never from the receipt: a
    # builder that launched a session with an auditor seed is that session's parent.
    parent_use = str(provenance.get("parent_tool_use_id") or "")
    parent_seen = _transcript_tool_call(transcript, parent_use) if parent_use else None
    record = _session_record(parent_seen[2]) if parent_seen else None
    if not parent_seen or parent_seen[0] != SESSION_TOOL or record is None:
        reasons.append(f"host transcript holds no {SESSION_TOOL} tool result")
    elif record[0] != remote or not _targets_own_session(parent_seen[1], remote, required=False):
        reasons.append("the get_session result describes another session")
    elif not cto_session or record[1] != cto_session:
        reasons.append("host-observed parent session is not this session's CTO")
    else:
        # CG#1623: equality is not registration. The seed must carry the parent's launch
        # record, and the parent's commissioning event must be the operator's typed /lcto.
        launch, commission = launch_record_reasons(seed["text"], parent=record[1])
        reasons.extend(launch)
        if not launch:
            reasons.extend(commission_chain_reasons(transcript, commission))
    return reasons


#: Reason every assignment decision carries until a host-attestation capability exists
#: (master ruling CA-Q7 = INERT, CTO ANSWER M-A3-14; tracked in #1623).
HOST_ATTESTATION_UNAVAILABLE = "HOST_ATTESTATION_UNAVAILABLE"


def host_attestation(receipt: dict[str, Any], session_id: str) -> str | None:
    """None when the host itself attests that ``receipt`` was written by the host observer
    from a real tool response; otherwise the reason it cannot.

    Everything else the decision checks lives in files a process in the container can
    write, and ``observe_assignment`` is callable in-process with a fabricated payload (A3b
    audit, CA-Q7). Only evidence the model cannot produce closes that, and no such
    capability exists yet, so this always refuses: the contribution decision fails closed
    and placeholder-first stays operative. Tests that exercise the future admit path patch
    this function in-process and say so.
    """
    del receipt, session_id
    return (
        f"{HOST_ATTESTATION_UNAVAILABLE}: no host attestation capability exists "
        "(CA-Q7, #1623); placeholder-first stays operative"
    )


def assignment_decision(
    lane_pr: str, session_id: str | None = None, home: Path | None = None
) -> list[str]:
    """Reasons this host session is NOT ``lane_pr``'s assigned auditor; [] when it is.

    Reads this session's role record (must be ``auditor``; its ``cto_session`` names the CTO)
    and its receipt, then re-checks the receipt against host evidence. Every one of them is
    located from the account's home (``_account_home``), never from HOME or an environment
    override (audit F1, #1646). Never raises: an unreadable record or receipt is a reason,
    so callers deny. ``home`` is ignored and kept only for call compatibility.
    """
    del home
    sid = current_session_id(session_id)
    try:
        role = _evidence_role(sid)
        if not role or role.get("role") != ROLE_AUDITOR:
            return ["this session is not a registered auditor"]
        receipt = json.loads(evidence_assignment_path(sid).read_text(encoding="utf-8"))
        reasons = assignment_reasons(
            receipt,
            session_id=sid,
            cto_session=str(role.get("cto_session") or ""),
            lane_pr=lane_pr,
            transcript=host_transcript(sid, _account_home()),
            remote_id=remote_session_id(),
        )
        if not reasons:
            attested = host_attestation(receipt, sid)
            if attested is not None:
                reasons.append(attested)
        return reasons
    except (OSError, ValueError) as exc:
        return [f"assignment receipt unreadable ({type(exc).__name__})"]
    except Exception as exc:  # noqa: BLE001 - an authorization probe never passes on a fault
        return [f"assignment check failed ({type(exc).__name__}: {exc})"]


class AuthorshipUnknown(Exception):
    """git could not answer inside a repository: callers fail closed."""


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo), *args],  # noqa: S607
        capture_output=True,
        check=False,
        timeout=20,
    )


def _repo_of(path: Path) -> tuple[Path, str] | None:
    """(repository top level, path relative to it), or None outside any repository."""
    probe = path.parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        proc = _git(probe, "rev-parse", "--show-toplevel")
    except (OSError, subprocess.SubprocessError) as exc:
        raise AuthorshipUnknown(f"git did not run: {exc}") from exc
    if proc.returncode != 0:
        return None
    top = Path(proc.stdout.decode().strip()).resolve()
    try:
        rel = path.resolve().relative_to(top)
    except ValueError:
        return None
    return top, rel.as_posix()


_TRAILER_TOKEN, _, _TRAILER_VALUE = AUDITOR_TRAILER.partition(": ")
# Trailers git itself generates; one of them lets a block hold some non-trailer lines.
_GIT_GENERATED_PREFIXES = ("Signed-off-by: ", "(cherry picked from commit ")


def _separator_at(line: str) -> int:
    """Position of the ``:`` that ends a trailer token, or -1 (git's find_separator):
    token characters, optional whitespace after them, then the separator."""
    whitespace_found = False
    for pos, char in enumerate(line):
        if char == ":":
            return pos
        if not whitespace_found and (char.isascii() and char.isalnum() or char == "-"):
            continue
        if pos and char in " \t":
            whitespace_found = True
            continue
        return -1
    return -1


def _trailer_block(lines: list[str]) -> list[str]:
    """The lines of the message's final trailer block, by git's rule.

    A port of git's ``find_trailer_block_start`` (trailer.c), as
    ``git interpret-trailers --parse --no-divider`` applies it to a commit body. The
    title paragraph is never trailers. The candidate is the last paragraph. It
    counts when every line in it is a trailer, or when it holds a git-generated
    trailer and at least a quarter of its lines are trailers. Lines starting with
    whitespace continue the trailer above them."""
    end = len(lines)
    while end and (not lines[end - 1].strip() or lines[end - 1].startswith("#")):
        end -= 1
    end_of_title = 0
    while end_of_title < end and lines[end_of_title].strip():
        end_of_title += 1
    trailer_lines = non_trailer_lines = continuation_lines = 0
    recognized_prefix = False
    for index in range(end - 1, end_of_title - 1, -1):
        line = lines[index]
        if line.startswith("#"):
            continue
        if not line.strip():
            qualifies = (recognized_prefix and trailer_lines * 3 >= non_trailer_lines) or (
                trailer_lines and not non_trailer_lines
            )
            return lines[index + 1 : end] if qualifies else []
        if line.startswith(_GIT_GENERATED_PREFIXES):
            trailer_lines += 1
            continuation_lines = 0
            recognized_prefix = True
        elif _separator_at(line) >= 1 and not line[0].isspace():
            trailer_lines += 1
            continuation_lines = 0
        elif line[0].isspace():
            continuation_lines += 1
        else:
            non_trailer_lines += continuation_lines + 1
            continuation_lines = 0
    return []


def _carries_auditor_trailer(body: str) -> bool:
    """True when ``body`` carries ``L9-Session-Role: auditor`` as a real git trailer.

    Only the final trailer block counts, found the way
    ``git interpret-trailers --parse`` finds it (``_trailer_block``). The same words
    quoted in prose, mid-body, or in a non-final paragraph do not make a commit
    auditor-authored. The parse runs in-process, so the authorship budget of one
    ``git log`` per decision is unchanged; a body git could not read has already
    raised AuthorshipUnknown at the ``git log`` call, and callers fail closed."""
    if _TRAILER_TOKEN.lower() not in body.lower():
        return False
    block = _trailer_block(body.split("\n"))
    for index, line in enumerate(block):
        separator = _separator_at(line)
        if separator < 1 or line[0].isspace():
            continue
        value = line[separator + 1 :]
        for follow in block[index + 1 :]:
            if not follow[:1].isspace():
                break
            value += " " + follow.strip()
        token = line[:separator].strip()
        if token.lower() == _TRAILER_TOKEN.lower() and value.strip() == _TRAILER_VALUE:
            return True
    return False


def auditor_commits(path: Path) -> list[str]:
    """Commits reachable from HEAD that touch ``path`` and carry the auditor trailer,
    newest first. Raises AuthorshipUnknown when git fails inside a repository."""
    located = _repo_of(path)
    if located is None:
        return []
    top, rel = located
    head = _git(top, "rev-parse", "--verify", "-q", "HEAD")
    if head.returncode != 0:
        return []  # an unborn branch has no history to protect
    proc = _git(top, "log", "--format=%H%x00%B%x01", "HEAD", "--", rel)
    if proc.returncode != 0:
        raise AuthorshipUnknown(proc.stderr.decode(errors="replace").strip()[:300])
    found: list[str] = []
    for entry in proc.stdout.decode(errors="replace").split("\x01"):
        sha, _, body = entry.strip("\n").partition("\x00")
        if sha and _carries_auditor_trailer(body):
            found.append(sha.strip())
    return found


def _has_marker(path: Path) -> bool:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for _ in range(_MARKER_LINES):
                line = handle.readline()
                if not line:
                    break
                if AUDITOR_MARKER in line:
                    return True
    except OSError:
        return False
    return False


def scope_path(path: Path) -> str:
    """The path as the test-path rule judges it: relative to its repository when it is in
    one (a parent directory named ``tests`` outside the repository does not count)."""
    try:
        located = _repo_of(path)
    except AuthorshipUnknown:
        located = None
    return located[1] if located else path.as_posix()


def auditor_authored(path: Path) -> bool:
    """True for a test path an auditor commit touched or that carries the marker.

    Raises AuthorshipUnknown when that cannot be determined (callers fail closed).
    False for every path while the auditor hold is active (:func:`auditor_hold_active`)."""
    if auditor_hold_active():
        return False
    try:
        if not is_test_path(scope_path(path)):
            return False
        if _has_marker(path):
            return True
        return bool(auditor_commits(path))
    except (OSError, subprocess.SubprocessError) as exc:
        raise AuthorshipUnknown(f"git did not run: {exc}") from exc


class AuthorshipBudgetExceeded(AuthorshipUnknown):
    """The batched authorship scan ran out of its time budget: callers fail closed."""


#: Directories a directory scan never descends into: git's own store and a virtualenv.
_SCAN_PRUNE = frozenset({".git", ".venv"})


def _left(deadline: float, clock: Callable[[], float], what: str) -> float:
    left = deadline - clock()
    if left <= 0:
        raise AuthorshipBudgetExceeded(f"budget spent before {what}")
    return left


def _git_bounded(
    repo: Path, args: list[str], deadline: float, clock: Callable[[], float]
) -> subprocess.CompletedProcess[bytes]:
    """One git call whose timeout is what is left of the caller's budget."""
    try:
        return subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(repo), "-c", "core.quotepath=off", *args],  # noqa: S607
            capture_output=True,
            check=False,
            timeout=_left(deadline, clock, f"git {args[0]}"),
        )
    except subprocess.TimeoutExpired as exc:
        raise AuthorshipBudgetExceeded(f"git {args[0]} in {repo} ran past the budget") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise AuthorshipUnknown(f"git did not run: {exc}") from exc


def _auditor_touched(
    top: Path, pathspecs: list[str], deadline: float, clock: Callable[[], float]
) -> set[str]:
    """Every path matching ``pathspecs`` that an auditor-trailer commit reachable from HEAD
    touched, from ONE ``git log`` (the batched form of ``auditor_commits``)."""
    head = _git_bounded(top, ["rev-parse", "--verify", "-q", "HEAD"], deadline, clock)
    if head.returncode != 0:
        return set()  # an unborn branch has no history to protect
    proc = _git_bounded(
        top,
        ["log", "-m", "--format=%x01%H%x00%B%x02", "--name-only", "HEAD", "--", *pathspecs],
        deadline,
        clock,
    )
    if proc.returncode != 0:
        raise AuthorshipUnknown(proc.stderr.decode(errors="replace").strip()[:300])
    touched: set[str] = set()
    for entry in proc.stdout.decode(errors="replace").split("\x01")[1:]:
        _sha, _, rest = entry.partition("\x00")
        body, _, names = rest.partition("\x02")
        if not _carries_auditor_trailer(body):
            continue
        for name in names.splitlines():
            name = name.strip()
            if not name:
                continue
            if name.startswith('"'):
                # git quoted a name it would not print raw; it cannot be matched safely.
                raise AuthorshipUnknown(f"auditor commit touches a quoted path {name[:120]}")
            touched.add(name)
    return touched


def _scan_repository(
    top: Path, directory: Path, deadline: float, clock: Callable[[], float]
) -> list[Path]:
    rel = directory.relative_to(top).as_posix() if directory != top else "."
    proc = _git_bounded(
        top,
        ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", rel],
        deadline,
        clock,
    )
    if proc.returncode != 0:
        raise AuthorshipUnknown(proc.stderr.decode(errors="replace").strip()[:300])
    candidates: list[str] = []
    found: list[Path] = []
    for raw in proc.stdout.decode(errors="replace").split("\0"):
        if not raw:
            continue
        path = top / raw.rstrip("/")
        if raw.endswith("/") or (path.is_dir() and not path.is_symlink()):
            found.extend(_scan(path, deadline, clock))  # a nested repository or submodule
        elif is_test_path(raw) and path.is_file():
            candidates.append(raw)
    if not candidates:
        return found
    protected: set[str] = set()
    for index, rel_path in enumerate(candidates):
        if index % 64 == 0:
            _left(deadline, clock, f"marker scan of {top}")
        if _has_marker(top / rel_path):
            protected.add(rel_path)
    protected |= _auditor_touched(top, [rel], deadline, clock) & set(candidates)
    return found + [top / rel_path for rel_path in sorted(protected)]


def _scan(directory: Path, deadline: float, clock: Callable[[], float]) -> list[Path]:
    proc = _git_bounded(directory, ["rev-parse", "--show-toplevel"], deadline, clock)
    if proc.returncode == 0:
        top = Path(proc.stdout.decode().strip()).resolve()
        resolved = directory.resolve()
        if resolved == top or top in resolved.parents:
            return _scan_repository(top, resolved, deadline, clock)
    # Outside any repository only the header marker can make a file auditor-authored.
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(directory):
        _left(deadline, clock, f"walk of {directory}")
        here = Path(dirpath)
        if here != directory and (".git" in dirnames or ".git" in filenames):
            dirnames[:] = []
            found.extend(_scan(here, deadline, clock))
            continue
        dirnames[:] = [name for name in dirnames if name not in _SCAN_PRUNE]
        for name in filenames:
            path = here / name
            if is_test_path(path.as_posix()) and _has_marker(path):
                found.append(path)
    return found


def auditor_authored_under(
    directory: Path,
    *,
    deadline: float,
    clock: Callable[[], float] = time.monotonic,
) -> list[Path]:
    """Auditor-authored test files at or below ``directory``, decided in bulk.

    Inside a repository: one ``git ls-files`` lists the candidates (tracked plus untracked
    not ignored, never ``.git`` or an ignored ``.venv``), the header marker is read from each
    test path, and one ``git log`` over the auditor-trailer commits answers authorship for
    all of them. Outside a repository the directory is walked (``.git`` and ``.venv``
    pruned; a nested repository is scanned as a repository) and only the marker counts,
    exactly as ``auditor_authored`` judges such a path.

    Raises AuthorshipBudgetExceeded when ``deadline`` (a ``clock`` value) passes first and
    AuthorshipUnknown when git cannot answer; callers fail closed on both. Empty while the
    auditor hold is active (:func:`auditor_hold_active`).
    """
    if auditor_hold_active():
        return []
    return _scan(directory, deadline, clock)


def auditor_authored_paths(
    paths: list[Path],
    *,
    deadline: float,
    clock: Callable[[], float] = time.monotonic,
) -> list[Path]:
    """The members of ``paths`` that are auditor-authored, judged as ``auditor_authored``
    judges each one, with one repository lookup per parent directory and one ``git log``
    per repository, every git call bounded by what is left of ``deadline``.

    Raises AuthorshipBudgetExceeded or AuthorshipUnknown; callers fail closed on both.
    Empty while the auditor hold is active (:func:`auditor_hold_active`)."""
    if auditor_hold_active():
        return []
    tops: dict[Path, Path | None] = {}
    pending: dict[Path, list[tuple[Path, str]]] = {}
    found: list[Path] = []
    for path in paths:
        probe = path.parent
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        if probe not in tops:
            proc = _git_bounded(probe, ["rev-parse", "--show-toplevel"], deadline, clock)
            tops[probe] = (
                Path(proc.stdout.decode().strip()).resolve() if proc.returncode == 0 else None
            )
        top = tops[probe]
        rel: str | None = None
        if top is not None:
            try:
                rel = path.resolve().relative_to(top).as_posix()
            except ValueError:
                rel = None
        if not is_test_path(rel if rel is not None else path.as_posix()):
            continue
        if _has_marker(path):
            found.append(path)
        elif rel is not None and top is not None:
            pending.setdefault(top, []).append((path, rel))
    for top, items in pending.items():
        touched = _auditor_touched(top, [rel for _path, rel in items], deadline, clock)
        found.extend(path for path, rel in items if rel in touched)
    return found


def auditor_bytes(path: Path) -> bytes | None:
    """The path's bytes at the newest auditor commit, or None (deleted there / none)."""
    commits = auditor_commits(path)
    located = _repo_of(path)
    if not commits or located is None:
        return None
    top, rel = located
    proc = _git(top, "show", f"{commits[0]}:{rel}")
    return proc.stdout if proc.returncode == 0 else None


# --------------------------------------------------------------------------
# auditor sections (lane GATE-EFFECT, CTO ANSWER M-FR01-003 item 1: AUTHORSHIP-SECTION)
#
# An auditor that adds its tests to a builder's test file fences them with
# ``# AUDITOR-SECTION[-<name>]-BEGIN`` / ``-END`` comment lines. Whole-file ownership made
# the lines outside those fences editable by nobody (#1706: the builder was refused, the
# auditor ruled them builder-written). When the auditor's baseline carries sections, they
# are what the auditor owns; a file without sections, or with the header marker, stays
# owned whole.

_SECTION_EDGE = re.compile(
    r"^[ \t]*#[ \t]*AUDITOR-SECTION(?:-(?P<name>[A-Za-z0-9_.]+(?:-[A-Za-z0-9_.]+)*?))?"
    r"-(?P<edge>BEGIN|END)[ \t]*\r?$"
)


def auditor_sections(text: str) -> list[str] | None:
    """The auditor sections of ``text`` in order, each with its BEGIN and END lines, or None
    when the fences are malformed (an END without its BEGIN, a nested or unclosed section).
    ``[]`` when the text has none."""
    sections: list[str] = []
    open_name: str | None = None
    current: list[str] = []
    for line in text.splitlines(keepends=True):
        match = _SECTION_EDGE.match(line.rstrip("\n"))
        if match is None:
            if open_name is not None:
                current.append(line)
            continue
        name = match.group("name") or ""
        if match.group("edge") == "BEGIN":
            if open_name is not None:
                return None
            open_name, current = name, [line]
            continue
        if open_name != name:
            return None
        current.append(line)
        sections.append("".join(current))
        open_name, current = None, []
    return None if open_name is not None else sections


def preserves_auditor_tests(path: Path, result: bytes | None) -> bool:
    """True when writing ``result`` to the auditor-authored ``path`` leaves the auditor's
    tests exactly as the auditor wrote them.

    The baseline is the file at the newest auditor commit (``auditor_bytes``). With the
    header marker, or with no sections in the baseline, the whole file is the auditor's and
    only a byte-identical result passes. Otherwise every section of the baseline must
    appear in ``result``, in order and byte-identical, and ``result`` may hold no other
    section; the lines outside the sections are the builder's. A deletion, an undecodable
    file or malformed fences on either side never pass. Raises AuthorshipUnknown when the
    baseline cannot be read."""
    if result is None:
        return False
    baseline = auditor_bytes(path)
    if baseline is None:
        return False
    if result == baseline:
        return True
    try:
        before = baseline.decode("utf-8")
        after = result.decode("utf-8")
    except UnicodeDecodeError:
        return False
    if AUDITOR_MARKER in "".join(before.splitlines(keepends=True)[:_MARKER_LINES]):
        return False
    owned = auditor_sections(before)
    if not owned:
        return False
    if auditor_sections(after) != owned:
        return False
    if path.suffix == ".py":
        return _auditor_tests_stay_live(before, after)
    return True


def _section_spans(text: str) -> list[tuple[int, int]]:
    """1-based (first, last) line numbers of every auditor section, fences included."""
    spans: list[tuple[int, int]] = []
    start: int | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = _SECTION_EDGE.match(line)
        if match is None:
            continue
        if match.group("edge") == "BEGIN":
            start = number
        elif start is not None:
            spans.append((start, number))
            start = None
    return spans


def _within(node: ast.stmt, spans: list[tuple[int, int]]) -> bool:
    end = getattr(node, "end_lineno", None) or node.lineno
    return any(first <= node.lineno and end <= last for first, last in spans)


#: Module names pytest reads from a test module to skip, mark or reparametrize every test in
#: it: binding one outside the auditor's sections can disable the auditor's tests.
_MODULE_HOOK = re.compile(
    r"^(?:pytestmark|pytest_\w+|setup_module|teardown_module|setup_function|"
    r"teardown_function|setUpModule|tearDownModule)$"
)
#: Calls that, run when the module is imported, can skip or end the whole module or rebind
#: names the parser cannot see.
_DISABLING_CALLS = frozenset(
    {
        "skip",
        "exit",
        "fail",
        "xfail",
        "importorskip",
        "setattr",
        "delattr",
        "globals",
        "vars",
        "exec",
        "eval",
        "compile",
        "__import__",
    }
)
#: Module-level statements that bind or run code the binding walk below does not follow.
_OPAQUE_STATEMENTS = (
    ast.If,
    ast.Try,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Global,
    ast.Nonlocal,
)


def _bound_names(node: ast.stmt) -> set[str]:
    """Module names ``node`` binds or deletes (a deletion is a binding to nothing)."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return {(alias.asname or alias.name).split(".")[0] for alias in node.names}
    names: set[str] = set()
    for inner in ast.walk(node):
        if isinstance(inner, ast.Name) and isinstance(inner.ctx, (ast.Store, ast.Del)):
            names.add(inner.id)
    return names


def _import_time_parts(node: ast.stmt) -> list[ast.AST]:
    """The parts of ``node`` Python evaluates when the module is imported."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = node.args
        return [*node.decorator_list, *args.defaults, *[d for d in args.kw_defaults if d]]
    if isinstance(node, ast.ClassDef):
        return [*node.decorator_list, *node.bases, *node.keywords, *node.body]
    return [node]


def _disables_at_import(node: ast.stmt) -> bool:
    for part in _import_time_parts(node):
        for inner in ast.walk(part):
            if isinstance(inner, ast.keyword) and inner.arg == "autouse":
                return True
            if isinstance(inner, ast.Call):
                func = inner.func
                if (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Attribute)
                    and func.value.attr == "mark"
                ):
                    continue  # a marker (pytest.mark.skip(...)) marks only what it decorates
                name = (
                    func.attr
                    if isinstance(func, ast.Attribute)
                    else func.id
                    if isinstance(func, ast.Name)
                    else None
                )
                if name is None or name in _DISABLING_CALLS:
                    return True
    return False


def _used_names(nodes: list[ast.stmt]) -> set[str]:
    """Names ``nodes`` read, plus the parameter names of their functions (pytest injects a
    fixture by parameter name, so a parameter is a use of the fixture it names)."""
    names: set[str] = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Name) and isinstance(inner.ctx, ast.Load):
                names.add(inner.id)
            elif isinstance(inner, ast.Attribute):
                continue
            elif isinstance(inner, ast.arg):
                names.add(inner.arg)
    return names


def _dependencies_unchanged(
    new: ast.Module, spans: list[tuple[int, int]], accepted: set[str]
) -> bool:
    """True when every module-level statement outside the auditor's sections that binds a
    name the sections use (directly, or through another such statement) is one the
    auditor's baseline already held, byte for byte as an AST (#1740 audit F2).

    A helper or fixture an auditor test calls is part of what the test checks: rewritten to
    ``pytest.skip()`` when it runs, or to return a constant, it silences the test while
    every section stays byte-identical. A new statement that replaces one in place
    (``_refused.__code__ = …``, ``sys.modules[__name__]._refused = …``) is refused too
    (#1740 audit F3)."""
    inside = [node for node in new.body if _within(node, spans)]
    outside = [node for node in new.body if not _within(node, spans)]
    wanted = _used_names(inside)
    seen: set[str] = set()
    while wanted - seen:
        name = next(iter(wanted - seen))
        seen.add(name)
        for node in outside:
            if name not in _bound_names(node):
                continue
            if ast.dump(node) not in accepted:
                return False
            wanted |= _used_names([node])
    tainted = _tainted_names(new, wanted)
    modules = _module_names(new)
    for node in outside:
        if ast.dump(node) not in accepted and _mutates_in_place(node, tainted, modules):
            return False
    return True


#: Names that reach the module object, or run code that can reach it, wherever they appear.
_MODULE_REACH = frozenset({"sys", "modules", "importlib", "builtins", "__builtins__"})
_MODULE_REACH_CALLS = frozenset({"globals", "vars", "locals", "__import__"})
#: Inverted default (#1740 audit F3, section 8): the only modules a builder statement near an
#: auditor section may use. Each is pure computation on values it is given: none reaches a
#: frame, a module namespace, the garbage collector, or rebinds a name, and none keeps
#: process-wide state a call can change (section 10: ``decimal`` was removed, since
#: ``getcontext``/``setcontext`` change the arithmetic context every Decimal operation uses;
#: ``re``'s cache can only be cleared, never made to answer differently). Every other import
#: (inspect, gc, unittest.mock, types, ctypes, pickle, functools, decimal, random, locale,
#: pytest, ...) is untrusted.
_TRUSTED_MODULES = frozenset(
    {
        "math",
        "cmath",
        "re",
        "json",
        "string",
        "fractions",
        "statistics",
        "textwrap",
        "itertools",
        "base64",
        "hashlib",
    }
)
#: The only builtins whose call result a builder statement may bind as trusted: constructors
#: and pure functions of their arguments.
_TRUSTED_BUILTINS = frozenset(
    {
        "dict",
        "list",
        "set",
        "frozenset",
        "tuple",
        "str",
        "bytes",
        "int",
        "float",
        "bool",
        "len",
        "range",
        "sorted",
        "reversed",
        "min",
        "max",
        "sum",
        "abs",
        "round",
        "enumerate",
        "zip",
        "repr",
        "isinstance",
        "any",
        "all",
    }
)
#: Attribute names that reach frames, code, closures or namespaces.
_INTROSPECTION_ATTR = re.compile(r"^(?:__\w+__|f_\w+|tb_\w+|gi_\w+|cr_\w+|ag_\w+|co_\w+)$")
#: Builtin calls that replace an attribute (``setattr``) or run text as code.
_MUTATING_CALLS = frozenset({"setattr", "delattr", "exec", "eval", "compile"})


def _mentions(node: ast.AST, names: set[str]) -> bool:
    """True when ``node`` reads any of ``names``, or calls anything but a trusted builtin or a
    call through a trusted name (inverted default: an untrusted call's result is unproven)."""
    for inner in ast.walk(node):
        if isinstance(inner, ast.Name) and inner.id in names:
            return True
        if isinstance(inner, ast.Call):
            func = inner.func
            if isinstance(func, ast.Name):
                if func.id not in _TRUSTED_BUILTINS:
                    return True
            elif isinstance(func, ast.Attribute):
                root = _target_root(func)
                if not isinstance(root, ast.Name) or root.id in names:
                    return True
            else:
                return True
    return False


def _module_names(tree: ast.Module) -> set[str]:
    """Every name an import binds anywhere in ``tree`` (trusted or not): each is a module
    object, or a value fetched from one, shared with every other user of that module."""
    names: set[str] = set()
    for inner in ast.walk(tree):
        if isinstance(inner, ast.Import):
            names.update((a.asname or a.name).split(".")[0] for a in inner.names)
        elif isinstance(inner, ast.ImportFrom):
            names.update(a.asname or a.name for a in inner.names)
    return names


def _exposes_module(node: ast.AST, modules: set[str]) -> bool:
    """True when ``node`` uses a module name other than as the root of a one-segment call
    (``json.loads(…)``). A module reached any other way (``textwrap.re``, the bare module,
    ``string._re.search``) is the shared module object, or one it re-exports, and the gate
    cannot prove which (#1740 audit F3, section 9: trusted modules are not closed)."""
    parents: dict[int, ast.AST] = {}
    for parent in ast.walk(node):
        for child in ast.iter_child_nodes(parent):
            parents[id(child)] = parent
    for inner in ast.walk(node):
        if not (isinstance(inner, ast.Name) and inner.id in modules):
            continue
        attr = parents.get(id(inner))
        call = parents.get(id(attr)) if attr is not None else None
        if not (
            isinstance(attr, ast.Attribute)
            and attr.value is inner
            and isinstance(call, ast.Call)
            and call.func is attr
        ):
            return True
    return False


def _bindings(tree: ast.Module) -> list[tuple[list[ast.AST], ast.AST | None]]:
    """Every (targets, value) binding anywhere in ``tree``; an import binds its name to its
    module (value None, judged by name below)."""
    found: list[tuple[list[ast.AST], ast.AST | None]] = []
    for inner in ast.walk(tree):
        if isinstance(inner, ast.Assign):
            found.append((list(inner.targets), inner.value))
        elif isinstance(inner, (ast.AnnAssign, ast.AugAssign)) and inner.value is not None:
            found.append(([inner.target], inner.value))
        elif isinstance(inner, ast.NamedExpr):
            found.append(([inner.target], inner.value))
        elif isinstance(inner, (ast.For, ast.AsyncFor)):
            found.append(([inner.target], inner.iter))
        elif isinstance(inner, (ast.With, ast.AsyncWith)):
            for item in inner.items:
                if item.optional_vars is not None:
                    found.append(([item.optional_vars], item.context_expr))
        elif isinstance(inner, ast.comprehension):
            found.append(([inner.target], inner.iter))
    return found


def _tainted_names(tree: ast.Module, wanted: set[str]) -> set[str]:
    """Names that may refer to a dependency of the auditor's sections or to the module
    object, anywhere in the file (#1740 audit F3, by effect): the dependencies themselves,
    every route to the module object (``sys`` and its aliases, ``from sys import modules``,
    ``importlib``, ``globals()``/``vars()``/``__import__``), and, to a fixed point, every
    name any binding (assignment, ``for``/``with``/comprehension target, walrus) gives a
    value that mentions a tainted name.

    Closed (#1740 audit F3, section 7): a value the parser cannot trace is unproven. Every
    function or lambda parameter (a fixture or a default can be the module object) and every
    name a ``def`` or ``class`` binds (a helper can return it) starts tainted."""
    tainted = set(wanted) | set(_MODULE_REACH)
    for inner in ast.walk(tree):
        if isinstance(inner, ast.arg):
            tainted.add(inner.arg)
        elif isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            tainted.add(inner.name)
        elif isinstance(inner, ast.ExceptHandler) and inner.name:
            tainted.add(inner.name)  # an exception carries its traceback and frames
    for inner in ast.walk(tree):
        # Inverted default (section 8): every import is untrusted unless its module is on
        # _TRUSTED_MODULES.
        if isinstance(inner, ast.Import):
            for alias in inner.names:
                if alias.name.split(".")[0] not in _TRUSTED_MODULES:
                    tainted.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(inner, ast.ImportFrom):
            if inner.level or (inner.module or "").split(".")[0] not in _TRUSTED_MODULES:
                tainted.update(alias.asname or alias.name for alias in inner.names)
    bindings = _bindings(tree)
    modules = _module_names(tree)
    changed = True
    while changed:
        changed = False
        for targets, value in bindings:
            if value is None:
                continue
            if not (_mentions(value, tainted) or _exposes_module(value, modules)):
                continue
            for target in targets:
                for name in (n.id for n in ast.walk(target) if isinstance(n, ast.Name)):
                    if name not in tainted:
                        tainted.add(name)
                        changed = True
    return tainted


def _target_root(target: ast.AST) -> ast.AST:
    """The innermost value of an attribute or subscript chain (``a.b[c].d`` -> ``a``)."""
    while isinstance(target, (ast.Attribute, ast.Subscript, ast.Starred)):
        target = target.value
    return target


def _unsafe_root(target: ast.AST, tainted: set[str]) -> bool:
    """True unless ``target``'s chain is rooted in a plain name proven untainted."""
    root = _target_root(target)
    return not isinstance(root, ast.Name) or root.id in tainted


def _mutation_targets(node: ast.stmt) -> list[ast.AST]:
    """Every target ``node`` writes or deletes through, anywhere in it."""
    targets: list[ast.AST] = []
    for inner in ast.walk(node):
        if isinstance(inner, ast.Assign):
            targets.extend(inner.targets)
        elif isinstance(inner, (ast.AugAssign, ast.AnnAssign)):
            targets.append(inner.target)
        elif isinstance(inner, ast.Delete):
            targets.extend(inner.targets)
        elif isinstance(inner, (ast.For, ast.AsyncFor)):
            targets.append(inner.target)
        elif isinstance(inner, (ast.With, ast.AsyncWith)):
            targets.extend(i.optional_vars for i in inner.items if i.optional_vars is not None)
        elif isinstance(inner, ast.comprehension):
            targets.append(inner.target)
    return targets


def _mutates_in_place(node: ast.stmt, tainted: set[str], modules: set[str]) -> bool:
    """True when ``node``, anywhere in it (a builder test body runs before the auditor's
    test too), can replace a dependency of the auditor's sections without binding its name
    (#1740 audit F3, judged by effect, failing closed):

    - a write or deletion through an attribute or subscript (assignment, augmented or
      annotated assignment, ``del``, a ``for``/``with``/comprehension target) whose chain is
      not rooted in a plain name proven untainted (``_tainted_names``);
    - a builtin ``setattr``/``delattr`` whose object is not such a name;
    - ``exec``/``eval``/``compile`` of anything (the text is unreadable here);
    - any call through an attribute whose chain is not rooted in a plain untainted name
      (``_refused.__setattr__(…)``, ``builtins.setattr(…)``, ``globals().update(…)``, a
      method of a fixture parameter): the gate cannot prove such a call mutates nothing it
      depends on (#1740 audit F3, section 7; closed rule);
    - any call to ``globals``/``vars``/``locals``/``__import__``.

    - any reach into a frame, code object, closure or namespace attribute (a dunder, or an
      ``f_``/``tb_``/``gi_``/``cr_``/``ag_``/``co_`` attribute), read or written (section 8).

    Inverted default (#1740 audit F3, section 8): a name is untainted only when proven so:
    an import of a module on ``_TRUSTED_MODULES``, or a value built only from trusted names
    and calls of ``_TRUSTED_BUILTINS``. Every other import, parameter, def/class name,
    exception binding and call result is untrusted.

    A mutation the gate cannot prove lands outside the sections' dependencies is refused."""
    for inner in ast.walk(node):
        if isinstance(inner, ast.Attribute) and _INTROSPECTION_ATTR.match(inner.attr):
            return True
    if _exposes_module(node, modules):
        return True
    for target in _mutation_targets(node):
        for part in ast.walk(target):
            if isinstance(part, (ast.Attribute, ast.Subscript)) and _unsafe_root(part, tainted):
                return True
    for inner in ast.walk(node):
        if not isinstance(inner, ast.Call):
            continue
        if isinstance(inner.func, ast.Attribute):
            if _unsafe_root(inner.func, tainted):
                return True
            continue
        if not isinstance(inner.func, ast.Name):
            return True  # a call of a call or subscript: its callee cannot be proven
        name = inner.func.id
        if name in _MODULE_REACH_CALLS:
            return True
        if name not in _MUTATING_CALLS:
            continue
        if name in {"exec", "eval", "compile"}:
            return True
        if not inner.args or _unsafe_root(inner.args[0], tainted):
            return True
    return False


def _auditor_tests_stay_live(before: str, after: str) -> bool:
    """True when every function and class the auditor's sections define is still what the
    module binds to that name, and no new builder statement outside the sections can disable
    the auditor's tests when the module is imported (#1740 audit F13).

    Byte-identical sections are not enough. pytest collects a module's final binding of a
    name, so a later same-name ``def``, a rebind (``= None``) or a ``del`` silences an
    auditor test. A module-level ``pytestmark``, a ``pytest_*`` hook, an autouse fixture
    or an import-time ``pytest.skip(..., allow_module_level=True)`` silences all of them.
    Statements the auditor's baseline already held outside the sections were there when
    the auditor wrote its tests and are not judged again. A new opaque module-level
    statement (a conditional, loop, ``with``, ``try`` or bare expression other than a
    string) is refused, and so is a file that does not parse (fail closed)."""
    try:
        old = ast.parse(before)
        new = ast.parse(after)
    except (SyntaxError, ValueError):
        return False
    old_spans, new_spans = _section_spans(before), _section_spans(after)
    owned = {
        node.name
        for node in old.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and _within(node, old_spans)
    }
    accepted = {ast.dump(node) for node in old.body if not _within(node, old_spans)}
    final: dict[str, bool] = {}
    for node in new.body:
        inside = _within(node, new_spans)
        for name in _bound_names(node):
            final[name] = inside and isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            )
        if inside or ast.dump(node) in accepted:
            continue
        if isinstance(node, _OPAQUE_STATEMENTS):
            return False
        if isinstance(node, ast.Expr) and not (
            isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        ):
            return False
        if any(_MODULE_HOOK.match(name) for name in _bound_names(node)):
            return False
        if _disables_at_import(node):
            return False
    if not all(final.get(name) is True for name in owned):
        return False
    return _dependencies_unchanged(new, new_spans, accepted)


# --------------------------------------------------------------------------
# pools (G13 item 4, D6)


def pools_dir(home: Path | None = None) -> Path:
    override = os.environ.get("L9_CTO_POOL_DIR", "").strip()
    if override:
        return Path(override)
    return (home or Path.home()) / ".l9" / "cto" / "pools"


def pool_path(cto_session: str, home: Path | None = None) -> Path:
    return pools_dir(home) / f"{_SAFE.sub('_', cto_session)[:160]}.json"


class PoolUnreadable(Exception):
    """A pool record exists but cannot be read: steering fails closed."""


def read_pool(cto_session: str, home: Path | None = None) -> dict[str, Any] | None:
    """The CTO's pool record, None when there is none, PoolUnreadable when it is broken."""
    if not cto_session:
        return None
    path = pool_path(cto_session, home)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PoolUnreadable(f"{path}: {exc}") from exc
    if (
        not isinstance(data, dict)
        or data.get("schema") != POOL_SCHEMA
        or not isinstance(data.get("members"), list)
    ):
        raise PoolUnreadable(f"{path} is not {POOL_SCHEMA}")
    return data


def pool_member_ids(pool: dict[str, Any]) -> set[str]:
    return {
        str(m.get("session_id"))
        for m in pool.get("members", [])
        if isinstance(m, dict) and m.get("session_id")
    }


#: Live auditors one CTO's pool may hold (governance/cto-mode/MODE.yaml
#: ``invariants.one_auditor_per_cto``, TWO AUDITORS PER CTO). Launch and unarchive share it.
MAX_POOL_AUDITORS = 2


def pool_auditors(pool: dict[str, Any]) -> set[str]:
    """The pool's live auditors. A row that names no session still counts as one."""
    return {
        str(m.get("session_id") or f"unnamed member {i}")
        for i, m in enumerate(pool.get("members", []))
        if isinstance(m, dict) and m.get("role") == ROLE_AUDITOR
    }


def pool_has_auditor(pool: dict[str, Any]) -> bool:
    return bool(pool_auditors(pool))


def _write_pool(cto_session: str, members: list[dict[str, Any]], home: Path | None) -> Path:
    path = pool_path(cto_session, home)
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {"schema": POOL_SCHEMA, "cto_session": cto_session, "members": members}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def add_pool_member(cto_session: str, member: str, role: str, home: Path | None = None) -> Path:
    pool = read_pool(cto_session, home) or {"members": []}
    members = [m for m in pool["members"] if isinstance(m, dict) and m.get("session_id") != member]
    members.append(
        {
            "session_id": member,
            "role": role,
            "added_at": _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    )
    return _write_pool(cto_session, members, home)


def remove_pool_member(cto_session: str, member: str, home: Path | None = None) -> bool:
    pool = read_pool(cto_session, home)
    if pool is None:
        return False
    members = [
        m for m in pool["members"] if not (isinstance(m, dict) and m.get("session_id") == member)
    ]
    if len(members) == len(pool["members"]):
        return False
    _write_pool(cto_session, members, home)
    return True


def register_child(
    cto_session: str, session_id: str | None = None, home: Path | None = None
) -> Path:
    return _register(ROLE_CHILD, cto_session, session_id, home)


_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def recorded_instruction(
    instruction_id: str, *, store: Path | None = None, now: float | None = None
) -> dict[str, Any] | None:
    """The live operator instruction the host prompt hook recorded under ``instruction_id``.

    The reader of the §6.2.13 receipt store (``operator_merge_instruction``): the entry must
    carry that exact id, be an authorization written by the host prompt hook with valid
    provenance and still be in force (``is_live``), and no cancellation from the same session
    may be recorded at or after it. ``store`` defaults to the account's store, the path a
    reader an agent may run looks at. Anything else, an unreadable store included, is None.
    """
    wanted = (instruction_id or "").strip()
    if not wanted:
        return None
    # nosemgrep: l9.baseline.python.broad-except -- unreadable store: no instruction
    try:
        import operator_merge_instruction as omi  # noqa: PLC0415 - sibling, loaded when used

        entries = omi.load_instructions(store or omi.account_store_path())
        stamp = time.time() if now is None else now
        match = next(
            (
                e
                for e in entries
                if e.get("id") == wanted
                and e.get("kind") == omi.KIND_AUTHORIZE
                and omi.is_live(e, stamp)
            ),
            None,
        )
        if match is None:
            return None
        revoked = any(
            e.get("kind") == omi.KIND_REVOKE
            and e.get("session_id") == match.get("session_id")
            and omi.is_live(e, stamp)
            and float(e["recorded_at"]) >= float(match["recorded_at"])
            for e in entries
        )
    except Exception:  # noqa: BLE001 - an unreadable store is no instruction, never a pass
        return None
    return None if revoked else dict(match)


def recorded_reparent(
    instruction_id: str,
    reports_to: str,
    *,
    session_id: str,
    store: Path | None = None,
    now: float | None = None,
    consume: bool = False,
) -> dict[str, Any]:
    """The verdict on reparenting ``session_id``'s CTO to ``reports_to`` on ``instruction_id``.

    FR-NEW-REPARENT: ``operator_merge_instruction.reparent_verdict`` over the §6.2.13 store,
    bound to the instruction, the identity (the receipt was typed in ``session_id``) and the
    destination, used once. A merge or decision receipt is never a reparent. An unreadable
    store is a refusal, never a pass.
    """
    try:
        import operator_merge_instruction as omi  # noqa: PLC0415 - sibling, loaded when used

        return omi.reparent_verdict(
            instruction_id,
            reports_to,
            session_id=session_id,
            store=store or omi.account_store_path(),
            now=now,
            consume=consume,
        )
    except Exception as exc:  # noqa: BLE001 - an unreadable store is no instruction
        return {"ok": False, "code": "UNREADABLE", "reason": f"{type(exc).__name__}: {exc}"}


def register_cto(
    reports_to: str,
    session_id: str | None = None,
    home: Path | None = None,
    *,
    directive_digest: str | None = None,
    instruction_id: str | None = None,
    require_instruction: bool = True,
    instruction_store: Path | None = None,
) -> Path:
    """Record this session as a CTO that reports to the master CTO ``reports_to``.

    ``directive_digest`` is the sha256 of the master directive that set the reporting line
    (B4): a later reader checks the line against that directive, not against memory.
    Changing an existing reporting line to another master is ``CTO REPARENT`` (item 4). It
    needs ``instruction_id``, a reparent receipt for that master the host prompt hook recorded
    from the operator's typed turn and that is still in force (:func:`recorded_reparent`, the
    CANONICAL_LAW §6.2.13 store), on the CLI and in the library alike. A merge instruction
    never moves a sub-CTO. A relayed request or a made-up id never moves a sub-CTO. A first
    registration, or re-registering under the same master, needs none. ``require_instruction``
    is kept for callers that name it; passing False does not lift the check.
    """
    sid = current_session_id(session_id)
    if directive_digest is not None and not _DIGEST.match(directive_digest):
        raise ValueError("DIRECTIVE_DIGEST_MALFORMED: expected 64 lowercase hex (sha256)")
    prior = read_role(sid, home) if sid else None
    reparent = bool(
        prior
        and prior.get("role") == ROLE_CTO
        and prior.get("cto_session")
        and prior["cto_session"] != reports_to.strip()
    )
    del require_instruction  # the check below is unconditional (CTO ruling, F2)
    if reparent and not (instruction_id or "").strip():
        raise ValueError(
            "REPARENT_NEEDS_OPERATOR_INSTRUCTION: this CTO already reports to "
            f"{prior['cto_session'] if prior else ''}; CTO REPARENT needs --instruction-id"
        )
    if reparent:
        verdict = recorded_reparent(
            str(instruction_id),
            reports_to,
            session_id=sid,
            store=instruction_store,
            consume=True,
        )
        if not verdict.get("ok"):
            raise ValueError(
                f"REPARENT_INSTRUCTION_NOT_RECORDED: {verdict.get('code')}: "
                f"{verdict.get('reason')}; CTO REPARENT needs the operator's own "
                "'report to <master session>' typed in this session, used once"
            )
    extra: dict[str, Any] = {}
    if directive_digest:
        extra["directive_digest"] = directive_digest
    if reparent:
        extra["reparented_from"] = prior["cto_session"] if prior else None
        extra["reparent_instruction_id"] = (instruction_id or "").strip()
    return _register(ROLE_CTO, reports_to, session_id, home, extra=extra)


def _register(
    role: str,
    cto_session: str,
    session_id: str | None = None,
    home: Path | None = None,
    *,
    extra: dict[str, Any] | None = None,
) -> Path:
    sid = current_session_id(session_id)
    if not sid:
        raise ValueError("SESSION_UNRESOLVED: pass --session-id or run inside a host session")
    if not cto_session.strip():
        raise ValueError("CTO_SESSION_REQUIRED")
    path = record_path(sid, home)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "schema": SCHEMA,
        "role": role,
        "session_id": sid,
        "remote_session_id": remote_session_id(),
        "cto_session": cto_session.strip(),
        "registered_at": _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "effect": _EFFECTS[role],
        **(extra or {}),
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "command",
        choices=(
            "register-child",
            "register-cto",
            "register-auditor",
            "trailer",
            "status",
            "clear",
            "launch-record",
        ),
    )
    parser.add_argument("--cto-session", "--reports-to", dest="cto_session", default="")
    parser.add_argument("--session-id", default=None)
    parser.add_argument(
        "--directive-digest",
        default=None,
        help="register-cto: sha256 of the master directive that set the reporting line (B4)",
    )
    parser.add_argument(
        "--instruction-id",
        default=None,
        help="register-cto under a new master (CTO REPARENT): the operator-recorded "
        "instruction id from the prompt hook (item 4)",
    )
    parser.add_argument(
        "--line",
        default=None,
        help="launch-record (CG#1623): the seed's L9-Launch-Record line; prints the decoded "
        "record, whose commission names the parent event the auditor reads with get_event",
    )
    args = parser.parse_args(argv)
    if args.command == "launch-record":
        record, _body, error = split_launch_record(args.line or "")
        if record is None:
            print(json.dumps({"record": None, "error": error}))
            return 2
        print(json.dumps(record, sort_keys=True))
        return 0
    if args.command == "register-cto":
        try:
            path = register_cto(
                args.cto_session,
                args.session_id,
                directive_digest=args.directive_digest,
                instruction_id=args.instruction_id,
                require_instruction=True,
            )
        except ValueError as exc:
            print(json.dumps({"role": None, "error": str(exc)}))
            return 2
        print(json.dumps({"role": ROLE_CTO, "record": str(path)}))
        return 0
    if args.command in ("register-child", "register-cto", "register-auditor"):
        role = {
            "register-child": ROLE_CHILD,
            "register-cto": ROLE_CTO,
            "register-auditor": ROLE_AUDITOR,
        }[args.command]
        try:
            path = _register(role, args.cto_session, args.session_id)
        except ValueError as exc:
            print(json.dumps({"role": None, "error": str(exc)}))
            return 2
        print(json.dumps({"role": role, "record": str(path)}))
        return 0
    sid = current_session_id(args.session_id)
    if args.command == "trailer":
        if not is_auditor(sid):
            print("not a registered auditor; no trailer", file=sys.stderr)
            return 1
        print(AUDITOR_TRAILER)
        return 0
    if args.command == "clear":
        try:
            record_path(sid).unlink()
            removed = True
        except (OSError, ValueError):
            removed = False
        print(json.dumps({"session_id": sid, "removed": removed}))
        return 0
    record = child_record(sid) or reporting_cto_record(sid)
    if not record:
        auditor = read_role(sid) if is_auditor(sid) else None
        record = auditor or {}
    print(
        json.dumps(
            {"session_id": sid, "role": record.get("role") or "solo", **record}, sort_keys=True
        )
    )
    return 0 if record else 1


if __name__ == "__main__":
    sys.exit(main())
