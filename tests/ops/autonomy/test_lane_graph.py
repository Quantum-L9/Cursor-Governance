"""E4: machine-readable lane graph from LANE_MATRIX, reported by ``cto_campaign.py tick``."""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import lane_graph  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
#: Frozen copy of the campaign matrix (header names its source SHA). Every behavioural and
#: sequencing assertion reads this, so a docs edit to the live matrix is not a code change.
MATRIX = REPO / "tests" / "ops" / "autonomy" / "fixtures" / "lane_matrix_cg_friction_v1.md"

SYNTHETIC = textwrap.dedent(
    """\
    # Lane matrix

    Prose before the table.

    | Lane | Priority | Wave | Change | Exclusive write paths | Decision | Depends on |
    |---|---|---|---|---|---|---|
    | A1 | P1-HIGH | 1 | first | `ops/a.py`<br>`tests/test_a.py` | none | none |
    | B1 | P2-MEDIUM | 2 | second | `ops/b.py` | D3 for part | A1 (reader) |
    | C1 | P3-LOW | 3 | third | `ops/c.py` | none | after B1 and A1 |
    | D1 | P3-LOW | 3 | fourth | `ops/d.py` | none | XG1 admitted |

    ## Noncollision

    - G99 is mentioned in prose and is not a lane.
    """
)


def _lanes(text: str = SYNTHETIC) -> list[dict[str, Any]]:
    return lane_graph.parse_matrix(text)


def _obs(pr: int, state: str) -> dict[str, Any]:
    return {"key": f"{GH}#{pr}", "state": state, "head": "a" * 40}


def _pool(*entries: tuple[str, str, str, list[int]]) -> list[dict[str, Any]]:
    return [
        {"agent": agent, "session": f"session_{agent}", "lane": lane, "state": state, "prs": prs}
        for agent, lane, state, prs in entries
    ]


# ---------------------------------------------------------------- parse


def test_parse_reads_every_table_row_and_its_columns() -> None:
    lanes = {lane["id"]: lane for lane in _lanes()}
    assert list(lanes) == ["A1", "B1", "C1", "D1"]
    assert lanes["A1"]["priority"] == "P1-HIGH"
    assert lanes["A1"]["wave"] == "1"
    assert lanes["A1"]["write_paths"] == ["ops/a.py", "tests/test_a.py"]
    assert lanes["B1"]["decision"] == "D3 for part"


def test_dependencies_are_lane_ids_from_the_depends_cell_only() -> None:
    lanes = {lane["id"]: lane for lane in _lanes()}
    assert lanes["A1"]["depends_on"] == []
    assert lanes["B1"]["depends_on"] == ["A1"]
    assert lanes["C1"]["depends_on"] == ["A1", "B1"]
    # A decision id (D3) is never a lane dependency.
    assert lanes["B1"]["external_depends_on"] == []
    # An id that is not a row of the matrix is an external dependency.
    assert lanes["D1"]["depends_on"] == []
    assert lanes["D1"]["external_depends_on"] == ["XG1"]


def test_parse_refuses_a_matrix_without_the_lane_table() -> None:
    with pytest.raises(lane_graph.LaneGraphError, match="table"):
        lane_graph.parse_matrix("# nothing here\n")


def test_parse_refuses_a_duplicate_lane() -> None:
    text = SYNTHETIC.replace("| B1 | P2-MEDIUM", "| A1 | P2-MEDIUM")
    with pytest.raises(lane_graph.LaneGraphError, match="duplicate"):
        lane_graph.parse_matrix(text)


def test_parse_refuses_a_row_with_the_wrong_column_count() -> None:
    text = SYNTHETIC.replace("| none | XG1 admitted |", "| XG1 admitted |")
    with pytest.raises(lane_graph.LaneGraphError, match="column"):
        lane_graph.parse_matrix(text)


def test_the_campaign_lane_matrix_parses() -> None:
    lanes = {lane["id"]: lane for lane in lane_graph.parse_matrix(MATRIX.read_text())}
    assert len(lanes) >= 27
    assert lanes["G19"]["depends_on"] == ["G20"]
    assert lanes["G22"]["depends_on"] == ["G02", "G10", "G11", "G19"]
    assert lanes["G24"]["depends_on"] == []
    assert lanes["G26"]["external_depends_on"] == ["XG1"]
    assert "G28" in lanes["G26"]["depends_on"]
    assert "ops/autonomy/first_publication_gate.py" in lanes["G01"]["write_paths"]


def test_before_creates_reverse_dependency() -> None:
    lanes = lane_graph.parse_matrix(
        """| Lane | Depends on |
|---|---|
| G28 | before G26 |
| G26 | none |
"""
    )
    by_id = {lane["id"]: lane for lane in lanes}
    assert "G28" in by_id["G26"]["depends_on"]
    blocked = lane_graph.build(lanes, pool=[], observations={}, repo=GH)
    assert "G26" in blocked["blocked"]
    assert "G26" not in blocked["ready"]
    pool = _pool(("a", "G28", "working", [28]))
    ready = lane_graph.build(
        lanes,
        pool=pool,
        observations={f"{GH}#28": _obs(28, "merged")},
        repo=GH,
        # C5: a merged lane is done only once qualified.
        qualifications={"G28": {"qualified": True}},
    )
    assert "G28" in ready["done"]
    assert "G26" in ready["ready"]


def test_before_an_unknown_lane_is_rejected() -> None:
    text = """| Lane | Depends on |
|---|---|
| G28 | before G99 |
| G26 | none |
"""
    with pytest.raises(lane_graph.LaneGraphError, match="G99"):
        lane_graph.parse_matrix(text)


def test_before_self_is_rejected() -> None:
    text = """| Lane | Depends on |
|---|---|
| G26 | before G26 |
"""
    with pytest.raises(lane_graph.LaneGraphError, match="itself"):
        lane_graph.parse_matrix(text)


def test_external_admission_does_not_make_g26_ready_ahead_of_g28() -> None:
    lanes = lane_graph.parse_matrix(MATRIX.read_text())
    pool = _pool(("a", "G28", "working", [28]), ("b", "G26", "working", [26]))
    graph = lane_graph.build(
        lanes,
        pool=pool,
        observations={f"{GH}#28": _obs(28, "merged"), f"{GH}#26": _obs(26, "open")},
        repo=GH,
    )
    assert "G26" in graph["blocked"]
    assert any("external" in reason or "G28" in reason for reason in graph["blocked"]["G26"])


# ---------------------------------------------------------------- graph


def test_graph_reports_owner_state_ready_and_blocked() -> None:
    pool = _pool(("a", "A1", "ready-to-merge", [1]), ("b", "B1", "working", [2]))
    graph = lane_graph.build(
        _lanes(),
        pool=pool,
        observations={f"{GH}#1": _obs(1, "merged"), f"{GH}#2": _obs(2, "open")},
        repo=GH,
        # C5: a merged lane is done only once qualified.
        qualifications={"A1": {"qualified": True}},
    )
    assert graph["schema"] == lane_graph.GRAPH_SCHEMA
    assert graph["grants_permission"] is False
    by_id = {lane["id"]: lane for lane in graph["lanes"]}
    assert by_id["A1"]["state"] == "qualified"
    assert by_id["A1"]["stage"] == "qualified"
    assert by_id["B1"]["stage"] == "implemented"
    assert by_id["A1"]["owner"] == {"agent": "a", "session": "session_a"}
    assert by_id["B1"]["state"] == "working"
    assert by_id["C1"]["state"] == "unassigned"
    assert by_id["C1"]["owner"] is None
    assert graph["done"] == ["A1"]
    assert graph["ready"] == ["B1"]
    assert graph["blocked"] == {"C1": ["B1 working"], "D1": ["XG1 external"]}


def test_a_lane_whose_pr_is_unreadable_is_unknown_and_never_satisfies_a_dependency() -> None:
    pool = _pool(("a", "A1", "working", [1]))
    graph = lane_graph.build(
        _lanes(),
        pool=pool,
        observations={f"{GH}#1": {"key": f"{GH}#1", "state": "unknown", "error": "404"}},
        repo=GH,
    )
    by_id = {lane["id"]: lane for lane in graph["lanes"]}
    assert by_id["A1"]["state"] == "unknown"
    assert graph["blocked"]["B1"] == ["A1 unknown"]
    assert "B1" not in graph["ready"]


def test_a_lane_is_merged_only_when_every_tracked_pr_merged() -> None:
    pool = _pool(("a", "A1", "working", [1, 3]))
    graph = lane_graph.build(
        _lanes(),
        pool=pool,
        observations={f"{GH}#1": _obs(1, "merged"), f"{GH}#3": _obs(3, "open")},
        repo=GH,
    )
    assert {lane["id"]: lane for lane in graph["lanes"]}["A1"]["state"] == "working"
    assert graph["blocked"]["B1"] == ["A1 working"]


def test_a_lane_held_by_several_agents_is_reported_not_guessed() -> None:
    pool = _pool(("a", "A1", "working", []), ("z", "A1", "working", []))
    graph = lane_graph.build(_lanes(), pool=pool, observations={}, repo=GH)
    a1 = {lane["id"]: lane for lane in graph["lanes"]}["A1"]
    assert a1["state"] == "unknown"
    assert a1["owner"] is None
    assert "several" in a1["note"]


def test_lane_lines_name_ready_and_blocked_lanes() -> None:
    graph = lane_graph.build(_lanes(), pool=[], observations={}, repo=GH)
    lines = lane_graph.render_lines(graph)
    assert "READY A1 (unassigned)" in lines
    assert "BLOCKED B1 by A1 unassigned" in lines
    assert "BLOCKED D1 by XG1 external" in lines


# ---------------------------------------------------------------- tick


class _GH:
    def __init__(self) -> None:
        self.pulls: dict[int, dict[str, Any]] = {}

    def fetch_pull(self, repo: str, pr: int) -> dict[str, Any]:
        return dict(self.pulls[pr])

    def board(self, repo: str, pr: int) -> dict[str, Any]:
        return {"board": "wait", "reason": "r", "failing_required": [], "pending_required": []}


# G27: registering or launching a lane needs its pack spec published on origin. The fixture
# checkout commits a synthesised spec and the origin client is a fake that holds it.
LANE_SPEC = "docs/lanes/EXAMPLE.md"


class _PublishedOrigin:
    def __init__(self, sha: str) -> None:
        self.sha = sha

    def has_commit(self, repo: str, sha: str) -> bool:
        return sha == self.sha

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return sha == self.sha and path == LANE_SPEC


def _publish_lane_spec(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "-q")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "fixture")
    git("remote", "add", "origin", f"https://github.com/{GH}.git")
    (root / LANE_SPEC).parent.mkdir(parents=True, exist_ok=True)
    (root / LANE_SPEC).write_text("# Lane\n\n## Acceptance\n- example\n", encoding="utf-8")
    git("add", LANE_SPEC)
    git("commit", "-q", "-m", "lane spec")
    sha = git("rev-parse", "HEAD")
    monkeypatch.setattr(cto_campaign.campaign_pack, "GhRestOrigin", lambda: _PublishedOrigin(sha))


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake = _GH()
    fake.pulls[1] = {
        "state": "merged",
        "head": "a" * 40,
        "mergeable_state": "unknown",
        "draft": False,
        "merge_commit": "c" * 40,
    }
    monkeypatch.setattr(cto_campaign, "fetch_pull", fake.fetch_pull)
    monkeypatch.setattr(cto_campaign, "board_verdict", fake.board)
    monkeypatch.setattr(cto_campaign, "TRIAGE_TOOL", tmp_path / "absent" / "ci_triage.py")
    monkeypatch.setattr(cto_campaign, "campaign_notices", lambda campaign: ({}, []))
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _publish_lane_spec(workspace, monkeypatch)  # fixture updated for G27
    base = ["--workspace", str(workspace)]
    init = [*base, "init", "--campaign", "c1", "--cto-session", "s", "--repo", GH]
    assert cto_campaign.main(init) == 0
    argv = [*base, "pool", "set", "--agent", "a", "--session", "session_a", "--lane", "A1"]
    argv += ["--spec", LANE_SPEC]
    assert cto_campaign.main([*argv, "--state", "ready-to-merge", "--pr", "1"]) == 0
    (tmp_path / "LANE_MATRIX.md").write_text(SYNTHETIC)
    return workspace


def _a1_qualified(monkeypatch: pytest.MonkeyPatch) -> None:
    """C5: these tick tests are about the graph's reporting, so A1 (merged) is recorded as
    qualified; test_cto_lane_qualification.py proves the ledger path itself."""
    monkeypatch.setattr(
        cto_campaign, "ledger_qualifications", lambda _ws: {"A1": {"qualified": True}}
    )


def test_tick_with_a_lane_matrix_reports_the_graph_outside_the_delta(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _a1_qualified(monkeypatch)
    matrix = ws.parent / "LANE_MATRIX.md"
    plain = cto_campaign.tick(ws)
    again = cto_campaign.tick(ws, lane_matrix=matrix)
    # The lane graph never enters the PR delta digest: an unchanged campaign stays unchanged.
    assert again["digest"] == plain["digest"]
    assert again["changed"] is False
    assert again["lines"] == []
    graph = again["lane_graph"]
    assert graph["grants_permission"] is False
    assert graph["done"] == ["A1"]
    assert graph["ready"] == ["B1"]
    assert "READY B1 (unassigned)" in again["lane_lines"]
    assert "lane_graph" not in plain


def test_tick_cli_prints_lane_lines_and_json(
    ws: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _a1_qualified(monkeypatch)
    matrix = ws.parent / "LANE_MATRIX.md"
    base = ["--workspace", str(ws), "tick", "--lane-matrix", str(matrix)]
    assert cto_campaign.main(base) == 0
    assert "READY B1 (unassigned)" in capsys.readouterr().out
    assert cto_campaign.main([*base, "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["lane_graph"]["blocked"]["C1"] == ["B1 unassigned"]


def test_tick_with_an_unreadable_matrix_fails_closed(ws: Path) -> None:
    with pytest.raises(lane_graph.LaneGraphError):
        cto_campaign.tick(ws, lane_matrix=ws.parent / "missing.md")


def test_sequenced_after_stays_a_hard_prerequisite() -> None:
    # R13-SEQ softens only "sequenced with"; "sequenced after" names prerequisites.
    lanes = {lane["id"]: lane for lane in lane_graph.parse_matrix(MATRIX.read_text())}
    assert {"G04a", "G03a", "G03b", "G20"} <= set(lanes["G27"]["depends_on"])
    assert lanes["G27"]["sequenced_with"] == []
    assert lanes["G28"]["sequenced_with"] == ["G03a", "G03b"]


def test_a_longer_hard_cycle_is_named_as_one_concrete_path() -> None:
    text = """| Lane | Depends on |
|---|---|
| G1 | after G3 |
| G2 | after G1 |
| G3 | after G2 |
| G4 | after G1 |
| G5 | none |
"""
    graph = lane_graph.build(lane_graph.parse_matrix(text), pool=[], observations={}, repo=None)
    assert graph["contradictions"] == [
        {"kind": "hard-edge cycle", "cycle": ["G1", "G3", "G2", "G1"], "lanes": ["G1", "G2", "G3"]}
    ]
    assert graph["ready"] == ["G5"]
    assert graph["blocked"] == {"G4": ["G1 unassigned"]}
    assert "CONTRADICTION hard-edge cycle G1 -> G3 -> G2 -> G1" in lane_graph.render_lines(graph)
