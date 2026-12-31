#!/usr/bin/env python3
"""What capability utilization the hooks observed, from records already on disk.

L9-SCU-OPERATIONAL-CONSUMPTION-01. Reads ``~/.claude/l9/skill-usage.jsonl`` and the
hook timing ledger (``~/.l9/claude/hook-timings.jsonl``); writes nothing and makes no
network call. It separates four things the log used to blur:

* ``recommended``: the router named a skill;
* ``invoked``: the session called it;
* ``utilized``: a vault, Topology or live-graph call returned, with its outcome;
* ``graph_reader``: the live-graph reads (``topology_ceg.py ask|dependents``) on their
  own, by action and by outcome. ``not_observed`` is an empty answer, not a success;
* ``enforced``: a check denied, blocked, deferred or released an action.

Numbers cover the sessions of this machine or container only. Zero records means
nothing was observed here, not that nothing happened elsewhere.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

# What settles each obligation: reuse discovery is any read of the organization's
# repositories, a claim that Topology is unavailable is a packet read only.
ORGANIZATION_READERS = ("topology", "graph")

HOOKS = ("capability_utilization_pretool.py", "capability_utilization_stop.py")


def _rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _skill(name: object) -> str:
    return str(name or "").rsplit(":", 1)[-1]


def build(usage: list[dict[str, Any]], timings: list[dict[str, Any]]) -> dict[str, Any]:
    calls = [r for r in usage if r.get("event") == "capability_invocation"]
    decisions = [r for r in usage if r.get("event") == "enforcement_decision"]
    recommended = {
        (str(r.get("session_id")), _skill(r.get("primary")))
        for r in usage
        if r.get("event") == "router_recommendation"
    }
    invoked = {
        (str(r.get("session_id")), _skill(r.get("skill_name")))
        for r in usage
        if r.get("event") == "skill_invocation"
    }
    # A denial the session answered by running the check was a useful correction.
    # A denial that ended in a release was friction: the check never ran.
    corrected = released = 0
    for row in decisions:
        if row.get("decision") not in {"deny", "blocked"}:
            continue
        session, key = row.get("session_id"), str(row.get("key") or "")
        if key.startswith("reuse:"):
            settles: tuple[str, ...] = ORGANIZATION_READERS
        elif key.startswith("unavailable:topology"):
            settles = ("topology",)
        else:
            settles = ("vault",)
        later = [
            c
            for c in calls
            if c.get("session_id") == session
            and c.get("capability") in settles
            and c.get("outcome") != "blocked"
            and str(c.get("ts") or "") >= str(row.get("ts") or "")
        ]
        corrected += bool(later)
        released += not later
    latency: dict[str, Any] = {}
    for hook in HOOKS:
        values = [
            int(r["elapsed_ms"])
            for r in timings
            if r.get("hook") == hook and isinstance(r.get("elapsed_ms"), int)
        ]
        if values:
            latency[hook] = {
                "runs": len(values),
                "median_ms": int(statistics.median(values)),
                "max_ms": max(values),
            }
    graph = [r for r in calls if r.get("capability") == "graph"]
    return {
        "sessions": len({r.get("session_id") for r in usage}),
        "utilized": dict(Counter(f"{r.get('capability')}:{r.get('outcome')}" for r in calls)),
        "graph_reader": {
            "calls": len(graph),
            "sessions": len({r.get("session_id") for r in graph}),
            "by_action": dict(Counter(str(r.get("action")) for r in graph)),
            "by_outcome": dict(Counter(str(r.get("outcome")) for r in graph)),
        },
        "enforced": dict(Counter(f"{r.get('obligation')}:{r.get('decision')}" for r in decisions)),
        "denials_followed_by_the_check": corrected,
        "denials_with_no_check_after": released,
        "recommended": len(recommended),
        "recommended_then_invoked": len(recommended & invoked),
        "hook_latency": latency,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--usage", type=Path, default=Path.home() / ".claude/l9/skill-usage.jsonl")
    parser.add_argument(
        "--timings", type=Path, default=Path.home() / ".l9/claude/hook-timings.jsonl"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = build(_rows(args.usage), _rows(args.timings))
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    for key, value in report.items():
        print(f"{key}: {json.dumps(value, sort_keys=True) if isinstance(value, dict) else value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
