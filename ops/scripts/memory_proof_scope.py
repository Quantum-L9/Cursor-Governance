#!/usr/bin/env python3
"""Does this revision change what the memory lifecycle proof covers?

Called by ``.github/workflows/memory-cross-repo.yml`` before the proof. Founder
decision, 2026-12-22: run the proof "only when memory code or its pinned version
changes, plus nightly".

    memory_proof_scope.py <base>    <base> is what HEAD is compared with

Writes ``run=true`` or ``run=false`` to ``$GITHUB_OUTPUT``. ``false`` needs a
comparison that worked and touched nothing below; anything else, an unreadable base
or lock included, is ``true``. ``COVERED`` holds every repository module the proof
imports and every tracked file those modules name in a literal;
``tests/ops/scripts/test_memory_proof_scope.py`` derives both and fails when one is
missing. A file named any other way (``session_git_excludes.sh``, ``.python-version``)
is here by hand.
"""

from __future__ import annotations

import fnmatch
import os
import subprocess
import sys
import tomllib
from typing import Any

COVERED = (
    "ops/memory/*",
    "ops/graphiti/*",
    "ops/reports/*",
    "tests/ops/memory/*",
    "conftest.py",
    "ops/__init__.py",
    "ops/autonomy/__init__.py",
    "ops/autonomy/cto_state_backend.py",
    "ops/autonomy/session_debt.py",
    "ops/autonomy/session_continuation.py",
    "ops/autonomy/session_state.py",
    "ops/autonomy/session_succession.py",
    "ops/skill_routing/user_text.py",
    "ops/scripts/lib/__init__.py",
    "ops/scripts/lib/session_git_excludes.*",
    "ops/scripts/lib/workspace_roots.py",
    "environment/agents/tools/render_principals.py",
    # Files the modules above read, and the Python uv runs them with.
    ".python-version",
    "environment/agents/adapters/claude-code/account/memory-oauth-connector.yaml",
    "ops/scripts/ensure_uv_environment.sh",
    "ops/config/memory-*",
    "ops/config/state-binding.json",
    "environment/agents/agent_registry.yaml",
    "generated/governance/canonical_identity*",
    "governance/authority-bindings/canonical-agent-identity.yaml",
    "governance/cto-mode/state/*",
    # The proof itself.
    ".github/workflows/memory-cross-repo.yml",
    "ops/scripts/memory_proof_*",
)
PACKAGE, EXTRA = "l9-graphite-memory", "postgres"


def git(*arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def locked(text: str) -> dict[str, Any]:
    """The lock's entries for the memory package, its extra, and all they pull in."""
    packages = {entry["name"]: entry for entry in tomllib.loads(text)["package"]}
    found: dict[str, Any] = {}
    todo = [PACKAGE, *(d["name"] for d in packages[PACKAGE]["optional-dependencies"][EXTRA])]
    while todo:
        name = todo.pop()
        if name not in found:
            found[name] = packages[name]
            todo += [d["name"] for d in packages[name].get("dependencies", [])]
    return found


def declared(text: str) -> Any:
    """What pyproject.toml says about the memory package and how the proof is run."""
    data = tomllib.loads(text)
    tool = data["tool"]
    pins = [d for d in data["project"]["dependencies"] if d.startswith(PACKAGE)]
    return pins, data["project"]["requires-python"], tool.get("uv"), tool["pytest"]


PINS = {"uv.lock": locked, "pyproject.toml": declared}


def touched(base: str) -> list[str]:
    """The changed paths, or pins, that the proof covers."""
    found = []
    for path in git("diff", "--name-only", "-z", "--no-renames", base, "HEAD").split("\0"):
        if any(fnmatch.fnmatchcase(path, pattern) for pattern in COVERED):
            found.append(path)
        elif read := PINS.get(path):
            if read(git("show", f"{base}:{path}")) != read(git("show", f"HEAD:{path}")):
                found.append(f"{path} (the memory pins)")
    return found


def main(argv: list[str]) -> int:
    try:
        paths = touched(argv[0])
        run = bool(paths)
        why = f"changes {', '.join(paths)}" if paths else "changes nothing the proof covers"
    except (IndexError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as e:
        run, why = True, f"could not be compared with its base ({type(e).__name__}: {e})"
    line = f"Memory lifecycle proof: {'runs' if run else 'not run'}; this revision {why}"
    print(line)
    for variable, text in (
        ("GITHUB_OUTPUT", f"run={str(run).lower()}"),
        ("GITHUB_STEP_SUMMARY", line),
    ):
        if target := os.getenv(variable):
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(f"{text}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
