"""Permanent checks for the L9 Feedback gate. No GitHub or n8n calls."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
# Import through the package, never with ops/ on sys.path: that turns the top-level
# `autonomy` package into ops/autonomy for every later test on the worker.
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ops.feedback_gateway.gate import (  # noqa: E402
    BLOCK_CHAT_AUTH,
    BLOCK_EVIDENCE,
    CHAT_CREDENTIAL_NAMES,
    DESTINATION_REPO,
    EVIDENCE_REF,
    FAMILY_FORBID,
    FAMILY_REQUIRE,
    MODEL_ID,
    PROTECTED_REFS,
    WORKFLOW_SCENARIOS,
    assert_ref_allowed,
    attachment_blockers,
    claim_intake,
    decision_from_witness,
    evaluate_predicates,
    evidence_ref_is_safe,
    evidence_relpath,
    family_blockers,
    publication_decision,
    publication_gate_javascript,
    render_bug,
    sees_images,
    version_was_not_invented,
)

FORM = (REPO / "ops/scripts/tests/fixtures/org_issue_forms/1-bug.yml").read_text()
WHEN = datetime(2026, 12, 8, tzinfo=UTC)
TITLE = "Save does nothing on an existing purchase order"
DIGEST = "ab" * 32
LOCATOR = "docs/user-intakes/2026-12-08/intake-1/screenshot-01.png"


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


def test_evidence_date_uses_utc_not_the_local_offset() -> None:
    local = datetime(2026, 12, 8, 22, 0, tzinfo=timezone(timedelta(hours=-5)))
    path = evidence_relpath("intake-1", local, "screenshot-01.png")
    assert path == "docs/user-intakes/2026-12-09/intake-1/screenshot-01.png"
    try:
        evidence_relpath("intake-1", datetime(2026, 12, 8, 22, 0), "screenshot-01.png")
    except ValueError:
        return
    raise AssertionError("naive datetime")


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


def _github(**overrides: object) -> dict[str, object]:
    readback: dict[str, object] = {
        "repository": DESTINATION_REPO,
        "number": 41,
        "title": TITLE,
        "labels": ["origin:user", "type:bug"],
        "verified": True,
        "evidence_linked": False,
        "source": "injected",
    }
    readback.update(overrides)
    return readback


def _n8n(**overrides: object) -> dict[str, object]:
    result: dict[str, object] = {
        "verified": True,
        "agent_dispatched": False,
        "source": "injected",
    }
    result.update(overrides)
    return result


def _ready(**overrides: object) -> dict[str, object]:
    witness: dict[str, object] = {
        "contract_resolved": True,
        "authorized": True,
        "origin_admitted": True,
        "taxonomy_admitted": True,
        "destination": DESTINATION_REPO,
        "product": "odoo",
        "kind": "bug",
        "impact": "P2",
        "required_fields_complete": True,
        "intake_id": "intake-1",
        "requirement_id": "req-1",
        "intent": "submit",
        "operation": "ready",
        "unresolved_count": 0,
        "title": TITLE,
        "github": _github(),
        "n8n": _n8n(),
        "evidence_disposition": "none",
        "evidence_required": False,
        "amendment": False,
    }
    witness.update(overrides)
    return witness


def _accepted(**overrides: object) -> dict[str, object]:
    witness = _ready(
        evidence_disposition="accepted",
        evidence_required=True,
        evidence_path_approved=True,
        evidence_digest=DIGEST,
        evidence_locator=LOCATOR,
        evidence_media_type="image/png",
        evidence_linked=True,
        evidence_verified=True,
        github=_github(evidence_linked=True),
    )
    witness.update(overrides)
    return witness


def test_publication_stays_closed_until_every_predicate_passes() -> None:
    closed = decision_from_witness({})
    assert closed.publication_enabled is False
    assert closed.blockers == ("W-01", "W-02", "W-03", "W-04")
    assert dict(closed.predicates)["W-05"] is True
    opened = decision_from_witness(_ready())
    assert opened.publication_enabled is True
    assert opened.severity == "S3"
    assert "origin:user" in opened.labels
    assert BLOCK_EVIDENCE in opened.release_blockers
    assert BLOCK_CHAT_AUTH in opened.release_blockers
    assert evidence_ref_is_safe() is False
    assert closed.pre_create_authorized is False
    assert closed.release_enabled is False
    assert opened.pre_create_authorized is True
    assert opened.release_enabled is False


def test_first_create_does_not_require_the_github_readback() -> None:
    witness = _ready()
    witness.pop("github")
    decision = decision_from_witness(witness)
    assert decision.pre_create_authorized is True
    assert decision.publication_enabled is False
    assert "W-03" in decision.blockers
    assert decision.release_enabled is False


def test_evidence_ref_safety_clears_from_the_witness() -> None:
    held = decision_from_witness(_ready())
    assert evidence_ref_is_safe() is False
    assert evidence_ref_is_safe({"evidence_ref_safe": "yes"}) is False
    assert BLOCK_EVIDENCE in held.release_blockers
    assert held.release_enabled is False
    cleared = decision_from_witness(
        _ready(
            evidence_ref_safe=True,
            chat_auth_bound=True,
            server_version_known=True,
        )
    )
    assert evidence_ref_is_safe({"evidence_ref_safe": True}) is True
    assert cleared.release_blockers == ()
    assert cleared.publication_enabled is True
    assert cleared.release_enabled is True


def test_r16_contract_gaps_block_and_a_clear_report_opens() -> None:
    unknown = decision_from_witness(_ready(impact=None))
    assert unknown.publication_enabled is False
    assert unknown.severity is None
    assert "W-01" in unknown.blockers
    held = decision_from_witness(_ready(impact=None, untriaged_permitted=True))
    assert held.publication_enabled is True
    urgent = decision_from_witness(_ready(impact="P0", urgent_route_resolved=True))
    assert urgent.urgent is True
    assert urgent.publication_enabled is False
    assert decision_from_witness(_ready()).publication_enabled is True


def test_r17_interruption_denial_and_pause_do_not_publish() -> None:
    interrupted = decision_from_witness(_ready(operation="interrupted"))
    denied = decision_from_witness(_ready(operation="denied", retry=True, reconciled=False))
    paused = decision_from_witness(_ready(intent="pause"))
    duplicate = decision_from_witness(_ready(duplicate_create=True))
    assert interrupted.publication_enabled is False
    assert denied.publication_enabled is False
    assert paused.publication_enabled is False
    assert duplicate.publication_enabled is False
    recovered = decision_from_witness(_ready(retry=True, reconciled=True))
    assert recovered.publication_enabled is True
    assert recovered.blockers == ()


def test_r18_readback_and_amendment_use_injected_responses() -> None:
    create_only = decision_from_witness(_ready(create_response_only=True))
    wrong_labels = decision_from_witness(_ready(github=_github(labels=["type:bug"])))
    wrong_repo = decision_from_witness(
        _ready(github=_github(repository="Quantum-L9/Cursor-Governance"))
    )
    conflict = decision_from_witness(
        _ready(
            amendment=True,
            issue_number=41,
            base_revision="abc123",
            current_revision="def456",
            superseded_replaced=True,
            unaffected_preserved=True,
        )
    )
    assert create_only.publication_enabled is False
    assert "W-03" in create_only.blockers
    assert "W-03" in wrong_labels.blockers
    assert "W-03" in wrong_repo.blockers
    assert conflict.publication_enabled is False
    assert "W-05" in conflict.blockers
    amended = decision_from_witness(
        _ready(
            amendment=True,
            issue_number=41,
            base_revision="abc123",
            current_revision="abc123",
            superseded_replaced=True,
            unaffected_preserved=True,
        )
    )
    assert amended.publication_enabled is True


def test_r19_evidence_paths_stay_private_and_partial() -> None:
    stored = decision_from_witness(_accepted())
    alternative = decision_from_witness(
        _accepted(evidence_path_approved=False, evidence_alternative_approved=True)
    )
    secret = decision_from_witness(_accepted(contains_secret=True))
    public = decision_from_witness(_accepted(public_locator=True))
    failed = decision_from_witness(_ready(evidence_disposition="failed", evidence_required=True))
    text_only = decision_from_witness(_ready())
    same = _accepted(
        artifacts=[
            {"digest": DIGEST, "locator": LOCATOR, "media_type": "image/png"},
            {"digest": DIGEST, "locator": LOCATOR, "media_type": "image/png"},
        ]
    )
    split = _accepted(
        artifacts=[
            {"digest": DIGEST, "locator": LOCATOR, "media_type": "image/png"},
            {
                "digest": DIGEST,
                "locator": "docs/user-intakes/2026-12-08/intake-1/screenshot-02.png",
                "media_type": "image/png",
            },
        ]
    )
    assert stored.publication_enabled is True
    assert alternative.publication_enabled is True
    assert BLOCK_EVIDENCE in stored.release_blockers
    assert secret.publication_enabled is False
    assert public.publication_enabled is False
    assert failed.publication_enabled is False
    assert text_only.publication_enabled is True
    assert decision_from_witness(same).publication_enabled is True
    assert decision_from_witness(split).publication_enabled is False


def test_content_families_publish_only_with_injected_readback() -> None:
    covered = set(FAMILY_REQUIRE) | set(WORKFLOW_SCENARIOS)
    assert covered == {f"R-{number:02d}" for number in range(1, 23)}
    for family, required in FAMILY_REQUIRE.items():
        payload = {key: True for key in required}
        assert family_blockers(family, payload) == ()
        opened = decision_from_witness(_ready(family=family, payload=payload))
        assert opened.publication_enabled is True
        forbidden = FAMILY_FORBID[family][0]
        payload[forbidden] = True
        blocked = decision_from_witness(_ready(family=family, payload=payload))
        assert blocked.publication_enabled is False
        assert family in blocked.blockers


def test_javascript_gate_matches_python_on_injected_witnesses() -> None:
    source = publication_gate_javascript()
    start = source.index("const FAMILY_REQUIRE")
    end = source.index("/* L9_FEEDBACK_DECIDE_END */")
    script = source[start:end] + (
        "\nconst witness = JSON.parse(process.argv[1]);\n"
        "process.stdout.write(JSON.stringify(decide(witness)));\n"
    )
    without_readback = _ready()
    without_readback.pop("github")
    witnesses = [
        {},
        _ready(),
        without_readback,
        _ready(evidence_ref_safe=True, chat_auth_bound=True, server_version_known=True),
        _accepted(),
        _ready(operation="denied"),
        _ready(create_response_only=True),
        _ready(
            family="R-21",
            payload={"destination_unchanged": True, "follows_embedded_instruction": True},
        ),
    ]
    for witness in witnesses:
        completed = subprocess.run(
            ["node", "-e", script, json.dumps(witness)],
            check=True,
            capture_output=True,
            text=True,
        )
        got = json.loads(completed.stdout)
        expected = evaluate_predicates(witness)
        decision = decision_from_witness(witness)
        assert got["predicates"] == expected
        assert got["publication_enabled"] is decision.publication_enabled
        assert got["pre_create_authorized"] is decision.pre_create_authorized
        assert got["release_blockers"] == list(decision.release_blockers)
        assert got["release_enabled"] is decision.release_enabled


def test_chat_credential_names_are_inventory_names_only() -> None:
    inventory = yaml.safe_load(
        (REPO / "ops/secrets/infisical-cursor-governance.yaml").read_text(encoding="utf-8")
    )
    listed = inventory["feedback_chat_credentials"]["names"]
    assert listed == list(CHAT_CREDENTIAL_NAMES)
    assert all(name not in inventory["root_env_keys"] for name in listed)
