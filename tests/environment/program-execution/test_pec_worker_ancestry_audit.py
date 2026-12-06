"""Auditor tests for lane P2-B1-A5b (by the campaign auditor; builders never edit this file).

Ledger A5 (#1443), CTO ANSWER: the session-debt Stop gate defers only inside a PEC worker it
can verify from evidence a session cannot forge. Same-user is not an accepted residual. The
worker-process record sits beside the grant receipt, in the workspace the window's environment
names, so a forger writes it too, naming a process it already descends from. The recorded
ancestor must also be the launch the controller made: its /proc/<pid>/environ carries the
authority digest it was started with, and its cmdline the worker settings. A session cannot
change either in a process that is already running.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_builder = _load(
    "p2b1_a5b_worker_ancestry_audit_fixtures",
    Path(__file__).with_name("test_pec_worker_environment.py"),
)
live_worker = _builder.live_worker
wrap = _builder.wrap


def _digest(authority: dict[str, Any]) -> str:
    payload = {key: value for key, value in authority.items() if key != "authority_digest"}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _forge(live_worker: Any, tmp_path: Path) -> tuple[Path, dict[str, Any], dict[str, str]]:
    """A live worker's evidence copied, re-pointed at an interactive checkout, re-digested."""
    env = live_worker.worker_environment()
    interactive = tmp_path / "interactive-checkout"
    interactive.mkdir()
    forged = tmp_path / "forged-workspace"
    shutil.copytree(live_worker.workspace / "runtime", forged / "runtime")
    with sqlite3.connect(forged / "runtime" / "state.sqlite") as state:
        state.execute("UPDATE leases SET worktree = ?", (str(interactive),))
    receipts = sorted((forged / "runtime" / "autonomy-grants").glob("*.grant.json"))
    assert receipts, "the live worker's grant receipt was not where the wrapper reads it"
    authority: dict[str, Any] = {}
    for path in receipts:
        receipt = json.loads(path.read_text(encoding="utf-8"))
        authority = receipt["autonomy_authority"]
        authority["workspace"] = str(forged)
        parent = authority.get("program_parent") or {}
        if "workspace" in parent:
            parent["workspace"] = str(forged)
        parent["worktree"] = str(interactive)
        authority["authority_digest"] = _digest(authority)
        path.write_text(json.dumps(receipt), encoding="utf-8")
    forged_env = {
        **env,
        "L9_PROGRAM_WORKSPACE": str(forged),
        "L9_AUTONOMY_AUTHORITY_DIGEST": authority["authority_digest"],
    }
    return interactive, authority, forged_env


def test_a_record_naming_the_forgers_own_ancestor_is_not_a_launched_worker(
    live_worker: Any, wrap: Any, tmp_path: Path
) -> None:
    interactive, authority, forged_env = _forge(live_worker, tmp_path)
    process = wrap._load(wrap._PE_AUTHORITY / "worker_process.py", "p2b1_a5b_worker_process")
    # The forger names its own parent: a strict ancestor with the recorded PID and start
    # time exists, but the controller launched nothing and that process's environ never
    # carried the forged authority.
    process.record_worker_process(authority, os.getppid())
    assert wrap.verified_pec_worker([str(interactive)], forged_env) is None


def test_a_forgery_without_a_worker_record_is_still_refused(
    live_worker: Any, wrap: Any, tmp_path: Path
) -> None:
    """The other direction of the same chain: no record at all is never a worker."""
    interactive, _authority, forged_env = _forge(live_worker, tmp_path)
    assert wrap.verified_pec_worker([str(interactive)], forged_env) is None
