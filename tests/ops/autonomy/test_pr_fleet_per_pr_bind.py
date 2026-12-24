"""apply-bind --pr: one PR's audit starts its lane without re-planning the fleet."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import pr_fleet  # noqa: E402

TARGET = "o/n"


def _census() -> dict:
    return {
        "repo": TARGET,
        "fingerprint": "planned",
        "prs": [
            {
                "number": 1,
                "headRefOid": "a" * 40,
                "headRefName": "feat/one",
                "files": ["ops/a.py"],
                "board": "fix",
            },
            {
                "number": 2,
                "headRefOid": "b" * 40,
                "headRefName": "feat/two",
                "files": ["ops/b.py"],
                "board": "fix",
            },
        ],
        "stack_edges": [],
        "overlap": [],
        "merge_order": [1, 2],
        "audit_bind": {
            "hold_merge": True,
            "eligible_prs": [2],
            "held_prs": [],
            "bound_heads": {"2": "b" * 40},
            "write_surfaces": {"2": ["ops/b.py"]},
            "eligible_units": [{"finding_id": "F-2", "pr": 2, "head_sha": "b" * 40}],
        },
    }


def _fresh_for_one(head: str) -> dict:
    """require_audit.py output for PR 1 alone (--heads '{"1": head}')."""
    return {
        "hold_merge": True,
        "eligible_prs": [1],
        "held_prs": [],
        "bound_heads": {"1": head},
        "write_surfaces": {"1": ["ops/a.py"]},
        "eligible_units": [{"finding_id": "F-1", "pr": 1, "head_sha": head}],
    }


def _entries(bind: dict, number: int) -> str:
    key = str(number)
    return json.dumps(
        {
            "eligible": number in bind["eligible_prs"],
            "held": number in bind.get("held_prs", []),
            "head": bind["bound_heads"].get(key),
            "surfaces": bind["write_surfaces"].get(key),
            "units": [u for u in bind["eligible_units"] if u.get("pr") == number],
        },
        sort_keys=True,
    )


def test_merge_keeps_every_other_pr_entry_identical() -> None:
    prior = _census()["audit_bind"]
    merged = pr_fleet.merge_pr_bind(prior, _fresh_for_one("c" * 40), [1])
    assert _entries(merged, 2) == _entries(prior, 2)
    assert merged["eligible_prs"] == [1, 2]
    assert merged["bound_heads"]["1"] == "c" * 40
    assert merged["applied_prs"] == [1]


def test_merge_never_relaxes_the_hold() -> None:
    fresh = dict(_fresh_for_one("c" * 40), hold_merge=False, eligible_prs=[])
    merged = pr_fleet.merge_pr_bind(_census()["audit_bind"], fresh, [1])
    assert merged["hold_merge"] is True


def test_apply_pr_bind_launches_the_audited_pr_when_other_heads_moved() -> None:
    live = [
        {"number": 1, "headRefOid": "c" * 40},  # audited at its new head
        {"number": 2, "headRefOid": "d" * 40},  # its own lane already published
    ]
    updated = pr_fleet.apply_pr_bind(_census(), _fresh_for_one("c" * 40), [1], live)
    assert updated["launch_remediate"] == [1]
    assert 1 in updated["audit_bind"]["eligible_prs"]
    assert 2 in updated["audit_bind"]["eligible_prs"]
    census = {pr["number"]: pr["headRefOid"] for pr in updated["prs"]}
    assert census == {1: "c" * 40, 2: "b" * 40}


def test_apply_pr_bind_drops_an_audit_of_a_superseded_head() -> None:
    live = [{"number": 1, "headRefOid": "e" * 40}, {"number": 2, "headRefOid": "b" * 40}]
    updated = pr_fleet.apply_pr_bind(_census(), _fresh_for_one("c" * 40), [1], live)
    assert updated["launch_remediate"] == []
    assert 1 not in updated["audit_bind"]["eligible_prs"]
    assert updated["hold_merge"] is True


@pytest.mark.parametrize(
    ("live", "reason"),
    [
        ([{"number": 2, "headRefOid": "b" * 40}], "no longer open"),
        ([{"number": 9, "headRefOid": "f" * 40}], "not in the fleet census"),
    ],
)
def test_apply_pr_bind_refuses_an_unknown_or_closed_pr(live: list[dict], reason: str) -> None:
    number = 9 if "census" in reason else 1
    with pytest.raises(pr_fleet.FleetError, match=reason):
        pr_fleet.apply_pr_bind(_census(), _fresh_for_one("c" * 40), [number], live)


def test_lane_worktree_is_fixed_per_repository_and_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_PR_WORKTREE_ROOT", str(tmp_path))
    path = pr_fleet.lane_worktree("Quantum-L9/Cursor-Governance", "agent/x/y z")
    assert path == tmp_path / "Quantum-L9__Cursor-Governance" / "agent_x_y_z"
    assert pr_fleet.lane_worktree("Quantum-L9/Cursor-Governance", "agent/x/y z") == path


def _pr_state_bind() -> dict:
    """require_audit.py over three PRs: one with an open audit comment, two without an audit."""
    return {
        "hold_merge": True,
        "hold_all": False,
        "eligible_prs": [1],
        "held_prs": [],
        "stale_prs": [],
        "cleared_prs": [],
        "unaudited_prs": [2, 3],
        "states": {
            "1": {"state": "findings_open", "findings": ["F-1-1"]},
            "2": {"state": "unaudited", "findings": []},
            "3": {"state": "unaudited", "findings": []},
        },
        "eligible_units": [
            {"finding_id": "F-1-1", "pr": 1, "head_sha": "a" * 40, "write_surfaces": ["ops/a.py"]}
        ],
        "bound_heads": {"1": "a" * 40, "2": "b" * 40, "3": "c" * 40},
    }


def test_an_unaudited_green_pr_merges_while_another_is_held(tmp_path: Path) -> None:
    receipt = _census()
    receipt["prs"][1]["board"] = "merge"
    receipt["prs"].append(
        {
            "number": 3,
            "headRefOid": "c" * 40,
            "headRefName": "feat/three",
            "files": ["ops/c.py"],
            "board": "fix",
        }
    )
    receipt["merge_order"] = [1, 2, 3]
    path = tmp_path / "audit-bind.json"
    path.write_text(json.dumps(_pr_state_bind()), encoding="utf-8")
    heads = {1: "a" * 40, 2: "b" * 40, 3: "c" * 40}
    bind = pr_fleet.load_audit_bind(path, live_heads=heads)
    assert bind["unaudited_prs"] == [2, 3]
    assert bind["states"]["2"]["state"] == "unaudited"
    updated = pr_fleet.apply_audit_bind(receipt, bind)
    assert updated["merge_now"] == [2]
    # The finding goes first; the unaudited PR with a red check is fixed like any other.
    assert updated["waves"]["first_wave"]["remediate"] == [1, 3]


def test_a_per_pr_bind_replaces_only_that_prs_state() -> None:
    fresh = {
        **_pr_state_bind(),
        "eligible_prs": [],
        "eligible_units": [],
        "unaudited_prs": [],
        "cleared_prs": [1],
        "states": {"1": {"state": "findings_resolved", "findings": []}},
        "bound_heads": {"1": "d" * 40},
    }
    merged = pr_fleet.merge_pr_bind(_pr_state_bind(), fresh, [1])
    assert merged["states"]["1"]["state"] == "findings_resolved"
    assert merged["states"]["2"]["state"] == "unaudited"
    assert merged["cleared_prs"] == [1] and merged["unaudited_prs"] == [2, 3]


def _green(number: int, head: str, base: str = "main", queue: bool = False) -> tuple[dict, dict]:
    pr = {
        "number": number,
        "headRefOid": head * 40,
        "headRefName": f"feat/{number}",
        "baseRefName": base,
    }
    return pr, {"board": "merge", **({"merge_queue": True} if queue else {})}


def _commands(*rows: tuple[dict, dict], edges: list[dict] | None = None, held: tuple = ()) -> list:
    prs = [pr for pr, _ in rows]
    return pr_fleet.merge_commands(
        prs,
        edges=edges or [],
        order=[pr["number"] for pr in prs],
        verdicts={str(pr["number"]): verdict for pr, verdict in rows},
        held=held,
    )


def test_a_base_without_a_queue_gets_one_batch_with_exact_heads_and_whole_stacks() -> None:
    found = _commands(
        _green(1, "a"),
        _green(2, "b", base="feat/1"),
        _green(3, "c"),
        edges=[{"child": 2, "parent": 1}],
    )
    items = [f"1@{'a' * 40}", f"2@{'b' * 40}", f"3@{'c' * 40}"]
    assert found == [{"base": "main", "mode": "batch", "items": items}]


def test_a_queue_base_gets_a_train() -> None:
    assert _commands(_green(1, "a", queue=True), _green(2, "b", queue=True)) == [
        {"base": "main", "mode": "train", "items": ["1", "2"]}
    ]


def test_held_and_red_parents_take_their_children_out_of_the_command() -> None:
    red = _green(1, "a")
    red[1]["board"] = "fix"
    edges = [{"child": 2, "parent": 1}]
    child, other = _green(2, "b", base="feat/1"), _green(3, "c")
    only_three = [{"base": "main", "mode": "batch", "items": [f"3@{'c' * 40}"]}]
    assert _commands(red, child, other, edges=edges) == only_three
    assert _commands(_green(1, "a"), child, other, edges=edges, held=(1,)) == only_three


def test_the_plan_names_the_command_for_what_no_finding_holds(tmp_path: Path) -> None:
    receipt = _census()
    receipt["boards"] = {"1": {"board": "merge"}, "2": {"board": "merge"}}
    for pr in receipt["prs"]:
        pr.update(board="merge", baseRefName="main")
    bind = _pr_state_bind()
    updated = pr_fleet.apply_audit_bind(receipt, bind)
    assert updated["merge_commands"] == [
        {"base": "main", "mode": "batch", "items": [f"2@{'b' * 40}"]}
    ]
