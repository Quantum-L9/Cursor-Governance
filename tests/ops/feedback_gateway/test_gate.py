"""Permanent checks for the L9 Feedback gate. No GitHub or n8n calls."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops"))

from feedback_gateway.gate import (  # noqa: E402
    BLOCK_CHAT_AUTH,
    BLOCK_EVIDENCE,
    BLOCK_ORIGIN,
    BLOCK_SERVER,
    CHAT_BASIC_USER,
    DESTINATION_REPO,
    EVIDENCE_REF,
    MODEL_ID,
    PROTECTED_REFS,
    assert_ref_allowed,
    attachment_blockers,
    claim_intake,
    evidence_ref_is_safe,
    evidence_relpath,
    publication_decision,
    render_bug,
    sees_images,
    version_was_not_invented,
    workflow_blockers,
)

FORM = (REPO / "ops/scripts/tests/fixtures/org_issue_forms/1-bug.yml").read_text()
WORKFLOW = REPO / "docs/campaigns/12-07-26/L9-Feedback-Gateway-Spec-v1.4/workflow.json"
WHEN = datetime(2026, 12, 8, tzinfo=UTC)


def test_model_slot_is_the_vision_model() -> None:
    assert MODEL_ID == "deepseek-flash"
    assert sees_images("deepseek-flash")
    assert not sees_images("deepseek-v4-pro")


def test_deployment_refs_are_refused() -> None:
    for ref in ("Staging", "Production", "Development"):
        try:
            assert_ref_allowed(ref)
        except ValueError:
            continue
        raise AssertionError(ref)
    assert PROTECTED_REFS == frozenset({"Staging", "Production", "Development"})
    assert EVIDENCE_REF not in PROTECTED_REFS
    assert evidence_ref_is_safe() is False


def test_evidence_path_is_frozen_and_safe() -> None:
    path = evidence_relpath("intake-1", WHEN, "screenshot-01.png")
    assert path == "docs/user-intakes/2026-12-08/intake-1/screenshot-01.png"
    for bad in ("../screenshot-01.png", "screenshot-01.gif", "a/screenshot-01.png"):
        try:
            evidence_relpath("intake-1", WHEN, bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_unsafe_attachments_are_rejected() -> None:
    assert attachment_blockers("image/gif", 100, "screenshot-01.png")
    assert attachment_blockers("image/png", 0, "screenshot-01.png")
    assert attachment_blockers("image/png", 100, "../screenshot-01.png")
    assert attachment_blockers("image/jpeg", 100, "screenshot-01.jpg") == ()


def test_unknown_impact_is_not_p3_and_version_is_not_invented() -> None:
    decision = publication_decision(kind="bug", impact=None, product="Odoo")
    assert decision.publication_enabled is False
    assert decision.severity is None
    rendered = render_bug(
        FORM,
        title="Save does nothing on an existing purchase order",
        problem="Save does nothing when an existing purchase order is edited.",
        evidence="The employee saw no error. New orders still save.",
        impact=None,
    )
    assert "severity" in rendered.missing_required
    assert version_was_not_invented(rendered.body)
    assert "origin:user" not in rendered.labels


def test_known_impact_maps_onto_the_form_without_opening_publication() -> None:
    decision = publication_decision(kind="bug", impact="P2", product="odoo")
    assert decision.severity == "S3"
    assert decision.labels == ("sev:S3", "priority:P2")
    assert decision.publication_enabled is False
    rendered = render_bug(
        FORM,
        title="Save does nothing on an existing purchase order",
        problem="Save does nothing when an existing purchase order is edited.",
        evidence="The employee saw no error. New orders still save.",
        impact="P2",
    )
    assert rendered.missing_required == ["environment", "done"]
    assert "S3 — degraded, workaround exists" in rendered.body
    assert version_was_not_invented(rendered.body)
    assert "### Done when\n\n_No response_" in rendered.body


def test_p0_and_improvement_and_other_products_stay_closed() -> None:
    urgent = publication_decision(kind="bug", impact="P0", product="odoo")
    assert urgent.urgent is True
    assert urgent.publication_enabled is False
    improvement = publication_decision(kind="improvement", impact=None, product="odoo")
    assert any("improvement" in item for item in improvement.blockers)
    other = publication_decision(kind="bug", impact="P3", product="website")
    assert any("outside" in item for item in other.blockers)


def test_retry_reuses_one_intake_slot() -> None:
    ledger: dict[str, dict[str, object]] = {}
    first = claim_intake(ledger, "intake-1")
    ledger["intake-1"]["issue_number"] = 41
    second = claim_intake(ledger, "intake-1")
    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert second["issue_number"] == 41
    assert len(ledger) == 1


def test_workflow_export_carries_the_same_blockers() -> None:
    document = json.loads(WORKFLOW.read_text())
    gate = next(node for node in document["nodes"] if node["name"] == "Publication gate")
    source = gate["parameters"]["jsCode"]
    for blocker in workflow_blockers():
        assert blocker in source
    assert "publication_enabled: false" in source
    model = next(node for node in document["nodes"] if node["name"] == "Language model")
    assert model["parameters"]["model"]["value"] == MODEL_ID
    assert document["active"] is False
    assert DESTINATION_REPO == "cryptoxdog/IB-Odoo_19"
    assert CHAT_BASIC_USER == "l9-feedback"
    assert BLOCK_ORIGIN in source
    assert BLOCK_EVIDENCE in source
    assert BLOCK_CHAT_AUTH in source
    assert BLOCK_SERVER in source
