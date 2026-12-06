"""Lane scu-V1a: qualitative Strategic Value appraisal at the Planner campaign-allocation boundary.

The appraisal is the admitted ``qualitative_strategic_value_screen`` under L9-SVQ-001, read from
the bound l9.projection/strategic-value@1 composed view (docs/campaigns/scu-2026-12/V1a-spec.md).
New names are resolved inside each test, so on a tree without them every test fails on its own.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import architect_mode  # noqa: E402
import cto_mode  # noqa: E402
import planner_mode  # noqa: E402
import projection_mode  # noqa: E402

CONTRACT = REPO / "governance/planner-mode/MODE.yaml"
EIGHT = [
    "objective",
    "beneficiary",
    "baseline",
    "future_work_eliminated",
    "capability_unlocked",
    "net_consequences",
    "uncertainty",
    "utilization",
]
SID = "planner-sv-session"


@pytest.fixture(autouse=True)
def _isolate_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(env, raising=False)


def _raw() -> dict[str, Any]:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def _section() -> dict[str, Any]:
    return planner_mode.MODE.load_contract()["strategic_value_appraisal"]


def _composed(section: dict[str, Any]) -> dict[str, Any]:
    return json.loads((REPO / section["source"]["path"]).read_text(encoding="utf-8"))


# --- the contract --------------------------------------------------------------------------


def test_contract_defines_the_appraisal_at_exactly_the_campaign_allocation_boundary() -> None:
    section = _section()
    assert section["kind"] == "qualitative_strategic_value_screen"
    assert section["boundary"] == "campaign_allocation"
    assert [q["id"] for q in section["questions"]] == EIGHT
    assert section["scope"] == {
        "global_invariant": False,
        "per_task_preflight": False,
        "coding_agent_duty": False,
    }
    assert section["numeric_score"] is False
    assert section["unknown_literal"] == "UNKNOWN"
    assert section["answer_requires_evidence"] is True
    assert {
        "recovered_agent_time",
        "founder_attention",
        "elapsed_acceleration",
    } <= set(section["non_equivalent_quantities"])


def test_every_question_cites_the_bound_strategic_value_record() -> None:
    section = _section()
    source = section["source"]
    lock = json.loads(
        (REPO / source["path"]).with_name("bundle.lock.json").read_text(encoding="utf-8")
    )
    composed = _composed(section)
    assert source["projection"] == lock["projection_profile"]["ref"]
    assert source["projection"] == "l9.projection/strategic-value@1"
    assert source["authority_revision"] == lock["authority"]["revision"]
    assert source["composition_digest"] == composed["composition_digest"]
    selected = {
        p["ref"]: p["binding"]
        for p in planner_mode.MODE.load_contract()["selection"]["projections"]
    }
    assert selected[source["projection"]] == source["binding"]
    invariant_ids = {i["id"] for i in composed["payload"]["invariants"]["invariants"]}
    assert source["governing_invariant"] in invariant_ids
    assert "qualitative_strategic_value_screen" in composed["payload"]["vocabulary"]["terms"]
    for question in section["questions"]:
        assert question["cites"], question["id"]
        for cite in question["cites"]:
            assert planner_mode._resolves(composed, cite), (question["id"], cite)


def test_each_mode_carries_only_its_own_appraisal_boundary() -> None:
    planner = planner_mode.MODE.load_contract()
    architect = architect_mode.MODE.load_contract()
    cto = cto_mode.MODE.load_contract()
    coding = yaml.safe_load(
        (REPO / "governance/coding-agent-mode/MODE.yaml").read_text(encoding="utf-8")
    )
    # Planner: campaign allocation (V1a). Architect: GAR alternatives (V1b). CTO: master-CTO
    # cross-repo scheduling and reporting-CTO bounded replanning (V1cd, #1534), declared in
    # cto_mode.SV_APPRAISALS unless the contract carries its own section.
    assert planner["strategic_value_appraisal"]["boundary"] == "campaign_allocation"
    assert architect["strategic_value_appraisal"]["boundary"] == "gar_alternatives"
    assert "strategic_value_appraisal" not in cto
    cto_section = cto.get(cto_mode.SV_APPRAISALS_KEY, cto_mode.SV_APPRAISALS)
    assert sorted(cto_section["boundaries"]) == sorted(
        ["master_cto_cross_repo_scheduling", "reporting_cto_bounded_replanning"]
    )
    for section in (
        planner["strategic_value_appraisal"],
        architect["strategic_value_appraisal"],
        cto_section,
    ):
        assert section["scope"]["coding_agent_duty"] is False
    # Coding agents and the CTO's child launch prompt carry none.
    assert cto_section["scope"]["child_launch_prompt"] is False
    assert not {"strategic_value_appraisal", cto_mode.SV_APPRAISALS_KEY} & set(coding)


# --- refusals -------------------------------------------------------------------------------


def _set(doc: dict[str, Any], dotted: str, value: Any) -> None:
    *parents, leaf = dotted.split(".")
    node = doc
    for part in parents:
        node = node[int(part)] if isinstance(node, list) else node[part]
    if isinstance(node, list):
        node[int(leaf)] = value
    else:
        node[leaf] = value


REFUSALS = [
    ("strategic_value_appraisal.scope.global_invariant", True, "SV_APPRAISAL_GLOBAL_INVARIANT"),
    ("strategic_value_appraisal.scope.per_task_preflight", True, "SV_APPRAISAL_PER_TASK_PREFLIGHT"),
    ("strategic_value_appraisal.scope.coding_agent_duty", True, "SV_APPRAISAL_CODING_AGENT_DUTY"),
    ("strategic_value_appraisal.scope", {}, "SV_APPRAISAL_GLOBAL_INVARIANT"),
    ("strategic_value_appraisal.numeric_score", True, "SV_APPRAISAL_NUMERIC_SCORE"),
    ("strategic_value_appraisal.score", 0.8, "SV_APPRAISAL_NUMERIC_SCORE"),
    ("strategic_value_appraisal.questions.0.weight", 2, "SV_APPRAISAL_NUMERIC_SCORE"),
    ("strategic_value_appraisal.result_shape", "scalar", "SV_APPRAISAL_NUMERIC_SCORE"),
    ("strategic_value_appraisal.boundary", "every_task", "SV_APPRAISAL_BOUNDARY"),
    (
        "strategic_value_appraisal.boundary",
        ["campaign_allocation", "gar_alternatives"],
        "SV_APPRAISAL_BOUNDARY",
    ),
    ("strategic_value_appraisal.kind", "strategic_value_assessment", "SV_APPRAISAL_KIND"),
    ("strategic_value_appraisal.unknown_literal", "n/a", "SV_APPRAISAL_UNKNOWN_LITERAL"),
    ("strategic_value_appraisal.answer_requires_evidence", False, "SV_APPRAISAL_EVIDENCE"),
    ("strategic_value_appraisal.questions.7.cites", [], "SV_APPRAISAL_QUESTION_UNSOURCED"),
    (
        "strategic_value_appraisal.questions.3.cites",
        ["#/payload/strategic_value_model/no_such_section"],
        "SV_APPRAISAL_QUESTION_UNSOURCED",
    ),
    (
        "strategic_value_appraisal.questions.0.cites",
        ["L9-SVQ-999"],
        "SV_APPRAISAL_QUESTION_UNSOURCED",
    ),
    (
        "strategic_value_appraisal.questions.7.interpretation",
        "global",
        "SV_APPRAISAL_QUESTION_UNSOURCED",
    ),
    ("strategic_value_appraisal.questions.2.id", "priority", "SV_APPRAISAL_QUESTIONS"),
    (
        "strategic_value_appraisal.source.composition_digest",
        "sha256:00",
        "SV_APPRAISAL_SOURCE_STALE",
    ),
    (
        "strategic_value_appraisal.source.projection",
        "l9.projection/strategic-planner-value@1",
        "SV_APPRAISAL_SOURCE_NOT_BOUND",
    ),
    ("strategic_value_appraisal.non_equivalent_quantities", [], "SV_APPRAISAL_NON_EQUIVALENT"),
]


@pytest.mark.parametrize(
    ("field", "value", "reason"), REFUSALS, ids=[r[0] + "=" + repr(r[1]) for r in REFUSALS]
)
def test_mode_refuses_a_contract_that_widens_or_scores_the_appraisal(
    tmp_path: Path, field: str, value: Any, reason: str
) -> None:
    doc = copy.deepcopy(_raw())
    _set(doc, field, value)
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    with pytest.raises(projection_mode.ContractError, match=reason):
        planner_mode.MODE.load_contract(path)
    report = planner_mode.MODE.evaluate(tmp_path, contract_path=path, session_id=SID)
    assert report["mode"] == "REJECTED"
    assert report["reason"].startswith(reason)


def test_mode_refuses_a_contract_without_the_appraisal(tmp_path: Path) -> None:
    doc = _raw()
    del doc["strategic_value_appraisal"]
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    report = planner_mode.MODE.evaluate(tmp_path, contract_path=path, session_id=SID)
    assert (report["mode"], report["reason"]) == ("REJECTED", "SV_APPRAISAL_ABSENT")


# --- answers: UNKNOWN is never defaulted ------------------------------------------------


def _answer(**overrides: Any) -> dict[str, Any]:
    return {
        "answer": "Removes the hand-repeated auditor binding repair for every later audit lane.",
        "status": "observed",
        "evidence": ["Quantum-L9/Cursor-Governance#1523"],
        **overrides,
    }


def test_full_answers_are_kept_with_their_evidence() -> None:
    record = planner_mode.appraise({q: _answer() for q in EIGHT}, _section())
    assert record["unknown"] == []
    assert record["numeric"] is False and record["action_permission"] is False
    assert record["boundary"] == "campaign_allocation"
    assert record["answers"]["objective"]["evidence"] == ["Quantum-L9/Cursor-Governance#1523"]


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "UNKNOWN",
        {"answer": "probably helps", "status": "hypothesized"},
        {"answer": "probably helps", "status": "hypothesized", "evidence": []},
        {"answer": "probably helps", "status": "hypothesized", "evidence": ["", "  "]},
        {"answer": "", "status": "observed", "evidence": ["x"]},
        {"status": "UNKNOWN"},
    ],
    ids=[
        "missing",
        "literal",
        "no-evidence",
        "empty-evidence",
        "blank-evidence",
        "no-answer",
        "status",
    ],
)
def test_an_answer_without_evidence_is_the_literal_unknown(raw: Any) -> None:
    answers = {q: _answer() for q in EIGHT}
    if raw is None:
        del answers["utilization"]
    else:
        answers["utilization"] = raw
    record = planner_mode.appraise(answers, _section())
    assert record["answers"]["utilization"] == "UNKNOWN"
    assert type(record["answers"]["utilization"]) is str
    assert record["unknown"] == ["utilization"]
    for qid in EIGHT[:-1]:
        assert isinstance(record["answers"][qid], dict)


def test_an_empty_appraisal_is_unknown_everywhere_and_defaults_nothing() -> None:
    record = planner_mode.appraise({}, _section())
    assert record["answers"] == dict.fromkeys(EIGHT, "UNKNOWN")
    assert record["unknown"] == EIGHT


@pytest.mark.parametrize(
    ("answers", "reason"),
    [
        ({"objective": _answer(score=0.7)}, "APPRAISAL_NUMERIC_VALUE"),
        ({"objective": 3}, "APPRAISAL_NUMERIC_VALUE"),
        ({"objective": _answer(answer=12.5)}, "APPRAISAL_NUMERIC_VALUE"),
        ({"priority": _answer()}, "APPRAISAL_UNKNOWN_QUESTION"),
        ({"objective": _answer(status="certain")}, "APPRAISAL_STATUS_UNKNOWN"),
        ({"objective": _answer(extra="x")}, "APPRAISAL_ANSWER_MALFORMED"),
        (
            {"utilization": _answer(quantities=["recovered_agent_time", "founder_attention"])},
            "APPRAISAL_NON_EQUIVALENT_QUANTITIES_COMBINED",
        ),
        (["objective"], "APPRAISAL_NOT_A_MAPPING"),
    ],
)
def test_a_scored_or_conflated_appraisal_is_refused(answers: Any, reason: str) -> None:
    with pytest.raises(planner_mode.AppraisalError, match=reason):
        planner_mode.appraise(answers, _section())


def test_one_non_equivalent_quantity_per_answer_is_kept_distinct() -> None:
    answers = {
        "utilization": _answer(quantities=["founder_attention"]),
        "future_work_eliminated": _answer(quantities=["recovered_agent_time"]),
    }
    record = planner_mode.appraise(answers, _section())
    assert record["answers"]["utilization"]["quantities"] == ["founder_attention"]
    assert record["answers"]["future_work_eliminated"]["quantities"] == ["recovered_agent_time"]


# --- the mode stays a mode ------------------------------------------------------------------


def test_planner_mode_is_still_the_planner_projection_mode_and_goes_active(tmp_path: Path) -> None:
    assert planner_mode.MODE == projection_mode.ProjectionMode("planner")
    planner_mode.MODE.request(tmp_path, session_id=SID)

    def admitted(_binding: Path, _root: Path | None) -> dict[str, str]:
        return {"status": projection_mode.ADMITTED, "reason": "test"}

    report = planner_mode.MODE.evaluate(tmp_path, verify=admitted, session_id=SID)
    assert report["mode"] == "ACTIVE"


def test_cli_appraise_prints_the_normalized_record(tmp_path: Path) -> None:
    answers = tmp_path / "answers.yaml"
    answers.write_text(yaml.safe_dump({"objective": _answer(), "beneficiary": "UNKNOWN"}), "utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy/planner_mode.py"),
            "appraise",
            "--answers",
            str(answers),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    record = json.loads(proc.stdout)
    assert record["schema"] == "l9.planner-sv-appraisal/v1"
    assert record["answers"]["beneficiary"] == "UNKNOWN"
    assert "objective" not in record["unknown"]
    answers.write_text(yaml.safe_dump({"objective": {"score": 9}}), "utf-8")
    refused = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy/planner_mode.py"),
            "appraise",
            "--answers",
            str(answers),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode == 1
    assert json.loads(refused.stdout)["status"] == "REJECTED"
