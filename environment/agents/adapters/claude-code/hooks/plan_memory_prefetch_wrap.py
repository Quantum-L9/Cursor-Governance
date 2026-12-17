#!/usr/bin/env python3
"""Thin Claude UserPromptSubmit wrapper -> ops/hooks/plan_memory_prefetch.py.

Memory is ON (operator decision M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1 item 1): the
planning-prompt prefetch that Cursor runs at ``beforeSubmitPrompt`` also runs on
Claude Code. ``L9_PLAN_MEMORY_PREFETCH=0`` turns it off on both surfaces.

Registered ``--class observer``. The prefetch itself skips non-planning prompts
and is fail-open; it runs with ``--hook`` so it prints only
``{"continue": true}`` and never adds noise to the prompt. The workspace is the
event's ``cwd``, else ``CLAUDE_PROJECT_DIR``. Every failure path exits 0.

Claude's planning signals are translated before the shared detector sees them
(Codex P1 on #2128). That detector recognizes Cursor's ``mode`` fields, the route
receipt Cursor's router writes, or a ``/l9-plan`` prefix, and Claude produces
none of them: its event carries ``permission_mode`` and its prompt router writes
no receipt. So the event is marked ``mode: plan`` when ``permission_mode`` is
``plan``, or when the canonical skill router (``ops/skill_routing/route_prompt.py``,
the one Claude's own prompt hook calls) routes the prompt to ``l9-plan`` or
``l9-plan-simple``. Nothing is re-implemented here, and any failure leaves the
event unchanged.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

#: Below the registration timeout in settings.template.json (20 s).
TIMEOUT_S = 18.0

#: The planning skills and modes the shared prefetch recognizes (plan_memory_prefetch.py).
PLAN_SKILLS = frozenset({"l9-plan", "l9-plan-simple"})
PLAN_MODES = frozenset({"plan", "planning"})
ROUTER_REL = Path("ops") / "skill_routing" / "route_prompt.py"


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


def _routed_to_planning(prompt: str, root: Path) -> bool:
    """Whether the canonical skill router routes this prompt to a planning skill."""
    import importlib.util

    path = root / ROUTER_REL
    spec = importlib.util.spec_from_file_location("l9_route_prompt_for_prefetch", path)
    if spec is None or spec.loader is None:
        return False
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    decision = module.route_user_prompt(prompt, module.load_registry(root))
    if not isinstance(decision, dict):
        return False
    names = {str(decision.get("primary") or "")}
    names.update(str(name) for name in decision.get("supporting") or [])
    return bool(names & PLAN_SKILLS)


def translate(raw: str, root: Path | None) -> str:
    """The event with Claude's planning signals expressed as the shared ``mode`` field."""
    try:
        event = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return raw
    if not isinstance(event, dict):
        return raw
    if str(event.get("mode") or "").strip().lower() in PLAN_MODES:
        return raw
    planning = str(event.get("permission_mode") or "").strip().lower() in PLAN_MODES
    if not planning and root is not None:
        prompt = event.get("prompt")
        if isinstance(prompt, str) and prompt.strip():
            try:
                planning = _routed_to_planning(prompt, root)
            except Exception:  # noqa: BLE001 - fail-open: an unreadable router changes nothing
                planning = False
    if not planning:
        return raw
    return json.dumps({**event, "mode": "plan"})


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
            input=translate(raw, script.parents[2]),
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
