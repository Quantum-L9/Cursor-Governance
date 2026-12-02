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
  render_lines(graph)  READY / BLOCKED lines for a check-in

Dependencies are the lane ids named in the "Depends on" cell, except ids
introduced by "before" (that lane depends on this one, not the reverse). An id
that has the shape of a lane but is not a row of the matrix (for example XG1,
owned by another repository) is an external dependency and always blocks.
Decision ids (D3, D10, ...) are never lane dependencies; the decision cell is
carried as text.

A lane is done only when it tracks at least one PR and every one of them was
observed merged. A lane whose state cannot be read is "unknown" and never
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


def _dependency_ids(cell: str, lane: str, known: set[str]) -> tuple[list[str], list[str]]:
    """(matrix lanes, external lane-shaped ids) named in a Depends-on cell."""
    text = _BEFORE_RE.sub(" ", cell)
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
    prs = [int(n) for n in holder.get("prs") or []]
    lane_repo = holder.get("repo") or repo
    states = []
    for number in prs:
        obs = observations.get(f"{lane_repo}#{number}") if lane_repo else None
        states.append(str(obs.get("state")) if obs else "unknown")
    if prs and all(state == "merged" for state in states):
        return "merged", owner, prs, None
    if "unknown" in states:
        return "unknown", owner, prs, "a tracked PR could not be observed"
    return str(holder.get("state") or "unknown"), owner, prs, None


def build(
    lanes: Sequence[Mapping[str, Any]],
    *,
    pool: Sequence[Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]],
    repo: str | None,
) -> dict[str, Any]:
    """Lanes joined with owner and state, classified done / ready / blocked."""
    out: list[dict[str, Any]] = []
    for lane in lanes:
        holders = [entry for entry in pool if entry.get("lane") == lane["id"]]
        state, owner, prs, note = _lane_state(holders, observations, repo)
        out.append({**lane, "owner": owner, "prs": prs, "state": state, "note": note})

    state_of = {lane["id"]: lane["state"] for lane in out}
    done: list[str] = []
    ready: list[str] = []
    blocked: dict[str, list[str]] = {}
    for lane in out:
        if lane["state"] == "merged":
            done.append(lane["id"])
            continue
        reasons = [
            f"{dep} {state_of[dep]}" for dep in lane["depends_on"] if state_of[dep] != "merged"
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
    }


def render_lines(graph: Mapping[str, Any]) -> list[str]:
    state_of = {lane["id"]: lane["state"] for lane in graph["lanes"]}
    lines = [f"READY {lane} ({state_of[lane]})" for lane in graph["ready"]]
    lines += [f"BLOCKED {lane} by {', '.join(why)}" for lane, why in graph["blocked"].items()]
    return lines
