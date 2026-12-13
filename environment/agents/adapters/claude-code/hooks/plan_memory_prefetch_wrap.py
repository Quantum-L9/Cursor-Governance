#!/usr/bin/env python3
"""Thin Claude UserPromptSubmit wrapper -> ops/hooks/plan_memory_prefetch.py.

Memory is ON (operator decision M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1 item 1): the
planning-prompt prefetch that Cursor runs at ``beforeSubmitPrompt`` also runs on
Claude Code. ``L9_PLAN_MEMORY_PREFETCH=0`` turns it off on both surfaces.

Registered ``--class observer``. The prefetch itself skips non-planning prompts
and is fail-open; it runs with ``--hook`` so it prints only
``{"continue": true}`` and never adds noise to the prompt. The workspace is the
event's ``cwd``, else ``CLAUDE_PROJECT_DIR``. Every failure path exits 0.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

#: Below the registration timeout in settings.template.json (20 s).
TIMEOUT_S = 18.0


def _prefetch() -> Path | None:
    """ops/hooks/plan_memory_prefetch.py in this governance tree (walk up)."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "ops" / "hooks" / "plan_memory_prefetch.py"
        if candidate.is_file():
            return candidate
    return None


def _workspace(raw: str) -> str:
    try:
        event = json.loads(raw) if raw.strip() else {}
    except ValueError:
        event = {}
    cwd = event.get("cwd") if isinstance(event, dict) else None
    if isinstance(cwd, str) and cwd.strip():
        return cwd
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def command(script: Path, workspace: str) -> list[str]:
    return [sys.executable, str(script), "--hook", "--workspace", workspace]


def main() -> int:
    script = _prefetch()
    if script is None:
        return 0
    try:
        raw = sys.stdin.read()
    except OSError:
        raw = ""
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            command(script, _workspace(raw)),
            input=raw,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    if completed.stdout.strip():
        print(completed.stdout, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
