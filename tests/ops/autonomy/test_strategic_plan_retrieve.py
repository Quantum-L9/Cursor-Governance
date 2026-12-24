"""``strategic_plan.py retrieve-verify``: the current Plan revision from Memory records.

ADR-0064. A session reads the records with the retrieval key and hands them over as one
bundle; this command says what those records prove. Absence is proven only by an empty and
complete listing, and a failed, denied or unavailable read is never reported as absence.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

R1_ID = "00000000-0000-4000-8000-000000000001"
R2_ID = "00000000-0000-4000-8000-000000000002"
R3_ID = "00000000-0000-4000-8000-000000000003"


def verify(bundle: Any, schemas: tuple[dict, dict] | None = None, **kwargs: Any) -> dict[str, Any]:
    graph_schema, candidate_schema = schemas or (fx.REAL_GRAPH, fx.REAL_CANDIDATE)
    return strategic_plan.retrieve_verify(
        bundle, key=fx.KEY, graph_schema=graph_schema, candidate_schema=candidate_schema, **kwargs
    )


def lineage() -> tuple[dict, dict, list[dict]]:
    """Revisions r1 and r2 of one plan, and all their records."""
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    records = [
        *fx.stored(r1, manifest_id=R1_ID),
        *fx.stored(r2, r1, manifest_id=R2_ID, predecessor_id=R1_ID),
    ]
    return r1, r2, records


def test_one_admitted_revision_is_verified_and_returned_whole() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID)
    out = verify(fx.bundle(records))
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["schema"] == "l9.strategic-plan-retrieval/v1"
    assert out["revision"] == r1
    assert (out["plan_ref"], out["revision_ref"]) == (fx.PLAN, f"{fx.PLAN}@r1")
    assert out["graph_digest"] == r1["graph_digest"]
    assert out["manifest_record"] == {
        "record_id": R1_ID,
        "original_digest": records[-1]["original_digest"],
        "idempotency_key": f"strategic-plan:{fx.PLAN}:{fx.PLAN}@r1",
    }
    assert out["lineage"] == [{"revision_ref": f"{fx.PLAN}@r1", "record_id": R1_ID}]
    assert out["authority_effect"] == "none"
    assert out["reasons"] == []


def test_admission_is_recorded_never_verified_without_the_instruction() -> None:
    out = verify(fx.bundle(fx.stored(fx.graph("r1"), manifest_id=R1_ID)))
    assert out["admission"]["status"] == "RECORDED"
    assert out["admission"]["operator_instruction"]["session_id"] == fx.SESSION
    assert "cites an operator instruction without proving it" in out["claim"]


def test_the_digest_binding_is_unverified_on_the_bound_projection_and_rule_driven() -> None:
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    assert verify(fx.bundle(records))["graph_digest_binding"] == "UNVERIFIED"
    ruled = verify(fx.bundle(records), fx.ruled_schemas())
    assert ruled["status"] == "VERIFIED" and ruled["graph_digest_binding"] == "VERIFIED"


def test_a_graph_whose_digest_does_not_bind_its_content_is_rejected_under_the_rule() -> None:
    wrong = fx.graph("r1")
    wrong["graph_digest"] = "sha256:" + "d" * 64
    records = fx.stored(wrong, manifest_id=R1_ID)
    assert verify(fx.bundle(records))["status"] == "VERIFIED", "undeclared rule: not computed"
    out = verify(fx.bundle(records), fx.ruled_schemas())
    assert out["status"] == "REJECTED"
    assert "graph_digest: does not bind the revision content" in " ".join(out["reasons"])
    assert out["revision"] is None


def test_the_head_is_the_revision_no_admitted_manifest_names_as_predecessor() -> None:
    r1, r2, records = lineage()
    out = verify(fx.bundle(records))
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["revision"] == r2
    assert out["lineage"] == [
        {"revision_ref": f"{fx.PLAN}@r1", "record_id": R1_ID},
        {"revision_ref": f"{fx.PLAN}@r2", "record_id": R2_ID},
    ]
    assert verify(fx.bundle(list(reversed(records))))["revision"] == r2, "order is irrelevant"


def test_two_heads_fail_closed() -> None:
    r1, _r2, records = lineage()
    fork = fx.graph("r2b", "r1")
    records += fx.stored(fork, r1, manifest_id=R3_ID, predecessor_id=R1_ID)
    out = verify(fx.bundle(records))
    assert out["status"] == "PLAN_HEAD_AMBIGUOUS"
    assert f"{fx.PLAN}@r2" in out["reasons"][0] and f"{fx.PLAN}@r2b" in out["reasons"][0]
    assert out["revision"] is None and out["admission"] is None


def test_two_initial_revisions_are_refused_by_the_declared_rule() -> None:
    other = fx.graph("r1b")
    records = [*fx.stored(fx.graph("r1"), manifest_id=R1_ID), *fx.stored(other, manifest_id=R2_ID)]
    assert verify(fx.bundle(records))["status"] == "PLAN_HEAD_AMBIGUOUS"
    out = verify(fx.bundle(records), fx.ruled_schemas())
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith(
        "MULTIPLE_INITIAL_REVISIONS: plan_lineage_admits_at_most_one_initial_revision"
    )


def test_manifests_of_two_plans_are_ambiguous_until_one_is_named() -> None:
    other = fx.graph("r1")
    other["plan_ref"], other["revision_ref"] = "plan:other", "plan:other@r1"
    other["graph_digest"] = fx.digest_without(other, "graph_digest")
    records = [*fx.stored(fx.graph("r1"), manifest_id=R1_ID), *fx.stored(other, manifest_id=R2_ID)]
    assert verify(fx.bundle(records))["status"] == "PLAN_HEAD_AMBIGUOUS"
    named = verify(fx.bundle(records), plan_ref=fx.PLAN)
    assert named["status"] == "VERIFIED" and named["plan_ref"] == fx.PLAN


@pytest.mark.parametrize(
    ("over", "status", "reason"),
    [
        ({"outcome": "EMPTY", "complete": True}, "PROVEN_ABSENT", None),
        ({"outcome": "EMPTY", "complete": False}, "RETRIEVAL_FAILED", "EMPTY_BUT_INCOMPLETE"),
        ({"outcome": "ERROR", "error": "timeout"}, "RETRIEVAL_FAILED", "RETRIEVAL_ERROR: timeout"),
        ({"outcome": "DENIED", "error": "no read grant"}, "PERMISSION_DENIED", "no read grant"),
        ({"outcome": "UNAVAILABLE", "error": "502"}, "SERVICE_UNAVAILABLE", "502"),
        ({"outcome": "RECORDS"}, "RETRIEVAL_FAILED", "RECORDS with no record"),
        ({"outcome": "NOTHING"}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        ({"complete": "yes"}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        ({"schema": "something/v1"}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        ({"query": {"namespace": "other", "repository": "a/b"}}, "RETRIEVAL_FAILED", "QUERY_KEY"),
        ({"records": None}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
    ],
)
def test_every_read_outcome_is_told_apart(over: dict, status: str, reason: str | None) -> None:
    out = verify({**fx.bundle([]), **over})
    assert out["status"] == status
    assert out["revision"] is None and out["authority_effect"] == "none"
    if reason is None:
        assert out["reasons"] == []
    else:
        assert reason in " ".join(out["reasons"])


def test_absence_is_never_inferred() -> None:
    """Only EMPTY and complete proves absence; nothing else may read as "no Plan"."""
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    cases = [
        fx.bundle([], complete=False),
        fx.bundle(records, outcome="EMPTY"),
        fx.bundle(records, complete=False),
        fx.bundle([], outcome="ERROR"),
        "not a bundle",
        None,
    ]
    for case in cases:
        assert verify(case)["status"] == "RETRIEVAL_FAILED"
    partial = verify(fx.bundle(records, complete=False))
    assert "RECORDS_INCOMPLETE" in partial["reasons"][0]


def test_a_missing_part_rejects_the_head_and_names_the_part() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID)
    out = verify(fx.bundle(records[1:]))
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("PART_MISSING: node_ref='n:00' digest=sha256:")
    assert out["revision"] is None and out["revision_ref"] == f"{fx.PLAN}@r1"


def test_a_part_whose_stored_content_changed_rejects_the_head_and_names_the_part() -> None:
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    records[0]["content"] = records[0]["content"].replace("Node 0", "Node zero")
    out = verify(fx.bundle(records))
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("PART_DIGEST_MISMATCH: node_ref='n:00'")
    assert records[0]["record_id"] in out["reasons"][0]


def test_a_part_rewritten_with_a_matching_digest_is_still_not_the_named_part() -> None:
    """Recomputing ``original_digest`` over altered content does not make it the part."""
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    altered = records[0]["content"].replace("Node 0", "Node zero")
    records[0]["content"] = altered
    records[0]["original_digest"] = pw.stored_digest(altered)
    out = verify(fx.bundle(records))
    assert out["status"] == "REJECTED" and "n:00" in out["reasons"][0]


def test_a_manifest_whose_stored_content_changed_is_rejected() -> None:
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    records[-1]["content"] = records[-1]["content"].replace("cand:1", "cand:2")
    out = verify(fx.bundle(records))
    assert out["status"] == "REJECTED"
    assert out["reasons"] == [f"MANIFEST_DIGEST_MISMATCH: record {R1_ID}"]


def test_a_manifest_under_another_revisions_key_is_rejected() -> None:
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    records[-1]["idempotency_key"] = f"strategic-plan:{fx.PLAN}:{fx.PLAN}@r9"
    out = verify(fx.bundle(records))
    assert out["reasons"] == [f"MANIFEST_KEY_MISMATCH: record {R1_ID}"]


def _unadmitted(doc: dict, record_id: str, predecessor_id: str | None = None) -> dict:
    """A manifest record someone with write permission stored without a complete admission."""
    block = fx.admission_block(fx.candidate_for(doc, None))
    manifest = pw.manifest_object(doc, block)
    manifest["admission"] = {"candidate_ref": "cand:x"}
    arguments = {
        "content": pw.canonical_json(manifest),
        "idempotency_key": pw.manifest_key(doc["plan_ref"], doc["revision_ref"]),
        "tags": [f"agent:{fx.AGENT}", pw.TAG_MANIFEST],
        "repository": fx.KEY.repository,
        "references": [predecessor_id] if predecessor_id else [],
    }
    return fx.record(arguments, record_id)


def test_memory_write_permission_does_not_make_a_manifest_the_plan() -> None:
    """A manifest without a complete admission block is inert, however it was stored."""
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    records = fx.stored(r1, manifest_id=R1_ID)
    intruder = [
        *(fx.record(item) for item in pw.part_arguments(r2, key=fx.KEY, agent_id=fx.AGENT)),
        _unadmitted(r2, R2_ID, R1_ID),
    ]
    out = verify(fx.bundle([*records, *intruder]))
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    assert any("it is inert" in note for note in out["notes"])
    alone = verify(fx.bundle(intruder))
    assert alone["status"] == "REJECTED"
    assert alone["reasons"][0].startswith("NO_ADMITTED_MANIFEST")


def test_records_of_another_repository_or_state_are_not_the_plan() -> None:
    r1, r2, records = lineage()
    for item in records:
        if item["record_id"] == R2_ID:
            item["provenance"] = {"repository": "Quantum-L9/l9-state"}
    out = verify(fx.bundle(records))
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    _r1, _r2, records = lineage()
    for item in records:
        if item["record_id"] == R2_ID:
            item["status"] = "quarantined"
    out = verify(fx.bundle(records))
    assert out["revision"] == r1
    assert any("not active" in note for note in out["notes"])


def test_a_lineage_that_does_not_reach_a_first_revision_is_rejected() -> None:
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    only_r2 = fx.stored(r2, r1, manifest_id=R2_ID, predecessor_id=R1_ID)
    out = verify(fx.bundle(only_r2))
    assert out["status"] == "REJECTED" and out["reasons"][0].startswith("LINEAGE_BROKEN")
    _r1, _r2, records = lineage()
    for item in records:
        if item["record_id"] == R2_ID:
            item["references"] = []
    out = verify(fx.bundle(records))
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("LINEAGE_REFERENCE_MISSING")


def test_a_head_that_is_not_a_valid_plan_graph_is_rejected() -> None:
    bad = fx.graph("r1")
    bad["priority"] = "high"
    out = verify(fx.bundle(fx.stored(bad, manifest_id=R1_ID)))
    assert out["status"] == "REJECTED"
    assert "REVISION_REJECTED" in out["reasons"][0] and "priority" in out["reasons"][0]


def test_a_malformed_record_fails_the_retrieval() -> None:
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    del records[0]["original_digest"]
    out = verify(fx.bundle(records))
    assert out["status"] == "RETRIEVAL_FAILED" and "records[0]" in out["reasons"][0]


def test_the_input_bundle_is_never_changed() -> None:
    bundle = fx.bundle(fx.stored(fx.graph("r1"), manifest_id=R1_ID))
    before = copy.deepcopy(bundle)
    verify(bundle)
    assert bundle == before


# --- admission VERIFIED: the cited instruction resolves ------------------------------------


def test_admission_is_verified_only_when_the_cited_instruction_resolves(tmp_path: Path) -> None:
    r1 = fx.graph("r1")
    candidate = fx.candidate_for(r1, None)
    (receipt,) = fx.type_instruction(tmp_path, fx.instruction_line(candidate))
    block = fx.admission_block(candidate, record_ref=receipt["id"])
    records = fx.stored(r1, manifest_id=R1_ID, admission=block)
    check = strategic_plan._account_instruction_check
    out = verify(fx.bundle(records), instruction_check=check)
    assert out["status"] == "VERIFIED" and out["admission"]["status"] == "VERIFIED"

    other = fx.stored(r1, manifest_id=R1_ID, admission=fx.admission_block(candidate, "f" * 16))
    out = verify(fx.bundle(other), instruction_check=check)
    assert out["status"] == "VERIFIED", "the revision is retrievable"
    assert out["admission"]["status"] == "RECORDED"
    assert out["admission"]["verification"].startswith("NO_OPERATOR_INSTRUCTION")

    wrong_host = copy.deepcopy(block)
    wrong_host["operator_instruction"]["host"] = "cursor"
    out = verify(
        fx.bundle(fx.stored(r1, manifest_id=R1_ID, admission=wrong_host)), instruction_check=check
    )
    assert out["admission"]["status"] == "RECORDED"


def test_a_relayed_instruction_never_verifies_an_admission(tmp_path: Path) -> None:
    r1 = fx.graph("r1")
    candidate = fx.candidate_for(r1, None)
    (receipt,) = fx.type_instruction(
        tmp_path, fx.instruction_line(candidate), origin="task_notification"
    )
    block = fx.admission_block(candidate, record_ref=receipt["id"])
    out = verify(
        fx.bundle(fx.stored(r1, manifest_id=R1_ID, admission=block)),
        instruction_check=strategic_plan._account_instruction_check,
    )
    assert out["admission"]["status"] == "RECORDED"
    assert out["admission"]["verification"].startswith("INSTRUCTION_NOT_OPERATOR_TYPED")


# --- command line ---------------------------------------------------------------------------


@pytest.fixture
def mode(tmp_path: Path) -> Path:
    path = tmp_path / "MODE.yaml"
    declared = {"namespace": fx.KEY.namespace, "repository": fx.KEY.repository}
    path.write_text(yaml.safe_dump({"plan_access": {"retrieval_key": declared}}), "utf-8")
    return path


def _run(tmp_path: Path, bundle: Any, mode: Path, capsys: Any, *extra: str) -> tuple[int, dict]:
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle), "utf-8")
    code = strategic_plan.main(
        ["retrieve-verify", "--bundle", str(path), "--mode-contract", str(mode), *extra]
    )
    return code, json.loads(capsys.readouterr().out)


def test_cli_exit_codes(tmp_path: Path, mode: Path, capsys: pytest.CaptureFixture[str]) -> None:
    r1, _r2, records = lineage()
    code, out = _run(tmp_path, fx.bundle(records), mode, capsys)
    assert (code, out["status"]) == (0, "VERIFIED")
    code, out = _run(tmp_path, fx.bundle([]), mode, capsys)
    assert (code, out["status"]) == (4, "PROVEN_ABSENT")
    code, out = _run(tmp_path, fx.bundle([], outcome="UNAVAILABLE"), mode, capsys)
    assert (code, out["status"]) == (3, "SERVICE_UNAVAILABLE")
    code, out = _run(tmp_path, fx.bundle([], outcome="DENIED"), mode, capsys)
    assert (code, out["status"]) == (3, "PERMISSION_DENIED")
    code, out = _run(tmp_path, fx.bundle([], complete=False), mode, capsys)
    assert (code, out["status"]) == (3, "RETRIEVAL_FAILED")
    fork = fx.stored(fx.graph("r2b", "r1"), r1, manifest_id=R3_ID, predecessor_id=R1_ID)
    code, out = _run(tmp_path, fx.bundle([*records, *fork]), mode, capsys)
    assert (code, out["status"]) == (1, "PLAN_HEAD_AMBIGUOUS")
    head_part = next(i for i, item in enumerate(records) if "revision r2" in item["content"])
    without = records[:head_part] + records[head_part + 1 :]
    code, out = _run(tmp_path, fx.bundle(without), mode, capsys)
    assert (code, out["status"]) == (1, "REJECTED")
    code, out = _run(tmp_path, fx.bundle(records), mode, capsys, "--verify-admission")
    assert code == 0 and out["admission"]["status"] == "RECORDED"


def test_cli_refuses_without_a_declared_retrieval_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bare = tmp_path / "MODE.yaml"
    bare.write_text(yaml.safe_dump({"plan_access": {"plan_source": "prose"}}), "utf-8")
    code, out = _run(tmp_path, fx.bundle([]), bare, capsys)
    assert (code, out["status"]) == (3, "RETRIEVAL_FAILED")
    assert out["reasons"][0].startswith("RETRIEVAL_KEY_UNDECLARED")


def test_cli_reports_an_unreadable_bundle_as_a_failed_retrieval(
    tmp_path: Path, mode: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bundle.json"
    path.write_text("{not json", "utf-8")
    argv = ["retrieve-verify", "--bundle", str(path), "--mode-contract", str(mode)]
    assert strategic_plan.main(argv) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "RETRIEVAL_FAILED"
