#!/usr/bin/env python3
"""Claude Code UserPromptSubmit adapter for the L9 skill router.

Thin I/O wrapper: scoring lives in ops/skill_routing (CANONICAL_LAW §2.1).
Never blocks a prompt; never invokes a skill itself.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROUTER_REL = Path("ops/skill_routing/route_prompt.py")


def load_routing(root: Path):
    path = root / ROUTER_REL
    spec = importlib.util.spec_from_file_location("l9_skill_routing", path)
    if not spec or not spec.loader:
        raise RuntimeError(f"cannot load skill routing: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def find_governance_root() -> Path:
    configured = os.environ.get("L9_GOVERNANCE_DIR", "").strip()
    if configured:
        candidate = Path(configured).expanduser()
        if (candidate / ROUTER_REL).is_file():
            return candidate
    home = Path.home() / ".cursor-governance"
    if (home / ROUTER_REL).is_file():
        return home
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ROUTER_REL).is_file():
            return parent
    return home


def log_recommendation(payload: dict[str, Any], recommendation: dict[str, Any]) -> None:
    if os.environ.get("L9_SKILL_USAGE_LOGGING", "true").lower() != "true":
        return
    log_dir = Path.home() / ".claude" / "l9"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        event = {
            "event": "router_recommendation",
            "ts": datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "session_id": payload.get("session_id", ""),
            "workspace": payload.get("cwd", ""),
            "route_id": recommendation["route_id"],
            "primary": recommendation["primary"],
            "supporting": recommendation["supporting"],
            "score": recommendation["score"],
            "source": recommendation.get("source", "route"),
        }
        with (log_dir / "skill-usage.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
    except OSError:
        pass


def log_outcome(payload: dict[str, Any], status: str) -> None:
    """One counts-only row a prompt: how the router answered. Never the prompt's text.

    It carries the UTC time, like every other usage row, so it can be counted by day.

    Statuses are the receipt's own (``ops/skill_routing/receipt.py``): ``routed``,
    ``no_route``, ``disabled``, ``degraded``. Without this row only recommendations are
    logged, so the share of prompts that got no route cannot be counted.
    """
    if os.environ.get("L9_SKILL_USAGE_LOGGING", "true").lower() != "true":
        return
    log_dir = Path.home() / ".claude" / "l9"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        event = {
            "event": "router_outcome",
            "ts": datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "session_id": payload.get("session_id", ""),
            "status": status,
        }
        with (log_dir / "skill-usage.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
    except OSError:
        pass


def already_invoked(session_id: str, skill: str) -> bool:
    """This session already invoked ``skill``: recommending it again is redundant.

    A recommendation is not an invocation, so only a ``skill_invocation`` record
    counts. A directory-scoped name (``Repo:l9-x``) is the same skill.
    """
    if not session_id or not skill:
        return False
    try:
        lines = (Path.home() / ".claude" / "l9" / "skill-usage.jsonl").read_text("utf-8")
    except OSError:
        return False
    for line in lines.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(event, dict)
            and event.get("event") == "skill_invocation"
            and str(event.get("session_id") or "") == session_id
            and str(event.get("skill_name") or "").rsplit(":", 1)[-1] == skill
        ):
            return True
    return False


def main() -> int:
    payload: dict[str, Any] = {}
    # One outcome row a prompt, written once on the way out. A failure after routing
    # makes the prompt ``degraded``, not ``routed`` and ``degraded`` both.
    status = "degraded"
    try:
        loaded = json.load(sys.stdin)
        payload = loaded if isinstance(loaded, dict) else {}
        if os.environ.get("L9_PROACTIVE_SKILLS", "true").lower() != "true":
            status = "disabled"
            return 0
        prompt = str(payload.get("prompt", ""))
        root = find_governance_root()
        routing = load_routing(root)
        root = routing.resolve_root(Path(__file__))
        registry = routing.load_registry(root)
        # G24: score only what the user typed — relayed envelopes, hand-backs,
        # fenced code and pastes are stripped; nothing left means no route.
        recommendation = routing.route_user_prompt(prompt, registry)
        if recommendation is None:
            status = "no_route"
            return 0
        if already_invoked(str(payload.get("session_id") or ""), recommendation["primary"]):
            status = "routed"
            return 0
        supporting = recommendation["supporting"]
        support_text = (
            " Supporting candidates: " + ", ".join(f"`{name}`" for name in supporting) + "."
            if supporting
            else ""
        )
        if recommendation.get("source") == "explicit_hint":
            context = (
                "L9 explicit skill hint: Read "
                f"`{recommendation['primary']}` (SKILL.md) before continuing."
                f"{support_text} Do not execute mutations from this hint alone — requires "
                "explicit user authority, campaign packet, and/or human approve. "
                "This route grants no mutation authority."
            )
        else:
            context = (
                "High-confidence L9 skill route: invoke "
                f"`{recommendation['primary']}` through the Skill tool before normal execution."
                f"{support_text} Use at most one primary and two supporting skills. "
                "Follow that skill's contract. Do not auto-execute a different explicit-only skill."
            )
        log_recommendation(payload, recommendation)
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "UserPromptSubmit",
                        "additionalContext": context,
                    }
                }
            )
        )
        status = "routed"
        return 0
    except Exception as exc:  # fail-open by contract
        print(f"WARN: L9 skill router degraded: {exc}", file=sys.stderr)
        status = "degraded"
        return 0
    finally:
        log_outcome(payload, status)


if __name__ == "__main__":
    raise SystemExit(main())
