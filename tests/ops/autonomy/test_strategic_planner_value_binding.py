"""Strategic Value v2: the binding, the produced bundle, the skill's V2 lock and CI agree.

Campaign STRATEGIC-PLANNER-ACTIVATION-01 migrates the Strategic Planner's numerical Strategic
Value context from ``l9.projection/strategic-planner-value@1`` (Quantum-L9/.github v3.32.0) to
``@2`` (v3.55.0, ADR-046). This module holds what must stay true for that migration:

* every coordinate the binding and the skill's V2 lock carry equals what the producer wrote
  into ``generated/governance/strategic_planner_value/bundle.lock.json`` (nothing is typed);
* the projection is a per-task conditional input, never a planner-mode selection;
* the V1 protections survive in the produced V2 bytes, and the V1 lock stays as it was;
* the producer registry and both CI workflows know the bundle.

The bundle is read as committed data. Nothing here produces, repairs or re-digests it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "tools" / "authority"))

import planner_mode  # noqa: E402
import produce_projection_bundle  # noqa: E402

PROFILE = "l9.projection/strategic-planner-value@2"
COMPOSITION = "l9.compose/strategic-planner-value@2"
BINDING = REPO / "governance/projection-bindings/strategic-planner-value.yaml"
BUNDLE = REPO / "generated/governance/strategic_planner_value"
SKILL = REPO / "skills/l9-strategic-plan"
V2_LOCK = SKILL / "references/strategic-value-admission-lock.v2.json"
V1_LOCK = SKILL / "references/strategic-value-admission-lock.json"
SOURCE_CLASSES = [
    "strategic_value_model",
    "vocabulary",
    "invariants",
    "contracts",
    "authority_model",
]
# The twelve invariants strategic-planner-value@1 selected by id (Quantum-L9/.github
# semantics/projection_profiles.yaml, unchanged from v3.32.0 through 218057b0). @2 selects by
# reference_closure instead; every one of these must still be in its projection.
V1_INVARIANTS = {
    "L9-ASSURANCE-001",
    "L9-AUTH-001",
    "L9-AUTH-002",
    "L9-COORD-001",
    "L9-EVIDENCE-001",
    "L9-HARD-001",
    "L9-PROJECTION-001",
    "L9-PROV-001",
    "L9-STRATEGY-001",
    "L9-SV-001",
    "L9-SV-002",
    "L9-UNKNOWN-001",
}
# The two authority paths among the fourteen predecessor migration selections
# (skills/l9-strategic-plan/references/l9-consumer-binding.md).
PREDECESSOR_AUTHORITY_PATHS = ("strategic_authority", "strategic_cognition_authority")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
SHA = re.compile(r"^[0-9a-f]{40}$")


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _binding() -> dict[str, Any]:
    return yaml.safe_load(BINDING.read_text(encoding="utf-8"))


def _bundle_lock() -> dict[str, Any]:
    return _json(BUNDLE / "bundle.lock.json")


def _payload(source_class: str) -> dict[str, Any]:
    return _json(BUNDLE / f"projections/{source_class}.projection.json")["payload"]


# --- the binding and the skill lock carry the producer's coordinates, none typed ------------


def test_binding_pins_equal_the_produced_bundle_lock() -> None:
    pins = _binding()["input"]["authority"]
    lock = _bundle_lock()
    assert lock["projection_profile"] == {
        "ref": pins["projection_profile_ref"],
        "digest": pins["projection_profile_digest"],
    }
    assert lock["composition_profile"] == {
        "ref": pins["composition_profile_ref"],
        "digest": pins["composition_profile_digest"],
    }
    assert (pins["projection_profile_ref"], pins["composition_profile_ref"]) == (
        PROFILE,
        COMPOSITION,
    )
    assert [c["source_class"] for c in lock["components"]] == pins["expected_source_classes"]
    assert pins["expected_source_classes"] == SOURCE_CLASSES
    assert lock["authority"]["repository"] == pins["repository"] == "Quantum-L9/.github"


def test_binding_decisions_admit_exactly_the_bound_digests() -> None:
    binding = _binding()
    pins = binding["input"]["authority"]
    decisions = {d["candidate_ref"]: d for d in binding["admission"]["decisions"]}
    assert set(decisions) == {PROFILE, COMPOSITION}
    assert decisions[PROFILE]["candidate_digest"] == pins["projection_profile_digest"]
    assert decisions[COMPOSITION]["candidate_digest"] == pins["composition_profile_digest"]
    for record in decisions.values():
        assert record["decision"] == "admit"
        assert SHA.match(record["admitted_revision"])
        # One admission record upstream (ADR-046); the consumer authors none.
        assert record["authority_ref"].count("Quantum-L9/.github ADR-") == 1
        assert "Quantum-L9/.github ADR-046" in record["authority_ref"]


def test_skill_v2_lock_is_the_produced_bundle_lock_field_for_field() -> None:
    """PLANNER-SUCC-PRESTAGE section 4a step 3: every value is copied from bundle.lock.json."""
    lock = _json(V2_LOCK)
    produced = _bundle_lock()
    assert lock["producer_projection_digests"] == {
        c["source_class"]: c["projection_digest"] for c in produced["components"]
    }
    assert lock["producer_composition_digest"] == produced["composed"]["composition_digest"]
    assert lock["producer_compiler_revision"] == produced["producer"]["revision"]
    assert lock["admission_revision"] == produced["authority"]["revision"]
    assert lock["projection_profile"] == produced["projection_profile"]["ref"] == PROFILE
    assert lock["projection_profile_digest"] == produced["projection_profile"]["digest"]
    assert lock["composition_profile"] == produced["composition_profile"]["ref"] == COMPOSITION
    assert lock["composition_profile_digest"] == produced["composition_profile"]["digest"]
    assert sorted(lock["required_source_classes"]) == sorted(SOURCE_CLASSES)
    assert not lock["status"].startswith("pending")
    assert "generated/governance/strategic_planner_value/bundle.lock.json" in lock["evidence_paths"]
    for digest in (
        *lock["producer_projection_digests"].values(),
        lock["producer_composition_digest"],
    ):
        assert DIGEST.match(digest)


def test_the_downstream_rung_is_recorded_as_unknown_never_as_passed() -> None:
    """Foundation's DOWNSTREAM_USABLE rung has no record for this subject; nothing claims it."""
    for record in _binding()["admission"]["decisions"]:
        authority_ref = record["authority_ref"]
        assert "Downstream rung (DOWNSTREAM_USABLE" in authority_ref
        assert "not on record at .github a30754a; UNKNOWN" in authority_ref
        assert "PASS" not in authority_ref
    lock = _json(V2_LOCK)
    assert "qualified" not in lock["status"]
    assert lock["status"] == (
        "admitted_source_digests_from_unattested_producer_run_not_consumer_binding"
    )
    limitations = " ".join(lock["limitations"])
    assert "caller_asserted" in limitations
    assert "No trusted replay attestation" in limitations
    assert "DOWNSTREAM_USABLE" in limitations and "UNKNOWN" in limitations
    # The lock's statement about the producer run is the bundle lock's own.
    assert _bundle_lock()["producer"]["revision_basis"] == "caller_asserted"


def test_the_request_template_names_the_producer_bundle_lock() -> None:
    template = _json(SKILL / "references/strategic-value-binding-manifest.template.json")
    assert template["schema"] == "l9.planner-strategic-value-binding-request/v2"
    assert template["bundle_lock_path"].startswith("REPLACE")


def test_v1_lock_is_kept_byte_for_byte_for_historical_replay() -> None:
    """V1 is historical replay only; its lock is not edited, moved or re-pointed."""
    assert (
        hashlib.sha256(V1_LOCK.read_bytes()).hexdigest()
        == "afb1ae8ffd61461fdd19d87792bf85c9d5386cc2fd3b237dece95fee69918e95"
    )
    v1 = _json(V1_LOCK)
    assert v1["release"] == "v3.32.0"
    assert v1["projection_profile"] == "l9.projection/strategic-planner-value@1"
    assert _json(V2_LOCK)["historical_predecessor_lock"] == (
        "references/strategic-value-admission-lock.json"
    )


# --- conditional, never a mode selection, never a V1 fallback --------------------------------


def test_the_projection_is_a_per_task_input_not_a_planner_selection() -> None:
    binding = _binding()
    condition = binding["load_condition"]
    assert "planner_mode_task_requirement" in condition["when"]
    # A mode that does not select a projection is never named as loading it.
    assert not [w for w in condition["when"] if w.endswith("_mode_active")]
    assert condition["repository_presence_alone_loads"] is False
    assert "verifier.status == ADMITTED_AND_CURRENT (mode admitted)" in condition["requires_all"]
    selected = {e["ref"] for e in planner_mode.MODE.load_contract()["selection"]["projections"]}
    assert PROFILE not in selected
    assert binding["input"]["authority"]["projection_profile_consumer"] == "strategic-planner"


def test_the_binding_forbids_every_substitute_for_a_blocked_bundle() -> None:
    fallback = _binding()["failure_behavior"]["fallback"]
    assert fallback == {
        "partial_bundle": "forbidden",
        "historical_v1_profile_as_current_law": "forbidden",
        "model_reconstruction_from_memory_or_repository_reads": "forbidden",
    }
    assert "numerical_scoring_or_weighting" in _binding()["forbidden_duplication"]


# --- the V1 protections survive in the produced V2 bytes --------------------------------------


def test_v2_keeps_every_invariant_v1_selected() -> None:
    produced = {i["id"] for i in _payload("invariants")["invariants"]}
    assert V1_INVARIANTS <= produced, sorted(V1_INVARIANTS - produced)
    # The law-creep guard: L9-SV-001 and L9-SV-002 are the only Strategic Value invariants.
    assert {i for i in produced if i.startswith("L9-SV-")} == {"L9-SV-001", "L9-SV-002"}


def test_v2_keeps_the_two_predecessor_authority_selections() -> None:
    authority = _payload("authority_model")
    for path in PREDECESSOR_AUTHORITY_PATHS:
        assert authority.get(path), path


def test_v2_keeps_the_model_contract_and_claim_gate() -> None:
    model = _payload("strategic_value_model")
    assert model["artifact_id"] == "l9.strategic.value@1"
    assert model["identity"]["assessment_contract_ref"] == (
        "l9.contract/strategic-value-assessment@1"
    )
    assert model["assessment_applicability"]["claim_gate"] == (
        "applies_only_to_assessments_asserting_objective_relative_quantitative_strategic_value"
    )
    contracts = {c["id"] for c in _payload("contracts")["contracts"]}
    assert "l9.contract/strategic-value-assessment@1" in contracts


def test_composed_view_carries_exactly_the_five_source_namespaces() -> None:
    composed = _json(BUNDLE / "composed.json")
    assert sorted(composed["payload"]) == sorted(SOURCE_CLASSES)
    assert [c["source_class"] for c in composed["components"]] == SOURCE_CLASSES
    assert composed["composition_profile"]["ref"] == COMPOSITION


def test_every_receipt_is_a_complete_pass_at_the_bundle_revision() -> None:
    revision = _bundle_lock()["authority"]["revision"]
    receipts = sorted((BUNDLE / "receipts").glob("*.receipt.json"))
    assert [p.name.removesuffix(".receipt.json") for p in receipts] == sorted(
        [*SOURCE_CLASSES, "composed"]
    )
    for path in receipts:
        receipt = _json(path)
        assert receipt["result"] == "pass", path.name
        basis = receipt["verification_basis"]
        assert basis["coverage"] == "complete", path.name
        assert not basis.get("unresolved_criteria"), path.name
        assert receipt["governing_coordinates"]["revision"] == revision, path.name


def test_the_shared_verifier_accepts_the_committed_bundle_structurally() -> None:
    """Candidate mode, no authority checkout: BUNDLE_VERIFIED (exit 5) and never more.

    Admission (ADMITTED_AND_CURRENT) needs the Quantum-L9/.github checkout and is CI's
    l9-projection-bundle-verify job and planner mode's own run, not this test.
    """
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "skills/l9-global-architect/scripts/verify_architecture_intelligence.py"),
            "--binding",
            str(BINDING),
            "--mode",
            "candidate",
        ],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    report = json.loads(proc.stdout)
    assert (proc.returncode, report["status"]) == (5, "BUNDLE_VERIFIED"), report
    slot = report["architecture_intelligence"]
    assert slot["authoritative"] is False
    assert slot["projection_profile"]["ref"] == PROFILE


# --- producer registry and CI ----------------------------------------------------------------


def test_the_producer_registers_the_bundle_where_the_binding_reads_it() -> None:
    registered = produce_projection_bundle.BUNDLES[PROFILE]
    binding = _binding()
    assert registered["composition_profile"] == COMPOSITION
    assert registered["output"] == Path(binding["input"]["bundle"]["path"])
    assert "l9.projection/strategic-planner-value@1" not in produce_projection_bundle.BUNDLES


def test_both_workflows_verify_and_replay_the_bundle() -> None:
    workflows = REPO / ".github/workflows"
    trusted = yaml.safe_load((workflows / "l9-projection-bundle-trusted-replay.yml").read_text())
    replayed = {
        row["bundle"]: row["profile"]
        for row in trusted["jobs"]["replay"]["strategy"]["matrix"]["include"]
    }
    assert replayed["strategic_planner_value"] == PROFILE
    assert "strategic_planner_value" in trusted["jobs"]["status"]["strategy"]["matrix"]["bundle"]
    verify_text = (workflows / "l9-projection-bundle-verify.yml").read_text()
    verify = yaml.safe_load(verify_text)
    (job,) = [
        j
        for j in verify["jobs"].values()
        if "strategic_planning_context"
        in (j.get("strategy", {}).get("matrix", {}).get("bundle") or [])
    ]
    assert "strategic_planner_value" in job["strategy"]["matrix"]["bundle"]
    # The binding-parameterized adapter steps (candidate and admitted) and the authority-main
    # checkout each gate on the bundle name; the sibling role projection is in the same three.
    sibling = "matrix.bundle == 'strategic_planning_context'"
    ours = "matrix.bundle == 'strategic_planner_value'"
    gated = [line for line in verify_text.splitlines() if sibling in line]
    assert len(gated) == 3
    assert all(ours in line for line in gated)
    path_filter = '"generated/governance/strategic_planner_value/**"'
    for name in ("l9-projection-bundle-verify.yml", "l9-projection-bundle-trusted-replay.yml"):
        assert (workflows / name).read_text().count(path_filter) == 2, name
