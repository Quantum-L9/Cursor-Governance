"""Same-head /l9-pr-audit bind for the remediator fleet."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import require_audit  # noqa: E402
from protocol import normalize_audit_findings  # noqa: E402

REPO_SLUG = "Quantum-L9/Cursor-Governance"
HEAD_A = "a" * 40
HEAD_B = "b" * 40


def _handoff(*, head: str = HEAD_A, eligible: bool = True, prs: list[int] | None = None) -> dict:
    numbers = prs or [1, 2]
    return {
        "schema_version": "l9.pr-audit.remediation-handoff.v2.0",
        "audit_id": "audit.test.v1",
        "repository_binding": {"repository": REPO_SLUG, "default_branch": "main"},
        "pr_bindings": [{"pr_number": n, "head_sha": head, "base_sha": "c" * 40} for n in numbers],
        "work_units": [
            {
                "finding_id": f"F-{n}",
                "mutation_eligible": eligible,
                "affected_prs": [n],
                "write_surfaces": [f"ops/{n}.py"],
                "observed_behavior": f"broken {n}",
            }
            for n in numbers
        ],
    }


def _fleet(heads: dict[int, str]) -> dict:
    return {
        "repo": REPO_SLUG,
        "prs": [
            {"number": n, "head": {"sha": sha, "ref": f"feat/{n}"}} for n, sha in heads.items()
        ],
    }


def _pr_fleet_receipt(heads: dict[int, str]) -> dict:
    """The shape ``ops/autonomy/pr_fleet.py plan`` writes to ``.l9/pr/fleet.json``."""
    return {
        "repo": REPO_SLUG,
        "prs": [
            {
                "baseRefName": "main",
                "board": "merge",
                "createdAt": "2026-10-23T00:00:00Z",
                "files": [f"ops/{n}.py"],
                "headRefName": f"agent/claude-code/{n}",
                "headRefOid": sha,
                "independent": False,
                "isDraft": False,
                "number": n,
                "title": f"PR {n}",
            }
            for n, sha in heads.items()
        ],
    }


def test_fleet_heads_reads_every_receipt_shape() -> None:
    assert require_audit.fleet_heads(_fleet({1: HEAD_A})) == {1: HEAD_A}
    assert require_audit.fleet_heads(_pr_fleet_receipt({1: HEAD_A})) == {1: HEAD_A}
    assert require_audit.fleet_heads({"prs": [{"number": 1, "head_sha": HEAD_A}]}) == {1: HEAD_A}


def test_pr_fleet_receipt_same_head_holds_merge(tmp_path: Path) -> None:
    """Regression: a pr_fleet ``headRefOid`` equal to the bound head is same-head, not stale."""
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff()), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_pr_fleet_receipt({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == [1, 2]
    assert receipt["stale_prs"] == []
    assert receipt["reason"] == "same_head_mutation_eligible"


def test_missing_handoff_holds_merge(tmp_path: Path) -> None:
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_A}), root=tmp_path)
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == []
    assert receipt["reason"] == "no_handoff"


def test_explicit_no_audit_required_does_not_hold(tmp_path: Path) -> None:
    handoff = tmp_path / "handoff.json"
    handoff.write_text(json.dumps({"no_audit_required": True}), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG,
        fleet=_fleet({1: HEAD_A}),
        handoff_path=handoff,
        root=tmp_path,
    )
    assert receipt["hold_merge"] is False
    assert receipt["reason"] == "no_audit_required"


def test_same_head_eligible_units_hold_merge(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff()), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == [1, 2]
    assert receipt["reason"] == "same_head_mutation_eligible"
    assert receipt["path"] == str(path)


def test_stale_heads_hold_merge(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff(head=HEAD_A)), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_B, 2: HEAD_B}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == []
    assert receipt["stale_prs"] == [1, 2]
    assert receipt["reason"] == "stale_heads"


def test_secret_shaped_handoff_paths_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff()), encoding="utf-8")
    assert require_audit._is_skipped(tmp_path / ".l9" / "pr" / "bot-credential.json", tmp_path)
    assert require_audit._is_skipped(tmp_path / ".l9" / "pr" / "deploy.pem", tmp_path)
    assert not require_audit._is_skipped(path, tmp_path)


def test_normalize_audit_findings_only_eligible_for_this_pr() -> None:
    findings = normalize_audit_findings(_handoff(), pr=1)
    assert [item["id"] for item in findings] == ["F-1"]
    assert findings[0]["source"] == "audit"
    assert findings[0]["file"] == "ops/1.py"
    skipped = normalize_audit_findings(_handoff(eligible=False), pr=1)
    assert skipped == []


def test_p10_invalid_schema_is_rejected(tmp_path: Path) -> None:
    handoff = tmp_path / "handoff.json"
    doc = _handoff(prs=[1])
    doc["schema_version"] = "l9.pr-audit.remediation-handoff.v1.0"
    handoff.write_text(json.dumps(doc), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG,
        fleet=_fleet({1: HEAD_A}),
        handoff_path=handoff,
        root=tmp_path,
    )
    assert receipt["reason"] == "invalid_schema"
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == []


def test_p10_every_applicable_handoff_is_consumed(tmp_path: Path) -> None:
    first = tmp_path / ".l9" / "pr" / "one" / "remediation-handoff.json"
    second = tmp_path / ".l9" / "pr" / "two" / "remediation-handoff.json"
    first.parent.mkdir(parents=True)
    second.parent.mkdir(parents=True)
    first.write_text(json.dumps(_handoff(prs=[1])), encoding="utf-8")
    second.write_text(json.dumps(_handoff(prs=[2])), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["eligible_prs"] == [1, 2]
    assert {unit["finding_id"] for unit in receipt["eligible_units"]} == {"F-1", "F-2"}
    assert len(receipt["paths"]) == 2
    unit = next(item for item in receipt["eligible_units"] if item["pr"] == 1)
    assert unit["repository"] == REPO_SLUG
    assert unit["head_sha"] == HEAD_A
    assert unit["write_surfaces"] == ["ops/1.py"]


def test_cli_writes_receipt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    fleet_path = tmp_path / "fleet.json"
    fleet_path.write_text(json.dumps(_fleet({1: HEAD_A})), encoding="utf-8")
    handoff = tmp_path / "handoff.json"
    handoff.write_text(json.dumps(_handoff(prs=[1])), encoding="utf-8")
    out = tmp_path / "audit-bind.json"
    rc = require_audit.main(
        [
            "--repo",
            REPO_SLUG,
            "--fleet",
            str(fleet_path),
            "--handoff",
            str(handoff),
            "--output",
            str(out),
        ]
    )
    assert rc == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["hold_merge"] is True
    assert doc["eligible_prs"] == [1]


def _write(tmp_path: Path, doc: dict) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def test_same_head_clean_audit_releases_its_hold(tmp_path: Path) -> None:
    """A completed audit with nothing merge-blocking left is not missing evidence."""
    doc = _handoff()
    doc["work_units"] = []
    _write(tmp_path, doc)
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is False
    assert receipt["reason"] == "audit_clean"
    assert receipt["cleared_prs"] == [1, 2]
    assert receipt["hold_all"] is False


def test_clean_audit_of_a_moved_head_does_not_release(tmp_path: Path) -> None:
    doc = _handoff(head=HEAD_A)
    doc["work_units"] = []
    _write(tmp_path, doc)
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_B, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["stale_prs"] == [1]
    assert receipt["cleared_prs"] == [2]


def test_unmutatable_merge_blocker_holds_its_pr_by_name(tmp_path: Path) -> None:
    doc = _handoff(eligible=False)
    doc["work_units"][0]["merge_blocking"] = True
    doc["work_units"][1]["merge_blocking"] = False
    _write(tmp_path, doc)
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["reason"] == "merge_blocking_findings"
    assert receipt["held_prs"] == [1]
    assert receipt["cleared_prs"] == [2]
    assert receipt["eligible_prs"] == []


def test_handoff_naming_no_open_pr_holds_everything(tmp_path: Path) -> None:
    _write(tmp_path, _handoff(prs=[7]))
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_A}), root=tmp_path)
    assert receipt["hold_merge"] is True
    assert receipt["hold_all"] is True
    assert receipt["reason"] == "no_eligible_units"


def test_current_clean_audit_supersedes_a_stale_packet(tmp_path: Path) -> None:
    """Codex P2 on #2108: an old head-A packet must not hold a PR audited clean at B."""
    old = tmp_path / ".l9" / "pr" / "old" / "remediation-handoff.json"
    new = tmp_path / ".l9" / "pr" / "new" / "remediation-handoff.json"
    old.parent.mkdir(parents=True)
    new.parent.mkdir(parents=True)
    old.write_text(json.dumps(_handoff(head=HEAD_A, prs=[1])), encoding="utf-8")
    clean = _handoff(head=HEAD_B, prs=[1])
    clean["work_units"] = []
    new.write_text(json.dumps(clean), encoding="utf-8")
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_B}), root=tmp_path)
    assert receipt["stale_prs"] == []
    assert receipt["cleared_prs"] == [1]
    assert receipt["hold_merge"] is False
    assert receipt["reason"] == "audit_clean"


def test_same_head_work_outranks_a_same_head_clean_packet(tmp_path: Path) -> None:
    first = tmp_path / ".l9" / "pr" / "a" / "remediation-handoff.json"
    second = tmp_path / ".l9" / "pr" / "b" / "remediation-handoff.json"
    first.parent.mkdir(parents=True)
    second.parent.mkdir(parents=True)
    first.write_text(json.dumps(_handoff(head=HEAD_B, prs=[1])), encoding="utf-8")
    clean = _handoff(head=HEAD_B, prs=[1])
    clean["work_units"] = []
    second.write_text(json.dumps(clean), encoding="utf-8")
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_B}), root=tmp_path)
    assert receipt["eligible_prs"] == [1]
    assert receipt["cleared_prs"] == []
    assert receipt["hold_merge"] is True
