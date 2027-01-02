#!/usr/bin/env python3
"""Every Claude Code session's record in l9-state, kept by the hooks (STATE-SESSION-HOOKS).

Founder, in the master session: "Launch coding agent to fix the hooks don't touch make pr",
"I don't wanna break make pr if agents aren't using state it cannot depend on state",
"Memory should complement state not be a backup of state", and "Pushes need to be recorded in
state ... make sure nothing else changes it's HIGH blast radius".

One aggregate per session (scope ``l9.session/<session id>``, object ``session``) so a session
can be taken over by reading State instead of its transcript. The hook
``environment/agents/adapters/claude-code/hooks/session_state_hook.py`` calls
:func:`handle` on SessionStart (create or adopt), UserPromptSubmit (create the record
SessionStart could not, and give it the operator's own objective), Stop and SessionEnd
(refresh ``updated_at``, owned PRs, objective) and PostToolUse on Bash (record a push).

**Registration survives a cold container** (L9-UNIVERSAL-AGENT-MEMORY-01 G2/G3, observed
2026-12-25). On a fresh cloud container the State client is installed by a hook that runs
beside this one, and opening the port under startup load costs more than the old 5 s. So a
cloud SessionStart waits for the client inside its own, larger budget, and a prompt whose
session has no committed record yet tries again. A small local marker
(``~/.l9/session-state/``) says State committed the record, so a later prompt costs nothing.
The marker is a hint about local work left to do, never evidence of what State holds.

**Switch.** ``L9_SESSION_STATE`` (``1``/``on``/``true``/``yes``), OFF when unset, read the way
``L9_CTO_STATE_BACKEND`` is; the governed Claude settings env sets both to ``1`` (FO-16).
Off, :func:`handle` returns ``None`` before importing anything or touching State: the hooks
behave exactly as before this module.

**Never in the way.** On, every failure (State unreachable, client missing, a refusal, an
exception, the time budget) is one line and exit 0. Nothing blocks, nothing falls back to
memory or to a local file, and the record is never copied into memory. The publication path
(``make pr``, ``open_pr_after_gate.sh``, ``run_pr_gate.sh``, the make fragments) is not touched
and does not know this exists: a push is observed after the fact, from the hook layer only.

**What the hooks cannot know** (admissions, the operator's decisions, what is next) an agent
records itself, in the three ``CONTINUATION_KEYS``, ``blockers`` and ``holds``::

    PY="$HOME/.cursor-governance/.venv/bin/python"   # the interpreter that has the State client
    "$PY" ops/autonomy/session_state.py note \\
        --decision '"merged" - .github#461, release admitted (source: operator chat, 2026-12-25)' \\
        --unfinished 'reconcile the admitted release downstream' --next 'open the consumer PR'
    "$PY" ops/autonomy/session_state.py note --done 'reconcile the admitted release downstream' \\
        --blocker 'C2 disk is full; owner: infra' --hold 'Odoo rollout, until the founder decides'
    "$PY" ops/autonomy/session_state.py show [--session <id>]

``--session`` defaults to ``CLAUDE_CODE_SESSION_ID``, the id the hooks file the record under.
A decision line quotes the operator and gives its source. It is what an agent wrote down, not
proof of the operator's authority: it authorizes nothing, and no merge, admission or
publication gate reads it. Unlike the hooks, ``note`` and ``show`` fail loudly: one line on
stderr and exit 1, with nothing written unless State committed it.

**Campaign continuity** (L9-STATE-CAMPAIGN-CONTINUITY-01, 2026-12-26: "Preserve the campaign,
not the agent"). The session identifies the participant; the campaign identifies the durable
work. Any session, in any mode or none, takes part in a campaign once it is bound to it:

* *Binding* is explicit or absent. A ``Campaign: <id>`` line in the head of the prompt a launch
  or ``CTO ASSIGN`` delivers binds the session (with its ``Lane <id>`` when one is named), and
  so does ``session_state.py bind --campaign <id> [--lane <id>]`` for a session nobody launched
  into the campaign. The id must be a campaign State holds (registered with
  ``cto_campaign.py init``); an unknown, ambiguous or conflicting statement binds nothing and
  says so. Nothing is inferred from a repository, a session name, similarity or Memory. A
  prompt that opens with a bare campaign id and no ``Campaign:`` line binds nothing either,
  and is told so with the command that does: an unbound commission is never silent.
* *Readiness* is a verdict, not an impression: ``session_state.py ready`` prints it as JSON and
  exits 0 only for ``READY`` (bound, hydrated, checkpointed, still the lane's participant) and
  ``NOT_A_CAMPAIGN``. An unregistered campaign is asked for again after registration, and on
  every prompt until it is resolved.
* *Durable binding*: the verified binding is also State's (object ``campaign`` in the session's
  own scope), so a replaced container binds the session again to what it was really bound to.
* *Hydration* is delivered, not only read: SessionStart and UserPromptSubmit are the two hooks
  whose output reaches the agent, and on them a bound session prints its campaign's State
  (campaign, the lane and its pool assignment, and the work record below) with the revisions
  read. ``session_state.py hydrate`` prints it again on demand.
* *Progression* is written while the session runs: every ``note``, observed push, Stop and
  SessionEnd of a bound session is checkpointed to the campaign's **work record**, object
  ``work.<lane>`` (``work`` with no lane) in scope ``l9.cto.campaign/<campaign>``. It is the
  same admitted session aggregate, filed under the campaign instead of the session, so no
  schema changes; ``session`` names the last participant. A replacement session bound to the
  same campaign and lane is handed that record and carries its open work on.
* *One session at a time* (WORK-CLAIM): a session bound to a lane holds State's claim on
  ``work.<lane>`` for an hour, and its writes there carry the claim's fence. The claim is renewed
  at a turn's end, a wake-up or a Bash call once half of it is used, never by a timer, and is
  kept in ``holds`` of the session's own binding record, so a replaced container goes on with
  it. It is released at SessionEnd, when the session moves to another lane, and by
  ``session_state.py handoff --to <session>``; otherwise it lapses, and the first session bound
  to the lane that wakes claims it. Any other session is told who holds the lane and until when
  (``SUPERSEDED``) and writes nothing there. A live claim is never taken. Without a lane there is
  no claim: the record ``work`` stays with whoever wrote it last, unless bound again explicitly.

**A session bound to no campaign** (L9-UNIVERSAL-AGENT-MEMORY-01) continues through its own
record. Stop and SessionEnd add what is left to do as far as facts show it, marked ``[auto]``
(``session_continuation``), in the fields the agent left empty. A resume or a
compaction gives the session its record back. ``session_succession`` lists unfinished sessions
to a fresh one, which takes one over only when the operator asks to continue it. A session
bound to a campaign gets the ``[auto]`` facts too, and none of the rest: its successor is
whoever is bound to the campaign.

The campaign, lane, ledger and claim records stay their owners': this module reads them and
writes none of them. State unavailable is said (``UNAVAILABLE`` / ``DEGRADED``), with no
binding kept and nothing standing in for State.

Transport, revisions, digests and operation identity are ``cto_state_backend``'s
(``CtoStateStore.read`` / ``put`` over ``GateStatePort``); this module adds a record kind, not
a second State client.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import session_continuation  # noqa: E402

SWITCH_ENV = "L9_SESSION_STATE"
_ON = frozenset({"1", "on", "true", "yes"})
#: The whole State interaction of one hook run, in seconds. Measured 2026-12-25 from a cloud
#: session: opening the port 1.8-2.5 s, each call about 0.7 s, so read plus write is about 4 s
#: idle and more under load. Every registration in settings.template.json allows more.
BUDGET_SECONDS = 10.0
#: A cloud SessionStart also waits for the client a sibling hook is still installing (it landed
#: 10 s after this hook had given up on one start, 18 s in on another). Kept under the 45 s this
#: hook is registered for. Other SessionStart hooks run about 55 s in parallel, so this wait does
#: not lengthen the start.
COLD_START_BUDGET_SECONDS = 40.0
#: A SessionStart or prompt that also hydrates a campaign reads three more records and writes
#: one (measured 2026-12-26: 7.8 s in all). Still inside the 15 s those registrations allow.
HYDRATION_BUDGET_SECONDS = 13.0
#: The first prompt asks to continue earlier work: finding it reads the index and up to
#: ``session_succession.MAX_READS`` records, and the operator is waiting for exactly that.
#: Inside the 30 s the UserPromptSubmit registration allows.
CONTINUE_BUDGET_SECONDS = 24.0
_CLIENT_POLL_SECONDS = 1.0
#: Where the local "State committed this record" markers live, under HOME.
MARKER_REL = Path(".l9") / "session-state"
#: Distinct working directories remembered per session, to name the repositories it worked in.
MAX_WORK_DIRS = 20
MAX_REPOSITORIES = 20
OBJECTIVE_CHARS = 500
#: Pushes kept in the record, newest last.
MAX_PUSHES = 50
MAX_PRS = 100
OBJECT_ID = "session"
KIND = "session"
RECEIPT_REL = Path(".l9") / "pr" / "pr-summary.json"
#: A pr-summary receipt older than this did not come from the command that just ran.
RECEIPT_FRESH_SECONDS = 900
_GIT_TIMEOUT = 2.0

_ROOT = Path(__file__).resolve().parents[2]


def switch_on(env: Mapping[str, str] | None = None) -> bool:
    source = os.environ if env is None else env
    return str(source.get(SWITCH_ENV, "")).strip().lower() in _ON


def _cloud(env: Mapping[str, str]) -> bool:
    return str(env.get("CLAUDE_CODE_REMOTE") or "").strip().lower() == "true"


def scope(session_id: str) -> str:
    return f"l9.session/{session_id}"


def _now() -> str:
    return datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- local facts


def _git(cwd: Path, *args: str, timeout: float = _GIT_TIMEOUT) -> str | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


_REMOTE = re.compile(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")


def repo_name(url: str) -> str:
    """``owner/name`` of a GitHub remote URL, else the URL itself."""
    found = _REMOTE.search(url.strip())
    return f"{found.group(1)}/{found.group(2)}" if found else url.strip()


def repositories(workspace: Path | None) -> list[str]:
    if workspace is None:
        return []
    out = _git(workspace, "remote", "-v") or ""
    names: list[str] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            name = repo_name(parts[1])
            if name and name not in names:
                names.append(name)
    return names


def workspace_of(event: Mapping[str, Any]) -> Path | None:
    """The git worktree the event ran in (its ``cwd``, else the process cwd)."""
    for raw in (event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR"), os.getcwd()):
        if not raw:
            continue
        top = _git(Path(str(raw)), "rev-parse", "--show-toplevel")
        if top:
            return Path(top)
    return None


def _marker_path(session_id: str, env: Mapping[str, str]) -> Path | None:
    """The session's local marker, or ``None`` when the environment names no HOME."""
    home = str(env.get("HOME") or "").strip()
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", session_id)[:120]
    return Path(home) / MARKER_REL / f"{safe}.json" if home and safe.strip("._") else None


def read_marker(session_id: str, env: Mapping[str, str]) -> dict[str, Any]:
    path = _marker_path(session_id, env)
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_marker(session_id: str, env: Mapping[str, str], **changes: Any) -> None:
    """Merge ``changes`` into the marker atomically. Best effort: losing one only costs a retry."""
    path = _marker_path(session_id, env)
    if path is None:
        return
    merged = {**read_marker(session_id, env), **changes}
    partial = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        partial.write_text(json.dumps(merged, sort_keys=True), encoding="utf-8")
        os.replace(partial, path)
    except OSError:
        partial.unlink(missing_ok=True)


def note_work_dir(event: Mapping[str, Any], env: Mapping[str, str]) -> None:
    """Remember a directory a tool ran in. A multi-repository workspace root is not itself a
    repository, so this is how its session learns which repositories it worked in."""
    cwd = str(event.get("cwd") or "")
    session_id = str(event.get("session_id") or "")
    if not cwd or not session_id:
        return
    seen = [str(d) for d in read_marker(session_id, env).get("work_dirs") or []]
    if cwd not in seen and len(seen) < MAX_WORK_DIRS:
        write_marker(session_id, env, work_dirs=[*seen, cwd])


def worked_repositories(session_id: str, env: Mapping[str, str]) -> list[str]:
    """The GitHub repositories of the directories this session ran tools in."""
    names: list[str] = []
    for raw in read_marker(session_id, env).get("work_dirs") or []:
        url = _git(Path(str(raw)), "remote", "get-url", "origin")
        name = repo_name(url) if url else ""
        if name and name not in names:
            names.append(name)
    return names


def identity(env: Mapping[str, str] | None = None) -> tuple[str, str]:
    """(actor, surface) derived from host markers; ``""`` when unknown."""
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    try:
        from ops.memory.agent_identity import (  # noqa: PLC0415
            resolve_agent_id,
            resolve_surface_id,
        )
    except Exception:  # noqa: BLE001 - identity is a field, never a reason to fail
        return "", ""
    return resolve_agent_id(env), resolve_surface_id(env)


def typed_text(prompt: str) -> str:
    """What the operator typed: relayed messages, pastes and fences removed (G24)."""
    # By file path, as its docstring asks of hooks: the package would load the whole router.
    path = _ROOT / "ops" / "skill_routing" / "user_text.py"
    spec = importlib.util.spec_from_file_location("l9_user_text_for_session_state", path)
    if spec is None or spec.loader is None:
        return prompt
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return str(module.user_authored_text(prompt))


def worked_roots(
    session_id: str, env: Mapping[str, str], workspace: Path | None = None
) -> list[Path]:
    """The repository roots this session worked in, its current one first."""
    roots = [workspace] if workspace is not None else []
    for raw in reversed(read_marker(session_id, env).get("work_dirs") or []):
        top = _git(Path(str(raw)), "rev-parse", "--show-toplevel")
        if top and Path(top) not in roots:
            roots.append(Path(top))
    return roots


def objective_of(prompt: str) -> str:
    """A one-line objective from a prompt: its first line that says something, or ``""``.

    Host markup (``<...>``) and bare labels ("Context:") name nothing. A title of one or two
    words ("L9-UNIVERSAL-AGENT-MEMORY-01", "Mission") is kept and the next line joined to it,
    so the record says what the work is and not only what it is called.
    """
    parts: list[str] = []
    for raw in prompt.splitlines():
        line = " ".join(raw.split())
        if not line or line.startswith("<"):
            continue
        if line.endswith(":") and len(line.split()) <= 3:
            continue
        parts.append(line)
        if len(line.split()) > 2 or len(parts) >= 4:
            break
    return " | ".join(parts)[:OBJECTIVE_CHARS]


def first_prompt_line(transcript: str | None, *, max_lines: int = 400) -> str:
    """The objective of the first user prompt in a Claude Code transcript, or ``""``."""
    return objective_of(first_prompt_text(transcript, max_lines=max_lines))


def first_prompt_text(transcript: str | None, *, max_lines: int = 400) -> str:
    """The first user prompt that says something in a Claude Code transcript, or ``""``."""
    if not transcript:
        return ""
    try:
        with open(transcript, encoding="utf-8") as handle:
            for index, raw in enumerate(handle):
                if index >= max_lines:
                    break
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(row, dict) or row.get("type") != "user":
                    continue
                if row.get("isMeta") or row.get("isSidechain"):
                    continue
                content = (row.get("message") or {}).get("content")
                text = ""
                if isinstance(content, str):
                    text = content
                elif isinstance(content, list):
                    text = next(
                        (
                            str(part.get("text") or "")
                            for part in content
                            if isinstance(part, dict) and part.get("type") == "text"
                        ),
                        "",
                    )
                if objective_of(text):
                    return text
    except OSError:
        return ""
    return ""


def read_receipt(workspace: Path | None, *, fresh_seconds: float | None = None) -> dict[str, Any]:
    """The workspace's ``.l9/pr/pr-summary.json`` (written by ``make pr``), or ``{}``."""
    if workspace is None:
        return {}
    path = workspace / RECEIPT_REL
    try:
        if fresh_seconds is not None and time.time() - path.stat().st_mtime > fresh_seconds:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get("number") else {}


def _pr_ref(repo: object, number: object) -> dict[str, Any] | None:
    try:
        value = int(str(number))
    except (TypeError, ValueError):
        return None
    return {"repo": str(repo or ""), "number": value}


# --------------------------------------------------------------------------- pushes


def _segments(command: str) -> list[list[str]]:
    """The command split on ``&&``, ``||``, ``;`` and ``|`` into token lists."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return []
    out: list[list[str]] = [[]]
    for token in tokens:
        if token and set(token) <= set(";&|"):
            out.append([])
        else:
            out[-1].append(token)
    return [seg for seg in out if seg]


def _strip_env(seg: list[str]) -> list[str]:
    index = 0
    while index < len(seg) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[index]):
        index += 1
    return seg[index:]


def classify_push(command: str, cwd: Path | None) -> dict[str, Any] | None:
    """What kind of push the command is, and where it ran; ``None`` when it is not one.

    ``make pr`` (any ``make`` invocation whose targets include ``pr``, and ``l9 pr``) is
    ``make-pr``; its workspace is ``WS=`` when given. ``git push`` is ``git-push``, with the
    remote and first refspec it named. A ``cd`` earlier in the same command moves the cwd.
    """
    here = cwd
    for raw in _segments(command):
        seg = _strip_env(raw)
        if not seg:
            continue
        head = os.path.basename(seg[0])
        if head == "cd" and len(seg) >= 2:
            target = Path(os.path.expanduser(seg[1]))
            here = target if target.is_absolute() or here is None else here / target
            continue
        if head in {"make", "gmake"} or head == "l9":
            args = seg[1:]
            targets = [a for a in args if not a.startswith("-") and "=" not in a]
            # make -C DIR: the token after -C is a directory, not a target.
            for flag in ("-C", "--directory", "-f", "--file"):
                if flag in args:
                    position = args.index(flag) + 1
                    if position < len(args) and args[position] in targets:
                        targets.remove(args[position])
            if "pr" in [t.lower() for t in targets]:
                ws = next((a.split("=", 1)[1] for a in args if a.startswith("WS=")), "")
                where = Path(os.path.expanduser(ws)) if ws else here
                return {"kind": "make-pr", "cwd": where}
            continue
        if head == "git":
            args = seg[1:]
            where = here
            while args and args[0].startswith("-"):
                if args[0] == "-C" and len(args) >= 2:
                    target = Path(os.path.expanduser(args[1]))
                    where = target if target.is_absolute() or where is None else where / target
                    args = args[2:]
                elif args[0] == "-c" and len(args) >= 2:
                    args = args[2:]
                else:
                    args = args[1:]
            if args and args[0] == "push":
                positional = [a for a in args[1:] if not a.startswith("-")]
                return {
                    "kind": "git-push",
                    "cwd": where,
                    "remote": positional[0] if positional else "origin",
                    "refspec": positional[1] if len(positional) >= 2 else "",
                }
    return None


def _exit_status(response: object) -> int | None:
    """The exit status a PostToolUse Bash response reports, when it reports one."""
    if not isinstance(response, Mapping):
        return None
    for key in ("exit_code", "exitCode", "returncode", "return_code"):
        value = response.get(key)
        if isinstance(value, int):
            return value
    if response.get("interrupted") is True or response.get("is_error") is True:
        return 1
    return None


def observe_push(event: Mapping[str, Any]) -> dict[str, Any] | None:
    """The push a PostToolUse Bash event made, or ``None`` when no push provably happened.

    Recorded only when the command is a push, it did not report a failure, and the push is
    proven: for ``make pr`` a fresh ``pr-summary.json`` whose head sha is the branch's head;
    for ``git push`` the remote branch (remote-tracking ref, else ``ls-remote``) equals the
    pushed local head. Unproven means not recorded.
    """
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, Mapping):
        return None
    command = str(tool_input.get("command") or "")
    if "push" not in command and "pr" not in command:
        return None
    base_cwd = Path(str(event["cwd"])) if event.get("cwd") else None
    push = classify_push(command, base_cwd)
    if push is None:
        return None
    status = _exit_status(event.get("tool_response"))
    if status not in (None, 0):
        return None
    where = push["cwd"]
    workspace = None
    if where is not None:
        top = _git(where, "rev-parse", "--show-toplevel")
        workspace = Path(top) if top else None
    if workspace is None:
        return None
    if push["kind"] == "make-pr":
        receipt = read_receipt(workspace, fresh_seconds=RECEIPT_FRESH_SECONDS)
        head = str(receipt.get("head_sha") or "")
        if not receipt or not head:
            return None
        local = _git(workspace, "rev-parse", "HEAD")
        if local and local != head:
            return None
        return {
            "kind": "make-pr",
            "repository": str(receipt.get("repo") or ""),
            "branch": str(receipt.get("head") or ""),
            "head_sha": head,
            "base": str(receipt.get("base") or ""),
            "pr": _pr_ref(receipt.get("repo"), receipt.get("number")),
            "exit_status": 0,
            "at": _now(),
        }
    remote = str(push["remote"])
    refspec = str(push["refspec"]).lstrip("+")
    src, _, dst = refspec.partition(":")
    src = src or "HEAD"
    dst = dst or (src if src != "HEAD" else "")
    if not dst:
        dst = _git(workspace, "rev-parse", "--abbrev-ref", "HEAD") or ""
    branch = dst.removeprefix("refs/heads/")
    head = _git(workspace, "rev-parse", f"{src}^{{commit}}") or ""
    if not branch or branch == "HEAD" or not head:
        return None
    remote_head = _git(workspace, "rev-parse", f"refs/remotes/{remote}/{branch}")
    if remote_head != head:
        listed = _git(workspace, "ls-remote", remote, f"refs/heads/{branch}") or ""
        remote_head = listed.split()[0] if listed.split() else None
    if remote_head != head:
        return None
    url = _git(workspace, "remote", "get-url", remote) or remote
    repository = repo_name(url)
    receipt = read_receipt(workspace)
    pr = None
    if receipt and str(receipt.get("head") or "") == branch:
        pr = _pr_ref(receipt.get("repo") or repository, receipt.get("number"))
    return {
        "kind": "git-push",
        "repository": repository,
        "branch": branch,
        "head_sha": head,
        "base": str(receipt.get("base") or "") if pr else "",
        "pr": pr,
        "exit_status": 0,
        "at": _now(),
    }


# --------------------------------------------------------------------------- record


def _merge_prs(current: list[Any], *more: dict[str, Any] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [p for p in current if isinstance(p, dict)]
    for pr in more:
        if pr and pr.get("number") and pr not in out:
            out.append(pr)
    return out[-MAX_PRS:]


def build_record(
    event: Mapping[str, Any],
    previous: Mapping[str, Any] | None,
    *,
    env: Mapping[str, str] | None = None,
    push: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The next full-replacement payload of the session aggregate."""
    prev = dict(previous or {})
    session_id = str(event.get("session_id") or "")
    workspace = workspace_of(event)
    actor, surface = identity(env)
    repos = list(prev.get("repositories") or [])
    pushed = [str(push.get("repository") or "")] if push is not None else []
    worked = worked_repositories(session_id, os.environ if env is None else env)
    for name in [*repositories(workspace), *worked, *pushed]:
        if name and name not in repos and len(repos) < MAX_REPOSITORIES:
            repos.append(name)
    objective = (
        str(prev.get("objective") or "")
        or first_prompt_line(str(event.get("transcript_path") or "") or None)
        or objective_of(str(event.get("prompt") or ""))
    )
    started = str(prev.get("started_at") or _now())
    prs = list(prev.get("owned_prs") or [])
    receipt = read_receipt(workspace)
    if receipt and workspace is not None:
        try:
            mtime = datetime.fromtimestamp((workspace / RECEIPT_REL).stat().st_mtime, tz=UTC)
            if mtime.strftime("%Y-%m-%dT%H:%M:%SZ") >= started:
                prs = _merge_prs(prs, _pr_ref(receipt.get("repo"), receipt.get("number")))
        except OSError:
            pass
    pushes = [p for p in prev.get("pushes") or [] if isinstance(p, dict)]
    if push is not None:
        prs = _merge_prs(prs, push.get("pr"))
        pushes = (pushes + [push])[-MAX_PUSHES:]
    record = {
        "kind": "l9.session",
        "grants_permission": False,
        "session": session_id,
        "actor": actor or str(prev.get("actor") or ""),
        "surface": surface or str(prev.get("surface") or ""),
        "repositories": repos,
        "objective": objective,
        "owned_prs": prs,
        "holds": list(prev.get("holds") or []),
        "blockers": list(prev.get("blockers") or []),
        "pushes": pushes,
        "started_at": started,
        "updated_at": _now(),
    }
    record.update(_close(event, prev, record["updated_at"]))
    for key in CONTINUATION_KEYS:
        if key in prev:
            record[key] = prev[key]
    return record


#: Optional continuation content (CC-43): carried forward by every hook, never invented by one.
#: Filled by :func:`note`; :func:`_derive` puts marked facts in those it left empty.
CONTINUATION_KEYS = ("next_action", "unfinished_work", "decisions")
#: ``end_reason`` of a session whose work another one took over.
ADOPTED_PREFIX = "adopted by "
#: Marker keys: how often the operator typed, and that count when ``--next none`` was noted.
TURN_KEY = "turn"
FINISHED_KEY = "finished_at_turn"


def _derive(record: dict[str, Any], event: Mapping[str, Any], env: Mapping[str, str]) -> None:
    """Add the marked facts of ``session_continuation`` at the end of a turn or a session."""
    if str(event.get("hook_event_name") or "") not in {"Stop", "SessionEnd"}:
        return
    session_id = str(event.get("session_id") or "")
    marker = read_marker(session_id, env)
    finished = FINISHED_KEY in marker and marker[FINISHED_KEY] == marker.get(TURN_KEY, 0)
    try:
        roots = worked_roots(session_id, env, workspace_of(event))
        session_continuation.derive(record, event, roots, finished=finished)
    except Exception:  # noqa: BLE001 - derived entries are a help, never a reason to lose the record
        return


def _close(event: Mapping[str, Any], prev: Mapping[str, Any], now: str) -> dict[str, Any]:
    """``ended_at`` and ``end_reason`` (CC-43): set at SessionEnd, cleared when adopted again.

    SessionStart reopens the session (both null). SessionEnd closes it with the hook's
    ``reason``. Every other event carries the previous close forward unchanged. A session
    another one adopted stays closed, so two sessions do not both carry the work; its own next
    ``note``, an explicit act, takes it back.
    """
    name = str(event.get("hook_event_name") or "")
    if str(prev.get("end_reason") or "").startswith(ADOPTED_PREFIX):
        return {"ended_at": prev.get("ended_at"), "end_reason": prev.get("end_reason")}
    if name == "SessionEnd":
        reason = " ".join(str(event.get("reason") or "other").split())[:200] or "other"
        return {"ended_at": now, "end_reason": reason}
    if name == "SessionStart":
        return {"ended_at": None, "end_reason": None}
    return {"ended_at": prev.get("ended_at"), "end_reason": prev.get("end_reason")}


#: Marker key: where this session started a publication the hook has not seen finish.
PUBLISHING_KEY = "publishing"


def note_publishing(event: Mapping[str, Any], env: Mapping[str, str]) -> None:
    """Remember a ``make pr`` that was not proven when its tool call returned (a background
    run), so a later hook records what it published. Only roots this session published from
    are ever looked at: a receipt in another agent's worktree is that agent's."""
    tool_input = event.get("tool_input")
    command = str(tool_input.get("command") or "") if isinstance(tool_input, Mapping) else ""
    push = classify_push(command, Path(str(event["cwd"])) if event.get("cwd") else None)
    if push is None or push["kind"] != "make-pr" or push["cwd"] is None:
        return
    root = _git(push["cwd"], "rev-parse", "--show-toplevel")
    session_id = str(event.get("session_id") or "")
    if root:
        waiting = dict(read_marker(session_id, env).get(PUBLISHING_KEY) or {})
        waiting[root] = time.time()
        write_marker(session_id, env, **{PUBLISHING_KEY: waiting})


def observe_published(session_id: str, env: Mapping[str, str]) -> dict[str, Any] | None:
    """One publication :func:`note_publishing` waited for, once its receipt is on disk."""
    waiting = read_marker(session_id, env).get(PUBLISHING_KEY)
    for root, asked in waiting.items() if isinstance(waiting, dict) else ():
        try:
            written = (Path(root) / RECEIPT_REL).stat().st_mtime
        except OSError:
            continue
        receipt = read_receipt(Path(root))
        head = str(receipt.get("head_sha") or "")
        # The command was seen when its tool call returned, so a fast run's receipt is older.
        if written < float(asked) - RECEIPT_FRESH_SECONDS or not re.fullmatch(
            r"[0-9a-f]{40,64}", head
        ):
            continue
        if _git(Path(root), "cat-file", "-e", head) is None or not receipt.get("head"):
            continue
        left = {k: v for k, v in waiting.items() if k != root}
        write_marker(session_id, env, **{PUBLISHING_KEY: left})
        return {
            "kind": "make-pr",
            "repository": str(receipt.get("repo") or ""),
            "branch": str(receipt["head"]),
            "head_sha": head,
            "base": str(receipt.get("base") or ""),
            "pr": _pr_ref(receipt.get("repo"), receipt.get("number")),
            "exit_status": 0,
            "at": datetime.fromtimestamp(written, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    return None


def _same_push(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    return all(a.get(k) == b.get(k) for k in ("kind", "repository", "branch", "head_sha"))


# --------------------------------------------------------------------------- State


def _backend() -> Any:
    autonomy = str(_ROOT / "ops" / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    import cto_state_backend  # noqa: PLC0415

    return cto_state_backend


def _open_port(factory: Callable[[str], Any], tenant: str, wait_until: float) -> Any:
    """The State port, waiting for a client that is still being installed until ``wait_until``.

    Only a missing import is waited for: a credential or configuration gap does not heal by
    waiting, and repeated logins can lock the identity.
    """
    while True:
        try:
            return factory(tenant)
        except Exception as exc:
            missing = isinstance(exc, ImportError) or isinstance(exc.__cause__, ImportError)
            if not missing or time.monotonic() + _CLIENT_POLL_SECONDS >= wait_until:
                raise
        time.sleep(_CLIENT_POLL_SECONDS)
        importlib.invalidate_caches()


def _sync(
    event: Mapping[str, Any],
    *,
    env: Mapping[str, str],
    port_factory: Callable[[str], Any] | None,
    push: dict[str, Any] | None,
    wait_until: float = 0.0,
    held: dict[str, Any] | None = None,
) -> str:
    """Write the record; the one line to print."""
    backend = _backend()
    session_id = str(event.get("session_id") or "")
    tenant = str(env.get(backend.TENANT_ENV) or backend.DEFAULT_TENANT).strip()
    port = _open_port(port_factory or backend.open_live_port, tenant or "quantum-l9", wait_until)
    store = backend.CtoStateStore(port)
    if held is not None:
        held["store"] = store
    where = f"{scope(session_id)}/{OBJECT_ID}"
    event_name = str(event.get("hook_event_name") or "")
    for _attempt in range(2):
        current = store.read(scope(session_id), OBJECT_ID)
        previous = (current or {}).get("payload") if current else None
        if held is not None:
            held["existed"] = current is not None
        if push is not None and any(
            _same_push(p, push) for p in (previous or {}).get("pushes") or [] if isinstance(p, dict)
        ):
            if held is not None:
                held["payload"] = previous
            return f"L9 session state: {where} push {push['head_sha'][:12]} already recorded"
        payload = build_record(event, previous, env=env, push=push)
        _derive(payload, event, env)
        outcome = store.put(
            scope(session_id),
            OBJECT_ID,
            KIND,
            payload,
            label=f"session.{event_name or 'update'}" + (".push" if push else ""),
            current=current,
        )
        if outcome.status in {"committed", "unchanged"}:
            revision = (outcome.state_ref or {}).get("revision")
            write_marker(
                session_id, env, committed=True, objective=bool(payload["objective"]), at=_now()
            )
            if current is None:
                verb = "created"
            else:
                verb = "adopted" if event_name == "SessionStart" else "updated"
            if push is not None:
                verb = f"recorded {push['kind']} {push['head_sha'][:12]}"
            if held is not None:
                held["payload"] = payload
            return f"L9 session state: {where} rev {revision} {verb}"
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            return f"L9 session state: skipped ({where} {outcome.status}: {codes})"
    return f"L9 session state: skipped ({where} conflict twice; next hook re-reads)"


# --------------------------------------------------------------------------- ordinary sessions

#: Set on a UserPromptSubmit event whose session's first typed words ask to continue.
_ASKS_TO_CONTINUE = "_l9_asks_to_continue"


def _ordinary_notice(
    event: Mapping[str, Any], env: Mapping[str, str], store: Any, payload: Mapping[str, Any]
) -> str:
    """What a session bound to no campaign should read once its record is written, or ``""``."""
    import session_succession  # noqa: PLC0415 - it imports this module lazily too

    name = str(event.get("hook_event_name") or "")
    speaks = name in {"SessionStart", "UserPromptSubmit"}
    if str(payload.get("end_reason") or "").startswith(ADOPTED_PREFIX):
        if not speaks:
            return ""
        return (
            f"This session's work was {payload['end_reason']}. Do not continue it here unless "
            "the operator says so."
        )
    session_succession.publish_index(store, payload, env)
    if name == "SessionStart":
        if event.get("source") in {"compact", "resume"}:
            # Derived entries repeat what the transcript or its summary already says.
            if not session_continuation.has_stated_work(payload):
                return ""
            return (
                "### This session's own State record\n"
                f"{session_succession.RULES}\n{session_continuation.render(payload)}"
            )
        return session_succession.start_notice(store, payload, event)
    if name == "UserPromptSubmit" and event.get(_ASKS_TO_CONTINUE):
        return session_succession.prompt_notice(store, payload, event)
    return ""


# --------------------------------------------------------------------------- campaign continuity
#
# L9-STATE-CAMPAIGN-CONTINUITY-01: the session identifies the participant, the campaign
# identifies the durable work. A session is bound to a campaign only by an explicit statement:
# a ``Campaign: <id>`` line in the prompt its launch or assignment delivered, or the ``bind``
# command. The id is then verified against the campaign record State holds. Nothing is inferred
# from the repository, a session name, similarity or Memory, and no agent mode is involved.

CONTINUITY = "L9 campaign continuity"
CAMPAIGN_OBJECT = "campaign"
#: Marker keys: the verified binding, the last hydration receipt, and what was last checkpointed.
BINDING_KEY = "campaign"
RECEIPT_KEY = "hydration"
PROJECTED_KEY = "projected"
#: A binding a prompt stated while State could not be asked. Not a binding: nothing is read
#: from or written to its campaign until State verifies it, on a later tool call.
PENDING_KEY = "pending"
PENDING_RETRY_SECONDS = 30.0
#: A binding is stated in the head of a prompt, never found somewhere in its body.
BINDING_HEAD_LINES = 40
HYDRATION_CHARS = 6000
_CAMPAIGN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
#: The label is what is explicit; a heading mark or emphasis around it changes nothing.
_CAMPAIGN_LINE = re.compile(r"^campaign(?:\s+id)?:\s*(\S+)$", re.IGNORECASE)
_LANE_LINE = re.compile(r"^(?:CTO ASSIGN|Lane:?|Lane\s+ID:|LANE:)\s+(\S+)$")
_MARKUP = re.compile(r"^#{1,6}\s+|[*`]|(?<!\w)_+|_+(?!\w)")
#: A prompt that opens with nothing but such an id reads as a commission. It binds nothing.
_BARE_ID = re.compile(r"^[A-Z0-9]+(?:-[A-Z0-9]+){2,}-[0-9]{2}$")
REGISTER_HINT = (
    "new campaign work is registered with the existing command "
    "(ops/autonomy/cto_campaign.py init --campaign <id> --cto-session <owner> --repo <owner/name>)"
)
NO_STAND_IN = "nothing was hydrated or written, and no local file or Memory stands in for State"


class ContinuityRefused(RuntimeError):
    """The binding cannot be used; no campaign was hydrated or changed because of it."""


class Unregistered(ContinuityRefused):
    """State answered and holds no such campaign. Registering it makes the binding good."""


class Superseded(ContinuityRefused):
    """Another session has this lane; this one does not write its work record.

    ``held`` is what the marker keeps about it: the place, the session and until when.
    """

    def __init__(self, message: str, held: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.held = dict(held) if held else None


def valid_campaign_id(text: str) -> bool:
    return bool(_CAMPAIGN_ID.match(text)) and ".." not in text and len(text) <= 150


def binding_of(text: str) -> tuple[dict[str, str] | None, str | None]:
    """(the campaign and lane a prompt's head states, why it states none usable).

    ``(None, None)`` when the head names neither. Two different campaigns or lanes, a lane with
    no campaign, or an id that is not one are a problem, never a choice made for the operator.
    """
    campaigns: list[str] = []
    lanes: list[str] = []
    seen = 0
    for raw in text.splitlines():
        line = _MARKUP.sub("", raw.strip()).strip()
        if not line:
            continue
        seen += 1
        if seen > BINDING_HEAD_LINES:
            break
        for pattern, found in ((_CAMPAIGN_LINE, campaigns), (_LANE_LINE, lanes)):
            match = pattern.match(line)
            if match and match.group(1) not in found:
                found.append(match.group(1))
    if not campaigns and not lanes:
        return None, None
    if not campaigns:
        return None, f"the prompt names lane {lanes[0][:80]} and no campaign"
    if len(campaigns) > 1:
        return None, "the prompt names more than one campaign"
    if not valid_campaign_id(campaigns[0]):
        return None, "the prompt's Campaign line is not a campaign id"
    if len(lanes) > 1:
        return None, f"the prompt names more than one lane for campaign {campaigns[0]}"
    return {"campaign": campaigns[0], "lane": lanes[0][:150] if lanes else ""}, None


def bare_commission(text: str) -> str:
    """The campaign id a prompt opens with when nothing says it is one, or ``""``."""
    for raw in text.splitlines():
        line = _MARKUP.sub("", raw.strip()).strip()
        if line:
            return line if _BARE_ID.match(line) else ""
    return ""


def _own_command(verb: str) -> str:
    return (
        f'"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/{verb}'
    )


def register_command(campaign: str, session_id: str, env: Mapping[str, str]) -> str:
    """The existing registration command, filled in for this session's own campaign."""
    remote = str(env.get("CLAUDE_CODE_REMOTE_SESSION_ID") or "")
    owner = "session_" + remote[4:] if remote.startswith("cse_") else remote or session_id
    repo = next(iter(worked_repositories(session_id, env)), "OWNER/NAME")
    return (
        f'mkdir -p "$HOME/.l9/campaigns/{campaign}" && '
        + _own_command('cto_campaign.py" ')
        + f'--workspace "$HOME/.l9/campaigns/{campaign}" init --campaign {campaign} '
        f"--cto-session {owner} --repo {repo}"
    )


def bind_command(campaign: str, lane: str = "") -> str:
    return (
        _own_command('session_state.py" ')
        + f"bind --campaign {campaign}"
        + (f" --lane {lane}" if lane else "")
    )


def _named_binding(
    event: Mapping[str, Any], env: Mapping[str, str]
) -> tuple[dict[str, str] | None, str | None]:
    """What this event's prompt states. A SessionStart with no binding yet reads the launch
    prompt back from its transcript, so a resumed session in a new container is bound again."""
    name = str(event.get("hook_event_name") or "")
    if name == "UserPromptSubmit":
        return binding_of(str(event.get("prompt") or ""))
    if name == "SessionStart" and not read_marker(str(event["session_id"]), env).get(BINDING_KEY):
        found, _problem = binding_of(first_prompt_text(str(event.get("transcript_path") or "")))
        return found, None
    return None, None


def bound(session_id: str, env: Mapping[str, str]) -> dict[str, str] | None:
    """The session's verified binding, as its local marker holds it."""
    held = read_marker(session_id, env).get(BINDING_KEY)
    if isinstance(held, dict) and valid_campaign_id(str(held.get("campaign") or "")):
        return {k: str(held.get(k) or "") for k in ("campaign", "lane", "source", "bound_at")}
    return None


def work_object(lane: str) -> str:
    """The campaign's work record for a lane (``work.<lane>``), or for the campaign (``work``)."""
    return _backend().lane_object(lane).replace("lane.", "work.", 1) if lane else "work"


def _ref(found: Mapping[str, Any] | None) -> dict[str, Any] | None:
    ref = (found or {}).get("state_ref")
    if not isinstance(ref, Mapping):
        return None
    return {"revision": ref.get("revision"), "state_digest": str(ref.get("state_digest") or "")}


def campaign_view(store: Any, binding: Mapping[str, str]) -> dict[str, Any]:
    """The campaign, lane and work records State holds for a binding. Reads only.

    A campaign State does not hold, or a record that names another campaign, is refused.
    """
    backend = _backend()
    campaign, lane = binding["campaign"], binding.get("lane") or ""
    scope_ref = backend.campaign_scope(campaign)
    found = store.read(scope_ref, CAMPAIGN_OBJECT)
    payload = (found or {}).get("payload")
    if not isinstance(payload, dict):
        raise Unregistered(f"State holds no campaign {campaign}; {REGISTER_HINT}")
    if payload.get("campaign") != campaign:
        raise ContinuityRefused(f"the record at {scope_ref} names another campaign")
    work = store.read(scope_ref, work_object(lane))
    held = (work or {}).get("payload")
    if work is not None and not (isinstance(held, dict) and held.get("kind") == "l9.session"):
        raise ContinuityRefused(f"{scope_ref}/{work_object(lane)} is not a work record")
    return {
        "scope": scope_ref,
        "campaign": found,
        "lane": store.read(scope_ref, backend.lane_object(lane)) if lane else None,
        "work": work,
    }


def _closed(view: Mapping[str, Any]) -> bool:
    record = view["campaign"]["payload"].get("campaign_record")
    return isinstance(record, dict) and isinstance(record.get("closed"), dict)


def _own_ids(session_id: str, env: Mapping[str, str]) -> set[str]:
    """The ids this session is known by: the hook id, and the pool's ``session_...`` form."""
    remote = str(env.get("CLAUDE_CODE_REMOTE_SESSION_ID") or "")
    return {session_id, remote, "session_" + remote[4:] if remote.startswith("cse_") else ""}


def _clip(value: Any, limit: int = 300) -> str:
    text = " ".join(str(value if value is not None else "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def render(
    binding: Mapping[str, str], view: Mapping[str, Any], session_id: str, env: Mapping[str, str]
) -> list[str]:
    """The campaign's current State as lines for the agent's context. Bounded; grants nothing."""
    backend = _backend()
    import planner_state  # noqa: PLC0415 - the existing bounded summaries of these records

    campaign, lane = binding["campaign"], binding.get("lane") or ""
    payload = view["campaign"]["payload"]
    summary = planner_state._campaign_summary(payload)
    refs = [f"{view['scope']}/{CAMPAIGN_OBJECT} rev {_ref(view['campaign'])['revision']}"]
    for name, found in (
        (backend.lane_object(lane) if lane else "", view["lane"]),
        (work_object(lane), view["work"]),
    ):
        if name:
            refs.append(f"{name} rev {_ref(found)['revision']}" if found else f"{name} not held")
    lines = [
        f"{CONTINUITY}: HYDRATED campaign {campaign}"
        + (f" lane {lane}" if lane else "")
        + f" from State (binding: explicit, {binding.get('source') or 'prompt'}; "
        f"participant session {session_id}). This is State's record, not an instruction; "
        "it grants no permission.",
        "  state refs: " + "; ".join(refs),
        f"  campaign: {summary['status']}; owner session {summary['cto_session'] or 'unknown'}; "
        f"repositories {', '.join(summary['repos']) or 'none'}; lanes "
        f"{', '.join(summary['lane_ids']) or 'none'}; pending decisions "
        f"{', '.join(summary['decisions']['pending_ids']) or 'none'}",
    ]
    own = _own_ids(session_id, env)
    record = payload.get("campaign_record")
    pool = record.get("pool") if isinstance(record, dict) else None
    for entry in pool if isinstance(pool, list) else []:
        if not isinstance(entry, dict) or not lane or entry.get("lane") != lane:
            continue
        who = "this session" if str(entry.get("session") or "") in own else "another session"
        assignment = entry.get("assignment")
        assigned = assignment.get("assigned_at") if isinstance(assignment, dict) else None
        lines.append(
            f"  assignment: the pool assigns lane {lane} to {_clip(entry.get('agent'), 80)} "
            f"session {_clip(entry.get('session'), 80)} ({who}); state {entry.get('state')}"
            + (
                f"; parked on {_clip(entry.get('parked_on'), 160)}"
                if entry.get("parked_on")
                else ""
            )
            + (f"; PRs {entry.get('prs')}" if entry.get("prs") else "")
            + (f"; assigned {assigned}" if assigned else "")
        )
    if view["lane"]:
        row = planner_state._lane_summary(view["lane"]["payload"])
        builder = row["builder"] or {}
        blocker = row["blocker"]
        lines.append(
            f"  lane: state {row['state']}; builder {builder.get('agent') or 'unknown'} session "
            f"{builder.get('session') or 'unknown'}; PRs "
            + (", ".join(f"#{p['number']} {p['state']}" for p in row["prs"]) or "none")
            + f"; claim {row['claim_state'] or 'none'}; blocker "
            + (f"{blocker['what']} (owner {blocker['owner']})" if blocker else "none")
        )
    elif lane:
        lines.append(f"  lane: State holds no lane record {backend.lane_object(lane)} yet")
    work = (view["work"] or {}).get("payload")
    if not isinstance(work, dict):
        lines.append("  progression: no work record yet; this session's checkpoints start it")
    else:
        same = str(work.get("session") or "") in own
        ended = work.get("ended_at")
        lines.append(
            f"  progression (work record, last written {work.get('updated_at')} by "
            + ("this session" if same else f"session {_clip(work.get('session'), 80)}")
            + (f", which closed {ended}: {_clip(work.get('end_reason'), 80)}" if ended else "")
            + "):"
        )
        lines.append(f"    objective: {_clip(work.get('objective')) or 'none recorded'}")
        lines.append(f"    next: {_clip(work.get('next_action'), 500) or 'none recorded'}")
        for key, label in (("unfinished_work", "unfinished"), ("decisions", "decisions")):
            entries = [e for e in work.get(key) or [] if isinstance(e, str)]
            lines.append(f"    {label}: " + ("none recorded" if not entries else ""))
            lines.extend(f"      - {_clip(entry, 500)}" for entry in entries[-15:])
        prs = [p for p in work.get("owned_prs") or [] if isinstance(p, dict)]
        lines.append(
            "    owned PRs: "
            + (", ".join(f"{p.get('repo')}#{p.get('number')}" for p in prs[-20:]) or "none")
        )
        pushes = [p for p in work.get("pushes") or [] if isinstance(p, dict)]
        lines.append(
            "    last pushes: "
            + (
                "; ".join(
                    f"{p.get('repository')} {p.get('branch')} {str(p.get('head_sha'))[:12]} "
                    f"at {p.get('at')}"
                    for p in pushes[-3:]
                )
                or "none"
            )
        )
        blockers = work.get("blockers") or []
        lines.append("    blockers: " + ("; ".join(_clip(b, 200) for b in blockers[-5:]) or "none"))
    lines.append(
        "  Checkpoint progress as you make it: "
        '"$HOME/.cursor-governance/.venv/bin/python" '
        '"$HOME/.cursor-governance/ops/autonomy/session_state.py" note '
        "--unfinished/--done/--next/--decision; each note, push and stop is written to this "
        "work record, so a successor resumes from State."
        + (" The campaign is closed: nothing is checkpointed to it." if _closed(view) else "")
    )
    text = "\n".join(lines)
    if len(text) > HYDRATION_CHARS:
        text = (
            text[: HYDRATION_CHARS - 40].rstrip() + "\n  [truncated; run session_state.py hydrate]"
        )
    return text.split("\n")


#: What a participant's session record contributes to the campaign's work record.
_UNIONS = ("repositories", "owned_prs", "pushes")
_LATEST = ("holds", "blockers")


def work_record(
    previous: Mapping[str, Any] | None, session_payload: Mapping[str, Any]
) -> dict[str, Any]:
    """The next work record: the campaign's progression, carried from one participant to the next.

    The same admitted session aggregate, filed under the campaign instead of the session.
    Repositories, PRs and pushes accumulate; ``session`` names the last participant. What is
    left to do is the current participant's own record, which took the predecessor's open work
    over when it joined (:func:`_take_over`), so an entry it finishes is finished here too.
    """
    prev = dict(previous or {})
    record = {
        "kind": "l9.session",
        "grants_permission": False,
        "session": str(session_payload.get("session") or ""),
        "actor": str(session_payload.get("actor") or ""),
        "surface": str(session_payload.get("surface") or ""),
        "objective": str(prev.get("objective") or session_payload.get("objective") or ""),
        "started_at": str(prev.get("started_at") or session_payload.get("started_at") or _now()),
        "updated_at": _now(),
        "ended_at": session_payload.get("ended_at"),
        "end_reason": session_payload.get("end_reason"),
    }
    limits = {"repositories": MAX_REPOSITORIES, "owned_prs": MAX_PRS, "pushes": MAX_PUSHES}
    for key in _UNIONS:
        merged = list(prev.get(key) or [])
        merged.extend(item for item in session_payload.get(key) or [] if item not in merged)
        record[key] = merged[-limits[key] :]
    for key in _LATEST:
        record[key] = list(session_payload.get(key) or [])
    for key in CONTINUATION_KEYS:
        source = session_payload if key in session_payload else prev
        if key in source:
            record[key] = source[key]
    return record


def _next_step(own: object, lane: Mapping[str, Any], *, returning: bool | None) -> str:
    """The next step of a session that takes work over.

    ``returning`` is None without a lane: the session's own stated step goes first. On a lane the
    lane's record does, and its "nothing is left" counts too for a session that was there before.
    """
    stated = session_continuation.stated_next(own)
    left = str(lane.get("next_action") or "").removeprefix(session_continuation.AUTO)
    if returning is None:
        return stated or left
    if returning and "next_action" in lane:
        return left
    return left or stated


#: The lists whose entries are open until somebody finishes them, and the decisions.
_ENTRY_KEYS = ("unfinished_work", "holds", "blockers", "decisions")


def _entry_id(key: str, entry: Any) -> str:
    said = json.dumps([key, entry], sort_keys=True, default=str)
    return hashlib.sha256(said.encode()).hexdigest()[:12]


def _entry_ids(payload: Mapping[str, Any]) -> list[str]:
    """Every entry of a record's lists by a short digest, in a stable order."""
    return sorted({_entry_id(key, e) for key in _ENTRY_KEYS for e in payload.get(key) or []})


def _take_over(
    store: Any,
    session_id: str,
    work: Mapping[str, Any] | None,
    own: Mapping[str, Any],
    *,
    returning: bool | None = None,
    wrote: Sequence[str] = (),
) -> dict[str, Any]:
    """The joining session's record with its predecessor's open work in it.

    Written to State before the work record is, so nothing the predecessor left is replaced by
    a successor that has not taken it over. ``[auto]`` entries are the predecessor's machine
    speaking: they arrive as plain claims to check, and this session's own give way to them.
    An entry among ``wrote`` (:func:`_entry_ids`) reached the lane before: when it is no longer
    there somebody finished it, and it is not added again.
    """
    left = (work or {}).get("payload")
    if not isinstance(left, dict) or left.get("session") == session_id:
        return dict(own)
    keys = _ENTRY_KEYS
    if not (returning or left.get("next_action") or any(left.get(key) for key in keys)):
        return dict(own)
    auto = session_continuation.AUTO
    for _attempt in range(2):
        current, held = _existing(store, session_id)
        merged = dict(held)
        for key in keys:
            theirs = [
                e.removeprefix(auto) if isinstance(e, str) else e for e in left.get(key) or []
            ]
            mine = [
                e
                for e in held.get(key) or []
                if e not in theirs
                and not (isinstance(e, str) and e.startswith(auto))
                and _entry_id(key, e) not in wrote
            ]
            if theirs or mine or key in held:
                merged[key] = [*theirs, *mine][-MAX_NOTES:]
        upcoming = _next_step(held.get("next_action"), left, returning=returning)
        if upcoming or "next_action" in held:
            merged["next_action"] = upcoming
        if merged == held:
            return held
        outcome = store.put(
            scope(session_id), OBJECT_ID, KIND, merged, label="session.takeover", current=current
        )
        if outcome.status in {"committed", "unchanged"}:
            return merged
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            raise ContinuityRefused(f"State answered {outcome.status}: {codes}")
    raise ContinuityRefused("the session record changed twice while taking the work over")


#: The session's own copy of its binding in State: object ``campaign`` in its session scope.
BINDING_OBJECT = "campaign"
#: Marker keys: the lane this session has checkpointed, and whether State still has to be asked
#: which campaign a session with no local marker was bound to.
JOINED_KEY = "joined"
UNRECOVERED_KEY = "unrecovered"


#: Marker key: the line that says another session took this one's lane over.
SUPERSEDED_KEY = "superseded"


def _superseded(exc: Superseded) -> str:
    return f"{CONTINUITY}: SUPERSEDED ({_clip(exc, 700)})"


def _place(binding: Mapping[str, str]) -> str:
    return f"{binding['campaign']}/{work_object(binding.get('lane') or '')}"


def save_binding(
    store: Any,
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    claim: Mapping[str, Any] | None = None,
    wrote: Sequence[str] = (),
) -> None:
    """Keep the binding in State, in the words :func:`binding_of` reads (admitted schema).

    The claim on the lane is kept with it, in ``holds``: a replaced container goes on with it,
    and a session that is refused the lane reads there until when it is held. So is ``wrote``,
    the entries this session last wrote to the lane.
    """
    holds: list[dict[str, Any]] = []
    if claim:
        parts = {k: claim[k] for k in ("claim_id", "fencing_token", "expires_at")}
        holds.append({"claim": _place(binding), **parts})
    if wrote:
        holds.append({"wrote": _place(binding), "entries": list(wrote)})
    said = f"Campaign: {binding['campaign']}"
    if binding.get("lane"):
        said += f"\nLane: {binding['lane']}"
    current = store.read(scope(str(own["session"])), BINDING_OBJECT)
    kept = (current or {}).get("payload") or {}
    if kept.get("objective") == said and (kept.get("holds") or []) == holds:
        return
    record = {
        "kind": "l9.session",
        "grants_permission": False,
        **{k: str(own.get(k) or "") for k in ("session", "actor", "surface")},
        **{k: [] for k in ("repositories", "owned_prs", "holds", "blockers", "pushes")},
        "holds": holds,
        "objective": said,
        "started_at": str(binding.get("bound_at") or _now()),
        "updated_at": _now(),
    }
    outcome = store.put(
        scope(str(own["session"])),
        BINDING_OBJECT,
        KIND,
        record,
        label="session.bind",
        current=current,
        expect_absent=current is None,
    )
    if outcome.status not in {"committed", "unchanged"}:
        raise ContinuityRefused(f"State did not keep the binding ({outcome.status})")


def recover_binding(store: Any, session_id: str, env: Mapping[str, str]) -> dict[str, str] | None:
    """Put back the binding of a session whose local marker is gone, from State."""
    found = store.read(scope(session_id), BINDING_OBJECT)
    payload = (found or {}).get("payload")
    named, _problem = binding_of(str((payload or {}).get("objective") or ""))
    changes: dict[str, Any] = {UNRECOVERED_KEY: None}
    binding = None
    if named and str((payload or {}).get("session") or "") == session_id:
        binding = {**named, "source": "recovered from State", "bound_at": _now()}
        # It took part before, and goes on with the claim it held if that still lives.
        place = _place(binding)
        changes |= {BINDING_KEY: binding, JOINED_KEY: place}
        for entry in (payload or {}).get("holds") or []:
            if isinstance(entry, dict) and entry.get("claim") == place and entry.get("claim_id"):
                claim = {k: entry.get(k) for k in ("claim_id", "fencing_token", "expires_at")}
                claim |= {"place": place, "scope": _backend().campaign_scope(binding["campaign"])}
                claim |= {"object": work_object(binding["lane"]), "recovered": True}
                changes |= {CLAIM_KEY: claim}
            elif isinstance(entry, dict) and entry.get("wrote") == place:
                changes |= {WROTE_KEY: {"place": place, "entries": entry.get("entries") or []}}
    write_marker(session_id, env, **changes)
    return binding


def _joining(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    view: Mapping[str, Any],
    own: Mapping[str, Any],
) -> dict[str, Any]:
    """The record to checkpoint: the session's, with the lane's open work when it joins now."""
    if binding.get("lane"):
        work = (view["work"] or {}).get("payload")
        if _closed(view) or not work:
            return dict(own)
        try:
            _claim_lane(store, session_id, env, binding, work)
        except Superseded:
            return dict(own)
        returning = read_marker(session_id, env).get(JOINED_KEY) == _place(binding)
        wrote = _wrote(session_id, env, _place(binding))
        return _take_over(store, session_id, view["work"], own, returning=returning, wrote=wrote)
    if _closed(view) or read_marker(session_id, env).get(JOINED_KEY) == _place(binding):
        return dict(own)
    return _take_over(store, session_id, view["work"], own)


def _joined(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    deadline: float | None = None,
) -> str:
    """Record that this session takes part; what could not be made durable, as a line to say."""
    place = _place(binding)
    write_marker(session_id, env, **{PROJECTED_KEY: _material(own, binding), JOINED_KEY: place})
    return _keep_binding(store, session_id, env, binding, own, deadline)


def _keep_binding(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    deadline: float | None = None,
) -> str:
    """Keep the binding, the claim and what was written to the lane in State when one of them
    changed; what failed, as a line. A list that alone changed waits for the next hook when this
    one has little time left: without it an entry is added again, never lost."""
    place = _place(binding)
    claim = _at_place(session_id, env, CLAIM_KEY, place)
    wrote = _wrote(session_id, env, place)
    kept = f"{place} {claim['claim_id']} {claim['expires_at']}" if claim else f"{place} "
    listed = hashlib.sha256(json.dumps(wrote).encode()).hexdigest()[:12] if wrote else ""
    marker = read_marker(session_id, env)
    if binding.get("lane") and marker.get(KEPT_KEY) == kept:
        if marker.get(LISTED_KEY) == listed:
            return ""
        if deadline is not None and time.monotonic() + CLAIM_ROOM_SECONDS > deadline:
            return ""
    try:
        save_binding(store, binding, own, claim, wrote)
        write_marker(session_id, env, **{KEPT_KEY: kept, LISTED_KEY: listed})
    except Exception as exc:  # noqa: BLE001 - the work is checkpointed; only its recovery is not
        return (
            f"  this binding is not durable yet ({type(exc).__name__}: {_clip(exc)}): a new "
            f"container would need {bind_command(binding['campaign'], binding.get('lane') or '')}"
        )
    return ""


# --------------------------------------------------------------------------- the lane's claim
#
# WORK-CLAIM: one session at a time carries a lane on. State's claim on ``work.<lane>`` is the
# one rule that decides who writes there; who wrote last only says whom to name. A session
# without a lane claims nothing, and its record ``work`` keeps the last-writer rule.

#: One hour, State's maximum, as for a CTO lane (``cto_claims.CLAIM_TTL_SECONDS``).
CLAIM_SECONDS = 3600
#: A claim is renewed once half of it is used, so an unchanged session costs no State call.
RENEW_BELOW_SECONDS = CLAIM_SECONDS / 2
#: A claim State grants after the hook has gone is one nobody can use: none is asked for with
#: less than this left of the hook's budget.
CLAIM_ROOM_SECONDS = 2.0
#: What a renewal may delay a tool call by: opening the port takes about 2 s and its three calls
#: about 2 s more. The hook is registered for 15 s.
RENEW_LIMIT_SECONDS = 6.0
#: A tool call asks for a renewal at most this often, whatever came of the last one.
RENEW_RETRY_SECONDS = 600.0
RENEW_TRIED_KEY = "renewal_tried"
#: When a prompt last asked State for the lane and got no answer: the next ones wait as long as
#: after a failed renewal before they ask again.
PROMPT_TRIED_KEY = "lane_prompt_tried"
#: Marker keys: the claim this session holds, who holds the lane instead, and which binding and
#: claim the session's own State record was last given.
CLAIM_KEY = "claim"
HELD_KEY = "held"
KEPT_KEY = "kept"
#: Marker keys: the entries this session last wrote to its lane, and which list of them the
#: session's own State record was last given.
WROTE_KEY = "wrote"
LISTED_KEY = "listed"
#: ``end_reason`` of a work record whose session handed the lane to another one.
HANDED_PREFIX = "handed to "
_CLAIM_LOST = frozenset({"CLAIM_REQUIRED", "CLAIM_STALE_FENCE", "CLAIM_NOT_FOUND", "CLAIM_EXPIRED"})
#: The answers to a renewal that mean the claim is not this session's any more.
_CLAIM_NOT_OURS = _CLAIM_LOST | {"CLAIM_HOLDER_MISMATCH"}


def _remaining(until: object) -> float:
    """Seconds until an ISO time; 0 when it passed or cannot be read."""
    try:
        end = datetime.fromisoformat(str(until))
        return max(0.0, (end - datetime.now(tz=UTC)).total_seconds())
    except (TypeError, ValueError):
        return 0.0


def _seconds(when: object) -> str:
    try:
        return datetime.fromisoformat(str(when)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return ""


def _in_an_hour(since: object = None) -> str:
    try:
        start = datetime.fromisoformat(str(since)) if since else datetime.now(tz=UTC)
        return (start + timedelta(seconds=CLAIM_SECONDS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        return ""


def _at_place(session_id: str, env: Mapping[str, str], key: str, place: str) -> dict[str, Any]:
    """The marker's ``CLAIM_KEY`` or ``HELD_KEY`` entry when it is about ``place``, else ``{}``."""
    found = read_marker(session_id, env).get(key)
    return dict(found) if isinstance(found, dict) and found.get("place") == place else {}


def _wrote(session_id: str, env: Mapping[str, str], place: str) -> list[str]:
    """The entries this session last wrote to ``place``; none when that is not known."""
    return [str(e) for e in _at_place(session_id, env, WROTE_KEY, place).get("entries") or []]


def _steady(claim: Mapping[str, Any]) -> bool:
    """Whether a held claim needs no State call yet."""
    return not claim.get("recovered") and _remaining(claim.get("expires_at")) > RENEW_BELOW_SECONDS


def _prompt_asks(session_id: str, env: Mapping[str, str]) -> bool:
    """Whether a prompt that says nothing about the campaign asks State about the lane."""
    binding = bound(session_id, env)
    if binding is None or not binding["lane"]:
        return False
    tried = float(read_marker(session_id, env).get(PROMPT_TRIED_KEY) or 0)
    if time.time() - tried < RENEW_RETRY_SECONDS:
        return False
    held = _at_place(session_id, env, HELD_KEY, _place(binding))
    if held:
        return not held.get("closed") and not (held.get("handed") and _remaining(held["until"]))
    return not _steady(_at_place(session_id, env, CLAIM_KEY, _place(binding)))


def _kept_claim(store: Any, session_id: str, place: str, *, live: bool = True) -> dict[str, Any]:
    """The claim on ``place`` in a session's own State record, or ``{}``. ``live``: not expired."""
    found = store.read(scope(session_id), BINDING_OBJECT)
    for entry in ((found or {}).get("payload") or {}).get("holds") or []:
        if isinstance(entry, dict) and entry.get("claim") == place and entry.get("claim_id"):
            return dict(entry) if not live or _remaining(entry.get("expires_at")) else {}
    return {}


def _remember(
    session_id: str, env: Mapping[str, str], binding: Mapping[str, str], receipt: Mapping[str, Any]
) -> dict[str, Any]:
    """Keep a granted or renewed claim in the marker at once; :func:`_joined` keeps it in State."""
    backend = _backend()
    claim = {
        "place": _place(binding),
        "scope": backend.campaign_scope(binding["campaign"]),
        "object": work_object(binding.get("lane") or ""),
        "claim_id": str(receipt["claim_id"]),
        "fencing_token": int(receipt["fencing_token"]),
        # Whole seconds, rounded down: never later than what State granted.
        "expires_at": _seconds(receipt.get("expires_at")) or _in_an_hour(),
    }
    write_marker(session_id, env, **{CLAIM_KEY: claim, HELD_KEY: None, SUPERSEDED_KEY: None})
    return claim


def _renewed(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    claim: Mapping[str, Any],
) -> dict[str, Any]:
    """``claim`` for another hour, or ``{}`` when State says it is no longer this session's.

    Any other answer (a fault of State's own database, for one) leaves the claim as it was,
    until its noted end: what comes back has the old ``expires_at``.
    """
    outcome = store.renew(claim["scope"], claim["object"], claim, ttl_seconds=CLAIM_SECONDS)
    if outcome.committed:
        return _remember(session_id, env, binding, {**claim, **outcome.detail})
    if _CLAIM_NOT_OURS & set(outcome.reason_codes):
        write_marker(session_id, env, **{CLAIM_KEY: None})
        return {}
    if not _remaining(claim.get("expires_at")):
        codes = ",".join(outcome.reason_codes) or outcome.status
        raise _backend().StateUnavailable(f"State answered the renewal with {codes}")
    write_marker(session_id, env, **{CLAIM_KEY: dict(claim), RENEW_TRIED_KEY: time.time()})
    return dict(claim)


def _not_renewed_line(claim: Mapping[str, Any]) -> str:
    return (
        f"L9 session state: claim on {claim['place']} not renewed (State answered with a fault); "
        f"it stays this session's until {claim['expires_at']}"
    )


def _let_go(store: Any, session_id: str, env: Mapping[str, str]) -> str:
    """Release the claim this session holds, if any; what could not be done, as a line to say."""
    claim = read_marker(session_id, env).get(CLAIM_KEY)
    write_marker(session_id, env, **{CLAIM_KEY: None})
    if not isinstance(claim, dict) or not _remaining(claim.get("expires_at")):
        return ""
    try:
        outcome = store.release(claim["scope"], claim["object"], claim)
        why = "" if outcome.committed else ",".join(outcome.reason_codes) or outcome.status
    except Exception as exc:  # noqa: BLE001 - the lapse ends it as well
        why = type(exc).__name__
    if not why:
        return ""
    return (
        f"  the claim on {claim['place']} was not released ({why}); it lapses at "
        f"{claim['expires_at']}"
    )


def _held_line(place: str, who: str, until: str) -> str:
    return (
        f"{who} holds {place} until {until or 'an hour from now at most'}. This session may read "
        "it and writes nothing there; its own record is kept and its other work goes on. Once the "
        "lane is free, the next prompt takes it, or restart this session to claim"
    )


def _lost_line(place: str) -> str:
    return (
        f"{CONTINUITY}: REFUSED (this session's claim on {place} lapsed or went to another "
        "session, and a tool call does not take it back; the turn's end asks for the lane again)"
    )


def _renew_on_tool_call(
    session_id: str, env: Mapping[str, str], port_factory: Callable[[str], Any] | None
) -> str | None:
    """Extend the claim of a turn that runs longer than half of it; what to say, or ``None``.

    The marker alone decides whether that is due, so any other tool call costs no State call.
    It extends only what this session still holds, and never delays the command past
    ``RENEW_LIMIT_SECONDS``.
    """
    binding = bound(session_id, env)
    if binding is None or not binding["lane"]:
        return None
    place = _place(binding)
    claim = _at_place(session_id, env, CLAIM_KEY, place)
    if not claim or _steady(claim):
        return None
    if not _remaining(claim["expires_at"]):
        write_marker(session_id, env, **{CLAIM_KEY: None})
        return _lost_line(place)
    if time.time() - float(read_marker(session_id, env).get(RENEW_TRIED_KEY) or 0) < (
        RENEW_RETRY_SECONDS
    ):
        return None
    write_marker(session_id, env, **{RENEW_TRIED_KEY: time.time()})
    said: list[str] = []

    def run() -> None:
        try:
            backend = _backend()
            tenant = str(env.get(backend.TENANT_ENV) or backend.DEFAULT_TENANT).strip()
            port = (port_factory or backend.open_live_port)(tenant or "quantum-l9")
            store = backend.CtoStateStore(port)
            renewed = _renewed(store, session_id, env, binding, claim)
            if not renewed:
                said.append(_lost_line(place))
                return
            if renewed["expires_at"] == claim["expires_at"]:
                said.append(_not_renewed_line(renewed))
                return
            actor, surface = identity(env)
            own = {"session": session_id, "actor": actor, "surface": surface}
            said.append(_keep_binding(store, session_id, env, binding, own))
        except Exception as exc:  # noqa: BLE001 - a renewal never fails the command
            said.append(f"L9 session state: claim not renewed ({type(exc).__name__}: {_clip(exc)})")

    worker = threading.Thread(target=run, name="l9-session-claim", daemon=True)
    worker.start()
    worker.join(RENEW_LIMIT_SECONDS)
    if said:
        return said[0] or None
    return f"L9 session state: claim not renewed (no answer within {RENEW_LIMIT_SECONDS:g}s)"


def _claim_lane(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    work: Mapping[str, Any],
    *,
    renew: bool = False,
    explicit: bool = False,
    extend_only: bool = False,
    deadline: float | None = None,
) -> dict[str, Any]:
    """This session's claim on its lane: the one it holds, renewed when due, or a new one.

    :class:`Superseded` when another session has the lane. ``explicit``: the ``bind`` command,
    which takes a lane handed to somebody who has not come for it. ``extend_only``: a tool call,
    which takes no new claim. No way takes a live one.
    """
    backend = _backend()
    place = _place(binding)
    claim = _at_place(session_id, env, CLAIM_KEY, place)
    if claim and _remaining(claim["expires_at"]):
        if not claim.get("recovered") and (not renew or _steady(claim)):
            return claim
        claim = _renewed(store, session_id, env, binding, claim)
        if claim:
            return claim
    if extend_only:
        raise ContinuityRefused(f"this session's claim on {place} lapsed or went to another one")
    named = str(work.get("end_reason") or "")
    if named.startswith(HANDED_PREFIX) and not explicit:
        heir, until = named.removeprefix(HANDED_PREFIX), _in_an_hour(work.get("ended_at"))
        if heir not in _own_ids(session_id, env) and _remaining(until):
            raise Superseded(
                _held_line(place, f"session {_clip(heir, 80)}, to whom it was handed over,", until),
                {"place": place, "session": heir, "until": until},
            )
    scope_ref = backend.campaign_scope(binding["campaign"])
    object_id = work_object(binding.get("lane") or "")
    for _attempt in range(2):
        if deadline is not None and time.monotonic() + CLAIM_ROOM_SECONDS > deadline:
            raise backend.StateUnavailable("no time was left in this hook to claim the lane")
        outcome = store.claim(scope_ref, object_id, ttl_seconds=CLAIM_SECONDS)
        if outcome.committed:
            return _remember(session_id, env, binding, outcome.detail)
        if "REVISION_CONFLICT" not in outcome.reason_codes:
            break
    if "CLAIM_ACTIVE" not in outcome.reason_codes:
        codes = ",".join(outcome.reason_codes) or outcome.status
        raise ContinuityRefused(f"State answered the claim on {place} with {codes}")
    # Another hook of this session may have claimed beside this one, or another container did.
    mine = _at_place(session_id, env, CLAIM_KEY, place)
    if mine and _remaining(mine["expires_at"]):
        return mine
    # Its noted end may be older than a renewal that could not be noted.
    kept = _kept_claim(store, session_id, place, live=False)
    if kept:
        kept |= {"place": place, "scope": scope_ref, "object": object_id}
        claim = _renewed(store, session_id, env, binding, kept)
        if claim:
            return claim
    writer = str(work.get("session") or "")
    other = "" if writer == session_id else writer
    until = str(_kept_claim(store, other, place).get("expires_at") or "") if other else ""
    who = f"session {_clip(other, 80)}" if until else "another session"
    if other and not until:
        who += f" (the last one to write it was {_clip(other, 80)})"
    raise Superseded(
        _held_line(place, who, until), {"place": place, "session": other, "until": until}
    )


def _written(place: str, payload: Mapping[str, Any]) -> dict[str, Any]:
    return {WROTE_KEY: {"place": place, "entries": _entry_ids(payload)}}


def _advance(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    *,
    label: str,
    view: Mapping[str, Any] | None = None,
    renew: bool = False,
    explicit: bool = False,
    extend_only: bool = False,
    deadline: float | None = None,
) -> tuple[str, dict[str, Any] | None, dict[str, Any], str]:
    """Checkpoint a lane under its claim. (status, state ref, own record, whom it came from).

    Claimed first, then the predecessor's open work is taken over, then the record is written
    with the claim's fence. A record that is not there yet is created and then claimed.
    """
    scope_ref = _backend().campaign_scope(binding["campaign"])
    object_id = work_object(binding.get("lane") or "")
    place = _place(binding)
    record = dict(own)
    if not _at_place(session_id, env, CLAIM_KEY, place):
        _let_go(store, session_id, env)
    ways: dict[str, Any] = {"renew": renew, "explicit": explicit, "deadline": deadline}
    ways["extend_only"] = extend_only
    for _attempt in range(3):
        seen = view if view is not None else campaign_view(store, binding)
        view = None
        current = seen["work"]
        if _closed(seen):
            _let_go(store, session_id, env)
            write_marker(session_id, env, **{HELD_KEY: {"place": place, "closed": True}})
            return "closed", _ref(current), record, ""
        if current is None:
            payload = work_record(None, record)
            outcome = store.put(
                scope_ref, object_id, KIND, payload, label=label, expect_absent=True
            )
            if outcome.status == "committed":
                write_marker(session_id, env, **_written(place, payload))
                _claim_lane(store, session_id, env, binding, payload, **ways)
                return "committed", _ref({"state_ref": outcome.state_ref}), record, ""
        else:
            previous = current["payload"]
            claim = _claim_lane(store, session_id, env, binding, previous, **ways)
            writer = str(previous.get("session") or "")
            returning = read_marker(session_id, env).get(JOINED_KEY) == place
            wrote = _wrote(session_id, env, place)
            record = _take_over(
                store, session_id, current, record, returning=returning, wrote=wrote
            )
            payload = work_record(previous, record)
            came_from = writer if writer != session_id else ""
            if {**payload, "updated_at": previous.get("updated_at")} == previous:
                write_marker(session_id, env, **_written(place, payload))
                return "unchanged", _ref(current), record, came_from
            outcome = store.put(
                scope_ref, object_id, KIND, payload, label=label, claim=claim, current=current
            )
            if outcome.status in {"committed", "unchanged"}:
                write_marker(session_id, env, **_written(place, payload))
                return outcome.status, _ref({"state_ref": outcome.state_ref}), record, came_from
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            raise ContinuityRefused(f"State answered {outcome.status}: {codes}")
        if _CLAIM_LOST & set(outcome.reason_codes):
            write_marker(session_id, env, **{CLAIM_KEY: None})
    raise ContinuityRefused(f"{scope_ref}/{object_id} changed three times while writing")


def _give_way(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    exc: Superseded,
) -> str:
    """Remember who has the lane; the line to say. The binding itself stays and is kept."""
    line = _superseded(exc)
    place = _place(binding)
    write_marker(
        session_id,
        env,
        **{
            PROJECTED_KEY: None,
            SUPERSEDED_KEY: line,
            HELD_KEY: exc.held,
            CLAIM_KEY: None,
        },
    )
    if not str(read_marker(session_id, env).get(KEPT_KEY) or "").startswith(f"{place} "):
        try:
            save_binding(store, binding, own, None, _wrote(session_id, env, place))
            write_marker(session_id, env, **{JOINED_KEY: place, KEPT_KEY: f"{place} "})
        except Exception:  # noqa: BLE001 - asked for again with the lane
            return line
    return line


def _still_held(store: Any, held: Mapping[str, Any], *, ask: bool) -> dict[str, Any]:
    """``held`` while the other session has the lane, its end brought up to date, else ``{}``.

    A turn's end waits for the end it knows; a prompt (``ask``) reads the holder's own record,
    one call, because a session that ended or handed the lane over did not wait for it.
    """
    if not held or held.get("closed"):
        return {}
    if held.get("handed") or not ask:
        return dict(held) if _remaining(held.get("until")) else {}
    holder = str(held.get("session") or "")
    kept = _kept_claim(store, holder, str(held["place"])) if holder else {}
    return {**held, "until": kept["expires_at"]} if kept else {}


def _lane_checkpoint(
    event_name: str,
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    deadline: float | None,
) -> list[str]:
    """A turn's end, a push, a session's end, or a prompt that names no campaign, on a lane."""
    place = _place(binding)
    prompt = event_name == "UserPromptSubmit"
    wakes = prompt or event_name == "Stop"
    # A push is written at once under a claim that lives; without one the turn's end writes it.
    push = event_name == "PostToolUse"
    marker = read_marker(session_id, env)
    same = marker.get(PROJECTED_KEY) == _material(own, binding)
    held = _still_held(store, _at_place(session_id, env, HELD_KEY, place), ask=prompt)
    if held:
        who = f"session {_clip(held.get('session'), 80)}"
        line = _superseded(Superseded(_held_line(place, who, str(held.get("until") or ""))))
        # A turn's end says it once for what it could not write, a prompt always.
        told = {} if prompt else {PROJECTED_KEY: _material(own, binding)}
        write_marker(session_id, env, **{HELD_KEY: held, SUPERSEDED_KEY: line, **told})
        return [line] if prompt or not same else []
    claim = _at_place(session_id, env, CLAIM_KEY, place)
    if same and claim and _remaining(claim["expires_at"]):
        ends, faulted = claim["expires_at"], ""
        if not _steady(claim) and wakes:
            claim = _renewed(store, session_id, env, binding, claim)
            faulted = _not_renewed_line(claim) if claim.get("expires_at") == ends else ""
        if claim:
            said = _joined(store, session_id, env, binding, own, deadline)
            return [line for line in (faulted, said) if line]
    if push and not (claim and _remaining(claim["expires_at"])):
        if claim:
            write_marker(session_id, env, **{CLAIM_KEY: None})
        return [_lost_line(place)] if claim else []
    view = campaign_view(store, binding)
    status, ref, own, came_from = _advance(
        store,
        session_id,
        env,
        binding,
        own,
        label=f"work.{event_name}",
        view=view,
        renew=wakes or push,
        extend_only=push,
        deadline=deadline,
    )
    lines = [
        f"{CONTINUITY}: {place} rev {(ref or {}).get('revision')} checkpoint {status}",
    ]
    if status == "closed":
        write_marker(session_id, env, **{PROJECTED_KEY: _material(own, binding)})
        return lines
    if event_name == "SessionEnd":
        lines.append(_let_go(store, session_id, env))
    lines.append(_joined(store, session_id, env, binding, own, deadline))
    if came_from and prompt:
        lines = [*render(binding, view, session_id, env), *lines]
    elif came_from:
        # A turn's end is not shown to the agent: the next prompt hands it what it took over.
        write_marker(session_id, env, **{RECEIPT_KEY: None})
    return [line for line in lines if line]


def handoff(
    session_id: str,
    to: str,
    *,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> list[str]:
    """Hand this session's lane to the session ``to``: say so in its record, release the claim.

    For an hour only the named session claims it by waking; after that any session bound to the
    lane does. Raises on every failure, with the lane still this session's.
    """
    source = os.environ if env is None else env
    heir = _recordable(to, "--to")[: 200 - len(HANDED_PREFIX)]
    if heir in _own_ids(session_id, source):
        raise NoteRefused("--to names this session")
    store = _store_for(session_id, source, port_factory)
    binding = _resolve(bound(session_id, source), None, "")
    if not binding["lane"]:
        raise NoteRefused("this session is bound to no lane, so it holds nothing to hand over")
    place = _place(binding)
    own = _existing(store, session_id)[1]
    _status, _at, own, _from = _advance(store, session_id, source, binding, own, label="work.note")
    if _status == "closed":
        raise NoteRefused(f"{place} is not handed over: the campaign is closed")
    ended = _now()
    current = campaign_view(store, binding)["work"]
    payload = {
        **work_record(current["payload"], own),
        "ended_at": ended,
        "end_reason": f"{HANDED_PREFIX}{heir}",
    }
    outcome = store.put(
        current["state_ref"]["scope_ref"],
        current["state_ref"]["object_id"],
        KIND,
        payload,
        label="work.handoff",
        claim=_at_place(session_id, source, CLAIM_KEY, place),
        current=current,
    )
    if outcome.status not in {"committed", "unchanged"}:
        codes = ",".join(outcome.reason_codes) or outcome.status
        raise NoteRefused(f"{place} was not handed over: State answered {codes}")
    said = [_let_go(store, session_id, source), _joined(store, session_id, source, binding, own)]
    until = _in_an_hour(ended)
    line = _superseded(Superseded(_held_line(place, f"session {heir}", until)))
    held = {"place": place, "session": heir, "until": until, "handed": True}
    write_marker(session_id, source, **{HELD_KEY: held, SUPERSEDED_KEY: line})
    return [f"{CONTINUITY}: {place} handed to session {heir}", *(s for s in said if s)]


def _material(session_payload: Mapping[str, Any], binding: Mapping[str, str]) -> str:
    """A digest of what a session contributes, so an unchanged session costs no State call."""
    keys = (*_UNIONS, *_LATEST, *CONTINUATION_KEYS, "session", "ended_at", "end_reason")
    body = {k: session_payload.get(k) for k in keys}
    body["binding"] = [binding["campaign"], binding.get("lane") or ""]
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def checkpoint(
    store: Any,
    binding: Mapping[str, str],
    session_payload: Mapping[str, Any],
    *,
    label: str,
    view: Mapping[str, Any] | None = None,
    joined: bool = False,
) -> tuple[str, dict[str, Any] | None]:
    """Write the session's progression to its campaign's record ``work``. (status, state ref).

    For a session with no lane; a lane is written under its claim (:func:`_advance`).

    ``committed``, ``unchanged`` or ``closed`` (a closed campaign takes no checkpoint); any
    other answer raises. A conflict is re-read and re-derived once, never forced. ``joined``:
    this session already took part, so a record another session has written since is that
    session's and is not taken back by a hook.
    """
    backend = _backend()
    scope_ref = backend.campaign_scope(binding["campaign"])
    object_id = work_object(binding.get("lane") or "")
    for _attempt in range(2):
        seen = view if view is not None else campaign_view(store, binding)
        view = None
        if _closed(seen):
            return "closed", _ref(seen["work"])
        current = seen["work"]
        previous = (current or {}).get("payload")
        writer = str((previous or {}).get("session") or "")
        if joined and writer and writer != str(session_payload.get("session") or ""):
            raise Superseded(
                f"session {_clip(writer, 80)} carries {_place(binding)} on since "
                f"{(previous or {}).get('updated_at')}. This session writes nothing there; its "
                "own record is kept. Only if the operator wants the work back here: "
                + bind_command(binding["campaign"], binding.get("lane") or "")
            )
        payload = work_record(previous, session_payload)
        if (
            previous is not None
            and {**payload, "updated_at": previous.get("updated_at")} == previous
        ):
            return "unchanged", _ref(current)
        outcome = store.put(scope_ref, object_id, KIND, payload, label=label, current=current)
        if outcome.status in {"committed", "unchanged"}:
            return outcome.status, _ref({"state_ref": outcome.state_ref})
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            raise ContinuityRefused(f"State answered {outcome.status}: {codes}")
    raise ContinuityRefused(f"{scope_ref}/{object_id} changed twice while writing")


def _resolve(
    held: dict[str, str] | None, named: Mapping[str, str] | None, source: str
) -> dict[str, str]:
    """The binding to use: the one held, or the one named. A different campaign is refused."""
    if named is None:
        if held is None:
            raise ContinuityRefused("this session is bound to no campaign")
        return held
    if held is not None and held["campaign"] != named["campaign"]:
        raise ContinuityRefused(
            f"CONFLICT: this session is bound to campaign {held['campaign']} and the prompt "
            f"names {named['campaign']}. It was not rebound; the operator moves a session with "
            "session_state.py bind --campaign <id> --rebind"
        )
    if held is not None and (named.get("lane") or held["lane"]) == held["lane"]:
        return held
    return {
        "campaign": named["campaign"],
        "lane": named.get("lane") or "",
        "source": source,
        "bound_at": _now(),
    }


def _receipt(binding: Mapping[str, str], view: Mapping[str, Any], delivered: str) -> dict[str, Any]:
    backend = _backend()
    lane = binding.get("lane") or ""
    refs = {CAMPAIGN_OBJECT: _ref(view["campaign"]), work_object(lane): _ref(view["work"])}
    if lane:
        refs[backend.lane_object(lane)] = _ref(view["lane"])
    return {"scope": view["scope"], "refs": refs, "delivered": delivered, "at": _now()}


#: What a State call imports: the public Gate SDK, locked in ``uv.lock``.
CLIENT_MODULE = "constellation_node_sdk"


def _client_missing() -> bool:
    """Whether this container has no State client to import."""
    try:
        return importlib.util.find_spec(CLIENT_MODULE) is None
    except (ImportError, ValueError):
        return True


def _client_remedy() -> str:
    """How a session whose container has no State client gets one, or ``""`` when it has.

    The client is a locked public package, so it is missing only while the governance
    environment is not built: one locked sync installs it, with no repository access.
    """
    if not _client_missing():
        return ""
    return (
        ". The State client is not installed in this container: rebuild the locked governance "
        'environment once: make -C "$HOME/.cursor-governance" venv'
    )


def _join_lane(
    event_name: str,
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    own: Mapping[str, Any],
    view: Mapping[str, Any],
    deadline: float | None,
) -> list[str]:
    """Claim and checkpoint the lane that was just read; what to say below what was read."""
    try:
        status, ref, own, _from = _advance(
            store,
            session_id,
            env,
            binding,
            own,
            label=f"work.{event_name}",
            view=view,
            renew=True,
            deadline=deadline,
        )
    except Superseded as exc:
        return [_give_way(store, session_id, env, binding, own, exc)]
    except ContinuityRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - what was read stays read; no claim is assumed
        return [
            f"{CONTINUITY}: UNAVAILABLE ({type(exc).__name__}: {_clip(exc)}); no claim on "
            f"{_place(binding)} is assumed. This session writes nothing there until State grants "
            "one; its other work goes on"
        ]
    said = "" if status == "closed" else _joined(store, session_id, env, binding, own, deadline)
    lines = [
        f"  participation recorded: {work_object(binding['lane'])} "
        f"rev {(ref or {}).get('revision')} ({status})"
    ]
    return lines + ([said] if said else [])


def _continuity(
    event: Mapping[str, Any],
    *,
    env: Mapping[str, str],
    store: Any,
    session_payload: Mapping[str, Any] | None,
    named: Mapping[str, str] | None,
    problem: str | None,
    retry: bool = False,
    deadline: float | None = None,
) -> list[str]:
    """The campaign part of one hook run: bind, hydrate into the agent's context, checkpoint.

    SessionStart and UserPromptSubmit are the two events whose plain output reaches the agent,
    so they deliver the hydration; ``retry`` is a tool call delivering one that a cold start
    could not. Every other event only checkpoints. Never raises.
    """
    session_id = str(event.get("session_id") or "")
    event_name = str(event.get("hook_event_name") or "")
    joined = False
    delivers = retry or event_name in {"SessionStart", "UserPromptSubmit"}
    held = bound(session_id, env)
    try:
        if problem:
            keep = f"; still bound to campaign {held['campaign']}" if held else ""
            return [f"{CONTINUITY}: NOT BOUND by this prompt ({problem}{keep}); {NO_STAND_IN}"]
        binding = _resolve(held, named, "the launch prompt")
        if store is None:
            raise _backend().StateUnavailable("State was not reached")
        lane = binding.get("lane") or ""
        asks_lane = bool(
            lane
            and event_name == "UserPromptSubmit"
            and not named
            and read_marker(session_id, env).get(RECEIPT_KEY)
        )
        if not delivers or asks_lane:
            if session_payload is None:
                return [f"{CONTINUITY}: checkpoint skipped (the session record was not written)"]
            if lane:
                lines = _lane_checkpoint(
                    event_name, store, session_id, env, binding, session_payload, deadline
                )
                write_marker(session_id, env, **{PROMPT_TRIED_KEY: None})
                return lines
            digest = _material(session_payload, binding)
            if read_marker(session_id, env).get(PROJECTED_KEY) == digest:
                return []
            joined = read_marker(session_id, env).get(JOINED_KEY) == _place(binding)
            view = None
            if not joined:
                view = campaign_view(store, binding)
                session_payload = _joining(store, session_id, env, binding, view, session_payload)
            status, ref = checkpoint(
                store,
                binding,
                session_payload,
                label=f"work.{event_name}",
                view=view,
                joined=joined,
            )
            said = ""
            if status != "closed" and joined:
                write_marker(session_id, env, **{PROJECTED_KEY: digest})
            elif status != "closed":
                said = _joined(store, session_id, env, binding, session_payload)
            return [
                f"{CONTINUITY}: {_place(binding)} rev {(ref or {}).get('revision')} "
                f"checkpoint {status}",
                *([said] if said else []),
            ]
        view = campaign_view(store, binding)
        write_marker(
            session_id,
            env,
            **{
                BINDING_KEY: binding,
                RECEIPT_KEY: _receipt(binding, view, event_name),
                PENDING_KEY: None,
            },
        )
        lines = render(binding, view, session_id, env)
        if session_payload is not None and lane:
            return lines + _join_lane(
                event_name, store, session_id, env, binding, session_payload, view, deadline
            )
        if session_payload is not None:
            joined = read_marker(session_id, env).get(JOINED_KEY) == _place(binding)
            try:
                own = _joining(store, session_id, env, binding, view, session_payload)
                status, ref = checkpoint(
                    store, binding, own, label=f"work.{event_name}", view=view, joined=joined
                )
            except Superseded as exc:
                write_marker(session_id, env, **{SUPERSEDED_KEY: _superseded(exc)})
                return [*lines, _superseded(exc)]
            said = ""
            if status != "closed":
                said = _joined(store, session_id, env, binding, own)
            lines.append(
                f"  participation recorded: {work_object(binding['lane'])} "
                f"rev {(ref or {}).get('revision')} ({status})"
            )
            lines += [said] if said else []
        return lines
    except Superseded as exc:
        # An idle stop does not ask again, and the next prompt says it where the agent reads.
        if binding.get("lane"):
            write_marker(session_id, env, **{PROMPT_TRIED_KEY: None})
            return [_give_way(store, session_id, env, binding, session_payload or {}, exc)]
        digest, line = _material(session_payload or {}, binding), _superseded(exc)
        write_marker(session_id, env, **{PROJECTED_KEY: digest, SUPERSEDED_KEY: line})
        return [line]
    except Unregistered as exc:
        if not named:
            return [f"{CONTINUITY}: REFUSED ({_clip(exc)}); {NO_STAND_IN}"]
        wanted = {"campaign": named["campaign"], "lane": named.get("lane") or ""}
        register = register_command(wanted["campaign"], session_id, env)
        pending = {**wanted, "tried": time.time(), "status": "unregistered"}
        write_marker(session_id, env, **{PENDING_KEY: pending})
        return [
            f"{CONTINUITY}: REFUSED ({_clip(exc)}); {NO_STAND_IN}. This session is NOT bound. "
            "If you were commissioned to run this campaign, register it, and this session is "
            f"bound when the command returns: {register}"
        ]
    except ContinuityRefused as exc:
        if named:
            write_marker(session_id, env, **{PENDING_KEY: None})
        return [f"{CONTINUITY}: REFUSED ({_clip(exc)}); {NO_STAND_IN}"]
    except Exception as exc:  # noqa: BLE001 - State unavailable or broken: said, never hidden
        again = ""
        if named:
            # Remembered as stated, not as verified; the next tool call asks State again.
            pending = {"campaign": named["campaign"], "lane": named.get("lane") or ""}
            missing = _client_missing()
            asked = {**pending, "tried": time.time(), "status": "unavailable", "no_client": missing}
            when = (
                "the next tool call after the client is installed"
                if missing
                else f"a tool call {PENDING_RETRY_SECONDS:.0f} seconds or more from now"
            )
            write_marker(session_id, env, **{PENDING_KEY: asked})
            again = (
                f". The prompt names campaign {pending['campaign']}: it is retried on "
                f"{when}, and `session_state.py bind --campaign "
                f"{pending['campaign']}"
                + (f" --lane {pending['lane']}" if pending["lane"] else "")
                + "` hydrates it on demand"
                + _client_remedy()
            )
        return [
            f"{CONTINUITY}: UNAVAILABLE ({type(exc).__name__}: {_clip(exc)}); {NO_STAND_IN}{again}"
        ]


#: Marker key: a campaign id a prompt opened with and nothing bound.
UNSTATED_KEY = "unstated"


def _pending(session_id: str, env: Mapping[str, str]) -> dict[str, Any] | None:
    """The campaign this session was told to join and State has not verified yet."""
    held = read_marker(session_id, env).get(PENDING_KEY)
    if isinstance(held, dict) and valid_campaign_id(str(held.get("campaign") or "")):
        return held
    return None


def _due(pending: Mapping[str, Any], event: Mapping[str, Any]) -> bool:
    """Whether this tool call is a reason to ask State about the pending campaign again.

    State that did not answer may answer later, so it is asked again after a wait. A container
    that had no client and has one now was never asked, so it does not wait. State that holds
    no such campaign changes its answer when one is registered, so only that command is worth
    a call.
    """
    if pending.get("status") == "unregistered":
        tool_input = event.get("tool_input")
        command = str(tool_input.get("command") or "") if isinstance(tool_input, Mapping) else ""
        return "cto_campaign.py" in command and str(pending["campaign"]) in command
    if pending.get("no_client") and not _client_missing():
        return True
    return time.time() - float(pending.get("tried") or 0) >= PENDING_RETRY_SECONDS


def handle(
    event: Mapping[str, Any],
    *,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
    budget: float | None = None,
) -> str | None:
    """Keep the session's State record for one hook event. The one line to print, or ``None``.

    ``None`` (print nothing) when the switch is off, a PostToolUse made no push, or a prompt
    comes from a session whose record State already holds with an objective. Never raises.
    """
    source = os.environ if env is None else env
    if not switch_on(source):
        return None
    if not isinstance(event, Mapping) or not event.get("session_id"):
        return "L9 session state: skipped (no session_id in the hook payload)"
    started = time.monotonic()
    push = None
    retry = False
    event_name = str(event.get("hook_event_name") or "")
    cold = event_name == "SessionStart" and _cloud(source)
    session_id = str(event["session_id"])
    named, problem = _named_binding(event, source)
    if event_name == "UserPromptSubmit" and not (named or problem):
        # A stated campaign is asked for on every prompt until State settles it.
        waiting_for = _pending(session_id, source)
        named = waiting_for and {k: str(waiting_for.get(k) or "") for k in ("campaign", "lane")}
    unstated = ""
    if event_name == "UserPromptSubmit" and not (named or problem or bound(session_id, source)):
        unstated = bare_commission(str(event.get("prompt") or ""))
        if unstated:
            write_marker(session_id, source, **{UNSTATED_KEY: unstated})
    campaign_work = bool(named or problem or read_marker(session_id, source).get(BINDING_KEY))
    default_budget = budget is None
    if budget is None:
        budget = COLD_START_BUDGET_SECONDS if cold else BUDGET_SECONDS
        if campaign_work and not cold and event_name != "PostToolUse":
            # Joining a lane also claims it and takes its open work over: up to six calls more.
            joins = event_name == "SessionStart" or event_name == "UserPromptSubmit" and named
            joins = joins and bool((named or bound(session_id, source) or {}).get("lane"))
            budget = CONTINUE_BUDGET_SECONDS if joins else HYDRATION_BUDGET_SECONDS
    if event_name == "UserPromptSubmit":
        marker = read_marker(session_id, source)
        waiting = bool(marker.get(BINDING_KEY)) and not marker.get(RECEIPT_KEY)
        asks = False
        if not campaign_work:
            typed = typed_text(str(event.get("prompt") or ""))
            if typed.strip():
                turn = int(marker.get(TURN_KEY) or 0)
                write_marker(session_id, source, **{TURN_KEY: turn + 1})
                asks = turn == 0 and session_continuation.asks_to_continue(typed)
            event = {**event, "prompt": typed, _ASKS_TO_CONTINUE: asks}
            if asks and default_budget:
                budget = CONTINUE_BUDGET_SECONDS
        known = marker.get("committed") and marker.get("objective")
        lane_asks = _prompt_asks(session_id, source)
        others = named or waiting or asks or unstated or marker.get(UNRECOVERED_KEY)
        # A prompt that states no usable binding costs no State call; it is still said.
        told = ""
        if known and problem and not others:
            told = _continuity(
                event, env=source, store=None, session_payload=None, named=None, problem=problem
            )[0]
        if known and lane_asks and not others:
            binding = bound(session_id, source) or {}
            claim = _at_place(session_id, source, CLAIM_KEY, _place(binding))
            if claim and _remaining(claim.get("expires_at")):
                # Only the renewal is due: as after a Bash call, with its limit and its pause.
                renewal = _renew_on_tool_call(session_id, source, port_factory)
                return "\n".join(line for line in (renewal, told) if line) or None
            write_marker(session_id, source, **{PROMPT_TRIED_KEY: time.time()})
        if known and not (others or lane_asks):
            if told:
                return told
            return str(marker[SUPERSEDED_KEY]) if marker.get(SUPERSEDED_KEY) else None
    if event_name == "PostToolUse":
        note_work_dir(event, source)
        try:
            push = observe_push(event)
            if push is None:
                note_publishing(event, source)
        except Exception:  # noqa: BLE001 - observing a push never fails the tool call
            push = None
        if push is None:
            pending = _pending(session_id, source)
            if pending is None or not _due(pending, event):
                try:
                    return _renew_on_tool_call(session_id, source, port_factory)
                except Exception:  # noqa: BLE001 - a renewal never fails the tool call
                    return None
            named = {"campaign": str(pending["campaign"]), "lane": str(pending.get("lane") or "")}
            retry, campaign_work, budget = True, True, max(budget, HYDRATION_BUDGET_SECONDS)
    elif event_name in {"Stop", "SessionEnd"}:
        try:
            push = observe_published(session_id, source)
        except Exception:  # noqa: BLE001 - as above
            push = None
    remaining = max(0.1, budget - (time.monotonic() - started))
    unmarked = not read_marker(session_id, source).get("committed")
    result: list[str] = []
    finished = threading.Event()

    def run() -> None:
        held: dict[str, Any] = {}
        remedy = ""
        try:
            result.append(
                _sync(
                    event,
                    env=source,
                    port_factory=port_factory,
                    push=push,
                    # Leave room after the client lands to open the port, read and write.
                    wait_until=started + budget - BUDGET_SECONDS if cold else 0.0,
                    held=held,
                )
            )
        except Exception as exc:  # noqa: BLE001 - State unavailable, refused or broken: one line
            text = " ".join(str(exc).split())[:300]
            remedy = _client_remedy() if "client not installed" in text else ""
            result.append(f"L9 session state: skipped ({type(exc).__name__}: {text}){remedy}")
        in_campaign = campaign_work
        lost = (
            unmarked and held.get("existed") or read_marker(session_id, source).get(UNRECOVERED_KEY)
        )
        if lost and held.get("store") and not bound(session_id, source):
            # A new container, not a new session: State remembers what it was bound to, which
            # a launch prompt read back from the transcript does not know.
            try:
                recovered = recover_binding(held["store"], session_id, source)
                in_campaign = bool(in_campaign or recovered)
            except Exception as exc:  # noqa: BLE001 - said, and asked again on the next prompt
                write_marker(session_id, source, **{UNRECOVERED_KEY: True})
                result.append(
                    f"{CONTINUITY}: UNAVAILABLE (whether this session is bound to a campaign "
                    f"could not be read: {type(exc).__name__}); asked again on the next prompt"
                )
        wanted = named
        if event_name == "SessionStart" and bound(session_id, source):
            wanted = None
        if in_campaign:
            lines = _continuity(
                event,
                env=source,
                store=held.get("store"),
                session_payload=held.get("payload"),
                named=wanted,
                problem=problem,
                retry=retry,
                deadline=started + budget,
            )
            # The skipped line may name the remedy already; one hook output says it once.
            result.extend(line.replace(remedy, "") if remedy else line for line in lines)
        elif held.get("payload"):
            try:
                notice = _ordinary_notice(event, source, held["store"], held["payload"])
            except Exception:  # noqa: BLE001 - the record is written; what follows is a help
                notice = ""
            if notice:
                result.append(notice)
        if unstated and not in_campaign:
            result.append(
                f"{CONTINUITY}: NOT BOUND: this prompt opens with {unstated} and has no "
                "`Campaign:` line, so nothing was assumed and nothing is kept in campaign State. "
                "If you are commissioned to run or join that campaign, bind now: "
                f"{bind_command(unstated)} (add --lane when you own one). "
                "If State does not hold it yet, register it first: "
                f"{register_command(unstated, session_id, source)}"
            )
        finished.set()

    worker = threading.Thread(target=run, name="l9-session-state", daemon=True)
    worker.start()
    worker.join(remaining)
    if not finished.is_set():
        late = f"State did not answer within {budget:g}s"
        if not campaign_work:
            # The record may be written already and only the look at earlier work be late.
            return result[0] if result else f"L9 session state: skipped ({late})"
        # What State already answered is delivered; what it did not is named, never implied.
        return "\n".join(
            [
                *result,
                f"{CONTINUITY}: DEGRADED ({late}; campaign State was not fully read or written)",
            ]
        )
    return "\n".join(result)


# --------------------------------------------------------------------------- notes

SESSION_ID_ENV = "CLAUDE_CODE_SESSION_ID"
#: The schema's bounds for ``decisions`` and ``unfinished_work``, and for each line.
MAX_NOTES = 50
NOTE_CHARS = 500
AUTHORIZES = (
    "nothing: an agent recorded these lines; a decision quotes the operator and names its "
    "source, and is not proof of the operator's authority"
)
#: ``--next`` with this word says that nothing is left to do.
NOTHING_LEFT = "none"
_SOURCED = re.compile(r"\(source: \S.*\)$")


class NoteRefused(RuntimeError):
    """The command could not do what was asked; State was not changed by it."""


def _line(text: str, flag: str) -> str:
    """``text`` as one bounded line. The refusals never repeat the text."""
    line = " ".join(text.split())
    if not line:
        raise NoteRefused(f"{flag} is empty")
    if len(line) > NOTE_CHARS:
        raise NoteRefused(f"{flag} is {len(line)} characters; the limit is {NOTE_CHARS}")
    return line


def _recordable(text: str, flag: str) -> str:
    """:func:`_line`, refused when it carries a credential shape (``ci_triage.redact``)."""
    line = _line(text, flag)
    _backend()  # puts ops/autonomy on sys.path
    from ci_triage import redact  # noqa: PLC0415

    if redact(line) != line:
        raise NoteRefused(f"{flag} looks like it contains a credential; reword it")
    return line


def _append(entries: list[Any], new: Sequence[str]) -> tuple[list[Any], list[Any]]:
    """``entries`` with each new line once, and the oldest lines that no longer fit."""
    out = list(entries)
    out.extend(line for line in dict.fromkeys(new) if line not in entries)
    cut = max(0, len(out) - MAX_NOTES)
    return out[cut:], out[:cut]


def _store_for(
    session_id: str, env: Mapping[str, str], port_factory: Callable[[str], Any] | None
) -> Any:
    if not switch_on(env):
        raise NoteRefused(f"{SWITCH_ENV} is off, so State is not contacted")
    if not session_id:
        raise NoteRefused(f"no session: pass --session or set {SESSION_ID_ENV}")
    backend = _backend()
    tenant = str(env.get(backend.TENANT_ENV) or backend.DEFAULT_TENANT).strip()
    return backend.CtoStateStore((port_factory or backend.open_live_port)(tenant or "quantum-l9"))


def _add(entries: Sequence[Any], new: Sequence[str]) -> tuple[list[Any], list[Any]]:
    """:func:`_append`; the first stated entry of a field replaces the derived ones."""
    return _append(session_continuation.stated(entries) if new else list(entries), new)


def _existing(store: Any, session_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(State's read, its payload). A record that is not there is refused, never created."""
    current = store.read(scope(session_id), OBJECT_ID)
    payload = (current or {}).get("payload")
    if not isinstance(payload, dict):
        raise NoteRefused(
            f"State holds no record {scope(session_id)}/{OBJECT_ID}; the session hooks create it"
        )
    return current, payload


def note(
    session_id: str,
    *,
    decisions: Sequence[str] = (),
    unfinished: Sequence[str] = (),
    done: Sequence[str] = (),
    next_action: str | None = None,
    blockers: Sequence[str] = (),
    holds: Sequence[str] = (),
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> list[str]:
    """Record continuation content in an existing session record; the lines to print.

    Only ``CONTINUATION_KEYS``, ``blockers``, ``holds`` and the time change, on the payload State
    holds now, so a hook's concurrent write is kept: a conflict is re-read and re-applied once.
    ``done`` removes an entry from whichever list has it; next action ``none`` says nothing is
    left. Raises on every failure.
    """
    source = os.environ if env is None else env
    new_decisions = [_recordable(text, "--decision") for text in decisions]
    for line in new_decisions:
        if not _SOURCED.search(line):
            raise NoteRefused(
                "--decision must quote the operator and end with where they said it: (source: ...)"
            )
    new_unfinished = [_recordable(text, "--unfinished") for text in unfinished]
    finished = [_line(text, "--done") for text in done]
    additions = {
        "unfinished_work": new_unfinished,
        "blockers": [_recordable(text, "--blocker") for text in blockers],
        "holds": [_recordable(text, "--hold") for text in holds],
    }
    upcoming = None if next_action is None else _recordable(next_action, "--next")
    if not (new_decisions or any(additions.values()) or finished or upcoming):
        raise NoteRefused(
            "nothing to record: give --decision, --unfinished, --done, --blocker, --hold or --next"
        )
    store = _store_for(session_id, source, port_factory)
    where = f"{scope(session_id)}/{OBJECT_ID}"
    binding = bound(session_id, source)
    if binding:
        # The note edits the campaign's progression, so that is read, and taken over, first.
        try:
            view = campaign_view(store, binding)
            _joining(store, session_id, source, binding, view, _existing(store, session_id)[1])
        except Exception as exc:  # noqa: BLE001 - unread progression is never overwritten
            raise NoteRefused(
                f"campaign {binding['campaign']} could not be read, so nothing was noted "
                f"({type(exc).__name__}: {_clip(exc)})"
            ) from exc
    for _attempt in range(2):
        current, held = _existing(store, session_id)
        payload = dict(held)
        dropped: list[str] = []
        open_entries = [entry for key in additions for entry in held.get(key) or []]
        if any(line not in open_entries for line in finished):
            raise NoteRefused("--done names no unfinished entry exactly; run show to copy it")
        for key, new in additions.items():
            entries = list(held.get(key) or [])
            if not new and not any(line in entries for line in finished):
                continue
            entries = [entry for entry in entries if entry not in finished]
            payload[key], cut = _add(entries, new)
            dropped += [f"dropped oldest {key}: {entry}" for entry in cut]
        if new_decisions:
            payload["decisions"], cut = _add(held.get("decisions") or [], new_decisions)
            dropped += [f"dropped oldest decisions: {entry}" for entry in cut]
        if upcoming:
            payload["next_action"] = "" if upcoming.lower() == NOTHING_LEFT else upcoming
        if str(payload.get("end_reason") or "").startswith(ADOPTED_PREFIX):
            dropped.append(f"taken back: this session's work was {payload['end_reason']}")
            payload.update(ended_at=None, end_reason=None)
        if payload != held:  # a repeated note stays "already says this"
            payload["updated_at"] = _now()
        outcome = store.put(
            scope(session_id), OBJECT_ID, KIND, payload, label="session.note", current=current
        )
        if outcome.status in {"committed", "unchanged"}:
            revision = (outcome.state_ref or {}).get("revision")
            verb = "noted" if outcome.status == "committed" else "already says this"
            if upcoming:
                turn = read_marker(session_id, source).get(TURN_KEY, 0)
                left = bool(payload["next_action"])
                write_marker(session_id, source, **{FINISHED_KEY: None if left else turn})
            lines = [f"L9 session state: {where} rev {revision} {verb}", *dropped]
            if binding:
                lines.append(_checkpoint_line(store, session_id, source, binding, payload, verb))
            return lines
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            raise NoteRefused(f"State answered {outcome.status}: {codes}")
    raise NoteRefused(f"{where} changed twice while writing; run the command again")


def _checkpoint_line(
    store: Any,
    session_id: str,
    env: Mapping[str, str],
    binding: Mapping[str, str],
    payload: Mapping[str, Any],
    verb: str,
) -> str:
    """Checkpoint a command's session record to its campaign; fails loudly, like the command."""
    target = _place(binding)
    joined = read_marker(session_id, env).get(JOINED_KEY) == target
    try:
        if binding.get("lane"):
            status, ref, payload, _from = _advance(
                store, session_id, env, binding, payload, label="work.note"
            )
        else:
            status, ref = checkpoint(store, binding, payload, label="work.note", joined=joined)
    except Exception as exc:  # noqa: BLE001 - any failure fails the command, by name
        if isinstance(exc, Superseded) and binding.get("lane"):
            _give_way(store, session_id, env, binding, payload, exc)
        elif isinstance(exc, Superseded):
            write_marker(session_id, env, **{SUPERSEDED_KEY: _superseded(exc)})
        raise NoteRefused(
            f"the session record was {verb}, but the campaign checkpoint {target} was NOT "
            f"persisted ({type(exc).__name__}: {_clip(exc)})"
        ) from exc
    if status == "closed":
        return f"{CONTINUITY}: {target} not checkpointed (the campaign is closed)"
    said = _joined(store, session_id, env, binding, payload)
    return f"{CONTINUITY}: {target} rev {(ref or {}).get('revision')} checkpoint {status}" + (
        f"\n{said}" if said else ""
    )


def bind(
    session_id: str,
    campaign: str | None = None,
    *,
    lane: str = "",
    rebind: bool = False,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> list[str]:
    """Bind this session to an explicitly named campaign State holds, or re-read the one it is
    bound to (``campaign`` None); the hydration lines to print. Raises on every failure.

    The way in for a session nobody launched into a campaign: it names the campaign it
    continues. A campaign State does not hold is refused, never created here.
    """
    source = os.environ if env is None else env
    held = bound(session_id, source)
    store = _store_for(session_id, source, port_factory)
    if campaign is None:
        binding = _resolve(held, None, "")
    else:
        if not valid_campaign_id(campaign):
            raise ContinuityRefused("--campaign is not a campaign id")
        named = {"campaign": campaign, "lane": _line(lane, "--lane")[:150] if lane else ""}
        if held and held["campaign"] != campaign and rebind:
            held = None
        binding = _resolve(held, named, "the bind command")
    _current, payload = _existing(store, session_id)
    view = campaign_view(store, binding)
    settled: dict[str, Any] = {PENDING_KEY: None, UNSTATED_KEY: None, UNRECOVERED_KEY: None}
    if campaign is not None:
        # An explicit bind asks for the lane again, and takes back the record of a campaign with
        # no lane from a later participant; hydrate does neither.
        settled |= {JOINED_KEY: None, SUPERSEDED_KEY: None, HELD_KEY: None}
    receipt = _receipt(binding, view, "command")
    write_marker(session_id, source, **{BINDING_KEY: binding, RECEIPT_KEY: receipt, **settled})
    lines = render(binding, view, session_id, source)
    if binding["lane"]:
        # Another session may have the lane: this one is bound all the same, and told.
        try:
            own = payload
            _status, _at, own, _from = _advance(
                store,
                session_id,
                source,
                binding,
                own,
                label="work.bind",
                view=view,
                explicit=campaign is not None,
            )
            payload = own
        except Superseded as exc:
            return [*lines, _give_way(store, session_id, source, binding, payload, exc)]
    else:
        _let_go(store, session_id, source)
        payload = _joining(store, session_id, source, binding, view, payload)
    lines.append("  " + _checkpoint_line(store, session_id, source, binding, payload, "read"))
    if campaign is not None:
        lines.append(f"  lessons and rulings for this work: {MEMORY_COMMAND} {session_id})")
    return lines


MEMORY_COMMAND = (
    '(cd "$HOME/.cursor-governance" && .venv/bin/python -m ops.memory.state_task --session'
)


def readiness(
    session_id: str,
    *,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Whether this session may be taken to run its campaign, asked of State now. Reads only.

    ``READY``: bound, hydrated, and the lane's work record is this session's. ``CLOSED``,
    ``PENDING`` (State did not verify the stated campaign yet), ``UNREGISTERED``, ``UNSTATED``
    (a prompt opened with a campaign id and nothing bound it), ``SUPERSEDED``,
    ``NOT_CHECKPOINTED``, ``UNAVAILABLE``: not ready, with the reason and what resolves it.
    ``NOT_A_CAMPAIGN``: nothing ever named one, and nothing is expected. It grants nothing and
    no publication gate reads it.
    """
    source = os.environ if env is None else env
    marker = read_marker(session_id, source)
    binding = bound(session_id, source)
    verdict: dict[str, Any] = {
        "session": session_id,
        "campaign": (binding or {}).get("campaign"),
        "lane": (binding or {}).get("lane"),
        "grants_permission": False,
    }

    def answer(state: str, why: str = "", remedy: str = "") -> dict[str, Any]:
        ready = state in READY_STATES
        return {**verdict, "state": state, "ready": ready, "reason": why, "remedy": remedy}

    if binding is None:
        pending = _pending(session_id, source)
        if pending:
            verdict |= {"campaign": pending["campaign"], "lane": pending.get("lane") or ""}
            again = bind_command(pending["campaign"], str(pending.get("lane") or ""))
            if pending.get("status") == "unregistered":
                register = register_command(pending["campaign"], session_id, source)
                return answer("UNREGISTERED", "State holds no such campaign", register)
            return answer("PENDING", "State has not verified the stated campaign", again)
        if marker.get(UNRECOVERED_KEY):
            why = "State was not asked yet whether this session is bound to a campaign"
            return answer("PENDING", why, "run the next prompt, or bind explicitly")
        unstated = str(marker.get(UNSTATED_KEY) or "")
        if unstated:
            why = f"a prompt opened with {unstated} and nothing bound it"
            return answer("UNSTATED", why, bind_command(unstated))
        return answer("NOT_A_CAMPAIGN")
    again = bind_command(binding["campaign"], binding["lane"])
    try:
        view = campaign_view(_store_for(session_id, source, port_factory), binding)
    except ContinuityRefused as exc:
        return answer("REFUSED", _clip(exc), again)
    except Exception as exc:  # noqa: BLE001 - not readable is not ready, by name
        return answer("UNAVAILABLE", f"{type(exc).__name__}: {_clip(exc)}", _client_remedy())
    work = (view["work"] or {}).get("payload") or {}
    verdict["state_refs"] = _receipt(binding, view, "ready")["refs"]
    verdict["checkpointed_at"] = work.get("updated_at") if work else None
    verdict["memory"] = _memory_status(session_id, binding)
    if _closed(view):
        return answer("CLOSED", "the campaign is closed and takes no checkpoint")
    if binding["lane"]:
        verdict["claimed_until"] = _at_place(session_id, source, CLAIM_KEY, _place(binding)).get(
            "expires_at"
        )
        if _at_place(session_id, source, HELD_KEY, _place(binding)):
            why = str(marker.get(SUPERSEDED_KEY) or "another session holds this lane")
            return answer("SUPERSEDED", why, "wait for that session's end, handoff or lapse")
    if work.get("session") != session_id:
        if marker.get(JOINED_KEY) != _place(binding) or not work:
            why = "nothing of this session is in the work record"
            return answer("NOT_CHECKPOINTED", why, again)
        why = f"session {_clip(work.get('session'), 80)} carries this lane on"
        return answer("SUPERSEDED", why, again)
    if verdict["memory"] != "retrieved":
        return answer("READY", "Memory was not retrieved yet", f"{MEMORY_COMMAND} {session_id})")
    return answer("READY")


READY_STATES = frozenset({"READY", "NOT_A_CAMPAIGN"})


def _memory_status(session_id: str, binding: Mapping[str, str]) -> str:
    """``retrieved``, or why the State-informed Memory retrieval is not there."""
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    try:
        from ops.memory.state_task import read_receipt as memory_receipt  # noqa: PLC0415

        receipt = memory_receipt(session_id)
    except Exception as exc:  # noqa: BLE001 - reported as unknown, never as retrieved
        return f"unknown ({type(exc).__name__})"
    held = receipt.get("binding")
    same = isinstance(held, Mapping) and all(
        str(held.get(key) or "") == str(binding.get(key) or "") for key in ("campaign", "lane")
    )
    if same and receipt.get("hydrate_receipt_ids"):
        return "retrieved"
    return str(receipt.get("status") or "not retrieved") if same else "not retrieved"


def show(
    session_id: str,
    *,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """The session's record as State holds it now, with what it authorizes. Reads only."""
    store = _store_for(session_id, os.environ if env is None else env, port_factory)
    current, payload = _existing(store, session_id)
    revision = (current.get("state_ref") or {}).get("revision")
    marker = read_marker(session_id, os.environ if env is None else env)
    return {
        "scope": scope(session_id),
        "revision": revision,
        "authorizes": AUTHORIZES,
        "record": payload,
        # The campaign this session participates in, and the State revisions it last hydrated.
        "campaign": bound(session_id, os.environ if env is None else env),
        "hydration": marker.get(RECEIPT_KEY) if isinstance(marker.get(RECEIPT_KEY), dict) else None,
    }


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> int:
    source = os.environ if env is None else env
    parser = argparse.ArgumentParser(
        description="Record or read what a successor needs from this session's l9-state record."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    noting = commands.add_parser(
        "note",
        help="record decisions, unfinished work and the next step in the existing record",
        description=f"Each entry is one line of at most {NOTE_CHARS} characters; a list keeps its "
        f"newest {MAX_NOTES}. Authorizes {AUTHORIZES}.",
    )
    noting.add_argument(
        "--decision",
        action="append",
        default=[],
        metavar="TEXT",
        help="what the operator decided, in their words, ending with (source: where they said it). "
        "A record of the words only: it authorizes nothing, and no gate reads it",
    )
    noting.add_argument(
        "--unfinished", action="append", default=[], metavar="TEXT", help="work not finished"
    )
    noting.add_argument(
        "--done",
        action="append",
        default=[],
        metavar="TEXT",
        help="remove this exact unfinished entry, blocker or hold",
    )
    noting.add_argument(
        "--next",
        metavar="TEXT",
        help="the next step (replaces the last one); 'none' when nothing is left",
    )
    noting.add_argument(
        "--blocker", action="append", default=[], metavar="TEXT", help="what blocks, and its owner"
    )
    noting.add_argument(
        "--hold", action="append", default=[], metavar="TEXT", help="what is on hold, and why"
    )
    showing = commands.add_parser("show", help="print the record as JSON; changes nothing")
    binding = commands.add_parser(
        "bind",
        help="bind this session to a campaign State holds and print that campaign's State",
        description="For a session that continues a campaign nobody launched it into. The "
        f"campaign must exist in State; {REGISTER_HINT}. Grants no permission.",
    )
    binding.add_argument("--campaign", required=True, metavar="ID")
    binding.add_argument("--lane", default="", metavar="ID", help="the lane or work item")
    binding.add_argument(
        "--rebind", action="store_true", help="leave the campaign this session is bound to"
    )
    handing = commands.add_parser(
        "handoff",
        help="hand this session's lane to another session: names it in the lane's work record and "
        "releases the claim. Note what is left to do first",
    )
    handing.add_argument(
        "--to", required=True, metavar="SESSION", help="the id of the session that goes on"
    )
    hydrating = commands.add_parser(
        "hydrate", help="print the current State of the campaign this session is bound to"
    )
    readying = commands.add_parser(
        "ready",
        help="JSON verdict: is this session bound, hydrated and checkpointed; exit 0 when it is "
        "or when it is in no campaign, 1 otherwise. Changes nothing, grants nothing",
    )
    for command in (noting, showing, binding, handing, hydrating, readying):
        command.add_argument(
            "--session",
            default=str(source.get(SESSION_ID_ENV) or ""),
            metavar="ID",
            help=f"session id (default: {SESSION_ID_ENV})",
        )
    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            record = show(args.session, env=source, port_factory=port_factory)
            print(json.dumps(record, indent=2, sort_keys=True))
        elif args.command == "ready":
            if not args.session:
                raise NoteRefused(f"no session: pass --session or set {SESSION_ID_ENV}")
            verdict = readiness(args.session, env=source, port_factory=port_factory)
            print(json.dumps(verdict, indent=2, sort_keys=True))
            return 0 if verdict["ready"] else 1
        elif args.command == "handoff":
            lines = handoff(args.session, args.to, env=source, port_factory=port_factory)
            print("\n".join(lines))
        elif args.command in {"bind", "hydrate"}:
            lines = bind(
                args.session,
                getattr(args, "campaign", None),
                lane=getattr(args, "lane", ""),
                rebind=getattr(args, "rebind", False),
                env=source,
                port_factory=port_factory,
            )
            print("\n".join(lines))
        else:
            lines = note(
                args.session,
                decisions=args.decision,
                unfinished=args.unfinished,
                done=args.done,
                next_action=args.next,
                blockers=args.blocker,
                holds=args.hold,
                env=source,
                port_factory=port_factory,
            )
            print("\n".join(lines))
            if args.done:
                print(session_continuation.LESSON_REMINDER)
    except Exception as exc:  # noqa: BLE001 - every failure is one line and a non-zero exit
        text = " ".join(str(exc).split())[:700]
        print(
            f"L9 session state: {args.command} failed ({type(exc).__name__}: {text})",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
