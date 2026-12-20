"""pr_fleet.py: inventory once, safe waves, bounded assignments, fail-closed acceptance.

Every case is a fleet shape the remediator meets: independent PRs, a real
file overlap, a generated-only overlap, a stacked pair, a waiting PR, and a
mixed board. The velocity numbers compare the wave plan to the serial v4.6 hot
path the pack shipped with; they are deterministic counts, not timings.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO))

import pr_fleet  # noqa: E402

TARGET = "Quantum-L9/Cursor-Governance"
SHA = {n: f"{n:x}" * 40 for n in range(1, 8)}  # 40 hex chars per PR


def _pr(number: int, files: list[str], *, head: str | None = None, base: str = "main") -> dict:
    return {
        "number": number,
        "title": f"pr {number}",
        "created_at": f"2026-09-0{number}T00:00:00Z",
        "head": {"ref": head or f"feat/pr-{number}", "sha": SHA[number][:40]},
        "base": {"ref": base},
        "draft": False,
        "files": files,
    }


def _probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prs: list[dict]) -> None:
    path = tmp_path / "fleet-probe.json"
    path.write_text(json.dumps({"prs": prs}), encoding="utf-8")
    monkeypatch.setenv("L9_PR_FLEET_PROBE_FILE", str(path))


CURSOR = pr_fleet.profile_caps("cursor")
CLAUDE = pr_fleet.profile_caps("claude_cloud")

INDEPENDENT = [
    _pr(1, ["ops/a.py"]),
    _pr(2, ["ops/b.py"]),
    _pr(3, ["skills/x/SKILL.md"]),
]
OVERLAP = [_pr(1, ["ops/a.py", "ops/shared.py"]), _pr(2, ["ops/shared.py"])]
GENERATED_ONLY = [
    _pr(1, ["ops/a.py", "ops/generated/skill-registry.json"]),
    _pr(2, ["ops/b.py", "ops/generated/skill-registry.json"]),
]
STACKED = [_pr(1, ["ops/a.py"], head="feat/parent"), _pr(2, ["ops/b.py"], base="feat/parent")]


def test_caps_come_from_the_execution_profile_owner() -> None:
    assert CURSOR == {
        "surface": "cursor",
        "max_parallel": 480,
        "max_mutation_lanes": 128,
        "owner": CURSOR["owner"],
    }
    assert CLAUDE["max_mutation_lanes"] == 128 and CLAUDE["max_parallel"] == 480
    assert "execution_profile.py" in CURSOR["owner"]


def test_independent_prs_all_mutate_in_the_first_wave(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    result = pr_fleet.plan(TARGET, surface="claude_cloud")
    first = result["waves"]["first_wave"]
    assert first["remediate"] == [1, 2, 3]
    assert first["blocked_claim"] == [] and first["blocked_cap"] == []
    assert result["waves"]["wave_count"] == 1
    assert all(pr["independent"] for pr in result["prs"])
    assert result["merge_order"] == [1, 2, 3]


def test_real_file_overlap_serializes_the_second_pr(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, OVERLAP)
    result = pr_fleet.plan(TARGET, surface="claude_cloud")
    first = result["waves"]["first_wave"]
    assert first["remediate"] == [1]
    assert first["blocked_claim"] == [{"pr": 2, "conflicts_with": [1]}]
    assert result["waves"]["mutation_waves"][1]["remediate"] == [2]
    assert result["overlap"] == [
        {"prs": [1, 2], "files": ["ops/shared.py"], "generated_only": False}
    ]
    assert not any(pr["independent"] for pr in result["prs"])
    # Read-only recon for the blocked PR still launches in the first wave.
    assert first["recon"] == [2]


def test_generated_only_overlap_does_not_serialize(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, GENERATED_ONLY)
    result = pr_fleet.plan(TARGET, surface="claude_cloud")
    assert result["overlap"][0]["generated_only"] is True
    assert result["waves"]["first_wave"]["remediate"] == [1, 2]
    assert all(pr["independent"] for pr in result["prs"])


def test_stacked_child_merges_after_parent_and_mutates_concurrently(
    tmp_path: Path, monkeypatch
) -> None:
    _probe(tmp_path, monkeypatch, list(reversed(STACKED)))
    result = pr_fleet.plan(TARGET, surface="claude_cloud")
    assert result["stack_edges"] == [{"child": 2, "parent": 1}]
    assert result["merge_order"] == [1, 2]
    assert result["waves"]["first_wave"]["remediate"] == [1, 2]
    assert not any(pr["independent"] for pr in result["prs"])


def test_cursor_mutation_cap_admits_the_third_pr(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    result = pr_fleet.plan(TARGET, surface="cursor")
    first = result["waves"]["first_wave"]
    assert first["remediate"] == [1, 2, 3]
    assert first["blocked_cap"] == []
    assert first["launch_count"] == 3 <= CURSOR["max_parallel"]


def test_waiting_pr_gets_a_background_watcher(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs, caps=CLAUDE, order=[1, 2, 3], boards={1: "merge", 2: "wait", 3: "fix"}
    )
    assert plan["first_wave"]["merge"] == [1]
    assert plan["first_wave"]["watch"] == [2]
    assert plan["first_wave"]["remediate"] == [3]
    assert 2 not in plan["first_wave"]["remediate"]
    assert 2 not in plan["first_wave"]["recon"]
    assert 2 in plan["first_wave"]["poll"] and 3 in plan["first_wave"]["poll"]
    assert 1 not in plan["first_wave"]["poll"]


def test_force_remediate_independent_audit_prs_launch_together(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "merge", 2: "fix", 3: "merge"},
        force_remediate=[1, 3],
        hold_merge=True,
    )
    assert plan["hold_merge"] is True
    assert 1 not in plan["merge_now"]
    assert 3 not in plan["merge_now"]
    assert plan["first_wave"]["remediate"] == [1, 3, 2]
    assert plan["first_wave"]["blocked_claim"] == []


def test_force_remediate_overlapping_audit_prs_serialize(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, OVERLAP)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2],
        boards={1: "merge", 2: "merge"},
        overlap=pr_fleet.overlap_matrix(prs),
        force_remediate=[1, 2],
        hold_merge=True,
    )
    assert plan["first_wave"]["merge"] == []
    assert plan["first_wave"]["remediate"] == [1]
    assert plan["first_wave"]["blocked_claim"] == [{"pr": 2, "conflicts_with": [1]}]
    assert plan["mutation_waves"][1]["remediate"] == [2]


def test_force_remediate_never_admits_leftover(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "leftover", 2: "fix", 3: "merge"},
        force_remediate=[1, 3],
        hold_merge=True,
    )
    assert 1 not in plan["first_wave"]["remediate"]
    assert 3 in plan["first_wave"]["remediate"]
    assert 1 not in plan["force_remediate"]


def test_all_eligible_units_leftover_releases_the_hold(tmp_path: Path, monkeypatch) -> None:
    """A hold with nothing left to wait for must not suppress the whole board.

    Every audit-eligible unit is leftover, so ``forced`` is empty. Keeping
    ``hold_merge`` would zero ``merge_now`` for green PRs no audit ever named.
    """
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "leftover", 2: "merge", 3: "merge"},
        force_remediate=[1],
        hold_merge=True,
    )
    assert plan["force_remediate"] == []
    assert plan["hold_merge"] is False
    assert plan["merge_now"] == [2, 3]


def test_audit_write_surfaces_reach_claims_and_assignment(tmp_path: Path, monkeypatch) -> None:
    """An audit-authorized surface outside the PR diff is claimed and granted."""
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    surface = "ops/audit-authorized.py"
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "fix", 2: "fix", 3: "fix"},
        write_surfaces={1: [surface], 2: [surface]},
    )
    # PRs 1 and 2 share no file, but now share an authorized surface, so one
    # of them has to wait rather than write the same path concurrently.
    assert plan["first_wave"]["blocked_claim"] == [{"pr": 2, "conflicts_with": [1]}]

    pr1 = next(pr for pr in prs if pr["number"] == 1)
    packet = pr_fleet.build_assignment(
        TARGET,
        pr1,
        kind="remediate",
        run_id="run1",
        graph_id="abcd",
        write_surfaces=[surface],
    )
    assert surface in packet["allowed_paths"]
    # A granted surface outside the PR diff may route to a stacked child (ADR-0052):
    # the lane objective names both publish commands publish_cycle.py can choose.
    assert "the receipt's publish command (`make pr`" in packet["objective"]
    assert "PR_STACK=auto PR_REMEDIATE=0 make pr" in packet["objective"]
    recon = pr_fleet.build_assignment(
        TARGET, pr1, kind="recon", run_id="run1", graph_id="abcd", write_surfaces=[surface]
    )
    assert surface not in recon["allowed_paths"]


def test_load_audit_bind_carries_write_surfaces(tmp_path: Path) -> None:
    handoff = tmp_path / "remediation-handoff.json"
    handoff.write_text(
        json.dumps(
            {
                "hold_merge": True,
                "eligible_prs": [1, 2],
                "eligible_units": [
                    {"finding_id": "F-1", "pr": 1, "write_surfaces": ["ops/x.py"]},
                    {"finding_id": "F-2", "pr": 1, "write_surfaces": ["ops/y.py", "ops/x.py"]},
                    {"finding_id": "F-3", "pr": 9, "write_surfaces": ["ops/z.py"]},
                ],
            }
        ),
        encoding="utf-8",
    )
    bind = pr_fleet.load_audit_bind(handoff)
    assert bind["write_surfaces"] == {1: ["ops/x.py", "ops/y.py"]}
    # A unit for a PR that is not eligible contributes nothing.
    assert 9 not in bind["write_surfaces"]
    # The receipt round-trips through JSON, which stringifies the keys.
    assert pr_fleet.surfaces_by_pr(json.loads(json.dumps(bind["write_surfaces"]))) == {
        1: ["ops/x.py", "ops/y.py"]
    }


def test_no_audit_still_remediates_independent_fix_prs_together(
    tmp_path: Path, monkeypatch
) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "fix", 2: "fix", 3: "fix"},
    )
    assert plan["hold_merge"] is False
    assert plan["first_wave"]["remediate"] == [1, 2, 3]
    assert plan["first_wave"]["merge"] == []


def test_merge_now_starts_independent_green_prs_without_waiting_for_the_fleet(
    tmp_path: Path, monkeypatch
) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    ready = pr_fleet.merge_now(
        prs,
        edges=[],
        overlap=[],
        boards={1: "merge", 2: "fix", 3: "merge"},
        order=[1, 2, 3],
    )
    assert ready["merge_now"] == [1, 3]
    assert ready["merge_blocked"] == []


def test_merge_now_holds_a_later_overlap_until_the_older_pr_lands(
    tmp_path: Path, monkeypatch
) -> None:
    _probe(tmp_path, monkeypatch, OVERLAP)
    prs = pr_fleet.inventory(TARGET)
    overlap = pr_fleet.overlap_matrix(prs)
    ready = pr_fleet.merge_now(
        prs,
        edges=[],
        overlap=overlap,
        boards={1: "merge", 2: "merge"},
        order=[1, 2],
    )
    assert ready["merge_now"] == [1]
    assert ready["merge_blocked"] == [
        {"pr": 2, "blocked_by": [{"pr": 1, "reason": "older_nongenerated_overlap"}]}
    ]


def test_merge_now_leftover_overlap_does_not_hold_the_green_pr(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, OVERLAP)
    prs = pr_fleet.inventory(TARGET)
    overlap = pr_fleet.overlap_matrix(prs)
    ready = pr_fleet.merge_now(
        prs,
        edges=[],
        overlap=overlap,
        boards={1: "leftover", 2: "merge"},
        order=[1, 2],
    )
    assert ready["merge_now"] == [2]
    assert ready["merge_blocked"] == []


def test_merge_now_overlap_into_another_base_does_not_hold_the_green_pr(
    tmp_path: Path, monkeypatch
) -> None:
    # An older long-lived PR into another branch (IB-Odoo_19 #197 into
    # Development) overlaps a green PR into Staging. Merging the green PR does
    # not touch the other base, so it must not wait on it.
    _probe(
        tmp_path,
        monkeypatch,
        [
            _pr(1, ["ops/a.py", "ops/shared.py"], base="Development"),
            _pr(2, ["ops/shared.py"], base="Staging"),
        ],
    )
    prs = pr_fleet.inventory(TARGET)
    ready = pr_fleet.merge_now(
        prs,
        edges=pr_fleet.stack_edges(prs),
        overlap=pr_fleet.overlap_matrix(prs),
        boards={1: "fix", 2: "merge"},
        order=[1, 2],
    )
    assert ready["merge_now"] == [2]
    assert ready["merge_blocked"] == []


def test_merge_now_overlap_follows_the_stack_to_its_root_base(tmp_path: Path, monkeypatch) -> None:
    # PR 3 is stacked on PR 2's branch, which targets main; PR 1 also targets
    # main and overlaps PR 3. Both land on main, so the overlap still holds.
    _probe(
        tmp_path,
        monkeypatch,
        [
            _pr(1, ["ops/shared.py"]),
            _pr(2, ["ops/b.py"], head="feat/parent"),
            _pr(3, ["ops/shared.py"], base="feat/parent"),
        ],
    )
    prs = pr_fleet.inventory(TARGET)
    ready = pr_fleet.merge_now(
        prs,
        edges=pr_fleet.stack_edges(prs),
        overlap=pr_fleet.overlap_matrix(prs),
        boards={1: "fix", 2: "fix", 3: "merge"},
        order=[1, 2, 3],
    )
    assert ready["merge_now"] == []
    assert ready["merge_blocked"] == [
        {
            "pr": 3,
            "blocked_by": [
                {"pr": 2, "reason": "stack_parent_open"},
                {"pr": 1, "reason": "older_nongenerated_overlap"},
            ],
        }
    ]


def test_merge_now_holds_a_stacked_child_until_the_parent_lands(
    tmp_path: Path, monkeypatch
) -> None:
    _probe(tmp_path, monkeypatch, STACKED)
    prs = pr_fleet.inventory(TARGET)
    edges = pr_fleet.stack_edges(prs)
    ready = pr_fleet.merge_now(
        prs,
        edges=edges,
        overlap=[],
        boards={1: "merge", 2: "merge"},
        order=[1, 2],
    )
    assert ready["merge_now"] == [1]
    assert ready["merge_blocked"][0]["pr"] == 2
    assert ready["merge_blocked"][0]["blocked_by"] == [{"pr": 1, "reason": "stack_parent_open"}]


def test_skill_caps_pass_through_profile_for_twelve_independent_prs(
    tmp_path: Path, monkeypatch
) -> None:
    fleet = [
        {
            "number": n,
            "title": f"pr {n}",
            "created_at": f"2026-09-{n:02d}T00:00:00Z",
            "head": {"ref": f"feat/pr-{n}", "sha": f"{n:x}" * 40},
            "base": {"ref": "main"},
            "draft": False,
            "files": [f"ops/{n}.py"],
        }
        for n in range(1, 13)
    ]
    _probe(tmp_path, monkeypatch, fleet)
    result = pr_fleet.plan(TARGET, surface="claude_cloud")
    first = result["waves"]["first_wave"]
    caps = result["waves"]["caps"]
    assert caps["max_parallel"] >= 480
    assert caps["max_mutation_lanes"] >= 128
    assert caps["skill_subagent_cap"] >= 480
    assert first["launch_count"] == 12
    assert first["remediate"] == list(range(1, 13))
    assert first["blocked_cap"] == []


def test_remediate_objective_catches_up_first_and_publishes_through_make_pr(
    tmp_path: Path, monkeypatch
) -> None:
    """6.2.0 lane order: catch-up -> fix without CI wait -> publish_cycle -> L4 -> make pr
    -> replies at once. The stale precommit-repo / git push / never-merge-main wording is
    gone (it forbade the catch-up the board asks for)."""
    packet = pr_fleet.build_assignment(
        TARGET,
        pr_fleet._normalize_pr(INDEPENDENT[0]),
        kind="remediate",
        run_id="run1",
        graph_id="abcd",
    )
    objective = packet["objective"]
    assert "make precommit-repo" not in objective
    assert "`git push`" not in objective
    assert "Never merge origin/main into" not in objective
    order = [
        "catch_up.py",
        "Never wait for pending CI",
        "publish_cycle.py",
        "l4_local.py begin",
        "l4_local.py authorize-release",
        "`make pr`",
        "reply_threads.py --converge --push-receipt",
    ]
    positions = [objective.index(token) for token in order]
    assert positions == sorted(positions)
    assert "Thread replies are your only GitHub output" in objective
    assert "Never merge origin/main to 'fix' a failing required check" in objective
    assert "Never merge the PR" in objective and "never force-push" in objective
    watch = pr_fleet.build_assignment(
        TARGET,
        pr_fleet._normalize_pr(INDEPENDENT[0]),
        kind="watch",
        run_id="run1",
        graph_id="abcd",
    )
    assert "board=merge" in watch["objective"]
    assert watch["role"] == "watch"
    assert watch["mutation"] is False
    assert watch["cursor"]["managed_task_type"] == "l9-watch"
    assert "pr_watch.py" in watch["objective"]
    assert "l9-recon" not in watch["objective"]
    prompt = pr_fleet.render_prompt(watch)
    assert "live pr_board.py" in prompt
    assert "blocked immediately" in prompt


def test_merge_assignment_is_stack_safe_only(tmp_path: Path, monkeypatch) -> None:
    packet = pr_fleet.build_assignment(
        TARGET,
        pr_fleet._normalize_pr(INDEPENDENT[0]),
        kind="merge",
        run_id="run1",
        graph_id="abcd",
    )
    assert packet["kind"] == "merge"
    assert packet["role"] == "pr_remediation"
    assert packet["mutation"] is True
    assert packet["allowed_paths"] == []
    assert "stack_safe_merge.py" in packet["objective"]
    assert "Never" in packet["objective"] or "never" in packet["objective"]
    # §6.2.12: the lane names the exact head (so a human grant can match it) and
    # treats a missing grant as MERGE_PENDING, never as a cue to self-authorize.
    assert f"--head-sha {packet['base_sha']} --run" in packet["objective"]
    # CG-712-01: the lane command is complete and cwd-independent (the lane may
    # run in a consumer worktree).
    assert (
        f"{pr_fleet.MERGE_COMMAND} --repo {packet['repo']} --pr {packet['pr']} "
        f"--head-sha {packet['base_sha']} --run"
    ) in packet["objective"]
    assert "MERGE_PENDING" in packet["objective"]
    assert "never run authorize_merge.py" in packet["objective"]
    out = pr_fleet.accept(packet, _document(packet), use_gateway=False)
    assert out["status"] == "ACCEPTED", out


def test_audit_hold_leaves_independent_ready_merge_available(tmp_path: Path, monkeypatch) -> None:
    cohort = [
        *_pr_list_independent(),
        _pr(4, ["docs/other.md"]),
    ]
    _probe(tmp_path, monkeypatch, cohort)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3, 4],
        boards={1: "merge", 2: "fix", 3: "merge", 4: "merge"},
        force_remediate=[1, 3],
        hold_merge=True,
    )
    assert plan["hold_merge"] is True
    assert plan["merge_now"] == [4]
    assert 1 not in plan["merge_now"]
    assert 3 not in plan["merge_now"]


def _pr_list_independent() -> list[dict]:
    return list(INDEPENDENT)


def test_fingerprint_changes_when_base_or_retarget_moves(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    first = pr_fleet.plan(TARGET, surface="claude_cloud")
    retargeted = [
        dict(INDEPENDENT[0], base={"ref": "release", "sha": "e" * 40}),
        *INDEPENDENT[1:],
    ]
    _probe(tmp_path, monkeypatch, retargeted)
    second = pr_fleet.plan(TARGET, surface="claude_cloud", prior=first)
    assert second["unchanged"] is False
    assert second["fingerprint"] != first["fingerprint"]


def test_apply_bind_reuses_the_census_without_a_second_board(tmp_path: Path) -> None:
    receipt = {
        "repo": TARGET,
        "fingerprint": "abc",
        "prs": [
            {
                "number": 1,
                "headRefOid": "a" * 40,
                "headRefName": "feat/one",
                "files": ["ops/a.py"],
                "board": "merge",
            },
            {
                "number": 2,
                "headRefOid": "b" * 40,
                "headRefName": "feat/two",
                "files": ["ops/b.py"],
                "board": "merge",
            },
        ],
        "stack_edges": [],
        "overlap": [],
        "merge_order": [1, 2],
    }
    bind = {
        "hold_merge": True,
        "eligible_prs": [1],
        "bound_heads": {"1": "a" * 40},
        "write_surfaces": {"1": ["ops/x.py"]},
    }
    updated = pr_fleet.apply_audit_bind(receipt, bind)
    assert updated["hold_merge"] is True
    assert 2 in updated["merge_now"]
    assert 1 not in updated["merge_now"]


def test_load_audit_bind_drops_eligibility_when_live_head_moved(tmp_path: Path) -> None:
    handoff = tmp_path / "audit-bind.json"
    handoff.write_text(
        json.dumps(
            {
                "hold_merge": True,
                "eligible_prs": [1],
                "bound_heads": {"1": "a" * 40},
                "eligible_units": [
                    {
                        "finding_id": "F-1",
                        "pr": 1,
                        "head_sha": "a" * 40,
                        "write_surfaces": ["ops/x.py"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    same = pr_fleet.load_audit_bind(handoff, live_heads={1: "a" * 40})
    assert same["eligible_prs"] == [1]
    moved = pr_fleet.load_audit_bind(handoff, live_heads={1: "b" * 40})
    assert moved["eligible_prs"] == []
    assert moved["hold_merge"] is True
    unbound = tmp_path / "unbound.json"
    unbound.write_text(
        json.dumps({"hold_merge": True, "eligible_prs": [1], "bound_heads": {}}),
        encoding="utf-8",
    )
    dropped = pr_fleet.load_audit_bind(unbound, live_heads={1: "a" * 40})
    assert dropped["eligible_prs"] == []
    assert dropped["hold_merge"] is True


def test_recheck_keeps_a_missing_audit_hold_when_eligibility_is_already_empty() -> None:
    held = pr_fleet.recheck_audit_bind(
        {
            "hold_merge": True,
            "eligible_prs": [],
            "bound_heads": {},
            "reason": "no_handoff",
        },
        live_heads={1: "a" * 40},
    )
    assert held["eligible_prs"] == []
    assert held["hold_merge"] is True
    stale = pr_fleet.recheck_audit_bind(
        {
            "hold_merge": True,
            "eligible_prs": [],
            "bound_heads": {"1": "a" * 40},
            "reason": "stale_heads",
        },
        live_heads={1: "b" * 40},
    )
    assert stale["hold_merge"] is True


def test_fingerprint_reuses_the_inventory_until_a_head_moves(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    first = pr_fleet.plan(TARGET, surface="claude_cloud")
    again = pr_fleet.plan(TARGET, surface="claude_cloud", prior=first)
    assert again["unchanged"] is True
    moved = [dict(INDEPENDENT[0], head={"ref": "feat/pr-1", "sha": "f" * 40}), *INDEPENDENT[1:]]
    _probe(tmp_path, monkeypatch, moved)
    third = pr_fleet.plan(TARGET, surface="claude_cloud", prior=first)
    assert third["unchanged"] is False


def test_plan_fails_closed_on_missing_head_sha(tmp_path: Path, monkeypatch) -> None:
    broken = [dict(INDEPENDENT[0], head={"ref": "feat/pr-1", "sha": ""})]
    _probe(tmp_path, monkeypatch, broken)
    with pytest.raises(pr_fleet.FleetError):
        pr_fleet.plan(TARGET, surface="claude_cloud")


# ---------------------------------------------------------------------------
# assignments and acceptance
# ---------------------------------------------------------------------------


def _packet(kind: str = "remediate", number: int = 1) -> dict[str, Any]:
    pr = pr_fleet._normalize_pr(INDEPENDENT[number - 1])
    return pr_fleet.build_assignment(TARGET, pr, kind=kind, run_id="run1", graph_id="abcd")


def _document(packet: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    doc = {
        "schema": "l9.cursor-subagent.result.v1",
        "schema_version": "1.0.0",
        "result_id": f"result-{packet['assignment_id']}",
        "result_kind": packet["result_kind"],
        "status": "completed",
        "identity": {
            "campaign_id": packet["campaign_id"],
            "graph_id": packet["graph_id"],
            "action_id": packet["action_id"],
            "agent_id": packet["agent_id"],
            "lease_id": packet["lease_id"],
            "base_sha": packet["base_sha"],
        },
        "assignment": {
            "role": packet["role"],
            "objective": packet["objective"],
            "input_artifact_ids": [],
            "allowed_paths": list(packet["allowed_paths"]),
            "forbidden_paths": list(packet["forbidden_paths"]),
        },
        "deliverable": {
            "summary": "One bounded result.",
            "findings": [],
            "files_read": ["ops/a.py"],
            "files_changed": ["ops/a.py"] if packet["kind"] == "remediate" else [],
            "evidence": [],
            "commands_executed": [
                {
                    "command": "PR_REMEDIATE=0 make pr",
                    "exit_code": 0,
                }
            ],
            "validations": [
                {
                    "validation_id": "make-pr-gate",
                    "method": "make pr",
                    "result": "PASS",
                }
            ],
            "unresolved_items": [],
            "recommended_next_actions": [],
            "reuse_assessment": {"reusable_data_found": False, "confidence": 1.0},
            "visibility": "repository_local",
        },
        "provenance": {"produced_at": "2026-09-04T12:00:00Z"},
    }
    for dotted, value in overrides.items():
        target = doc
        parts = dotted.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = value
    return doc


def test_assignment_carries_every_delegation_contract_input() -> None:
    packet = _packet()
    for field in (
        "campaign_id",
        "graph_id",
        "action_id",
        "agent_id",
        "lease_id",
        "base_sha",
        "role",
        "objective",
        "allowed_paths",
        "forbidden_paths",
    ):
        assert packet[field], field
    assert packet["role"] == "pr_remediation" and packet["result_kind"] == "PRRemediationReport"
    assert packet["lease_id"].startswith("no-root-lease-")
    assert "ops/a.py" in packet["allowed_paths"]
    assert any(path.startswith("ops/generated/") for path in packet["allowed_paths"])
    assert ".github/workflows/*" in packet["forbidden_paths"]
    assert packet["cursor"]["managed_task_type"] == "l9-pr-remediation"
    assert packet["cursor"]["run_in_background"] is True
    recon = _packet("recon")
    assert recon["role"] == "recon" and recon["mutation"] is False
    assert recon["cursor"]["managed_task_type"] == "l9-recon"
    prompt = pr_fleet.render_prompt(packet)
    assert packet["base_sha"] in prompt and "Natural-language completion is invalid" in prompt
    assert "graphiti-prefetch.sh" in prompt
    assert "graphiti-session-end.sh" in prompt


def test_correct_document_is_accepted() -> None:
    packet = _packet()
    out = pr_fleet.accept(packet, _document(packet), use_gateway=False)
    assert out["status"] == "ACCEPTED", out
    assert out["files_changed"] == ["ops/a.py"]


def test_stale_base_sha_is_rejected() -> None:
    packet = _packet()
    out = pr_fleet.accept(
        packet, _document(packet, **{"identity.base_sha": "0" * 40}), use_gateway=False
    )
    assert out["status"] == "REJECTED" and "base_sha" in out["reason"]


def test_wrong_lease_action_or_role_is_rejected() -> None:
    packet = _packet()
    for key, value in (
        ("identity.lease_id", "no-root-lease-other"),
        ("identity.action_id", "remediate-pr9-run1"),
        ("assignment.role", "test"),
    ):
        doc = _document(packet, **{key: value})
        if key == "assignment.role":
            doc["result_kind"] = "TestReport"
        out = pr_fleet.accept(packet, doc, use_gateway=False)
        assert out["status"] == "REJECTED", key


def test_change_outside_the_writable_grant_is_rejected() -> None:
    packet = _packet()
    out = pr_fleet.accept(
        packet,
        _document(packet, **{"deliverable.files_changed": ["ops/a.py", "ops/other.py"]}),
        use_gateway=False,
    )
    assert out["status"] == "REJECTED" and "outside the allowed paths" in out["reason"]
    out = pr_fleet.accept(
        packet,
        _document(packet, **{"deliverable.files_changed": [".github/workflows/ci.yml"]}),
        use_gateway=False,
    )
    assert out["status"] == "REJECTED"


def test_recon_reporting_changed_files_is_rejected() -> None:
    packet = _packet("recon")
    out = pr_fleet.accept(
        packet, _document(packet, **{"deliverable.files_changed": ["ops/a.py"]}), use_gateway=False
    )
    assert out["status"] == "REJECTED" and "must not report changed files" in out["reason"]


def test_partial_document_is_never_promoted_to_success() -> None:
    packet = _packet()
    out = pr_fleet.accept(packet, _document(packet, status="partial"), use_gateway=False)
    assert out["status"] == "ACCEPTED_INCOMPLETE" and out["document_status"] == "partial"


def test_narrative_only_completion_is_rejected() -> None:
    packet = _packet()
    out = pr_fleet.accept(packet, {"summary": "done, tests pass"}, use_gateway=False)
    assert out["status"] == "REJECTED"


def test_recorded_assignment_flows_through_the_results_gateway(monkeypatch) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        monkeypatch.setenv("L9_RUNTIME_ROOT", tmp)
        monkeypatch.delenv("L9_ROOT", raising=False)
        packet = _packet()
        pr_fleet.record_lifecycle_assignment(packet, Path(tmp))
        out = pr_fleet.accept(packet, _document(packet))
        assert out["status"] == "ACCEPTED", out
        assert out["gateway"]["status"] == "ACCEPTED"
        assert out["gateway"]["receipt_digest"]
        # A host that reports a non-success stop outranks the document.
        bad = pr_fleet.accept(packet, _document(packet), host_status="cancelled")
        assert bad["status"] == "REJECTED" and "host" in bad["reason"]


# ---------------------------------------------------------------------------
# velocity: serial v4.6 hot path versus the wave plan
# ---------------------------------------------------------------------------


def test_velocity_model_shows_the_wave_plan_ahead_on_every_counter(
    tmp_path: Path, monkeypatch
) -> None:
    fleet = [
        _pr(1, ["ops/a.py"]),
        _pr(2, ["ops/b.py"]),
        _pr(3, ["ops/c.py", "ops/generated/skill-registry.json"]),
        _pr(4, ["ops/d.py", "ops/generated/skill-registry.json"]),
        _pr(5, ["ops/e.py"], head="feat/parent"),
        _pr(6, ["ops/f.py"], base="feat/parent"),
    ]
    _probe(tmp_path, monkeypatch, fleet)
    result = pr_fleet.plan(TARGET, surface="claude_cloud")
    model = result["velocity"]
    serial, waves = model["serial"], model["waves"]
    assert serial["first_wave_parallelism"] == 1
    assert waves["first_wave_parallelism"] == 6 and waves["first_wave_mutators"] == 6
    assert waves["remote_queries_preflight"] < serial["remote_queries_preflight"]
    assert waves["duplicate_stack_probes_at_merge"] == 0 < serial["duplicate_stack_probes_at_merge"]
    assert waves["main_agent_foreground_waits"] == 0 < serial["main_agent_foreground_waits"]
    assert waves["blocked_claim_first_wave"] == 0


def test_cli_plan_and_assign_roundtrip(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    monkeypatch.chdir(tmp_path)
    assert pr_fleet.main(["plan", "--repo", TARGET, "--surface", "claude_cloud", "--json"]) == 0
    receipt = json.loads((tmp_path / ".l9" / "pr" / "fleet.json").read_text(encoding="utf-8"))
    assert receipt["open_prs"] == 3
    assert (
        pr_fleet.main(
            ["assign", "--repo", TARGET, "--kind", "remediate", "--run-id", "r1", "--json"]
        )
        == 0
    )
    assignments = sorted((tmp_path / ".l9" / "pr" / "assignments").glob("*.json"))
    assert [p.name for p in assignments] == [
        "remediate-pr1-r1.json",
        "remediate-pr2-r1.json",
        "remediate-pr3-r1.json",
    ]
    packet = json.loads(assignments[0].read_text(encoding="utf-8"))
    doc_path = tmp_path / "result.json"
    doc_path.write_text(json.dumps(_document(packet)), encoding="utf-8")
    assert (
        pr_fleet.main(
            [
                "accept",
                "--assignment",
                packet["assignment_id"],
                "--result",
                str(doc_path),
                "--no-gateway",
            ]
        )
        == 0
    )
    doc_path.write_text(
        json.dumps(_document(packet, **{"identity.base_sha": "0" * 40})), encoding="utf-8"
    )
    assert (
        pr_fleet.main(
            [
                "accept",
                "--assignment",
                packet["assignment_id"],
                "--result",
                str(doc_path),
                "--no-gateway",
            ]
        )
        == 1
    )
    assert os.environ.get("L9_PR_FLEET_PROBE_FILE")


def test_cli_rejects_explicit_merge_outside_first_wave_merge(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    monkeypatch.chdir(tmp_path)
    assert pr_fleet.main(["plan", "--repo", TARGET, "--surface", "claude_cloud"]) == 0
    receipt_path = tmp_path / ".l9" / "pr" / "fleet.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["waves"]["first_wave"]["merge"] = [1]
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    assert (
        pr_fleet.main(["assign", "--repo", TARGET, "--kind", "merge", "--pr", "2", "--json"]) == 2
    )
    err = capsys.readouterr().err
    assert "first_wave.merge" in err
    assert "#2" in err or "[2]" in err


def test_stale_audit_subject_stays_out_of_merge_lanes(tmp_path: Path, monkeypatch) -> None:
    """Codex P1 on #2107: a held PR whose head moved must not become independent."""
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    bind = pr_fleet.recheck_audit_bind(
        {
            "hold_merge": True,
            "eligible_prs": [1],
            "bound_heads": {"1": "a" * 40},
            "reason": "same_head_mutation_eligible",
        },
        live_heads={1: "b" * 40, 2: "c" * 40, 3: "d" * 40},
    )
    assert bind["eligible_prs"] == []
    assert bind["held_prs"] == [1]
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "merge", 2: "merge", 3: "merge"},
        force_remediate=bind["eligible_prs"],
        hold_merge=bind["hold_merge"],
        held_prs=bind["held_prs"],
    )
    assert plan["hold_merge"] is True
    assert 1 not in plan["merge_now"]
    assert 1 not in plan["first_wave"]["merge"]
    assert plan["merge_now"] == [2, 3]


def test_missing_audit_evidence_holds_every_merge(tmp_path: Path, monkeypatch) -> None:
    """With no handoff the held subject is unknown, so nothing is admitted to merge."""
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    bind = pr_fleet.load_audit_bind(tmp_path / "missing.json")
    assert bind["hold_all"] is True
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "merge", 2: "merge", 3: "merge"},
        force_remediate=bind["eligible_prs"],
        hold_merge=bind["hold_merge"],
        held_prs=bind["held_prs"],
        hold_all=bind["hold_all"],
    )
    assert plan["hold_merge"] is True
    assert plan["merge_now"] == []
    assert plan["first_wave"]["merge"] == []


def test_no_audit_required_admits_ready_merges(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    handoff = tmp_path / "bind.json"
    handoff.write_text(json.dumps({"no_audit_required": True}), encoding="utf-8")
    bind = pr_fleet.load_audit_bind(handoff)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "merge", 2: "merge", 3: "merge"},
        hold_merge=bind["hold_merge"],
        held_prs=bind["held_prs"],
        hold_all=bind["hold_all"],
    )
    assert plan["merge_now"] == [1, 2, 3]


def test_plan_with_boards_shares_one_base_facts_cache(tmp_path: Path, monkeypatch) -> None:
    """Every board verdict of one plan gets the same pr_board.BaseFactsCache, so the base
    branch's rules, protection and required-workflow names are fetched once per base."""
    import pr_board

    _probe(tmp_path, monkeypatch, INDEPENDENT)
    seen: list[tuple[str, str, object]] = []

    def fake_board_for(repo, pr, *, cache=None, **_kwargs):
        seen.append((repo, pr, cache))
        return {"board": "wait", "reason": "scripted", "pr": int(pr)}

    monkeypatch.setattr(pr_board, "board_for", fake_board_for)
    result = pr_fleet.plan(TARGET, with_boards=True, surface="claude_cloud")
    assert sorted(pr for _repo, pr, _cache in seen) == ["1", "2", "3"]
    caches = {id(cache) for _repo, _pr, cache in seen}
    assert len(caches) == 1
    assert isinstance(seen[0][2], pr_board.BaseFactsCache)
    assert set(result["boards"]) == {"1", "2", "3"}


def test_catch_up_wave_is_parent_before_child(tmp_path: Path, monkeypatch) -> None:
    prs_raw = [
        _pr(1, ["ops/a.py"]),
        _pr(2, ["ops/b.py"], base="feat/pr-1"),
        _pr(3, ["ops/c.py"]),
    ]
    _probe(tmp_path, monkeypatch, prs_raw)
    prs = pr_fleet.inventory(TARGET)
    edges = pr_fleet.stack_edges(prs)
    order = pr_fleet.merge_order(prs, edges)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=order,
        boards={1: "fix", 2: "fix", 3: "merge"},
        edges=edges,
        catch_up=[2, 1],
    )
    assert plan["catch_up"] == [1, 2]
    assert plan["merge_disabled"] is False


def test_catch_up_prs_reads_board_verdicts() -> None:
    verdicts = {"5": {"board": "fix", "catch_up": True}, "6": {"board": "fix"}, "7": None}
    assert pr_fleet.catch_up_prs(verdicts) == [5]


def test_no_merge_empties_every_merge_lane(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    prs = pr_fleet.inventory(TARGET)
    plan = pr_fleet.waves(
        prs,
        caps=CLAUDE,
        order=[1, 2, 3],
        boards={1: "merge", 2: "wait", 3: "fix"},
        no_merge=True,
    )
    assert plan["merge_disabled"] is True
    assert plan["merge_now"] == []
    assert plan["first_wave"]["merge"] == []
    assert plan["merge_ready_held"] == [1]
    assert 1 not in plan["first_wave"]["recon"]
    assert plan["first_wave"]["remediate"] == [3]
    assert plan["first_wave"]["watch"] == [2]


def test_plan_no_merge_records_merge_disabled(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, INDEPENDENT)
    verdicts = {
        1: {"board": "merge"},
        2: {"board": "fix", "catch_up": True, "owner": "x"},
        3: {"board": "wait"},
    }
    monkeypatch.setattr(pr_fleet, "_base_facts_cache", lambda: None)
    monkeypatch.setattr(pr_fleet, "_board_for", lambda repo, n, cache=None: verdicts[n])
    result = pr_fleet.plan(TARGET, with_boards=True, surface="claude_cloud", no_merge=True)
    assert result["merge_disabled"] is True
    assert result["waves"]["merge_disabled"] is True
    assert result["waves"]["first_wave"]["merge"] == []
    assert result["waves"]["catch_up"] == [2]
    assert result["merge_train"] is None


def test_assign_refuses_a_merge_lane_when_merge_disabled(tmp_path: Path, monkeypatch) -> None:
    fleet = {"repo": TARGET, "merge_disabled": True, "prs": [], "fingerprint": "x"}
    monkeypatch.setattr(pr_fleet, "load_receipt", lambda root=None: fleet)
    assert pr_fleet.main(["assign", "--repo", TARGET, "--kind", "merge", "--pr", "1"]) == 2
