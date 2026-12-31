#!/usr/bin/env python3
"""Opt-in, session-bound modes that bind selected L9 projections.

One implementation for every projection mode (CTO mode, architect mode). A mode is
configured by a contract (`governance/<name>-mode/MODE.yaml`) that names the projections
it binds, each through a binding verified by the verifier that binding declares. The
mode modules (`cto_mode.py`, `architect_mode.py`) only name their contract.

State lives in <workspace>/.l9/<name>-mode/session.json, bound to the host session that
requested it. Another session, or one whose id cannot be resolved, sees the mode as OFF.
While requested, every selected projection is checked in admitted mode; the mode is
ACTIVE only when every required projection is ADMITTED_AND_CURRENT, or is behind a newer
release and admitted at the one before (ADR-0065, reported in ``rebind_pending``), and
otherwise BLOCKED with each exact reason and nothing loaded from that projection. A mode
changes what a session reads, never what it may do.

Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE, 2 usage, 4 launch
preflight refused (child-prompt and launch-spec only).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - interpreter without PyYAML
    print(json.dumps({"mode": "BLOCKED", "reason": "INTERPRETER_UNRESOLVED"}))
    sys.exit(3)

REPO = Path(__file__).resolve().parents[2]

#: The local-only exclude pattern for every mode's state file
#: (``.l9/<name>-mode/session.json``). It is the same entry the session list in
#: ``ops/scripts/lib/session_git_excludes.sh`` carries; a test pins the two
#: together so they cannot drift.
STATE_GIT_EXCLUDE = "/.l9/"


def _ensure_state_git_exclude(workspace: Path) -> None:
    """Keep the mode state file out of ``git status`` in ``workspace``.

    The adapter installer writes ``/.l9/`` into ``.git/info/exclude`` when it
    wires a workspace, but a repository a swarm child attaches mid-session with
    ``add_repo`` is cloned after setup and SessionStart have run, so nothing
    wires it and the first mode request left untracked state in the lane
    checkout. The writer of the file closes that gap itself.

    Local only: ``info/exclude`` is never committed, and a tracked
    ``.gitignore`` is never touched (Option A, forbidden by Cursor-Governance
    #281). Best-effort: a workspace that is not a git checkout, or an exclude
    file that cannot be written, leaves the mode request itself unaffected.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", str(workspace), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return
    if proc.returncode != 0 or not proc.stdout.strip():
        return
    common = Path(proc.stdout.strip())
    if not common.is_absolute():
        common = workspace / common
    exclude = common / "info" / "exclude"
    try:
        # Bytes, not text: git does not require info/exclude to be UTF-8, and a
        # decode error here would abort the mode request this helper must never
        # block (Codex review on #1075).
        entry = STATE_GIT_EXCLUDE.encode("utf-8")
        existing = exclude.read_bytes() if exclude.is_file() else b""
        if entry in (line.strip() for line in existing.splitlines()):
            return
        exclude.parent.mkdir(parents=True, exist_ok=True)
        prefix = b"" if not existing or existing.endswith(b"\n") else b"\n"
        with exclude.open("ab") as handle:
            handle.write(prefix + entry + b"\n")
    except OSError:
        return


def _organization_policy(role: str) -> dict[str, Any]:
    """Same .github pin for every mode. A failure here does not change mode admission."""
    try:
        try:
            from org_policy_binding import bind
        except ImportError:
            from ops.autonomy.org_policy_binding import bind
        return bind(role)
    except (OSError, ValueError, ImportError) as exc:
        return {"status": "MISSING", "role": role, "reason": str(exc)}


def _policy_denials(role: str) -> list[dict[str, Any]]:
    """Authority claims this mode must not grant. Mode ON/OFF stays independent."""
    try:
        try:
            from org_policy_binding import AUTHORITY_CLAIMS, govern
        except ImportError:
            from ops.autonomy.org_policy_binding import AUTHORITY_CLAIMS, govern
        return [govern(action, role) for action in AUTHORITY_CLAIMS]
    except (OSError, ValueError, ImportError) as exc:
        return [{"action": "author_organization_policy", "allowed": False, "reason": str(exc)}]


# Host session identity, in order. The first names are the ones hooks document.
# Cursor agent shells set CURSOR_CONVERSATION_ID and not CURSOR_SESSION_ID;
# Claude cloud sets CLAUDE_CODE_REMOTE_SESSION_ID when the local id is absent.
# Those two are how `on` binds without a hand-passed --session-id. An earlier
# name still wins. "default" is not an identity. An unresolvable session never
# activates a mode.
SESSION_ENVS = (
    "CURSOR_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_SESSION_ID",
    "CURSOR_CONVERSATION_ID",
    "CLAUDE_CODE_REMOTE_SESSION_ID",
)
EXIT = {"ACTIVE": 0, "OFF": 0, "BLOCKED": 3, "REJECTED": 1, "STALE": 1}
ADMITTED = "ADMITTED_AND_CURRENT"
#: The bundle's verifier reports it STALE only because a newer Foundation release was admitted,
#: and the same verifier admits it at the release before. It is loaded, and every report names
#: what it is behind (ADR-0065). Never a verifier verdict,
#: and never current for publication, merge, drift or a Strategic Plan admission.
ADMITTED_PRIOR_RELEASE = "ADMITTED_AT_PRIOR_RELEASE"
LOADABLE = frozenset({ADMITTED, ADMITTED_PRIOR_RELEASE})
# The coding-agent execution projection keeps its own binding
# (governance/authority-bindings/coding-agent-execution.yaml) and status reader; a mode binds
# it through those instead of a second binding for the same projection.
CODING_BINDING_SCHEMA = "l9.cursor-governance.coding-projection-binding/v3"
CODING_BOUND = ("CURRENT", "BOUND")

Verify = Callable[[Path, Path | None], dict[str, Any]]


def binding_profile(doc: dict[str, Any]) -> tuple[str | None, str | None]:
    """(profile ref, verifier path) a binding declares, whichever binding shape it is."""
    if doc.get("schema") == CODING_BINDING_SCHEMA:
        return (doc.get("upstream") or {}).get("profile_ref"), (doc.get("verification") or {}).get(
            "status_reader"
        )
    pins = doc.get("input") or {}
    return (pins.get("authority") or {}).get("projection_profile_ref"), pins.get("verifier")


def resolve_verifier(binding: Path, verifier: str) -> Path:
    """Where a binding's declared verifier lives.

    A binding under ``skills/<name>/integrations/`` declares its verifier relative to that
    skill's root (``scripts/...``), the way the skill itself runs it; every other binding
    declares it relative to the repository root.
    """
    try:
        rel = binding.resolve().relative_to(REPO.resolve())
    except ValueError:
        return REPO / verifier
    parts = rel.parts
    if len(parts) >= 4 and parts[0] == "skills" and parts[2] == "integrations":
        return REPO / parts[0] / parts[1] / verifier
    return REPO / verifier


def binding_views(doc: dict[str, Any]) -> list[Path]:
    """The files a session reads once the binding verified."""
    if doc.get("schema") == CODING_BINDING_SCHEMA:
        return sorted((REPO / doc["bundle"]["path"] / "projections").glob("*.projection.json"))
    bundle = doc["input"]["bundle"]
    return [REPO / bundle["path"] / bundle["composed_view"]]


class ContractError(Exception):
    """The mode contract or a binding is malformed: fail closed."""


def _digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def check_operating_protocol(protocol: Any) -> None:
    """Fail closed on a malformed operating protocol, or one that claims authority.

    A mode contract may carry behavioral defaults for the session that activates it. They
    are emitted with the mode status; they must declare that they grant no permission, and
    every invariant must be a non-empty statement.
    """
    if not isinstance(protocol, dict):
        raise ContractError("OPERATING_PROTOCOL_MALFORMED")
    if protocol.get("grants_permission") is not False:
        raise ContractError("OPERATING_PROTOCOL_MUST_GRANT_NO_PERMISSION")
    invariants = protocol.get("invariants")
    if not isinstance(invariants, dict) or not invariants:
        raise ContractError("OPERATING_PROTOCOL_INVARIANTS_EMPTY")
    for name, statement in invariants.items():
        if not isinstance(name, str) or not isinstance(statement, str) or not statement.strip():
            raise ContractError(f"OPERATING_PROTOCOL_INVARIANT_MALFORMED: {name}")
    check_protocol_sections(protocol)
    if "child_system_prompt" in protocol:
        check_child_system_prompt(protocol["child_system_prompt"])
    if "reporting_cto_system_prompt" in protocol:
        check_reporting_cto_system_prompt(protocol["reporting_cto_system_prompt"])
    if "auditor_system_prompt" in protocol:
        check_auditor_system_prompt(protocol["auditor_system_prompt"])


# Every section /lcto tells the CTO to adopt. A protocol is consumed whole, so a missing
# or mistyped section fails closed instead of silently dropping a coordination rule.
PROTOCOL_LIST_SECTIONS = (
    "pre_launch",
    "child_brief_must_include",
    "child_launch_rules",
    "check_in",
    "handoff",
)
PROTOCOL_MAP_SECTIONS = ("roles",)
# Each declared host transport must say how the CTO reaches a child and how the child
# reaches the CTO, and how a child that stopped on a question is continued.
TRANSPORT_KEYS = ("cto_to_swarm", "swarm_to_cto", "continuation")


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_protocol_sections(protocol: dict[str, Any]) -> None:
    for name in PROTOCOL_LIST_SECTIONS:
        items = protocol.get(name)
        if not isinstance(items, list) or not items or not all(map(_nonempty_str, items)):
            raise ContractError(f"OPERATING_PROTOCOL_SECTION_MALFORMED: {name}")
    for name in PROTOCOL_MAP_SECTIONS:
        entries = protocol.get(name)
        if (
            not isinstance(entries, dict)
            or not entries
            or not all(_nonempty_str(k) and _nonempty_str(v) for k, v in entries.items())
        ):
            raise ContractError(f"OPERATING_PROTOCOL_SECTION_MALFORMED: {name}")
    transport = protocol.get("transport")
    if not isinstance(transport, dict) or not transport:
        raise ContractError("OPERATING_PROTOCOL_SECTION_MALFORMED: transport")
    for host, spec in transport.items():
        if not isinstance(spec, dict) or not all(
            _nonempty_str(spec.get(k)) for k in TRANSPORT_KEYS
        ):
            raise ContractError(f"OPERATING_PROTOCOL_TRANSPORT_INCOMPLETE: {host}")


CTO_SESSION_PLACEHOLDER = "{cto_session}"
# A child launch prompt must carry the transcript reporting route and must never name a
# cross-session send tool: a later message cannot override a launch system prompt.
CHILD_PROMPT_REQUIRED = (
    "CTO-STATUS:",
    "CTO-QUESTION:",
    "CTO-BLOCKER:",
    CTO_SESSION_PLACEHOLDER,
    # Every swarm agent is deployed with the coding-agent projections enabled.
    'coding_agent_mode.py" on',
    "ACTIVE",
    # Projections and modes govern the swarm; a skill is never a substitute.
    "Never invoke the l9-coding-agent skill",
    # The publishing agent owns its PR until it is ready to merge, then returns to the
    # pool idle; the CTO owns integration and never remediates (protocol v2, 2026-11-16).
    "CTO-STATUS: ready-to-merge",
    "CTO-STATUS: idle",
    "CTO ASSIGN",
    # One bootstrap path (operator decision 2026-11-20): a child starts from its lane's
    # primary repository exactly as the CTO does; Setup and SessionStart are its whole
    # bootstrap, and it never builds one of its own.
    "there is one bootstrap path and no other",
    "never clone governance or Quantum-L9/.github yourself",
    # A pool outlives its CTO: coordinator transfer is explicit and re-registers the role,
    # and a published PR stays repairable by its owner after the owner takes another lane.
    "CTO TRANSFER <new session id>",
    "You own every PR you published until it merges",
    # The child registers its role so hooks enforce it (ops/autonomy/session_role.py),
    # and publishes with remediation on, explicitly (PUBLISH-REMEDIATE-ON, operator decision
    # "I meant 1 for both", M-DIR-CG-61, M-ANS-CG-63); any other PR_REMEDIATE value is refused
    # by CHILD_PROMPT_REMEDIATE_NOT_ON below.
    'session_role.py" register-child --cto-session {cto_session}',
    "PR_REMEDIATE=1 make pr",
)
CHILD_PROMPT_FORBIDDEN = ("send_message", "SendMessage")
#: A PR_REMEDIATE assignment whose value is not exactly 1 (``=0``, ``=``, ``=true``, ...).
CHILD_PROMPT_REMEDIATE_NOT_ON = re.compile(r"PR_REMEDIATE=(?!1(?!\w))\S*")
# A child-only bootstrap step is a second bootstrap path; the prompt may never carry one.
CHILD_PROMPT_BOOTSTRAP_FORBIDDEN = ("l9-materialize-governance", 'web/setup.sh" ', "DEGRADED")


def check_child_system_prompt(template: Any) -> None:
    if not isinstance(template, str) or not template.strip():
        raise ContractError("CHILD_SYSTEM_PROMPT_MALFORMED")
    missing = [token for token in CHILD_PROMPT_REQUIRED if token not in template]
    if missing:
        raise ContractError(f"CHILD_SYSTEM_PROMPT_INCOMPLETE: {', '.join(missing)}")
    named = [token for token in CHILD_PROMPT_FORBIDDEN if token in template]
    if named:
        raise ContractError(f"CHILD_SYSTEM_PROMPT_NAMES_SEND_TOOL: {', '.join(named)}")
    off = sorted({match.group(0) for match in CHILD_PROMPT_REMEDIATE_NOT_ON.finditer(template)})
    if off:
        raise ContractError(f"CHILD_SYSTEM_PROMPT_REMEDIATE_NOT_ON: {', '.join(off)}")
    second_path = [token for token in CHILD_PROMPT_BOOTSTRAP_FORBIDDEN if token in template]
    if second_path:
        raise ContractError(f"CHILD_SYSTEM_PROMPT_SECOND_BOOTSTRAP: {', '.join(second_path)}")


# The launch prompt of a CTO that reports to a master CTO (operator ruling 2026-11-30).
# It is not a second role: it states the reporting line, registers it, and activates CTO
# mode. It never names a send tool: the protocol the CTO adopts does.
REPORTING_CTO_PROMPT_REQUIRED = (
    "ROLE: CTO reporting to a master CTO",
    "REPORTING (this rule overrides any other reporting instruction you receive)",
    "CTO-STATUS:",
    "CTO-QUESTION:",
    "CTO-BLOCKER:",
    CTO_SESSION_PLACEHOLDER,
    'session_role.py" register-cto --reports-to {cto_session}',
    'cto_mode.py" on',
    "Never address the operator",
    "never a CTO",
    "only on a CTO DIRECTIVE from the master",
    "CTO TRANSFER <new session id>",
    # It may send the master its report line (operator ruling 2026-11-30), never steer it.
    "the host's cross-session send tool",
    "Never steer session {cto_session}",
    # Per-merge proof is CI at the live head (up to date only where the base branch's
    # rules require it; a merge queue's merge-group run is the proof), and a PR is
    # reported the moment it is ready, never batched (operator directive D30, 2026-12-01).
    "the head not behind its base where the base branch's rules require it to be up to date",
    "under a merge queue the queue's merge-group run is the proof",
    "ready-to-merge <pr> <head> at once, never held for a check-in",
    "owed at campaign close and at release admission",
)


def check_reporting_cto_system_prompt(template: Any) -> None:
    if not isinstance(template, str) or not template.strip():
        raise ContractError("REPORTING_CTO_SYSTEM_PROMPT_MALFORMED")
    missing = [token for token in REPORTING_CTO_PROMPT_REQUIRED if token not in template]
    if missing:
        raise ContractError(f"REPORTING_CTO_SYSTEM_PROMPT_INCOMPLETE: {', '.join(missing)}")
    named = [token for token in CHILD_PROMPT_FORBIDDEN if token in template]
    if named:
        raise ContractError(f"REPORTING_CTO_SYSTEM_PROMPT_NAMES_SEND_TOOL: {', '.join(named)}")


def render_reporting_cto_prompt(contract: dict[str, Any], cto_session: str) -> str:
    """The launch prompt of a CTO that reports to the master ``cto_session``."""
    template = (contract.get("operating_protocol") or {}).get("reporting_cto_system_prompt")
    if template is None:
        raise ContractError("REPORTING_CTO_SYSTEM_PROMPT_UNDECLARED")
    if not cto_session.strip():
        raise ContractError("CTO_SESSION_UNRESOLVED")
    return str(template).replace(CTO_SESSION_PLACEHOLDER, cto_session.strip())


#: Printed beside a launched CTO's create_session arguments: where the assignment goes.
REPORTING_CTO_ASSIGNMENT_NOTE = (
    "Append the assignment to the end of create_session.prompt. Never replace or edit the line "
    "already there: the launched CTO's auditor reads it to verify who commissioned that CTO."
)


def reporting_cto_seed(prompt: str, cto_session: str) -> str:
    """The seed prompt of a CTO that reports to ``cto_session``: its registration command.

    The command is read from ``prompt``, the rendered launch prompt, so the contract stays its
    one source. ``session_role.seed_commission_event_reason`` looks for it in the seed message,
    which the launch prompt is not part of. It ends in a blank line; the assignment follows it.
    The tag makes the line host markup to ``session_state.objective_of``, so the session's
    recorded objective is the assignment and not this command.
    """
    session = re.escape(cto_session.strip())
    commands = set(
        re.findall(
            rf'"[^"\n]+" "[^"\n]+/session_role\.py" register-cto --reports-to {session}(?![\w-])',
            prompt,
        )
    )
    if len(commands) != 1:
        raise ContractError("REPORTING_CTO_REGISTRATION_COMMAND_UNRESOLVED")
    return (
        "<role_registration>FIRST ACTION, ROLE REGISTRATION: "
        f"run {commands.pop()}.</role_registration>\n\n"
    )


# The canonical auditor launch prompt (lane A1, conformance-auditor-2026-12-08). The auditor
# registers with session_role.py register-auditor (the marker swarm_role_gate.py and
# swarm_pool_posttool.py recognise), binds /auditor mode and holds every audit until it is
# ACTIVE. It carries no other role's registration and never names a send tool.
AUDITOR_PROMPT_REQUIRED = (
    "ROLE: AUDITOR",
    "REPORTING (this rule overrides any other reporting instruction you receive)",
    "CTO-STATUS:",
    "CTO-QUESTION:",
    "CTO-BLOCKER:",
    CTO_SESSION_PLACEHOLDER,
    "there is one bootstrap path and no other",
    "FIRST ACTION, ROLE REGISTRATION",
    'session_role.py" register-auditor --cto-session {cto_session}',
    'auditor_mode.py" on',
    "Hold every audit until it reports ACTIVE",
    "CTO TRANSFER <new session id>",
    "CTO AUDIT <pr> <head>",
    "never launch a subagent or another session to review for you",
    "byte-identity check",
    "never publish, approve or merge",
)
#: Another role's registration in an auditor prompt would register it as that role.
AUDITOR_PROMPT_WRONG_ROLE = ("register-cto", "register-child")


def check_auditor_system_prompt(template: Any) -> None:
    if not isinstance(template, str) or not template.strip():
        raise ContractError("AUDITOR_SYSTEM_PROMPT_MALFORMED")
    missing = [token for token in AUDITOR_PROMPT_REQUIRED if token not in template]
    if missing:
        raise ContractError(f"AUDITOR_SYSTEM_PROMPT_INCOMPLETE: {', '.join(missing)}")
    named = [token for token in CHILD_PROMPT_FORBIDDEN if token in template]
    if named:
        raise ContractError(f"AUDITOR_SYSTEM_PROMPT_NAMES_SEND_TOOL: {', '.join(named)}")
    second_path = [token for token in CHILD_PROMPT_BOOTSTRAP_FORBIDDEN if token in template]
    if second_path:
        raise ContractError(f"AUDITOR_SYSTEM_PROMPT_SECOND_BOOTSTRAP: {', '.join(second_path)}")
    wrong = [token for token in AUDITOR_PROMPT_WRONG_ROLE if token in template]
    if wrong:
        raise ContractError(f"AUDITOR_SYSTEM_PROMPT_WRONG_ROLE: {', '.join(wrong)}")


def render_auditor_prompt(contract: dict[str, Any], cto_session: str) -> str:
    """The canonical auditor launch system prompt, with the CTO session filled in."""
    template = (contract.get("operating_protocol") or {}).get("auditor_system_prompt")
    if template is None:
        raise ContractError("AUDITOR_SYSTEM_PROMPT_UNDECLARED")
    if not cto_session.strip():
        raise ContractError("CTO_SESSION_UNRESOLVED")
    return str(template).replace(CTO_SESSION_PLACEHOLDER, cto_session.strip())


def render_child_prompt(contract: dict[str, Any], cto_session: str) -> str:
    """The canonical child launch system prompt, with the CTO session filled in."""
    template = (contract.get("operating_protocol") or {}).get("child_system_prompt")
    if template is None:
        raise ContractError("CHILD_SYSTEM_PROMPT_UNDECLARED")
    if not cto_session.strip():
        raise ContractError("CTO_SESSION_UNRESOLVED")
    return str(template).replace(CTO_SESSION_PLACEHOLDER, cto_session.strip())


LAUNCH_SPEC_SCHEMA = "l9.cto-child-launch-spec/v1"
LAUNCH_HOST = "claude-code"
ROLE_CODING_AGENT = "coding-agent"
ROLE_CTO = "cto"
ROLE_AUDITOR = "auditor"
LAUNCH_ROLES = (ROLE_CODING_AGENT, ROLE_CTO, ROLE_AUDITOR)
_CHILD_SESSION_KEYS = ("source", "source_repository", "permission_mode", "effort")
#: The one declared child source (operator ruling 2026-11-20, verified on the EIE and CEG
#: canaries): every child starts with Cursor-Governance as its session source, whatever
#: its lane, because the environment's Setup clones governance from that checkout when
#: it holds no credential. The lane repository is attached with add_repo; a lane
#: repository as session source only works while governance stays publicly clonable.
CHILD_SOURCE_GOVERNANCE = "governance_repository"
GOVERNANCE_REPOSITORY = ("Quantum-L9", "Cursor-Governance")
GITHUB_URL = "https://github.com"


def _repo_coordinate(value: str) -> tuple[str, str]:
    parts = value.strip().split("/")
    if len(parts) != 2 or not all(part.strip() for part in parts):
        raise ContractError(f"LANE_REPO_MALFORMED: {value}")
    return parts[0].strip(), parts[1].strip()


def _is_governance(owner: str, repo: str) -> bool:
    return f"{owner}/{repo}".lower() == "/".join(GOVERNANCE_REPOSITORY).lower()


def _declared_child_session(contract: dict[str, Any]) -> dict[str, Any]:
    transport = ((contract.get("operating_protocol") or {}).get("transport") or {}).get(
        LAUNCH_HOST
    ) or {}
    child = transport.get("child_session")
    if not isinstance(child, dict) or not all(
        _nonempty_str(child.get(key)) for key in _CHILD_SESSION_KEYS
    ):
        raise ContractError("CHILD_SESSION_UNDECLARED")
    if str(child["source"]).strip() != CHILD_SOURCE_GOVERNANCE:
        raise ContractError(f"CHILD_SESSION_SOURCE_UNSUPPORTED: {child['source']}")
    if not _is_governance(*_repo_coordinate(str(child["source_repository"]))):
        raise ContractError(
            f"CHILD_SESSION_SOURCE_UNSUPPORTED: {child['source_repository']} "
            "(the child session source is Cursor-Governance, never a lane repository)"
        )
    return child


def _lane_coordinates(lane_repos: list[str]) -> list[tuple[str, str]]:
    """Distinct lane repositories in order, as given."""
    if not lane_repos:
        raise ContractError("LANE_REPO_REQUIRED")
    lanes: list[tuple[str, str]] = []
    seen: set[str] = set()
    for value in lane_repos:
        owner, repo = _repo_coordinate(value)
        key = f"{owner}/{repo}".lower()
        if key not in seen:
            seen.add(key)
            lanes.append((owner, repo))
    return lanes


def _attachment_list(lanes: list[tuple[str, str]]) -> list[dict[str, str]]:
    """Push attachments for every lane repository except Cursor-Governance.

    Cursor-Governance is the session source, so a lane in it attaches nothing; the
    authority checkout comes from Setup and SessionStart and is never attached.
    """
    return [
        {"owner": owner, "repo": repo, "access": "push"}
        for owner, repo in lanes
        if not _is_governance(owner, repo)
    ]


def _session_tags(cto_session: str, tags: list[str] | None) -> list[str]:
    session_tags = [f"cto:{cto_session.strip()}"]
    for tag in tags or []:
        if _nonempty_str(tag) and tag.strip() not in session_tags:
            session_tags.append(tag.strip())
    return session_tags


def _create_session_args(
    child: dict[str, Any],
    prompt: str,
    cto_session: str,
    *,
    model: str,
    title: str | None,
    tags: list[str] | None,
) -> dict[str, Any]:
    owner, repo = GOVERNANCE_REPOSITORY
    create: dict[str, Any] = {
        "source_url": f"{GITHUB_URL}/{owner}/{repo}",
        "append_system_prompt": prompt,
        "model": model.strip(),
        "effort": str(child["effort"]).strip(),
        "permission_mode": str(child["permission_mode"]).strip(),
        "tags": _session_tags(cto_session, tags),
    }
    if _nonempty_str(title):
        create["title"] = str(title).strip()
    return create


def build_launch_spec(
    contract: dict[str, Any],
    cto_session: str,
    lane_repos: list[str],
    *,
    model: str,
    title: str | None = None,
    tags: list[str] | None = None,
    role: str = ROLE_CODING_AGENT,
) -> dict[str, Any]:
    """The create_session arguments and the add_repo list for one swarm child.

    ``role`` selects the launch prompt: a coding agent (the default), a CTO that
    reports to the master ``cto_session`` and coordinates ``lane_repos``, or the CTO's
    auditor (tagged ``role:auditor``), whose prompt binds /auditor mode before any audit.

    Every value comes from the mode contract or the arguments; nothing is inferred. The
    model is an argument because the contract pins no model identifier. It grants
    nothing: the CTO still makes the call, and the child still attaches.
    """
    child = _declared_child_session(contract)
    if not _nonempty_str(model):
        raise ContractError("CHILD_MODEL_REQUIRED")
    if role not in LAUNCH_ROLES:
        raise ContractError(f"LAUNCH_ROLE_UNSUPPORTED: {role}")
    seed = None
    if role == ROLE_CTO:
        prompt = render_reporting_cto_prompt(contract, cto_session)
        seed = reporting_cto_seed(prompt, cto_session)
        tags = [f"role:{ROLE_CTO}", *(tags or [])]
    elif role == ROLE_AUDITOR:
        prompt = render_auditor_prompt(contract, cto_session)
        tags = [f"role:{ROLE_AUDITOR}", *(tags or [])]
    else:
        prompt = render_child_prompt(contract, cto_session)
    lanes = _lane_coordinates(lane_repos)
    spec = {
        "schema": LAUNCH_SPEC_SCHEMA,
        "grants_permission": False,
        "host": LAUNCH_HOST,
        "role": role,
        "create_session": _create_session_args(
            child, prompt, cto_session, model=model, title=title, tags=tags
        ),
        "add_repo": _attachment_list(lanes),
    }
    if seed is not None:
        spec["create_session"]["prompt"] = seed
        spec["assignment"] = REPORTING_CTO_ASSIGNMENT_NOTE
    return spec


#: A launch is refused while the running session's Setup stub revision differs from the
#: repository stub's: children inherit the environment's Setup field, so a drifted field
#: starts every child on a stub that is not in HEAD (how children started degraded,
#: 2026-11-20). The revision logic is verify_account_env.py's; it is not re-parsed here.
EXIT_PREFLIGHT_REFUSED = 4
PREFLIGHT_STUB_DRIFT = "LAUNCH_PREFLIGHT_STUB_REVISION_DRIFT"
PREFLIGHT_OVERRIDE_LOG = Path(".l9") / "cto-mode" / "launch-preflight-overrides.jsonl"
ACCOUNT_ENV_VERIFIER = REPO / "environment/agents/adapters/claude-code/verify_account_env.py"


def _account_env_verifier() -> Any:
    spec = importlib.util.spec_from_file_location("_l9_verify_account_env", ACCOUNT_ENV_VERIFIER)
    if spec is None or spec.loader is None:
        raise ContractError(f"ACCOUNT_ENV_VERIFIER_UNREADABLE: {ACCOUNT_ENV_VERIFIER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def launch_preflight(
    env: dict[str, str] | None = None, session_env: Path | None = None
) -> dict[str, Any]:
    """Compare this session's recorded Setup stub revision with the repository stub's.

    An unrecorded or unparseable revision is not a match: unknown never passes.
    """
    verifier = _account_env_verifier()
    expected = verifier.stub_revision_expected()
    actual = verifier.stub_revision_actual(env, session_env)
    match = bool(expected) and actual == expected
    return {
        "check": "stub_revision",
        "stub_revision_expected": expected,
        "stub_revision_actual": actual or None,
        "direction": "same" if match else verifier.revision_direction(actual, expected),
        "ok": match,
    }


def _log_preflight_override(
    workspace: Path, command: str, preflight: dict[str, Any], reason: str
) -> dict[str, Any]:
    entry = {
        "schema": "l9.cto-launch-preflight-override/v1",
        "at": _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": command,
        "reason": reason,
        "preflight": dict(preflight),
    }
    print(f"L9 launch preflight OVERRIDDEN: {json.dumps(entry, sort_keys=True)}", file=sys.stderr)
    log = workspace / PREFLIGHT_OVERRIDE_LOG
    log.parent.mkdir(parents=True, exist_ok=True)
    _ensure_state_git_exclude(workspace)
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def resolve_session_id(explicit: str | None = None) -> str | None:
    """The host session this command runs in, or None when it cannot be proven."""
    for candidate in (explicit, *(os.environ.get(name) for name in SESSION_ENVS)):
        if isinstance(candidate, str) and candidate.strip() and candidate.strip() != "default":
            return candidate.strip()
    return None


@contextmanager
def authority_main_checkout(root: Path | None) -> Iterator[Path | None]:
    """Yield a checkout whose HEAD is ``refs/remotes/origin/main``.

    Domain verifiers refuse a checkout whose HEAD is not that pin, so every
    consumer repository goes STALE (``AUTHORITY_REVISION_MISMATCH``) when the
    shared Quantum-L9/.github clone sits on another branch. The operating plane
    already detaches a shared checkout at the pin (``pinned_checkout``) and
    leaves the operator's branch alone. Domain verification uses that same
    snapshot. No ``origin/main`` yields *root* unchanged, and the verifier
    reports that absence itself.
    """
    if root is None:
        yield None
        return
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from tools.authority.verify_coding_projection import Unobserved, pinned_checkout, resolve

    main = resolve(root, "refs/remotes/origin/main")
    if main is None:
        yield root
        return
    try:
        holder = pinned_checkout(root, main)
    except Unobserved:
        yield root
        return
    with holder as checkout:
        yield Path(checkout) / "authority"


def run_verifier(binding: Path, authority_root: Path | None) -> dict[str, Any]:
    """The binding's own verifier, admitted mode. No second verification lives here."""
    doc = yaml.safe_load(binding.read_text(encoding="utf-8"))
    coding = doc.get("schema") == CODING_BINDING_SCHEMA
    _ref, verifier = binding_profile(doc)
    with authority_main_checkout(authority_root) as pinned:
        cmd = [sys.executable, str(resolve_verifier(binding, str(verifier)))]
        if coding:
            # The shared coding-projection classifier: the same verdict SessionStart reports.
            cmd += ["--format", "json"]
        else:
            cmd += ["--binding", str(binding), "--mode", "admitted"]
        if pinned is not None:
            cmd += ["--authority-root", str(pinned)]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = None
    if not isinstance(report, dict) or not isinstance(report.get("status"), str):
        return {
            "status": "BLOCKED",
            "reason": "VERIFIER_OUTPUT_UNREADABLE",
            "exit": proc.returncode,
        }
    return coding_verdict(report) if coding else report


def _bundle_revision(doc: dict[str, Any]) -> str:
    """The authority revision the binding's committed bundle was cut from."""
    path = doc["bundle"] if doc.get("schema") == CODING_BINDING_SCHEMA else doc["input"]["bundle"]
    lock = json.loads((REPO / path["path"] / "bundle.lock.json").read_text(encoding="utf-8"))
    return str(lock["authority"]["revision"])


def loadable_verdict(
    binding: Path, authority_root: Path | None, verify: Verify = run_verifier
) -> dict[str, Any]:
    """*verify*'s verdict, or ``ADMITTED_AT_PRIOR_RELEASE`` for a bundle that is only behind.

    Only a STALE verdict is asked again, by the same *verify*, against the authority as it
    stood before the newest admission (``tools/authority/prior_release.py``). Any other verdict,
    and any STALE one the earlier release does not admit, is returned unchanged.
    """
    verdict = verify(binding, authority_root)
    if verdict.get("status") != "STALE" or authority_root is None:
        return verdict
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from tools.authority.prior_release import judge_at_prior_release  # noqa: PLC0415
    from tools.authority.verify_coding_projection import Unobserved  # noqa: PLC0415

    def judge(checkout: Path) -> tuple[str, dict[str, Any]]:
        earlier = verify(binding, checkout)
        status = earlier.get("status")
        return {ADMITTED: "admitted", "STALE": "stale"}.get(str(status), "refused"), earlier

    try:
        doc = yaml.safe_load(binding.read_text(encoding="utf-8"))
        ref, revision = str(binding_profile(doc)[0]), _bundle_revision(doc)
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError):
        return verdict
    try:
        found = judge_at_prior_release(
            authority_root, profile_ref=ref, bundle_revision=revision, judge=judge
        )
    except Unobserved as exc:
        # Still STALE, but never silently: the reader sees the earlier release was not checked.
        why = f"{verdict.get('reason')}; earlier release not checked: {exc}"
        return {**verdict, "reason": why}
    if found is None:
        return verdict
    prior, earlier = found
    return {
        **earlier,
        "status": ADMITTED_PRIOR_RELEASE,
        "reason": (
            f"admitted at {prior.release}; behind {', '.join(prior.behind)} until this "
            f"bundle is rebuilt ({verdict.get('reason')})"
        ),
        "rebind_pending": prior.as_dict(),
    }


def _verdict_store() -> Any:
    """The cross-run verdict store the CLI evaluates with, or None when it is switched off.

    Imported lazily: ``projection_verdict_reuse`` imports this module.
    """
    scripts = str(REPO / "ops" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import projection_verdict_reuse  # noqa: PLC0415

    directory = projection_verdict_reuse.default_store_dir()
    return None if directory is None else projection_verdict_reuse.PersistentVerdictStore(directory)


def coding_verdict(report: dict[str, Any]) -> dict[str, Any]:
    """Map the coding classifier onto the verifier verdict a mode judges.

    ADMITTED_AND_CURRENT only when the bundle verifies at main (CURRENT, or BOUND against the
    checkout's origin/main) AND its admission decision admits the exact profile digest.
    """
    status, detail = report["status"], report.get("detail")
    admission = (report.get("admission") or {}).get("status")
    if status in CODING_BOUND and admission == ADMITTED:
        return {"status": ADMITTED, "reason": f"{status}: {detail}"}
    if status in CODING_BOUND:
        return {"status": "BLOCKED", "reason": f"ADMISSION_NOT_PROVED: {admission}"}
    return {"status": status, "reason": detail}


def resolve_authority(explicit: Path | None, workspace: Path | None) -> Path | None:
    """The Quantum-L9/.github checkout, resolved like every other projection consumer here.

    One order for all of them (ops/scripts/coding_projection_status.py `_authority`): an
    explicit path, then L9_AUTHORITY_ROOT, then the managed ``~/.l9/authority/.github``
    checkout, then `.github` inside or beside the workspace. Each is accepted only if
    it is a verified authority checkout. None when none is. Callers that verify pass
    the result through ``authority_main_checkout`` so the clone's own branch is not
    the pin.
    """
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from ops.scripts.coding_projection_status import _authority

    root, _rejected = _authority(workspace, explicit)
    return root


@dataclass(frozen=True)
class ProjectionMode:
    """One opt-in projection mode, identified by *name* (`cto`, `architect`)."""

    name: str

    @property
    def contract(self) -> Path:
        return REPO / f"governance/{self.name}-mode/MODE.yaml"

    @property
    def contract_schema(self) -> str:
        return f"l9.cursor-governance.{self.name}-mode/v1"

    @property
    def state_schema(self) -> str:
        return f"l9.{self.name}-mode-session/v1"

    @property
    def state_rel(self) -> Path:
        return Path(f".l9/{self.name}-mode/session.json")

    def state_path(self, workspace: Path) -> Path:
        return workspace / self.state_rel

    def load_contract(self, path: Path | None = None) -> dict[str, Any]:
        path = path or self.contract
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ContractError(f"MODE_CONTRACT_UNREADABLE: {exc}") from exc
        if not isinstance(doc, dict) or doc.get("schema") != self.contract_schema:
            raise ContractError("MODE_CONTRACT_SCHEMA_MISMATCH")
        activation = doc.get("activation") or {}
        if activation.get("default") is not False or activation.get("always_enabled") is not False:
            raise ContractError("MODE_MUST_BE_OPT_IN")
        projections = (doc.get("selection") or {}).get("projections")
        if not isinstance(projections, list) or not projections:
            raise ContractError("SELECTION_EMPTY")
        refs = set()
        for entry in projections:
            if not isinstance(entry, dict) or not all(
                isinstance(entry.get(k), str) and entry[k] for k in ("ref", "binding")
            ):
                raise ContractError("SELECTION_ENTRY_MALFORMED")
            if not isinstance(entry.get("required"), bool):
                raise ContractError(f"SELECTION_REQUIRED_UNDECLARED: {entry['ref']}")
            if entry["ref"] in refs:
                raise ContractError(f"SELECTION_DUPLICATE: {entry['ref']}")
            refs.add(entry["ref"])
            binding = REPO / entry["binding"]
            if not binding.is_file():
                raise ContractError(f"BINDING_ABSENT: {entry['binding']}")
            ref, verifier = binding_profile(
                yaml.safe_load(binding.read_text(encoding="utf-8")) or {}
            )
            if ref != entry["ref"]:
                raise ContractError(f"BINDING_REF_MISMATCH: {entry['binding']}")
            if not isinstance(verifier, str) or not resolve_verifier(binding, verifier).is_file():
                raise ContractError(f"BINDING_VERIFIER_UNDECLARED: {entry['binding']}")
        if "operating_protocol" in doc:
            check_operating_protocol(doc["operating_protocol"])
        return doc

    def evaluate(
        self,
        workspace: Path,
        *,
        authority_root: Path | None = None,
        contract_path: Path | None = None,
        verify: Verify = run_verifier,
        session_id: str | None = None,
        verdict_store: Any = None,
        parallel: bool = False,
    ) -> dict[str, Any]:
        """Mode status for *workspace* in the current session. Reads state; never writes it.

        *verdict_store* (``projection_verdict_reuse.PersistentVerdictStore``) answers a
        binding from a verdict its verifier already produced for byte-identical inputs; the
        CLI passes one, library callers get none and always verify. *parallel* runs the
        independent verifiers concurrently (the CLI sets it); library callers keep the
        serial, contract-ordered calls.
        """
        contract_path = contract_path or self.contract
        report: dict[str, Any] = {
            "schema": f"l9.{self.name}-mode-status/v1",
            "workspace": str(workspace),
            "organization_policy": _organization_policy(self.name),
            "organization_policy_denials": _policy_denials(self.name),
        }
        try:
            contract = self.load_contract(contract_path)
        except ContractError as exc:
            return {**report, "mode": "REJECTED", "reason": str(exc)}
        state_file = self.state_path(workspace)
        if not state_file.is_file():
            return {**report, "mode": "OFF", "reason": "NOT_REQUESTED_IN_THIS_WORKSPACE"}
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {**report, "mode": "REJECTED", "reason": "STATE_UNREADABLE"}
        if not isinstance(state, dict) or state.get("schema") != self.state_schema:
            return {**report, "mode": "REJECTED", "reason": "STATE_SCHEMA_MISMATCH"}
        current = resolve_session_id(session_id)
        if current is None:
            return {**report, "mode": "OFF", "reason": "SESSION_UNRESOLVED"}
        if state.get("session_id") != current:
            # A request belongs to the session that made it; it never carries over.
            return {**report, "mode": "OFF", "reason": "REQUESTED_IN_ANOTHER_SESSION"}
        if state.get("contract_digest") != _digest(contract_path):
            # The selection changed since the operator asked; ask again rather than widen.
            return {**report, "mode": "STALE", "reason": "MODE_CONTRACT_CHANGED_SINCE_REQUEST"}
        root = resolve_authority(authority_root, workspace)
        if verdict_store is not None:
            verify = verdict_store.wrap(verify)
        entries = contract["selection"]["projections"]
        # Each binding's verifier is independent and read-only against its own pinned
        # checkout, so the CLI runs them concurrently; results are consumed in contract
        # order either way, so the report is identical to a serial run.
        if parallel and len(entries) > 1:
            with ThreadPoolExecutor(max_workers=len(entries)) as pool:
                results = list(
                    pool.map(
                        lambda entry: loadable_verdict(REPO / entry["binding"], root, verify),
                        entries,
                    )
                )
        else:
            results = [loadable_verdict(REPO / entry["binding"], root, verify) for entry in entries]
        projections, blockers, load = [], [], []
        for entry, result in zip(entries, results, strict=True):
            status = result.get("status")
            record = {
                "ref": entry["ref"],
                "required": entry["required"],
                "status": status,
                "reason": result.get("reason"),
            }
            pending = result.get("rebind_pending")
            if pending:
                record["rebind_pending"] = pending
            projections.append(record)
            if status in LOADABLE:
                binding = yaml.safe_load((REPO / entry["binding"]).read_text("utf-8"))
                views = [str(path) for path in binding_views(binding)]
                if not views:
                    # An admitted binding with nothing to read is not loadable. Fail closed
                    # rather than index an empty list.
                    record["status"] = "BLOCKED"
                    record["reason"] = "BINDING_DECLARES_NO_VIEW"
                    if entry["required"]:
                        blockers.append(record)
                    continue
                item: dict[str, Any] = {
                    "ref": entry["ref"],
                    "views": views,
                    "provenance": result.get("architecture_intelligence"),
                }
                if pending:
                    item["rebind_pending"] = pending
                if binding.get("schema") != CODING_BINDING_SCHEMA:
                    item["composed_view"] = views[0]
                load.append(item)
            elif entry["required"]:
                blockers.append(record)
        mode = "ACTIVE" if not blockers else "BLOCKED"
        result_report = {
            **report,
            "mode": mode,
            "requested_at": state.get("requested_at"),
            "selection_status": contract["selection"].get("status"),
            "projections": projections,
            "blockers": blockers,
            "load": load if mode == "ACTIVE" else [],
        }
        behind = [item for item in projections if item.get("rebind_pending")]
        if behind:
            # The mode works; the operator and the next reader still see what it is behind.
            result_report["rebind_pending"] = [
                {"ref": item["ref"], **item["rebind_pending"]} for item in behind
            ]
        if "operating_protocol" in contract:
            # Behavior, not projection semantics: it applies whether or not every
            # projection is admitted, because the persona still runs when BLOCKED.
            result_report["operating_protocol"] = contract["operating_protocol"]
        if "execution_lifecycle" in contract:
            # Where execution happens once the mode is ACTIVE. Reported in every state so
            # ACTIVE is never read as proof that a change followed an execution contract.
            result_report["execution_lifecycle"] = contract["execution_lifecycle"]
        return result_report

    def request(
        self,
        workspace: Path,
        contract_path: Path | None = None,
        session_id: str | None = None,
    ) -> Path:
        contract_path = contract_path or self.contract
        self.load_contract(contract_path)
        current = resolve_session_id(session_id)
        if current is None:
            raise ContractError(
                "SESSION_UNRESOLVED: pass --session-id or run inside a host session"
            )
        path = self.state_path(workspace)
        path.parent.mkdir(parents=True, exist_ok=True)
        state = {
            "schema": self.state_schema,
            "requested_at": _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "session_id": current,
            "contract": str(contract_path),
            "contract_digest": _digest(contract_path),
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(path)
        _ensure_state_git_exclude(workspace)
        return path

    def record_outcome(
        self, workspace: Path, report: dict[str, Any], session_id: str | None = None
    ) -> None:
        """Stamp the last evaluated mode on this session's own request.

        Gates read it cheaply (``last_mode`` + ``last_contract_digest``) instead of re-running
        the verifiers on every tool call; the stamp is only written onto a request made by
        the same session, so it never vouches for another session. Best-effort.
        """
        path = self.state_path(workspace)
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        current = resolve_session_id(session_id)
        if not isinstance(state, dict) or state.get("session_id") != current:
            return
        state["last_mode"] = report.get("mode")
        state["last_evaluated_at"] = _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        state["last_contract_digest"] = state.get("contract_digest")
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            tmp.replace(path)
        except OSError:
            return

    def release(self, workspace: Path) -> bool:
        path = self.state_path(workspace)
        if path.is_file():
            path.unlink()
            return True
        return False

    def _parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            description=f"{self.name} mode: opt-in, session-bound projection binding"
        )
        commands = ["on", "off", "status", "child-prompt"]
        # Launching swarm children is the CTO's alone; other modes keep their commands.
        if self.name == "cto":
            commands.append("launch-spec")
        parser.add_argument("command", choices=commands)
        parser.add_argument(
            "--cto-session",
            help=(
                "child-prompt: the CTO session id (default: this host session's "
                "cross-session id, session_<suffix>, else its local id)"
            ),
        )
        if self.name == "cto":
            parser.add_argument(
                "--lane-repo",
                action="append",
                default=[],
                help="launch-spec: owner/name of a lane repository the child attaches (push)",
            )
            parser.add_argument(
                "--model", help="launch-spec: the child's model (create_session model)"
            )
            parser.add_argument("--title", help="launch-spec: the child session title")
            parser.add_argument(
                "--role",
                choices=LAUNCH_ROLES,
                default=ROLE_CODING_AGENT,
                help=(
                    "launch-spec: coding-agent (default), cto, a repository-scoped "
                    "CTO that reports to this session as its master, or auditor, this "
                    "session's auditor (needs a Brief-Kind: auditor brief)"
                ),
            )
            parser.add_argument(
                "--tag", action="append", default=[], help="launch-spec: an extra session tag"
            )
        parser.add_argument(
            "--allow-stub-drift",
            metavar="REASON",
            help=(
                "child-prompt/launch-spec: operator override of the Setup stub revision "
                "preflight; the reason is required and every use is logged"
            ),
        )
        parser.add_argument("--workspace", type=Path, default=Path.cwd())
        parser.add_argument(
            "--authority-root",
            type=Path,
            help=(
                "Quantum-L9/.github checkout (default: $L9_AUTHORITY_ROOT, "
                "then ~/.l9/authority/.github, then .github in or beside the workspace). "
                "Verification reads origin/main; the checkout's branch is not the pin."
            ),
        )
        parser.add_argument(
            "--session-id", help=f"host session id (default: first of {', '.join(SESSION_ENVS)})"
        )
        return parser

    def _preflight(
        self, command: str, args: argparse.Namespace
    ) -> tuple[int | None, dict[str, Any]]:
        """Refuse a launch on stub revision drift unless the operator overrides it."""
        try:
            preflight = launch_preflight()
        except (ContractError, OSError) as exc:
            preflight = {"check": "stub_revision", "ok": False, "error": str(exc)}
        if preflight["ok"]:
            return None, preflight
        override = (args.allow_stub_drift or "").strip()
        if override:
            preflight["override"] = _log_preflight_override(
                args.workspace.resolve(), command, preflight, override
            )
            return None, preflight
        print(
            json.dumps(
                {"mode": "REFUSED", "reason": PREFLIGHT_STUB_DRIFT, "preflight": preflight},
                sort_keys=True,
            )
        )
        return EXIT_PREFLIGHT_REFUSED, preflight

    def _print_child_prompt(self, args: argparse.Namespace) -> int:
        """Plain text on stdout: the child's launch system prompt, verbatim."""
        refused, _ = self._preflight("child-prompt", args)
        if refused is not None:
            return refused
        try:
            # Default to the id cross-session tools address (session_<suffix>), not the
            # local host id: children must recognize the CTO's messages by it.
            from session_role import remote_session_id  # noqa: PLC0415

            session = (
                args.cto_session or remote_session_id() or resolve_session_id(args.session_id)
            ) or ""
            print(render_child_prompt(self.load_contract(), session))
        except ContractError as exc:
            print(json.dumps({"mode": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return EXIT["REJECTED"]
        return 0

    def _print_launch_spec(self, parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
        """JSON on stdout: the create_session arguments and the child's add_repo list."""
        if not args.cto_session or not args.cto_session.strip():
            parser.error("launch-spec requires --cto-session")
        if not args.lane_repo:
            parser.error("launch-spec requires at least one --lane-repo")
        if not args.model or not args.model.strip():
            parser.error("launch-spec requires --model")
        refused, preflight = self._preflight("launch-spec", args)
        if refused is not None:
            return refused
        try:
            spec = build_launch_spec(
                self.load_contract(),
                args.cto_session,
                args.lane_repo,
                model=args.model,
                title=args.title,
                tags=args.tag,
                role=args.role,
            )
            spec["preflight"] = preflight
        except ContractError as exc:
            print(json.dumps({"mode": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return EXIT["REJECTED"]
        print(json.dumps(spec, indent=2, sort_keys=True))
        return 0

    def _request_on(self, workspace: Path, args: argparse.Namespace) -> int | None:
        try:
            self.request(workspace, session_id=args.session_id)
        except ContractError as exc:
            print(json.dumps({"mode": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return EXIT["REJECTED"]
        return None

    def cite_operator_view(self, receipt: Path) -> str:
        """Opt-in citation. Mode evaluation does not call this."""
        from ops.autonomy.operator_alignment import opt_in_operator_view

        return opt_in_operator_view(receipt)

    def main(self, argv: list[str] | None = None) -> int:
        parser = self._parser()
        args = parser.parse_args(argv)
        workspace = args.workspace.resolve()
        if args.command == "child-prompt":
            return self._print_child_prompt(args)
        if args.command == "launch-spec":
            return self._print_launch_spec(parser, args)
        if args.command == "off":
            removed = self.release(workspace)
            print(json.dumps({"mode": "OFF", "state_removed": removed}, sort_keys=True))
            return 0
        if args.command == "on":
            rejected = self._request_on(workspace, args)
            if rejected is not None:
                return rejected
        store = _verdict_store()
        report = self.evaluate(
            workspace,
            authority_root=args.authority_root,
            session_id=args.session_id,
            verdict_store=store,
            parallel=True,
        )
        if store is not None and store.events:
            print(json.dumps({"verdict_reuse": store.tally()}, sort_keys=True), file=sys.stderr)
        if args.command in ("on", "status"):
            self.record_outcome(workspace, report, session_id=args.session_id)
        print(json.dumps(report, indent=2, sort_keys=True))
        return EXIT[report["mode"]]
