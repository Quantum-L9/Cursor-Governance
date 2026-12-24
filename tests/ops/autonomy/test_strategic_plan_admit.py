"""``strategic_plan.py admit``: the operator's typed instruction is the grant (ADR-0064).

Founder decision 2026-12-24: Strategic Authority for the Plan works "like architect and CTO".
``admit`` prints the Memory admission arguments for one revision only when planner mode is
ACTIVE in the acting session, the candidate and its proposed graph verify under declared
rules, the predecessor is current, and the operator typed the instruction for exactly that
subject. It never writes. On the projection bound today the digest rules are not declared,
so the real path still refuses; the emission is proven on a test-only projection that carries
the proposed Foundation rule ids.
"""

from __future__ import annotations

import builtins
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import operator_merge_instruction as omi  # noqa: E402
import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

R1_ID = "00000000-0000-4000-8000-000000000001"
R2_ID = "00000000-0000-4000-8000-000000000002"
WRITE_SCHEMA = json.loads(
    (REPO / "ops/memory/schemas/l9.strategic-plan-write.v1.schema.json").read_text("utf-8")
)
WRITE_VALIDATOR = Draft202012Validator(WRITE_SCHEMA, format_checker=FormatChecker())


def active(_workspace: Path, _session: str | None) -> dict[str, Any]:
    return {"mode": "ACTIVE"}


def retrieval_of(doc: dict[str, Any], schemas: tuple[dict, dict]) -> dict[str, Any]:
    """The retrieve-verify document for a store that holds exactly revision *doc* (r1)."""
    out = strategic_plan.retrieve_verify(
        fx.bundle(fx.stored(doc, manifest_id=R1_ID)),
        key=fx.KEY,
        graph_schema=schemas[0],
        candidate_schema=schemas[1],
    )
    assert out["status"] == "VERIFIED", out["reasons"]
    return out


class Case:
    """One admission attempt: r2 proposed over the admitted r1, everything in order."""

    def __init__(self, tmp_path: Path, schemas: tuple[dict, dict] | None = None) -> None:
        self.tmp = tmp_path
        self.schemas = schemas or fx.ruled_schemas()
        self.r1 = fx.graph("r1")
        self.r2 = fx.graph("r2", "r1")
        self.candidate = fx.candidate_for(self.r2, self.r1)
        self.retrieval: Any = retrieval_of(self.r1, self.schemas)
        self.kwargs: dict[str, Any] = {
            "workspace": tmp_path,
            "session_id": fx.SESSION,
            "key": fx.KEY,
            "agent_id": fx.AGENT,
            "mode_status": active,
        }

    def grant(self, **kwargs: Any) -> dict[str, Any]:
        (receipt,) = fx.type_instruction(self.tmp, fx.instruction_line(self.candidate), **kwargs)
        return receipt

    def admit(self, **over: Any) -> dict[str, Any]:
        kwargs = {**self.kwargs, "retrieval": self.retrieval, **over}
        return strategic_plan.admit(
            self.candidate,
            self.r2,
            graph_schema=self.schemas[0],
            candidate_schema=self.schemas[1],
            **kwargs,
        )


def codes(result: dict[str, Any]) -> list[str]:
    return [reason.split(":", 1)[0] for reason in result["reasons"]]


# --- the emission --------------------------------------------------------------------------


def test_a_granted_admission_emits_the_memory_arguments_and_nothing_else(tmp_path: Path) -> None:
    case = Case(tmp_path)
    receipt = case.grant()
    result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert result["schema"] == "l9.strategic-plan-admission/v1"
    assert result["subject"] == {
        "plan_ref": fx.PLAN,
        "candidate_digest": case.candidate["candidate_digest"],
        "proposed_graph_digest": case.r2["graph_digest"],
    }
    assert result["authority_effect"] != "none"
    assert set(result) >= {"parts", "phase_lock", "write_governed", "admission"}
    assert not list(WRITE_VALIDATOR.iter_errors(result["parts"]))
    pair = {"phase_lock": result["phase_lock"], "write_governed": result["write_governed"]}
    assert not list(WRITE_VALIDATOR.iter_errors(pair))
    write = result["write_governed"]
    assert write["idempotency_key"] == f"strategic-plan:{fx.PLAN}:{fx.PLAN}@r2"
    assert write["references"] == [R1_ID], "the predecessor manifest's record"
    assert "supersedes" not in write
    manifest = json.loads(write["content"])
    assert manifest["admission"] == result["admission"]
    cited = manifest["admission"]["operator_instruction"]
    assert cited["record_ref"] == receipt["id"]
    assert (cited["host"], cited["session_id"]) == ("claude-code", fx.SESSION)
    assert cited["recorded_at"].endswith("Z") and "T" in cited["recorded_at"]
    parts = [json.loads(item["content"]) for item in result["parts"]]
    assert pw.reassemble(manifest, parts) == case.r2


def test_admit_writes_no_file_starts_no_process_and_opens_no_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = Case(tmp_path)
    case.grant()
    store = omi.account_store_path()
    before = store.read_bytes()

    def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("admit only prints arguments")

    real_open = builtins.open

    def read_only_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if any(flag in mode for flag in "wax+"):
            raise AssertionError(f"admit opened {file} for writing")
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", read_only_open)
    for target, name in (
        (Path, "write_text"),
        (Path, "write_bytes"),
        (Path, "mkdir"),
        (Path, "unlink"),
        (os, "replace"),
        (os, "rename"),
        (os, "remove"),
        (subprocess, "run"),
        (subprocess, "Popen"),
        (socket, "socket"),
        (socket, "create_connection"),
        (omi, "_write_store"),
    ):
        monkeypatch.setattr(target, name, forbidden)
    result = case.admit()
    monkeypatch.undo()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert store.read_bytes() == before, "the receipt is read, never consumed or rewritten"


def test_the_emitted_revision_is_retrievable_and_its_admission_verifies(tmp_path: Path) -> None:
    """What ``admit`` emits, once stored, is what ``retrieve-verify`` returns as the head."""
    case = Case(tmp_path)
    case.grant()
    result = case.admit()
    records = [
        *fx.stored(case.r1, manifest_id=R1_ID),
        *(fx.record(item) for item in result["parts"]),
        fx.record(result["write_governed"], R2_ID),
    ]
    out = strategic_plan.retrieve_verify(
        fx.bundle(records),
        key=fx.KEY,
        graph_schema=case.schemas[0],
        candidate_schema=case.schemas[1],
        instruction_check=strategic_plan._account_instruction_check,
    )
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["revision"] == case.r2
    assert out["graph_digest_binding"] == "VERIFIED"
    assert out["admission"]["status"] == "VERIFIED"
    assert [step["record_id"] for step in out["lineage"]] == [R1_ID, R2_ID]
    # The same instruction cannot admit the same candidate twice: its base has moved.
    again = case.admit(retrieval=out)
    assert codes(again) == ["PREDECESSOR_NOT_CURRENT"]


# --- the bound projection still refuses --------------------------------------------------


def test_on_the_real_projection_admit_refuses_for_want_of_the_digest_rules(
    tmp_path: Path,
) -> None:
    """Every other condition holds; the bound projection declares no digest coverage rule."""
    real = (fx.REAL_GRAPH, fx.REAL_CANDIDATE)
    case = Case(tmp_path, real)
    case.grant()
    result = case.admit()
    assert result["status"] == "REFUSED"
    assert result["authority_effect"] == "none"
    assert codes(result) == ["DIGEST_RULE_UNDECLARED", "DIGEST_RULE_UNDECLARED"]
    assert fx.GRAPH_DIGEST_RULE in result["reasons"][0]
    assert fx.CANDIDATE_DIGEST_RULE in result["reasons"][1]
    assert not {"parts", "phase_lock", "write_governed"} & set(result)


def test_the_bound_projection_declares_none_of_the_proposed_rules() -> None:
    """If this fails, Foundation admitted the rules and the projection was rebound: the real
    path opens, and the two tests around this one must be re-read, not weakened."""
    assert fx.GRAPH_DIGEST_RULE not in fx.REAL_GRAPH["semantic_rules"]
    assert fx.CANDIDATE_DIGEST_RULE not in fx.REAL_CANDIDATE["semantic_rules"]
    assert "absent_revision" not in fx.REAL_GRAPH["revision_rules"]
    assert not set(fx.CANDIDATE_RULES) & set(fx.REAL_CANDIDATE["candidate_rules"])


def test_the_rule_ids_in_the_code_are_the_proposed_ones() -> None:
    assert strategic_plan.GRAPH_DIGEST_RULE == fx.GRAPH_DIGEST_RULE
    assert strategic_plan.CANDIDATE_DIGEST_RULE == fx.CANDIDATE_DIGEST_RULE
    assert strategic_plan.EPISODE_DIGEST_RULE == fx.EPISODE_DIGEST_RULE
    assert strategic_plan.ONE_INITIAL_REVISION_RULE == fx.GRAPH_REVISION_RULES[1]
    assert strategic_plan.ABSENT_NOT_A_REVISION_RULE == fx.GRAPH_REVISION_RULES[2]
    assert (
        strategic_plan.INITIAL_CANDIDATE_RULE,
        strategic_plan.INITIAL_GRAPH_OMITS_PREDECESSOR_RULE,
        strategic_plan.NO_PREDECESSOR_REQUIRES_ABSENT_RULE,
        strategic_plan.ABSENT_CURRENT_RULE,
    ) == fx.CANDIDATE_RULES
    assert strategic_plan.ABSENT_REVISION_KEY == "absent_revision"
    assert pw.semantic_digest(None) == fx.ABSENT["graph_digest"]


# --- every refusal, one at a time ----------------------------------------------------------


def test_no_operator_instruction(tmp_path: Path) -> None:
    result = Case(tmp_path).admit()
    assert result["status"] == "REFUSED" and codes(result) == ["NO_OPERATOR_INSTRUCTION"]


def test_an_instruction_for_another_subject(tmp_path: Path) -> None:
    case = Case(tmp_path)
    other = fx.candidate_for(fx.graph("r2", "r1", nodes=5), case.r1)
    fx.type_instruction(tmp_path, fx.instruction_line(other))
    result = case.admit()
    assert codes(result) == ["INSTRUCTION_SUBJECT_MISMATCH"]
    assert "candidate_digest" in result["reasons"][0]


@pytest.mark.parametrize("origin", ["task_notification", None])
def test_an_instruction_the_operator_did_not_type(tmp_path: Path, origin: str | None) -> None:
    """Relayed into the session, or carried by a turn the host did not mark as typed."""
    case = Case(tmp_path)
    case.grant(origin=origin)
    assert codes(case.admit()) == ["INSTRUCTION_NOT_OPERATOR_TYPED"]


def test_a_pasted_instruction_is_no_instruction(tmp_path: Path) -> None:
    case = Case(tmp_path)
    line = fx.instruction_line(case.candidate)
    pasted = f"<pasted_content id='1'>{line}</pasted_content id='1'>"
    assert fx.type_instruction(tmp_path, pasted) == []
    assert codes(case.admit()) == ["NO_OPERATOR_INSTRUCTION"]


def test_an_expired_instruction(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant(now=time.time() - omi.DEFAULT_TTL_SECONDS - 60)
    assert codes(case.admit()) == ["INSTRUCTION_EXPIRED"]


def test_a_withdrawn_instruction(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant(now=time.time() - 5)
    fx.type_instruction(
        tmp_path, f"revoke strategic plan admission {case.candidate['candidate_digest']}"
    )
    assert codes(case.admit()) == ["INSTRUCTION_REVOKED"]


def test_an_instruction_typed_in_another_session(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant(session="99999999-8888-7777-6666-555555555555")
    assert codes(case.admit()) == ["INSTRUCTION_OTHER_SESSION"]


@pytest.mark.parametrize(
    "report",
    [
        {"mode": "OFF", "reason": "NOT_REQUESTED_IN_THIS_WORKSPACE"},
        {"mode": "OFF", "reason": "REQUESTED_IN_ANOTHER_SESSION"},
        {"mode": "BLOCKED", "reason": None},
        {"mode": "STALE", "reason": "MODE_CONTRACT_CHANGED_SINCE_REQUEST"},
        {"mode": "REJECTED", "reason": "STATE_UNREADABLE"},
    ],
)
def test_planner_mode_not_active(tmp_path: Path, report: dict[str, Any]) -> None:
    case = Case(tmp_path)
    case.grant()
    result = case.admit(mode_status=lambda _workspace, _session: report)
    assert codes(result) == ["MODE_NOT_ACTIVE"]
    assert report["mode"] in result["reasons"][0]


def test_the_real_mode_reader_reports_off_in_a_workspace_that_never_asked(
    tmp_path: Path,
) -> None:
    """``planner_mode.py status`` semantics: no request in this workspace is OFF."""
    report = strategic_plan.planner_mode_status(tmp_path, fx.SESSION)
    assert (report["mode"], report["reason"]) == ("OFF", "NOT_REQUESTED_IN_THIS_WORKSPACE")
    case = Case(tmp_path)
    case.grant()
    del case.kwargs["mode_status"]
    assert codes(case.admit()) == ["MODE_NOT_ACTIVE"]


def test_a_stale_base(tmp_path: Path) -> None:
    """The candidate was reasoned over r1; r2 has since been admitted by someone else."""
    case = Case(tmp_path)
    case.grant()
    moved = strategic_plan.retrieve_verify(
        fx.bundle(
            [
                *fx.stored(case.r1, manifest_id=R1_ID),
                *fx.stored(fx.graph("r2x", "r1"), case.r1, manifest_id=R2_ID, predecessor_id=R1_ID),
            ]
        ),
        key=fx.KEY,
        graph_schema=case.schemas[0],
        candidate_schema=case.schemas[1],
    )
    result = case.admit(retrieval=moved)
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert f"{fx.PLAN}@r2x" in result["reasons"][0]


def _retrieval_doc(status: str, **over: Any) -> dict[str, Any]:
    doc = {
        "schema": "l9.strategic-plan-retrieval/v1",
        "status": status,
        "authority_effect": "none",
    }
    doc.update(over)
    return doc


@pytest.mark.parametrize(
    "retrieval",
    [
        strategic_plan.OMITTED,
        _retrieval_doc("PROVEN_ABSENT"),
        _retrieval_doc("RETRIEVAL_FAILED"),
        _retrieval_doc("PLAN_HEAD_AMBIGUOUS"),
        _retrieval_doc("SERVICE_UNAVAILABLE"),
        _retrieval_doc("VERIFIED", schema="something/v1"),
        _retrieval_doc("VERIFIED", authority_effect="admitted"),
        "VERIFIED",
        None,
    ],
)
def test_a_base_that_is_not_proven_current(tmp_path: Path, retrieval: Any) -> None:
    case = Case(tmp_path)
    case.grant()
    assert codes(case.admit(retrieval=retrieval)) == ["PREDECESSOR_NOT_CURRENT"]


def test_a_retrieval_that_did_not_verify_the_head_digest(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    unverified = retrieval_of(case.r1, (fx.REAL_GRAPH, fx.REAL_CANDIDATE))
    assert unverified["graph_digest_binding"] == "UNVERIFIED"
    assert codes(case.admit(retrieval=unverified)) == ["PREDECESSOR_NOT_CURRENT"]


@pytest.mark.parametrize("missing", ["graph", "candidate"])
def test_a_digest_rule_that_is_not_declared(tmp_path: Path, missing: str) -> None:
    schemas = fx.ruled_schemas()
    rule = fx.GRAPH_DIGEST_RULE if missing == "graph" else fx.CANDIDATE_DIGEST_RULE
    schemas[0 if missing == "graph" else 1]["semantic_rules"].remove(rule)
    case = Case(tmp_path, schemas)
    case.retrieval = retrieval_of(case.r1, fx.ruled_schemas())
    case.grant()
    result = case.admit()
    assert codes(result) == ["DIGEST_RULE_UNDECLARED"]
    assert rule in result["reasons"][0]


def test_a_candidate_whose_digest_does_not_bind_its_content(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.candidate["rationale_refs"].append("pr:9999")
    case.grant()
    result = case.admit()
    assert "CANDIDATE_REJECTED" in codes(result)
    assert "candidate_digest: does not bind" in " ".join(result["reasons"])


def test_a_proposed_graph_changed_after_the_candidate_bound_it(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    case.r2["nodes"][0]["statement"] = "Something the operator never saw"
    result = case.admit()
    assert result["status"] == "REFUSED"
    assert "graph_digest: does not bind" in " ".join(result["reasons"])


def test_no_retrieval_key_and_no_identity(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    undeclared = pw.RetrievalKeyUndeclared("RETRIEVAL_KEY_UNDECLARED: no plan_access.retrieval_key")
    assert codes(case.admit(key=undeclared)) == ["RETRIEVAL_KEY_UNDECLARED"]
    assert codes(case.admit(key=None)) == ["RETRIEVAL_KEY_UNDECLARED"]
    assert codes(case.admit(agent_id="")) == ["AGENT_IDENTITY_UNRESOLVED"]


def test_a_graph_memory_would_not_store_as_submitted(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.r2["nodes"][0]["statement"] = "Write to planner@example.com for the rest"
    case.r2["graph_digest"] = fx.digest_without(case.r2, "graph_digest")
    case.candidate = fx.candidate_for(case.r2, case.r1)
    case.grant()
    result = case.admit()
    assert codes(result) == ["PLAN_WRITE_REFUSED"]
    assert not {"parts", "phase_lock", "write_governed"} & set(result)


def test_every_reason_is_reported_together(tmp_path: Path) -> None:
    real = (fx.REAL_GRAPH, fx.REAL_CANDIDATE)
    case = Case(tmp_path, real)
    result = case.admit(
        retrieval=strategic_plan.OMITTED,
        mode_status=lambda _w, _s: {"mode": "OFF", "reason": "NOT_REQUESTED_IN_THIS_WORKSPACE"},
        key=None,
        agent_id="",
    )
    assert set(codes(result)) == {
        "DIGEST_RULE_UNDECLARED",
        "MODE_NOT_ACTIVE",
        "PREDECESSOR_NOT_CURRENT",
        "NO_OPERATOR_INSTRUCTION",
        "RETRIEVAL_KEY_UNDECLARED",
        "AGENT_IDENTITY_UNRESOLVED",
    }


# --- a first revision (F-1) ------------------------------------------------------------------

ABSENT_RETRIEVAL = {
    "schema": "l9.strategic-plan-retrieval/v1",
    "status": "PROVEN_ABSENT",
    "authority_effect": "none",
}


def first(tmp_path: Path, schemas: tuple[dict, dict]) -> Case:
    case = Case(tmp_path, fx.ruled_schemas())
    case.schemas = schemas
    case.r2 = fx.graph("r1")
    case.candidate = fx.candidate_for(case.r2, None)
    case.retrieval = dict(ABSENT_RETRIEVAL)
    return case


def test_a_first_revision_is_admitted_over_the_absent_revision_when_absence_is_proven(
    tmp_path: Path,
) -> None:
    case = first(tmp_path, fx.ruled_schemas())
    assert case.candidate["predecessor"] == fx.ABSENT
    assert "predecessor_revision_ref" not in case.r2
    case.grant()
    result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert "references" not in result["write_governed"]
    assert json.loads(result["write_governed"]["content"])["predecessor_revision_ref"] is None


def test_a_first_revision_is_refused_until_the_projection_declares_initialization(
    tmp_path: Path,
) -> None:
    case = first(tmp_path, fx.ruled_schemas(initialization=False))
    case.grant()
    result = case.admit()
    assert result["status"] == "REFUSED"
    assert "INITIALIZATION_UNDECLARED" in codes(result)
    assert "absent_revision" in " ".join(result["reasons"])
    real = first(tmp_path, (fx.REAL_GRAPH, fx.REAL_CANDIDATE))
    assert "INITIALIZATION_UNDECLARED" in codes(real.admit())


def test_a_first_revision_is_refused_once_any_revision_is_admitted(tmp_path: Path) -> None:
    case = first(tmp_path, fx.ruled_schemas())
    case.grant()
    existing = retrieval_of(fx.graph("r0"), fx.ruled_schemas())
    result = case.admit(retrieval=existing)
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "proven absence" in result["reasons"][0]
    assert codes(case.admit(retrieval=strategic_plan.OMITTED)) == ["PREDECESSOR_NOT_CURRENT"]
    failed = {**ABSENT_RETRIEVAL, "status": "RETRIEVAL_FAILED"}
    assert codes(case.admit(retrieval=failed)) == ["PREDECESSOR_NOT_CURRENT"]


def test_the_absent_revision_is_never_a_revision_or_an_ordinary_predecessor(
    tmp_path: Path,
) -> None:
    graph_schema, candidate_schema = fx.ruled_schemas()
    # A graph may not name the absent revision as its predecessor.
    named = fx.graph("r1")
    named["predecessor_revision_ref"] = fx.ABSENT["revision_ref"]
    named["graph_digest"] = fx.digest_without(named, "graph_digest")
    verdict = strategic_plan.check_graph(named, graph_schema, candidate_schema)
    assert "the absent revision is never a Plan revision" in " ".join(verdict["findings"])
    # An initial candidate's proposed graph must omit the predecessor.
    initial = fx.candidate_for(named, None)
    verdict = strategic_plan.check_candidate(initial, candidate_schema, graph_schema, named)
    assert verdict["status"] == "REJECTED"
    # A graph without a predecessor needs the absent revision as the candidate's base.
    orphan = fx.graph("r2")
    mismatched = fx.candidate_for(orphan, fx.graph("r1"))
    verdict = strategic_plan.check_candidate(mismatched, candidate_schema, graph_schema, orphan)
    assert "predecessor must be the absent revision" in " ".join(verdict["findings"])
    # The absent ref with another digest is not the absent revision.
    forged = fx.candidate_for(orphan, None)
    forged["predecessor"]["graph_digest"] = "sha256:" + "0" * 64
    forged["candidate_digest"] = fx.digest_without(forged, "candidate_digest")
    verdict = strategic_plan.check_candidate(forged, candidate_schema, graph_schema, orphan)
    assert "absent revision with another digest" in " ".join(verdict["findings"])


def test_the_absent_revision_is_read_from_the_projection_never_assumed() -> None:
    assert strategic_plan.absent_revision(fx.REAL_GRAPH) is None
    graph_schema, candidate_schema = fx.ruled_schemas()
    assert strategic_plan.absent_revision(graph_schema) == fx.ABSENT
    graph_schema["revision_rules"]["absent_revision"]["graph_digest"] = "not-a-digest"
    assert strategic_plan.absent_revision(graph_schema) is None
    candidate = fx.candidate_for(fx.graph("r1"), None)
    assert strategic_plan.initial_candidate(candidate, candidate_schema, graph_schema) is False
    assert strategic_plan.initialization_declared(candidate_schema, graph_schema) is False


# --- command line ----------------------------------------------------------------------------


def _write(tmp_path: Path, name: str, document: Any) -> str:
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(document), "utf-8")
    return str(path)


def test_cli_refuses_on_the_bound_projection_and_emits_no_write_arguments(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path, (fx.REAL_GRAPH, fx.REAL_CANDIDATE))
    case.grant()
    argv = [
        "admit",
        "--file",
        _write(tmp_path, "candidate", case.candidate),
        "--proposed-graph",
        _write(tmp_path, "graph", case.r2),
        "--predecessor-retrieval",
        _write(tmp_path, "retrieval", case.retrieval),
        "--workspace",
        str(tmp_path),
        "--session-id",
        fx.SESSION,
    ]
    assert strategic_plan.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED" and out["authority_effect"] == "none"
    assert "DIGEST_RULE_UNDECLARED" in codes(out)
    assert "MODE_NOT_ACTIVE" in codes(out)
    assert not {"parts", "phase_lock", "write_governed"} & set(out)


def test_cli_emits_when_every_condition_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path)
    case.grant()
    schemas = {
        strategic_plan.GRAPH_SCHEMA: case.schemas[0],
        strategic_plan.CANDIDATE_SCHEMA: case.schemas[1],
    }
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: schemas[name])
    monkeypatch.setattr(strategic_plan, "planner_mode_status", active)
    monkeypatch.setattr(strategic_plan, "_retrieval_key", lambda _path: fx.KEY)
    monkeypatch.setattr(pw, "resolve_agent_id", lambda: fx.AGENT)
    argv = [
        "admit",
        "--file",
        _write(tmp_path, "candidate", case.candidate),
        "--proposed-graph",
        _write(tmp_path, "graph", case.r2),
        "--predecessor-retrieval",
        _write(tmp_path, "retrieval", case.retrieval),
        "--workspace",
        str(tmp_path),
        "--session-id",
        fx.SESSION,
    ]
    assert strategic_plan.main(argv) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ADMISSIBLE"
    assert out["write_governed"]["references"] == [R1_ID]


def test_cli_without_a_proposed_graph_is_refused_not_an_argument_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path)
    argv = ["admit", "--file", _write(tmp_path, "c", case.candidate), "--workspace", str(tmp_path)]
    assert strategic_plan.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert "PROPOSED_GRAPH_NOT_SUPPLIED" in codes(out)
    assert strategic_plan.main(["admit", "--file", str(tmp_path / "absent.json")]) == 1
    assert "INPUT_UNREADABLE" in codes(json.loads(capsys.readouterr().out))
