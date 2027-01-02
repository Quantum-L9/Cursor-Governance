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
* ``read_source``: organization reads by who recorded them. ``reader`` is the reader's
  own record of a read it answered; ``transcript`` is a call recognised in the command
  text, which misses a read made through a script or with its output piped away;
* ``router_outcomes``: prompts by how the router answered (routed, no_route, disabled,
  degraded), counts only;
* ``enforced``: a check denied, blocked, deferred or released an action;
* ``funnel``: per capability, five counts that are never added together. ``declared`` is
  what a session could have used (skills the registry lists; the vault, Topology and the
  graph are one each), ``recommended`` what a router or a denial pointed at, ``invoked``
  what a session called, ``consumed`` the calls that returned an answer, and
  ``effective`` the calls made after a denial, failed ones included (for skills: recommended
  and then invoked). A count of zero is "not observed here". ``effective`` is a proxy for
  the check working. It does not say that an answer came, was used or was worth anything;
* ``choices``: material choices the agents recorded themselves
  (``capability_evidence.py choice``): what was chosen, why other options were not, how many
  followed an organization read in the same session, and how many a named check later
  qualified. They are statements, counted; an unrecorded choice is not seen;
* ``claims``: the strongest statement each number supports, and what nothing here measures.

``--aggregate`` prints the counts with no session id, workspace, subject or key, for a
consumer outside this machine. It is still this machine's sessions only.

Numbers cover the sessions of this machine or container only. Zero records means
nothing was observed here, not that nothing happened elsewhere.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "autonomy"))

from capability_evidence import OPTIONS, REJECTIONS, RESULTS  # noqa: E402

# What settles each obligation: reuse discovery is any read of the organization's
# repositories, a claim that Topology is unavailable is a packet read only.
ORGANIZATION_READERS = ("topology", "graph")

# An answer came back. ``unavailable``, ``refused``, ``failed`` and ``blocked`` did not
# give the session anything to decide with; ``not_observed`` and ``partial`` did.
CONSUMED_OUTCOMES = frozenset({"succeeded", "not_observed", "partial", "unknown_repository"})
HOOKS = ("capability_utilization_pretool.py", "capability_utilization_stop.py")


# The chain from a capability existing to it having been worth using, and the strongest thing
# these records say at each step. A later step is never read off an earlier one.
CLAIMS = {
    "declared": "exists in a registry; not that it is available or permitted",
    "recommended": "a router or a denial pointed at it",
    "invoked": "a call was made",
    "consumed": "a call returned an answer; not that the answer was used",
    "effective": "proxy: calls made after a denial in the same session, failed ones included; "
    "not that an answer came, and not value or a better choice",
    "effective.skills": "proxy: a recommended skill was later invoked; no denial is involved",
    "choices": "the agent's own statement of what it chose and rejected",
    "choices.after_discovery": "an organization read came before the choice in that session",
    "choices.results.qualified": "the agent named a check that passed; not an independent audit",
    "not_measured": "whether a capability was the best option, and any later value of using it",
}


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


def _settles(key: str) -> tuple[str, ...]:
    if key.startswith("reuse:"):
        return ORGANIZATION_READERS
    return ("topology",) if key.startswith("unavailable:topology") else ("vault",)


def _funnel(
    usage: list[dict[str, Any]],
    calls: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    recommended: set[tuple[str, str]],
    invoked: set[tuple[str, str]],
    declared_skills: int | None,
) -> dict[str, dict[str, int | None]]:
    """Declared, recommended, invoked, consumed and effective, kept apart per capability."""
    denials = [r for r in decisions if r.get("decision") in {"deny", "blocked"}]
    rows: dict[str, dict[str, int | None]] = {}
    for capability in ("vault", "topology", "graph"):
        mine = [c for c in calls if c.get("capability") == capability]
        pointed = [d for d in denials if capability in _settles(str(d.get("key") or ""))]
        effective = sum(
            any(
                c.get("session_id") == d.get("session_id")
                and c.get("outcome") != "blocked"
                and str(c.get("ts") or "") >= str(d.get("ts") or "")
                for d in pointed
            )
            for c in mine
        )
        rows[capability] = {
            "declared": 1,
            "recommended": len(pointed),
            "invoked": sum(c.get("outcome") != "blocked" for c in mine),
            "consumed": sum(c.get("outcome") in CONSUMED_OUTCOMES for c in mine),
            "effective": effective,
        }
    rows["skills"] = {
        "declared": declared_skills,
        "recommended": len(recommended),
        "invoked": len(invoked),
        # A skill call leaves no outcome in the log: whether it was consumed is unknown.
        "consumed": None,
        "effective": len(recommended & invoked),
    }
    return rows


def _known(value: object, allowed: tuple[str, ...]) -> str:
    """The value when it is one of the fixed words, else ``other``: log text never leaves."""
    return str(value) if value in allowed else "other"


def _choices(usage: list[dict[str, Any]], calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Recorded choices as counts. The latest result of a choice is the one that counts."""
    made = [r for r in usage if r.get("event") == "capability_choice"]
    results = {
        (r.get("session_id"), r.get("choice_id")): _known(r.get("result"), RESULTS)
        for r in usage
        if r.get("event") == "capability_choice_result"
    }
    came_to = [results.get((r.get("session_id"), r.get("choice_id")), "unreported") for r in made]
    rejected = [r["rejected"] for r in made if isinstance(r.get("rejected"), dict)]
    after = sum(
        any(
            c.get("session_id") == r.get("session_id")
            and c.get("capability") in ORGANIZATION_READERS
            and c.get("outcome") in CONSUMED_OUTCOMES
            and str(c.get("ts") or "") <= str(r.get("ts") or "")
            for c in calls
        )
        for r in made
    )
    return {
        "recorded": len(made),
        "chose": dict(Counter(_known(r.get("chose"), OPTIONS) for r in made)),
        "rejected": dict(
            Counter(
                f"{_known(option, OPTIONS)}:{_known(why, REJECTIONS)}"
                for row in rejected
                for option, why in row.items()
            )
        ),
        "after_discovery": after,
        "results": dict(Counter(came_to)),
    }


def declared_skill_count(registry: Path) -> int | None:
    try:
        document = json.loads(registry.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    skills = document.get("skills") if isinstance(document, dict) else None
    return len(skills) if isinstance(skills, (list, dict)) else None


def aggregate(report: dict[str, Any]) -> dict[str, Any]:
    """Counts only. Nothing in a report names a session, a workspace or a subject."""
    return {"schema": "l9.capability-utilization-aggregate/v1", "scope": "this-machine", **report}


def build(
    usage: list[dict[str, Any]],
    timings: list[dict[str, Any]],
    declared_skills: int | None = None,
) -> dict[str, Any]:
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
        settles = _settles(key)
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
            "by_transport": dict(Counter(str(r.get("transport") or "cli") for r in graph)),
        },
        "read_source": dict(
            Counter(
                str(r.get("source") or "transcript")
                for r in calls
                if r.get("capability") in ORGANIZATION_READERS
            )
        ),
        "router_outcomes": dict(
            Counter(str(r.get("status")) for r in usage if r.get("event") == "router_outcome")
        ),
        "funnel": _funnel(usage, calls, decisions, recommended, invoked, declared_skills),
        "choices": _choices(usage, calls),
        "claims": CLAIMS,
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
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "generated" / "skill-registry.json",
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--aggregate", action="store_true", help="counts only, as JSON")
    args = parser.parse_args()
    report = build(_rows(args.usage), _rows(args.timings), declared_skill_count(args.registry))
    if args.aggregate:
        print(json.dumps(aggregate(report), indent=2, sort_keys=True))
        return 0
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    for key, value in report.items():
        print(f"{key}: {json.dumps(value, sort_keys=True) if isinstance(value, dict) else value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
