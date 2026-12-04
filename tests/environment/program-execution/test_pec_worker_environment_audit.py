"""Auditor tests for lane P2-B1 (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P2-B1.md.

* A5: the session-debt Stop gate recognises a PEC worker "from evidence the worker cannot
  forge". Everything `verified_pec_worker` reads lives at a path the window's environment
  names, and its only integrity check is a digest the reader can recompute. An interactive
  session that copies a live worker's runtime state next to its own checkout, points the
  lease and the grant at that checkout and recomputes the digest must still be blocked.
* B2: validation imports the target "through its sanctioned install ... not through an
  ad-hoc PYTHONPATH". A PYTHONPATH the controller inherited must not reach validation,
  where it would shadow the editable install with whatever copy it names.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_builder = _load(
    "p2b1_worker_environment_audit_fixtures",
    Path(__file__).with_name("test_pec_worker_environment.py"),
)
live_worker = _builder.live_worker
wrap = _builder.wrap
exec_env = _builder.exec_env
consumer = _builder.consumer


# --- A5 -------------------------------------------------------------------------------


def _digest(authority: dict[str, Any]) -> str:
    payload = {key: value for key, value in authority.items() if key != "authority_digest"}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def test_a_relocated_copy_of_a_live_workers_evidence_is_not_a_worker(
    live_worker: Any, wrap: Any, tmp_path: Path
) -> None:
    env = live_worker.worker_environment()
    # The genuine worker is verified: the forgery below starts from real evidence.
    assert wrap.verified_pec_worker([str(live_worker.worktree)], env) is not None

    interactive = tmp_path / "interactive-checkout"
    interactive.mkdir()
    _git(interactive, "init", "-q")
    _git(interactive, "-c", "user.email=a@example.invalid", "-c", "user.name=a",
         "commit", "-q", "--allow-empty", "-m", "unpushed")  # fmt: skip

    forged = tmp_path / "forged-workspace"
    shutil.copytree(live_worker.workspace / "runtime", forged / "runtime")
    with sqlite3.connect(forged / "runtime" / "state.sqlite") as state:
        state.execute("UPDATE leases SET worktree = ?", (str(interactive),))
    receipts = sorted((forged / "runtime" / "autonomy-grants").glob("*.grant.json"))
    assert receipts, "the live worker's grant receipt was not where the wrapper reads it"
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
    assert wrap.verified_pec_worker([str(interactive)], forged_env) is None


# --- B2 -------------------------------------------------------------------------------


def test_an_inherited_pythonpath_does_not_shadow_the_sanctioned_install(
    exec_env: Any, consumer: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shadow = tmp_path / "shadow"
    (shadow / "pec_b2_target").mkdir(parents=True)
    (shadow / "pec_b2_target" / "__init__.py").write_text("VALUE = 7\n", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(shadow))
    resolved = exec_env.resolve_exec_env(consumer["worktree"])
    result = exec_env.run_validation_command(
        "python -c 'import pec_b2_target; print(pec_b2_target.VALUE)'",
        consumer["worktree"],
        exec_env=resolved,
    )
    assert result["status"] == "PASS", result
    assert result["stdout"].strip() == "42", "validation imported the PYTHONPATH copy"


def test_without_an_inherited_pythonpath_the_target_still_imports(
    exec_env: Any, consumer: dict
) -> None:
    """The other direction: the editable install alone makes the target importable."""
    resolved = exec_env.resolve_exec_env(consumer["worktree"])
    result = exec_env.run_validation_command(
        "python -c 'import pec_b2_target; print(pec_b2_target.VALUE)'",
        consumer["worktree"],
        exec_env=resolved,
    )
    assert result["status"] == "PASS", result
    assert result["stdout"].strip() == "42"
