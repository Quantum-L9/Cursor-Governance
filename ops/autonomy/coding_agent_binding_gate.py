#!/usr/bin/env python3
"""Coding-agent canonical-binding gate (PreToolUse, file mutations).

The ``l9-coding-agent`` skill requires a verified canonical invariant binding
before its first mutation and lets only an explicit user instruction, recorded
verbatim, carry a run past an Unknown (``integrations/L9_RUNTIME_BINDING.yaml``
``unknown_handling``). This gate makes that law mechanical for the file tools
while a coding-agent run is active, so the governance binding can say
``blocks_mutation: true`` truthfully.

The gate trusts no label it can be handed. Every file under the run directory
is agent-writable, so a record that merely *says* ``BOUND`` releases nothing:
the gate re-runs the pack verifier against the record, the committed bundle and
the pinned authority checkout, and allows only on a live ``CURRENT`` verdict.
A reauthorization is likewise not a field in a writable file: it is the
operator-controlled hook environment, which an agent cannot set for the hook
process mid-session.

State contract (written by the skill at intake, removed at convergence):

``<workspace>/.l9/coding-agent/run.json``  ``l9.coding-agent-run/v1``
    {"schema", "started_at", "binding_record": "binding.json",
     "authority_root": "<exact Quantum-L9/.github checkout the binding used>"}
``<workspace>/.l9/coding-agent/binding.json``
    the record ``skills/l9-coding-agent/scripts/verify_canonical_binding.py``
    printed in ``--bundle`` mode (it names the bundle and the pinned revision).

Decision:

* no ``run.json`` above the mutated path: no coding-agent run is active; allow.
* a write inside ``.l9/coding-agent/`` while a run is active: deny (the record
  is the verifier's output and the run state is closed by deleting it, both
  outside the file tools).
* ``L9_CODING_BINDING_REAUTHORIZED=<the user's verbatim instruction>`` in the
  hook environment: allow; the receipt must carry that text.
* the verifier, re-run on the record, the bundle and the pinned authority
  checkout, returns ``CURRENT``: allow.
* anything else, including a malformed event, run or record, an absent
  authority checkout, or a verifier that cannot run: deny, naming the fix.

/lcto swarm children (``ops/autonomy/session_role.py``): the CTO operating protocol
requires a child to turn coding-agent mode ACTIVE before any code change
(``governance/cto-mode/MODE.yaml`` child prompt). For a registered child the file tools
are additionally denied unless the nearest ``.l9/coding-agent-mode/session.json`` above
the mutated path was requested by this same session, carries ``last_mode: ACTIVE``, and
was evaluated against the current ``governance/coding-agent-mode/MODE.yaml`` digest; and
a child may not write that state through a file tool. This is a guard rail against a
child forgetting the mode, not a proof against a child that forges its own state: the
role is self-declared and only ever narrows (L9-MONOTONIC-001). Solo sessions are
unaffected.

Role gates (G13, amendment 2026-12-02):

* Auditor-authored test files. A test path that an ``L9-Session-Role: auditor`` commit
  touched, or whose first lines carry ``l9-auditor-authored``
  (``session_role.auditor_authored``), is written only by a session registered as
  ``auditor``. Every other session (builder, CTO, solo, or a role that cannot be read) is
  refused ``Write``/``Edit``/``MultiEdit``/``NotebookEdit`` and any ``Bash`` segment that
  names the path and is not a read, unless the write is a byte-identical apply of the
  newest auditor commit's bytes. A path whose authorship git cannot answer is refused.
  The Bash check reads the command text only; a write that names the file indirectly is
  not seen, and the CTO's byte-identity proof at audit remains the backstop.
* An ``auditor`` writes only test paths (``tests/**``, ``**/tests/**``, ``**/test_*.py``).
* A registered ``cto`` writes only ``.l9/**`` (never ``.l9/cto-mode/campaign.json``), its own
  end-session briefs, and the paths its registered master granted it in the committed
  ``docs/campaigns/<campaign>/cto-grants.json`` at ``origin/main``.

Operator breakglass (human/ops only, a reason, never a bare flag):
``L9_CODING_BINDING_AUTHORIZED=<reason>``.
"""

from __future__ import annotations

import fnmatch
import glob
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GOV_ROOT = Path(__file__).resolve().parents[2]
VERIFIER = GOV_ROOT / "skills" / "l9-coding-agent" / "scripts" / "verify_canonical_binding.py"
RUN_DIR = Path(".l9") / "coding-agent"
RUN_FILE = "run.json"
RECORD_FILE = "binding.json"
RUN_SCHEMA = "l9.coding-agent-run/v1"
VERIFIER_PREFIX = "l9-coding-agent/"
BOUND_STATUSES = frozenset({"BOUND", "CURRENT"})
MUTATING_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
BREAKGLASS_ENV = "L9_CODING_BINDING_AUTHORIZED"
REAUTHORIZED_ENV = "L9_CODING_BINDING_REAUTHORIZED"
BARE_FLAGS = frozenset({"1", "true", "yes", "y", "on"})
VERIFIER_TIMEOUT_S = 120
SKILL_LAW = (
    "skills/l9-coding-agent: a verified canonical invariant binding precedes mutation "
    "(RUNBOOK step 4; L9_RUNTIME_BINDING unknown_handling)"
)
REBIND_HINT = (
    "Re-bind: run scripts/verify_canonical_binding.py --bundle <bundle> --authority-root "
    "<.github checkout> --expect-revision <pin>, save its output unchanged as {record}, and "
    "name that checkout as authority_root in {run}. Only the operator may carry the run past an "
    f"Unknown, with {REAUTHORIZED_ENV}=<the user's instruction verbatim> in the hook environment."
)

MODE_STATE_DIR = Path(".l9") / "coding-agent-mode"
MODE_STATE_FILE = "session.json"
MODE_STATE_SCHEMA = "l9.coding-agent-mode-session/v1"
MODE_CONTRACT = GOV_ROOT / "governance" / "coding-agent-mode" / "MODE.yaml"
CHILD_LAW = (
    "governance/cto-mode/MODE.yaml child prompt: a /lcto swarm child turns coding-agent "
    "mode ACTIVE before any code change"
)
CHILD_HINT = (
    'Run "$HOME/.cursor-governance/.venv/bin/python" '
    '"$HOME/.cursor-governance/ops/autonomy/coding_agent_mode.py" on in the repository you '
    "are changing, and confirm it reports ACTIVE, then retry. If it reports BLOCKED, report "
    "that as a CTO-BLOCKER: line instead of editing."
)

Reverify = Callable[..., dict[str, Any]]

ROLE_LAW = (
    "G13 role gates (docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/"
    "G13_ROLE_GATES_AUDITOR_POOL_HOLD.md; governance/cto-mode/MODE.yaml "
    "invariants.one_pr_per_lane)"
)
#: Bash programs that only read the files they name.
_READ_PROGRAMS = frozenset(
    {
        "cat",
        "head",
        "tail",
        "less",
        "wc",
        "grep",
        "rg",
        "diff",
        "cmp",
        "sha256sum",
        "ls",
        "stat",
        "pytest",
        "file",
        "md5sum",
    }
)
_GIT_READS = frozenset(
    {"diff", "log", "show", "status", "blame", "ls-files", "cat-file", "rev-parse"}
)
#: git subcommands that change refs or objects but never a working-tree file. They name
#: remotes and refs, not paths, so they are judged like reads. ``merge``, ``pull``,
#: ``checkout``, ``switch``, ``reset``, ``restore``, ``rebase``, ``stash``, ``am``, ``apply``
#: and ``cherry-pick`` can rewrite tracked files and stay write segments (lane spec
#: BINDING-GATE-CD, decision D1).
_GIT_NO_WORKTREE_WRITE = frozenset({"fetch", "ls-remote", "merge-base", "rev-list"})
#: Shell builtins that change the directory and write nothing.
_NAVIGATION = frozenset({"cd", "pushd", "popd"})
#: Wall-clock budget for the whole Bash auditor decision, well under the hook's 12 s
#: timeout so the gate decides (and fails closed) itself instead of the host timing it out.
BASH_DECISION_BUDGET_S = 4.0


@dataclass(frozen=True)
class Decision:
    allow: bool
    reason: str
    run: str | None = None


def mutated_path(tool_name: str, tool_input: Any) -> Path | None:
    if not isinstance(tool_input, dict):
        return None
    for key in ("file_path", "notebook_path", "path"):
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return Path(value)
    return None


def locate_run(start: Path) -> Path | None:
    """The nearest ``.l9/coding-agent/run.json`` at or above *start*."""
    current = start.resolve()
    seen: set[Path] = set()
    while current not in seen:
        seen.add(current)
        candidate = current / RUN_DIR / RUN_FILE
        if candidate.is_file():
            return candidate
        if current.parent == current:
            break
        current = current.parent
    return None


def _load(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _meaningful(value: str | None) -> str:
    """A reason or an instruction; a bare yes-flag is neither."""
    text = str(value or "").strip()
    return "" if text.lower() in BARE_FLAGS else text


def reverify(
    *,
    record_path: Path,
    bundle: Path,
    authority_root: Path,
    revision: str,
    verifier: Path = VERIFIER,
) -> dict[str, Any]:
    """Re-run the pack verifier on the prior record; its verdict is the decision.

    The verifier reads law bytes from the pinned commit's objects with recomputed
    hashes, checks the committed bundle bytes and receipts against them, and
    compares the prior record's digests. A fabricated record, a changed bundle,
    or a moved authority cannot come back ``CURRENT``.
    """
    if not verifier.is_file():
        return {"status": "BLOCKED", "reason": "VERIFIER_UNRESOLVED", "verifier": str(verifier)}
    argv = [
        sys.executable,
        str(verifier),
        "--authority-root",
        str(authority_root),
        "--bundle",
        str(bundle),
        "--expect-revision",
        revision,
        "--prior-binding",
        str(record_path),
    ]
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=VERIFIER_TIMEOUT_S,
            check=False,
            env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "BLOCKED", "reason": "VERIFIER_DID_NOT_RUN", "error": repr(exc)}
    try:
        verdict = json.loads(proc.stdout or "")
    except ValueError:
        return {
            "status": "BLOCKED",
            "reason": "VERIFIER_OUTPUT_UNRESOLVED",
            "exit": proc.returncode,
            "stderr": (proc.stderr or "")[-400:],
        }
    if not isinstance(verdict, dict):
        return {
            "status": "BLOCKED",
            "reason": "VERIFIER_OUTPUT_UNRESOLVED",
            "exit": proc.returncode,
        }
    return verdict


def _session_role() -> Any:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import session_role

    return session_role


def locate_mode_state(start: Path) -> Path | None:
    for parent in (start, *start.parents):
        candidate = parent / MODE_STATE_DIR / MODE_STATE_FILE
        if candidate.is_file():
            return candidate
    return None


def child_mode_decision(anchor: Path, target: Path | None, session_id: str | None) -> Decision:
    """The coding-agent-mode precondition for a registered swarm child's file mutation."""
    start = anchor.parent if target is not None else anchor
    if target is not None:
        resolved = anchor.resolve()
        for parent in resolved.parents:
            if (
                parent.name == MODE_STATE_DIR.name
                and parent.parent.name == MODE_STATE_DIR.parent.name
            ):
                return Decision(
                    False,
                    f"{resolved} is coding-agent mode state; a swarm child changes it only "
                    f"through coding_agent_mode.py, never a file tool. {CHILD_LAW}.",
                )
    state_path = locate_mode_state(start)
    if state_path is None:
        return Decision(
            False,
            f"this session is a registered /lcto swarm child and coding-agent mode is not on "
            f"above {start}. {CHILD_LAW}. {CHILD_HINT}",
        )
    try:
        state = _load(state_path)
    except (OSError, ValueError) as exc:
        return Decision(False, f"{state_path} is unreadable ({exc}). {CHILD_HINT}")
    if not isinstance(state, dict) or state.get("schema") != MODE_STATE_SCHEMA:
        return Decision(False, f"{state_path} is not {MODE_STATE_SCHEMA}. {CHILD_HINT}")
    if not session_id or state.get("session_id") != session_id:
        return Decision(
            False,
            f"coding-agent mode at {state_path} was requested by another session; a request "
            f"never carries over. {CHILD_HINT}",
        )
    try:
        digest = "sha256:" + hashlib.sha256(MODE_CONTRACT.read_bytes()).hexdigest()
    except OSError as exc:
        return Decision(
            False, f"the coding-agent mode contract is unreadable ({exc}); mode is Unknown."
        )
    if state.get("last_contract_digest") != digest or state.get("contract_digest") != digest:
        return Decision(
            False,
            f"coding-agent mode at {state_path} was evaluated against an older contract. "
            f"{CHILD_HINT}",
        )
    if state.get("last_mode") != "ACTIVE":
        return Decision(
            False,
            f"coding-agent mode at {state_path} is {state.get('last_mode') or 'not evaluated'}, "
            f"not ACTIVE. {CHILD_LAW}. {CHILD_HINT}",
        )
    return Decision(True, f"swarm child: coding-agent mode ACTIVE ({state_path})")


def _apply_edit(current: str, edit: dict[str, Any]) -> str | None:
    old = edit.get("old_string")
    new = edit.get("new_string")
    if not isinstance(old, str) or not isinstance(new, str) or old not in current:
        return None
    return current.replace(old, new) if edit.get("replace_all") else current.replace(old, new, 1)


def _resulting_bytes(tool_name: str, tool_input: Any, path: Path) -> bytes | None:
    """What the file would hold after this call, or None when it cannot be computed."""
    if not isinstance(tool_input, dict):
        return None
    if tool_name == "Write":
        content = tool_input.get("content")
        return content.encode("utf-8") if isinstance(content, str) else None
    if tool_name not in {"Edit", "MultiEdit"}:
        return None
    try:
        text: str | None = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    edits = tool_input.get("edits") if tool_name == "MultiEdit" else [tool_input]
    if not isinstance(edits, list):
        return None
    for edit in edits:
        if text is None or not isinstance(edit, dict):
            return None
        text = _apply_edit(text, edit)
    return text.encode("utf-8") if text is not None else None


def auditor_file_decision(
    tool_name: str, tool_input: Any, path: Path, role: str | None, roles: Any
) -> Decision | None:
    """Refuse a non-auditor's write to an auditor-authored test file (None = no ruling)."""
    if role == roles.ROLE_AUDITOR:
        return None
    try:
        protected = roles.auditor_authored(path)
    except roles.AuthorshipUnknown as exc:
        return Decision(
            False,
            f"cannot tell whether {path} is auditor-authored ({exc}); a non-auditor write to a "
            f"test path whose authorship is Unknown is refused. {ROLE_LAW}.",
        )
    if not protected:
        return None
    try:
        expected = roles.auditor_bytes(path)
    except roles.AuthorshipUnknown:
        expected = None
    result = _resulting_bytes(tool_name, tool_input, path)
    if expected is not None and result is not None and result == expected:
        return Decision(True, f"byte-identical apply of the auditor's {path}")
    who = role or "an unregistered session"
    return Decision(
        False,
        f"{path} is auditor-authored ({roles.AUDITOR_TRAILER} commit or "
        f"{roles.AUDITOR_MARKER} marker); {who} may not change it. A builder never edits, "
        f"moves or deletes the auditor's tests: fix the code until they pass, or raise a "
        f"CTO-QUESTION if a test is wrong. Only a byte-identical apply of the newest auditor "
        f"commit is allowed. {ROLE_LAW}.",
    )


#: The CTO's local campaign record. It names the campaign whose committed grant file applies,
#: so a CTO never writes it by hand (CTO-PATHS-GRANT audit F1, kept as defence in depth);
#: ``cto_campaign.py`` writes it from its own process, which no file-tool or Bash hook sees.
CTO_GRANT_FILE = ".l9/cto-mode/campaign.json"


def _is_grant_file(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    return rel == CTO_GRANT_FILE or rel.endswith("/" + CTO_GRANT_FILE)


#: A path-shaped run of text ending in ``campaign.json`` (a word, a redirect target, or a path
#: inside an interpreter's program text).
_CAMPAIGN_REF = re.compile(r"[^\s'\"()=,;<>|&]*campaign\.json")


def _resolves_to_grant_file(token: str, cwds: list[Path]) -> bool:
    """True when a ``campaign.json`` reference, taken from any known cwd, is the grant file."""
    for ref in _CAMPAIGN_REF.findall(token):
        ref = os.path.expanduser(ref)
        for here in cwds:
            resolved = Path(os.path.normpath(ref if Path(ref).is_absolute() else here / ref))
            if _is_grant_file(resolved.as_posix()):
                return True
    return False


def cto_grant_file_bash_decision(
    command: str, cwd: Path, role: str | None, roles: Any
) -> Decision | None:
    """A CTO's Bash write to the grant file is refused (None = no ruling).

    Every ``campaign.json`` reference is resolved against each directory the command can be
    in (the hook's cwd, a leading ``cd <dir> &&``, and every ``cd``/``pushd`` before the
    segment), so ``cd .l9/cto-mode && echo x > campaign.json`` is caught. A segment that
    redirects into the grant file, or names it in anything but a pure reader (``cat``,
    ``grep``, ``git show``...) or ``cto_campaign.py``, is a write (fail closed): an
    interpreter program, ``cp``, ``tee``, ``sed -i`` and the like are all refused.
    """
    if role != roles.ROLE_CTO or "campaign.json" not in command:
        return None
    denial = Decision(
        False,
        f"a CTO never writes {CTO_GRANT_FILE} itself; cto_campaign.py does. Path grants come "
        f"only from the master's committed {CTO_GRANTS_FILE.format(campaign='<campaign>')} at "
        f"{GRANTS_REF}. Read the record with cto_campaign.py pool show or cat. {ROLE_LAW}.",
    )
    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return denial
    variables = _command_variables(judged, cwd)
    leading = _leading_cd(command)
    cwds: list[Path] = [cwd] + ([leading] if leading is not None else [])
    for segment, stdin in judged:
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            if _resolves_to_grant_file(segment, cwds):
                return denial
            continue
        named = _resolves_to_grant_file(segment, cwds) or bool(
            stdin and _resolves_to_grant_file(stdin, cwds)
        )
        if named:
            if any(_resolves_to_grant_file(t, cwds) for t in _redirect_targets(segment)):
                return denial
            command_words = _command_words(list(words))
            if not any(Path(w).name == "cto_campaign.py" for w in command_words[:3]) and not (
                stdin is None and _segment_reads(words)
            ):
                return denial
        for target in _cd_targets(words, cwds, variables):
            if target not in cwds:
                cwds.append(target)
    return None


#: Path grants a master CTO gives its lane CTOs, authored by the master by pull request
#: (governance/cto-mode/schemas/cto-grants.schema.json). Read ONLY as committed at the fetched
#: GRANTS_REF, never from a working tree or an environment variable (CTO-PATHS-GRANT).
CTO_GRANTS_FILE = "docs/campaigns/{campaign}/cto-grants.json"
CTO_GRANTS_SCHEMA = "l9.cto-grants/v1"
GRANTS_REF = "origin/main"
#: Wall-clock budget for reading the committed grant file (one bounded ``git show``).
GRANT_READ_BUDGET_S = 3.0
_CAMPAIGN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
#: The exact shape of one grant (cto-grants.schema.json ``$defs.grant``).
_GRANT_KEYS = frozenset({"grantor", "grantee", "paths", "granted_at"})


def _valid_grant(entry: Any) -> bool:
    """Schema shape of one grant: the four keys, non-empty strings, a non-empty path list."""
    if not isinstance(entry, dict) or set(entry) != _GRANT_KEYS:
        return False
    if not all(isinstance(entry[k], str) and entry[k].strip() for k in _GRANT_KEYS - {"paths"}):
        return False
    paths = entry["paths"]
    return (
        isinstance(paths, list)
        and bool(paths)
        and all(isinstance(p, str) and p.strip() for p in paths)
        and len(set(paths)) == len(paths)
    )


def _campaign_id(workspace: Path) -> str | None:
    """The campaign id the CTO's local record names, or None when it cannot be resolved."""
    try:
        data = json.loads((workspace / CTO_GRANT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    campaign = data.get("campaign") if isinstance(data, dict) else None
    if not isinstance(campaign, str) or ".." in campaign or not _CAMPAIGN_ID.match(campaign):
        return None
    return campaign


def committed_grants(
    workspace: Path,
    roles: Any,
    *,
    budget_s: float = GRANT_READ_BUDGET_S,
    clock: Callable[[], float] = time.monotonic,
) -> list[dict[str, Any]]:
    """The grants in the campaign's grant file as committed at GRANTS_REF; [] fails closed.

    An unresolved campaign, an unreadable or absent GRANTS_REF, a missing file, a git call
    past the budget, or a file that is not the closed ``l9.cto-grants/v1`` shape for this
    campaign all yield no grant. The working tree is never read.
    """
    campaign = _campaign_id(workspace)
    if campaign is None:
        return []
    rel = CTO_GRANTS_FILE.format(campaign=campaign)
    try:
        done = roles._git_bounded(
            workspace, ["show", f"{GRANTS_REF}:{rel}"], clock() + budget_s, clock
        )
    except Exception:  # noqa: BLE001 - unreadable or past budget: no grant (fail closed)
        return []
    if done.returncode != 0:
        return []
    try:
        document = json.loads(done.stdout.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return []
    if (
        not isinstance(document, dict)
        or set(document) != {"schema", "campaign", "grants"}
        or document["schema"] != CTO_GRANTS_SCHEMA
        or document["campaign"] != campaign
        or not isinstance(document["grants"], list)
        or not all(_valid_grant(entry) for entry in document["grants"])
    ):
        return []
    return list(document["grants"])


def granted_paths(
    workspace: Path, session_ids: tuple[str, ...], reports_to: str | None, roles: Any
) -> list[str]:
    """Paths this CTO session's registered master granted it (CTO-PATHS-GRANT).

    Only a committed grant counts, and only when its grantee is this session and its grantor
    is the master this session registered with ``session_role.py register-cto --reports-to``.
    A self-grant, a grant from anyone else, or a CTO with no registered master yields nothing.
    """
    master = (reports_to or "").strip()
    own = {sid for sid in session_ids if sid}
    if not master or not own:
        return []
    granted: list[str] = []
    for entry in committed_grants(workspace, roles):
        if entry["grantor"] == entry["grantee"]:
            continue
        if entry["grantee"] not in own or entry["grantor"] != master:
            continue
        granted.extend(entry["paths"])
    return granted


#: Where a session's own end-session briefs live (docs/roadmap/end-session-briefs/<id>/**).
END_SESSION_BRIEFS = "docs/roadmap/end-session-briefs"


def _own_brief_path(rel: str, session_ids: tuple[str, ...]) -> bool:
    """True for a path under this session's own end-session briefs directory."""
    prefix = END_SESSION_BRIEFS + "/"
    if not rel.startswith(prefix):
        return False
    owner, _sep, rest = rel[len(prefix) :].partition("/")
    return bool(rest) and owner in {sid for sid in session_ids if sid}


def role_scope_decision(
    path: Path,
    role: str | None,
    roles: Any,
    cwd: Path,
    session_ids: tuple[str, ...] = (),
) -> Decision | None:
    """Where an auditor or a registered CTO may write at all (None = no ruling)."""
    if role == roles.ROLE_AUDITOR:
        rel = roles.scope_path(path)
        if roles.is_test_path(rel):
            return None
        return Decision(
            False,
            f"an auditor writes only test paths (tests/**, **/tests/**, **/test_*.py); "
            f"{rel} is not one. {ROLE_LAW}.",
        )
    if role == roles.ROLE_CTO:
        rel = roles.scope_path(path)
        if _is_grant_file(rel):
            return Decision(
                False,
                f"a CTO never writes {CTO_GRANT_FILE} itself; cto_campaign.py does. Path grants "
                f"come only from the master's committed "
                f"{CTO_GRANTS_FILE.format(campaign='<campaign>')} at {GRANTS_REF}. {ROLE_LAW}.",
            )
        if rel == ".l9" or rel.startswith(".l9/") or "/.l9/" in f"/{rel}":
            return None
        if _own_brief_path(rel, session_ids):
            # A CTO writes its own end-session briefs (witness: brief writes refused, relayed
            # by session_01FYrDGW2Q8cMDHfRpVvLxCH for PR-G). Only its own session's directory.
            return None
        workspace = cwd
        try:
            located = roles._repo_of(path)
        except roles.AuthorshipUnknown:
            located = None
        if located:
            workspace = located[0]
        record = roles.reporting_cto_record(next((sid for sid in session_ids if sid), None))
        master = record.get("cto_session") if isinstance(record, dict) else None
        for pattern in granted_paths(workspace, session_ids, master, roles):
            if fnmatch.fnmatch(rel, pattern) or rel.startswith(pattern.rstrip("/") + "/"):
                return None
        return Decision(
            False,
            f"a CTO does not code: it writes only .l9/**, its own "
            f"{END_SESSION_BRIEFS}/<session-id>/** and the paths its registered master "
            f"granted it in the committed {CTO_GRANTS_FILE.format(campaign='<campaign>')} at "
            f"{GRANTS_REF}; "
            f"{rel} is none of them. Dispatch a builder lane. {ROLE_LAW}.",
        )
    return None


#: Programs that print; they write only through their redirections.
_PRINT_PROGRAMS = frozenset({"echo", "printf", "true", "false", ":"})
#: Words that open a compound command; the words after them (a loop list, a case word) are
#: not written by it. The commands in its body are separate segments, judged there.
_LIST_KEYWORDS = frozenset({"for", "select", "case"})
#: Keywords that precede the command they run (``do rm x`` runs ``rm x``).
_LEADING_KEYWORDS = frozenset(
    {"!", "if", "then", "elif", "else", "while", "until", "do", "{", "time"}
)
#: git options that take the next word as their value (``git -C <dir> log``).
_GIT_VALUED = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})
#: Nesting bound for command strings a shell runs (``bash -c "bash -c '…'"``).
_MAX_COMMAND_DEPTH = 8


def _command_words(words: list[str]) -> list[str]:
    """``words`` without leading keywords and ``VAR=value`` assignments."""
    while words and (
        words[0] in _LEADING_KEYWORDS or ("=" in words[0] and not words[0].startswith("-"))
    ):
        words = words[1:]
    return words


def _git_verb(words: list[str]) -> str | None:
    """git's subcommand, past global options and their values (``-C <dir>``, ``-c k=v``)."""
    index = 1
    while index < len(words):
        word = words[index]
        if word in _GIT_VALUED:
            index += 2
            continue
        if word.startswith("-"):
            index += 1
            continue
        return word
    return None


def _segment_reads(words: list[str]) -> bool:
    """True when a command segment only reads what it names."""
    words = _command_words(list(words))
    if not words:
        return True
    program = Path(words[0]).name
    if (
        program in _READ_PROGRAMS
        or program in _NAVIGATION
        or program in _PRINT_PROGRAMS
        or program in _LIST_KEYWORDS
    ):
        return True
    if program == "git":
        verb = _git_verb(words)
        return verb is not None and (verb in _GIT_READS or verb in _GIT_NO_WORKTREE_WRITE)
    if program.startswith("python") and words[1:3] == ["-m", "pytest"]:
        return True
    return False


#: Programs that write, create, move or remove the paths they are given as arguments.
_ARGUMENT_WRITERS = frozenset(
    {
        "rm",
        "rmdir",
        "unlink",
        "shred",
        "touch",
        "truncate",
        "tee",
        "chmod",
        "chown",
        "chgrp",
        "install",
        "ln",
        "cp",
        "mv",
        "rsync",
        "scp",
        "dd",
        "mkdir",
        "tar",
        "unzip",
        "gzip",
        "gunzip",
        "bzip2",
        "bunzip2",
        "xz",
        "unxz",
        "zip",
        "split",
        "csplit",
        "patch",
    }
)
#: Programs that write their file arguments only when edited in place (``sed -i``).
_IN_PLACE_EDITORS = frozenset({"sed", "gsed", "perl", "ruby"})
#: git subcommands that rewrite working-tree files.
_GIT_WORKTREE_WRITERS = frozenset(
    {
        "checkout",
        "restore",
        "rm",
        "mv",
        "reset",
        "stash",
        "clean",
        "apply",
        "am",
        "merge",
        "pull",
        "rebase",
        "cherry-pick",
        "revert",
        "switch",
        "worktree",
        "submodule",
        "read-tree",
        "checkout-index",
        "sparse-checkout",
        "mergetool",
        "bisect",
    }
)
#: Words that run the command after them (``sudo rm x``, ``xargs rm``, ``timeout 9 rm x``).
_PREFIX_LAUNCHERS = frozenset(
    {
        "sudo",
        "doas",
        "env",
        "timeout",
        "nice",
        "ionice",
        "nohup",
        "time",
        "command",
        "exec",
        "xargs",
        "stdbuf",
        "chronic",
        "unbuffer",
    }
)
_DURATION = re.compile(r"\d+(?:\.\d+)?[smhd]?")
#: Launcher options that take the next word as their value.
_LAUNCHER_VALUED: dict[str, frozenset[str]] = {
    "xargs": frozenset({"-I", "-n", "-P", "-L", "-s", "-d", "-E", "-a", "-e", "-l"}),
    "sudo": frozenset({"-u", "-g", "-U", "-C", "-h", "-p", "-r", "-t", "-D", "-R"}),
    "doas": frozenset({"-u", "-C"}),
    "env": frozenset({"-u", "-C", "-S", "--unset", "--chdir", "--split-string"}),
    "timeout": frozenset({"-s", "-k", "--signal", "--kill-after"}),
    "nice": frozenset({"-n", "--adjustment"}),
    "ionice": frozenset({"-c", "-n", "-p", "-P", "-u"}),
    "stdbuf": frozenset({"-i", "-o", "-e"}),
}


def _peel_launchers(words: list[str]) -> list[str]:
    """``words`` without leading launchers, their options and a ``timeout`` duration."""
    words = _command_words(list(words))
    for _ in range(16):
        if not words or Path(words[0]).name not in _PREFIX_LAUNCHERS:
            return words
        valued = _LAUNCHER_VALUED.get(Path(words[0]).name, frozenset())
        rest = words[1:]
        while rest and (rest[0].startswith("-") or "=" in rest[0] or _DURATION.fullmatch(rest[0])):
            option = rest[0]
            rest = rest[1:]
            if option in valued and rest:
                rest = rest[1:]  # `xargs -I Z`, `sudo -u user`: the option's value
        words = rest
    return words


def _writes_arguments(words: list[str]) -> bool:
    """True when the segment's program writes the paths it names as arguments.

    The binding gate infers a write target only from what a command actually writes (G7g,
    #1487): a redirection target, or an argument of a program that writes its arguments.
    An argument of any other program (``cto_mode.py launch-spec --workspace <repo>``, a
    validator given a test path to read) is not a write target, so the verdict never
    depends on what a named directory happens to contain. A program that writes a file it
    is not given (a script that rewrites a test) is outside what the command text shows;
    the CTO's byte-identity proof at audit remains the backstop for it.
    """
    words = _peel_launchers(words)
    if not words:
        return False
    program = Path(words[0]).name
    if program in _ARGUMENT_WRITERS:
        return True
    if program in _IN_PLACE_EDITORS:
        return any(
            word == "--in-place"
            or word.startswith("--in-place=")
            or (word.startswith("-") and not word.startswith("--") and "i" in word[1:])
            for word in words[1:]
        )
    if program == "find":
        return any(word in {"-delete", "-exec", "-execdir", "-ok", "-okdir"} for word in words)
    if program == "git":
        return _git_verb(words) in _GIT_WORKTREE_WRITERS
    return False


def _xargs_writes(segment: str) -> bool:
    """True when ``segment`` runs ``xargs`` (perhaps behind a launcher) on a writer."""
    try:
        words = _command_words(shlex.split(segment, comments=True))
    except ValueError:
        words = segment.split()
    for index, word in enumerate(words):
        if Path(word).name == "xargs":
            return _writes_arguments(words[index:])
        if Path(word).name not in _PREFIX_LAUNCHERS and not word.startswith("-"):
            return False
    return False


def _applies_patch(words: list[str]) -> bool:
    """True for ``git apply`` / ``git am`` / ``patch`` (which may read the patch on stdin)."""
    words = _command_words(list(words))
    if not words:
        return False
    program = Path(words[0]).name
    if program == "patch":
        return True
    return program == "git" and _git_verb(words) in {"apply", "am"}


#: A program text that changes a file: a write-mode open, a path method that writes,
#: removes or renames, a filesystem module call, or a process launch (which could do
#: any of them). Used only for interpreter programs (``python -c``, ``node -e``, a
#: heredoc fed to an interpreter): a test path such a program merely mentions is read
#: as data; one it names next to any of these is judged as a write (fail closed).
_PROGRAM_WRITES = re.compile(
    r"""open\([^)]*['"][rbt]*[wax+]|\.write_(?:text|bytes)\(|\.(?:unlink|rename|replace|"""
    r"""touch|rmdir|mkdir|chmod|symlink_to|hardlink_to)\(|\bos\.(?:remove|unlink|rename|"""
    r"""replace|truncate|system|popen|exec\w*|spawn\w*)|\bshutil\.|\bsubprocess\b|Popen|"""
    r"""rmtree|writeFile|appendFile|unlink(?:Sync)?|rename(?:Sync)?|rmSync|copyFile|"""
    r"""\bsystem\(|\bexec\(|\bFile\.(?:write|delete|rename|open)|`|\bsed\b|>\s*\S""",
    re.IGNORECASE,
)
#: Options after which an interpreter's next word is its program text.
_PROGRAM_OPTIONS = frozenset({"-c", "-e", "-E", "--eval", "-r", "-p", "--print"})


def _interpreter_program(words: list[str]) -> tuple[str | None, int | None]:
    """(program text an interpreter argv carries, its index in ``words``)."""
    for index in range(1, len(words) - 1):
        if words[index] in _PROGRAM_OPTIONS:
            return words[index + 1], index + 1
    return None, None


def _interpreter_test_paths(
    words: list[str], stdin: str | None, cwd: Path, roles: Any
) -> list[Path]:
    """Test paths the program text of an interpreter segment writes (``python -c``, stdin)."""
    command = _peel_launchers(words)
    if not command or not _command_parse().is_interpreter(command[0]):
        return []
    found: list[Path] = []
    program, _index = _interpreter_program(command)
    for text in (program, stdin):
        if text is not None:
            found.extend(_program_test_paths(text, cwd, roles))
    return found


def _program_test_paths(program: str, cwd: Path, roles: Any) -> list[Path]:
    """Test paths an interpreter program writes: named there next to a write operation."""
    if not _PROGRAM_WRITES.search(program):
        return []
    return [
        cwd / match.group(0)
        for match in _EMBEDDED_TEST_PATH.finditer(program)
        if roles.is_test_path(match.group(0))
    ]


_EMBEDDED_TEST_PATH = re.compile(r"(?:[\w.-]+/)*tests(?:/[\w./-]*)?|(?:[\w.-]+/)*test_[\w.-]*\.py")
_DIFF_GIT = re.compile(r"(?m)^diff --git ")
_PLUS_PATH = re.compile(r"(?m)^\+\+\+ b/(.+)$")


def _patch_argument(words: list[str]) -> str | None:
    """The patch file a ``git apply`` / ``git am`` / ``patch`` segment names."""
    # A heredoc or here-string operator (``<<EOF``, ``<<<``) feeds stdin; it names no file.
    words = [word for word in words if not word.startswith("<<")]
    if not words:
        return None
    program = Path(words[0]).name
    if program == "git":
        verbs = [word for word in words[1:] if not word.startswith("-")]
        if not verbs or verbs[0] not in {"apply", "am"}:
            return None
        tails = [
            word for word in words if word not in {"git", verbs[0]} and not word.startswith("-")
        ]
        return tails[-1] if tails else None
    if program != "patch":
        return None
    if "-i" in words:
        index = words.index("-i")
        return words[index + 1] if index + 1 < len(words) else None
    if "<" in words:
        index = words.index("<")
        return words[index + 1] if index + 1 < len(words) else None
    tails = [word for word in words[1:] if not word.startswith("-")]
    return tails[-1] if tails else None


def _post_image(original: str, section: str) -> str | None:
    """The file a unified-diff section would write, or None when it cannot be read."""
    if "--- /dev/null" in section or "new file mode" in section:
        body = [
            line[1:]
            for line in section.splitlines()
            if line.startswith("+") and not line.startswith("+++")
        ]
        text = "\n".join(body)
        return text + ("\n" if text and not text.endswith("\n") else "")
    lines = original.splitlines(keepends=True)
    cursor = 0
    produced: list[str] = []
    hunks = list(re.finditer(r"^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@", section, re.MULTILINE))
    if not hunks:
        return None
    for match in hunks:
        start = max(int(match.group(1)) - 1, 0)
        if start < cursor:
            return None
        produced.extend(lines[cursor:start])
        cursor = start
        for raw in section[match.end() :].splitlines(keepends=True):
            if raw.startswith("@@"):
                break
            if raw.startswith("\\"):
                continue
            if raw in {"\n", "\r\n"}:
                continue
            marker, payload = raw[:1], raw[1:]
            if marker == " ":
                if cursor >= len(lines):
                    return None
                produced.append(lines[cursor])
                cursor += 1
            elif marker == "-":
                cursor += 1
            elif marker == "+":
                produced.append(payload if payload.endswith("\n") else payload + "\n")
            else:
                break
    produced.extend(lines[cursor:])
    return "".join(produced)


def _patch_writes_auditor_files(
    cwd: Path, words: list[str], roles: Any, stdin: str | None = None
) -> list[Path]:
    """Auditor-authored paths a patch would change away from the auditor's bytes.

    The patch is the file the segment names, or, when it names none, the heredoc body it
    reads on stdin (``git apply <<'EOF'``)."""
    argument = _patch_argument(words)
    if argument:
        patch = Path(argument)
        if not patch.is_absolute():
            patch = cwd / patch
        try:
            text = patch.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
    elif stdin is not None and _applies_patch(words):
        text = stdin
    else:
        return []
    changed: list[Path] = []
    for section in _DIFF_GIT.split(text)[1:]:
        plus = _PLUS_PATH.search(section)
        if plus is None:
            continue
        rel = plus.group(1).strip()
        if rel == "/dev/null" or not roles.is_test_path(rel):
            continue
        path = cwd / rel
        try:
            protected = roles.auditor_authored(path)
        except roles.AuthorshipUnknown:
            changed.append(path)
            continue
        if not protected:
            continue
        current = path.read_text(encoding="utf-8") if path.is_file() else ""
        post = _post_image(current, section)
        allowed = roles.auditor_bytes(path)
        if post is None or allowed is None or post.encode() != allowed:
            changed.append(path)
    return changed


class _BudgetSpent(Exception):
    """The Bash decision ran out of BASH_DECISION_BUDGET_S while judging ``subject``."""

    def __init__(self, subject: str, detail: str) -> None:
        super().__init__(detail)
        self.subject = subject
        self.detail = detail


_FALLBACK_REDIRECT = re.compile(r"[&\d]?>>?[|&]?\s*([^\s;&|<>]+)")


def _redirect_targets(segment: str) -> list[str]:
    """Files a segment's output redirections write (``>``, ``>>``, ``>|``, ``&>``, ``2>``,
    ``>&file``; never ``>&N``), wherever the operator sits.

    Tokenized with shell punctuation split out, so ``/dev/null>tests/x.py`` yields the
    target even with no whitespace before ``>``. A quoted ``">"`` also reads as an operator:
    that over-protects (the next word is judged), never under-protects. A segment the lexer
    cannot read falls back to a regex over the raw text, with the same bias."""
    lexer = shlex.shlex(segment, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = "#"
    try:
        tokens = list(lexer)
    except ValueError:
        return [match.group(1) for match in _FALLBACK_REDIRECT.finditer(segment)]
    targets: list[str] = []
    for index, token in enumerate(tokens):
        if ">" not in token or set(token) - set("<>&|"):
            continue
        if index + 1 >= len(tokens):
            continue
        target = tokens[index + 1]
        if token.endswith("&") and (target.isdigit() or target == "-"):
            continue  # >&2, >&- duplicate or close a descriptor; no file is written
        targets.append(target)
    return targets


_VARIABLE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
_GLOB_CHARS = frozenset("*?[")
#: Bounds on the expansions one word may produce, so a hostile command cannot stall the gate.
_MAX_EXPANSIONS = 256
_DECLARE_WORDS = frozenset({"export", "local", "declare", "readonly", "typeset"})
_ASSIGNMENT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(.*)", re.DOTALL)


def _command_variables(judged: list[tuple[str, str | None]], cwd: Path) -> dict[str, list[str]]:
    """Values the command itself gives its shell variables (``F=x``, ``export F=x``,
    ``for F in a b``), so ``rm $F`` is judged on what ``$F`` holds."""
    variables: dict[str, list[str]] = {}
    for segment, _stdin in judged:
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            continue
        if words and words[0] in _DECLARE_WORDS:
            words = [word for word in words[1:] if not word.startswith("-")]
        if words and all(_ASSIGNMENT.fullmatch(word) for word in words):
            for word in words:
                match = _ASSIGNMENT.fullmatch(word)
                assert match is not None
                values = _expand_word(match.group(2), variables, cwd)
                variables.setdefault(match.group(1), [])
                variables[match.group(1)].extend(values)
            continue
        if len(words) >= 3 and words[0] in {"for", "select"} and words[2] == "in":
            values = [v for word in words[3:] for v in _expand_word(word, variables, cwd)]
            variables.setdefault(words[1], []).extend(values)
    return variables


def _expand_word(word: str, variables: dict[str, list[str]], cwd: Path) -> list[str]:
    """``word`` as the shell would expand it where the command shows enough to know.

    A variable the command assigns is substituted (each value); one it does not is
    dropped, so the static rest of the word (``tests/$X`` -> ``tests/``) is still judged.
    A glob is matched against ``cwd``; the pattern itself is kept too (fail closed).
    """
    forms = [word]
    if "$" in word:
        expanded: list[str] = []
        for form in forms:
            pending = [form]
            for match in _VARIABLE.finditer(form):
                name = match.group(1) or match.group(2)
                values = variables.get(name, [""])
                pending = [
                    candidate.replace(match.group(0), value, 1)
                    for candidate in pending
                    for value in values
                ][:_MAX_EXPANSIONS]
            expanded.extend(pending)
        forms = expanded
    result: list[str] = []
    for form in forms:
        result.append(form)
        if _GLOB_CHARS.intersection(form):
            pattern = form if Path(form).is_absolute() else str(cwd / form)
            try:
                matches = sorted(glob.glob(pattern))[:_MAX_EXPANSIONS]
            except (OSError, re.error):
                matches = []
            for match in matches:
                path = Path(match)
                try:
                    result.append(path.relative_to(cwd).as_posix())
                except ValueError:
                    result.append(path.as_posix())
    return list(dict.fromkeys(result))[:_MAX_EXPANSIONS]


def _redirected_test_paths(
    segment: str, cwd: Path, roles: Any, variables: dict[str, list[str]] | None = None
) -> list[Path]:
    """The test paths a read or navigation segment writes: only its redirection targets."""
    named: list[Path] = []
    for raw in _redirect_targets(segment):
        for token in _expand_word(raw, variables or {}, cwd):
            if not token:
                continue
            candidate = Path(token)
            if not candidate.is_absolute():
                candidate = cwd / candidate
            if roles.is_test_path(token) or roles.is_test_path(candidate.as_posix()):
                named.append(candidate)
    return named


class _TooDeep(Exception):
    """Shell command strings nest deeper than _MAX_COMMAND_DEPTH."""


def _command_parse() -> Any:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import command_parse

    return command_parse


def _executed_segments(command: str, depth: int = 0) -> list[tuple[str, str | None]]:
    """Every command segment ``command`` runs, with the heredoc body it reads on stdin.

    Segments are split the way bash splits them (``command_parse.split_segments``), after
    heredoc bodies are set aside: a body is the stdin of the segment that opens it, never
    a command line of its own (G7b, #1476). Text that runs is followed: a ``$( … )`` or
    backtick substitution, and the command string a shell or ``eval`` runs (``bash -c``,
    a heredoc fed to ``bash``). Nesting past _MAX_COMMAND_DEPTH raises _TooDeep.
    """
    if depth > _MAX_COMMAND_DEPTH:
        raise _TooDeep
    parse = _command_parse()
    bodies = parse.heredoc_bodies(command)
    judged: list[tuple[str, str | None]] = []
    for segment in parse.split_segments(parse.strip_heredoc_bodies(command)):
        delimiter = parse.heredoc_delimiter_in(segment)
        stdin = bodies.get(delimiter) if delimiter else None
        judged.append((segment, stdin))
        for inner in parse.substitutions(segment):
            judged.extend(_executed_segments(inner, depth + 1))
        if stdin is not None and parse.heredoc_expands(segment):
            # An unquoted heredoc body runs its $( … ) and backticks before the command
            # reads it. Single quotes are literal there, so they hide nothing.
            for inner in parse.substitutions(stdin.replace("'", '"')):
                judged.extend(_executed_segments(inner, depth + 1))
        try:
            words = _peel_launchers(shlex.split(segment, comments=True))
        except ValueError:
            continue
        strings, _problem = parse.shell_command_strings(words, stdin=stdin)
        for string in strings:
            judged.extend(_executed_segments(string, depth + 1))
    if depth == 0:
        # Every command the shared parser finds behind a wrapper (`find -exec`, `su -c`,
        # `parallel :::`, `watch`, `env -S`, …) is judged too.
        seen = {segment for segment, _stdin in judged}
        for inner in parse.unwrap_command(command).commands:
            if inner not in seen:
                seen.add(inner)
                judged.append((inner, None))
    return judged


def _named_test_paths(
    segment: str,
    words: list[str],
    cwd: Path,
    roles: Any,
    deadline: float = float("inf"),
    clock: Callable[[], float] = time.monotonic,
    *,
    stdin: str | None = None,
    loose: bool = False,
    variables: dict[str, list[str]] | None = None,
    programs: bool = True,
    workspaces: _Workspaces | None = None,
) -> tuple[list[Path], list[Path]]:
    """(test paths a write segment names, auditor-authored files under a directory it names).

    The first list holds paths named directly, inside a quoted string, or by a patch; their
    authorship is still to be decided. The second is already decided: a named directory is
    resolved in bulk (``session_role.auditor_authored_under``: one ``git ls-files`` and one
    ``git log`` per repository) within ``deadline``; running out raises _BudgetSpent."""
    named: list[Path] = []
    under_directories: list[Path] = []
    seen: set[str] = set()
    workspaces = workspaces if workspaces is not None else _Workspaces([cwd])

    def add(path: Path) -> None:
        key = path.as_posix()
        if key not in seen:
            seen.add(key)
            named.append(path)

    command = _command_words(list(words))
    program_index: int | None = None
    if command and _command_parse().is_interpreter(command[0]):
        program, program_index = _interpreter_program(command)
        if programs and program is not None:
            for path in _program_test_paths(program, cwd, roles):
                add(path)
        if programs and stdin is not None:
            for path in _program_test_paths(stdin, cwd, roles):
                add(path)
    elif command and _command_parse().is_shell(command[0]):
        # The command string a shell runs is judged as its own command (bash_auditor_decision
        # recurses into it), never as a path.
        program, program_index = _interpreter_program(command)
    offset = len(words) - len(command)
    for position, word in enumerate(words):
        if program_index is not None and position == offset + program_index:
            continue
        if loose:
            texts = [word]
        elif any(ch.isspace() for ch in word):
            # Prose in a quoted argument (a commit message, a JSON body, a brief) is data, not
            # a path this segment writes (G7b, #1476).
            continue
        else:
            texts = [word]
        raw = word.split("=", 1)[-1] if word.startswith("-") and "=" in word else word
        raw = raw.lstrip(">")
        if not raw or raw.startswith("-") or raw in {"<", ">"}:
            continue
        # `rm $F` and `rm tests/*_audit.py` write what the word expands to.
        tokens = _expand_word(raw, variables or {}, cwd)
        texts.extend(token for token in tokens if token != word)
        for token in tokens:
            if not token:
                continue
            candidate = Path(token)
            if not candidate.is_absolute():
                candidate = cwd / candidate
            if _is_directory(candidate):
                # Checked first: ``tests/`` is test-shaped but names a directory, and judging
                # it as one path let ``rm -r tests/`` through.
                try:
                    _check_expansion(candidate, workspaces, deadline, clock)
                    protected = roles.auditor_authored_under(
                        candidate, deadline=deadline, clock=clock
                    )
                except roles.AuthorshipBudgetExceeded as exc:
                    raise _BudgetSpent(str(candidate), str(exc)) from exc
                except _OutsideWorkspace as exc:
                    raise roles.AuthorshipUnknown(str(exc)) from exc
                except OSError as exc:
                    # The walk met a path it may not read (``/proc/1/cwd``): refuse, naming
                    # it, rather than crash the hook (G7a, #1416, #1422).
                    raise roles.AuthorshipUnknown(f"cannot read under {candidate}: {exc}") from exc
                under_directories.extend(protected)
            elif roles.is_test_path(token) or roles.is_test_path(candidate.as_posix()):
                add(candidate)
        for text in texts:
            for match in _EMBEDDED_TEST_PATH.finditer(text):
                if roles.is_test_path(match.group(0)):
                    add(cwd / match.group(0))
    if loose:
        for match in _EMBEDDED_TEST_PATH.finditer(segment):
            if roles.is_test_path(match.group(0)):
                add(cwd / match.group(0))
    for path in _patch_writes_auditor_files(cwd, words, roles, stdin):
        add(path)
    return named, under_directories


#: ``cp`` / ``mv`` / ``ln`` / ``install``: options whose value is the next word.
_TRANSFER_VALUED = frozenset(
    {"-t", "--target-directory", "-S", "--suffix", "-m", "--mode", "-o", "--owner", "-g", "--group"}
)
#: ``find`` tokens after which ``-name`` / ``-path`` no longer narrow what is acted on.
_FIND_UNNARROWING = frozenset({"!", "-not", "-o", "-or", ",", "-regex", "-iregex"})
_FIND_NAME_TESTS = {"-name": False, "-iname": True}
_FIND_PATH_TESTS = {"-path": False, "-wholename": False, "-ipath": True, "-iwholename": True}

#: git verbs under ``-C`` that write only their path operands (checkout only with ``--``).
_GIT_PATH_VERBS = frozenset({"rm", "mv", "restore"})

#: A narrowed write: (words judged as the segment's paths, directory they are relative to,
#: filter keeping the auditor files under a judged directory that the command touches).
_Narrowed = tuple[list[str], Path, Callable[[Path], bool] | None]


def _transfer_narrowing(
    command: list[str], here: Path, variables: dict[str, list[str]]
) -> _Narrowed | None:
    """``cp`` / ``mv`` / ``ln`` / ``install`` into a directory write ``DIR/<source name>``
    (BINDING-GATE-OVERBLOCK (1)), not the whole directory; ``mv`` also changes its sources.
    None (judge as before) unless the destination is one known directory."""
    program = Path(command[0]).name
    target: str | None = None
    operands: list[str] = []
    args = command[1:]
    index = 0
    literal = False
    while index < len(args):
        word = args[index]
        index += 1
        if literal or word == "-" or not word.startswith("-"):
            operands.append(word)
        elif word == "--":
            literal = True
        elif word in {"-T", "--no-target-directory", "--parents"}:
            # -T writes the destination itself; --parents writes DIR/<full source path>:
            # neither is DIR/<source name>, so judge as before (Codex review, #1500).
            return None
        elif word in {"-t", "--target-directory"}:
            if index >= len(args):
                return None
            target = args[index]
            index += 1
        elif word.startswith("--target-directory="):
            target = word.split("=", 1)[1]
        elif word.startswith("-t") and not word.startswith("--") and len(word) > 2:
            target = word[2:]
        elif word in _TRANSFER_VALUED:
            index += 1
    if target is None:
        if len(operands) < 2:
            return None
        target, operands = operands[-1], operands[:-1]
    destinations = _expand_word(os.path.expanduser(target), variables, here)
    if len(destinations) != 1 or not destinations[0]:
        return None
    directory = Path(destinations[0])
    if not directory.is_absolute():
        directory = here / directory
    if not _is_directory(directory):
        return None
    judged: list[str] = []
    for source in operands:
        for token in _expand_word(os.path.expanduser(source), variables, here) or [source]:
            # The raw basename, not Path(...).name: Path normalises ``ops/.`` to ``ops``, but
            # ``cp -r ops/. DIR`` copies the contents of ops straight into DIR (Codex, #1500).
            name = os.path.basename(token.rstrip("/"))
            if name in {"", ".", ".."}:
                judged.append(str(directory))  # contents land in DIR itself: judge all of it
            else:
                judged.append(str(directory / name))
            if program == "mv":
                judged.append(token)
    return judged, here, None


def _find_narrowing(command: list[str], here: Path) -> _Narrowed | None:
    """A writing ``find`` acts on its starting points, and when its expression narrows by
    ``-name`` / ``-path`` only on matching files: the file itself or a directory above it
    under the start, since deleting a matched directory deletes its contents
    (BINDING-GATE-OVERBLOCK (2)). Negation, alternation or a regex keeps the whole start."""
    args = command[1:]
    starts: list[str] = []
    index = 0
    while index < len(args) and not args[index].startswith(("-", "(", "!")):
        starts.append(args[index])
        index += 1
    starts = starts or ["."]
    expression = args[index:]
    if any(token in _FIND_UNNARROWING for token in expression):
        return starts, here, None
    names: list[tuple[str, bool]] = []
    paths: list[tuple[str, bool]] = []
    for position, token in enumerate(expression[:-1]):
        if token in _FIND_NAME_TESTS:
            names.append((expression[position + 1], _FIND_NAME_TESTS[token]))
        elif token in _FIND_PATH_TESTS:
            paths.append((expression[position + 1], _FIND_PATH_TESTS[token]))
    if not names and not paths:
        return starts, here, None

    def matches(text: str, pattern: str, fold: bool) -> bool:
        if fold:
            return fnmatch.fnmatchcase(text.lower(), pattern.lower())
        return fnmatch.fnmatchcase(text, pattern)

    def selected(start: str, path: Path) -> bool:
        root = Path(start) if Path(start).is_absolute() else here / start
        try:
            parts = Path(os.path.relpath(path.resolve(), root.resolve())).parts
        except (OSError, ValueError, RuntimeError):
            return True
        if parts and parts[0] == "..":
            return False  # not under this start
        parts = tuple(part for part in parts if part != ".")
        # The starting point is itself tested by find (``find tests -name tests -exec rm -rf
        # {} +`` removes all of tests), so it is an ancestor like any other (Codex, #1500).
        given = start.rstrip("/") or "/"
        candidates = [os.path.basename(given) or given, *parts]
        prefixes = [given] + [
            "/".join([given, *parts[:depth]]) for depth in range(1, len(parts) + 1)
        ]
        return all(
            any(matches(part, pat, fold) for part in candidates) for pat, fold in names
        ) and all(any(matches(prefix, pat, fold) for prefix in prefixes) for pat, fold in paths)

    def keep(path: Path) -> bool:
        return any(selected(start, path) for start in starts)

    return starts, here, keep


def _git_c_narrowing(command: list[str], here: Path) -> _Narrowed | None:
    """``git -C <repo> <verb> <paths>`` writes ``<paths>`` relative to ``<repo>``
    (BINDING-GATE-OVERBLOCK (3)); the ``-C`` directory itself is not a write target."""
    base = here
    index = 1
    changed = False
    while index < len(command):
        word = command[index]
        if word == "-C" and index + 1 < len(command):
            step = Path(os.path.expanduser(command[index + 1]))
            base = step if step.is_absolute() else base / step
            changed = True
            index += 2
            continue
        if word in _GIT_VALUED:
            index += 2
            continue
        if word.startswith("-"):
            index += 1
            continue
        break
    if not changed or index >= len(command):
        return None
    verb, rest = command[index], command[index + 1 :]
    # Only verbs that write their path operands are narrowed. checkout <branch>, switch,
    # merge, reset, stash ... rewrite the whole tree, so the -C repository itself stays
    # judged (Codex review, #1500).
    if not (verb in _GIT_PATH_VERBS or (verb == "checkout" and "--" in rest)):
        return None
    return ["git", verb, *rest], base, None


def _narrowed_writes(
    words: list[str], here: Path, variables: dict[str, list[str]]
) -> _Narrowed | None:
    """What a write segment actually changes, for the three shapes whose arguments are not
    all write targets (lane spec BINDING-GATE-OVERBLOCK); None judges every word as before.
    A program fed its operands by ``xargs`` is never narrowed: they arrive on stdin."""
    command = _peel_launchers(words)
    if not command:
        return None
    prefix = words[: len(words) - len(command)]
    if any(Path(word).name == "xargs" for word in prefix):
        return None
    program = Path(command[0]).name
    if program in {"cp", "mv", "ln", "install"}:
        return _transfer_narrowing(command, here, variables)
    if program == "find" and _writes_arguments(command):
        return _find_narrowing(command, here)
    if program == "git":
        return _git_c_narrowing(command, here)
    return None


def _tolerant_words(segment: str) -> list[str]:
    """Words of a segment ``shlex`` could not close, split the way bash quotes them.

    A quoted run stays one word (``jq '.a // .b | .c'`` gives the word ``.a // .b | .c``,
    never ``//``); ``$'…'`` takes backslash escapes; an unclosed quote runs to the end of
    the segment as one word. The caller still judges every test-shaped run of the raw
    text (fail closed); only the word split changes (witness: EIE CTO
    session_01FYrDGXxmuAZbwsn2XV6M1m, ``coding-binding-gate-rglob-root``: a whitespace
    split turned jq's ``//`` into a word that named ``/``)."""
    words: list[str] = []
    buf: list[str] = []
    started = False
    i, n = 0, len(segment)
    while i < n:
        ch = segment[i]
        if ch.isspace():
            if started:
                words.append("".join(buf))
                buf, started = [], False
            i += 1
            continue
        if ch == "#" and not started:
            break
        started = True
        if ch == "\\" and i + 1 < n:
            buf.append(segment[i + 1])
            i += 2
        elif ch == "$" and segment.startswith("$'", i):
            i += 2
            while i < n and segment[i] != "'":
                if segment[i] == "\\" and i + 1 < n:
                    buf.append(segment[i + 1])
                    i += 2
                else:
                    buf.append(segment[i])
                    i += 1
            i += 1
        elif ch == "'":
            end = segment.find("'", i + 1)
            end = n if end < 0 else end
            buf.append(segment[i + 1 : end])
            i = end + 1
        elif ch == '"':
            i += 1
            while i < n and segment[i] != '"':
                if segment[i] == "\\" and i + 1 < n and segment[i + 1] in '"\\$`':
                    buf.append(segment[i + 1])
                    i += 2
                else:
                    buf.append(segment[i])
                    i += 1
            i += 1
        else:
            buf.append(ch)
            i += 1
    if started:
        words.append("".join(buf))
    return words


def _git_toplevel(path: Path, deadline: float, clock: Callable[[], float]) -> Path | None:
    """The work tree holding ``path``, or None; one bounded ``git rev-parse``."""
    left = deadline - clock()
    if left <= 0:
        raise _BudgetSpent(str(path), f"git rev-parse in {path} had no budget left")
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(path), "-c", "core.quotepath=off", "rev-parse", "--show-toplevel"],  # noqa: S607
            capture_output=True,
            check=False,
            timeout=left,
        )
    except subprocess.TimeoutExpired as exc:
        raise _BudgetSpent(str(path), f"git rev-parse in {path} ran past the budget") from exc
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    try:
        return Path(proc.stdout.decode().strip()).resolve()
    except (OSError, RuntimeError):
        return None


class _Workspaces:
    """The session's workspaces: the work tree (else the directory) of the hook's cwd and of
    a leading ``cd <dir> &&``; resolved once, on the first directory outside them a write
    names."""

    def __init__(self, starts: list[Path]) -> None:
        self.starts = starts
        self._roots: tuple[Path, ...] | None = None

    def roots(self, deadline: float, clock: Callable[[], float]) -> tuple[Path, ...]:
        if self._roots is None:
            roots: list[Path] = []
            for start in self.starts:
                top = _git_toplevel(start, deadline, clock)
                try:
                    root = top or start.resolve()
                except (OSError, RuntimeError):
                    continue
                if root not in roots:
                    roots.append(root)
            self._roots = tuple(roots)
        return self._roots


class _OutsideWorkspace(Exception):
    """A write names a directory that contains the session's workspace."""


def _check_expansion(
    directory: Path, workspaces: _Workspaces, deadline: float, clock: Callable[[], float]
) -> None:
    """Raise _OutsideWorkspace when expanding ``directory`` would walk around a workspace.

    A directory inside a workspace or any git work tree is listed by ``git ls-files``. A
    plain directory elsewhere is walked as before (a repository nested in it keeps its
    protection). A directory that contains a workspace (``/``, ``$HOME``, any ancestor) is
    never walked: the walk would cover the filesystem around the session, and the gate
    refuses it with that reason instead (witness: EIE CTO session_01FYrDGXxmuAZbwsn2XV6M1m,
    ``coding-binding-gate-rglob-root``: ``rglob`` over ``/`` met ``/proc/1/cwd`` and the
    hook crashed; the jq ``//`` that named ``/`` is no longer a word, see _tolerant_words)."""
    try:
        resolved = directory.resolve()
        starts = [start.resolve() for start in workspaces.starts]
    except (OSError, RuntimeError):
        return
    if any(resolved == start or start in resolved.parents for start in starts):
        return
    for root in workspaces.roots(deadline, clock):
        if resolved == root or root in resolved.parents:
            return
        if resolved in root.parents:
            raise _OutsideWorkspace(
                f"{directory} contains the workspace {root}; the gate never walks the "
                "filesystem around a workspace"
            )


def _is_directory(path: Path) -> bool:
    """``path.is_dir()``, where a path the hook may not stat is not a directory it expands.

    ``Path.is_dir`` raises PermissionError on Python < 3.14 for a link such as
    ``/proc/1/cwd``; the word is then still judged as a path name."""
    try:
        return path.is_dir()
    except OSError:
        return False


def _budget_denial(subject: str, detail: str, budget_s: float) -> Decision:
    return Decision(
        False,
        f"deciding whether this command writes an auditor-authored test under {subject} did "
        f"not finish within the {budget_s:g}s decision budget ({detail}); it is refused "
        f"fail-closed. Name the files instead of the directory. {ROLE_LAW}.",
    )


#: Programs whose file arguments, upstream of `| xargs <writer>`, become that writer's paths.
_LIST_SOURCES = frozenset({"cat", "head", "tail", "sort", "uniq", "tac"})
#: Bytes read from one list file feeding `xargs`; a longer file is judged on its head.
_LIST_READ_BYTES = 65536


#: `cd <absolute dir> &&` opening a command: the directory every later segment runs from.
_LEADING_CD = re.compile(r"\A\s*(?:cd|pushd)\s+(?P<dir>/[^\s;&|<>$`'\"\\()*?\[\]{}~]+)\s*&&")
#: Anything that can take a command back to the directory it started in.
_RETURNS_TO_START = re.compile(r"\bcd\s+-(?:\s|$|;|&|\|)|\bpopd\b|OLDPWD|\bcd\s*(?:$|;|&|\|)")


def _leading_cd(command: str) -> Path | None:
    """The directory a command opens with `cd <absolute dir> &&` into, else None.

    Only a literal absolute directory that exists, only when every later command is chained
    with `&&`, and only when nothing can return to the starting directory (`cd -`, `popd`,
    `OLDPWD`, a bare `cd`); otherwise the hook's cwd stays judged too (fail closed).
    """
    match = _LEADING_CD.match(command)
    if match is None:
        return None
    rest = command[match.end() :]
    # Only `&&` chains: after `;`, `||`, a newline or `&` a later command runs even when
    # the cd failed, in the starting directory.
    if _RETURNS_TO_START.search(rest) or re.search(r";|\|\||\n|(?<!&)&(?!&)", rest):
        return None
    target = Path(os.path.normpath(match.group("dir")))
    return target if _is_directory(target) else None


def _cd_targets(words: list[str], cwds: list[Path], variables: dict[str, list[str]]) -> list[Path]:
    """Directories a ``cd`` / ``pushd`` segment can move to, from each known cwd."""
    command = _command_words(list(words))
    if not command or Path(command[0]).name not in {"cd", "pushd"}:
        return []
    args = [word for word in command[1:] if not word.startswith("-")]
    if not args:
        return [Path.home()]
    targets: list[Path] = []
    for token in _expand_word(os.path.expanduser(args[0]), variables, cwds[0]):
        if not token:
            continue
        path = Path(token)
        bases = [path] if path.is_absolute() else [base / path for base in cwds]
        targets.extend(Path(os.path.normpath(base)) for base in bases)
    return targets


def _input_files(segment: str) -> list[str]:
    """Files a segment reads on stdin through ``< file`` (not ``<<``, ``<<<`` or ``<(``)."""
    lexer = shlex.shlex(segment, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = "#"
    try:
        tokens = list(lexer)
    except ValueError:
        return [m.group(1) for m in re.finditer(r"(?<![<\d])<\s*([^\s;&|<>()]+)", segment)]
    return [
        tokens[index + 1]
        for index, token in enumerate(tokens[:-1])
        if token == "<" and tokens[index + 1] not in {"(", "<"}
    ]


def _xargs_input_decision(
    segment: str,
    judged: list[tuple[str, str | None]],
    here: Path,
    roles: Any,
    variables: dict[str, list[str]],
    deadline: float,
    clock: Callable[[], float],
) -> Decision | None:
    """Refuse `xargs <writer>` fed a list file that names an auditor-authored test.

    The paths `xargs rm < list.txt` (or `cat list.txt | xargs rm`) deletes are the lines of
    the file, which the command text never shows. Each such file is read (its first
    ``_LIST_READ_BYTES``) and its test-shaped entries are judged as write targets.
    """
    sources = list(_input_files(segment))
    for other, _stdin in judged:
        try:
            words = _command_words(shlex.split(other, comments=True))
        except ValueError:
            continue
        if words and Path(words[0]).name in _LIST_SOURCES:
            sources.extend(word for word in words[1:] if not word.startswith("-"))
    named: list[Path] = []
    for raw in sources:
        for token in _expand_word(raw, variables, here):
            if not token:
                continue
            path = Path(token) if Path(token).is_absolute() else here / token
            try:
                with path.open("rb") as handle:
                    text = handle.read(_LIST_READ_BYTES).decode("utf-8", errors="replace")
            except OSError:
                continue
            for entry in text.split():
                if roles.is_test_path(entry):
                    named.append(Path(entry) if Path(entry).is_absolute() else here / entry)
    if not named:
        return None
    subject = ", ".join(str(path) for path in named[:3])
    try:
        protected = roles.auditor_authored_paths(named, deadline=deadline, clock=clock)
    except roles.AuthorshipBudgetExceeded as exc:
        return _budget_denial(subject, str(exc), BASH_DECISION_BUDGET_S)
    except roles.AuthorshipUnknown as exc:
        return Decision(
            False,
            f"cannot tell whether {subject}, which this command hands to xargs, is "
            f"auditor-authored ({exc}); it is refused. {ROLE_LAW}.",
        )
    if protected:
        return Decision(
            False,
            f"{protected[0]} is auditor-authored; this command hands it to xargs to change "
            f"({segment.strip()[:120]!r}). A builder never edits, moves or deletes the "
            f"auditor's tests. {ROLE_LAW}.",
        )
    return None


def bash_auditor_decision(
    command: str,
    cwd: Path,
    role: str | None,
    roles: Any,
    *,
    budget_s: float = BASH_DECISION_BUDGET_S,
    clock: Callable[[], float] = time.monotonic,
) -> Decision:
    """Refuse a non-auditor Bash segment that names an auditor-authored file and writes.

    Each segment is classified before anything is named. A read or navigation segment
    (``cd``, ``cat``, ``git log``, ``git fetch``...) writes only its redirection targets, so
    only those are judged: no directory is expanded and no per-file git runs. A write segment
    is judged on every path, directory, quoted string and patch it names. The whole decision
    runs within ``budget_s``; running out refuses with a reason naming the budget.
    """
    if role == roles.ROLE_AUDITOR or not command.strip():
        return Decision(True, "no auditor-authored write in this command")
    # The interpreter-program heuristic (_PROGRAM_WRITES: a test path an interpreter program
    # merely mentions next to any process or IO call counts as written) is the builder's
    # guard. A CTO does not code; its `python - <<EOF` status, launch-spec and receipt
    # programs mention test paths as data and were refused (witness: master CTO
    # session_01FYrDGZqNxLcMEnYvoD6VhW, binding-gate-launch-spec-false-positive; ~7 refused
    # CTO commands in l9c relayed by session_01FYrDGW2Q8cMDHfRpVvLxCH). A CTO's explicit
    # writes (redirections, rm/mv/cp/sed -i, patches) to an auditor-authored test are still
    # judged and refused below.
    judge_programs = role != roles.ROLE_CTO
    deadline = clock() + budget_s
    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return Decision(
            False,
            f"this command nests shell command strings deeper than {_MAX_COMMAND_DEPTH}; the "
            f"gate cannot tell what it writes and refuses it (fail closed). {ROLE_LAW}.",
        )
    # `… | xargs rm` writes paths another segment prints: when any segment hands its stdin
    # to a program that writes its arguments, every segment's paths are write targets.
    feeds_writer = any(_xargs_writes(segment) for segment, _stdin in judged)
    variables = _command_variables(judged, cwd)
    # Every directory the command `cd`s into before a segment: a relative path after
    # `cd tests &&` names a file there. Judged against each (over-approximation, fail closed).
    # A command that opens with `cd <absolute dir> &&` runs nothing else when that cd fails,
    # so its own cwd is that directory and the hook's cwd is not one it can write relative
    # paths in (witness: relative paths judged against the hook cwd, relayed by
    # session_01FYrDGW2Q8cMDHfRpVvLxCH for PR-G). Kept when the command can return there.
    leading = _leading_cd(command)
    cwds: list[Path] = [leading or cwd]
    workspaces = _Workspaces([cwd] + ([leading] if leading is not None else []))

    def judge(
        segment: str, stdin: str | None, words: list[str], loose: bool, here: Path
    ) -> Decision | None:
        under_directories: list[Path] = []
        if (
            not loose
            and not feeds_writer
            and (
                _segment_reads(words)
                or not (_writes_arguments(words) or _patch_argument(words) is not None)
            )
            and not (stdin is not None and _applies_patch(words))
        ):
            # Its arguments are not written: only redirections, and the program text an
            # interpreter runs, can name a write target (G7g, #1487).
            named = _redirected_test_paths(segment, here, roles, variables)
            if judge_programs:
                named.extend(
                    path
                    for path in _interpreter_test_paths(words, stdin, here, roles)
                    if path not in named
                )
        else:
            narrowed = None if loose else _narrowed_writes(words, here, variables)
            write_words, write_here, keep = narrowed or (words, here, None)
            try:
                named, under_directories = _named_test_paths(
                    segment,
                    write_words,
                    write_here,
                    roles,
                    deadline,
                    clock,
                    stdin=stdin,
                    loose=loose,
                    variables=variables,
                    programs=judge_programs,
                    workspaces=workspaces,
                )
                if keep is not None:
                    under_directories = [path for path in under_directories if keep(path)]
                named.extend(
                    path
                    for path in _redirected_test_paths(segment, here, roles, variables)
                    if path not in named
                )
            except _BudgetSpent as exc:
                return _budget_denial(exc.subject, exc.detail, budget_s)
            except roles.AuthorshipUnknown as exc:
                return Decision(
                    False,
                    f"cannot tell whether a directory this command names holds auditor-authored "
                    f"tests ({exc}); this command writes there and is refused. {ROLE_LAW}.",
                )
        protected_paths = list(under_directories)
        if named and not protected_paths:
            subject = ", ".join(str(path) for path in named[:3])
            try:
                protected_paths = roles.auditor_authored_paths(
                    named, deadline=deadline, clock=clock
                )
            except roles.AuthorshipBudgetExceeded as exc:
                return _budget_denial(subject, str(exc), budget_s)
            except roles.AuthorshipUnknown as exc:
                return Decision(
                    False,
                    f"cannot tell whether {subject} is auditor-authored ({exc}); this command "
                    f"writes near it and is refused. {ROLE_LAW}.",
                )
        if protected_paths:
            return Decision(
                False,
                f"{protected_paths[0]} is auditor-authored; this command changes it "
                f"({segment.strip()[:120]!r}). A builder never edits, moves or deletes the "
                f"auditor's tests; reads "
                f"(cat, pytest, git diff/log/show) are allowed. {ROLE_LAW}.",
            )
        return None

    for segment, stdin in judged:
        loose = False
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            # Quoting the shell parser could not close: judge every word and every
            # test-shaped run of the raw text (fail closed), with quoted runs kept whole.
            words = _tolerant_words(segment)
            loose = True
        for here in list(cwds):
            verdict = judge(segment, stdin, words, loose, here)
            if verdict is None and feeds_writer and _xargs_writes(segment):
                verdict = _xargs_input_decision(
                    segment, judged, here, roles, variables, deadline, clock
                )
            if verdict is not None:
                return verdict
        for target in _cd_targets(words, cwds, variables):
            if target not in cwds:
                cwds.append(target)
    return Decision(True, "no auditor-authored write in this command")


def evaluate(
    tool_name: str,
    tool_input: Any,
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    reverify_fn: Reverify = reverify,
    session_id: str | None = None,
    is_child: Callable[[str | None], bool] | None = None,
    role_of: Callable[[str | None], str | None] | None = None,
) -> Decision:
    env = os.environ if env is None else env
    if tool_name not in MUTATING_TOOLS and tool_name != "Bash":
        return Decision(True, "not a file mutation")
    breakglass = _meaningful(env.get(BREAKGLASS_ENV))
    if breakglass:
        return Decision(True, f"operator breakglass: {breakglass}")
    roles = _session_role()
    role = (role_of or roles.role_of)(session_id)

    if tool_name == "Bash":
        command = tool_input.get("command") if isinstance(tool_input, dict) else None
        grant_write = cto_grant_file_bash_decision(str(command or ""), cwd, role, roles)
        if grant_write is not None:
            return grant_write
        return bash_auditor_decision(str(command or ""), cwd, role, roles)

    target = mutated_path(tool_name, tool_input)
    anchor = target if target is not None else cwd
    if not anchor.is_absolute():
        anchor = cwd / anchor
    if target is not None:
        own_ids = (session_id or "", roles.remote_session_id())
        ruling = role_scope_decision(anchor, role, roles, cwd, own_ids) or auditor_file_decision(
            tool_name, tool_input, anchor, role, roles
        )
        if ruling is not None and not ruling.allow:
            return ruling
    child_probe = is_child if is_child is not None else roles.is_child
    if child_probe(session_id):
        child = child_mode_decision(anchor, target, session_id)
        if not child.allow:
            return child

    run_path = locate_run(anchor.parent if target is not None else anchor)
    if run_path is None:
        return Decision(True, "no active coding-agent run")
    run_dir = run_path.parent
    run_hint = REBIND_HINT.format(record=run_dir / RECORD_FILE, run=run_path)

    reauthorized = _meaningful(env.get(REAUTHORIZED_ENV))
    if reauthorized:
        return Decision(
            True,
            "the operator recorded the user's explicit reauthorization of this run with the "
            f"binding Unknown ({REAUTHORIZED_ENV}); the receipt must carry it verbatim",
            run=str(run_path),
        )

    if target is not None:
        try:
            anchor.resolve().relative_to(run_dir.resolve())
            return Decision(
                False,
                f"{run_dir} holds the run state of an active coding-agent run; the binding record "
                "is the verifier's own output and the run is closed by deleting run.json, neither "
                f"through a file tool. {SKILL_LAW}.",
                run=str(run_path),
            )
        except ValueError:
            pass

    try:
        run = _load(run_path)
    except (OSError, ValueError) as exc:
        return Decision(
            False,
            f"{run_path} is unreadable ({exc}); a coding-agent run is active but its state is "
            f"Unknown. {SKILL_LAW}. Rewrite it from intake or remove it if no run is active.",
            run=str(run_path),
        )
    if not isinstance(run, dict) or run.get("schema") != RUN_SCHEMA:
        return Decision(
            False,
            f"{run_path} is not {RUN_SCHEMA}; the active coding-agent run has no valid state. "
            f"{SKILL_LAW}. Rewrite it from intake or remove it if no run is active.",
            run=str(run_path),
        )

    record_rel = run.get("binding_record") or RECORD_FILE
    record_path = (run_dir / str(record_rel)).resolve()
    try:
        record = _load(record_path)
    except (OSError, ValueError) as exc:
        return Decision(
            False,
            f"no verified canonical binding for the active coding-agent run ({record_path}: "
            f"{exc}). {SKILL_LAW}. {run_hint}",
            run=str(run_path),
        )
    if not isinstance(record, dict):
        return Decision(
            False, f"{record_path} is not a binding record. {run_hint}", run=str(run_path)
        )
    status = record.get("status")
    verifier_name = str(record.get("verifier", ""))
    if status not in BOUND_STATUSES or not verifier_name.startswith(VERIFIER_PREFIX):
        reason = record.get("reason")
        return Decision(
            False,
            f"the active coding-agent run's canonical binding is {status or 'absent'}"
            f"{f' ({reason})' if reason else ''}, not BOUND or CURRENT from {VERIFIER_PREFIX}*. "
            f"{SKILL_LAW}. {run_hint}",
            run=str(run_path),
        )

    bundle_field = record.get("bundle")
    authority_field = record.get("authority_root")
    bundle_raw = bundle_field.get("path") if isinstance(bundle_field, dict) else None
    revision = authority_field.get("revision") if isinstance(authority_field, dict) else None
    if not bundle_raw or not isinstance(revision, str) or len(revision) != 40:
        return Decision(
            False,
            f"{record_path} is not a bundle-bound record (no bundle path or pinned revision), so "
            f"it cannot be re-verified. {run_hint}",
            run=str(run_path),
        )
    workspace = run_dir.parent.parent
    bundle = Path(str(bundle_raw))
    if not bundle.is_absolute():
        bundle = workspace / bundle
    authority_raw = run.get("authority_root")
    if not isinstance(authority_raw, str) or not authority_raw.strip():
        return Decision(
            False,
            f"{run_path} names no authority_root, so the binding cannot be re-verified. {run_hint}",
            run=str(run_path),
        )
    authority_root = Path(authority_raw)
    if not authority_root.is_absolute():
        authority_root = workspace / authority_root
    if not authority_root.is_dir():
        return Decision(
            False,
            f"authority_root {authority_root} is not a directory; the binding's authority is not "
            f"observable. {run_hint}",
            run=str(run_path),
        )

    verdict = reverify_fn(
        record_path=record_path,
        bundle=bundle,
        authority_root=authority_root,
        revision=revision,
    )
    live = verdict.get("status")
    if live == "CURRENT":
        return Decision(
            True,
            f"canonical binding CURRENT (re-verified: {verdict.get('reason')})",
            run=str(run_path),
        )
    detail = {k: v for k, v in verdict.items() if k not in {"status", "reason", "verifier"}}
    return Decision(
        False,
        f"the active coding-agent run's canonical binding did not re-verify: {live or 'Unknown'} "
        f"{verdict.get('reason') or ''} {json.dumps(detail, sort_keys=True)[:300]}. "
        f"{SKILL_LAW}. {run_hint}",
        run=str(run_path),
    )


def _deny(reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"coding-agent binding gate: {reason}",
                }
            }
        )
    )


def main(stdin: Any = None) -> int:
    try:
        event = json.load(stdin or sys.stdin)
    except (json.JSONDecodeError, ValueError) as exc:
        _deny(
            f"the PreToolUse event is not JSON ({exc}); a gate that cannot read its event cannot "
            f"evaluate it. Operator override: {BREAKGLASS_ENV}=<reason>."
        )
        return 0
    if not isinstance(event, dict):
        _deny(
            "the PreToolUse event is not an object; a gate that cannot read its event cannot "
            f"evaluate it. Operator override: {BREAKGLASS_ENV}=<reason>."
        )
        return 0
    cwd_raw = str(event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    decision = evaluate(
        str(event.get("tool_name", "")),
        event.get("tool_input") or {},
        cwd=Path(cwd_raw),
        session_id=str(event.get("session_id") or "") or None,
    )
    if not decision.allow:
        _deny(decision.reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
