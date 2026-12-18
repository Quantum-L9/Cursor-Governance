"""Plan reconciliation (FP-1 S6): verified evidence in, nothing authoritative out."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import strategic_reconcile  # noqa: E402

PROJECTION = (
    REPO
    / "generated/governance/strategic_planning_context/projections"
    / "strategic_planning_episode_schema.projection.json"
)
MERGE = "6067eef5147649605b66a5136b0318c84c37e1d2"
HEAD = "4df554dde8db14876af7ce7cfb26f8db3ad8ba92"


def pull(**overrides: Any) -> dict[str, Any]:
    """The fields GET /repos/{o}/{r}/pulls/{n} returned for Cursor-Governance#2122."""
    record: dict[str, Any] = {
        "number": 2122,
        "merged": True,
        "merged_at": "2026-12-14T12:51:11Z",
        "merge_commit_sha": MERGE,
        "head": {"sha": HEAD},
        "base": {"ref": "main"},
    }
    record.update(overrides)
    return record


def test_merged_pr_becomes_a_schema_shaped_trigger_source() -> None:
    out = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    source = out["trigger_source"]
    assert source["ref"] == f"pr:Quantum-L9/Cursor-Governance#2122@{HEAD}"
    assert source["change_ref"] == f"commit:Quantum-L9/Cursor-Governance@{MERGE}"
    fields = json.loads(PROJECTION.read_text("utf-8"))["payload"]["properties"]["trigger_sources"]
    item = fields["items"]
    assert set(item["required"]) <= set(source)
    assert set(source) <= set(item["fields"])


def test_digest_is_reproducible_from_the_printed_evidence() -> None:
    out = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    canonical = json.dumps(out["evidence"], sort_keys=True, separators=(",", ":")).encode()
    assert out["trigger_source"]["digest"] == "sha256:" + hashlib.sha256(canonical).hexdigest()
    assert "grants no authority" in out["claim"]


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"merged": False}, "NOT_MERGED"),
        ({"merged": None}, "NOT_MERGED"),
        ({"merge_commit_sha": None}, "MERGE_SHA_INVALID"),
        ({"merge_commit_sha": "abc"}, "MERGE_SHA_INVALID"),
        ({"head": {"sha": "short"}}, "HEAD_SHA_INVALID"),
        ({"head": None}, "HEAD_SHA_INVALID"),
        ({"number": True}, "PR_NUMBER_INVALID"),
        ({"number": 0}, "PR_NUMBER_INVALID"),
    ],
)
def test_unverified_outcomes_are_refused(overrides: dict[str, Any], reason: str) -> None:
    with pytest.raises(strategic_reconcile.Refused, match=reason):
        strategic_reconcile.trigger_source(pull(**overrides), "Quantum-L9/Cursor-Governance")


def test_bad_repo_or_non_object_evidence_is_refused() -> None:
    with pytest.raises(strategic_reconcile.Refused, match="REPO_INVALID"):
        strategic_reconcile.trigger_source(pull(), "not a repo")
    with pytest.raises(strategic_reconcile.Refused, match="EVIDENCE_NOT_AN_OBJECT"):
        strategic_reconcile.trigger_source(None, "Quantum-L9/Cursor-Governance")


def test_episode_refuses_and_names_every_missing_input() -> None:
    verdict = strategic_reconcile.episode_refusal(None, [])
    assert verdict["status"] == "REFUSED"
    assert verdict["authority_effect"] == "none"
    assert verdict["reasons"] == [
        "NO_TRIGGER_SOURCES",
        "PLAN_REVISION_ABSENT",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_episode_still_refuses_with_a_revision_and_triggers() -> None:
    verdict = strategic_reconcile.episode_refusal({"schema": "x"}, [{"trigger_source": {}}])
    assert verdict["status"] == "REFUSED"
    assert "PLAN_REVISION_ABSENT" not in verdict["reasons"]
    assert "EPISODE_DIGEST_RULE_UNDECLARED" in verdict["reasons"]


def test_episode_counts_only_valid_trigger_outputs() -> None:
    valid = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    verdict = strategic_reconcile.episode_refusal(None, [valid, {"not": "a trigger"}, [1, 2]])
    assert verdict["trigger_sources_accepted"] == 1
    assert "NO_TRIGGER_SOURCES" not in verdict["reasons"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t: t["trigger_source"].__setitem__("digest", "sha256:" + "0" * 64),
        lambda t: t["trigger_source"].__setitem__("ref", "pr:Other/repo#1@" + "a" * 40),
        lambda t: t["trigger_source"].__setitem__("change_ref", "commit:x@" + "b" * 40),
        lambda t: t["evidence"].__setitem__("merged", False),
        lambda t: t.pop("evidence"),
    ],
)
def test_episode_does_not_count_a_tampered_or_partial_trigger(mutate: Any) -> None:
    trigger = json.loads(
        json.dumps(strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance"))
    )
    mutate(trigger)
    verdict = strategic_reconcile.episode_refusal(None, [trigger])
    assert verdict["trigger_sources_accepted"] == 0
    assert "NO_TRIGGER_SOURCES" in verdict["reasons"]


def test_episode_schema_still_requires_what_the_refusal_names() -> None:
    """If Foundation declares these sources, this test tells the refusal to change."""
    required = json.loads(PROJECTION.read_text("utf-8"))["payload"]["required"]
    for field in ("plan_revision_ref", "current_meta_view", "episode_digest"):
        assert field in required


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    evidence = tmp_path / "pr.json"
    evidence.write_text(json.dumps(pull()), "utf-8")
    assert (
        strategic_reconcile.main(
            ["trigger", "--repo", "Quantum-L9/Cursor-Governance", "--evidence", str(evidence)]
        )
        == 0
    )
    trigger = tmp_path / "trigger.json"
    trigger.write_text(capsys.readouterr().out, "utf-8")
    assert strategic_reconcile.main(["episode", "--trigger", str(trigger)]) == 1
    assert "PLAN_REVISION_ABSENT" in json.loads(capsys.readouterr().out)["reasons"]
    evidence.write_text(json.dumps(pull(merged=False)), "utf-8")
    assert (
        strategic_reconcile.main(
            ["trigger", "--repo", "Quantum-L9/Cursor-Governance", "--evidence", str(evidence)]
        )
        == 1
    )
    capsys.readouterr()
