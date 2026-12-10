#!/usr/bin/env python3
"""Thin Claude Stop hook wrapper → ops/autonomy/session_debt.py (§2.1).

NOT registered on Stop (rules/42-no-abandoned-work.mdc: session_debt.py is
invoked on demand; ``test_hook_exec_failclosed.py`` asserts the absence). If it
is ever registered, it must be ``--class gate`` (``l9_hook_exec.sh``
``l9_required_class``): exit 2 blocks the turn and returns stderr to the model.

A Program Execution worker never publishes: the controller publishes its
commits (PROGRAM_EXECUTION_MAKE_PR_FINISH_V1). Its window always ends holding
unpushed work, so the gate defers there -- but only to a worker it can verify
from evidence the controller issued, never from an environment flag
(``L9_PE_WORKER=1`` and its kin change nothing here). See ``verified_pec_worker``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

GATE = Path.home() / ".cursor-governance" / "ops" / "autonomy" / "session_debt.py"

#: The checkout this wrapper ships in, and Program Execution's verifiers inside
#: it. Both are fixed by this file's location, never by the environment.
_OWN_ROOT = Path(__file__).resolve().parents[5]
_PE_AUTHORITY = _OWN_ROOT / "environment" / "program-execution" / "integrations"
_PE_AUTHORITY = _PE_AUTHORITY / "autonomy-control-plane"


def _load(path: Path, name: str):  # noqa: ANN202 - dynamic module
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verified_pec_worker(roots: list[str], environ: dict[str, str] | None = None) -> str | None:
    """Why this session is a live Program Execution worker, or None when it is not.

    Verified from controller-issued state, the same chain the worker's own
    effect hook enforces (``worker_effect_hook.py``):

    1. the window names the complete authority lookup key the provider exports;
    2. that key resolves to the persisted grant receipt, whose sidecar still
       carries its own digest and records every claimed field;
    3. the grant names this wrapper's own checkout as its repository root;
    4. ``ProgramAuthorityVerifier`` re-reads ``state.sqlite``: the task is live
       and holds an active, unexpired lease whose base, contract, branch and
       worktree match the grant;
    5. every root this session owns lies inside that leased worktree;
    6. this hook descends from the worker process the controller started for
       that attempt: a strict ancestor has the PID and the kernel start time the
       provider recorded at launch, in a record naming this exact workspace,
       worktree, task, attempt and digest, AND that ancestor was exec'd as the
       worker: its ``/proc/<pid>/environ`` carries this grant's
       ``L9_AUTONOMY_AUTHORITY_DIGEST`` and its cmdline the provider's
       ``--settings`` registering this checkout's effect hook
       (``worker_process.py``, A5b).

    Checks 1-5 and the record itself are files a same-user process can copy,
    re-point and re-digest. What it cannot do is change the environment and
    command line its own ancestors were started with, so a record naming one of
    them still fails. ``/proc`` unreadable fails closed. No key is involved: a
    worker of the same user could read one.

    Any failure -- or any fault -- returns None, and the gate runs as usual: a
    flag such as ``L9_PE_WORKER=1`` is not evidence and is never read.
    """
    env = dict(os.environ if environ is None else environ)
    # nosemgrep: l9.baseline.python.broad-except -- fault is not verified
    try:
        hook = _load(_PE_AUTHORITY / "worker_effect_hook.py", "session_debt_pe_effect_hook")
        authority = hook.recorded_authority(hook.claimed_authority(env))
        if Path(str(authority["repository_root"])).resolve() != _OWN_ROOT:
            return None
        program = _load(_PE_AUTHORITY / "program_authority.py", "session_debt_pe_authority")
        verifier = program.ProgramAuthorityVerifier(str(authority["workspace"]))
        parent = verifier.parent_from_authority(authority)
        if not (parent.bound and parent.lease_active and parent.worktree and roots):
            return None
        worktree = Path(str(parent.worktree)).resolve()
        for root in roots:
            if not Path(root).resolve().is_relative_to(worktree):
                return None
        process = _load(_PE_AUTHORITY / "worker_process.py", "session_debt_pe_worker_process")
        ancestor = process.launched_ancestor(authority)
        if ancestor is None:
            return None
    except Exception:  # noqa: BLE001 - any fault means "not verified", never a pass
        return None
    return (
        f"task {parent.task_id} lease {parent.lease_id} in {worktree} "
        f"(controller-issued grant, live lease and launched worker pid {ancestor} verified)"
    )


def session_roots(stdin_text: str, environ: dict[str, str] | None = None) -> list[str]:
    """The repositories this session owns: CLAUDE_PROJECT_DIR and the hook event cwd.

    Scoping the check to these roots is what keeps debt another session left in
    a sibling `~/.l9/gov-worktrees` clone from blocking this one. Unparseable
    stdin contributes nothing (fail-open on the event, never on the gate).
    """
    env = os.environ if environ is None else environ
    roots: list[str] = []

    def add(raw: object) -> None:
        text = str(raw or "").strip()
        if text and text not in roots:
            roots.append(text)

    add(env.get("CLAUDE_PROJECT_DIR"))
    try:
        event = json.loads(stdin_text) if stdin_text.strip() else {}
    except json.JSONDecodeError:
        event = {}
    if isinstance(event, dict):
        add(event.get("cwd"))
    return roots


def main() -> int:
    if not GATE.is_file():
        # The launcher's own --class gate handling reports a missing hook.
        # Reaching here means the file vanished between checks; fail closed.
        print(f"session_debt_wrap: gate missing at {GATE} — BLOCKING", file=sys.stderr)
        return 2
    try:
        stdin_text = sys.stdin.read() if not sys.stdin.isatty() else ""
    except (OSError, ValueError):
        stdin_text = ""
    roots = session_roots(stdin_text)
    worker = verified_pec_worker(roots)
    if worker is not None:
        print(
            "session_debt_wrap: Program Execution worker "
            f"{worker}; the controller owns publication, so session debt defers to it",
            file=sys.stderr,
        )
        return 0
    argv = [sys.executable, str(GATE)]
    for root in roots:
        argv.extend(["--root", root])
    argv.append("check")
    completed = subprocess.run(argv, check=False)
    return int(completed.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
