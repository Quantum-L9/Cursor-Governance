#!/usr/bin/env python3
"""Machine-readable lane graph from a campaign LANE_MATRIX.md (campaign lane E4).

A campaign's lane matrix is a markdown table: one row per lane, with its
priority, wave, exclusive write paths, decision gate and a free-text
"Depends on" cell. A CTO used to re-read that table at every check-in to work
out which lanes could start. This module turns it into data:

  parse_matrix(text)   the table as lanes (id, priority, wave, write_paths,
                       decision, depends_on, external_depends_on)
  build(lanes, ...)    joins the lanes with the campaign pool (owner, state) and
                       the tick's PR observations, and classifies each lane as
                       done, ready or blocked
  render_lines(graph)  READY / BLOCKED / ADVISORY / CONTRADICTION lines for a
                       check-in

Dependencies come in two kinds (ruling R13-SEQ, 2026-12-02):

  hard   an explicit prerequisite: a lane id named in the "Depends on" cell
         ("after G19", "G20", "sequenced after G04a"), or the reverse edge of
         "before" (that lane depends on this one). Hard edges are depends_on
         and block.
  soft   "sequenced with G03a/G03b": advisory ordering only. Those ids are
         carried as sequenced_with, shown in the tick, and never block.

An id that has the shape of a lane but is not a row of the matrix (for example
XG1, owned by another repository) is an external dependency and always blocks.
Decision ids (D3, D10, ...) are never lane dependencies; the decision cell is
carried as text.

A cycle over hard edges is a contradiction in the matrix, not a set of blocked
lanes: build() names each cycle under "contradictions", its lanes are neither
ready nor blocked, and render_lines() prints a CONTRADICTION line for it.

A lane is done only when it is qualified: it tracks at least one PR, every one of
them was observed merged (integrated), and its acceptance criteria are each bound
to evidence on its ledger item (C5, CAMPAIGN-STATE-CONVERGENCE; see STAGES). A
merged lane without that evidence is "integrated": it does not close and satisfies
no dependency. A lane whose state cannot be read is "unknown" and never
satisfies a dependency. Like cto_campaign.py, this is advisory only: it never
merges, pushes or assigns, and the graph carries "grants_permission": false.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

GRAPH_SCHEMA = "l9.cto-lane-graph/v1"

#: Ids that look like a lane of some campaign (G19, G30a, XG1, MQa). Only used to
#: recognise an external dependency; decision ids (D10) do not match.
_LANE_SHAPE_RE = re.compile(r"\b(?:X?G\d+[a-z]?|MQ[a-z])\b")
#: Any id-like token: an upper-case prefix with optional digits and suffix.
_TOKEN = r"[A-Z][A-Za-z]*\d*[a-z]?"
_TOKEN_RE = re.compile(rf"\b{_TOKEN}\b")
#: "before G26" / "before G26 and G27": those lanes follow this one.
_BEFORE_RE = re.compile(rf"\bbefore\s+{_TOKEN}(?:\s*(?:,|/|and)\s*{_TOKEN})*")
#: "sequenced with G03a/G03b": advisory ordering, never a hard edge (R13-SEQ).
_SEQUENCED_WITH_RE = re.compile(rf"\bsequenced\s+with\s+{_TOKEN}(?:\s*(?:,|/|and)\s*{_TOKEN})*")
_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
_SEPARATOR_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")
_BACKTICK_RE = re.compile(r"`([^`]+)`")

_REQUIRED_COLUMNS = ("lane", "depends on")
_COLUMN_KEYS = {
    "lane": "id",
    "priority": "priority",
    "wave": "wave",
    "change": "change",
    "exclusive write paths": "write_paths",
    "decision": "decision",
    "depends on": "depends_on",
}


class LaneGraphError(ValueError):
    """The matrix is missing, malformed or contradictory. Never guessed around."""


# --------------------------------------------------------------------------
# parse


def _cells(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [cell.strip().replace("\\|", "|") for cell in _CELL_SPLIT_RE.split(body)]


def _write_paths(cell: str) -> list[str]:
    paths: list[str] = []
    for part in re.split(r"<br\s*/?>", cell):
        part = part.strip()
        if not part:
            continue
        quoted = _BACKTICK_RE.match(part)
        paths.append(quoted.group(1).strip() if quoted else part)
    return paths


def _sequenced_with(cell: str, lane: str, known: set[str]) -> list[str]:
    """Matrix lanes named by a "sequenced with" clause: advisory, never hard."""
    found = {
        token
        for match in _SEQUENCED_WITH_RE.finditer(cell)
        for token in _TOKEN_RE.findall(match.group(0))
        if token in known
    }
    found.discard(lane)
    return sorted(found)


def _dependency_ids(cell: str, lane: str, known: set[str]) -> tuple[list[str], list[str]]:
    """(matrix lanes, external lane-shaped ids) named as hard prerequisites."""
    text = _SEQUENCED_WITH_RE.sub(" ", _BEFORE_RE.sub(" ", cell))
    internal = {token for token in _TOKEN_RE.findall(text) if token in known}
    external = {token for token in _LANE_SHAPE_RE.findall(text) if token not in known}
    internal.discard(lane)
    return sorted(internal), sorted(external)


def parse_matrix(text: str) -> list[dict[str, Any]]:
    """The lane table's rows, in matrix order."""
    lines = text.splitlines()
    header_at = None
    columns: list[str] = []
    for index, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        names = [cell.lower() for cell in _cells(line)]
        if all(name in names for name in _REQUIRED_COLUMNS):
            header_at, columns = index, names
            break
    if header_at is None:
        raise LaneGraphError("no lane table: need a header row with 'Lane' and 'Depends on'")
    if header_at + 1 >= len(lines) or not _SEPARATOR_RE.match(lines[header_at + 1].strip()):
        raise LaneGraphError("lane table header is not followed by a separator row")

    raw: list[dict[str, str]] = []
    for offset, line in enumerate(lines[header_at + 2 :], start=header_at + 3):
        if not line.lstrip().startswith("|"):
            break
        cells = _cells(line)
        if len(cells) != len(columns):
            raise LaneGraphError(
                f"line {offset}: {len(cells)} column(s), the header has {len(columns)}"
            )
        raw.append(dict(zip(columns, cells, strict=True)))
    if not raw:
        raise LaneGraphError("lane table has no rows")

    ids = [row["lane"] for row in raw]
    duplicates = sorted({lane for lane in ids if ids.count(lane) > 1})
    if duplicates:
        raise LaneGraphError(f"duplicate lane id(s): {', '.join(duplicates)}")
    if any(not lane for lane in ids):
        raise LaneGraphError("a lane row has an empty id")
    known = set(ids)

    lanes: list[dict[str, Any]] = []
    for row in raw:
        lane: dict[str, Any] = {
            key: row.get(column, "") for column, key in _COLUMN_KEYS.items() if column != "lane"
        }
        lane["id"] = row["lane"]
        lane["write_paths"] = _write_paths(row.get("exclusive write paths", ""))
        lane["depends_on"], lane["external_depends_on"] = _dependency_ids(
            row["depends on"], row["lane"], known
        )
        lane["sequenced_with"] = _sequenced_with(row["depends on"], row["lane"], known)
        lane["depends_text"] = row["depends on"]
        del lane["change"]
        lanes.append(lane)
    by_id = {lane["id"]: lane for lane in lanes}
    for lane in lanes:
        for match in _BEFORE_RE.finditer(lane["depends_text"]):
            for target in _TOKEN_RE.findall(match.group(0)):
                if target == lane["id"]:
                    raise LaneGraphError(f"{lane['id']} says before itself")
                other = by_id.get(target)
                if other is None:
                    raise LaneGraphError(
                        f"{lane['id']} says before {target}, which is not a lane in this matrix"
                    )
                if lane["id"] not in other["depends_on"]:
                    other["depends_on"] = sorted([*other["depends_on"], lane["id"]])
    return lanes


# --------------------------------------------------------------------------
# graph


def hard_cycles(lanes: Sequence[Mapping[str, Any]]) -> list[list[str]]:
    """One concrete cycle per strongly connected set of lanes over hard edges.

    Each cycle is a lane path that starts and ends at the same lane, for
    example ["G03a", "G26", "G28", "G03a"]. Empty when the hard graph is acyclic.
    """
    edges = {lane["id"]: sorted(set(lane["depends_on"])) for lane in lanes}
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    components: list[set[str]] = []

    def strongconnect(node: str) -> None:
        # Tarjan's algorithm; the matrix is small, so recursion depth is bounded.
        index[node] = low[node] = len(index)
        stack.append(node)
        on_stack.add(node)
        for nxt in edges.get(node, []):
            if nxt not in edges:
                continue
            if nxt not in index:
                strongconnect(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in on_stack:
                low[node] = min(low[node], index[nxt])
        if low[node] == index[node]:
            component: set[str] = set()
            while True:
                member = stack.pop()
                on_stack.discard(member)
                component.add(member)
                if member == node:
                    break
            if len(component) > 1:
                components.append(component)

    for node in edges:
        if node not in index:
            strongconnect(node)

    cycles: list[list[str]] = []
    for component in components:
        start = min(component)
        # Breadth-first search inside the component for the shortest way back to start.
        parent: dict[str, str] = {}
        frontier = [start]
        seen = {start}
        closing = None
        while frontier and closing is None:
            following: list[str] = []
            for node in frontier:
                for nxt in edges[node]:
                    if nxt == start:
                        closing = node
                        break
                    if nxt in component and nxt not in seen:
                        seen.add(nxt)
                        parent[nxt] = node
                        following.append(nxt)
                if closing is not None:
                    break
            frontier = following
        if closing is None:  # pragma: no cover - a strongly connected set always closes
            raise LaneGraphError(f"cannot trace the cycle through {sorted(component)}")
        path = [closing]
        while path[-1] != start:
            path.append(parent[path[-1]])
        path.reverse()
        cycles.append([*path, start])
    return sorted(cycles)


def _lane_state(
    holders: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]],
    repo: str | None,
) -> tuple[str, dict[str, str] | None, list[int], str | None]:
    if not holders:
        return "unassigned", None, [], None
    if len(holders) > 1:
        agents = ", ".join(str(h.get("agent")) for h in holders)
        return "unknown", None, [], f"held by several agents: {agents}"
    holder = holders[0]
    owner = {"agent": str(holder.get("agent")), "session": str(holder.get("session"))}
    lane_repo = holder.get("repo") or repo
    keys: list[str | None] = []
    prs: list[int] = []
    for item in holder.get("prs") or []:
        # C6: a PR is stored as owner/name#n (older records: a bare number in the lane's repo).
        pr_repo, _, tail = str(item).rpartition("#")
        prs.append(int(tail))
        where = pr_repo or lane_repo
        keys.append(f"{where}#{int(tail)}" if where else None)
    states = []
    for key in keys:
        obs = observations.get(key) if key else None
        states.append(str(obs.get("state")) if obs else "unknown")
    if prs and all(state == "merged" for state in states):
        # C5: merged is integration, not completion. Qualification is judged in build().
        return "integrated", owner, prs, None
    if "unknown" in states:
        return "unknown", owner, prs, "a tracked PR could not be observed"
    return str(holder.get("state") or "unknown"), owner, prs, None


#: C5 (CAMPAIGN-STATE-CONVERGENCE): the stages a lane passes. ``implemented``: it tracks a PR
#: not yet merged; ``integrated``: every tracked PR merged; ``qualified``: integrated and every
#: acceptance criterion bound to evidence (``cto_campaign.py ledger qualify``); ``operational``:
#: qualified and its operation evidenced. Only a qualified or operational lane is done and
#: satisfies a dependency: a merged PR with unmet qualification does not close its lane.
STAGES = ("implemented", "integrated", "qualified", "operational")
SATISFIED = frozenset({"qualified", "operational"})


def _stage(
    state: str, prs: Sequence[int], qualification: Mapping[str, Any] | None
) -> tuple[str, str | None]:
    """(state, stage) once qualification evidence is applied to an observed lane state."""
    if state != "integrated":
        return state, ("implemented" if prs and state != "unknown" else None)
    if qualification and qualification.get("qualified"):
        stage = "operational" if qualification.get("operational") else "qualified"
        return stage, stage
    return "integrated", "integrated"


def build(
    lanes: Sequence[Mapping[str, Any]],
    *,
    pool: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]],
    repo: str | None,
    qualifications: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Lanes joined with owner and state, classified done / ready / blocked.

    ``qualifications`` maps a lane to its recorded qualification (``qualified``,
    ``operational``); a lane with none is at most ``integrated`` and never done.
    """
    out: list[dict[str, Any]] = []
    for lane in lanes:
        holders = [entry for entry in pool if entry.get("lane") == lane["id"]]
        state, owner, prs, note = _lane_state(holders, observations, repo)
        state, stage = _stage(state, prs, (qualifications or {}).get(lane["id"]))
        out.append(
            {**lane, "owner": owner, "prs": prs, "state": state, "stage": stage, "note": note}
        )

    state_of = {lane["id"]: lane["state"] for lane in out}
    cycles = hard_cycles(out)
    in_cycle = {lane for cycle in cycles for lane in cycle}
    done: list[str] = []
    ready: list[str] = []
    blocked: dict[str, list[str]] = {}
    for lane in out:
        if lane["state"] in SATISFIED:
            done.append(lane["id"])
            continue
        if lane["id"] in in_cycle:
            # A contradiction, not an ordinary block: reported under "contradictions".
            continue
        reasons = [
            f"{dep} {state_of[dep]}" for dep in lane["depends_on"] if state_of[dep] not in SATISFIED
        ]
        reasons += [f"{dep} external" for dep in lane["external_depends_on"]]
        if reasons:
            blocked[lane["id"]] = reasons
        else:
            ready.append(lane["id"])
    return {
        "schema": GRAPH_SCHEMA,
        "grants_permission": False,
        "lanes": out,
        "done": done,
        "ready": ready,
        "blocked": blocked,
        "advisory": {
            lane["id"]: list(lane["sequenced_with"]) for lane in out if lane.get("sequenced_with")
        },
        "contradictions": [
            {"kind": "hard-edge cycle", "cycle": cycle, "lanes": sorted(set(cycle))}
            for cycle in cycles
        ],
    }


def admission(graph: Mapping[str, Any], lane: str) -> tuple[bool, str]:
    """C4 (CAMPAIGN-STATE-CONVERGENCE, ADR-0063): the one readiness predicate for CTO lanes.

    Directed work (a ledger dispatch bound to a lane) and autonomous work (the /lcto-pec fill)
    are admitted by this same answer: ``(True, "ready")`` only for a lane in ``graph["ready"]``
    (every hard dependency qualified, no external dependency, not in a contradiction, not
    itself done). Anything else is ``(False, reason)``; a lane the matrix does not name is
    never admitted (unknown is not ready).
    """
    if lane in graph.get("ready", []):
        return True, "ready"
    if lane in graph.get("done", []):
        return False, f"{lane} is already {_state(graph, lane)} (done)"
    blocked = graph.get("blocked", {}).get(lane)
    if blocked:
        return False, f"{lane} is blocked by {', '.join(blocked)}"
    for item in graph.get("contradictions", []):
        if lane in item.get("lanes", []):
            return False, f"{lane} is in a hard-edge cycle {' -> '.join(item['cycle'])}"
    return False, f"{lane} is not a lane of the matrix"


def dependency_states(graph: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """``{lane: {"state", "satisfied"}}``: what a dependency on each lane resolves to (C4)."""
    return {
        str(entry["id"]): {
            "state": entry.get("state"),
            "satisfied": entry.get("state") in SATISFIED,
        }
        for entry in graph.get("lanes", [])
    }


def _state(graph: Mapping[str, Any], lane: str) -> str:
    for entry in graph.get("lanes", []):
        if entry.get("id") == lane:
            return str(entry.get("state"))
    return "unknown"


def render_lines(graph: Mapping[str, Any]) -> list[str]:
    state_of = {lane["id"]: lane["state"] for lane in graph["lanes"]}
    lines = [f"READY {lane} ({state_of[lane]})" for lane in graph["ready"]]
    lines += [
        f"UNQUALIFIED {lane['id']} integrated: every PR merged, acceptance not yet evidenced; "
        f"it does not close and satisfies no dependency (cto_campaign.py ledger qualify)"
        for lane in graph["lanes"]
        if lane.get("state") == "integrated"
    ]
    lines += [f"BLOCKED {lane} by {', '.join(why)}" for lane, why in graph["blocked"].items()]
    lines += [
        f"ADVISORY {lane} sequenced with {', '.join(others)} (soft ordering, never blocks)"
        for lane, others in graph.get("advisory", {}).items()
    ]
    lines += [
        f"CONTRADICTION hard-edge cycle {' -> '.join(item['cycle'])}"
        for item in graph.get("contradictions", [])
    ]
    return lines
