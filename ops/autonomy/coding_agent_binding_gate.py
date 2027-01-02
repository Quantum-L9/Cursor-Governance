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
* An ``auditor`` writes only test paths (``tests/**``, ``**/tests/**``, ``**/test_*.py``). Its
  shell commands are judged by what they write, with the check a CTO's commands get
  (``auditor_bash_write_decision``), and may also write its evidence: its own session
  scratchpad, with the throwaway clones and copies in it, and ``.l9/**``.
* A registered ``cto`` writes only ``.l9/**`` (never ``.l9/cto-mode/campaign.json``), its own
  end-session briefs, and the paths its registered master granted it in the committed
  ``docs/campaigns/<campaign>/cto-grants.json`` at ``origin/main``.

Operator breakglass (human/ops only, a reason, never a bare flag):
``L9_CODING_BINDING_AUTHORIZED=<reason>``.
"""

from __future__ import annotations

import email
import email.header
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
    result = _resulting_bytes(tool_name, tool_input, path)
    try:
        preserved = roles.preserves_auditor_tests(path, result)
    except roles.AuthorshipUnknown:
        preserved = False
    if preserved:
        return Decision(
            True, f"the auditor's tests in {path} stay byte-identical (whole file or sections)"
        )
    who = role or "an unregistered session"
    return Decision(
        False,
        f"{path} is auditor-authored ({roles.AUDITOR_TRAILER} commit or "
        f"{roles.AUDITOR_MARKER} marker); {who} may not change the auditor's tests. A builder "
        f"never edits, moves or deletes them: fix the code until they pass, or raise a "
        f"CTO-QUESTION if a test is wrong. Allowed: a byte-identical apply of the newest "
        f"auditor commit, or, when that commit fences its tests in AUDITOR-SECTION "
        f"BEGIN/END lines, a change that leaves every section byte-identical. {ROLE_LAW}.",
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
    leading = _leading_cd(command, cwd)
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


def _valid_grant_document(document: Any, campaign: str) -> bool:
    """The closed ``l9.cto-grants/v1`` shape for ``campaign`` (cto-grants.schema.json): the
    three header keys, valid grants, and an optional ``auditors`` list of valid entries
    (AUD-PATCH-ROUTE). Anything else, including a malformed ``auditors`` list, is invalid."""
    return (
        isinstance(document, dict)
        and {"schema", "campaign", "grants"} <= set(document)
        and set(document) <= {"schema", "campaign", "grants", "auditors"}
        and document["schema"] == CTO_GRANTS_SCHEMA
        and document["campaign"] == campaign
        and isinstance(document["grants"], list)
        and all(_valid_grant(entry) for entry in document["grants"])
        and isinstance(document.get("auditors", []), list)
        and all(_valid_auditor(entry) for entry in document.get("auditors", []))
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
    # nosemgrep: l9.baseline.python.broad-except -- no grant (fail closed)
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
    if not _valid_grant_document(document, campaign):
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


def _own_brief_directory(rel: str, session_ids: tuple[str, ...]) -> bool:
    """True for exactly this session's own end-session briefs directory (B5).

    Only ``mkdir`` may name it: creating the directory was refused while every file in it
    was admitted. A file write naming the directory path itself stays refused (it would
    replace the directory), as does another session's directory and the shared parent."""
    prefix = END_SESSION_BRIEFS + "/"
    if not rel.startswith(prefix):
        return False
    owner = rel[len(prefix) :]
    return bool(owner) and "/" not in owner and owner in {sid for sid in session_ids if sid}


def role_scope_decision(
    path: Path,
    role: str | None,
    roles: Any,
    cwd: Path,
    session_ids: tuple[str, ...] = (),
) -> Decision | None:
    """Where an auditor or a registered CTO may write at all (None = no ruling)."""
    if in_claim_store(path):
        return Decision(
            False,
            f"{path} is in the scratchpad claim store; only the binding gate writes it, so no "
            "session may (audit #1828 F1: a forged or deleted claim would hand one session "
            "another's scratchpad).",
        )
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


#: ``git branch`` options that create, delete, rename, copy or reconfigure a branch.
_GIT_BRANCH_WRITES = frozenset(
    {
        "-d",
        "-D",
        "--delete",
        "-m",
        "-M",
        "--move",
        "-c",
        "-C",
        "--copy",
        "-f",
        "--force",
        "-u",
        "--set-upstream-to",
        "--unset-upstream",
        "--edit-description",
        "-t",
        "--track",
        "--no-track",
        "--create-reflog",
    }
)
#: ``git branch`` options that only list.
_GIT_BRANCH_LISTS = frozenset({"--list", "-l", "--show-current"})
#: ``git config`` options and verbs that only read.
_GIT_CONFIG_READS = frozenset(
    {
        "--get",
        "--get-all",
        "--get-regexp",
        "--get-urlmatch",
        "--get-color",
        "--get-colorbool",
        "--list",
        "-l",
        "get",
        "list",
    }
)
#: ``git config`` options and verbs that write a configuration file.
_GIT_CONFIG_WRITES = frozenset(
    {
        "--add",
        "--unset",
        "--unset-all",
        "--replace-all",
        "--rename-section",
        "--remove-section",
        "-e",
        "--edit",
        "set",
        "unset",
        "rename-section",
        "remove-section",
        "edit",
    }
)
#: ``git remote`` subcommands that only read.
_GIT_REMOTE_READS = frozenset({"show", "get-url"})


#: Environment variables that make git run a program the command text does not show.
_GIT_PROGRAM_ENV = frozenset(
    {
        "GIT_PAGER",
        "PAGER",
        "GIT_EXTERNAL_DIFF",
        "GIT_EDITOR",
        "EDITOR",
        "VISUAL",
        "GIT_SEQUENCE_EDITOR",
        "GIT_SSH",
        "GIT_SSH_COMMAND",
        "GIT_ASKPASS",
        "SSH_ASKPASS",
        "GIT_EXEC_PATH",
        "GIT_CONFIG",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_SYSTEM",
        "LESSOPEN",
    }
)
#: ``-c <key>=<value>`` keys whose value git runs as a program (pager, external diff,
#: textconv, editor, ssh, credential helper, alias, filter or merge driver, hook path).
_GIT_PROGRAM_CONFIG = re.compile(
    r"pager|external|textconv|editor|command|helper|askpass|program|tool\.|driver|"
    r"filter\.|process|clean|smudge|fsmonitor|hookspath|alias\.|exec|gpg|sshcommand",
    re.IGNORECASE,
)
#: git verbs that write the file or directory named by ``-o``.
_GIT_DASH_O_OUTPUT = frozenset({"archive", "format-patch"})


def _git_side_effects(words: list[str]) -> tuple[list[str], str | None]:
    """(files a git command writes outside the work-tree verbs, reason it is undeterminable).

    Auditor round 6: a read verb can still write. ``--output=<f>`` (``diff``, ``log``,
    ``show``, ``format-patch``, ...), ``-o <f>`` (``archive``, ``format-patch``) and
    ``--output-directory`` name a file the command writes; ``format-patch`` without ``-o``
    or ``--stdout`` writes its patches into the current directory. A pager, external diff,
    editor or other program set through ``-c`` or the environment, ``--ext-diff`` and
    ``grep -O`` run a program the command does not show, so the target is undeterminable."""
    index = next(
        (i for i, word in enumerate(words) if Path(word).name == "git"),
        None,
    )
    if index is None:
        return [], None
    for word in words[:index]:
        name = word.split("=", 1)[0]
        if "=" in word and name in _GIT_PROGRAM_ENV:
            return [], f"{name} makes git run a program the command does not show"
    git = words[index:]
    base = ""  # the ``-C`` directory chain; relative output paths are relative to it
    position = 1
    while position < len(git):
        word = git[position]
        value: str | None = None
        if word in {"-c", "--config-env"} and position + 1 < len(git):
            value = git[position + 1]
            position += 2
        elif word.startswith(("--config-env=", "-c")) and word not in {"-c", "--config-env"}:
            value = word.split("=", 1)[1] if word.startswith("--") else word[2:]
            position += 1
        elif word.startswith("--exec-path="):
            return [], "--exec-path makes git run programs the command does not show"
        elif word in _GIT_VALUED:
            if word == "-C" and position + 1 < len(git):
                base = os.path.join(base, git[position + 1])
            position += 2
            continue
        elif word.startswith("-"):
            position += 1
            continue
        else:
            break
        if value is not None and _GIT_PROGRAM_CONFIG.search(value.split("=", 1)[0]):
            return [], f"git -c {value.split('=', 1)[0]} runs a program the command does not show"
    verb = _git_verb(git)
    if verb is None:
        return [], None
    args = git[git.index(verb) + 1 :]
    targets: list[str] = []
    for at, word in enumerate(args):
        following = args[at + 1] if at + 1 < len(args) else None
        if word == "--":
            break
        if word.startswith(("--output=", "--output-directory=")):
            targets.append(word.split("=", 1)[1])
        elif word in {"--output", "--output-directory"} and following is not None:
            targets.append(following)
        elif verb in _GIT_DASH_O_OUTPUT and word == "-o" and following is not None:
            targets.append(following)
        elif verb in _GIT_DASH_O_OUTPUT and word.startswith("-o") and len(word) > 2:
            targets.append(word[2:])
        elif word == "--ext-diff" and "--no-ext-diff" not in args[at + 1 :]:
            return targets, "--ext-diff runs an external diff program the command does not show"
        elif verb == "grep" and (
            word in {"-O", "--open-files-in-pager"} or word.startswith("--open-files-in-pager=")
        ):
            return targets, "git grep -O runs a pager the command does not show"
    if verb == "format-patch" and not targets and "--stdout" not in args:
        return targets, "git format-patch writes patch files into the current directory"
    return [os.path.join(base, target) if base else target for target in targets], None


def _git_read_only(words: list[str]) -> bool:
    """True when a git command only reads (GATE-FX-R): it writes no work-tree file, no ref,
    no branch and no configuration, so it is allowed for every role.

    The read-only forms are the ``_GIT_READS`` verbs (``status``, ``log``, ``diff``,
    ``show``, ``rev-parse``, ``ls-files``, ``cat-file``, ...), ``worktree list``, ``branch``
    listing (``--list``/``-l``/``--show-current``, or no operand), ``remote`` (bare, ``-v``,
    ``show``, ``get-url``) and ``config --get``/``--list``. A form that also carries a write
    option (``branch -l -D x``, ``config --get --unset``) is not read-only and keeps its
    classification; so does every verb not named here. So does a form that writes a file or
    runs a program through an output option, ``-c`` or the environment (``_git_side_effects``,
    auditor round 6: ``git diff --output=<f>``, ``GIT_PAGER=… git log``)."""
    targets, opaque = _git_side_effects(list(words))
    if targets or opaque:
        return False
    words = _command_words(list(words))
    if not words or Path(words[0]).name != "git":
        return False
    verb = _git_verb(words)
    if verb is None:
        return False
    args = words[words.index(verb) + 1 :]
    if verb in _GIT_READS:
        return True
    if verb == "worktree":
        return bool(args) and args[0] == "list"
    if verb == "branch":
        if _GIT_BRANCH_WRITES.intersection(args):
            return False
        operands = [word for word in args if not word.startswith("-")]
        return bool(_GIT_BRANCH_LISTS.intersection(args)) or not operands
    if verb == "remote":
        operands = [word for word in args if not word.startswith("-")]
        if not operands:
            return all(word in {"-v", "--verbose"} for word in args)
        return operands[0] in _GIT_REMOTE_READS
    if verb == "config":
        if _GIT_CONFIG_WRITES.intersection(args):
            return False
        return bool(_GIT_CONFIG_READS.intersection(args))
    return False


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
        return _git_read_only(words) or _git_verb(words) in _GIT_NO_WORKTREE_WRITE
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
        # A read-only form of a writing verb (``worktree list``) names no write target, so
        # its ``-C`` directory is never judged as one (GATE-FX-R).
        return _git_verb(words) in _GIT_WORKTREE_WRITERS and not _git_read_only(words)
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
    reads on stdin (``git apply <<'EOF'``). A patch that is only read changes nothing:
    ``git apply --check`` / ``--stat`` / ``--numstat`` / ``--summary`` without ``--apply``,
    and ``patch --dry-run`` (#1679: a builder's ``git apply --check`` of a patch touching
    an auditor test was refused as a write to it)."""
    command = _command_words(list(words))
    program = Path(command[0]).name if command else ""
    if program == "git" and _git_verb(command) == "apply":
        if _GIT_APPLY_READS.intersection(command) and not any(
            _spells_apply(word) for word in command
        ):
            return []
    if program == "patch" and "--dry-run" in command:
        return []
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
        try:
            preserved = post is not None and roles.preserves_auditor_tests(path, post.encode())
        except roles.AuthorshipUnknown:
            preserved = False
        if not preserved:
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


#: `cd <literal dir> &&` opening a command: the directory every later segment runs from.
_LEADING_CD = re.compile(r"\A\s*(?:cd|pushd)\s+(?P<dir>(?!-)[^\s;&|<>$`'\"\\()*?\[\]{}~]+)\s*&&")
#: Anything that can take a command back to the directory it started in.
_RETURNS_TO_START = re.compile(r"\bcd\s+-(?:\s|$|;|&|\|)|\bpopd\b|OLDPWD|\bcd\s*(?:$|;|&|\|)")


def _leading_cd(command: str, cwd: Path | None = None) -> Path | None:
    """The directory a command opens with `cd <dir> &&` into, else None.

    Only a literal directory that exists, only when every later command is chained with
    `&&`, and only when nothing can return to the starting directory (`cd -`, `popd`,
    `OLDPWD`, a bare `cd`); otherwise the hook's cwd stays judged too (fail closed). A
    relative directory is resolved against ``cwd``, the directory the shell starts in, as
    `cd` resolves it (lexically: `..` steps back up the path as written); without ``cwd``
    only an absolute directory counts. Witness (lane GATE-EFFECT): a CTO's relative
    `cd <briefs dir> && cat a b > PE-HARDEN.md` was judged as writing
    `<hook cwd>/PE-HARDEN.md` and refused, though after `&&` the `cat` runs only inside
    the directory the `cd` entered.
    """
    match = _LEADING_CD.match(command)
    if match is None:
        return None
    rest = command[match.end() :]
    # Only `&&` chains: after `;`, `||`, a newline or `&` a later command runs even when
    # the cd failed, in the starting directory. The `&` of a redirection (`2>&1`, `>&2`,
    # `&>file`) is not a background job (lane GATE-EFFECT witness).
    if _RETURNS_TO_START.search(rest) or re.search(r";|\|\||\n|(?<![&<>])&(?![&>])", rest):
        return None
    written = Path(match.group("dir"))
    if not written.is_absolute():
        if cwd is None:
            return None
        written = cwd / written
    target = Path(os.path.normpath(written))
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
    accepted_auditor_paths: set[str] | frozenset[str] = frozenset(),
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
    leading = _leading_cd(command, cwd)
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
        if accepted_auditor_paths and (_applies_patch(words) or _git_verb(words) == "cherry-pick"):
            # AUD-PATCH-ROUTE: a verified auditor commit applied by `git am` / cherry-pick
            # changes the auditor's tests as the auditor (auditor_patch_route_decision).
            protected_paths = [
                path
                for path in protected_paths
                if roles.scope_path(path) not in accepted_auditor_paths
            ]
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


# --- the auditor trailer is the auditor's alone (AUD-PATCH-ROUTE) ----------------------------
#
# ``session_role.auditor_commits`` makes any commit carrying ``L9-Session-Role: auditor`` an
# auditor commit, and the newest one is the baseline a builder must stay byte-identical to.
# A non-auditor session that writes that trailer into a commit message therefore moves the
# baseline itself. Every commit-creating git form whose message the command shows is judged;
# one whose message the gate cannot read is refused when the role is not the auditor.

_COMMIT_MESSAGE_OPTIONS = frozenset({"-m", "--message"})
_COMMIT_FILE_OPTIONS = frozenset({"-F", "--file"})
_COMMIT_REUSE_OPTIONS = frozenset({"-C", "-c", "--reuse-message", "--reedit-message"})
_TRAILER_WORD = re.compile(r"(?i)^\s*L9-Session-Role\s*[:=]\s*auditor\s*$")


def _option_values(args: list[str], names: frozenset[str]) -> list[str]:
    """Values of ``--name v``, ``--name=v``, ``-n v``, ``-nv`` and a short cluster
    (``-am msg``, ``-amsg``: git reads the rest of the cluster, or the next word, as the value
    of the first valued letter)."""
    letters = {name[1] for name in names if len(name) == 2}
    values: list[str] = []
    for index, word in enumerate(args):
        if word == "--":
            break
        following = args[index + 1] if index + 1 < len(args) else None
        if word in names:
            if following is not None:
                values.append(following)
            continue
        if word.startswith("--"):
            values.extend(word.split("=", 1)[1] for name in names if word.startswith(name + "="))
            continue
        if word.startswith("-") and len(word) > 2:
            for at, letter in enumerate(word[1:], start=1):
                if letter in letters:
                    rest = word[at + 1 :]
                    if rest:
                        values.append(rest)
                    elif following is not None:
                        values.append(following)
                    break
    return values


def _commit_message(verb: str, args: list[str], stdin: str | None, repo: Path) -> str | None:
    """The message a ``git commit``/``commit-tree`` creates, as far as the command shows it.

    Returns None when part of the message comes from somewhere the gate cannot read."""
    parts = list(_option_values(args, _COMMIT_MESSAGE_OPTIONS))
    for name in _option_values(args, _COMMIT_FILE_OPTIONS):
        if name == "-":
            if stdin is None:
                return None
            parts.append(stdin)
            continue
        source = Path(os.path.expanduser(name))
        try:
            parts.append((source if source.is_absolute() else repo / source).read_text("utf-8"))
        except (OSError, UnicodeDecodeError):
            return None
    reused = list(_option_values(args, _COMMIT_REUSE_OPTIONS))
    if verb == "commit" and "--amend" in args and not parts and not reused:
        reused.append("HEAD")
    if verb == "commit" and not parts and not reused:
        # `git commit --no-edit` during a merge, cherry-pick or squash takes the message git
        # prepared in the git directory, which any process can rewrite (auditor round 3).
        prepared = _prepared_messages(repo, ("MERGE_MSG", "SQUASH_MSG"))
        if prepared is None:
            return None
        parts.extend(prepared)
    for revision in reused:
        proc = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%B", revision, "--"],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return None
        parts.append(proc.stdout.decode("utf-8", errors="replace"))
    # `$'…'` escapes the shell decodes before git sees the message (shlex keeps them).
    decoded = [part.replace("\\n", "\n").replace("\\t", "\t") for part in parts]
    return "\n\n".join(part.strip("\n") for part in decoded)


def auditor_trailer_forge_decision(
    command: str,
    cwd: Path,
    role: str | None,
    roles: Any,
    *,
    chain: Callable[[str, Path], Decision | None] | None = None,
) -> Decision | None:
    """Refuse a non-auditor commit that carries the auditor trailer (None = no ruling).

    ``chain`` judges a command git runs later on the session's behalf (a stopped rebase's
    `exec` step); ``evaluate`` passes the whole Bash chain, and a direct call judges it with
    this function alone."""
    if role == roles.ROLE_AUDITOR or "git" not in command:
        return None
    if chain is None:

        def chain(inner: str, where: Path) -> Decision | None:
            return auditor_trailer_forge_decision(inner, where, role, roles)

    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return None  # bash_auditor_decision refuses an over-deep command itself
    here = _leading_cd(command, cwd) or cwd
    who = role or "an unregistered session"
    # An editor the command sets anywhere (`export GIT_EDITOR=…; git commit`) writes the
    # message of every later commit it opens (auditor round 1, D1).
    assigned = [_unquote(value) for value in _EDITOR_ASSIGNMENT.findall(command)]
    editor_set = any(value not in _NOOP_EDITORS for value in assigned)
    for segment, stdin in judged:
        try:
            raw = shlex.split(segment, comments=True)
        except ValueError:
            continue
        words = _peel_launchers(raw)
        if not words or Path(words[0]).name != "git":
            continue
        verb = _git_verb(words)
        if verb in _OBJECT_WRITERS:
            ruling = _object_write_decision(verb, words, stdin, here, who, segment, roles)
            if ruling is not None:
                return ruling
            continue
        if verb in _HISTORY_MOVERS:
            # Auditor round 6: a trailered commit becomes the baseline by entering HEAD's
            # history, however it was made. Every command that moves HEAD or a branch is judged
            # on the commits it brings in.
            ruling = _history_entry_decision(
                verb, words, _segment_repo(words, verb, here), who, segment, roles, judged
            )
            if ruling is not None:
                return ruling
        if verb not in _COMMIT_CREATORS:
            continue
        if (
            stdin is None
            and any(word.startswith("<<") for word in raw)
            and any(
                body is not None and _heredoc_opener(other) == _heredoc_opener(segment)
                for other, body in judged
            )
        ):
            continue  # the parser's alternate read of a heredoc judged with its body
        args = words[words.index(verb) + 1 :]
        repo = here
        for index, word in enumerate(words[1:], start=1):
            if word == verb:
                break
            if word == "-C" and index + 1 < len(words):
                step = Path(os.path.expanduser(words[index + 1]))
                repo = step if step.is_absolute() else repo / step
        # A no-op editor (`GIT_EDITOR=true`) leaves the prepared message as it is; it is not a
        # program that writes one, so it is not an opaque side effect.
        visible = [word for word in raw if not _noop_editor_assignment(word)]
        _targets, opaque = _git_side_effects(visible)
        if opaque or (editor_set and _opens_editor(verb, args)):
            if opaque or verb != "fast-import":
                return _unreadable(who, segment, roles)
        if _resumes(verb, args):
            # Auditor round 4: a resume runs the steps git saved when the operation stopped
            # (a rebase todo, a sequencer list, the patches of an am). Those files are plain
            # files any process can rewrite, so the resume is judged on what they now say.
            ruling = _resume_decision(verb, repo, who, segment, roles, chain)
            if ruling is not None:
                return ruling
        if verb == "am":
            continue  # its patches are judged by auditor_patch_route_decision
        if verb in _CONTINUABLE and "--continue" in args:
            # Auditor round 3: `--continue` commits the message git prepared, through the
            # editor git resolves (`git config core.editor` included). Only a no-op editor
            # leaves the prepared message as written, and that message is then judged.
            if not _editor_is_noop(repo, command):
                return _unreadable(who, segment, roles)
            names = ("MERGE_MSG",) if verb != "rebase" else _REBASE_MESSAGES
            prepared = _prepared_messages(repo, names)
            if prepared is None:
                return _unreadable(who, segment, roles)
            if any(roles._carries_auditor_trailer(text.strip()) for text in prepared):
                return _forged(who, segment, roles)
            continue
        if verb == "rebase":
            # `--exec <cmd>` runs a command after each replayed commit: judge it as one.
            for program in _option_values(args, frozenset({"-x", "--exec"})):
                ruling = chain(program, here)
                if ruling is not None:
                    return ruling
            if {"-i", "--interactive"}.intersection(args) or "--edit-todo" in args:
                return _unreadable(who, segment, roles)
            continue
        if verb in {"revert", "cherry-pick"}:
            if {"-e", "--edit"}.intersection(args):
                return _unreadable(who, segment, roles)
            continue
        if verb in {"commit", "merge"} and _opens_editor(verb, args):
            return _unreadable(who, segment, roles)
        if verb == "fast-import":
            if stdin is None or roles.AUDITOR_TRAILER.split(":")[0].lower() in stdin.lower():
                return Decision(
                    False,
                    f"git fast-import writes commits whose messages {who} could set to the "
                    f"auditor trailer; it is refused unless its stream is shown and carries no "
                    f"{roles.AUDITOR_TRAILER!r}. {ROLE_LAW}.",
                )
            continue
        trailers = _option_values(args, frozenset({"--trailer"}))
        if any(_TRAILER_WORD.match(value) for value in trailers):
            return _forged(who, segment, roles)
        message = _commit_message(verb, args, stdin, repo)
        if message is None:
            return _unreadable(who, segment, roles)
        # `-m "$(cat f)"`, `-m "$M"`, a backtick: the message is made when the command runs.
        # Only text the shell expands is judged so: a `-m` value, and a heredoc on stdin whose
        # delimiter is unquoted. A message file, or a quoted heredoc, is read literally, so a
        # backtick in it is text (lane GATE-EFFECT witness: `git commit -F <file>` and
        # `git commit -F - <<'MSG'` refused for code spans in the message).
        expanded = list(_option_values(args, _COMMIT_MESSAGE_OPTIONS))
        if stdin is not None and not _LITERAL_HEREDOC.search(segment):
            expanded.append(stdin)
        if any(_RUNTIME_TEXT.search(part) for part in expanded):
            return _unreadable(who, segment, roles)
        if roles._carries_auditor_trailer(message):
            return _forged(who, segment, roles)
    return None


#: git commands that create a commit whose message the command can choose.
_COMMIT_CREATORS = frozenset(
    {"commit", "commit-tree", "merge", "rebase", "revert", "cherry-pick", "fast-import", "am"}
)
#: Options that resume a stopped operation from the state git saved.
_RESUME_OPTIONS = frozenset({"--continue", "--skip"})
#: Rebase todo commands, by every spelling git accepts.
_TODO_REPLAYS = frozenset({"pick", "p", "reword", "r", "edit", "e", "squash", "s", "fixup", "f"})
_TODO_EXEC = frozenset({"exec", "x"})
_TODO_MERGE = frozenset({"merge", "m"})
_TODO_INERT = frozenset(
    {"break", "b", "drop", "d", "label", "l", "reset", "t", "update-ref", "u", "noop"}
)
_MAIL_SHA = re.compile(r"^From ([0-9a-f]{40}) ", re.MULTILINE)


#: git plumbing that writes objects (auditor round 5). A commit object written this way
#: becomes history with no commit-creating verb (a fast-forward, `update-ref`), so the commit
#: is judged where its text enters the object store.
_OBJECT_WRITERS = frozenset({"hash-object", "replace", "unpack-objects", "index-pack"})


def _commit_object_message(text: str) -> str:
    """The message of a raw commit object: everything after its header's first blank line."""
    _header, _sep, message = text.partition("\n\n")
    return message


def _object_write_decision(
    verb: str,
    words: list[str],
    stdin: str | None,
    repo: Path,
    who: str,
    segment: str,
    roles: Any,
) -> Decision | None:
    """Judge git plumbing that writes objects, by the objects it writes (auditor round 5).

    * ``hash-object -w`` of type ``commit`` (``-t commit``, ``-tcommit``, ``--type=commit``)
      writes a commit object whose whole text the command chose. Each object it writes (its
      file arguments, ``--stdin`` from a heredoc or ``< file``) is read and judged on its
      message like a ``commit -m``. An object the command does not show (unseen stdin,
      ``--stdin-paths``, an unreadable file) is refused. Other types, and ``hash-object``
      without ``-w``, write no commit.
    * ``replace`` makes git show one object in place of another, so a forged commit could
      stand in for a real one. Only listing (``-l``/``--list``, no arguments) and deleting
      (``-d``/``--delete``) are allowed.
    * ``unpack-objects`` and ``index-pack`` write every object of a pack the gate cannot read.
      They are refused."""
    args = words[words.index(verb) + 1 :]
    if verb == "replace":
        if not args or {"-l", "--list", "-d", "--delete"}.intersection(args):
            return None
        return Decision(
            False,
            f"git replace makes git show one object in place of another "
            f"({segment.strip()[:80]!r}); "
            f"{who} could stand a forged {roles.AUDITOR_TRAILER!r} commit in for a real one. "
            f"{ROLE_LAW}.",
        )
    if verb in {"unpack-objects", "index-pack"}:
        return Decision(
            False,
            f"git {verb} writes every object of a pack the gate cannot read "
            f"({segment.strip()[:80]!r}); {who} may not write commits it cannot judge. "
            f"{ROLE_LAW}.",
        )
    if "-w" not in args:
        return None
    kinds = _option_values(args, frozenset({"-t", "--type"}))
    if kinds and all(kind != "commit" for kind in kinds):
        return None
    if not kinds:
        return None  # hash-object's type defaults to blob
    if "--stdin-paths" in args:
        return _unreadable(who, segment, roles)
    texts: list[str] = []
    valued = frozenset({"-t", "--type", "--path"})
    operands = [w for w in _non_options(args, valued) if w != "<"]
    redirect = None
    if "<" in words:
        at = words.index("<")
        redirect = words[at + 1] if at + 1 < len(words) else None
        operands = [w for w in operands if w != redirect]
    elif any(w.startswith("<") and not w.startswith("<<") for w in words):
        redirect = next(w[1:] for w in words if w.startswith("<") and not w.startswith("<<"))
    sources = list(operands)
    if "--stdin" in args:
        if stdin is not None:
            texts.append(stdin)
        elif redirect:
            sources.append(redirect)
        else:
            return _unreadable(who, segment, roles)
    for name in sources:
        path = Path(os.path.expanduser(name))
        text = _read(path if path.is_absolute() else repo / path)
        if text is None:
            return _unreadable(who, segment, roles)
        texts.append(text)
    if not texts:
        return _unreadable(who, segment, roles)
    for text in texts:
        message = _commit_object_message(text)
        if _RUNTIME_TEXT.search(message) and stdin is None:
            return _unreadable(who, segment, roles)
        if roles._carries_auditor_trailer(message.strip()):
            return _forged(who, segment, roles)
    return None


#: git commands that move HEAD or a branch onto other commits (auditor round 6), plus those
#: that bring in commits the gate cannot see before they run.
_HISTORY_MOVERS = frozenset(
    {
        "merge",
        "rebase",
        "reset",
        "update-ref",
        "branch",
        "checkout",
        "switch",
        "symbolic-ref",
        "worktree",
        "pull",
        "fetch",
        "push",
        "remote",
        "config",
    }
)
#: Options of a stopped operation, never a move onto new commits.
_STOPPED_OPTIONS = frozenset(
    {"--continue", "--skip", "--abort", "--quit", "--edit-todo", "--show-current-patch"}
)
#: Options that take a value, per verb, so the value is never read as a target.
_MOVER_VALUED: dict[str, frozenset[str]] = {
    "merge": frozenset(
        {
            "-m",
            "-F",
            "--file",
            "-s",
            "--strategy",
            "-X",
            "--strategy-option",
            "--into-name",
            "-S",
            "--gpg-sign",
            "--cleanup",
        }
    ),
    "rebase": frozenset(
        {
            "--onto",
            "-x",
            "--exec",
            "-s",
            "--strategy",
            "-X",
            "--strategy-option",
            "-S",
            "--gpg-sign",
            "--whitespace",
            "-C",
        }
    ),
    "reset": frozenset({"--pathspec-from-file"}),
    "branch": frozenset(
        {
            "-t",
            "--track",
            "-u",
            "--set-upstream-to",
            "--contains",
            "--no-contains",
            "--merged",
            "--no-merged",
            "--sort",
            "--format",
            "--points-at",
            "--column",
        }
    ),
    "checkout": frozenset({"-b", "-B", "--orphan", "--conflict", "--pathspec-from-file"}),
    "switch": frozenset(
        {"-c", "-C", "--create", "--force-create", "--orphan", "--conflict", "-t", "--track"}
    ),
    "update-ref": frozenset({"-m"}),
    "worktree": frozenset({"-b", "-B", "--reason"}),
}


def _segment_repo(words: list[str], verb: str, here: Path) -> Path:
    """The repository a git segment runs in: ``here`` moved by every ``-C <dir>``."""
    repo = here
    for index, word in enumerate(words[1:], start=1):
        if word == verb:
            break
        if word == "-C" and index + 1 < len(words):
            step = Path(os.path.expanduser(words[index + 1]))
            repo = step if step.is_absolute() else repo / step
    return repo


def _resolves(repo: Path, rev: str) -> str | None:
    """The commit ``rev`` names in ``repo``, or None."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", "-q", f"{rev}^{{commit}}"],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = proc.stdout.decode(errors="replace").strip()
    return out if proc.returncode == 0 and out else None


#: How many entering commits one move may bring; more is refused rather than half-judged.
_ENTERING_LIMIT = 2000


#: The one published history the entry rule trusts without re-judging (GATE-FX-2 item 4,
#: CTO ANSWER A+C): merged history has passed audit and merge. Any other origin ref is a
#: branch a builder can push, so a forged trailered commit on it is judged like any other.
_TRUSTED_ORIGIN_REF = "refs/remotes/origin/main"


def _entering_reason(repo: Path, target: str, base: str, roles: Any) -> str | None:
    """Why moving ``base`` to ``target`` would bring an unverified auditor commit, or None.

    The commits judged are those ``target`` brings that are in neither ``base`` nor
    ``origin/main`` (``rev-list <target> --not <base> origin/main``). Each one carrying the
    auditor trailer must verify as the registered auditor's own (D2) AND be reachable from a
    head that auditor named in a published verdict on the lane PR
    (``auditor_verdict_provenance``; GATE-FX-2 item 4). Another origin branch is not
    trusted: a builder can push one. A target that does not resolve brings nothing (git
    refuses the move itself)."""
    sha = _resolves(repo, target)
    if sha is None:
        return None
    exclude = [base] if _resolves(repo, base) else []
    if _resolves(repo, _TRUSTED_ORIGIN_REF):
        exclude.append(_TRUSTED_ORIGIN_REF)
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "rev-list",
                f"--max-count={_ENTERING_LIMIT + 1}",
                sha,
                "--not",
                *exclude,
            ],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"cannot list the commits it brings ({exc})"
    if proc.returncode != 0:
        return "cannot list the commits it brings"
    shas = proc.stdout.decode(errors="replace").split()
    if len(shas) > _ENTERING_LIMIT:
        return f"it brings more than {_ENTERING_LIMIT} commits, more than the gate judges"
    commits = _picked_commits(repo, shas) if shas else []
    if commits is None:
        return "cannot read the commits it brings"
    registered: dict[str, str] | None = None
    for entering, commit in zip(shas, commits, strict=True):
        if not roles._carries_auditor_trailer(commit.message):
            continue
        if registered is None:
            cto = _lane_cto_session(roles)
            registered = registered_auditors(repo, cto, roles) if cto else {}
        reason = verify_auditor_commit(commit, registered, roles) or (
            auditor_verdict_provenance(repo, entering, commit, roles)
        )
        if reason is not None:
            return f"{entering[:12]} is marked {roles.AUDITOR_TRAILER!r} but {reason}"
    return None


# --- auditor-commit provenance (GATE-FX-2 item 4, CTO ANSWER A+C) ---------------------------
# Every Claude session commits as the same author (``Claude <noreply@anthropic.com>``), so the
# author check of verify_auditor_commit is not a discriminator, and the Claude-Session trailer
# is text. Provenance carries it: an auditor commit that is not on origin/main enters history
# only when the auditor itself named a head containing it in a published verdict.

_ORIGIN_SLUG = re.compile(r"github\.com[:/](?P<slug>[^/\s]+/[^/\s]+?)(?:\.git)?/?$")


def _gh_api_json(path: str) -> Any:
    """One ``gh api`` GET (REST), parsed; raises on any failure."""
    proc = subprocess.run(
        ["gh", "api", "--method", "GET", path],
        capture_output=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode(errors="replace").strip()[:200] or "gh api failed")
    return json.loads(proc.stdout.decode("utf-8", errors="replace"))


def _git_out(repo: Path, *args: str) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = proc.stdout.decode(errors="replace").strip()
    return out if proc.returncode == 0 and out else None


def _lane_pulls(repo: Path) -> tuple[str, list[int]] | None:
    """(owner/name, PR numbers) of the lane: every PR whose head is the current branch."""
    url = _git_out(repo, "remote", "get-url", "origin")
    branch = _git_out(repo, "symbolic-ref", "--short", "-q", "HEAD")
    match = _ORIGIN_SLUG.search(url or "")
    if match is None or not branch:
        return None
    slug = match.group("slug")
    owner = slug.split("/", 1)[0]
    pulls = _gh_api_json(f"repos/{slug}/pulls?head={owner}:{branch}&state=all&per_page=100")
    if not isinstance(pulls, list):
        raise RuntimeError("the pulls listing is not a list")
    return slug, [int(pull["number"]) for pull in pulls if isinstance(pull, dict)]


def _verdict_heads(slug: str, pulls: list[int], auditor: str) -> set[str]:
    """Heads ``auditor`` named in a well-formed AUDIT PASS|FAIL verdict on ``pulls``.

    The verdict's auditor is its ``Auditor:`` line (audit_verdict.parse_comment), the
    campaign's identity convention: GitHub authorship carries none on this surface."""
    import audit_verdict  # noqa: PLC0415 - read only when an auditor commit is entering

    heads: set[str] = set()
    for number in pulls:
        for page in range(1, 51):
            batch = _gh_api_json(f"repos/{slug}/issues/{number}/comments?per_page=100&page={page}")
            if not isinstance(batch, list):
                raise RuntimeError("the comments listing is not a list")
            for comment in batch:
                record = audit_verdict.parse_comment(comment)
                if isinstance(record, audit_verdict.VerdictRecord) and record.auditor == auditor:
                    heads.add(record.head_sha)
            if len(batch) < 100:
                break
    return heads


def auditor_verdict_provenance(
    repo: Path, sha: str, commit: _AuditorCommit, roles: Any
) -> str | None:
    """None when ``sha`` is reachable from a head its auditor named in a published verdict on
    the lane PR (the PR whose head is the current branch); else why not.

    The auditor is the commit's one ``Claude-Session`` trailer (verify_auditor_commit has
    already required exactly one, naming a registered auditor). Unreadable GitHub, no lane
    PR, or a named head this clone does not hold counts as no provenance (fail closed)."""
    sessions = [
        value.rstrip("/").rsplit("/", 1)[-1]
        for value in _trailer_values(commit.message, _SESSION_TRAILER, roles)
    ]
    if len(sessions) != 1:
        return f"it names {len(sessions)} {_SESSION_TRAILER} trailers, not exactly one"
    auditor = sessions[0]
    try:
        lane = _lane_pulls(repo)
        heads = _verdict_heads(lane[0], lane[1], auditor) if lane else set()
    except Exception as exc:  # noqa: BLE001 - unreadable provenance is no provenance
        return f"its provenance cannot be read ({type(exc).__name__}: {exc}) (fail closed)"
    if lane is None:
        return "this branch has no lane PR on origin, so no verdict can vouch for it"
    for head in sorted(heads):
        if _resolves(repo, head) and _is_ancestor(repo, sha, head):
            return None
    return (
        f"no AUDIT PASS|FAIL verdict by auditor {auditor} on {lane[0]} "
        f"#{', #'.join(str(n) for n in lane[1]) or '(none)'} names a head that contains it; "
        "an auditor commit off origin/main enters history only from a head its auditor "
        "published a verdict on (GATE-FX-2)"
    )


def _history_entry_decision(
    verb: str,
    words: list[str],
    repo: Path,
    who: str,
    segment: str,
    roles: Any,
    judged: list[tuple[str, str | None]],
) -> Decision | None:
    """Judge a command that moves HEAD or a branch by the commits it brings (auditor round 6).

    The baseline of an auditor test is the newest trailered commit in HEAD's history. A
    commit made anywhere (a script, another repository) only matters once it enters that
    history, so the entry is judged, not each way of making a commit:

    * ``merge``, ``rebase <upstream>``/``--onto``, ``reset <rev>``, ``checkout``/``switch``
      to a commit, ``branch <name> <start>``/``-f``, ``update-ref <ref> <new>``,
      ``symbolic-ref HEAD <ref>`` and ``worktree add <path> <rev>``: every commit the target
      brings that is neither already reachable nor published on ``origin``, and that carries
      the auditor trailer, must verify as the registered auditor's own (D2).
    * Commands whose commits the gate cannot see before they run are refused: ``pull``, a
      ``fetch`` refspec into ``refs/heads`` or ``HEAD`` or into ``refs/remotes/origin`` from
      another remote, ``push`` to the repository itself, ``update-ref --stdin``, and a
      ``fetch`` followed by a move in the same command. So is rewriting the trust anchor:
      changing the ``origin`` URL, or ``update-ref`` of ``refs/remotes/origin/*``."""
    args = words[words.index(verb) + 1 :]

    def refuse(why: str) -> Decision:
        return Decision(
            False,
            f"{segment.strip()[:100]!r}: {why}. A commit marked {roles.AUDITOR_TRAILER!r} "
            f"enters {who}'s history only as the registered auditor's own (git am route). "
            f"{ROLE_LAW}.",
        )

    def judge(target: str, base: str = "HEAD") -> Decision | None:
        reason = _entering_reason(repo, target, base, roles)
        return refuse(reason) if reason is not None else None

    if _STOPPED_OPTIONS.intersection(args):
        return None  # a resume is judged by _resume_decision; an abort brings nothing
    valued = _MOVER_VALUED.get(verb, frozenset())
    operands = _non_options(args, valued)
    if verb == "fetch":
        remote = operands[0] if operands else "origin"
        for spec in operands[1:]:
            dest = spec.lstrip("+").partition(":")[2]
            if not dest:
                continue
            if dest in {"HEAD"} or dest.startswith(("refs/heads/", "heads/")) or "/" not in dest:
                return refuse(
                    f"the refspec {spec!r} writes a local branch from commits the "
                    "gate cannot see before they arrive"
                )
            if dest.startswith("refs/remotes/origin/") and remote != "origin":
                return refuse(
                    f"the refspec {spec!r} rewrites origin's published refs from {remote!r}"
                )
        if remote == "origin":
            return None  # what it brings lands under refs/remotes/origin, already trusted
        later = False
        for other, _body in judged:
            if later:
                try:
                    other_words = _peel_launchers(shlex.split(other, comments=True))
                except ValueError:
                    continue
                if (
                    other_words
                    and Path(other_words[0]).name == "git"
                    and _git_verb(other_words) in _HISTORY_MOVERS - {"fetch", "config", "remote"}
                ):
                    return refuse(
                        "a fetch and a move in one command: the gate judges the move "
                        "before the fetch has brought its commits; run them apart"
                    )
            if other == segment:
                later = True
        return None
    if verb == "pull":
        return refuse(
            "git pull merges commits the gate cannot see before they arrive; "
            "run git fetch, then git merge"
        )
    if verb == "push":
        if operands and operands[0] in {".", str(repo), "./"}:
            return refuse("a push into the repository itself moves its branches unjudged")
        return None
    if verb == "remote":
        if (
            len(operands) >= 2
            and operands[0] in {"set-url", "rename", "remove", "rm"}
            and (operands[1] == "origin")
        ):
            return refuse("origin is what the gate trusts as published; it is not rewritten")
        return None
    if verb == "config":
        keys = [w for w in operands if w.lower().startswith("remote.origin.")]
        reads = {"--get", "--get-all", "--get-regexp", "--list", "-l", "get", "list"}
        if keys and not reads.intersection(args):
            return refuse("origin is what the gate trusts as published; it is not rewritten")
        return None
    if verb == "update-ref":
        if "--stdin" in args:
            return refuse("update-ref --stdin moves refs the command does not show")
        if "-d" in args or "--delete" in args:
            return None
        if len(operands) < 2:
            return None
        ref, new = operands[0], operands[1]
        if ref.startswith(("refs/remotes/origin/", "remotes/origin/")):
            return refuse("origin's published refs are not rewritten locally")
        base = ref if _resolves(repo, ref) else "HEAD"
        return judge(new, base)
    if verb == "symbolic-ref":
        if len(operands) >= 2 and operands[0] == "HEAD":
            return judge(operands[1])
        return None
    if verb == "worktree":
        if operands[:1] == ["add"] and len(operands) >= 3:
            return judge(operands[2])
        return None
    if verb == "merge":
        targets = operands or (["@{upstream}"] if _resolves(repo, "@{upstream}") else [])
        for target in targets:
            ruling = judge(target)
            if ruling is not None:
                return ruling
        return None
    if verb == "rebase":
        targets = _option_values(args, frozenset({"--onto"}))
        targets += operands[:1] or (["@{upstream}"] if _resolves(repo, "@{upstream}") else [])
        for target in targets:
            ruling = judge(target)
            if ruling is not None:
                return ruling
        return None
    if verb == "reset":
        if "--" in args:
            return None  # paths only: the index, not HEAD
        for target in operands[:1]:
            return judge(target)
        return None
    if verb == "branch":
        listing = {
            "-l",
            "--list",
            "-a",
            "-r",
            "--all",
            "--remotes",
            "-d",
            "-D",
            "--delete",
            "-m",
            "-M",
            "--move",
            "--show-current",
            "-v",
            "-vv",
        }
        if listing.intersection(args) or len(operands) < 2:
            return None
        return judge(operands[1])
    if verb in {"checkout", "switch"}:
        if "--" in args:
            return None  # paths only
        # `-b <new> [<start>]`: the new name is the option's value, so the first operand is
        # the start point (or the branch or commit checked out).
        for target in operands[:1]:
            if _resolves(repo, target) is None:
                return None  # a path, or nothing git can check out
            return judge(target)
        return None
    return None


def _resumes(verb: str, args: list[str]) -> bool:
    if verb in {"rebase", "cherry-pick", "revert"}:
        return bool(_RESUME_OPTIONS.intersection(args))
    if verb == "am":
        return bool(_RESUME_OPTIONS.intersection(args) or {"-r", "--resolved"}.intersection(args))
    return False


def _git_dir(repo: Path) -> Path | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--absolute-git-dir"],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.decode(errors="replace").strip())


def _is_ancestor(repo: Path, commit: str, of: str) -> bool:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", commit, of],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def _replayed_commit_reason(
    repo: Path,
    commit: _AuditorCommit,
    sha: str | None,
    orig_head: str | None,
    roles: Any,
) -> str | None:
    """None when replaying ``commit`` writes no auditor trailer it may not: it carries none,
    it is already history of the branch being replayed (``orig_head``), or it verifies as
    the registered auditor's own commit."""
    if not roles._carries_auditor_trailer(commit.message):
        return None
    if sha and orig_head and _is_ancestor(repo, sha, orig_head):
        return None
    cto = _lane_cto_session(roles)
    registered = registered_auditors(repo, cto, roles) if cto else {}
    return verify_auditor_commit(commit, registered, roles)


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _resume_decision(
    verb: str,
    repo: Path,
    who: str,
    segment: str,
    roles: Any,
    chain: Callable[[str, Path], Decision | None],
) -> Decision | None:
    """Judge what resuming ``verb`` will do, from the state git saved (auditor round 4).

    * rebase (merge backend): every remaining step of ``rebase-merge/git-rebase-todo``.
      An ``exec`` step is judged by ``chain`` as the command it is. A step that replays a
      commit (``pick``/``reword``/``edit``/``squash``/``fixup``/``merge -C|-c``) must replay
      history of the branch being rebased, or a commit that verifies as the registered
      auditor's own. Inert steps pass; an unknown step is refused.
    * rebase (apply backend) and am: every remaining patch of ``rebase-apply``, judged the
      same way by its ``From <sha>`` line and message.
    * cherry-pick and revert: ``CHERRY_PICK_HEAD`` and every ``pick`` of ``sequencer/todo``.
    A state file that exists but cannot be read is refused. No saved state: nothing to judge."""
    git_dir = _git_dir(repo)
    if git_dir is None:
        return None  # not a repository: git itself refuses the resume
    refuse = Decision

    def unreadable(what: str) -> Decision:
        return refuse(
            False,
            f"cannot read {what}, which `{segment.strip()[:80]}` would resume; a resume by "
            f"{who} is judged on every step it runs. {ROLE_LAW}.",
        )

    def replay(sha: str, orig: str | None) -> Decision | None:
        commits = _picked_commits(repo, [sha])
        if commits is None:
            return unreadable(f"commit {sha}")
        for commit in commits:
            reason = _replayed_commit_reason(repo, commit, sha, orig, roles)
            if reason is not None:
                return refuse(
                    False,
                    f"`{segment.strip()[:80]}` would replay {sha[:12]}, marked "
                    f"{roles.AUDITOR_TRAILER!r}, which is neither history of the branch being "
                    f"rewritten nor a verified auditor commit: {reason}. {ROLE_LAW}.",
                )
        return None

    def patches(apply_dir: Path, orig: str | None) -> Decision | None:
        nxt, last = _read(apply_dir / "next"), _read(apply_dir / "last")
        if nxt is None or last is None:
            return unreadable(f"{apply_dir}/next|last")
        try:
            first, final = int(nxt.strip()), int(last.strip())
        except ValueError:
            return unreadable(f"{apply_dir}/next|last")
        for number in range(first, final + 1):
            text = _read(apply_dir / f"{number:04d}")
            if text is None:
                return unreadable(f"{apply_dir}/{number:04d}")
            shas = _MAIL_SHA.findall(text)
            for index, commit in enumerate(_mails(text)):
                sha = shas[index] if index < len(shas) else None
                reason = _replayed_commit_reason(repo, commit, sha, orig, roles)
                if reason is not None:
                    return refuse(
                        False,
                        f"`{segment.strip()[:80]}` would apply patch {number:04d}, marked "
                        f"{roles.AUDITOR_TRAILER!r}, which does not verify: {reason}. "
                        f"{ROLE_LAW}.",
                    )
        return None

    merge_dir, apply_dir = git_dir / "rebase-merge", git_dir / "rebase-apply"
    if verb == "rebase" and merge_dir.is_dir():
        todo = _read(merge_dir / "git-rebase-todo")
        orig = _read(merge_dir / "orig-head")
        if todo is None or orig is None:
            return unreadable(f"{merge_dir}/git-rebase-todo")
        for line in todo.splitlines():
            step = line.strip()
            if not step or step.startswith("#"):
                continue
            word, _, rest = step.partition(" ")
            if word in _TODO_EXEC:
                ruling = chain(rest.strip(), repo)
                if ruling is not None:
                    return ruling
            elif word in _TODO_REPLAYS:
                tokens = [t for t in rest.split() if t not in {"-C", "-c"}]
                if not tokens:
                    return unreadable(f"the step {step!r}")
                ruling = replay(tokens[0], orig.strip())
                if ruling is not None:
                    return ruling
            elif word in _TODO_MERGE:
                tokens = rest.split()
                for at, token in enumerate(tokens[:-1]):
                    if token in {"-C", "-c"}:
                        ruling = replay(tokens[at + 1], orig.strip())
                        if ruling is not None:
                            return ruling
            elif word not in _TODO_INERT:
                return refuse(
                    False,
                    f"the stopped rebase holds a step the gate does not know ({step!r}); "
                    f"{who} may resume it only when every step is judged. {ROLE_LAW}.",
                )
        return None
    if verb in {"rebase", "am"} and apply_dir.is_dir():
        orig = _read(apply_dir / "orig-head") if verb == "rebase" else None
        return patches(apply_dir, orig.strip() if orig else None)
    if verb in {"cherry-pick", "revert"}:
        if verb == "cherry-pick":
            head = _read(git_dir / "CHERRY_PICK_HEAD")
            if head is not None:
                ruling = replay(head.strip(), None)
                if ruling is not None:
                    return ruling
        todo_path = git_dir / "sequencer" / "todo"
        if todo_path.exists():
            todo = _read(todo_path)
            if todo is None:
                return unreadable(str(todo_path))
            for line in todo.splitlines():
                step = line.strip()
                if not step or step.startswith("#"):
                    continue
                word, _, rest = step.partition(" ")
                if word in {"pick", "p"}:
                    tokens = rest.split()
                    if not tokens:
                        return unreadable(f"the step {step!r}")
                    ruling = replay(tokens[0], None)
                    if ruling is not None:
                        return ruling
                elif word not in {"revert", "r"}:
                    return refuse(
                        False,
                        f"the stopped {verb} holds a step the gate does not know ({step!r}). "
                        f"{ROLE_LAW}.",
                    )
    return None


#: An editor assignment in the command text (`GIT_EDITOR=…`, `export EDITOR=…`); the group is
#: its value.
_EDITOR_ASSIGNMENT = re.compile(
    r"(?<![\w-])(?:GIT_EDITOR|EDITOR|VISUAL|GIT_SEQUENCE_EDITOR)=('[^']*'|\"[^\"]*\"|[^\s;&|]*)"
)
#: Editors that leave the prepared message as it is.
_NOOP_EDITORS = frozenset({"true", ":", "/bin/true", "/usr/bin/true"})
#: Verbs whose `--continue` commits a message git prepared after a stop.
_CONTINUABLE = frozenset({"merge", "rebase", "cherry-pick", "revert"})
#: Where a stopped rebase keeps the message of the commit it will make.
_REBASE_MESSAGES = ("rebase-merge/message", "rebase-apply/final-commit", "MERGE_MSG")


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1]
    return value.strip()


def _noop_editor_assignment(word: str) -> bool:
    name, sep, value = word.partition("=")
    return (
        bool(sep) and name in {"GIT_EDITOR", "EDITOR", "VISUAL"} and value.strip() in _NOOP_EDITORS
    )


def _editor_is_noop(repo: Path, command: str) -> bool:
    """True only when the editor a `--continue` runs is certainly a no-op, whatever the
    session's environment (auditor round 3). git resolves GIT_EDITOR, then core.editor, then
    VISUAL, then EDITOR, then `vi`:

    * the command assigns GIT_EDITOR (inline or exported) only to no-op values: True;
    * the command unsets a variable (`unset`, `env -u`): False, the chain is not readable;
    * a core.editor that is not a no-op: False, the command alone decides whether it runs;
    * otherwise the inherited GIT_EDITOR, core.editor, VISUAL, EDITOR in that order, and
      `vi` when none is set: True only when the first one present is a no-op.
    An unreadable configuration is False (fail closed)."""
    assigned = [
        _unquote(v)
        for v in re.findall(r"(?<![\w-])GIT_EDITOR=('[^']*'|\"[^\"]*\"|[^\s;&|]*)", command)
    ]
    if assigned:
        return all(value in _NOOP_EDITORS for value in assigned)
    if re.search(r"(?<![\w-])unset\b|(?<![\w-])env\b[^;&|]*\s-u\b", command):
        return False
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "config", "--get", "core.editor"],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode not in (0, 1):
        return False
    configured = proc.stdout.decode(errors="replace").strip()
    if configured and configured not in _NOOP_EDITORS:
        return False
    for value in (
        os.environ.get("GIT_EDITOR"),
        configured,
        os.environ.get("VISUAL"),
        os.environ.get("EDITOR"),
    ):
        if value:
            return value.strip() in _NOOP_EDITORS
    return False


def _prepared_messages(repo: Path, names: tuple[str, ...]) -> list[str] | None:
    """The messages git prepared in ``repo``'s git directory under ``names`` (absent ones are
    skipped); None when the git directory or an existing file cannot be read."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--absolute-git-dir"],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return [] if not repo.exists() else None
    git_dir = Path(proc.stdout.decode(errors="replace").strip())
    found: list[str] = []
    for name in names:
        path = git_dir / name
        if not path.exists():
            continue
        try:
            found.append(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            return None
    return found


#: Message text the shell produces at run time: a command substitution, a backtick or a
#: variable expansion (a single-quoted `$` is lost to shlex, so it is read the same way).
_RUNTIME_TEXT = re.compile(r"\$\(|`|\$\{?[A-Za-z_]")
#: A heredoc whose delimiter is quoted (`<<'EOF'`, `<<"EOF"`, `<<\EOF`): its body is literal.
#: Not a here-string (`<<< "$X"` expands inside double quotes).
_LITERAL_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*['\"\\]")


def _heredoc_opener(segment: str) -> str:
    """The command words before a heredoc operator, quoting removed."""
    return segment.split("<<", 1)[0].replace("'", "").replace('"', "").strip()


def _opens_editor(verb: str, args: list[str]) -> bool:
    """True when this commit-creating command takes its message from an editor."""
    if {"-e", "--edit"}.intersection(args):
        return True
    if verb == "commit":
        if _option_values(args, frozenset({"-c", "--reedit-message"})):
            return True
        fixups = _option_values(args, frozenset({"--fixup"}))
        if any(value.startswith(("amend:", "reword:")) for value in fixups):
            # `--fixup=amend:<rev>` / `reword:<rev>` take the new message from the editor
            # (auditor round 2); a plain `--fixup=<rev>` writes `fixup! <subject>` itself.
            return True
        given = _option_values(
            args,
            _COMMIT_MESSAGE_OPTIONS | _COMMIT_FILE_OPTIONS | frozenset({"-C", "--reuse-message"}),
        )
        if (
            given
            or "--no-edit" in args
            or "--fixup" in args
            or any(a.startswith("--fixup=") for a in args)
        ):
            return False
        return True
    if verb == "rebase":
        return bool({"-i", "--interactive", "--edit-todo"}.intersection(args))
    return False


def _unreadable(who: str, segment: str, roles: Any) -> Decision:
    return Decision(
        False,
        f"cannot read the message this commit takes ({segment.strip()[:120]!r}): an editor, a "
        f"command substitution, a variable or an unreadable file writes it. A commit by {who} "
        f"must show its message so the gate can tell it does not carry "
        f"{roles.AUDITOR_TRAILER!r}. {ROLE_LAW}.",
    )


def _forged(who: str, segment: str, roles: Any) -> Decision:
    return Decision(
        False,
        f"{roles.AUDITOR_TRAILER!r} marks a commit as the auditor's, and the newest one is the "
        f"baseline for the auditor's tests; {who} may not write it "
        f"({segment.strip()[:120]!r}). An auditor commit reaches a builder's branch only as "
        f"the auditor's own commit, applied with git am and verified by the gate. {ROLE_LAW}.",
    )


# --- the verified auditor patch route (AUD-PATCH-ROUTE D2) ---------------------------------
#
# The auditor of an unpublished lane delivers its commit as a format-patch; the builder applies
# it with `git am` (or cherry-picks the auditor's commit). The gate accepts such a commit when
# it carries the auditor trailer, its Claude-Session trailer names an auditor that the lane's
# CTO registered in a committed registry, its author is that auditor's registered identity, and
# it touches only test paths. Once applied it is the newest auditor commit reachable from HEAD,
# so `session_role.auditor_bytes` resolves the baseline to it with no further change.

#: The ``auditors`` field of a campaign's committed grant file names the auditors its CTO
#: launched (cto-grants.schema.json ``$defs.auditor``). Read only as committed at GRANTS_REF,
#: so an entry on a lane branch does not count.
_AUDITOR_KEYS = frozenset({"session", "cto_session", "author", "brief_sha256"})
_SESSION_ID = re.compile(r"^session_[A-Za-z0-9]+$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SESSION_TRAILER = "Claude-Session"
_MAIL_SEPARATOR = re.compile(r"(?m)^From [0-9a-f]{40} ")


def _valid_auditor(entry: Any) -> bool:
    """Schema shape of one auditor entry (cto-grants.schema.json ``$defs.auditor``)."""
    return (
        isinstance(entry, dict)
        and set(entry) == _AUDITOR_KEYS
        and all(isinstance(entry[k], str) and entry[k].strip() for k in _AUDITOR_KEYS)
        and bool(_SESSION_ID.match(entry["session"]))
        and bool(_SESSION_ID.match(entry["cto_session"]))
        and bool(_SHA256.match(entry["brief_sha256"]))
        and entry["session"] != entry["cto_session"]
    )


def _lane_cto_session(roles: Any) -> str | None:
    """The CTO this builder session is registered to, or None."""
    # nosemgrep: l9.baseline.python.broad-except -- role probe never breaks a hook
    try:
        record = roles.child_record()
    except Exception:  # noqa: BLE001 - a role probe never breaks the hook
        return None
    cto = record.get("cto_session") if isinstance(record, dict) else None
    return cto if isinstance(cto, str) and cto.strip() else None


def _verified_grants_ref(workspace: Path) -> str | None:
    """The remote's own main tip (``first_publication_gate.verified_remote_main``), or None.

    GRANTS_REF names ``origin/main``, but the local ref of that name is one the gated
    session can move (``git update-ref``): a registry read there binds to whatever commit
    the session pointed it at (auditor finding F1 on #1743). Every auditor-registry read
    resolves the sha through the one shared helper instead (CTO DIRECTIVE M-FR01-027). A
    helper fault is None: fail closed."""
    try:
        import first_publication_gate as fpg  # noqa: PLC0415 - the one verified-main reader
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy import first_publication_gate as fpg
    # nosemgrep: l9.baseline.python.broad-except -- unverifiable main grants nothing
    try:
        return fpg.verified_remote_main(workspace)
    except Exception:  # noqa: BLE001 - an unverifiable main grants nothing
        return None


class RegisteredAuditors(dict[str, str]):
    """{auditor session id: author}; ``refused`` says why an entry was not counted."""

    def __init__(self) -> None:
        super().__init__()
        self.refused: dict[str, str] = {}


def _self_registered(
    workspace: Path,
    rel: str,
    session: str,
    roles: Any,
    deadline: float,
    clock: Any,
    ref: str = GRANTS_REF,
) -> str | None:
    """Why ``session``'s entry in ``rel`` at ``ref`` does not count, or None when it does.

    A commit that added it is that auditor's own (its Claude-Session names it, or it carries
    the auditor trailer), or that cannot be read: an auditor never registers itself (CTO
    ANSWER AUD-PATCH-ROUTE). ``supersede_verify.adding_commit_messages`` is the one rule for
    a shallow clone that lacks the adding commit."""

    def git(args: list[str]) -> subprocess.CompletedProcess[bytes]:
        return roles._git_bounded(workspace, args, deadline, clock)

    unread = f"the commit that registered it cannot be read in {workspace}"
    # nosemgrep: l9.baseline.python.broad-except -- unreadable: not counted
    try:
        try:
            import supersede_verify as shared  # noqa: PLC0415 - only on the registry path
        except ImportError:  # pragma: no cover - package import
            from ops.autonomy import supersede_verify as shared
        log = ["log", f"--format={shared.ADDING_COMMITS_FORMAT}", f"-S{session}", ref, "--", rel]
        done = git(log)
        if done.returncode != 0:
            return unread
        bodies, unknown = shared.adding_commit_messages(workspace, done.stdout, git)
    except Exception:  # noqa: BLE001 - unreadable history: the entry does not count
        return unread
    if unknown is not None or not bodies:
        return unknown or unread
    for body in bodies:
        if roles._carries_auditor_trailer(body):
            return "an auditor's own commit registered it"
        named = [
            value.rstrip("/").rsplit("/", 1)[-1]
            for value in _trailer_values(body, _SESSION_TRAILER, roles)
        ]
        if session in named:
            return "it registered itself"
    return None


def registered_auditors(
    workspace: Path,
    cto_session: str,
    roles: Any,
    *,
    budget_s: float = GRANT_READ_BUDGET_S,
    clock: Callable[[], float] = time.monotonic,
    ref: str | None = None,
) -> RegisteredAuditors:
    """{auditor session id: author identity} that ``cto_session`` registered.

    Read from the ``auditors`` field of every ``docs/campaigns/<campaign>/cto-grants.json``
    as committed at the remote's own main (``ref``, a sha the caller already verified, or
    ``_verified_grants_ref``; never the local ``origin/main`` ref, which the session can
    move; an unverifiable main names no auditor). A builder's container holds no CTO pool
    record. An entry
    counts when its ``cto_session`` is the builder's CTO and no commit that added it is the
    auditor's own or unknown; ``refused`` keeps the reason for one that does not. A missing
    field, an unreadable ref, a git call past the budget or a malformed file yields nothing
    (fail closed: the route is unavailable, never granted by default)."""
    deadline = clock() + budget_s
    found = RegisteredAuditors()
    if ref is None:
        ref = _verified_grants_ref(workspace)
    if ref is None:
        return found
    # nosemgrep: l9.baseline.python.broad-except -- no auditor (fail closed)
    try:
        listing = roles._git_bounded(
            workspace,
            ["ls-tree", "-r", "--name-only", ref, "--", "docs/campaigns"],
            deadline,
            clock,
        )
    except Exception:  # noqa: BLE001 - unreadable or past budget: no auditor (fail closed)
        return found
    if listing.returncode != 0:
        return found
    for rel in listing.stdout.decode("utf-8", errors="replace").splitlines():
        parts = rel.split("/")
        if len(parts) != 4 or parts[3] != "cto-grants.json":
            continue
        # nosemgrep: l9.baseline.python.broad-except -- unreadable grant names no one
        try:
            shown = roles._git_bounded(workspace, ["show", f"{ref}:{rel}"], deadline, clock)
            document = json.loads(shown.stdout.decode("utf-8")) if shown.returncode == 0 else None
        except Exception:  # noqa: BLE001 - one unreadable grant file names no auditor
            continue
        if not _valid_grant_document(document, parts[2]):
            continue
        for entry in document.get("auditors", []):
            if entry["cto_session"] != cto_session:
                continue
            session = entry["session"]
            reason = _self_registered(workspace, rel, session, roles, deadline, clock, ref)
            if reason is None:
                found[session] = entry["author"].strip()
            else:
                found.refused[session] = reason
    return found


_GRANT_FILE_NAME = "cto-grants.json"


def _decoded(text: str) -> str:
    """``text`` with percent-escapes decoded until stable (a REST path may spell the
    grant file ``cto-grants%2Ejson``, or encode the escape again), lowercased."""
    from urllib.parse import unquote  # noqa: PLC0415 - only on the grant-file path

    for _ in range(4):
        decoded = unquote(text)
        if decoded == text:
            break
        text = decoded
    return text.lower()


def _names_campaign_grants(text: str) -> bool:
    return _GRANT_FILE_NAME in _decoded(text)


def _names_grant_path(word: str) -> bool:
    """True when ``word`` names a grant file as a path: the word, or its value after a
    ``key=`` / ``--option=`` prefix, is one whitespace-free path whose last component is
    the grant file. A URL's query or fragment (``…/cto-grants.json?branch=main``) and
    percent-escapes do not hide the name (#1799 audit). Prose that mentions the file (a
    comment body, a commit message with words around the name) is not a path and writes
    nothing (MEM-FR01-G13-COMMENT)."""
    values = [word]
    if "=" in word:
        values.append(word.split("=", 1)[1])
    for value in values:
        path = _decoded(value).split("?", 1)[0].split("#", 1)[0]
        if path and not any(ch.isspace() for ch in path) and Path(path).name == _GRANT_FILE_NAME:
            return True
    return False


def auditor_grant_file_decision(
    tool_name: str, tool_input: Any, cwd: Path, role: str | None, roles: Any
) -> Decision | None:
    """An auditor never writes a campaign grant file, so it cannot register itself in the
    ``auditors`` field (CTO ANSWER AUD-PATCH-ROUTE). None = no ruling.

    Judged by effect, not by the name appearing in the text (CTO DIRECTIVE M-FR01-030): a
    shell segment that names the file is refused when it redirects into it, feeds it stdin,
    runs program text (an interpreter or a shell), or passes the file as a path argument to
    anything but a read. A segment whose only mention is inside prose (a REST comment body,
    witness CG #1745) writes nothing and is not refused."""
    if role != roles.ROLE_AUDITOR:
        return None
    denial = Decision(
        False,
        f"an auditor never writes a campaign's {_GRANT_FILE_NAME}: the auditors field is "
        f"written by a docs-only PR from one of the CTO's builders, on the CTO's instruction, "
        f"so an auditor cannot register itself. {ROLE_LAW}.",
    )
    if tool_name != "Bash":
        target = mutated_path(tool_name, tool_input)
        return denial if target is not None and target.name == _GRANT_FILE_NAME else None
    command = str(tool_input.get("command") or "") if isinstance(tool_input, dict) else ""
    if not _names_campaign_grants(command):
        return None
    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return denial
    for segment, stdin in judged:
        if not _names_campaign_grants(segment) and not (stdin and _names_campaign_grants(stdin)):
            continue
        if any(_names_campaign_grants(t) for t in _redirect_targets(segment)):
            return denial
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            return denial
        if stdin is not None:
            return denial
        if _segment_reads(words):
            continue
        program = _command_words(list(words))
        if not program:
            return denial
        import command_parse  # noqa: PLC0415 - sibling module, as _executed_segments

        if command_parse.is_interpreter(program[0]) or command_parse.is_shell(program[0]):
            return denial
        if _gh_api_reads(program):
            continue
        if _gh_graphql_write_naming_grants(program):
            return denial
        if any(_names_grant_path(word) for word in words):
            return denial
    return None


def _gh_graphql_write_naming_grants(program: list[str]) -> bool:
    """True for a ``gh api graphql`` call that can write and names the grant file (#1799 F3).

    A GraphQL commit (``createCommitOnBranch``) carries the file's path inside the query, a
    word with spaces, so the path-word rule never sees it. The request is judged instead: a
    mutation naming the grant file, or a body read from a file the gate cannot see
    (``--input``), is a write of it. A read-only query that mentions the file writes nothing,
    and a REST comment whose prose names it is not GraphQL (MEM-FR01-G13-COMMENT)."""
    if len(program) < 3 or Path(program[0]).name != "gh" or program[1] != "api":
        return False
    if "graphql" not in [word.lower() for word in program[2:] if not word.startswith("-")]:
        return False
    text = _decoded(" ".join(program))
    if any(word == "--input" or word.startswith("--input=") for word in program):
        return True
    return _GRANT_FILE_NAME in text and "mutation" in text


#: ``gh api`` options that send a request body, which makes gh default to POST.
_GH_API_BODY = frozenset({"-f", "-F", "--field", "--raw-field", "--input"})
_GH_API_METHOD = frozenset({"-X", "--method"})


def _gh_api_reads(program: list[str]) -> bool:
    """True when ``program`` is a ``gh api`` call that only reads: no body option (one
    makes gh send POST) and either no method or an explicit GET/HEAD. Any other method,
    an unreadable method, or a body is a write (fail closed)."""
    if len(program) < 2 or Path(program[0]).name != "gh" or program[1] != "api":
        return False
    method = None
    words = program[2:]
    for index, word in enumerate(words):
        flag, has_value, value = word.partition("=")
        if flag in _GH_API_BODY or any(
            word.startswith(short) and len(word) > 2 for short in ("-f", "-F")
        ):
            return False
        if flag in _GH_API_METHOD:
            method = value if has_value else (words[index + 1] if index + 1 < len(words) else "")
        elif word.startswith("-X") and len(word) > 2:
            method = word[2:]
    return method is None or method.upper() in {"GET", "HEAD"}


def _trailer_values(message: str, token: str, roles: Any) -> list[str]:
    """Values of ``token`` in the message's final trailer block (git's rule)."""
    values: list[str] = []
    for line in roles._trailer_block(message.split("\n")):
        separator = roles._separator_at(line)
        if separator >= 1 and line[:separator].strip().lower() == token.lower():
            values.append(line[separator + 1 :].strip())
    return values


@dataclass(frozen=True)
class _AuditorCommit:
    """What the gate reads of one commit a builder brings onto its branch."""

    message: str
    author: str
    paths: tuple[str, ...]
    diff: str = ""


def _mails(text: str) -> list[_AuditorCommit]:
    """The commits of a ``git format-patch`` mbox (one per ``From <sha>`` mail)."""
    starts = [match.start() for match in _MAIL_SEPARATOR.finditer(text)] or [0]
    commits: list[_AuditorCommit] = []
    for begin, end in zip(starts, [*starts[1:], len(text)], strict=True):
        mail = email.message_from_string(text[begin:end])
        subject = str(email.header.make_header(email.header.decode_header(mail["Subject"] or "")))
        subject = re.sub(r"^\s*\[[^\]]*PATCH[^\]]*\]\s*", "", subject).strip()
        author = str(email.header.make_header(email.header.decode_header(mail["From"] or "")))
        payload = mail.get_payload()
        body = payload if isinstance(payload, str) else ""
        notes, _sep, diff = body.partition("\n---\n")
        if not _sep and "\ndiff --git " in "\n" + body:
            notes, diff = "", body
        elif not _sep:
            # A patch with no diff (an empty commit) has no `---` line: its whole body is the
            # message, up to the `-- ` signature format-patch appends.
            notes, diff = body.split("\n-- \n", 1)[0], ""
        paths = tuple(
            match.group(1).strip()
            for section in _DIFF_GIT.split(diff)[1:]
            for match in [re.match(r"a/(\S+) b/(\S+)", section)]
            if match is not None
        )
        message = f"{subject}\n\n{notes.strip()}".strip()
        commits.append(_AuditorCommit(message, author.strip(), paths, diff))
    return commits


def _replays_the_baseline(commit: _AuditorCommit, repo: Path, roles: Any) -> bool:
    """True when every file a mailed commit changes ends byte-identical to the auditor's
    current baseline: re-applying the auditor's own commit, which the G13 byte-identity rule
    already allows. Any doubt is False."""
    sections = _DIFF_GIT.split(commit.diff)[1:]
    if not sections:
        return False
    for section in sections:
        plus = _PLUS_PATH.search(section)
        if plus is None:
            return False
        path = repo / plus.group(1).strip()
        try:
            if not roles.auditor_authored(path):
                return False
            allowed = roles.auditor_bytes(path)
            current = path.read_text(encoding="utf-8") if path.is_file() else ""
        except (roles.AuthorshipUnknown, OSError, UnicodeDecodeError):
            return False
        post = _post_image(current, section)
        if post is None or allowed is None or post.encode() != allowed:
            return False
    return True


def verify_auditor_commit(
    commit: _AuditorCommit, registered: dict[str, str], roles: Any
) -> str | None:
    """None when ``commit`` is a registered auditor's own commit; else why it is not."""
    if not roles._carries_auditor_trailer(commit.message):
        return "it does not carry the auditor trailer as a trailer"
    sessions = [
        value.rstrip("/").rsplit("/", 1)[-1]
        for value in _trailer_values(commit.message, _SESSION_TRAILER, roles)
    ]
    if len(sessions) != 1:
        return f"it names {len(sessions)} {_SESSION_TRAILER} trailers, not exactly one"
    session = sessions[0]
    if session not in registered:
        why = getattr(registered, "refused", {}).get(session)
        return (
            f"{_SESSION_TRAILER} {session} is not an auditor this lane's CTO registered in the "
            f"auditors field of a committed {CTO_GRANTS_FILE} at {GRANTS_REF}"
            + (f": {why}" if why else "")
        )
    if commit.author != registered[session]:
        return (
            f"its author {commit.author!r} is not the registered identity "
            f"{registered[session]!r} of auditor {session} (author and trailer disagree)"
        )
    outside = [path for path in commit.paths if not roles.is_test_path(path)]
    if outside:
        return f"it changes {outside[0]}, which is not a test path"
    return None


def _picked_commits(repo: Path, revisions: list[str]) -> list[_AuditorCommit] | None:
    """The commits a ``git cherry-pick`` applies, or None when one cannot be read."""
    shas: list[str] = []
    for revision in revisions:
        listed = subprocess.run(
            ["git", "-C", str(repo), "rev-list", "--no-walk", revision]
            if ".." not in revision
            else ["git", "-C", str(repo), "rev-list", "--reverse", revision],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if listed.returncode != 0:
            return None
        shas.extend(listed.stdout.decode().split())
    commits: list[_AuditorCommit] = []
    for sha in shas:
        shown = subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "show",
                "--no-renames",
                "--name-only",
                "--format=%an <%ae>%x00%B%x00",
                sha,
            ],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if shown.returncode != 0:
            return None
        author, _, rest = shown.stdout.decode("utf-8", errors="replace").partition("\x00")
        message, _, names = rest.partition("\x00")
        paths = tuple(line for line in names.splitlines() if line.strip())
        commits.append(_AuditorCommit(message.strip(), author.strip(), paths))
    return commits


def _commits_brought(
    words: list[str], stdin: str | None, repo: Path
) -> tuple[str, list[_AuditorCommit] | None]:
    """(verb, commits) for ``git am`` / ``git cherry-pick``; commits None when unreadable."""
    verb = _git_verb(words) or ""
    args = words[words.index(verb) + 1 :] if verb in words else []
    if verb == "am":
        if {"--abort", "--skip", "--quit", "--show-current-patch"}.intersection(args):
            return verb, []
        names = [word for word in _non_options(args) if word != "<"]
        texts: list[str] = []
        for name in names:
            source = Path(os.path.expanduser(name))
            try:
                texts.append((source if source.is_absolute() else repo / source).read_text("utf-8"))
            except (OSError, UnicodeDecodeError):
                return verb, None
        if not names:
            if stdin is None:
                return verb, None if "--continue" not in args else []
            texts.append(stdin)
        return verb, [commit for text in texts for commit in _mails(text)]
    if verb == "cherry-pick":
        if {"--abort", "--skip", "--quit", "--continue"}.intersection(args):
            return verb, []
        revisions = _non_options(
            args,
            frozenset(
                {"-m", "--mainline", "-X", "--strategy-option", "--strategy", "-S", "--gpg-sign"}
            ),
        )
        return verb, _picked_commits(repo, revisions)
    return verb, []


def auditor_patch_route_decision(
    command: str, cwd: Path, role: str | None, roles: Any
) -> tuple[Decision | None, set[str]]:
    """(refusal or None, repository-relative test paths that verified auditor commits change).

    A non-auditor ``git am`` or ``git cherry-pick`` that brings a commit carrying the auditor
    trailer is accepted only when that commit verifies (``verify_auditor_commit``); a commit
    that carries the trailer and does not verify is refused (forged trailer, unregistered
    auditor, author and trailer disagreeing, or code outside test paths). A cherry-picked
    commit without the trailer that changes an auditor-authored test is refused as the
    builder's own edit. A ``git am`` mbox without the trailer is judged by the existing
    byte-identity rule on its diff."""
    accepted: set[str] = set()
    if role == roles.ROLE_AUDITOR or "git" not in command:
        return None, accepted
    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return None, accepted
    here = _leading_cd(command, cwd) or cwd
    registered: dict[str, str] | None = None
    who = role or "an unregistered session"
    for segment, stdin in judged:
        try:
            words = _peel_launchers(shlex.split(segment, comments=True))
        except ValueError:
            continue
        if not words or Path(words[0]).name != "git":
            continue
        verb, commits = _commits_brought(words, stdin, here)
        if verb not in {"am", "cherry-pick"}:
            continue
        if commits is None:
            return Decision(
                False,
                f"cannot read the commits git {verb} would apply ({segment.strip()[:120]!r}); "
                f"{who} may bring commits only when the gate can verify the auditor's. "
                f"{ROLE_LAW}.",
            ), accepted
        for commit in commits:
            signed = roles._carries_auditor_trailer(commit.message)
            if not signed:
                if verb == "cherry-pick":
                    touched = [here / path for path in commit.paths if roles.is_test_path(path)]
                    try:
                        protected = [path for path in touched if roles.auditor_authored(path)]
                    except roles.AuthorshipUnknown as exc:
                        return Decision(
                            False,
                            f"cannot tell whether the picked commit changes auditor tests "
                            f"({exc}). {ROLE_LAW}.",
                        ), accepted
                    if protected:
                        return Decision(
                            False,
                            f"{protected[0]} is auditor-authored and the picked commit, which is "
                            f"not the auditor's, changes it. {ROLE_LAW}.",
                        ), accepted
                continue
            if registered is None:
                cto = _lane_cto_session(roles)
                registered = registered_auditors(here, cto, roles) if cto else {}
            reason = verify_auditor_commit(commit, registered, roles)
            if reason is not None and verb == "am" and _replays_the_baseline(commit, here, roles):
                continue  # the auditor's own commit, applied unchanged (G13 byte identity)
            if reason is not None:
                return Decision(
                    False,
                    f"git {verb} brings a commit marked {roles.AUDITOR_TRAILER!r} that the gate "
                    f"cannot verify as the registered auditor's: {reason}. {ROLE_LAW}.",
                ), accepted
            accepted.update(commit.paths)
    return None, accepted


# --- CTO no-code rule judged by effect (GATE-FX, #1610) ------------------------------------
#
# A registered CTO writes only .l9/**, its own end-session briefs and the paths its master
# granted it (role_scope_decision). The file tools were held to that; Bash was not, so heredoc
# redirects, `sed -i` and the repository's render tools wrote code from CTO sessions on
# 2026-12-08 (#1610). The rule is now judged on what a command WRITES, whatever tool runs it:
#
# * PreToolUse Bash: cto_bash_write_decision derives every write target a command can produce
#   (redirections, argument writers, in-place editors, git commit/apply/am, inline interpreter
#   programs) and judges each with is_allowed_write. A command whose targets cannot be
#   determined (an unresolved variable, a substitution, a subprocess the gate cannot read, a
#   repository render or write tool, a formatter) is refused in a CTO session (fail closed,
#   L9-UNKNOWN-001).
# * Stop: stop_backstop_decision compares the worktree's diff, untracked set and unpushed
#   commits against the same predicate, so a write no PreToolUse rule saw is still reported.
#
# An auditor's commands get the first check with the auditor's paths
# (auditor_bash_write_decision). Builders and sessions without a role are unaffected by both.

#: Device and descriptor paths: writing them changes no file.
_NON_FILE_TARGET = re.compile(r"^/dev/(?:null|zero|stdout|stderr|tty|fd/\d+)$|^/proc/self/fd/\d+$")


def is_allowed_write(
    session_role: str | None,
    path: Path | str,
    *,
    cwd: Path | None = None,
    session_ids: tuple[str, ...] = (),
    roles: Any = None,
    env: Any = None,
) -> bool:
    """True when a session of ``session_role`` may write ``path`` at all.

    The one predicate every effect check (a Bash write target, the Stop backstop) asks; it
    applies role_scope_decision, the file tools' rule. It is the seam a shared
    auditor-authored predicate plugs into later (sibling conformance-auditor campaign,
    auditor-identity lane): that lane replaces this body, never its callers. A role with no
    write scope (builder, solo) is always allowed here; the binding and auditor-authorship
    gates still judge it separately. An auditor also writes its evidence
    (``auditor_evidence_path``).
    """
    roles = roles if roles is not None else _session_role()
    here = cwd if cwd is not None else Path.cwd()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = here / candidate
    candidate = Path(os.path.normpath(candidate.as_posix()))
    if _NON_FILE_TARGET.match(candidate.as_posix()):
        return True
    if session_role == roles.ROLE_AUDITOR and auditor_evidence_path(
        candidate, roles, session_ids, env
    ):
        return True
    return role_scope_decision(candidate, session_role, roles, here, tuple(session_ids)) is None


def auditor_evidence_path(
    path: Path, roles: Any, session_ids: tuple[str, ...] = (), env: Any = None
) -> bool:
    """Where an auditor keeps its evidence: its own scratchpad, with the throwaway clones and
    copies in it, and ``.l9/**``. Never the scratchpad claim store, and never the account's
    role and assignment records (``~/.l9/cto/**``), which the host and the tools write."""
    if in_claim_store(path):
        return False
    session = next((sid for sid in session_ids if sid), None)
    if in_session_scratchpad(path, os.environ if env is None else env, session):
        return True
    records = [str(Path.home() / ".l9" / "cto"), os.path.realpath(Path.home() / ".l9" / "cto")]
    # As written and as resolved: a link in `.l9` that leads to a product file is not evidence.
    for form in {os.path.normpath(path.as_posix()), os.path.realpath(path.as_posix())}:
        if any(form == base or form.startswith(base + "/") for base in records):
            return False
        rel = roles.scope_path(Path(form))
        if not (rel == ".l9" or rel.startswith(".l9/") or "/.l9/" in f"/{rel}"):
            return False
    return True


class _Undeterminable(Exception):
    """A CTO Bash segment writes something the gate cannot name."""


#: Repository render / write tools (script basename -> verbs that write; None: every run).
#: Witness #1610: tools/advance_core_action_pins.py, tools/nightly_sink.py render and
#: tools/promotion_canary.py render wrote tracked l9-ci-core files from a CTO session.
_REPO_WRITE_TOOLS: dict[str, frozenset[str] | None] = {
    "advance_core_action_pins.py": None,
    "nightly_sink.py": frozenset({"render"}),
    "promotion_canary.py": frozenset({"render"}),
    "sync_generated_artifacts.py": None,
    "project_llm_rules.py": None,
    "reconcile_llm_rule_adapters.py": None,
    "reconcile_claude_settings.py": None,
}
#: Words that make any script invocation a write of files it is not given.
_SCRIPT_WRITE_WORDS = frozenset(
    {"render", "--write", "--fix", "--in-place", "--regenerate", "--regen", "--apply"}
)
#: Formatters rewrite the files (or the tree) they are pointed at (None: every run).
_FORMATTERS: dict[str, frozenset[str] | None] = {
    "black": None,
    "isort": None,
    "autopep8": frozenset({"-i", "--in-place"}),
    "rustfmt": None,
    "gofmt": frozenset({"-w"}),
    "ruff": frozenset({"format", "--fix"}),
    "prettier": frozenset({"--write", "-w"}),
    "biome": frozenset({"--write", "--apply", "format"}),
}
#: Option values per argument writer (the word after them is not a path).
_WRITER_VALUED: dict[str, frozenset[str]] = {
    "truncate": frozenset({"-s", "--size", "-r", "--reference"}),
    "mkdir": frozenset({"-m", "--mode"}),
    "shred": frozenset({"-n", "--iterations", "-s", "--size"}),
    "rsync": frozenset({"-e", "--rsh", "--exclude", "--include", "--filter", "-f"}),
    "scp": frozenset({"-P", "-i", "-o", "-F", "-S", "-l", "-c", "-J"}),
    "tar": frozenset({"-f", "--file", "-C", "--directory", "-T", "--files-from", "-X"}),
    "split": frozenset({"-b", "-l", "-n", "-a", "--additional-suffix"}),
}
#: Argument writers that write exactly the paths they are given.
_PLAIN_WRITERS = frozenset(
    {"rm", "rmdir", "unlink", "shred", "touch", "truncate", "tee", "mkdir", "patch"}
)
_OWNERSHIP_WRITERS = frozenset({"chmod", "chown", "chgrp"})
_TRANSFER_WRITERS = frozenset({"cp", "mv", "install", "ln", "rsync", "scp"})
_REMOTE_PATH = re.compile(r"^[^/]*[^/\\]:")
_GIT_COMMIT_VALUED = frozenset(
    {
        "-m",
        "--message",
        "-F",
        "--file",
        "-C",
        "--reuse-message",
        "-c",
        "--reedit-message",
        "--author",
        "--date",
        "-t",
        "--template",
        "--fixup",
        "--squash",
        "--trailer",
        "--cleanup",
    }
)
_GIT_APPLY_READS = frozenset({"--check", "--stat", "--numstat", "--summary"})


def _spells_apply(word: str) -> bool:
    """True for ``--apply`` and every abbreviation of it: git's option parser accepts a
    unique prefix of a long option, so ``--appl`` applies the patch (#1736 audit). ``--a``
    and ``--ap`` are counted too (fail closed)."""
    return len(word) > 2 and word.startswith("--a") and "--apply".startswith(word)


_PATCH_PATHS = re.compile(r"(?m)^(?:\+\+\+ b/|--- a/|rename (?:from|to) |copy to )(.+?)\s*$")


def _non_options(words: list[str], valued: frozenset[str] = frozenset()) -> list[str]:
    """Words that are not options or option values (``--`` ends option parsing)."""
    found: list[str] = []
    skip = False
    ended = False
    for word in words:
        if skip:
            skip = False
        elif ended:
            found.append(word)
        elif word == "--":
            ended = True
        elif word in valued:
            skip = True
        elif not (word.startswith("-") and word != "-"):
            found.append(word)
    return found


def _argument_targets(program: str, args: list[str]) -> list[str]:
    """The paths an argument writer writes."""
    valued = _WRITER_VALUED.get(program, frozenset()) | _TRANSFER_VALUED
    if program == "dd":
        return [word[3:] for word in args if word.startswith("of=")]
    if program in _PLAIN_WRITERS:
        return _non_options(args, _WRITER_VALUED.get(program, frozenset()))
    if program in _OWNERSHIP_WRITERS:
        rest = _non_options(args)
        if any(word.startswith("--reference") for word in args):
            return rest
        return rest[1:]
    if program in _TRANSFER_WRITERS:
        rest = _non_options(args, valued)
        destination: list[str] = []
        for index, word in enumerate(args):
            if word in {"-t", "--target-directory"} and index + 1 < len(args):
                destination.append(args[index + 1])
            elif word.startswith("--target-directory="):
                destination.append(word.split("=", 1)[1])
        if program == "install" and "-d" in args:
            return rest
        if not destination and rest:
            destination = [rest[-1]]
            rest = rest[:-1]
        targets = [word for word in destination if not _REMOTE_PATH.match(word)]
        if program == "mv":
            targets.extend(word for word in rest if not _REMOTE_PATH.match(word))
        return targets
    # Archivers and splitters: every path they name, and the directory they unpack into.
    return [*_non_options(args, valued), "."]


def _in_place_targets(args: list[str]) -> list[str]:
    """Files ``sed -i`` / ``perl -i`` / ``ruby -i`` rewrite."""
    script_given = False
    rest: list[str] = []
    skip = False
    for word in args:
        if skip:
            skip = False
        elif word in {"-e", "-E", "-f", "--expression", "--file"}:
            script_given = True
            skip = True
        elif word.startswith(("--expression=", "--file=")):
            script_given = True
        elif not (word.startswith("-") and word != "-"):
            rest.append(word)
    return rest if script_given else rest[1:]


def _find_targets(args: list[str]) -> list[str]:
    """Paths ``find -delete`` / ``-fprint`` writes (``-exec`` commands are judged on their own)."""
    starts: list[str] = []
    for word in args:
        if word.startswith(("-", "(", "!")):
            break
        starts.append(word)
    targets: list[str] = []
    if "-delete" in args:
        targets.extend(starts or ["."])
    for index, word in enumerate(args):
        if word in {"-fprint", "-fprint0", "-fprintf", "-fls"} and index + 1 < len(args):
            targets.append(args[index + 1])
    return targets


def _git_run(repo: Path, args: list[str], deadline: float, clock: Callable[[], float]) -> str:
    left = deadline - clock()
    if left <= 0:
        raise _Undeterminable("the decision budget ran out before git answered")
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            timeout=left,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise _Undeterminable(f"git {' '.join(args[:2])} did not run: {exc}") from exc
    if proc.returncode != 0:
        raise _Undeterminable(f"git {' '.join(args[:2])} failed: {proc.stderr.strip()[:160]}")
    return proc.stdout


def _git_targets(
    words: list[str],
    here: Path,
    stdin: str | None,
    deadline: float,
    clock: Callable[[], float],
    throwaway: Callable[[Path], bool] | None = None,
) -> list[Path]:
    """Files a git command writes in the work tree, as absolute paths; else raise.

    ``throwaway`` names repositories whose work tree the session may rewrite as it likes."""
    verb = _git_verb(words)
    if verb is None or (verb not in _GIT_WORKTREE_WRITERS and verb != "commit"):
        return []
    if _git_read_only(words):
        return []
    repo = here
    for index, word in enumerate(words[1:], start=1):
        if word == verb:
            break
        if word == "-C" and index + 1 < len(words):
            given = Path(words[index + 1])
            repo = given if given.is_absolute() else here / given
    args = words[words.index(verb) + 1 :]
    if throwaway is not None and verb != "worktree" and throwaway(repo):
        return []
    if verb == "commit":
        if "--dry-run" in args:
            return []
        top = Path(_git_run(repo, ["rev-parse", "--show-toplevel"], deadline, clock).strip())
        names = _git_run(repo, ["diff", "--cached", "--name-only", "-z"], deadline, clock)
        rels = [name for name in names.split("\0") if name]
        everything = any(
            word in {"-a", "--all"} or (re.fullmatch(r"-[A-Za-z]+", word) and "a" in word[1:])
            for word in args
        )
        if everything:
            tracked = _git_run(repo, ["diff", "--name-only", "-z"], deadline, clock)
            rels.extend(name for name in tracked.split("\0") if name)
        paths = [top / rel for rel in rels]
        paths.extend(repo / word for word in _non_options(args, _GIT_COMMIT_VALUED))
        return paths
    if verb in {"apply", "am"}:
        if verb == "apply" and _GIT_APPLY_READS.intersection(args) and "--apply" not in args:
            return []
        if verb == "am" and "--show-current-patch" in args:
            return []
        if verb == "am" and {"--abort", "--skip", "--continue", "--quit"}.intersection(args):
            raise _Undeterminable("git am resumes or abandons a patch series in the work tree")
        texts: list[str] = []
        files = _non_options([word for word in args if not word.startswith("<")])
        for name in files:
            patch = Path(name) if Path(name).is_absolute() else here / name
            try:
                texts.append(patch.read_text(encoding="utf-8", errors="replace"))
            except OSError as exc:
                raise _Undeterminable(f"cannot read patch {name}: {exc}") from exc
        if not files and stdin is not None:
            texts.append(stdin)
        if not texts:
            raise _Undeterminable(f"git {verb} reads a patch the command does not show")
        top = Path(_git_run(repo, ["rev-parse", "--show-toplevel"], deadline, clock).strip())
        prefix = next(
            (word.split("=", 1)[1] for word in args if word.startswith("--directory=")), ""
        )
        rels = [
            match.group(1)
            for text in texts
            for match in _PATCH_PATHS.finditer(text)
            if match.group(1) != "/dev/null"
        ]
        if not rels:
            raise _Undeterminable(f"git {verb}: the patch names no file")
        return [top / prefix / rel for rel in rels]
    sub = args[0] if args else ""
    if (verb, sub) in {
        ("stash", "list"),
        ("stash", "show"),
        ("submodule", "status"),
        ("submodule", "summary"),
        ("sparse-checkout", "list"),
        ("bisect", "log"),
    }:
        return []
    if verb == "worktree":
        if sub in {"list", "prune", "lock", "unlock", "repair"}:
            return []
        if sub in {"add", "move", "remove"}:
            rest = _non_options(args[1:], frozenset({"-b", "-B", "--reason"}))
            return [repo / word for word in rest[: 2 if sub == "move" else 1]]
    if verb in {"rm", "mv"}:
        return [repo / word for word in _non_options(args)]
    if verb in {"restore", "checkout"} and "--" in args:
        return [repo / word for word in args[args.index("--") + 1 :]]
    if verb == "restore":
        rest = _non_options(args, frozenset({"-s", "--source"}))
        if rest:
            return [repo / word for word in rest]
    raise _Undeterminable(f"git {verb} rewrites work-tree files the command does not name")


# Inline interpreter programs. Python is read as an AST and judged by its literals; any
# other runtime's program that can write is undeterminable.

_PY_PATH_WRITES = frozenset(
    {"write_text", "write_bytes", "touch", "unlink", "rmdir", "mkdir", "symlink_to", "hardlink_to"}
)
#: Methods that write only when called on a path (``str.replace`` is not a write).
_PY_PATH_ONLY_WRITES = frozenset({"rename", "replace", "chmod"})
#: os / shutil functions that write, with the positions of the paths they write.
_PY_OS_WRITES: dict[str, tuple[int, ...]] = {
    "remove": (0,),
    "unlink": (0,),
    "rmdir": (0,),
    "removedirs": (0,),
    "mkdir": (0,),
    "makedirs": (0,),
    "truncate": (0,),
    "chmod": (0,),
    "rename": (0, 1),
    "replace": (0, 1),
    "renames": (0, 1),
    "symlink": (1,),
    "link": (1,),
}
_PY_SHUTIL_WRITES: dict[str, tuple[int, ...]] = {
    "copy": (1,),
    "copy2": (1,),
    "copyfile": (1,),
    "copytree": (1,),
    "copymode": (1,),
    "copystat": (1,),
    "move": (0, 1),
    "rmtree": (0,),
}
_PY_SHUTIL_READS = frozenset({"which", "disk_usage", "get_terminal_size"})
_PY_SUBPROCESS = frozenset({"run", "call", "check_call", "check_output", "Popen"})
#: Names that let a program reach a writer the AST does not show.
_PY_OPAQUE = frozenset(
    {"exec", "eval", "compile", "__import__", "getattr", "globals", "vars", "setattr"}
)
_PY_OPAQUE_MODULES = frozenset({"importlib", "ctypes", "runpy", "pty", "multiprocessing"})
#: Non-Python program text that changes a file or runs a process.
_FOREIGN_PROGRAM_WRITES = re.compile(
    r"""open\([^)]*['"][rbt]*[wax+]|writeFile|appendFile|unlink|rename|rmSync|mkdir|copyFile|"""
    r"""child_process|\bspawn|\bexecSync|\bsystem\b|\bexec\b|`|File\.(?:write|delete|open)|"""
    r"""\bFileUtils\b|\bIO\.(?:write|popen)|\bfs\.|"""
    # perl/ruby open modes: open(F, ">x"), open(F, '>>', $x), open(F, "| cmd"), qx//
    r"""\bopen\s*\(?[^;]*?['"]\s*\+?(?:>|\|)|\|\s*['"]\s*\)|\bqx\b|\bsysopen\b|"""
    # any file-writing API by its name: file_put_contents, writeTextFileSync, fwrite, ...
    r"""\w*put_?contents|\bwrite\w*|\w+write\w*|\bfopen\b|\bfputs\b|\btouch\b|"""
    r"""\bsave\w*|\bcopy\w*|\bremove\w*|\bdelete\w*|\btruncate\w*""",
    re.IGNORECASE,
)

#: Shells that run a program read from stdin when given no script (or ``-s``).
_STDIN_SHELLS = frozenset({"bash", "sh", "zsh", "dash", "ksh", "mksh", "ash", "busybox-sh"})


def _shell_stdin_targets(
    command: list[str],
    stdin: str | None,
    segment: str,
    piped: str | None,
    here: Path,
    command_targets: _CommandTargets,
) -> list[Path]:
    """Files a shell writes when it runs a program piped into it (``echo … | bash``).

    A heredoc or ``<<<`` program is already judged as the command string it carries
    (``_executed_segments``); a ``-c`` string likewise. A program arriving on a pipe is
    judged here when the segment before shows it; otherwise it is undeterminable."""
    if not command or Path(command[0]).name not in _STDIN_SHELLS:
        return []
    argv: list[str] = []
    for word in command[1:]:
        if word.startswith(("<", ">")) or re.match(r"\d*>|&>", word):
            if word.startswith("<"):
                return []  # heredoc, here-string or input file: judged elsewhere or a script
            break
        argv.append(word)
    if "-c" in argv or stdin is not None or _here_string(segment) is not None:
        return []
    options = [word for word in argv if word.startswith("-")]
    scripts = [word for word in argv if not word.startswith("-")]
    reads_stdin = not scripts or any(
        word == "-s" or (re.fullmatch(r"-[a-zA-Z]+", word) and "s" in word[1:]) for word in options
    )
    if not reads_stdin or {"--version", "--help"}.intersection(options):
        return []
    if piped is None:
        raise _Undeterminable(
            f"{Path(command[0]).name} runs a program on stdin the command does not show"
        )
    return command_targets(piped, here)


def _py_name(node: Any) -> str:
    import ast

    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _py_name(node.value)
        return f"{base}.{node.attr}" if base else ""
    return ""


def _py_literal(node: Any) -> str | None:
    """The path a literal expression spells (``"a"``, ``Path("a")``, ``Path("a") / "b"``)."""
    import ast

    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Call) and _py_name(node.func) in {
        "Path",
        "pathlib.Path",
        "PurePath",
    }:
        parts = [_py_literal(arg) for arg in node.args]
        if node.args and not node.keywords and all(part is not None for part in parts):
            return os.path.join(*[str(part) for part in parts])
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        left, right = _py_literal(node.left), _py_literal(node.right)
        if left is not None and right is not None:
            return os.path.join(left, right)
    return None


def _py_mode_writes(call: Any, position: int) -> bool | None:
    """Whether an ``open`` call's mode writes (None when the mode is not a literal)."""
    import ast

    mode: Any = call.args[position] if len(call.args) > position else None
    for keyword in call.keywords:
        if keyword.arg == "mode":
            mode = keyword.value
    if mode is None:
        return False
    if isinstance(mode, ast.Constant) and isinstance(mode.value, str):
        return bool(set(mode.value) & set("wax+"))
    return None


#: Judges a shell command string a program runs: (command, cwd) -> paths it writes.
_CommandTargets = Callable[[str, Path], list[Path]]


def _python_subprocess_targets(
    call: Any, here: Path, command_targets: _CommandTargets
) -> list[Path]:
    """Write targets of a ``subprocess`` call whose command and cwd are literal; else raise."""
    import ast

    if not call.args:
        raise _Undeterminable("a subprocess call with no literal command")
    where = here
    for keyword in call.keywords:
        if keyword.arg == "cwd":
            text = _py_literal(keyword.value)
            if text is None:
                raise _Undeterminable("a subprocess call with a computed cwd")
            where = Path(text) if Path(text).is_absolute() else here / text
        elif keyword.arg in {"stdout", "stderr", "stdin"}:
            value = keyword.value
            harmless = (isinstance(value, ast.Constant) and value.value is None) or (
                isinstance(value, ast.Attribute)
                and value.attr in {"PIPE", "DEVNULL", "STDOUT", "stdout", "stderr", "stdin"}
            )
            if not harmless:
                raise _Undeterminable("subprocess output goes to a handle the gate cannot name")
    argv = call.args[0]
    if isinstance(argv, (ast.List, ast.Tuple)):
        words = [_py_literal(item) for item in argv.elts]
        if any(word is None for word in words):
            raise _Undeterminable("a subprocess argv the program computes")
        return command_targets(shlex.join([str(word) for word in words]), where)
    text = _py_literal(argv)
    if text is None:
        raise _Undeterminable("a subprocess command the program computes")
    return command_targets(text, where)


def _python_program_targets(
    program: str, here: Path, command_targets: _CommandTargets
) -> list[Path]:
    """Files an inline Python program writes, as far as its literals show; else raise."""
    import ast

    try:
        tree = ast.parse(program)
    except SyntaxError:
        if _FOREIGN_PROGRAM_WRITES.search(program):
            raise _Undeterminable("an unparseable program that names a write") from None
        return []
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in _PY_OPAQUE_MODULES:
                    raise _Undeterminable(f"the program imports {alias.name}")
                aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split(".")[0] in _PY_OPAQUE_MODULES:
                raise _Undeterminable(f"the program imports {node.module}")
            for alias in node.names:
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"

    targets: list[Path] = []

    def literal_target(node: Any, what: str) -> None:
        text = _py_literal(node)
        if text is None:
            raise _Undeterminable(f"{what} writes a path the program computes")
        targets.append(Path(text) if Path(text).is_absolute() else here / text)

    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in _PY_OPAQUE:
            raise _Undeterminable(f"the program uses {node.id}")
        if not isinstance(node, ast.Call):
            continue
        name = _py_name(node.func)
        head, _sep, tail = name.partition(".")
        name = f"{aliases.get(head, head)}.{tail}" if tail else aliases.get(head, head)
        module, _sep, function = name.rpartition(".")
        if name in {"open", "io.open", "builtins.open", "codecs.open"}:
            writes = _py_mode_writes(node, 1)
            if writes is None:
                raise _Undeterminable("open() with a computed mode")
            if writes:
                if not node.args:
                    raise _Undeterminable("open() with no literal path")
                literal_target(node.args[0], "open()")
        elif module == "os" and function in _PY_OS_WRITES:
            for index in _PY_OS_WRITES[function]:
                if index >= len(node.args):
                    raise _Undeterminable(f"os.{function} with keyword paths")
                literal_target(node.args[index], f"os.{function}")
        elif module == "os" and function in {"system", "popen"}:
            text = _py_literal(node.args[0]) if node.args else None
            if text is None:
                raise _Undeterminable(f"os.{function} runs a computed command")
            targets.extend(command_targets(text, here))
        elif module == "os" and (
            function in {"open", "fork", "forkpty", "posix_spawn", "posix_spawnp"}
            or function.startswith(("exec", "spawn"))
        ):
            raise _Undeterminable(f"os.{function} is not judged by its literals")
        elif module == "shutil" and function in _PY_SHUTIL_WRITES:
            for index in _PY_SHUTIL_WRITES[function]:
                if index >= len(node.args):
                    raise _Undeterminable(f"shutil.{function} with keyword paths")
                literal_target(node.args[index], f"shutil.{function}")
        elif module == "shutil" and function not in _PY_SHUTIL_READS:
            raise _Undeterminable(f"shutil.{function} is not judged")
        elif module == "subprocess" and function in _PY_SUBPROCESS:
            targets.extend(_python_subprocess_targets(node, here, command_targets))
        elif module == "subprocess":
            raise _Undeterminable(f"subprocess.{function} is not judged")
        elif isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            receiver = _py_literal(node.func.value)
            if attr in _PY_PATH_WRITES or (attr in _PY_PATH_ONLY_WRITES and receiver is not None):
                if receiver is None:
                    raise _Undeterminable(f".{attr}() on a path the program computes")
                literal_target(node.func.value, f".{attr}()")
                if attr in {"rename", "replace"} and node.args:
                    literal_target(node.args[0], f".{attr}()")
            elif attr == "open" and receiver is not None and _py_mode_writes(node, 0) is not False:
                literal_target(node.func.value, ".open()")
    return targets


#: Interpreter options that print and exit: the interpreter reads no program.
_INFORMATIONAL_OPTIONS = frozenset({"--version", "-V", "-h", "--help", "-VV"})


def _here_string(segment: str) -> str | None:
    """The word a ``<<<`` here-string feeds the segment's stdin, else None."""
    lexer = shlex.shlex(segment, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = "#"
    try:
        tokens = list(lexer)
    except ValueError:
        return None
    for index, token in enumerate(tokens[:-1]):
        if token == "<<<":
            return tokens[index + 1]
    return None


def _literal_stdout(segment: str | None, stdin: str | None) -> str | None:
    """What a segment prints when the command text shows it: ``echo``, ``printf``, or
    ``cat`` of its heredoc. None when the output is not visible in the command text."""
    if segment is None:
        return None
    try:
        words = _peel_launchers(shlex.split(segment, comments=True))
    except ValueError:
        return None
    if not words:
        return None
    program, args = Path(words[0]).name, words[1:]
    if program == "echo":
        while args and re.fullmatch(r"-[neE]+", args[0]):
            args = args[1:]
        return " ".join(args)
    if program == "printf" and args:
        if args[0] in {"%s", "%s\\n", "%b"}:
            return " ".join(args[1:])
        return args[0] if "%" not in args[0] else None
    if program == "cat" and not _non_options(args):
        return stdin if stdin is not None else _here_string(segment)
    return None


def _program_targets(
    command: list[str],
    stdin: str | None,
    here: Path,
    command_targets: _CommandTargets,
    *,
    segment: str = "",
    piped: str | None = None,
) -> list[Path]:
    """Files an inline interpreter program writes, wherever the program text comes from:
    ``-c``/``-e``, a heredoc, a ``<<<`` here-string, or the visible output of the segment
    piped into it (``echo … | python3``). A program read from stdin the command text does
    not show is undeterminable."""
    if not command or not _command_parse().is_interpreter(command[0]):
        return []
    # The interpreter's own argv ends at its first redirection word. shlex keeps `<<<`,
    # `<<PY` and `< file` as words, and command_parse re-judges a segment with its
    # heredoc operator quoted (and the body set aside), so they are read here, not as
    # script arguments.
    argv: list[str] = [command[0]]
    here_string: str | None = _here_string(segment)
    heredoc_elsewhere = False
    stdin_file = False
    for index, word in enumerate(command[1:], start=1):
        if word == "<<<":
            if index + 1 < len(command):
                here_string = command[index + 1]
            break
        if word.startswith("<<"):
            heredoc_elsewhere = True
            break
        if word.startswith("<") or re.match(r"\d*>|&>", word):
            stdin_file = word in {"<"} or (word.startswith("<") and len(word) > 1)
            break
        argv.append(word)
    program, _index = _interpreter_program(argv)
    if program is None and len(argv) >= 3 and argv[1] in {"eval", "e"}:
        program = argv[2]  # `deno eval '<program>'`
    if program is None:
        scripts = _non_options(argv[1:])
        reads_stdin = (not scripts or scripts[0] == "-") and not (
            _INFORMATIONAL_OPTIONS.intersection(argv[1:])
            or any(word in {"-m", "-c", "-e", "-E", "--eval"} for word in argv[1:])
        )
        if reads_stdin:
            for source in (stdin, here_string, piped):
                if source is not None:
                    program = source
                    break
            else:
                if heredoc_elsewhere and not stdin_file:
                    # The same segment with its heredoc body is judged on its own.
                    return []
                raise _Undeterminable(
                    f"{Path(command[0]).name} reads a program on stdin the command does not show"
                )
    if program is None:
        return []
    if Path(command[0]).name.startswith("python"):
        return _python_program_targets(program, here, command_targets)
    if _FOREIGN_PROGRAM_WRITES.search(program):
        raise _Undeterminable(f"a {Path(command[0]).name} program that can write")
    return []


#: Runners that run the tool named after them (``uvx black``, ``pipx run black``,
#: ``npx prettier``, ``poetry run ruff``): the tool is judged as if run directly.
_TOOL_RUNNERS = frozenset(
    {"uv", "uvx", "pipx", "npx", "bunx", "pnpx", "poetry", "pdm", "hatch", "pipenv", "pnpm"}
    | {"yarn", "npm"}
)


def _script_tool(command: list[str]) -> tuple[str, list[str]] | None:
    """(script basename, its arguments) for a script run directly or by an interpreter."""
    if not command:
        return None
    name = Path(command[0]).name
    if _command_parse().is_interpreter(command[0]) or name in {"bash", "sh"} | _TOOL_RUNNERS:
        rest = command[1:]
        if name in _TOOL_RUNNERS and rest[:1] and rest[0] in {"run", "exec", "dlx", "x"}:
            rest = rest[1:]
        index = 0
        while index < len(rest) and rest[index].startswith("-"):
            if rest[index] in {"-c", "-e"}:
                return None
            if rest[index] == "-m":
                if index + 1 >= len(rest):
                    return None
                return rest[index + 1].rsplit(".", 1)[-1] + ".py", rest[index + 2 :]
            index += 1
        if index >= len(rest):
            return None
        return Path(rest[index]).name, rest[index + 1 :]
    if "/" in command[0] or name.endswith((".py", ".sh")):
        return name, command[1:]
    return None


_AWK_PROGRAMS = frozenset({"awk", "gawk", "mawk", "nawk", "busybox-awk"})
_AWK_VALUED = frozenset({"-v", "-F", "--assign", "--field-separator", "-W"})
#: A print/printf statement's output redirection: ``print … > target`` / ``>>`` / ``|``.
_AWK_PRINT_REDIRECT = re.compile(r"\bprintf?\b[^;{}\n]*?(>>?|\|&?)\s*(\"[^\"]*\"|[^\s;{}]+)")
#: awk constructs that run a command.
_AWK_RUNS = re.compile(r"\bsystem\s*\(|\|\s*&?\s*getline\b")


def _awk_targets(args: list[str]) -> list[str]:
    """Files an awk program writes: its print redirections (literal paths only) and, under
    ``-i inplace``, the files it is given; anything else that writes is undeterminable."""
    if any(word == "-f" or word.startswith("--file") for word in args):
        raise _Undeterminable("awk runs a program file the command does not show")
    rest = _non_options(args, _AWK_VALUED)
    in_place = (
        any(
            word == "inplace" and index and args[index - 1] in {"-i", "--include"}
            for index, word in enumerate(args)
        )
        or "-iinplace" in args
    )
    if not rest:
        return []
    program, files = rest[0], rest[1:]
    if _AWK_RUNS.search(program):
        raise _Undeterminable("the awk program runs a command")
    targets: list[str] = []
    for match in _AWK_PRINT_REDIRECT.finditer(program):
        operator, target = match.group(1), match.group(2)
        if operator.startswith("|"):
            raise _Undeterminable("the awk program pipes output into a command")
        if not (target.startswith('"') and target.endswith('"')):
            raise _Undeterminable(f"the awk program writes to a computed target {target!r}")
        targets.append(target[1:-1])
    if in_place:
        targets.extend(files)
    return targets


#: Programs that only read, filter or print what they are fed and never run it as a
#: program, plus shell builtins and list keywords. Everything not listed here (and not
#: judged by name below) that is fed a program is undeterminable (CTO ANSWER round 2).
_DATA_CONSUMERS = frozenset(
    _READ_PROGRAMS
    | _PRINT_PROGRAMS
    | _NAVIGATION
    | {
        "jq",
        "yq",
        "gh",
        "egrep",
        "fgrep",
        "sort",
        "uniq",
        "cut",
        "tr",
        "column",
        "fmt",
        "fold",
        "nl",
        "paste",
        "comm",
        "join",
        "tac",
        "rev",
        "expand",
        "unexpand",
        "numfmt",
        "base64",
        "base32",
        "xxd",
        "od",
        "hexdump",
        "sha1sum",
        "sha512sum",
        "cksum",
        "more",
        "zcat",
        "bzcat",
        "xzcat",
        "iconv",
        "date",
        "envsubst",
        "read",
        "mapfile",
        "readarray",
        "test",
        "[",
        "[[",
        "set",
        "export",
        "local",
        "declare",
        "readonly",
        "unset",
        "exit",
        "return",
        "for",
        "while",
        "until",
        "select",
        "case",
        "esac",
        "if",
        "then",
        "else",
        "elif",
        "fi",
        "do",
        "done",
        "{",
        "}",
        "(",
        ")",
        "!",
        "time",
        "wait",
        "sleep",
    }
)
#: Options that hand a program text its argument (``ex -c``, ``vim -c``, ``foo --eval``).
_PROGRAM_OPTION_WORDS = frozenset({"-c", "-e", "-E", "--eval", "--command", "--exec"})
#: A sed script command that writes a file or runs one (``w file``, ``W file``, ``e``).
_SED_WRITES = re.compile(r"\b[wW]\s+\S|(?:^|[;\n{])\s*[\d,$!/^.*\\]*e(?:\s|$)")


#: An editor-style write command and the file it names (``w f``, ``wq f``, ``:saveas f``).
_EDITOR_WRITE = re.compile(
    r"(?:^|[\n|;:])[ \t]*[\d,.$%'+\-]*[ \t]*(?:wq?a?|W|x|write|saveas|sav|update|up)!?"
    r"(?:[ \t]+(?P<target>[^\s|;]+))?[ \t]*(?=$|[\n|;])",
    re.MULTILINE,
)


def _program_option(word: str) -> bool:
    """A word that hands the program its next argument as a program text (``-c``,
    ``--eval``, or a short-option cluster ending in one: ``ex -sc``)."""
    if word in _PROGRAM_OPTION_WORDS:
        return True
    return bool(re.fullmatch(r"-[A-Za-z]+", word)) and word[-1] in "ceE"


#: Words a program text uses to change state: a mutation verb in any language or
#: data-language (SQL, ed, a DSL). Judged only for programs not judged by name.
_MUTATION_WORDS = re.compile(
    r"\b(?:write\w*|\w*put_?contents|save\w*|insert|update|delete|create|drop|alter|"
    r"replace|truncate|attach|vacuum|copy|move|rename|remove|unlink|mkdir|rmdir|touch|"
    r"chmod|chown|exec\w*|system|spawn\w*|popen|output|dump|backup|commit)\b",
    re.IGNORECASE,
)
#: Dot-commands (sqlite3 and alike) that write the file they name, and those that run one.
_DOT_WRITE = re.compile(r"(?m)^\s*\.(?:output|once|save|backup|excel|log)\s+(?:-\S+\s+)*(\S+)")
_DOT_RUNS = re.compile(r"(?m)^\s*\.(?:shell|system|import)\b")


def _fed_program_targets(
    program: str,
    args: list[str],
    segment: str,
    stdin: str | None,
    piped: str | None,
    fed: bool,
) -> list[str]:
    """Write targets of a program that is not judged by name and is not a data consumer.

    Its program texts are what it is fed (a pipe, a heredoc, a here-string), what follows
    a program option (``-c``, ``ex -sc``), and any argument that reads as a program
    (whitespace or ``;`` in it: ``sqlite3 db "select 1;"``). With no program text it
    writes nothing this rule sees. A program text it is fed but the command does not show,
    a shell escape (``!``) or a command-running dot-command is undeterminable. A visible
    write (an editor write command, a writing dot-command, or a mutation word) makes its
    file arguments and the named files its targets; a write with no target is
    undeterminable (fail closed)."""
    fed_texts: list[str] = []  # stdin, a pipe, a here-string, a program option
    arg_texts: list[str] = []  # positional arguments that read as a program
    files: list[str] = []
    skip = False
    for index, word in enumerate(args):
        if skip:
            skip = False
            continue
        if _program_option(word):
            if index + 1 < len(args):
                fed_texts.append(args[index + 1])
            skip = True
        elif word.startswith(("<", ">")) or re.match(r"\d*>|&>", word):
            break
        elif re.search(r"[\s;]", word):
            arg_texts.append(word)
        elif not word.startswith(("-", "+")):
            files.append(word)
    here_string = _here_string(segment)
    for source in (stdin, here_string):
        if source is not None:
            fed_texts.append(source)
    if fed:
        if piped is None:
            raise _Undeterminable(f"{program} is fed a program on a pipe the command does not show")
        fed_texts.append(piped)
    if _input_files(segment):
        raise _Undeterminable(f"{program} reads a program from a file on stdin")
    if not fed_texts and not arg_texts:
        return []
    # printf / echo -e / $'…' escapes the shell decodes before the program sees them.
    fed_texts = [text.replace("\\n", "\n").replace("\\t", "\t") for text in fed_texts]
    arg_texts = [text.replace("\\n", "\n").replace("\\t", "\t") for text in arg_texts]
    texts = fed_texts + arg_texts
    for text in texts:
        if "!" in text or _DOT_RUNS.search(text):
            raise _Undeterminable(f"the program fed to {program} can run a command")
    named: list[str] = []
    writes = False
    for text in texts:
        for match in _EDITOR_WRITE.finditer(text):
            writes = True
            if match.group("target"):
                named.append(match.group("target"))
        for match in _DOT_WRITE.finditer(text):
            writes = True
            named.append(match.group(1))
        if _MUTATION_WORDS.search(text):
            writes = True
    targets = named + files
    if fed_texts:
        # A program it is fed runs in a language this gate does not know: fail closed. It
        # may write its file arguments and the files an editor/dot write names; any other
        # write signal (a mutation word, a file-writing API, `open`) names a file the gate
        # cannot attribute, and a fed program with no file to write is unknown too.
        for text in fed_texts:
            if (
                _MUTATION_WORDS.search(text)
                or _FOREIGN_PROGRAM_WRITES.search(text)
                or re.search(r"\bopen\b", text, re.IGNORECASE)
            ):
                raise _Undeterminable(f"the program fed to {program} writes a file it computes")
        if not targets:
            raise _Undeterminable(f"{program} is fed a program and names no file it writes")
        return targets
    if not writes:
        return []  # an argument program with no visible write (`sqlite3 db "select 1;"`)
    if not targets:
        raise _Undeterminable(f"the program given to {program} writes, and names no file")
    return targets


def _pipe_fed_segments(text: str) -> set[str] | None:
    """Top-level segments of ``text`` whose stdin is a pipe (None when the text cannot
    be scanned: every segment is then treated as fed, fail closed)."""
    parse = _command_parse()
    scanned = parse._scan_records(parse.strip_heredoc_bodies(text))
    if scanned is None:
        return None
    fed: set[str] = set()
    for before, after in zip(scanned.records, scanned.records[1:], strict=False):
        if before.op in {"|", "|&"}:
            fed.add(after.text)
    return fed


def _is_fed(segment: str, fed: set[str] | None) -> bool:
    return fed is None or segment.strip() in fed


#: A ``$NAME`` / ``${NAME}`` command word at the start of a command (after a list operator).
_COMMAND_VARIABLE = re.compile(
    r"(?P<lead>(?:\A|[;&|\n(])\s*)\$(?:\{(?P<braced>[A-Za-z_]\w*)\}|(?P<name>[A-Za-z_]\w*))(?=\s|$)"
)
#: Characters that would make a value's text mean more than its words when spliced in.
_SHELL_META = re.compile(r"[;&|<>()$`\\\n'\"]")


#: One `NAME=value` opening a command line, ended by `;`, `&&` or a newline.
_OPENING_VALUE = re.compile(
    r"\A\s*(?:export\s+)?(?P<name>[A-Za-z_]\w*)="
    r"(?:\"(?P<dq>[^\"]*)\"|'(?P<sq>[^']*)'|(?P<bare>[^\s;&|<>()$`'\"\\]*))"
    r"[ \t]*(?:;|&&|\n)"
)


def _opening_values(command: str) -> dict[str, str]:
    """``NAME=value`` settings that open ``command``, each ended by ``;``, ``&&`` or a
    newline: the only ones certain to have run before any later command of the line. A
    value is kept only when it is plain words (no shell metacharacters, quotes inside or
    expansions)."""
    found: dict[str, str] = {}
    rest = command
    while True:
        match = _OPENING_VALUE.match(rest)
        if match is None:
            return found
        value = next(v for v in match.group("dq", "sq", "bare") if v is not None)
        if match.group("dq") is not None:
            # Inside double quotes the shell expands $HOME; it is the one name resolved here.
            home = str(Path.home())
            value = value.replace("${HOME}", home).replace("$HOME", home)
        if value.strip() and not _SHELL_META.search(value):
            found[match.group("name")] = value
        else:
            found.pop(match.group("name"), None)
        rest = rest[match.end() :]


def _expand_command_variables(command: str, cwd: Path) -> str:
    """``command`` with each unquoted ``$NAME`` command word replaced by the plain value an
    opening setting of the same line gave it (``_opening_values``); otherwise unchanged.

    The shell word-splits such a word into the command it runs, so that command is what is
    judged. Without this, the shared parser also reads the words after ``$NAME`` as a
    command of their own, and a CTO's ``D="python3 …/cto_campaign.py decide"; $D ask
    --question "…checks write…"`` was refused as writing ``ask`` (CTO witness, lane
    GATE-EFFECT). A setting after the use, inside a subshell or behind a condition is not
    certain to have run, so its variable is left as written and judged as before (audit,
    CTO DIRECTIVE M-FR01-017)."""
    plain = _opening_values(command)

    def splice(found: re.Match[str]) -> str:
        name = found.group("braced") or found.group("name")
        value = plain.get(name)
        return found.group(0) if value is None else found.group("lead") + value

    return _COMMAND_VARIABLE.sub(splice, command)


def _segment_write_targets(
    segment: str,
    stdin: str | None,
    words: list[str],
    here: Path,
    variables: dict[str, list[str]],
    deadline: float,
    clock: Callable[[], float],
    depth: int = 0,
    piped: str | None = None,
    fed: bool = False,
    throwaway: Callable[[Path], bool] | None = None,
) -> list[Path]:
    """Every path one command segment writes, judged from ``here``; else raise.

    ``fed`` says a pipe feeds the segment's stdin; ``piped`` is that pipe's content when
    the segment before shows it (``echo … | python3``): the program an interpreter or a
    shell reading stdin would run."""
    raw: list[str] = list(_redirect_targets(segment))
    command = _peel_launchers(words)
    paths: list[Path] = []

    def nested(text: str, where: Path) -> list[Path]:
        if depth >= _MAX_COMMAND_DEPTH:
            raise _Undeterminable("program commands nest too deep")
        try:
            inner = _executed_segments(text)
        except _TooDeep:
            raise _Undeterminable("program commands nest too deep") from None
        found: list[Path] = []
        previous: tuple[str, str | None] | None = None
        inner_fed = _pipe_fed_segments(text)
        for inner_segment, inner_stdin in inner:
            try:
                inner_words = shlex.split(inner_segment, comments=True)
            except ValueError:
                inner_words = _tolerant_words(inner_segment)
            is_fed = _is_fed(inner_segment, inner_fed)
            found.extend(
                _segment_write_targets(
                    inner_segment,
                    inner_stdin,
                    inner_words,
                    where,
                    variables,
                    deadline,
                    clock,
                    depth + 1,
                    piped=_literal_stdout(*previous) if previous and is_fed else None,
                    fed=is_fed,
                    throwaway=throwaway,
                )
            )
            previous = (inner_segment, inner_stdin)
        return found

    if command:
        program = Path(command[0]).name
        args = command[1:]
        tool = _script_tool(command)
        if tool is not None:
            name, tool_args = tool
            verbs = _REPO_WRITE_TOOLS.get(name, frozenset())
            if name in _REPO_WRITE_TOOLS and (verbs is None or verbs.intersection(tool_args)):
                raise _Undeterminable(f"{name} is a repository render/write tool")
            if _SCRIPT_WRITE_WORDS.intersection(tool_args):
                raise _Undeterminable(f"{name} is asked to render or write files")
            module = Path(name).stem
            if module in _FORMATTERS:
                # `python3 -m ruff format`, `uv run black`: the formatter behind a runner.
                triggers = _FORMATTERS[module]
                if triggers is None or triggers.intersection(tool_args):
                    raise _Undeterminable(f"{module} rewrites the files it is pointed at")
        if program in _FORMATTERS:
            triggers = _FORMATTERS[program]
            if triggers is None or triggers.intersection(args):
                raise _Undeterminable(f"{program} rewrites the files it is pointed at")
        if program in _AWK_PROGRAMS:
            raw.extend(_awk_targets(args))
        paths.extend(_program_targets(command, stdin, here, nested, segment=segment, piped=piped))
        paths.extend(_shell_stdin_targets(command, stdin, segment, piped, here, nested))
        judged_by_name = (
            tool is not None
            or _command_parse().is_interpreter(command[0])
            or program in _STDIN_SHELLS
            or program in _AWK_PROGRAMS
            or program in _ARGUMENT_WRITERS
            or program in _IN_PLACE_EDITORS
            or program in {"git", "find", "dd", "xargs", "sed"}
        )
        if not judged_by_name and program not in _DATA_CONSUMERS:
            # CTO ANSWER round 2: a program fed a program (stdin, a here-string, an input
            # file, or a program option) is judged on what that program can write.
            raw.extend(_fed_program_targets(program, args, segment, stdin, piped, fed))
        if program == "sed":
            scripts = [
                args[index + 1]
                for index, word in enumerate(args[:-1])
                if word in {"-e", "--expression"}
            ] or _non_options(args)[:1]
            if any(_SED_WRITES.search(script) for script in scripts) or "-f" in args:
                raise _Undeterminable("the sed script writes a file or runs a command")
        if program == "sort":
            raw.extend(args[index + 1] for index, word in enumerate(args[:-1]) if word == "-o")
            raw.extend(word.split("=", 1)[1] for word in args if word.startswith("--output="))
        if program == "uniq":
            raw.extend(_non_options(args)[1:2])
        if program == "git":
            # Auditor round 6: read verbs that write (`--output`, `-o`) or run a program
            # (`-c core.pager=…`, `GIT_PAGER=…`, `--ext-diff`).
            outputs, opaque = _git_side_effects(list(words))
            if opaque:
                raise _Undeterminable(opaque)
            raw.extend(outputs)
        if program in _ARGUMENT_WRITERS or program == "dd":
            raw.extend(_argument_targets(program, args))
            if program == "patch":
                given = _patch_argument(command)
                text: str | None = stdin
                if given:
                    try:
                        source = Path(given) if Path(given).is_absolute() else here / given
                        text = source.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        text = None
                if text is None:
                    raise _Undeterminable("patch reads a patch the command does not show")
                raw.extend(match.group(1) for match in _PATCH_PATHS.finditer(text))
        elif program in _IN_PLACE_EDITORS and _writes_arguments(command):
            raw.extend(_in_place_targets(args))
        elif program == "find":
            raw.extend(_find_targets(args))
        elif program == "git":
            paths.extend(_git_targets(command, here, stdin, deadline, clock, throwaway))
    known = dict(variables)
    known.setdefault("HOME", [str(Path.home())])
    known.setdefault("PWD", [str(here)])
    for word in raw:
        if "$(" in word or "`" in word or word.startswith(("(", "<(", ">(")):
            raise _Undeterminable(f"the target {word!r} is computed when the command runs")
        expanded = os.path.expanduser(word)
        for match in _VARIABLE.finditer(expanded):
            name = match.group(1) or match.group(2)
            if name not in known:
                raise _Undeterminable(f"the target {word!r} depends on ${name}")
        if "$" in _VARIABLE.sub("", expanded):
            raise _Undeterminable(f"the target {word!r} uses an expansion the gate cannot read")
        for token in _expand_word(expanded, known, here):
            if not token:
                raise _Undeterminable(f"the target {word!r} expands to nothing")
            candidate = Path(token)
            paths.append(candidate if candidate.is_absolute() else here / candidate)
    return paths


#: The one history move a CTO may make in its own clone (lane GATE-FX-2, item 2): catch up
#: with the integration branch. Every other merge, a dirty tree, another target or another
#: clone keeps the classification above (an undeterminable work-tree rewrite).
_FF_SYNC_TARGET = "origin/main"
_FF_SYNC_OPTIONS = frozenset({"--ff-only", "-q", "--quiet"})


def _toplevel(path: Path) -> Path | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = proc.stdout.decode(errors="replace").strip()
    return Path(os.path.realpath(out)) if proc.returncode == 0 and out else None


def cto_ff_sync(words: list[str], here: Path, own: Path) -> bool:
    """True when ``words`` is exactly ``git [-C <dir>] merge --ff-only origin/main`` run in
    the session's own clone (``own``'s repository), on a clean tree, with origin/main a
    remote-tracking branch.

    Judged by effect: a fast-forward to the integration branch writes only what is already
    merged on origin/main, so it authors nothing. Anything that can do more is not this form:
    a program git would run (``-c``, an environment assignment, a launcher), another option
    (``--squash``, ``--no-ff``, a strategy, a message), another target, a dirty or untracked
    tree (ignored files do not count), or a repository other than the session's own."""
    if len(words) < 3 or words[0] != "git":
        return False
    rest = words[1:]
    repo = here
    if rest[:1] == ["-C"]:
        if len(rest) < 2:
            return False
        step = Path(os.path.expanduser(rest[1]))
        repo = step if step.is_absolute() else here / step
        rest = rest[2:]
    if rest[:1] != ["merge"]:
        return False
    args = rest[1:]
    if "--ff-only" not in args:
        return False
    if any(word.startswith("-") and word not in _FF_SYNC_OPTIONS for word in args):
        return False
    if [word for word in args if not word.startswith("-")] != [_FF_SYNC_TARGET]:
        return False
    top, own_top = _toplevel(repo), _toplevel(own)
    if top is None or own_top is None or top != own_top:
        return False
    # The word git merges is `origin/main`, which git resolves through refs/heads and
    # refs/tags before refs/remotes (gitrevisions). A local branch or tag of that name would
    # move HEAD somewhere else, so the exemption holds only when no such ref exists and the
    # word names exactly the remote-tracking branch (auditor round 1, 50dbb489).
    tracking = _resolves(top, "refs/remotes/origin/main")
    if tracking is None or _resolves(top, _FF_SYNC_TARGET) != tracking:
        return False
    for shadow in ("refs/heads/origin/main", "refs/tags/origin/main", "refs/origin/main"):
        if _git_out(top, "rev-parse", "--verify", "-q", shadow) is not None:
            return False
    try:
        status = subprocess.run(
            ["git", "-C", str(top), "status", "--porcelain", "--untracked-files=all"],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return status.returncode == 0 and not status.stdout.strip()


#: The Claude Code session scratchpad: ``<tmp>/claude-<uid>/s/<id>/scratchpad``.
_CLAUDE_SCRATCHPAD = re.compile(
    r"^(?P<tmp>/.*)/claude-(?P<uid>\d+)/s/(?P<sid>[^/]+)/scratchpad(?:/|$)"
)

#: Which session owns which Claude Code scratchpad (B4 GATE-SCRATCHPAD). Nothing the gate
#: sees ties a scratchpad id (``s/<id>``) to the hook's ``session_id``, so the binding is a
#: first claim: a session's first scratchpad write binds that id to the session, and from
#: then on only that session may write there and that session may write in no other
#: Claude Code scratchpad. ``<dir>/<scratchpad id>`` names the owning session and
#: ``<dir>/by-session/<session id>`` names the session's one scratchpad.
SCRATCHPAD_CLAIMS_DIR = Path.home() / ".l9" / "scratchpad-claims"
#: The store's name. This module is the store's intended writer (claim_scratchpad); the
#: accident barrier in claim_store_bash_decision refuses visible writes to it for every role
#: (audit #1828 F1: a CTO may write .l9/**). It is not a security boundary.
_CLAIM_STORE_NAME = "scratchpad-claims"


def in_claim_store(path: Path | str) -> bool:
    """True when ``path`` is the scratchpad claim store or inside it, as written or resolved.

    Both the configured store and the canonical ``~/.l9/scratchpad-claims`` are where the
    claim store lives; the accident barrier in ``claim_store_bash_decision`` refuses visible
    writes to them."""
    bases: set[str] = set()
    for root in (SCRATCHPAD_CLAIMS_DIR, Path.home() / ".l9" / _CLAIM_STORE_NAME):
        bases |= {os.path.normpath(str(root)), os.path.realpath(str(root))}
    text = str(path)
    forms = {os.path.normpath(text), os.path.realpath(text)}
    return any(
        form == base or form.startswith(base.rstrip("/") + "/") for form in forms for base in bases
    )


#: find primaries that write, delete or run a program on each file found.
_FIND_ACTIONS = frozenset({"-exec", "-execdir", "-ok", "-okdir", "-delete"})

#: Programs that run a command on operands read from stdin (``ls | xargs rm``).
_STDIN_OPERAND_RUNNERS = frozenset({"xargs", "parallel"})

#: A home-directory reference in a command or an inline program (``~``, ``$HOME``,
#: ``Path.home()``, ``expanduser``, ``os.environ['HOME']``, ``homedir``).
_HOME_REFERENCE = re.compile(r"(?:^|[\s'\"=(:])~|\bHOME\b|\bhome\s*\(|expanduser|homedir", re.I)


def _covers_claim_store(path: str) -> bool:
    """True when ``path`` is the claim store, inside it, or an ancestor of it (a walk or a
    recursive delete from it reaches the store). A sibling such as ``~/.l9/gov-worktrees``
    is neither."""
    forms = {os.path.normpath(path)}
    try:
        forms.add(os.path.realpath(path))
    except OSError:
        pass
    stores: set[str] = set()
    for root in (SCRATCHPAD_CLAIMS_DIR, Path.home() / ".l9" / _CLAIM_STORE_NAME):
        stores |= {os.path.normpath(str(root)), os.path.realpath(str(root))}
    for form in forms:
        for store in stores:
            if form == store or form.startswith(store + "/"):
                return True
            if store.startswith(form.rstrip("/") + "/"):
                return True
    return False


#: A working-directory change inside an inline program (Python, Ruby, Node, Perl, shell).
_INLINE_CHDIR = re.compile(r"(?<![-\w])(?:os\.|Dir\.|process\.|posix\.)?f?chdir(?:\s*\(|\s+[\"'$])")


def _runs_at_state_root(here: Path) -> bool:
    """True when ``here`` is the claim store, inside it, or any ancestor of it (``~/.l9``,
    the home directory, ``/``): a relative path an inline program builds there can name the
    store without any word of the command doing so (audit #1828 sections 3 and 4). A
    sibling such as ``~/.l9/gov-worktrees/<w>`` is none of these."""
    return _covers_claim_store(str(here))


def _reaches_state_root(text: str, variables: dict[str, list[str]], here: Path) -> bool:
    """True when the segment runs at an ancestor of the claim store or inside it
    (``_runs_at_state_root``), when a word of ``text`` (or the value of a ``NAME=value``
    assignment or of a ``--option=value``), as the shell would expand it, covers the claim store
    (``_covers_claim_store``), or when, next to a home reference (``Path.home()``, ``~``,
    ``$HOME``), it names ``.l9`` as a path component the way an inline program spells it."""
    if _runs_at_state_root(here):
        return True
    # An inline program that moves its own working directory can build any relative path
    # from there; where it lands is not determinable, so it fails closed (audit section 5).
    if _INLINE_CHDIR.search(text):
        return True
    homeward = bool(_HOME_REFERENCE.search(text))
    try:
        parsed = shlex.split(text, comments=True)
    except ValueError:
        parsed = _tolerant_words(text)
    words: list[str] = []
    for word in parsed:
        words.append(word)
        assigned = _ASSIGNMENT.fullmatch(word)
        if assigned and assigned.group(2):
            words.append(assigned.group(2))
        elif word.startswith("--") and "=" in word:
            # a long option's attached value (``env --chdir=<dir>``, ``--output=<file>``)
            words.append(word.split("=", 1)[1])
        elif len(word) > 2 and word[0] == "-" and word[1] != "-":
            # a short option's attached value (``env -C<dir>``, ``-o<file>``)
            words.append(word[2:])
    for word in words:
        for token in _expand_word(os.path.expanduser(word), variables, here) or [word]:
            candidate = Path(token) if Path(token).is_absolute() else here / token
            if (token.startswith(("/", "~", ".")) or "/" in token) and _covers_claim_store(
                candidate.as_posix()
            ):
                return True
            if homeward and ".l9" in re.split(r"[^A-Za-z0-9_.-]+", token):
                return True
    return False


#: Environment variables that make an interpreter or a shell load or run code the command
#: does not show (a startup file, a preload, a debugger hook, an option string). A swarm
#: child that sets one is refused whatever it then runs (audit #1828 section 7).
_INTERPRETER_HOOK_ENV = re.compile(
    r"PYTHON\w*|NODE_OPTIONS|NODE_PATH|NODE_REPL_EXTERNAL_MODULE|RUBYOPT|RUBYLIB|"
    r"PERL5OPT|PERL5LIB|PERLLIB|PERL5DB|PERL_UNICODE|LUA_INIT\w*|LUA_PATH\w*|LUA_CPATH\w*|"
    r"PHPRC|PHP_INI_SCAN_DIR|LD_PRELOAD|LD_LIBRARY_PATH|LD_AUDIT|DYLD_\w+|BASH_ENV|ENV|"
    r"ZDOTDIR|SHELLOPTS|BASHOPTS|PROMPT_COMMAND|PS4|AWKPATH|AWKLIBPATH|JAVA_TOOL_OPTIONS|"
    r"_JAVA_OPTIONS"
)

#: Interpreters that run program text given inline, beyond the ones command_parse knows.
_EXTRA_INLINE_INTERPRETERS = frozenset({"lua", "luajit", "osascript", "tclsh", "wish", "Rscript"})

#: awk dialects. awk has no eval, so a program that names none of these cannot run a
#: command or write a file; one that names any of them can.
_AWK = frozenset({"awk", "gawk", "mawk", "nawk", "busybox-awk"})
_AWK_EFFECT = re.compile(r"system|>|\||getline|@include|@load")
#: The only awk options the rule admits, each taking one value (attached or the next word):
#: ``-F`` (field separator) and ``-v`` (variable). Any other option, every ``-W…`` and
#: ``--…`` form included, may load a program file or extension and is refused (audit
#: #1828 section 9: mawk ``-W exec <file>``).
_AWK_INERT_VALUED_OPTIONS = frozenset({"-F", "-v"})

#: Exact commands a swarm child may run although they carry an inline program, matched as
#: whole strings. Deliberately empty: no inline program is admitted by judging its text.
_CHILD_INLINE_ALLOWED: frozenset[str] = frozenset()


def _sets_interpreter_hook(words: list[str]) -> str | None:
    """The interpreter-hook variable a segment assigns (``NAME=value`` as a prefix, through
    ``env`` or ``export``), else None."""
    for word in words:
        assigned = _ASSIGNMENT.fullmatch(word)
        if assigned and _INTERPRETER_HOOK_ENV.fullmatch(assigned.group(1)):
            return assigned.group(1)
    return None


def _runs_inline_program(command: list[str]) -> bool:
    """True when an interpreter segment runs program text rather than a script file (which
    the gate does not read): ``-c``/``-e``/``eval``, or a program read from stdin (a
    heredoc, a here-string, a pipe, or input the command does not show). ``-m <module>``,
    a script path and an informational option (``--version``) run no inline program."""
    if not command:
        return False
    name = Path(command[0]).name
    if not (_command_parse().is_interpreter(command[0]) or name in _EXTRA_INLINE_INTERPRETERS):
        return False
    argv: list[str] = [command[0]]
    for word in command[1:]:
        if word.startswith("<") or re.match(r"\d*>|&>", word):
            break
        argv.append(word)
    if _INFORMATIONAL_OPTIONS.intersection(argv[1:]):
        return False
    program, _index = _interpreter_program(argv)
    if program is not None:
        return True
    if len(argv) >= 3 and argv[1] in {"eval", "e"}:
        return True
    if "-m" in argv[1:]:
        return False
    scripts = _non_options(argv[1:])
    return not scripts or scripts[0] == "-"


def _awk_can_act(command: list[str]) -> bool:
    """True when an awk segment can run a command or write a file. Options are an
    allowlist (``_AWK_INERT_VALUED_OPTIONS`` and ``--``); any other option may load code
    the gate does not see. The program is the first operand and is refused when it names
    an effect, or when there is none."""
    args = command[1:]
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--":
            index += 1
            break
        if not word.startswith("-") or word == "-":
            break
        option = word[:2]
        if option not in _AWK_INERT_VALUED_OPTIONS:
            return True
        index += 1 if len(word) > 2 else 2
    program = args[index] if index < len(args) else ""
    return bool(_AWK_EFFECT.search(program)) or not program


def _child_inline_decision(words: list[str], segment: str, law: str) -> Decision | None:
    """A swarm child runs no inline interpreter program and sets no interpreter hook: the
    gate does not judge program text, so such a program is refused outright (audit #1828
    sections 2-7, CTO decision). Part of an accident barrier, not a security boundary (see
    ``claim_store_bash_decision``)."""
    if segment.strip() in _CHILD_INLINE_ALLOWED:
        return None
    advice = "write files with the Edit or Write tool"
    hook = _sets_interpreter_hook(words)
    if hook is not None:
        return Decision(
            False,
            f"a swarm child sets {hook}, which makes an interpreter run code the command "
            f"does not show; {advice}; {law}",
        )
    command = _peel_launchers(list(words))
    if not command:
        return None
    name = Path(command[0]).name
    if name in _AWK:
        if _awk_can_act(command):
            return Decision(
                False,
                f"a swarm child's {name} program can run a command or write a file; "
                f"{advice}; {law}",
            )
        return None
    if _runs_inline_program(command):
        return Decision(
            False,
            f"a swarm child runs no inline {name} program (-c, -e, eval, heredoc, "
            f"here-string or stdin): what it writes cannot be determined; {advice}; {law}",
        )
    return None


def claim_store_bash_decision(
    command: str,
    cwd: Path,
    *,
    budget_s: float = BASH_DECISION_BUDGET_S,
    clock: Callable[[], float] = time.monotonic,
    child: bool = False,
) -> Decision | None:
    """Refuse a Bash command whose visible effect reaches the claim store.

    This is an accident barrier, not a security boundary; a child running arbitrary
    programs can bypass it. It reads only the command text: a script file, a tool that runs
    a command from its own arguments, or a path a program computes is not seen (audit
    #1828 F5, recorded residual risk). An owner-verifiable store is lane
    GATE-SCRATCHPAD-B.

    What it refuses, for every role: a write target the command shows that resolves into
    the store, the way the CTO write-target scan resolves it (quoting, variables, ``cd``,
    nested shells); and a write the scan cannot determine (``find -exec``, ``xargs``, a
    glob) when a resolved word, an attached option value or the working directory covers
    the store or an ancestor of it. For a swarm child (``child``) it also refuses every
    inline interpreter program and every interpreter-hook environment assignment
    (``_child_inline_decision``; audit #1828 sections 2-7, CTO decision). None = no
    ruling."""
    law = (
        f"{SCRATCHPAD_CLAIMS_DIR} decides which session owns which scratchpad; only the "
        "binding gate may write it; do not write or delete it with a command "
        "(audit #1828)."
    )
    if not command.strip():
        return None
    deadline = clock() + budget_s
    try:
        judged = _executed_segments(command)
    except _TooDeep:
        judged = [(command, None)]
    variables = _command_variables(judged, cwd)
    leading = _leading_cd(command, cwd)
    cwds: list[Path] = [leading or cwd]
    previous: tuple[str, str | None] | None = None
    fed_segments = _pipe_fed_segments(command)
    for segment, stdin in judged:
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            words = _tolerant_words(segment)
        is_fed = _is_fed(segment, fed_segments)
        piped = _literal_stdout(*previous) if previous and is_fed else None
        previous = (segment, stdin)
        if child:
            inline = _child_inline_decision(words, segment, law)
            if inline is not None:
                return inline
        for here in list(cwds):
            try:
                targets = _segment_write_targets(
                    segment, stdin, words, here, variables, deadline, clock, piped=piped, fed=is_fed
                )
            except _Undeterminable as exc:
                if _reaches_state_root(segment, variables, here):
                    return Decision(
                        False,
                        f"cannot determine what {segment.strip()[:120]!r} writes ({exc}) and it "
                        f"reaches ~/.l9; {law}",
                    )
                continue
            for target in targets:
                if in_claim_store(target):
                    return Decision(
                        False, f"{segment.strip()[:120]!r} writes {target.as_posix()}; {law}"
                    )
            # find's actions run on whatever it walks; the scan models no target for them.
            program = _peel_launchers(words)
            if (
                program
                and Path(program[0]).name == "find"
                and _FIND_ACTIONS.intersection(program[1:])
                and _reaches_state_root(segment, variables, here)
            ):
                return Decision(
                    False,
                    f"{segment.strip()[:120]!r} runs find actions over ~/.l9, the claim "
                    f"store's parent; {law}",
                )
            # xargs runs its command on operands read from stdin, which the scan never sees.
            if _STDIN_OPERAND_RUNNERS.intersection(
                Path(word).name for word in words
            ) and _reaches_state_root(segment, variables, here):
                return Decision(
                    False,
                    f"{segment.strip()[:120]!r} runs a command on operands it reads from "
                    f"stdin, at or inside ~/.l9, the claim store's parent; {law}",
                )
        for target in _cd_targets(words, cwds, variables):
            if target not in cwds:
                cwds.append(target)
    return None


#: Claude Code sets it in the hook process to the session id its hook payload carries.
SESSION_ID_ENV = "CLAUDE_CODE_SESSION_ID"
_CLAIM_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")


def _read_claim(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _write_claim(path: Path, value: str) -> str | None:
    """Create ``path`` holding ``value`` unless it exists; return what it holds after."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return _read_claim(path)
    except OSError:
        return None
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(value)
    return value


def claim_scratchpad(scratch_id: str, session_id: str | None) -> bool:
    """True when Claude Code scratchpad ``scratch_id`` is ``session_id``'s own (first claim).

    Fail closed: no session id, a malformed id, another session's claim, a session that
    already owns a different scratchpad, or an unwritable claim store all refuse."""
    if not session_id or not _CLAIM_NAME.match(scratch_id) or not _CLAIM_NAME.match(session_id):
        return False
    owner_path = SCRATCHPAD_CLAIMS_DIR / scratch_id
    mine_path = SCRATCHPAD_CLAIMS_DIR / "by-session" / session_id
    owner = _read_claim(owner_path)
    if owner is not None:
        return owner == session_id
    mine = _read_claim(mine_path)
    if mine is not None and mine != scratch_id:
        return False
    if _write_claim(mine_path, scratch_id) != scratch_id:
        return False
    return _write_claim(owner_path, session_id) == session_id


def _scratch_root_names() -> tuple[str, ...]:
    from git_guardrails import SCRATCH_ROOT_ENV  # noqa: PLC0415 - one list of scratch roots

    return tuple(SCRATCH_ROOT_ENV)


def _scratch_roots(env: Any) -> list[str]:
    roots: list[str] = []
    for name in _scratch_root_names():
        value = (env or {}).get(name) or ""
        if value.strip() and Path(value).is_absolute():
            roots.append(os.path.normpath(value))
    return roots


def in_session_scratchpad(path: Path, env: Any, session_id: str | None = None) -> bool:
    """True when ``path`` is inside this session's own scratchpad (lane GATE-FX-2, item 3).

    A scratchpad is a root an environment variable names (``git_guardrails.SCRATCH_ROOT_ENV``)
    or the Claude Code layout ``<tmp>/claude-<uid>/s/<id>/scratchpad`` of this OS user (the
    temp directory is ``/tmp``, ``/private/tmp`` or the interpreter's temp directory). The
    path is judged as written and as resolved, so ``..`` and a symlink out of the scratchpad
    are not inside it.

    A Claude Code layout path counts only when it is the session's own scratchpad
    (``claim_scratchpad``). The session is ``session_id``, else the hook process's own
    ``CLAUDE_CODE_SESSION_ID`` (the same id Claude Code puts in the hook payload). Another
    session's scratchpad, any ``/tmp`` path outside the layout, and no session are refused."""
    import tempfile  # noqa: PLC0415

    forms = {os.path.normpath(path.as_posix()), os.path.realpath(path.as_posix())}
    roots = _scratch_roots(env)
    session = session_id or str((env or {}).get(SESSION_ID_ENV) or "") or None
    tmps = {"/tmp", "/private/tmp", os.path.normpath(tempfile.gettempdir())}

    def inside(form: str) -> bool:
        for root in roots:
            for base in {root, os.path.realpath(root)}:
                if form == base or form.startswith(base.rstrip("/") + "/"):
                    return True
        match = _CLAUDE_SCRATCHPAD.match(form)
        if not (match and match.group("tmp") in tmps and int(match.group("uid")) == os.getuid()):
            return False
        return claim_scratchpad(match.group("sid"), session)

    return all(inside(form) for form in forms)


def _scratch_redirects(
    segment: str,
    stdin: str | None,
    here: Path,
    variables: dict[str, list[str]],
    env: Any,
) -> list[str]:
    """Normalised redirect targets of ``segment`` that land in the session scratchpad.

    Only a command's redirected output qualifies: a segment fed a heredoc or a here-string is
    writing text it authored, not capturing output, so it gets none."""
    if stdin is not None or _here_string(segment) is not None:
        return []
    found: list[str] = []
    for word in _redirect_targets(segment):
        if "$(" in word or "`" in word:
            continue
        expanded = os.path.expanduser(word)
        if any(
            (match.group(1) or match.group(2)) not in variables
            for match in _VARIABLE.finditer(expanded)
        ):
            continue
        for token in _expand_word(expanded, variables, here):
            if not token or _GLOB_CHARS.intersection(token):
                continue
            candidate = Path(token) if Path(token).is_absolute() else here / token
            if in_session_scratchpad(candidate, env):
                found.append(os.path.normpath(candidate.as_posix()))
    return found


#: What an auditor's shell command may write, and what to do instead.
AUDITOR_WRITE_LAW = (
    "an auditor writes test paths (tests/**, **/tests/**, **/test_*.py) and its evidence (its "
    "own session scratchpad, with throwaway clones and copies in it, and .l9/**), whichever "
    "tool or shell command does the writing. To try a product change, clone or copy the "
    f"repository into the scratchpad and change it there. {ROLE_LAW}."
)


#: Git settings that separate the work tree or the repository from the current directory.
_GIT_ELSEWHERE = re.compile(
    r"--work-tree\b|--git-dir\b|\bGIT_(?:WORK_TREE|DIR)=|\bcore\.worktree\b"
)
#: Path-like words of a command or program, for ``_stays_in_scratch``.
_NAMED_PATH = re.compile(
    r"(?<![\w./:@-])(?:~|\$HOME\b|\$\{HOME\}|\.\.)?(?:/[\w.@+%=-]+)+|(?<![\w./-])\.\.(?![\w.])"
)
#: Ways a program or a variable can lead out of the directory it runs in without naming one.
_LEADS_OUT = re.compile(
    r"\bexpanduser\b|\bPath\.home\b|\bhomedir\b|\bOLDPWD\b|\bcd\s*(?:-|$|[;&|\n])|(?<![\w./-])~(?![\w/])"
)


#: Attributes by which a Python program reaches a directory it does not spell out.
_PY_LEADS_OUT = frozenset({"parent", "parents", "home", "expanduser", "environ", "getenv", "argv"})
#: Modules whose calls can run another program; their strings are commands, not prose.
_PY_RUNS = frozenset({"subprocess", "os.system", "os.popen", "pty", "ctypes", "importlib"})


def _python_named_texts(program: str) -> list[str] | None:
    """The strings of a Python program that can name a path; None when that cannot be told.

    Text with a space in it is prose (the body of a verdict, say) unless it begins like a
    path. Not told of a program that can run another one. One that reaches a directory
    without spelling it out counts as naming a path outside the scratchpad."""
    import ast  # noqa: PLC0415

    try:
        tree = ast.parse(program)
    except SyntaxError:
        return None
    texts: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            names = [alias.name for alias in node.names]
            names.append(getattr(node, "module", None) or "")
            if any(name.split(".")[0] in _PY_RUNS for name in names):
                return None
        elif isinstance(node, ast.Attribute):
            if node.attr in _PY_LEADS_OUT:
                return ["/a/computed/directory"]
            if _py_name(node) in _PY_RUNS:
                return None
        elif isinstance(node, ast.Name) and node.id in _PY_OPAQUE:
            return None
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
            if not re.search(r"\s", text.strip()) or text.lstrip().startswith(("/", "~", "..")):
                texts.append(text)
    return texts


def _stays_in_scratch(
    segment: str,
    stdin: str | None,
    here: Path,
    variables: dict[str, list[str]],
    scratch: Callable[[Path], bool],
) -> bool:
    """True when a segment whose writes cannot be read runs inside the auditor's scratchpad
    and names nothing outside it, so what it changes is a throwaway copy.

    Running a program is no write to it: the program word and the script an interpreter runs
    may lie elsewhere (the account's own Python, for example). Every other path named, in the
    words, in a program fed on stdin or in a variable the segment uses, has to be inside."""
    if not scratch(here):
        return False
    try:
        words = shlex.split(segment, comments=True)
    except ValueError:
        words = _tolerant_words(segment)
    command = _peel_launchers(words)
    if not command:
        return False
    rest = list(command[1:])
    if _command_parse().is_interpreter(command[0]):
        script = next((i for i, word in enumerate(rest) if not word.startswith("-")), None)
        if script is not None and not {"-c", "-e", "-"}.intersection(rest[:script]):
            rest.pop(script)
    if stdin and Path(command[0]).name.startswith("python") and "-c" not in rest:
        named_texts = _python_named_texts(stdin)
        texts = [*rest, stdin] if named_texts is None else [*rest, *named_texts]
    else:
        texts = [*rest, stdin or ""]
    for text in list(texts):
        for match in _VARIABLE.finditer(text):
            name = match.group(1) or match.group(2)
            if name in {"HOME", "PWD"}:
                continue
            if name not in variables:
                return False
            texts.extend(variables[name])
    for text in texts:
        if _LEADS_OUT.search(text):
            return False
        for match in _NAMED_PATH.finditer(text):
            named = match.group(0)
            if "$" in named and "HOME" not in named:
                return False
            named = named.replace("${HOME}", "~").replace("$HOME", "~")
            path = Path(os.path.expanduser(named))
            path = path if path.is_absolute() else here / path
            if not _NON_FILE_TARGET.match(path.as_posix()) and not scratch(path):
                return False
    return True


#: ``NAME=$(command)`` standing on its own, without a nested substitution.
_CAPTURE = re.compile(
    r"(?<![\w$'\"-])(?P<name>[A-Za-z_]\w*)=\$\((?P<inner>(?:[^()'\"`\n]|\"[^\"()`]*\"|'[^']*')*)\)"
    r"(?=[ \t]*(?:[;&|\n]|\Z))"
)


def _open_captures(command: str) -> tuple[str, set[str]]:
    """``command`` with each ``NAME=$(inner)`` replaced by ``inner``, and those names.

    What the line writes is the same; the shared parser reads ``inner`` as the command it is
    instead of splitting the assignment into words. What the names hold is not known."""
    names = {match.group("name") for match in _CAPTURE.finditer(command)}
    return _CAPTURE.sub(lambda match: match.group("inner"), command), names


def _runs_held_program(command: str, name: str) -> bool:
    """True when ``command`` has ``$NAME`` where a program stands: first in a command, after
    a shell keyword, or behind a word that runs its arguments."""
    return bool(
        re.search(
            r"(?:\A|[;&|\n({`]|\$\(|\b(?:do|then|else|elif|if|while|until|eval|source|exec|command|env"
            r"|nohup|time|sudo|nice|xargs|timeout|parallel|stdbuf|setsid)\b"
            r"(?:\s+(?:-\S+|[\d.]+[smhd]?|[A-Za-z_]\w*=\S*))*"
            r"|\s-(?:c|exec|execdir|ok|okdir))"
            rf"\s*[\"']?\$(?:{name}\b|\{{{name}\}})",
            command,
        )
    )


def _entered_directory(command: str, cwd: Path) -> Path | None:
    """The directory ``command`` works in after the settings and ``cd``s that open it.

    ``_leading_cd`` takes one literal ``cd <dir> &&``. An auditor's commands open with
    ``S=<dir>; cd $S;`` or ``cd <dir>`` and a newline: a ``cd`` into a directory that exists
    does not fail, so what follows runs there. None when nothing opens the command that way
    or when it can go back to where it started."""
    here: Path | None = None
    plain = _opening_values(command)
    rest = command
    while True:
        setting = _OPENING_VALUE.match(rest)
        if setting is not None:
            rest = rest[setting.end() :]
            continue
        match = _OPENING_CD.match(rest)
        if match is None:
            break
        text = next(v for v in match.group("dq", "sq", "bare") if v is not None)
        text = _VARIABLE.sub(
            lambda m: plain.get(m.group(1) or m.group(2), m.group(0)), os.path.expanduser(text)
        )
        if "$" in text or "`" in text:
            break
        target = Path(text) if Path(text).is_absolute() else (here or cwd) / text
        target = Path(os.path.normpath(target))
        if not _is_directory(target):
            break
        here = target
        rest = rest[match.end() :]
    return None if here is None or _RETURNS_TO_START.search(rest) else here


#: ``cd <dir>`` opening a command line, ended by ``;``, ``&&`` or a newline.
_OPENING_CD = re.compile(
    r"\A\s*(?:cd|pushd)\s+(?:\"(?P<dq>[^\"]*)\"|'(?P<sq>[^']*)'|(?P<bare>(?!-)[^\s;&|<>()'\"\\*?\[\]]+))"
    r"[ \t]*(?:;(?!;)|&&|\n|\|\|\s*(?:exit|return)(?:\s+\d+)?\s*(?:;(?!;)|\n))"
)


def cto_bash_write_decision(
    command: str,
    cwd: Path,
    role: str | None,
    roles: Any,
    session_ids: tuple[str, ...] = (),
    *,
    budget_s: float = BASH_DECISION_BUDGET_S,
    clock: Callable[[], float] = time.monotonic,
    env: Any = None,
    auditor: bool = False,
) -> Decision | None:
    """Refuse a CTO Bash command that writes outside the CTO's scope (None = no ruling).

    Every write target is derived from the command's effect and judged by is_allowed_write;
    a target the command text cannot show is refused (fail closed). Non-CTO sessions get no
    ruling here.

    Two forms are judged by their effect as writing nothing the CTO authors (GATE-FX-2):
    ``git merge --ff-only origin/main`` in the session's own clean clone (``cto_ff_sync``),
    and a command's output redirected into the session's own scratchpad
    (``in_session_scratchpad``). Every other write keeps its classification.

    ``auditor`` runs the same check for an auditor's session instead, with the auditor's
    paths (``auditor_bash_write_decision``).
    """
    env = os.environ if env is None else env
    if role != (roles.ROLE_AUDITOR if auditor else roles.ROLE_CTO) or not command.strip():
        return None
    command = _expand_command_variables(command, cwd)
    deadline = clock() + budget_s
    law = (
        "a CTO does not code: it writes only .l9/**, its own "
        f"{END_SESSION_BRIEFS}/<session-id>/** and the paths its master granted it, whichever "
        f"tool or shell command does the writing (#1610). Dispatch a builder lane. {ROLE_LAW}."
    )
    who = "a CTO"
    scratch: Callable[[Path], bool] | None = None
    throwaway: Callable[[Path], bool] | None = None
    entered: Path | None = None
    captured: set[str] = set()
    if auditor:
        who = "an auditor"
        law = AUDITOR_WRITE_LAW
        own = next((sid for sid in session_ids if sid), None)

        def scratch(path: Path) -> bool:
            return in_session_scratchpad(path, env, own)

        throwaway = scratch
        if _GIT_ELSEWHERE.search(command):

            def throwaway(repo: Path) -> bool:
                raise _Undeterminable(f"git is pointed at another work tree than {repo}")

            scratch = None
        entered = _entered_directory(command, cwd)
        command, captured = _open_captures(command)
        # A setting that starts with $HOME is known: `P="$HOME/…/python"; $P -m pytest`.
        command = re.sub(
            r"(?<![\w$'\"])([A-Za-z_]\w*=\"?)\$(?:HOME\b|\{HOME\})",
            lambda match: match.group(1) + str(Path.home()),
            command,
        )

    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return Decision(False, f"cannot tell what this nested command writes (fail closed); {law}")
    if any(_xargs_writes(segment) for segment, _stdin in judged):
        return Decision(
            False,
            f"xargs hands a writer paths the command text does not show (fail closed); {law}",
        )
    variables = _command_variables(judged, cwd)
    for root_name in _scratch_root_names():
        value = env.get(root_name) if hasattr(env, "get") else None
        if value and root_name not in variables:
            variables[root_name] = [value]
    leading = entered if auditor else _leading_cd(command, cwd)
    for name in captured:
        variables.pop(name, None)
    cwds: list[Path] = [leading or cwd]
    verdicts: dict[str, bool] = {}
    previous: tuple[str, str | None] | None = None
    fed_segments = _pipe_fed_segments(command)
    for segment, stdin in judged:
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            words = _tolerant_words(segment)
        is_fed = _is_fed(segment, fed_segments)
        piped = _literal_stdout(*previous) if previous and is_fed else None
        previous = (segment, stdin)
        program = _peel_launchers(list(words))
        if auditor and program and (held := _VARIABLE.fullmatch(program[0])):
            # `P=<python>` set after the opening `cd`: judged as the program it holds.
            name = held.group(1) or held.group(2)
            home = str(Path.home())
            values = [
                value.replace("${HOME}", home).replace("$HOME", home)
                for value in dict.fromkeys(variables.get(name, []))
            ]
            if len(values) == 1 and values[0].strip() and not _SHELL_META.search(values[0]):
                words = [*shlex.split(values[0]), *program[1:]]
                program = _peel_launchers(list(words))
            elif name in {"PWD", "HOME"}:
                continue  # a directory: nothing runs (an argument the parser also lists)
            elif not _runs_held_program(command, name):
                continue  # an argument, which the shared parser also lists as a command
            elif program[1:2] == ["in"] and re.search(
                rf"\bcase\s+\"?\$\{{?{name}\}}?\"?\s+in\b", command
            ):
                continue  # the subject of a `case`, which the shared parser also lists as a command
        if program and _VARIABLE.fullmatch(program[0]):
            # The program is whatever the shell holds in that variable when the line runs;
            # this line did not set it first (`_expand_command_variables`), so what it
            # writes is unknown (audit, CTO DIRECTIVE M-FR01-017).
            return Decision(
                False,
                f"{segment.strip()[:120]!r} runs the program held in {program[0]}, which this "
                f"command does not set before it, so what it writes is undeterminable (fail "
                f"closed). {law}",
            )
        for here in list(cwds):
            if clock() > deadline:
                return _budget_denial(segment.strip()[:80], "CTO write-target scan", budget_s)
            if cto_ff_sync(words, here, cwd):
                continue
            try:
                targets = _segment_write_targets(
                    segment,
                    stdin,
                    words,
                    here,
                    variables,
                    deadline,
                    clock,
                    piped=piped,
                    fed=is_fed,
                    throwaway=throwaway,
                )
            except _Undeterminable as exc:
                if scratch and _stays_in_scratch(segment, stdin, here, variables, scratch):
                    continue
                return Decision(
                    False,
                    f"cannot determine what {segment.strip()[:120]!r} writes ({exc}); {who} "
                    f"session refuses an undeterminable write (fail closed). {law}",
                )
            # Redirected output into the scratchpad: exempt once per redirect, so the same
            # path written another way in this segment (`tee x > x`) is still judged.
            exempt = _scratch_redirects(segment, stdin, here, variables, env)
            program = _command_words(list(words))
            makes_dirs = bool(program) and Path(program[0]).name == "mkdir"
            for target in targets:
                key = os.path.normpath(target.as_posix())
                if key in exempt:
                    exempt.remove(key)
                    continue
                if makes_dirs and _own_brief_directory(roles.scope_path(Path(key)), session_ids):
                    # B5: `mkdir` of the session's own briefs directory (never a file there).
                    continue
                if key not in verdicts:
                    verdicts[key] = is_allowed_write(
                        role, target, cwd=here, session_ids=session_ids, roles=roles, env=env
                    )
                if not verdicts[key]:
                    return Decision(False, f"{segment.strip()[:120]!r} writes {key}; {law}")
        moved = _cd_targets(words, cwds, variables)
        if auditor and not moved and _command_words(list(words))[:1] in (["cd"], ["pushd"]):
            moved = [cwd]  # a directory the text does not show: judge from where it started too
        for target in moved:
            if target not in cwds:
                cwds.append(target)
    return None


def auditor_bash_write_decision(
    command: str,
    cwd: Path,
    role: str | None,
    roles: Any,
    session_ids: tuple[str, ...] = (),
    *,
    env: Any = None,
) -> Decision | None:
    """Refuse an auditor's Bash command that writes a product file (None = no ruling).

    One check for both roles: ``cto_bash_write_decision`` derives what the command writes,
    and ``is_allowed_write`` judges it with the auditor's paths."""
    return cto_bash_write_decision(command, cwd, role, roles, session_ids, env=env, auditor=True)


# --- end-of-turn backstop (Stop) ------------------------------------------------------------

#: Out-of-scope paths the backstop already blocked a stop on: it blocks once per new path.
BACKSTOP_LEDGER = Path(".l9") / "cto-mode" / "scope-backstop.json"


def _git_lines(repo: Path, *args: str) -> list[str] | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return [line for line in re.split(r"[\0\n]", proc.stdout) if line]


def out_of_scope_changes(
    workspace: Path,
    role: str | None,
    roles: Any,
    session_ids: tuple[str, ...] = (),
) -> list[str] | None:
    """Repository paths changed in ``workspace`` that ``role`` may not write.

    Changed means: tracked changes against HEAD (staged or not), untracked files git does
    not ignore, and files touched by commits not yet on the upstream branch. None when the
    worktree cannot be read (the caller reports that, never a clean result).
    """
    top_lines = _git_lines(workspace, "rev-parse", "--show-toplevel")
    if not top_lines:
        return None
    top = Path(top_lines[0].strip())
    tracked = _git_lines(top, "diff", "--name-only", "-z", "HEAD")
    untracked = _git_lines(top, "ls-files", "--others", "--exclude-standard", "-z")
    if tracked is None or untracked is None:
        return None
    changed = [*tracked, *untracked]
    if _git_lines(top, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"):
        changed.extend(_git_lines(top, "diff", "--name-only", "-z", "@{upstream}...HEAD") or [])
    return sorted(
        {
            rel
            for rel in changed
            if not is_allowed_write(role, top / rel, cwd=top, session_ids=session_ids, roles=roles)
        }
    )


def stop_backstop_decision(
    event: dict[str, Any],
    *,
    role_of: Callable[[str | None], str | None] | None = None,
) -> dict[str, Any] | None:
    """The Stop hook's answer for a CTO session with out-of-scope writes (None: say nothing).

    It blocks the stop once for each out-of-scope path not reported before, so the CTO reads
    it and hands the work to a builder; afterwards, and whenever Claude Code is already
    continuing because of a Stop hook, it only reports. Non-CTO sessions get no answer.
    """
    roles = _session_role()
    session_id = str(event.get("session_id") or "") or None
    role = (role_of or roles.role_of)(session_id)
    if role != roles.ROLE_CTO:
        return None
    workspace = Path(str(event.get("cwd") or os.getcwd()))
    own_ids = (session_id or "", roles.remote_session_id())
    found = out_of_scope_changes(workspace, role, roles, own_ids)
    if found is None:
        return {
            "systemMessage": (
                f"coding-agent scope backstop: cannot read the worktree at {workspace}; the "
                "CTO no-code rule is unverified for this turn (#1610)."
            )
        }
    if not found:
        return None
    ledger = workspace / BACKSTOP_LEDGER
    try:
        seen = set(json.loads(ledger.read_text(encoding="utf-8")).get("reported", []))
    except (OSError, ValueError, AttributeError):
        seen = set()
    fresh = [rel for rel in found if rel not in seen]
    listing = ", ".join(found[:10]) + (f" (+{len(found) - 10} more)" if len(found) > 10 else "")
    message = (
        f"coding-agent scope backstop: this CTO session's worktree carries changes outside "
        f".l9/**, its own end-session briefs and its granted paths: {listing}. A CTO does not "
        f"code (#1610): do not publish them; write CTO-BLOCKER naming them and dispatch a "
        f"builder lane. {ROLE_LAW}."
    )
    try:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(
            json.dumps({"reported": sorted(seen | set(found))}, indent=1) + "\n", encoding="utf-8"
        )
    except OSError:
        pass
    if fresh and not event.get("stop_hook_active"):
        return {"decision": "block", "reason": message}
    return {"systemMessage": message}


def stop_main(stdin: Any = None) -> int:
    """Stop hook entry point: print the backstop's answer, if any. Always exits 0."""
    try:
        event = json.load(stdin or sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(event, dict):
        return 0
    answer = stop_backstop_decision(event)
    if answer is not None:
        print(json.dumps(answer))
    return 0


# --- CTO assignment store (GATE-FX scope addition, CTO ANSWER / conformance-auditor CA-Q3) ---
#
# The CTO's per-session assignment records live in $HOME/.l9/cto/assignments/** (or the
# directory $L9_SESSION_ASSIGNMENT_DIR names). They are written by the CTO tooling's own
# process, never by a session's tools: every role is refused a write, move, delete or link
# into the store, through a file tool or any Bash write effect. Reads are never refused.
# The conformance campaign's A3 lane owns the store's observer and reader.

ASSIGNMENT_STORE_ENV = "L9_SESSION_ASSIGNMENT_DIR"
#: The swarm role gate's hold cache (swarm_role_gate.hold_cache_dir, #1667). The gate answers a
#: campaign repository's HOLD state from it, so a session that could write it could forge a
#: `clear` and launch past a HOLD ([M-80] auditor finding at a2ee1c8e). Only the gate's own hook
#: process writes it, and a hook is not a tool call, so no tool ruling here touches that write.
HOLD_CACHE_ENV = "L9_HOLD_CACHE_DIR"
_STORE_LAW = (
    "the CTO assignment store and the swarm gate's hold cache are written only by their own "
    "tooling's process; no session writes, moves, deletes or links into them through a tool "
    "(GATE-FX, conformance-auditor CA-Q3; #1667). Reads are allowed."
)


def assignment_store_roots(env: dict[str, str] | None = None) -> list[Path]:
    """The protected store directories (the CTO assignment store and the swarm gate's hold
    cache), as written and as resolved."""
    env = os.environ if env is None else env
    cto = Path.home() / ".l9" / "cto"
    raw = [cto / "assignments", cto / "hold-cache"]
    for name in (ASSIGNMENT_STORE_ENV, HOLD_CACHE_ENV):
        configured = (env.get(name) or "").strip()
        if configured:
            raw.append(Path(os.path.expanduser(configured)))
    roots: list[Path] = []
    for root in raw:
        normal = Path(os.path.normpath(os.path.abspath(root)))
        roots.append(normal)
        try:
            roots.append(normal.resolve())
        except (OSError, RuntimeError):
            pass
    return list(dict.fromkeys(roots))


def _within(path: Path, roots: list[Path]) -> bool:
    return any(path == root or root in path.parents for root in roots)


def assignment_store_decision(
    path: Path, tool_name: str, role: str | None, *, env: dict[str, str] | None = None
) -> Decision | None:
    """Refuse a write, move, delete or link into the assignment store (None: not touched).

    Applies to every role. ``path`` is judged as written (normalised) and as resolved, so
    a symlink that leads into the store is refused; a path that names the store but cannot
    be resolved is refused (fail closed).
    """
    roots = assignment_store_roots(env)
    normal = Path(os.path.normpath(os.path.abspath(path)))
    denial = Decision(
        False, f"{tool_name} would change {normal}, inside a protected CTO store; {_STORE_LAW}"
    )
    if _within(normal, roots):
        return denial
    try:
        resolved = normal.resolve()
    except (OSError, RuntimeError):
        if any(part in _STORE_DIR_NAMES for part in normal.parts) or any(
            str(root) in normal.as_posix() for root in roots
        ):
            return denial
        return None
    return denial if _within(resolved, roots) else None


#: The store directories' own names. They name a store only as a path component.
_STORE_DIR_NAMES = ("assignments", "hold-cache")
#: A path mention of a protected store: ``.l9/cto`` as a whole path component (which covers
#: ``~/.l9/cto``, ``$HOME/.l9/cto`` and ``${HOME}/.l9/cto``), or ``assignments`` /
#: ``hold-cache`` as a path component, that is a whole name with a ``/`` on at least one
#: side. ``assignments.json`` in prose or in a string literal is a file name, not the store.
_STORE_PATH_MENTION = re.compile(
    r"(?<![\w.-])\.l9/cto(?![\w.-])"
    r"|/(?:assignments|hold-cache)(?![\w.-])"
    r"|(?<![\w.-])(?:assignments|hold-cache)/"
)


def _names_store(command: str, env: dict[str, str] | None = None) -> bool:
    """Whether ``command`` mentions a protected store by path.

    A mention is one of the strings assignment_store_roots() returns, a configured store
    directory as written, or a match of _STORE_PATH_MENTION. A bare word that merely
    contains a store directory's name does not count.
    """
    env = os.environ if env is None else env
    configured = [
        value
        for value in (
            (env.get(name) or "").strip() for name in (ASSIGNMENT_STORE_ENV, HOLD_CACHE_ENV)
        )
        if value
    ]
    return (
        _STORE_PATH_MENTION.search(command) is not None
        or any(str(root) in command for root in assignment_store_roots(env))
        or any(value in command for value in configured)
        or _joins_store_components(command, env)
    )


def _joins_store_components(command: str, env: dict[str, str] | None = None) -> bool:
    """Whether ``command`` builds a store path from separate components (F-2219-7).

    ``Path.home() / '.l9' / 'cto' / 'assignments'`` or
    ``os.path.join(home, '.l9', 'cto', 'assignments')`` never writes the path with a ``/``,
    yet reaches the store. A mention is every one of a store root's last three path
    components as a whole word (quoted or not); ``assignments.json`` alone stays prose.
    """
    for root in assignment_store_roots(env):
        parts = [part for part in root.parts[-3:] if part not in ("", "/")]
        if parts and all(
            re.search(rf"(?<![\w.-]){re.escape(part)}(?![\w.-])", command) for part in parts
        ):
            return True
    return False


def _may_reach_store(command: str, cwd: Path, env: dict[str, str] | None = None) -> bool:
    """Whether ``command``'s write targets must be resolved against the stores.

    Broader than _names_store on purpose (F-2219-1): a store is reached by its bare name
    after a chained or relative `cd` (`cd ~/.l9 && cd cto && rm -rf assignments`), or from
    a session cwd inside the stores' parent, with no path-shaped mention at all. Resolving
    targets refuses only a target that lands in a store, so a prose mention costs nothing
    here; _names_store still decides when an undeterminable target fails closed.
    """
    if _names_store(command, env):
        return True
    env = os.environ if env is None else env
    names = ("cto", *_STORE_DIR_NAMES, *(Path(value).name for value in _configured(env)))
    if any(
        re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])", command) for name in names if name
    ):
        return True
    here = Path(os.path.normpath(os.path.abspath(cwd)))
    return any(_within(here, [root.parent]) for root in assignment_store_roots(env))


def _configured(env: dict[str, str]) -> list[str]:
    """The store directories the environment configures, as written."""
    names = (ASSIGNMENT_STORE_ENV, HOLD_CACHE_ENV)
    return [value for value in ((env.get(name) or "").strip() for name in names) if value]


def assignment_store_bash_decision(
    command: str, cwd: Path, role: str | None, *, env: dict[str, str] | None = None
) -> Decision | None:
    """Refuse a Bash command whose write effects reach the assignment store (every role).

    The command's write targets are derived as for a CTO (cto_bash_write_decision) with the
    `cd`s it runs tracked from the session cwd, and any target inside a store is refused,
    whether or not the text names the store by path (F-2219-1). A command whose targets
    cannot be determined is refused when it names a store by path or runs from inside one.
    A link whose source is in the store is a link into it. A command that can reach no
    store by any word or cwd gets no ruling.
    """
    if not command.strip() or not _may_reach_store(_without_siblings(command), cwd, env):
        return None
    store_roots = assignment_store_roots(env)
    try:
        judged = _executed_segments(command)
    except _TooDeep:
        return Decision(False, f"cannot tell what this nested command writes; {_STORE_LAW}")
    variables = _command_variables(judged, cwd)
    leading = _leading_cd(command, cwd)
    cwds: list[Path] = [leading or cwd]
    deadline = time.monotonic() + BASH_DECISION_BUDGET_S
    previous: tuple[str, str | None] | None = None
    fed_segments = _pipe_fed_segments(command)
    for segment, stdin in judged:
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            words = _tolerant_words(segment)
        command_words = _peel_launchers(words)
        is_fed = _is_fed(segment, fed_segments)
        piped = _literal_stdout(*previous) if previous and is_fed else None
        previous = (segment, stdin)
        for here in list(cwds):
            try:
                targets = _segment_write_targets(
                    segment,
                    stdin,
                    words,
                    here,
                    variables,
                    deadline,
                    time.monotonic,
                    piped=piped,
                    fed=is_fed,
                )
            except _Undeterminable as exc:
                if _within(here, store_roots) or any(
                    text is not None and _names_store(_without_siblings(text), env)
                    for text in (segment, stdin, piped)
                ):
                    return Decision(
                        False,
                        f"cannot determine what {segment.strip()[:120]!r} writes ({exc}) and it "
                        f"names a protected CTO store (fail closed); {_STORE_LAW}",
                    )
                continue
            if command_words and Path(command_words[0]).name == "ln":
                for word in _non_options(command_words[1:]):
                    source = Path(os.path.expanduser(word))
                    targets.append(source if source.is_absolute() else here / source)
            for target in targets:
                ruling = assignment_store_decision(target, "Bash", role, env=env)
                if ruling is not None:
                    return ruling
        for target in _cd_targets(words, cwds, variables):
            if target not in cwds:
                cwds.append(target)
    return None


#: ``.l9/cto`` as the prefix of a sibling name such as ``.l9/cto-mode`` (the CTO's own state),
#: not the store's parent directory ``.l9/cto``.
_STORE_SIBLING = re.compile(r"\.l9/cto(?=[\w.-])")


def _without_siblings(text: str | None) -> str:
    """``text`` with every ``.l9/cto<suffix>`` sibling name blanked, so naming the store's
    parent is judged on ``.l9/cto`` as a whole path component (lane GATE-EFFECT witness: a
    program that wrote one repository file was refused because its text mentioned
    ``.l9/cto-mode``). The other store names are judged as before."""
    return _STORE_SIBLING.sub(".l9/~", text or "")


def _bash_chain(
    command: str,
    cwd: Path,
    role: str | None,
    roles: Any,
    env: Any,
    own_ids: tuple[str, ...],
) -> Decision:
    """Every Bash ruling, in order, for ``command`` run in ``cwd``.

    It is also the judge of a command git will run later on the session's behalf: an `exec`
    step of a stopped rebase is judged by this same chain when `--continue` resumes it
    (AUD-PATCH-ROUTE auditor round 4)."""

    def chain(inner: str, where: Path) -> Decision | None:
        verdict = _bash_chain(inner, where, role, roles, env, own_ids)
        return None if verdict.allow else verdict

    store_write = assignment_store_bash_decision(command, cwd, role, env=env)
    if store_write is not None:
        return store_write
    grant_write = cto_grant_file_bash_decision(command, cwd, role, roles)
    if grant_write is not None:
        return grant_write
    out_of_scope = cto_bash_write_decision(command, cwd, role, roles, own_ids, env=env)
    if out_of_scope is None:
        out_of_scope = auditor_bash_write_decision(command, cwd, role, roles, own_ids, env=env)
    if out_of_scope is not None:
        return out_of_scope
    forged = auditor_trailer_forge_decision(command, cwd, role, roles, chain=chain)
    if forged is not None:
        return forged
    route, accepted = auditor_patch_route_decision(command, cwd, role, roles)
    if route is not None:
        return route
    return bash_auditor_decision(command, cwd, role, roles, accepted_auditor_paths=accepted)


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
    self_registration = auditor_grant_file_decision(tool_name, tool_input, cwd, role, roles)
    if self_registration is not None:
        return self_registration

    if tool_name == "Bash":
        command = tool_input.get("command") if isinstance(tool_input, dict) else None
        child_probe = is_child if is_child is not None else roles.is_child
        claim_store = claim_store_bash_decision(
            str(command or ""), cwd, child=bool(child_probe(session_id))
        )
        if claim_store is not None:
            return claim_store
        own_ids = (session_id or "", roles.remote_session_id())
        # CTO_NO_CODE_BY_EFFECT_V1 (validate_cto_write_effect.py): the Bash branch itself judges
        # every write target; _bash_chain repeats it for commands git runs later (an `exec`).
        out_of_scope = cto_bash_write_decision(
            str(command or ""), cwd, role, roles, own_ids, env=env
        )
        if out_of_scope is not None:
            return out_of_scope
        return _bash_chain(str(command or ""), cwd, role, roles, env, own_ids)

    target = mutated_path(tool_name, tool_input)
    anchor = target if target is not None else cwd
    if not anchor.is_absolute():
        anchor = cwd / anchor
    if target is not None:
        store = assignment_store_decision(anchor, tool_name, role, env=env)
        if store is not None:
            return store
        own_ids = (session_id or "", roles.remote_session_id())
        ruling = role_scope_decision(anchor, role, roles, cwd, own_ids) or auditor_file_decision(
            tool_name, tool_input, anchor, role, roles
        )
        if ruling is not None and not ruling.allow:
            return ruling
    child_probe = is_child if is_child is not None else roles.is_child
    # A file in the session's own scratchpad is no code change: the mode precondition is
    # for changing a repository (lane GATE-EFFECT witness: a swarm child's Write of a probe
    # file into its scratchpad was refused because no mode state sits above /tmp).
    scratch = target is not None and in_session_scratchpad(anchor, env, session_id)
    if not scratch and child_probe(session_id):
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
