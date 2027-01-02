"""Capability utilization: evidence a capability was used, and the obligations it settles.

L9-SCU-OPERATIONAL-CONSUMPTION-01. One brain for two thin Claude Code hooks
(``capability_utilization_pretool.py``, ``capability_utilization_stop.py``).

What counts as evidence is a call the session actually made and the result it got,
read from the host transcript: ``capability_bind.py --check|--for-host``,
``vault_http.py``, ``topology_query.py find`` and the live graph reads
``topology_ceg.py ask|dependents``, the same two reads through the hosted L9-Ops-MCP
tools (``graph_find_providers``, ``graph_find_references``) and the Planner's
``planner_ceg.py frontier``. A recommendation, a tool being
present, or an intent to call is not evidence. The transcript is the source because
the host fires no PostToolUse hook for a command that exits non-zero (observed
2026-12-26, Claude Code 2.1.358), and an unbound ``--check`` exits 1: a PostToolUse
recorder would miss exactly the "unavailable" answers.

Obligations, each bounded so it cannot loop:

* a structured request to the operator for a named credential needs a bind check
  for that name (or its host) in the session, whatever the check answered;
* the first new source file a session writes in an area of a repository (the file's
  directory) needs one organization discovery read that belongs to that work: a
  Topology ``find`` or a graph ``ask``/``dependents`` made since the operator's last
  prompt, or an earlier one whose subject names the file, its directory or its
  repository. Whatever it answered. A read made for other work earlier in the session
  does not settle it;
* at Stop, a plain-text credential request or a claim that the vault or Topology is
  unavailable is compared with the same evidence.

**What was chosen.** A call and its answer show that something was asked. They do not show
that an option was weighed or taken. An agent that makes a material choice may record it:

    capability_evidence.py choice --subject NAME --chose build --rejected adopt=unfit
    capability_evidence.py result CHOICE_ID --result qualified --by REF

Both are voluntary and nothing blocks on them. Options and reasons are fixed words, so the
record stays countable and holds no narrative; the reasoning belongs in the pull request or
in ``session_state.py note --decision``. ``choice`` is the agent's own statement and proves
nothing by itself. ``result`` names what checked it, and is still not evidence of later value.

This module decides nothing about authority. A name that binds is not an action
grant (AGENTS.md, "a declaration, never a grant"); a check that answers unbound or
``infisical-machine-absent`` makes the request to the operator legitimate.

Records go to the existing ``~/.claude/l9/skill-usage.jsonl``: names, hosts and
outcomes only, never a value and never prompt text.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import secrets
import shlex
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SOURCE_SUFFIXES = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".sh", ".go", ".rs"})
NON_IMPLEMENTATION_DIRS = frozenset(
    {
        "tests",
        "test",
        "docs",
        "fixtures",
        "generated",
        "migrations",
        "node_modules",
        ".l9",
        ".claude",
        ".cursor",
        ".github",
    }
)
CREDENTIAL_DENY_LIMIT = 2
REUSE_DENY_LIMIT = 1
# Reuse is asked once an area; a session that opens many areas is asked this many times
# in all, then every further area is released and the release is recorded.
REUSE_SESSION_DENY_LIMIT = 3
STOP_BLOCK_LIMIT = 2
STOP_ENFORCE_ENV = "L9_CAPABILITY_STOP_ENFORCE"
PUBLICATION_RECEIPT_REL = Path(".l9") / "pr" / "pr-summary.json"
PUBLICATION_WINDOW_S = 900
VAULT_BIND_ACTIONS = frozenset({"check", "for-host", "http"})
# The organization's repositories are read two ways, recorded apart so a report can
# count each: ``topology`` is the published packets (``topology_query.py``) and
# ``graph`` is the live graph CEG serves (``topology_ceg.py ask|dependents``).
ORGANIZATION_READERS = frozenset({"topology", "graph"})
# The reads that look for what exists. ``status``, ``bundle`` and the Planner's
# ``frontier`` are counted as consumption and are not a search for something to reuse.
DISCOVERY_ACTIONS = frozenset({"find", "ask", "dependents"})
_MCP_GRAPH_RE = re.compile(r"^mcp__.+__graph_find_(providers|references)$")
_MCP_GRAPH_ACTIONS = {
    "providers": ("ask", "capability_kind"),
    "references": ("dependents", "repository"),
}
_MCP_REFUSED_RE = re.compile(r"forbidden|denied|not permitted|scope|unauthori[sz]ed", re.I)
_MCP_NOT_OBSERVED_RE = re.compile(r'"observed"\s*:\s*false')
# Too common in this organization's names to show that two subjects are the same work.
_COMMON_TOKENS = frozenset({"quantum", "src", "lib", "ops", "the", "and", "core", "main"})
_TOKEN_SPLIT_RE = re.compile(r"[^a-z0-9]+")

_ARGS = r"([^|;&\n<>]*)"
_BIND_RE = re.compile(r"capability_bind(?:\.py)?[\"']?\s+--(check|for-host|list)\b" + _ARGS)
_TOPOLOGY_RE = re.compile(r"topology_query(?:\.py)?[\"']?\s+(find|status|bundle)\b" + _ARGS)
# Reads only. ``index``, ``send``, ``verify`` and ``feed`` load the graph: not a read.
_GRAPH_RE = re.compile(r"topology_ceg(?:\.py)?[\"']?\s+(ask|dependents)\b" + _ARGS)
# The Planner's read of the same graph. Its subject is the admitted Plan; the bundle path
# is never recorded.
_PLANNER_RE = re.compile(r"planner_ceg(?:\.py)?[\"']?\s+(frontier)\b")
_PIPED_TO_SHELL_RE = re.compile(r"\|\s*(?:\S*/)?(?:ba|z)?sh\b")
# ``<<WORD`` and ``<<-WORD`` only: never the here-string ``<<<``.
_HEREDOC_RE = re.compile(r"(?<!<)<<(?!<)-?[ \t]*[\"']?([A-Za-z_][A-Za-z0-9_]*)[\"']?")
# Text on a line where ``<<`` is not a redirection: quoted strings and arithmetic.
_NOT_REDIRECTION_RE = re.compile(r"\$\(\(.*?\)\)|\"(?:\\.|[^\"\\])*\"|'[^']*'")
# A here-document whose reader is a shell is a script that runs.
_SHELL_READER_RE = re.compile(r"(?:^|[\s;&|(/])(?:ba|z)?sh(?:\s+-\S+)*\s*$")
_GRAPH_STATUS_RE = re.compile(r'"status"\s*:\s*"([A-Z_]+)"')
_GRAPH_OUTCOMES = {
    "OK": "succeeded",
    "PARTIAL": "partial",
    "NOT_OBSERVED": "not_observed",
    "UNKNOWN_REPOSITORY": "unknown_repository",
    "CEG_UNAVAILABLE": "unavailable",
    "REFUSED": "refused",
    "FORBIDDEN": "refused",
}
_VAULT_HTTP_RE = re.compile(r"vault_http(?:\.py)?[\"']?\s+" + _ARGS)
_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,80}$")
_NAME_TOKEN_RE = re.compile(r"\b[A-Z][A-Z0-9_]{2,80}\b")
_HOST_RE = re.compile(r"\b([a-z0-9-]+(?:\.[a-z0-9-]+)+)\b")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_PE_PATH_RE = re.compile(
    r"/\.l9/(?:programs/[^/]+/worktrees/TASK-|gov-worktrees/|program-worktrees/)"
)
_GIVE = r"(?:provide|paste|share|send|supply|give|set|add|enter)"
_ASK_RE = re.compile(rf"\b(?:{_GIVE}|type|input|need|needs|missing)\b", re.I)
_STRONG_ASK_RE = re.compile(
    rf"\b(?:please {_GIVE}|(?:can|could|would) you (?:please )?{_GIVE}|"
    rf"i need (?:you to|the|a|an|your)|need you to|"
    rf"you(?:'ll| will)? need to {_GIVE}|waiting (?:on|for) (?:you|the operator|the founder))\b",
    re.I,
)
_CREDENTIAL_NOUN_RE = re.compile(
    r"\b(?:api[ _-]?key|token|password|secret|credentials?|bearer)\b", re.I
)
_UNAVAILABLE_RE = re.compile(
    r"(?:\bunavailable\b|\b(?:not|isn't|is not) (?:available|accessible|configured|bound)\b|"
    r"\bno access\b|\b(?:do not|don't|cannot|can't) (?:have access|access|reach)\b)",
    re.I,
)
_CLAIM_TERMS = {
    "vault": re.compile(r"\b(?:infisical|vault|capability_bind)\b", re.I),
    "topology": re.compile(r"\btopology\b", re.I),
}
_HOOK_DENIED_RE = re.compile(r"^\s*PreToolUse:\w+ hook (?:error|denied|blocked)", re.I)
_TOPOLOGY_DOWN_RE = re.compile(r"HTTP [45]\d\d|not found|unread|rate limit|could not", re.I)

_GOV = "~/.cursor-governance"
_PY = f"{_GOV}/.venv/bin/python"
BIND_ROUTE = f"{_PY} {_GOV}/ops/secrets/capability_bind.py"
TOPOLOGY_ROUTE = f"{_PY} {_GOV}/ops/scripts/topology_query.py"
CHOICE_ROUTE = f"{_PY} {_GOV}/ops/autonomy/capability_evidence.py"

_INVENTORY: tuple[frozenset[str], dict[str, tuple[str, ...]]] | None = None


# --- storage ------------------------------------------------------------------


def log_path() -> Path:
    return Path.home() / ".claude" / "l9" / "skill-usage.jsonl"


def state_path(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id or "unknown")[:120]
    return Path.home() / ".l9" / "claude" / "capability-utilization" / f"{safe}.json"


def append_record(record: dict[str, Any]) -> None:
    if os.environ.get("L9_SKILL_USAGE_LOGGING", "true").lower() != "true":
        return
    row = dict(record)
    row.setdefault("ts", datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass


SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
READ_RECORD_ENV = "L9_CAPABILITY_READ_RECORD"


def record_read(capability: str, action: str, subject: str, status: str) -> None:
    """A reader's own record of one read it answered: counts and a name, never a value.

    The graph and packet readers call this themselves. A read is then counted whether it
    ran directly, through a wrapper script, or with its output piped into another command,
    where the command text or the status document cannot be seen in the transcript
    (findings D2 and D6). It must never fail a read: every error is swallowed.

    A row here means an agent ran the read. Only the readers' own command lines call this;
    a hook, a scheduled job or any other automatic caller must not, or the count stops
    meaning use.
    """
    # Only a read made inside an agent session is a use by that session. A reader run by
    # CI, by a scheduled feed or by a test suite is not, and a test run inside a session
    # would otherwise write its fixture reads into the real log.
    session_id = os.environ.get(SESSION_ENV, "")
    if not session_id:
        return
    if os.environ.get("PYTEST_CURRENT_TEST") and os.environ.get(READ_RECORD_ENV) != "1":
        return
    # nosemgrep: l9.baseline.python.broad-except
    try:
        outcome = _GRAPH_OUTCOMES.get(status, status.lower())
        append_record(
            {
                "event": "capability_invocation",
                "source": "reader",
                "session_id": session_id,
                "workspace": os.getcwd(),
                "capability": capability,
                "action": action,
                "subject": str(subject)[:160],
                "outcome": outcome,
                "transport": "cli",
            }
        )
    except Exception:  # noqa: BLE001
        pass


#: What a material choice can come to, in the words of ``rules/00-global.mdc``.
OPTIONS = (
    "already_met",
    "adopt",
    "configure",
    "compose",
    "repair_owner",
    "regenerate",
    "build",
)
#: Why an option that was weighed was not taken.
REJECTIONS = (
    "none_found",
    "unknown",
    "unfit",
    "unavailable",
    "not_permitted",
    "unproven",
    "costlier",
)
RESULTS = ("qualified", "failed", "abandoned")
_REF_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./@:#-]{0,159}$")


def choice_record(
    session_id: str, subject: str, chose: str, rejected: dict[str, str], provider: str = ""
) -> dict[str, Any]:
    """One material choice: names and fixed words only. Raises ``ValueError`` on anything else."""
    if not session_id:
        raise ValueError(f"no agent session: {SESSION_ENV} is not set")
    for label, value in (("subject", subject), ("provider", provider)):
        if (value or label == "subject") and not _REF_RE.match(value):
            raise ValueError(f"{label} must be a name or a reference, not prose")
    if chose not in OPTIONS:
        raise ValueError(f"chose must be one of {', '.join(OPTIONS)}")
    for option, reason in rejected.items():
        if option not in OPTIONS or reason not in REJECTIONS:
            raise ValueError(
                f"rejected is OPTION=REASON: an option above and one of {', '.join(REJECTIONS)}"
            )
    if chose in rejected:
        raise ValueError(f"{chose} is both chosen and rejected")
    if chose == "build" and not rejected:
        raise ValueError("build names at least one rejected option and why")
    return {
        "event": "capability_choice",
        "choice_id": secrets.token_hex(6),
        "session_id": session_id,
        "workspace": os.getcwd(),
        "subject": subject,
        "chose": chose,
        "provider": provider,
        "rejected": dict(rejected),
    }


def result_record(session_id: str, choice_id: str, result: str, by: str) -> dict[str, Any]:
    """What a recorded choice came to, and the reference of what checked it."""
    if result not in RESULTS:
        raise ValueError(f"result must be one of {', '.join(RESULTS)}")
    if not _REF_RE.match(by):
        raise ValueError("by names what checked it: a test, a run, a pull request or a commit")
    held = session_records(session_id) if session_id else []
    if not any(
        r.get("event") == "capability_choice" and r.get("choice_id") == choice_id for r in held
    ):
        raise ValueError(f"this session recorded no choice {choice_id}")
    return {
        "event": "capability_choice_result",
        "choice_id": choice_id,
        "session_id": session_id,
        "result": result,
        "by": by,
    }


def session_records(session_id: str) -> list[dict[str, Any]]:
    """This session's records. A malformed line is skipped, never fatal."""
    rows: list[dict[str, Any]] = []
    try:
        lines = log_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and str(row.get("session_id") or "") == session_id:
            rows.append(row)
    return rows


def _load_state(session_id: str) -> dict[str, Any]:
    try:
        raw = json.loads(state_path(session_id).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raw = {}
    return raw if isinstance(raw, dict) else {}


def _save_state(session_id: str, state: dict[str, Any]) -> None:
    try:
        path = state_path(session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


# --- classification -----------------------------------------------------------


def _tokens(raw: str) -> list[str]:
    try:
        return shlex.split(raw)
    except ValueError:
        return raw.split()


def _heredoc_openers(line: str) -> list[tuple[str, bool]]:
    """The here-documents a line opens, in order: the closing word, and whether it runs."""
    quoted_words = _NOT_REDIRECTION_RE.sub(lambda m: "\x00" * len(m.group(0)), line)
    openers: list[tuple[str, bool]] = []
    for match in _HEREDOC_RE.finditer(line):
        # The word itself may be quoted (``<<'EOF'``); only the ``<<`` must be real.
        if quoted_words[match.start() : match.start() + 2] != "<<":
            continue
        runs = bool(
            _SHELL_READER_RE.search(line[: match.start()])
            or _PIPED_TO_SHELL_RE.search(line[match.end() :])
        )
        openers.append((match.group(1), runs))
    return openers


def _without_heredocs(command: str) -> str:
    """The command with here-document bodies removed: a body is data, not a call.

    A session that writes documentation or a test through ``python - <<'EOF'`` names the
    tools in that text without running them (observed 2026-12-31: six such mentions were
    recorded as graph reads). Three bodies are kept, because dropping them hides a real
    call and the session is then denied for a check it made: one that never closes, one
    read by a shell (``bash <<EOF`` runs it), and anything that only looks like an
    opener (``<<<``, ``$((1 << n))``, ``<<`` inside quotes).
    """
    lines = command.splitlines()
    kept: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        kept.append(line)
        index += 1
        for closing, runs in _heredoc_openers(line):
            end = next((k for k in range(index, len(lines)) if lines[k].strip() == closing), None)
            if end is None:
                break
            if runs:
                kept.extend(lines[index:end])
            index = end + 1
    return "\n".join(kept)


def classify_command(command: str) -> list[dict[str, str]]:
    """The capability calls a shell command makes. Names and hosts only."""
    calls: list[dict[str, str]] = []
    found: list[tuple[int, dict[str, str]]] = []
    text = _without_heredocs(command or "")
    for match in _BIND_RE.finditer(text):
        action, tokens = match.group(1), _tokens(match.group(2))
        if action == "list":
            found.append((match.start(), {"capability": "vault", "action": "list", "subject": "*"}))
        elif action == "for-host":
            host = next((t.lower() for t in tokens if not t.startswith("-")), "")
            if host:
                call = {"capability": "vault", "action": "for-host", "subject": host}
                found.append((match.start(), call))
        else:
            for token in tokens:
                if _NAME_RE.fullmatch(token) or "#" in token:
                    call = {"capability": "vault", "action": "check", "subject": token}
                    found.append((match.start(), call))
    for match in _VAULT_HTTP_RE.finditer(text):
        host = _HOST_RE.search(match.group(1).lower())
        if host:
            call = {"capability": "vault", "action": "http", "subject": host.group(1)}
            found.append((match.start(), call))
    for match in _TOPOLOGY_RE.finditer(text):
        action = match.group(1)
        subject = next((t for t in _tokens(match.group(2)) if not t.startswith("-")), "")
        call = {"capability": "topology", "action": action, "subject": subject}
        found.append((match.start(), call))
    for match in _GRAPH_RE.finditer(text):
        subject = next((t for t in _tokens(match.group(2)) if not t.startswith("-")), "")
        call = {"capability": "graph", "action": match.group(1), "subject": subject}
        found.append((match.start(), call))
    for match in _PLANNER_RE.finditer(text):
        call = {"capability": "graph", "action": match.group(1), "subject": "strategic-plan"}
        found.append((match.start(), call))
    for _, call in sorted(found, key=lambda item: item[0]):
        calls.append(call)
    return calls


def outcome_of(call: dict[str, str], output: str | None, is_error: bool) -> str:
    """What the call achieved, from its result. No result yet is ``attempted``.

    A command a PreToolUse hook refused never ran: that is ``blocked``, and it is
    not evidence of a check.
    """
    if output is None:
        return "attempted"
    if _HOOK_DENIED_RE.search(output):
        return "blocked"
    if call.get("transport") == "mcp":
        # The hosted tool answers a document, not the reader's ``status``. A refusal is an
        # error result; nothing observed is ``"observed": false`` on a successful one.
        if is_error:
            return "refused" if _MCP_REFUSED_RE.search(output) else "unavailable"
        return "not_observed" if _MCP_NOT_OBSERVED_RE.search(output) else "succeeded"
    if call["capability"] == "graph":
        # The reader prints one JSON document whose ``status`` is the answer. An empty
        # answer (``NOT_OBSERVED``) exits 0 and is not a success: it is kept apart.
        statuses = _GRAPH_STATUS_RE.findall(output)
        known = _GRAPH_OUTCOMES.get(statuses[-1]) if statuses else None
        if known:
            return known
        return "failed" if is_error or statuses else "unknown"
    if call["capability"] == "topology":
        if not is_error:
            return "succeeded"
        return "unavailable" if _TOPOLOGY_DOWN_RE.search(output) else "failed"
    if call["action"] == "list":
        return "failed" if is_error else "succeeded"
    if call["action"] == "http":
        if re.search(r"\brefused\b", output, re.I):
            return "refused"
        return "failed" if is_error else "succeeded"
    # An undeclared or refused name is printed as ``<not-in-inventory>``, not by name.
    named = rf"(?:{re.escape(call['subject'])}|<not-in-inventory>)"
    prefix = named if call["action"] == "check" else r"\S+"
    states = re.findall(rf"(?m)^\s*(?:\S+ )?{prefix}: (\S+)", output)
    if "bound" in states:
        return "succeeded"
    if any("refused" in state for state in states):
        return "refused"
    if states:
        return "unavailable"
    return "failed" if is_error else "unknown"


def inventory(root: Path | None = None) -> tuple[frozenset[str], dict[str, tuple[str, ...]]]:
    """Declared credential names and registered hosts, offline, from the committed files.

    ``capability_bind`` owns both; this never logs in and never fetches a value.
    """
    global _INVENTORY
    if _INVENTORY is not None:
        return _INVENTORY
    base = root or Path(__file__).resolve().parents[2]
    secrets = base / "ops" / "secrets"
    names: frozenset[str] = frozenset()
    hosts: dict[str, tuple[str, ...]] = {}
    # Fail-soft by design: with no inventory no obligation applies, so a fault
    # here must not turn into a denial. Exception, not BaseException.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        if str(secrets) not in sys.path:
            sys.path.insert(0, str(secrets))
        spec = importlib.util.spec_from_file_location(
            "l9_capability_bind_inventory", secrets / "capability_bind.py"
        )
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            listed = module._inventory().get("root_env_keys") or []
            names = frozenset(str(n) for n in listed if _NAME_RE.fullmatch(str(n)))
            hosts = dict(module.host_registry())
    except Exception:  # noqa: BLE001
        names, hosts = frozenset(), {}
    _INVENTORY = (names, hosts)
    return _INVENTORY


# --- transcript ---------------------------------------------------------------


def _session_lines(transcript_path: str | None, session_id: str) -> list[dict[str, Any]]:
    if not transcript_path or not session_id:
        return []
    from operator_merge_instruction import _read_tail

    lines = _read_tail(Path(str(transcript_path)).expanduser()) or []
    records: list[dict[str, Any]] = []
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(record, dict)
            and str(record.get("sessionId") or "") == session_id
            and not record.get("isSidechain")
        ):
            records.append(record)
    return records


def _blocks(record: dict[str, Any]) -> list[dict[str, Any]]:
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _result_text(block: dict[str, Any], record: dict[str, Any]) -> str:
    content = block.get("content")
    if isinstance(content, list):
        content = " ".join(str(p.get("text") or "") for p in content if isinstance(p, dict))
    parts = [str(content or "")]
    full = record.get("toolUseResult")
    if isinstance(full, dict):
        parts += [str(full.get("stdout") or ""), str(full.get("stderr") or "")]
    return "\n".join(parts)


def _is_operator_prompt(record: dict[str, Any]) -> bool:
    """A turn the operator wrote: not a tool result and not host-injected text."""
    if record.get("type") != "user" or record.get("isMeta") or "toolUseResult" in record:
        return False
    return not any(b.get("type") == "tool_result" for b in _blocks(record))


def classify_tool_use(block: dict[str, Any]) -> list[dict[str, str]]:
    """The capability calls one ``tool_use`` block makes, with the transport it used."""
    name = str(block.get("name") or "")
    tool_input = block.get("input")
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    if name == "Bash":
        calls = classify_command(str(tool_input.get("command") or ""))
        return [{**call, "transport": "cli"} for call in calls]
    hosted = _MCP_GRAPH_RE.fullmatch(name)
    if hosted:
        action, field = _MCP_GRAPH_ACTIONS[hosted.group(1)]
        subject = str(tool_input.get(field) or "")[:160]
        return [{"capability": "graph", "action": action, "subject": subject, "transport": "mcp"}]
    return []


def transcript_calls(transcript_path: str | None, session_id: str) -> list[dict[str, str]]:
    """Capability calls the session made, each with the outcome its result shows.

    ``turn`` is ``current`` for a call made since the operator's last prompt and
    ``earlier`` for one made before it.
    """
    calls: list[dict[str, str]] = []
    results: dict[str, tuple[str, bool]] = {}
    for record in _session_lines(transcript_path, session_id):
        if _is_operator_prompt(record):
            for call in calls:
                call["turn"] = "earlier"
            continue
        for block in _blocks(record):
            kind = block.get("type")
            if record.get("type") == "assistant" and kind == "tool_use":
                for call in classify_tool_use(block):
                    calls.append(
                        {"tool_use_id": str(block.get("id") or ""), "turn": "current", **call}
                    )
            elif record.get("type") == "user" and kind == "tool_result":
                results[str(block.get("tool_use_id") or "")] = (
                    _result_text(block, record),
                    bool(block.get("is_error")),
                )
    for call in calls:
        output, is_error = results.get(call["tool_use_id"], (None, False))
        call["outcome"] = outcome_of(call, output, is_error)
    # A graph reader always prints a status document. A finished command that named the
    # reader and printed none did not run it (the name was an argument or quoted text).
    return [
        c
        for c in calls
        if not (
            c["capability"] == "graph" and c.get("transport") == "cli" and c["outcome"] == "unknown"
        )
    ]


def closing_text(transcript_path: str | None, session_id: str) -> str:
    """What the agent said since the last turn that was not a tool result."""
    from operator_merge_instruction import _assistant_text

    parts: list[str] = []
    for record in _session_lines(transcript_path, session_id):
        if record.get("type") == "user" and not record.get("isMeta"):
            is_result = "toolUseResult" in record or any(
                b.get("type") == "tool_result" for b in _blocks(record)
            )
            if not is_result:
                parts = []
            continue
        text = _assistant_text(record)
        if text:
            parts.append(text)
    return "\n".join(parts)


def harvest(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Record the session's finished capability calls once each; return all its evidence."""
    session_id = str(payload.get("session_id") or "")
    calls = transcript_calls(payload.get("transcript_path"), session_id)
    state = _load_state(session_id)
    seen = list(state.get("seen") or [])
    changed = False
    # A read its reader already recorded is not recorded again from the transcript.
    own = [
        f"{r.get('capability')}:{r.get('action')}"
        for r in session_records(session_id)
        if r.get("source") == "reader"
    ]
    paired = dict(state.get("paired") or {})
    for call in calls:
        key = f"{call['tool_use_id']}:{call['action']}:{call['subject']}"
        if call["outcome"] == "attempted" or key in seen:
            continue
        kind = f"{call['capability']}:{call['action']}"
        if call.get("transport") == "cli" and int(paired.get(kind, 0)) < own.count(kind):
            paired[kind] = int(paired.get(kind, 0)) + 1
            seen.append(key)
            changed = True
            continue
        append_record(
            {
                "event": "capability_invocation",
                "session_id": session_id,
                "workspace": payload.get("cwd", ""),
                "capability": call["capability"],
                "action": call["action"],
                "subject": call["subject"],
                "outcome": call["outcome"],
                "transport": call.get("transport", "cli"),
            }
        )
        seen.append(key)
        changed = True
    if changed:
        state = _load_state(session_id)
        state["seen"] = seen[-2000:]
        state["paired"] = paired
        _save_state(session_id, state)
    logged = [r for r in session_records(session_id) if r.get("event") == "capability_invocation"]
    return logged + [dict(call) for call in calls]


# --- obligations --------------------------------------------------------------


def _sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE_RE.split(text or "") if s.strip()]


def credential_subjects(
    text: str,
    names: frozenset[str],
    hosts: dict[str, tuple[str, ...]],
    *,
    strong: bool = False,
) -> list[str]:
    """Declared names or registered hosts a sentence asks the reader to supply."""
    ask = _STRONG_ASK_RE if strong else _ASK_RE
    subjects: list[str] = []
    for sentence in _sentences(text):
        if not ask.search(sentence):
            continue
        found = [t for t in _NAME_TOKEN_RE.findall(sentence) if t in names]
        if _CREDENTIAL_NOUN_RE.search(sentence):
            lowered = sentence.lower()
            found += [h for h in hosts if h in lowered]
        for subject in found:
            if subject not in subjects:
                subjects.append(subject)
    return subjects


def unavailable_claims(text: str) -> list[str]:
    """Capabilities a sentence says cannot be reached."""
    claims: list[str] = []
    for sentence in _sentences(text):
        if not _UNAVAILABLE_RE.search(sentence):
            continue
        for capability, term in _CLAIM_TERMS.items():
            if term.search(sentence) and capability not in claims:
                claims.append(capability)
    return claims


def has_vault_evidence(
    subject: str, records: list[dict[str, Any]], hosts: dict[str, tuple[str, ...]]
) -> bool:
    for record in records:
        if record.get("capability") != "vault" or record.get("action") not in VAULT_BIND_ACTIONS:
            continue
        if record.get("outcome") == "blocked":
            continue
        checked = str(record.get("subject") or "")
        if (
            checked == subject
            or subject in hosts.get(checked, ())
            or checked in hosts.get(subject, ())
        ):
            return True
    return False


def has_capability_evidence(capability: str, records: list[dict[str, Any]]) -> bool:
    return any(r.get("capability") == capability and r.get("outcome") != "blocked" for r in records)


def is_pe_worker(payload: dict[str, Any]) -> bool:
    """A Program Execution worker, on the predicates SessionStart already uses."""
    if os.environ.get("L9_PE_WORKER") == "1" or os.environ.get("L9_PROGRAM_TASK_ID"):
        return True
    tool_input = payload.get("tool_input")
    target = tool_input.get("file_path") if isinstance(tool_input, dict) else ""
    return any(_PE_PATH_RE.search(str(p or "")) for p in (payload.get("cwd"), target))


def is_new_source_write(payload: dict[str, Any]) -> bool:
    """A Write that creates a source file inside a repository, outside tests and docs."""
    tool_input = payload.get("tool_input")
    raw = str(tool_input.get("file_path") or "") if isinstance(tool_input, dict) else ""
    if not raw:
        return False
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(str(payload.get("cwd") or ".")) / path
    name = path.name
    if path.suffix not in SOURCE_SUFFIXES or path.exists():
        return False
    if name.startswith(("test_", "conftest", "__init__")) or path.stem.endswith("_test"):
        return False
    for parent in path.parents:
        if (parent / ".git").exists():
            inside = path.relative_to(parent).parts[:-1]
            return not NON_IMPLEMENTATION_DIRS.intersection(inside)
    return False


def _decision(payload: dict[str, Any], obligation: str, decision: str, key: str) -> None:
    append_record(
        {
            "event": "enforcement_decision",
            "session_id": str(payload.get("session_id") or ""),
            "workspace": payload.get("cwd", ""),
            "hook_event": str(payload.get("hook_event_name") or ""),
            "obligation": obligation,
            "decision": decision,
            "key": key,
            "agent_id": str(payload.get("agent_id") or ""),
        }
    )


def _subject(stem: str) -> str:
    """A file stem as a subject that ``choice`` accepts and a shell leaves alone."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", stem).strip("-.")[:80] or "file"


def _check_route(subject: str) -> str:
    flag = "--for-host" if "." in subject else "--check"
    return f"{BIND_ROUTE} {flag} {subject}"


def _credential_decision(payload: dict[str, Any]) -> tuple[str, str] | None:
    names, hosts = inventory()
    text = json.dumps(payload.get("tool_input") or {}, ensure_ascii=False).replace("\\n", "\n")
    subjects = credential_subjects(text, names, hosts)
    if not subjects:
        return None
    records = harvest(payload)
    unmet = [s for s in subjects if not has_vault_evidence(s, records, hosts)]
    if not unmet:
        return None
    session_id = str(payload.get("session_id") or "")
    state = _load_state(session_id)
    denies = dict(state.get("denies") or {})
    released = list(state.get("released") or [])
    denied: list[str] = []
    for subject in unmet:
        key = f"credential:{subject}"
        if int(denies.get(key, 0)) < CREDENTIAL_DENY_LIMIT:
            denies[key] = int(denies.get(key, 0)) + 1
            denied.append(subject)
            _decision(payload, "credential_request", "deny", key)
        elif key not in released:
            released.append(key)
            _decision(payload, "credential_request", "released", key)
    state.update({"denies": denies, "released": released})
    _save_state(session_id, state)
    if not denied:
        return None
    routes = "; ".join(_check_route(s) for s in denied)
    return (
        "deny",
        "Vault first: this asks the operator for a credential the vault declares "
        f"({', '.join(denied)}), and this session has not checked whether it binds. Run: {routes} "
        "(prints the name and its source, never the value). If it reports bound, use it and do "
        "not ask. If it reports unbound or infisical-machine-absent, ask again and quote that "
        "line: that is a real blocker. A bind is not an action grant.",
    )


def _name_tokens(text: str) -> set[str]:
    tokens = {t for t in _TOKEN_SPLIT_RE.split(text.lower()) if len(t) >= 3}
    return tokens - _COMMON_TOKENS


def reuse_scope(payload: dict[str, Any]) -> tuple[str, str, set[str]] | None:
    """The repository, the area in it and the names a new source file belongs to."""
    tool_input = payload.get("tool_input")
    raw = str(tool_input.get("file_path") or "") if isinstance(tool_input, dict) else ""
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(str(payload.get("cwd") or ".")) / path
    for parent in path.parents:
        if (parent / ".git").exists():
            area = "/".join(path.relative_to(parent).parts[:-1])
            names = _name_tokens(f"{parent.name} {area} {path.stem}")
            return str(parent), area, names
    return None


def is_relevant_discovery(call: dict[str, Any], names: set[str]) -> bool:
    """A discovery read that belongs to this work, whatever it answered.

    Made since the operator's last prompt, or earlier with a subject that names the
    file, its directory or its repository. A blocked command never ran.
    """
    if call.get("capability") not in ORGANIZATION_READERS or call.get("outcome") == "blocked":
        return False
    if call.get("action") not in DISCOVERY_ACTIONS:
        return False
    if call.get("turn") == "current":
        return True
    return bool(names & _name_tokens(str(call.get("subject") or "")))


def _reuse_decision(payload: dict[str, Any]) -> tuple[str, str] | None:
    session_id = str(payload.get("session_id") or "")
    if not is_new_source_write(payload):
        return None
    scope = reuse_scope(payload)
    if scope is None:
        return None
    root, area, names = scope
    key = f"reuse:{Path(root).name}:{area or '.'}"
    state = _load_state(session_id)
    settled = dict(state.get("reuse_settled") or {})
    if key in settled:
        return None
    logged = harvest(payload)
    calls = transcript_calls(payload.get("transcript_path"), session_id)
    # What the readers recorded themselves also counts, where it names this work: such a
    # read may be invisible in the transcript (a wrapper script, piped output).
    calls += [{**r, "turn": "earlier"} for r in logged if r.get("source") == "reader"]
    denies = dict(state.get("denies") or {})

    def settle(verdict: str) -> None:
        fresh = _load_state(session_id)
        marks = dict(fresh.get("reuse_settled") or {})
        marks[key] = verdict
        fresh["reuse_settled"] = marks
        _save_state(session_id, fresh)
        _decision(payload, "reuse_discovery", verdict, key)

    if any(is_relevant_discovery(call, names) for call in calls):
        settle("satisfied")
        return None
    asked = sum(int(n) for k, n in denies.items() if str(k).startswith("reuse:"))
    if int(denies.get(key, 0)) >= REUSE_DENY_LIMIT or asked >= REUSE_SESSION_DENY_LIMIT:
        settle("released")
        return None
    state = _load_state(session_id)
    denies = dict(state.get("denies") or {})
    denies[key] = int(denies.get(key, 0)) + 1
    state["denies"] = denies
    _save_state(session_id, state)
    _decision(payload, "reuse_discovery", "deny", key)
    stem = Path(str(payload["tool_input"]["file_path"])).stem
    stale = any(
        c.get("capability") in ORGANIZATION_READERS and c.get("action") in DISCOVERY_ACTIONS
        for c in calls
    )
    why = (
        "the organization reads this session ran were for other work"
        if stale
        else "no organization-wide reuse discovery has run"
    )
    return (
        "deny",
        f"Reuse first: this is the first new source file in {area or 'this repository'} and {why}. "
        f'Run: {TOPOLOGY_ROUTE} find "{stem}" (and once more with the capability\'s plain '
        "name), then extend what exists or write the file again. One search settles this for "
        "this area for the whole session; if Topology cannot be reached, the attempt settles "
        "it too. If it finds something that could do this and you still write the file, record "
        f"why: {CHOICE_ROUTE} choice --subject {_subject(stem)} --chose build "
        f"--rejected adopt=REASON ({', '.join(REJECTIONS)}).",
    )


def pretool_decision(payload: dict[str, Any]) -> tuple[str, str] | None:
    """``("deny", reason)`` when an applicable obligation is unmet, else ``None``."""
    if is_pe_worker(payload):
        return None
    tool = str(payload.get("tool_name") or "")
    if tool == "AskUserQuestion":
        return _credential_decision(payload)
    if tool == "Write":
        return _reuse_decision(payload)
    return None


def _publication_pending(payload: dict[str, Any]) -> bool:
    """A publication receipt written in this workspace within the last few minutes."""
    receipt = Path(str(payload.get("cwd") or ".")) / PUBLICATION_RECEIPT_REL
    try:
        return time.time() - receipt.stat().st_mtime < PUBLICATION_WINDOW_S
    except OSError:
        return False


def stop_decision(payload: dict[str, Any]) -> dict[str, str] | None:
    """Record the turn's capability calls; compare a plain-text ask or claim with them.

    Blocks once per obligation and at most twice a session. ``stop_hook_active`` is not
    consulted: the host sets it when any Stop hook continued the turn, and the per-key
    record already makes a loop impossible. It does not block on a stop that follows a
    publication (the post-publish handoff hook blocks there, and two blocks on one stop
    have no defined merge): that is recorded as ``deferred``.
    ``L9_CAPABILITY_STOP_ENFORCE=0`` turns blocking off and records ``unchecked``.
    """
    if payload.get("agent_id") or is_pe_worker(payload):
        return None
    session_id = str(payload.get("session_id") or "")
    records = harvest(payload)
    text = closing_text(payload.get("transcript_path"), session_id)
    if not text:
        return None
    names, hosts = inventory()
    unmet: list[tuple[str, str, str]] = []
    for subject in credential_subjects(text, names, hosts, strong=True):
        if not has_vault_evidence(subject, records, hosts):
            unmet.append((f"credential:{subject}", "credential_request", _check_route(subject)))
    for capability in unavailable_claims(text):
        if not has_capability_evidence(capability, records):
            route = (
                f"{BIND_ROUTE} --list, then --check NAME"
                if capability == "vault"
                else f"{TOPOLOGY_ROUTE} status"
            )
            unmet.append((f"unavailable:{capability}", "unavailability_claim", route))
    state = _load_state(session_id)
    reported = list(state.get("reported") or [])
    fresh = [item for item in unmet if item[0] not in reported]
    if not fresh:
        return None
    blocks = int(state.get("blocks", 0))
    verdict = "blocked"
    if os.environ.get(STOP_ENFORCE_ENV) == "0" or blocks >= STOP_BLOCK_LIMIT:
        verdict = "unchecked"
    elif _publication_pending(payload):
        verdict = "deferred"
    enforce = verdict == "blocked"
    for key, obligation, _ in fresh:
        reported.append(key)
        _decision(payload, obligation, verdict, key)
    state["reported"] = reported
    if enforce:
        state["blocks"] = blocks + 1
    _save_state(session_id, state)
    if not enforce:
        return None
    routes = "; ".join(route for _, _, route in fresh)
    return {
        "decision": "block",
        "reason": (
            "Capability check before this goes to the operator: the reply asks for a credential "
            "or says a capability is unavailable, and this session holds no evidence either way. "
            f"Run: {routes}. Then restate what the output shows: use what binds, and report what "
            "does not with the exact line. This is asked once."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record a material choice and what it came to.")
    sub = parser.add_subparsers(dest="command", required=True)
    choice = sub.add_parser("choice", help="what was chosen, and why the others were not")
    choice.add_argument("--subject", required=True, help="a name, not a sentence")
    choice.add_argument("--chose", required=True, choices=OPTIONS)
    choice.add_argument("--provider", default="", help="what was adopted, composed or repaired")
    choice.add_argument("--rejected", action="append", default=[], metavar="OPTION=REASON")
    result = sub.add_parser("result", help="what a recorded choice came to")
    result.add_argument("choice_id")
    result.add_argument("--result", required=True, choices=RESULTS)
    result.add_argument("--by", required=True, help="the test, run, pull request or commit")
    args = parser.parse_args(argv)
    session_id = os.environ.get(SESSION_ENV, "")
    try:
        if args.command == "choice":
            rejected = dict(item.partition("=")[::2] for item in args.rejected)
            record = choice_record(session_id, args.subject, args.chose, rejected, args.provider)
        else:
            record = result_record(session_id, args.choice_id, args.result, args.by)
    except ValueError as exc:
        print(f"not recorded: {exc}", file=sys.stderr)
        return 2
    append_record(record)
    written = any(
        r.get("event") == record["event"] and r.get("choice_id") == record["choice_id"]
        for r in session_records(session_id)
    )
    if not written:
        print("not recorded: the usage log is off or cannot be written", file=sys.stderr)
        return 1
    print(f"recorded {record['event']} {record['choice_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
