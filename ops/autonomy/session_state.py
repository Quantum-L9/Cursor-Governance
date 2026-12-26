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
records itself, in the three ``CONTINUATION_KEYS`` and nowhere else::

    PY="$HOME/.cursor-governance/.venv/bin/python"   # the interpreter that has the State client
    "$PY" ops/autonomy/session_state.py note \\
        --decision '"merged" - .github#461, release admitted (source: operator chat, 2026-12-25)' \\
        --unfinished 'reconcile the admitted release downstream' --next 'open the consumer PR'
    "$PY" ops/autonomy/session_state.py note --done 'reconcile the admitted release downstream'
    "$PY" ops/autonomy/session_state.py show [--session <id>]

``--session`` defaults to ``CLAUDE_CODE_SESSION_ID``, the id the hooks file the record under.
A decision line quotes the operator and gives its source. It is what an agent wrote down, not
proof of the operator's authority: it authorizes nothing, and no merge, admission or
publication gate reads it. Unlike the hooks, ``note`` and ``show`` fail loudly: one line on
stderr and exit 1, with nothing written unless State committed it.

Transport, revisions, digests and operation identity are ``cto_state_backend``'s
(``CtoStateStore.read`` / ``put`` over ``GateStatePort``); this module adds a record kind, not
a second State client.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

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
                objective = objective_of(text)
                if objective:
                    return objective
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
#: Filled by :func:`note`.
CONTINUATION_KEYS = ("next_action", "unfinished_work", "decisions")


def _close(event: Mapping[str, Any], prev: Mapping[str, Any], now: str) -> dict[str, Any]:
    """``ended_at`` and ``end_reason`` (CC-43): set at SessionEnd, cleared when adopted again.

    SessionStart reopens the session (both null). SessionEnd closes it with the hook's
    ``reason``. Every other event carries the previous close forward unchanged.
    """
    name = str(event.get("hook_event_name") or "")
    if name == "SessionEnd":
        reason = " ".join(str(event.get("reason") or "other").split())[:200] or "other"
        return {"ended_at": now, "end_reason": reason}
    if name == "SessionStart":
        return {"ended_at": None, "end_reason": None}
    return {"ended_at": prev.get("ended_at"), "end_reason": prev.get("end_reason")}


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
) -> str:
    backend = _backend()
    session_id = str(event.get("session_id") or "")
    tenant = str(env.get(backend.TENANT_ENV) or backend.DEFAULT_TENANT).strip()
    port = _open_port(port_factory or backend.GateStatePort, tenant or "quantum-l9", wait_until)
    store = backend.CtoStateStore(port)
    where = f"{scope(session_id)}/{OBJECT_ID}"
    event_name = str(event.get("hook_event_name") or "")
    for _attempt in range(2):
        current = store.read(scope(session_id), OBJECT_ID)
        previous = (current or {}).get("payload") if current else None
        if push is not None and any(
            _same_push(p, push) for p in (previous or {}).get("pushes") or [] if isinstance(p, dict)
        ):
            return f"L9 session state: {where} push {push['head_sha'][:12]} already recorded"
        payload = build_record(event, previous, env=env, push=push)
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
            return f"L9 session state: {where} rev {revision} {verb}"
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            return f"L9 session state: skipped ({where} {outcome.status}: {codes})"
    return f"L9 session state: skipped ({where} conflict twice; next hook re-reads)"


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
    event_name = str(event.get("hook_event_name") or "")
    cold = event_name == "SessionStart" and _cloud(source)
    if budget is None:
        budget = COLD_START_BUDGET_SECONDS if cold else BUDGET_SECONDS
    if event_name == "UserPromptSubmit":
        marker = read_marker(str(event["session_id"]), source)
        if marker.get("committed") and marker.get("objective"):
            return None
    if event_name == "PostToolUse":
        note_work_dir(event, source)
        try:
            push = observe_push(event)
        except Exception:  # noqa: BLE001 - observing a push never fails the tool call
            push = None
        if push is None:
            return None
    remaining = max(0.1, budget - (time.monotonic() - started))
    result: list[str] = []

    def run() -> None:
        try:
            result.append(
                _sync(
                    event,
                    env=source,
                    port_factory=port_factory,
                    push=push,
                    # Leave room after the client lands to open the port, read and write.
                    wait_until=started + budget - BUDGET_SECONDS if cold else 0.0,
                )
            )
        except Exception as exc:  # noqa: BLE001 - State unavailable, refused or broken: one line
            text = " ".join(str(exc).split())[:300]
            result.append(f"L9 session state: skipped ({type(exc).__name__}: {text})")

    worker = threading.Thread(target=run, name="l9-session-state", daemon=True)
    worker.start()
    worker.join(remaining)
    if worker.is_alive() or not result:
        return f"L9 session state: skipped (State did not answer within {budget:g}s)"
    return result[0]


# --------------------------------------------------------------------------- notes

SESSION_ID_ENV = "CLAUDE_CODE_SESSION_ID"
#: The schema's bounds for ``decisions`` and ``unfinished_work``, and for each line.
MAX_NOTES = 50
NOTE_CHARS = 500
AUTHORIZES = (
    "nothing: an agent recorded these lines; a decision quotes the operator and names its "
    "source, and is not proof of the operator's authority"
)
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
    return backend.CtoStateStore((port_factory or backend.GateStatePort)(tenant or "quantum-l9"))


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
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> list[str]:
    """Record continuation content in an existing session record; the lines to print.

    Only ``CONTINUATION_KEYS`` change, on the payload State holds now, so a hook's concurrent
    write is kept: a conflict is re-read and re-applied once. Raises on every failure.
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
    upcoming = None if next_action is None else _recordable(next_action, "--next")
    if not (new_decisions or new_unfinished or finished or upcoming):
        raise NoteRefused("nothing to record: give --decision, --unfinished, --done or --next")
    store = _store_for(session_id, source, port_factory)
    where = f"{scope(session_id)}/{OBJECT_ID}"
    for _attempt in range(2):
        current, held = _existing(store, session_id)
        payload = dict(held)
        dropped: list[str] = []
        if finished or new_unfinished:
            entries = list(held.get("unfinished_work") or [])
            if any(line not in entries for line in finished):
                raise NoteRefused("--done names no unfinished entry exactly; run show to copy it")
            entries = [entry for entry in entries if entry not in finished]
            payload["unfinished_work"], cut = _append(entries, new_unfinished)
            dropped += [f"dropped oldest unfinished_work: {entry}" for entry in cut]
        if new_decisions:
            payload["decisions"], cut = _append(list(held.get("decisions") or []), new_decisions)
            dropped += [f"dropped oldest decisions: {entry}" for entry in cut]
        if upcoming:
            payload["next_action"] = upcoming
        outcome = store.put(
            scope(session_id), OBJECT_ID, KIND, payload, label="session.note", current=current
        )
        if outcome.status in {"committed", "unchanged"}:
            revision = (outcome.state_ref or {}).get("revision")
            verb = "noted" if outcome.status == "committed" else "already says this"
            return [f"L9 session state: {where} rev {revision} {verb}", *dropped]
        if outcome.status != "conflict":
            codes = ",".join(outcome.reason_codes) or outcome.status
            raise NoteRefused(f"State answered {outcome.status}: {codes}")
    raise NoteRefused(f"{where} changed twice while writing; run the command again")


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
    return {
        "scope": scope(session_id),
        "revision": revision,
        "authorizes": AUTHORIZES,
        "record": payload,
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
        help="remove this exact unfinished entry",
    )
    noting.add_argument("--next", metavar="TEXT", help="the next step (replaces the last one)")
    showing = commands.add_parser("show", help="print the record as JSON; changes nothing")
    for command in (noting, showing):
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
        else:
            lines = note(
                args.session,
                decisions=args.decision,
                unfinished=args.unfinished,
                done=args.done,
                next_action=args.next,
                env=source,
                port_factory=port_factory,
            )
            print("\n".join(lines))
    except Exception as exc:  # noqa: BLE001 - every failure is one line and a non-zero exit
        text = " ".join(str(exc).split())[:300]
        print(
            f"L9 session state: {args.command} failed ({type(exc).__name__}: {text})",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
