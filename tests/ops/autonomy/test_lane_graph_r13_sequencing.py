"""R13 (outside re-audit round 2, #1341) under the CTO's ruling R13-SEQ = A (2026-12-02).

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

Ruling: "sequenced with" is soft (advisory, shown in the tick); only explicit prerequisites are hard
edges; a hard-edge cycle is reported as a contradiction naming the cycle, never as ordinary blocked
lanes. At head 67ba7b35, LANE_MATRIX.md line 25 (G28: "... before G26; sequenced with G03a/G03b")
parses to hard edges G28 -> G03a and G28 -> G03b, and with G03a -> G26 (line 21) and the reverse
edge G26 -> G28 the real graph holds the cycles G03a -> G26 -> G28 -> G03a and
G28 -> G03b -> G03a -> G26 -> G28; ``build`` reports them as ordinary blocked lanes.

The existing reverse-edge tests in ``test_lane_graph.py`` stay as they are.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import lane_graph  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
#: Frozen copy of the campaign matrix (header names its source SHA). Every behavioural and
#: sequencing assertion reads this, so a docs edit to the live matrix is not a code change.
MATRIX = REPO / "tests" / "ops" / "autonomy" / "fixtures" / "lane_matrix_cg_friction_v1.md"
_GRAPH_KEYS = ("schema", "grants_permission", "lanes", "done", "ready", "blocked")


def _hard_cycle(lanes: list[dict]) -> list[str] | None:
    """A cycle over ``depends_on`` (hard edges), or None."""
    edges = {lane["id"]: list(lane["depends_on"]) for lane in lanes}
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        state[node] = 1
        stack.append(node)
        for nxt in edges.get(node, []):
            if state.get(nxt) == 1:
                return [*stack[stack.index(nxt) :], nxt]
            if nxt not in state and (found := visit(nxt)):
                return found
        stack.pop()
        state[node] = 2
        return None

    for node in edges:
        if node not in state and (found := visit(node)):
            return found
    return None


def test_real_matrix_has_no_hard_edge_cycle() -> None:
    lanes = lane_graph.parse_matrix(MATRIX.read_text())
    assert _hard_cycle(lanes) is None, _hard_cycle(lanes)


def test_sequenced_with_is_not_a_hard_predecessor() -> None:
    lanes = {lane["id"]: lane for lane in lane_graph.parse_matrix(MATRIX.read_text())}
    assert "G03a" not in lanes["G28"]["depends_on"], lanes["G28"]
    assert "G03b" not in lanes["G28"]["depends_on"], lanes["G28"]
    assert "G28" in lanes["G26"]["depends_on"]  # the explicit "before G26" stays hard


def test_sequenced_with_pairs_surface_as_advisory_in_the_tick() -> None:
    lanes = lane_graph.parse_matrix(MATRIX.read_text())
    graph = lane_graph.build(lanes, pool=[], observations={}, repo=GH)
    assert not any("G03a" in why or "G03b" in why for why in graph["blocked"].get("G28", []))
    lines = lane_graph.render_lines(graph)
    advisory = [
        line
        for line in lines
        if "G28" in line and "G03a" in line and "G03b" in line and not line.startswith("BLOCKED")
    ]
    assert advisory, lines


def test_a_two_node_hard_cycle_is_a_contradiction_not_blocked_lanes() -> None:
    text = """| Lane | Depends on |
|---|---|
| G1 | after G2 |
| G2 | after G1 |
"""
    try:
        lanes = lane_graph.parse_matrix(text)
        graph = lane_graph.build(lanes, pool=[], observations={}, repo=GH)
    except lane_graph.LaneGraphError as exc:
        assert "G1" in str(exc) and "G2" in str(exc), str(exc)
        return
    assert "G1" not in graph["blocked"] and "G2" not in graph["blocked"], graph["blocked"]
    extra = json.dumps({k: v for k, v in graph.items() if k not in _GRAPH_KEYS})
    assert "G1" in extra and "G2" in extra, extra
    lines = lane_graph.render_lines(graph)
    assert any(
        "G1" in line and "G2" in line and not line.startswith(("BLOCKED", "READY"))
        for line in lines
    ), lines


@pytest.mark.parametrize("cell", ["none", "after G2"])
def test_an_acyclic_pair_is_not_a_contradiction(cell: str) -> None:  # control
    text = f"""| Lane | Depends on |
|---|---|
| G1 | {cell} |
| G2 | none |
"""
    graph = lane_graph.build(lane_graph.parse_matrix(text), pool=[], observations={}, repo=GH)
    assert "G2" in graph["ready"]
    assert not any(line.startswith("CONTRADICTION") for line in lane_graph.render_lines(graph))
