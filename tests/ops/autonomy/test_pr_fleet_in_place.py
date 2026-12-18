"""pr_fleet: in-place remediation grant and containment stacks (CANONICAL_LAW §6.2.24, ADR-0060).

The 2026-12-18 l9-ci-core run opened a new PR for a fix that no other open PR touched,
could not patch the workflows that are that repository's product, and saw no stack where
#683-#685 (based on main) carried #682. ``assign --in-place`` grants the whole tree minus
the secret plane, the publish gate deciding what lands on the PR; ``stack_edges`` links a
PR to the nearest open PR its head contains. The default grant is unchanged (pinned by
test_pr_fleet.py).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO))

import pr_fleet  # noqa: E402

TARGET = "Quantum-L9/l9-ci-core"


def _pr(number: int, head: str, *, base: str = "main", contains: list[int] | None = None) -> dict:
    return {
        "number": number,
        "title": f"PR {number}",
        "createdAt": f"2026-12-18T00:{number % 60:02d}:00Z",
        "headRefName": head,
        "headRefOid": f"{number:x}" * 40,
        "baseRefName": base,
        "baseRefOid": "b" * 40,
        "isDraft": False,
        "files": ["shared.py", f"own{number}.py"],
        "contains": contains or [],
    }


def _packet(in_place: bool, kind: str = "remediate") -> dict[str, Any]:
    pr = pr_fleet._normalize_pr(_pr(1, "fix"))
    return pr_fleet.build_assignment(
        TARGET, pr, kind=kind, run_id="run1", graph_id="abcd", in_place=in_place
    )


def _document(packet: dict[str, Any], files_changed: list[str]) -> dict[str, Any]:
    return {
        "schema": "l9.cursor-subagent.result.v1",
        "schema_version": "1.0.0",
        "result_id": f"result-{packet['assignment_id']}",
        "result_kind": packet["result_kind"],
        "status": "completed",
        "identity": {
            key: packet[key]
            for key in ("campaign_id", "graph_id", "action_id", "agent_id", "lease_id", "base_sha")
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
            "files_read": list(files_changed),
            "files_changed": list(files_changed),
            "evidence": [],
            "commands_executed": [
                {
                    "command": "L9_REMEDIATOR=1 PR_BASE=origin/main make precommit-repo",
                    "exit_code": 0,
                }
            ],
            "validations": [
                {
                    "validation_id": "precommit-repo",
                    "method": "make precommit-repo",
                    "result": "PASS",
                }
            ],
            "unresolved_items": [],
            "recommended_next_actions": [],
            "reuse_assessment": {"reusable_data_found": False, "confidence": 1.0},
            "visibility": "repository_local",
        },
        "provenance": {"produced_at": "2026-12-18T12:00:00Z"},
    }


def test_the_in_place_grant_covers_the_tree_but_not_the_secret_plane() -> None:
    packet = _packet(in_place=True)
    assert "*" in packet["allowed_paths"]
    assert ".github/workflows/*" not in packet["forbidden_paths"]
    assert ".github/actions/*" not in packet["forbidden_paths"]
    for path in (".github/CODEOWNERS", "ops/secrets/*", ".env", "*.pem"):
        assert path in packet["forbidden_paths"], path


def test_the_default_grant_is_unchanged() -> None:
    packet = _packet(in_place=False)
    assert "*" not in packet["allowed_paths"]
    assert ".github/workflows/*" in packet["forbidden_paths"]


def test_a_read_only_lane_never_gets_the_in_place_grant() -> None:
    recon = _packet(in_place=True, kind="recon")
    assert "*" not in recon["allowed_paths"]
    assert ".github/workflows/*" in recon["forbidden_paths"]


def test_an_in_place_result_may_change_workflows_and_files_outside_the_pr() -> None:
    packet = _packet(in_place=True)
    changed = ["own1.py", "tools/other.py", ".github/workflows/org-ci.yml"]
    out = pr_fleet.accept(packet, _document(packet, changed), use_gateway=False)
    assert out["status"] == "ACCEPTED", out


@pytest.mark.parametrize("path", ["ops/secrets/token.yaml", ".env.local", ".github/CODEOWNERS"])
def test_an_in_place_result_touching_the_secret_plane_is_rejected(path: str) -> None:
    packet = _packet(in_place=True)
    out = pr_fleet.accept(packet, _document(packet, [path]), use_gateway=False)
    assert out["status"] == "REJECTED", path


def test_a_pr_that_contains_another_is_stacked_on_the_nearest() -> None:
    """#683 is based on main but carries #682, which carries #681."""
    prs = [_pr(681, "r2"), _pr(682, "stack", contains=[681]), _pr(683, "push", contains=[681, 682])]
    edges = pr_fleet.stack_edges(prs)
    assert {"child": 682, "parent": 681, "kind": "contains"} in edges
    assert {"child": 683, "parent": 682, "kind": "contains"} in edges
    assert pr_fleet.merge_order(prs, edges) == [681, 682, 683]


def test_independent_contained_prs_name_no_parent() -> None:
    prs = [_pr(1, "a"), _pr(2, "b"), _pr(3, "c", contains=[1, 2])]
    assert pr_fleet.stack_edges(prs) == []


def test_a_base_edge_wins_over_containment() -> None:
    prs = [_pr(1, "parent"), _pr(2, "child", base="parent", contains=[1])]
    assert pr_fleet.stack_edges(prs) == [{"child": 2, "parent": 1}]


def test_containment_is_read_from_compare_for_same_base_overlaps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prs = [_pr(1, "a"), _pr(2, "b"), _pr(3, "c", base="other")]
    seen: list[tuple[str, str]] = []

    def fake(repo: str, base: str, head: str) -> str:
        seen.append((base, head))
        return (
            "ahead" if (base, head) == (prs[0]["headRefOid"], prs[1]["headRefOid"]) else "diverged"
        )

    monkeypatch.setattr(pr_fleet, "_compare_status", fake)
    pr_fleet._annotate_containment(TARGET, prs)
    assert (prs[0]["contains"], prs[1]["contains"], prs[2]["contains"]) == ([], [1], [])
    assert seen == [(prs[0]["headRefOid"], prs[1]["headRefOid"])]


def test_an_unreadable_compare_plans_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(argv: list[str]) -> Any:
        raise RuntimeError("HTTP 502")

    monkeypatch.setattr(pr_fleet, "_gh_json", broken)
    with pytest.raises(pr_fleet.FleetError):
        pr_fleet._annotate_containment(TARGET, [_pr(1, "a"), _pr(2, "b")])
