"""W1-3 (FACTORY-RELIABILITY-01), compiler half: no convergence without acceptance.

Witness REL20-NOTES (CG #1711): a PEC run converged 2/2 tasks while failing both
spec acceptance criteria (DELTA.md had no class column; RELEASE-NOTES.md had no
`Authority revision:` line). Acceptance was prose that nothing checked: verify
decides CONVERGED from command validations only (`inspection` yields a reading,
not a verdict), and compile carried acceptance verbatim, bound to nothing; with
no validation declared it kept only `acceptance[0]` and dropped the rest.

Compile now refuses, closed, any acceptance criterion of a writing task that is
not bound through `acceptance[].validation_ids` to a command validation of the
same task (CTO ANSWER W1-3: refuse, do not warn). The binding is carried into the
Task Card so verify can evaluate each criterion. A read-only task keeps every
criterion: none is dropped.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CCS = _load(
    "compile_campaign_source_acceptance_binding", PE_ROOT / "scripts/compile_campaign_source.py"
)


def _template() -> dict[str, Any]:
    return yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))


def _writing_task(src: dict[str, Any]) -> dict[str, Any]:
    task = src["tasks"][0]
    assert task["authorization_ceiling"]["local_write"] is True
    return task


def _preflight(src: dict[str, Any]) -> list[str]:
    return CCS.preflight_campaign_source_document(src, target_trees=None)


def test_the_template_binds_every_criterion_and_passes() -> None:
    src = _template()
    task = _writing_task(src)
    assert all(row.get("validation_ids") for row in task["acceptance"])
    _preflight(src)


def test_an_unbound_criterion_of_a_writing_task_is_refused_by_name() -> None:
    src = _template()
    row = _writing_task(src)["acceptance"][0]
    row.pop("validation_ids", None)
    with pytest.raises(CCS.CompileError) as raised:
        _preflight(src)
    message = str(raised.value)
    assert "TASK-001" in message and row["id"] in message and "validation_ids" in message


def test_the_rel20_notes_witness_is_refused() -> None:
    """A green suite command plus prose criteria is exactly what converged wrongly."""
    src = _template()
    task = _writing_task(src)
    task["validation"] = [
        {
            "id": "VAL-001",
            "method": "command",
            "command_or_inspection": "make test-fast",
            "environment": "repo_local",
            "expected_result": "PASS",
        }
    ]
    task["acceptance"] = [
        {
            "id": "AC-001",
            "statement": "DELTA.md lists every commit with a class column.",
            "required_evidence_types": ["inspection"],
        },
        {
            "id": "AC-002",
            "statement": "RELEASE-NOTES.md carries an `Authority revision:` line.",
            "required_evidence_types": ["inspection"],
        },
    ]
    with pytest.raises(CCS.CompileError) as raised:
        _preflight(src)
    assert "AC-001" in str(raised.value) and "AC-002" in str(raised.value)


def test_a_binding_to_an_unknown_validation_is_refused() -> None:
    src = _template()
    _writing_task(src)["acceptance"][0]["validation_ids"] = ["VAL-404"]
    with pytest.raises(CCS.CompileError, match="VAL-404"):
        _preflight(src)


def test_a_binding_to_an_inspection_is_refused() -> None:
    src = _template()
    task = _writing_task(src)
    task["validation"].append(
        {
            "id": "VAL-002",
            "method": "inspection",
            "command_or_inspection": "Read the deliverable.",
            "environment": "repo_local",
            "expected_result": "PASS",
        }
    )
    task["acceptance"][0]["validation_ids"] = ["VAL-002"]
    with pytest.raises(CCS.CompileError, match="VAL-002"):
        _preflight(src)


def test_a_writing_task_with_no_validation_cannot_satisfy_acceptance() -> None:
    src = _template()
    task = _writing_task(src)
    task["validation"] = []
    task["acceptance"][0].pop("validation_ids", None)
    with pytest.raises(CCS.CompileError, match="validation_ids"):
        _preflight(src)


def test_the_binding_reaches_the_task_card(tmp_path: Path) -> None:
    src = _template()
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text(yaml.safe_dump(src, sort_keys=False), encoding="utf-8")
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": src["metadata"]["campaign_id"],
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-12-09T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        ),
        encoding="utf-8",
    )
    CCS.compile_source(source, tmp_path / "blueprint", stack_proof=proof)
    cards = yaml.safe_load((tmp_path / "blueprint/TASK_CARDS.yaml").read_text(encoding="utf-8"))
    card = next(item for item in cards["tasks"] if item["id"] == "TASK-001")
    assert (
        card["acceptance"][0]["validation_ids"]
        == src["tasks"][0]["acceptance"][0]["validation_ids"]
    )


def test_a_read_only_task_keeps_every_criterion() -> None:
    task = {
        "id": "TASK-009",
        "acceptance": [
            {"id": "AC-1", "statement": "first", "required_evidence_types": ["inspection"]},
            {"id": "AC-2", "statement": "second", "required_evidence_types": ["inspection"]},
        ],
    }
    entries = CCS.normalize_task_validation(copy.deepcopy(task), "009")
    assert [entry["command_or_inspection"] for entry in entries] == ["first", "second"]
    assert all(entry["method"] == "inspection" for entry in entries)


# --- the version gate (CTO ASSIGN, W1-3) -----------------------------------------------
#
# The refusal applies to campaign-source schema_version 2.1.0. A 2.0.0 source -- the
# digest-pinned legacy campaigns and every copy of them -- still compiles unchanged;
# acceptance_gate_findings still names its unbound criteria.

PINNED = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
PINNED_DIGEST = "9528abeaf8117dd0598036216784593a62e88948800636c2eced9dc6262ae010"


def test_the_template_is_at_the_binding_version() -> None:
    assert _template()["schema_version"] == CCS.ACCEPTANCE_BINDING_VERSION == "2.1.0"


def test_a_legacy_source_still_compiles_and_its_unbound_criteria_stay_named() -> None:
    src = _template()
    src["schema_version"] = "2.0.0"
    row = _writing_task(src)["acceptance"][0]
    row.pop("validation_ids", None)
    _preflight(src)  # compiles: the gate does not refuse a 2.0.0 source
    refuse, findings = CCS.acceptance_gate_findings(src)
    assert refuse is False
    assert len(findings) == 1 and row["id"] in findings[0] and "TASK-001" in findings[0]


def test_the_pinned_legacy_campaign_is_untouched_and_passes_the_gate() -> None:
    import hashlib

    assert hashlib.sha256(PINNED.read_bytes()).hexdigest() == PINNED_DIGEST
    src = yaml.safe_load(PINNED.read_text(encoding="utf-8"))
    assert src["schema_version"] == "2.0.0"
    assert CCS.acceptance_gate_findings(src)[0] is False  # legacy: warn, never refuse


def test_the_same_unbound_source_is_refused_at_the_binding_version() -> None:
    src = _template()
    src["schema_version"] = "2.1.0"
    _writing_task(src)["acceptance"][0].pop("validation_ids", None)
    with pytest.raises(CCS.CompileError, match="acceptance not bound"):
        _preflight(src)


def test_an_unknown_schema_version_is_refused_by_the_schema() -> None:
    src = _template()
    src["schema_version"] = "2.2.0"
    with pytest.raises(CCS.CompileError, match="schema"):
        _preflight(src)


def test_an_unbound_legacy_source_emits_no_acceptance_ids(tmp_path: Path) -> None:
    """No binding, no key: the verify half's gate stays dormant for a legacy lock."""
    src = _template()
    src["schema_version"] = "2.0.0"
    for row in src["tasks"][0]["acceptance"]:
        row.pop("validation_ids", None)
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text(yaml.safe_dump(src, sort_keys=False), encoding="utf-8")
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": src["metadata"]["campaign_id"],
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-12-09T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        ),
        encoding="utf-8",
    )
    CCS.compile_source(source, tmp_path / "blueprint", stack_proof=proof)
    cards = yaml.safe_load((tmp_path / "blueprint/TASK_CARDS.yaml").read_text(encoding="utf-8"))
    for card in cards["tasks"]:
        assert all("acceptance_ids" not in entry for entry in card["validation"]), card["id"]


# AUDITOR-SECTION-BEGIN (audit of #1803 @3ddbd7b3444cb6a5435fb83ed6f0e6db0ded4ba5, auditor
# session_0144YsS4PAADzHenhW2ybtKn). W1-3 has two halves. The verify half (PE-HARDEN, #1782
# @282af030, `pec/controller.py` `_acceptance_gate`) reads, on each task validation entry,
# `acceptance_ids` "emitted by the campaign compiler", and it stays dormant (returns None, no
# gate) when no entry carries the field. This compiler binds the other way round
# (`acceptance[].validation_ids`) and emits no `acceptance_ids`, so with both merged no
# compiled campaign ever reaches the acceptance_bound gate. The compiled validation entries
# must name the criteria they prove in the field verify reads.


def test_audit_compiled_validations_name_the_criteria_verify_checks(tmp_path: Path) -> None:
    src = _template()
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text(yaml.safe_dump(src, sort_keys=False), encoding="utf-8")
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": src["metadata"]["campaign_id"],
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-12-09T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        ),
        encoding="utf-8",
    )
    CCS.compile_source(source, tmp_path / "blueprint", stack_proof=proof)
    cards = yaml.safe_load((tmp_path / "blueprint/TASK_CARDS.yaml").read_text(encoding="utf-8"))
    card = next(item for item in cards["tasks"] if item["id"] == "TASK-001")
    expected: dict[str, set[str]] = {}
    for row in src["tasks"][0]["acceptance"]:
        for ref in row.get("validation_ids") or []:
            expected.setdefault(ref, set()).add(row["id"])
    assert expected, "the template binds at least one criterion"
    emitted = {
        entry["id"]: set(entry.get("acceptance_ids") or [])
        for entry in card["validation"]
        if entry["id"] in expected
    }
    assert emitted == expected, emitted


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (audit of #1803 @9da8e6ef674a3180f689be62dcf728ea9bd17dd9, auditor
# session_0144YsS4PAADzHenhW2ybtKn). The verify half (#1782 @282af030, `verify_attempt`)
# loads `runtime/program-lock.json` and reads `lock.tasks[<id>].validation[].acceptance_ids`.
# The program lock is built from the Task Cards by `pec.blueprint.build_program_lock`, so
# the binding must survive that build where the gate reads it, not only in TASK_CARDS.yaml.


def test_audit_the_program_lock_carries_acceptance_ids_where_verify_reads_them(
    tmp_path: Path,
) -> None:
    src = _template()
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text(yaml.safe_dump(src, sort_keys=False), encoding="utf-8")
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": src["metadata"]["campaign_id"],
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-12-09T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        ),
        encoding="utf-8",
    )
    CCS.compile_source(source, tmp_path / "blueprint", stack_proof=proof)
    scripts = PE_ROOT / "core/program-execution-controller-template/scripts"
    sys.path.insert(0, str(scripts))
    try:
        from pec.blueprint import build_program_lock
    finally:
        sys.path.remove(str(scripts))
    lock = build_program_lock(tmp_path / "blueprint")
    task = next(item for item in lock["tasks"] if item["id"] == "TASK-001")
    expected: dict[str, set[str]] = {}
    for row in src["tasks"][0]["acceptance"]:
        for ref in row.get("validation_ids") or []:
            expected.setdefault(ref, set()).add(row["id"])
    # Exactly the read in #1782's verify_attempt: lock task -> "validation" entries.
    read = {
        entry.get("id"): set(entry.get("acceptance_ids") or [])
        for entry in task.get("validation") or []
        if isinstance(entry, dict)
    }
    assert {key: read.get(key, set()) for key in expected} == expected, sorted(task)


# AUDITOR-SECTION-2-END
