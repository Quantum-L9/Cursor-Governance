"""Lane scu-V1b: qualitative Strategic Value appraisal at the GAR alternatives boundary.

Architect mode appraises each feasible survivor of A2's hard constraints with V1a's appraisal
(the same eight questions and strategic-value@1 citations, by reference to planner mode's
contract), and never appraises an eliminated alternative (docs/campaigns/scu-2026-12/V1b-spec.md).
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

CONTRACT = REPO / "governance/architect-mode/MODE.yaml"
SID = "architect-sv-session"


@pytest.fixture(autouse=True)
def _isolate_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(env, raising=False)


def _raw() -> dict[str, Any]:
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))


def _answer(**overrides: Any) -> dict[str, Any]:
    return {
        "answer": "Reuses the admitted pattern; removes a bespoke adapter.",
        "status": "observed",
        "evidence": ["generated/governance/architecture/composed.json"],
        **overrides,
    }


def _feasible(ref: str, **answers: Any) -> dict[str, Any]:
    return {"ref": ref, "eliminated": False, "answers": answers}


def _eliminated(ref: str, violated: str = "precondition: requires a write lock") -> dict:
    return {"ref": ref, "eliminated": True, "violated": violated}


# --- the contract --------------------------------------------------------------------------


def test_contract_defines_the_appraisal_inside_a2_for_feasible_alternatives_only() -> None:
    doc = architect_mode.MODE.load_contract()
    section = doc["strategic_value_appraisal"]
    assert section["kind"] == "qualitative_strategic_value_screen"
    assert section["boundary"] == "gar_alternatives"
    assert section["within"] == "alternative_evaluation.strategic_value_comparison"
    assert section["applies_to"] == "feasible_alternatives_only"
    assert section["may_appraise_eliminated_alternative"] is False
    assert section["scope"] == {
        "global_invariant": False,
        "per_task_preflight": False,
        "coding_agent_duty": False,
    }
    assert section["numeric_score"] is False
    # A2's order is unchanged: hard constraints first, then the comparison this sits in.
    assert doc["alternative_evaluation"]["order"] == [
        "hard_constraints",
        "strategic_value_comparison",
    ]


def test_questions_and_citations_are_v1a_by_reference_not_a_second_copy() -> None:
    section = architect_mode.MODE.load_contract()["strategic_value_appraisal"]
    assert "questions" not in section
    assert section["semantics"]["contract"] == "governance/planner-mode/MODE.yaml"
    assert section["semantics"]["section"] == "strategic_value_appraisal"
    shared = architect_mode.appraisal_semantics()
    planner = planner_mode.MODE.load_contract()["strategic_value_appraisal"]
    assert shared == planner
    assert [q["id"] for q in shared["questions"]] == list(planner_mode.QUESTIONS)
    assert shared["source"]["projection"] == "l9.projection/strategic-value@1"
    selected = {
        p["ref"]: p["binding"]
        for p in architect_mode.MODE.load_contract()["selection"]["projections"]
    }
    assert selected[shared["source"]["projection"]] == shared["source"]["binding"]


def test_the_appraisal_boundaries_split_across_modes_as_on_main() -> None:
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


# --- contract refusals ----------------------------------------------------------------------


def _set(doc: dict[str, Any], dotted: str, value: Any) -> None:
    *parents, leaf = dotted.split(".")
    node = doc
    for part in parents:
        node = node[part]
    node[leaf] = value


REFUSALS = [
    ("scope.global_invariant", True, "SV_APPRAISAL_GLOBAL_INVARIANT"),
    ("scope.per_task_preflight", True, "SV_APPRAISAL_PER_TASK_PREFLIGHT"),
    ("scope.coding_agent_duty", True, "SV_APPRAISAL_CODING_AGENT_DUTY"),
    ("scope", {}, "SV_APPRAISAL_GLOBAL_INVARIANT"),
    ("numeric_score", True, "SV_APPRAISAL_NUMERIC_SCORE"),
    ("weight", 0.5, "SV_APPRAISAL_NUMERIC_SCORE"),
    ("boundary", "campaign_allocation", "SV_APPRAISAL_BOUNDARY"),
    ("boundary", ["gar_alternatives", "every_task"], "SV_APPRAISAL_BOUNDARY"),
    ("kind", "strategic_value_assessment", "SV_APPRAISAL_KIND"),
    ("unknown_literal", "none", "SV_APPRAISAL_UNKNOWN_LITERAL"),
    ("applies_to", "all_alternatives", "SV_APPRAISAL_ADMITS_ELIMINATED"),
    ("may_appraise_eliminated_alternative", True, "SV_APPRAISAL_ADMITS_ELIMINATED"),
    ("per_alternative", False, "SV_APPRAISAL_ADMITS_ELIMINATED"),
    ("within", "pattern_first_consumption", "SV_APPRAISAL_OUTSIDE_ALTERNATIVE_EVALUATION"),
    ("questions", [{"id": "objective", "cites": ["L9-SVQ-001"]}], "SV_APPRAISAL_SECOND_COPY"),
    ("semantics.contract", "governance/cto-mode/MODE.yaml", "SV_APPRAISAL_SEMANTICS"),
]


@pytest.mark.parametrize(("field", "value", "reason"), REFUSALS, ids=[r[0] for r in REFUSALS])
def test_mode_refuses_a_contract_that_widens_scores_or_copies_the_appraisal(
    tmp_path: Path, field: str, value: Any, reason: str
) -> None:
    doc = copy.deepcopy(_raw())
    _set(doc["strategic_value_appraisal"], field, value)
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    with pytest.raises(projection_mode.ContractError, match=reason):
        architect_mode.MODE.load_contract(path)
    report = architect_mode.MODE.evaluate(tmp_path, contract_path=path, session_id=SID)
    assert report["mode"] == "REJECTED"
    assert report["reason"].startswith(reason)


def test_mode_refuses_a_contract_without_the_appraisal(tmp_path: Path) -> None:
    doc = _raw()
    del doc["strategic_value_appraisal"]
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    report = architect_mode.MODE.evaluate(tmp_path, contract_path=path, session_id=SID)
    assert (report["mode"], report["reason"]) == ("REJECTED", "SV_APPRAISAL_ABSENT")


def test_mode_refuses_when_the_shared_semantics_do_not_load(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_contract: dict) -> dict:
        raise projection_mode.ContractError("SV_APPRAISAL_QUESTION_UNSOURCED: objective")

    monkeypatch.setattr(planner_mode, "check_appraisal", broken)
    with pytest.raises(projection_mode.ContractError, match="SV_APPRAISAL_SEMANTICS_UNRESOLVED"):
        architect_mode.MODE.load_contract()


# --- appraising alternatives ----------------------------------------------------------------


def test_only_feasible_survivors_are_appraised_and_eliminated_ones_pass_through() -> None:
    record = architect_mode.appraise_alternatives(
        [
            _feasible("pattern:a", objective=_answer(), beneficiary=_answer()),
            _eliminated("pattern:b"),
            _feasible("pattern:c"),
        ]
    )
    assert record["boundary"] == "gar_alternatives"
    assert set(record["appraised"]) == {"pattern:a", "pattern:c"}
    assert record["eliminated"] == [
        {"ref": "pattern:b", "violated": "precondition: requires a write lock"}
    ]
    assert record["numeric"] is False and record["action_permission"] is False
    assert record["appraised"]["pattern:a"]["answers"]["objective"]["status"] == "observed"
    assert record["appraised"]["pattern:c"]["answers"] == dict.fromkeys(
        planner_mode.QUESTIONS, "UNKNOWN"
    )


@pytest.mark.parametrize(
    "raw",
    [
        {"answer": "probably", "status": "hypothesized"},
        {"answer": "probably", "status": "hypothesized", "evidence": []},
        "UNKNOWN",
        {"status": "UNKNOWN"},
    ],
    ids=["no-evidence", "empty-evidence", "literal", "status"],
)
def test_a_missing_or_unevidenced_answer_is_the_literal_unknown(raw: Any) -> None:
    record = architect_mode.appraise_alternatives([_feasible("pattern:a", utilization=raw)])
    assert record["appraised"]["pattern:a"]["answers"]["utilization"] == "UNKNOWN"
    assert type(record["appraised"]["pattern:a"]["answers"]["utilization"]) is str


@pytest.mark.parametrize(
    ("alternatives", "reason"),
    [
        (
            [_feasible("pattern:a"), {**_eliminated("pattern:b"), "answers": {}}],
            "APPRAISAL_OF_ELIMINATED_ALTERNATIVE",
        ),
        (
            [
                _feasible("pattern:a"),
                {**_eliminated("pattern:b"), "answers": {"objective": _answer()}},
            ],
            "APPRAISAL_OF_ELIMINATED_ALTERNATIVE",
        ),
        ([_feasible("pattern:a"), _eliminated("pattern:b", violated="")], "ELIMINATION_REASON"),
        ([_eliminated("pattern:b")], "NO_FEASIBLE_ALTERNATIVE"),
        ([_feasible("pattern:a", objective=_answer(score=0.9))], "APPRAISAL_NUMERIC_VALUE"),
        ([{**_feasible("pattern:a"), "rank": 1}], "APPRAISAL_NUMERIC_VALUE"),
        (
            [_feasible("pattern:a", objective=_answer(evidence="see doc"))],
            "APPRAISAL_ANSWER_MALFORMED",
        ),
        (
            [
                _feasible(
                    "pattern:a",
                    objective=_answer(quantities="recovered_agent_time founder_attention"),
                )
            ],
            "APPRAISAL_ANSWER_MALFORMED",
        ),
        (
            [
                _feasible(
                    "pattern:a",
                    objective=_answer(quantities=["recovered_agent_time", "founder_attention"]),
                )
            ],
            "APPRAISAL_NON_EQUIVALENT_QUANTITIES_COMBINED",
        ),
        ([_feasible("pattern:a"), _feasible("pattern:a")], "ALTERNATIVE_DUPLICATE"),
        ([{"ref": "pattern:a", "answers": {}}], "ALTERNATIVE_MALFORMED"),
        ([{**_feasible("pattern:a"), "violated": "x"}], "ALTERNATIVE_MALFORMED"),
        ({"pattern:a": {}}, "ALTERNATIVES_NOT_A_LIST"),
        ([], "ALTERNATIVES_NOT_A_LIST"),
    ],
)
def test_an_appraisal_that_rescues_scores_or_misshapes_is_refused(
    alternatives: Any, reason: str
) -> None:
    with pytest.raises(planner_mode.AppraisalError, match=reason):
        architect_mode.appraise_alternatives(alternatives)


# --- the mode stays a mode ------------------------------------------------------------------


def test_architect_mode_still_goes_active(tmp_path: Path) -> None:
    architect_mode.MODE.request(tmp_path, session_id=SID)

    def admitted(_binding: Path, _root: Path | None) -> dict[str, str]:
        return {"status": projection_mode.ADMITTED, "reason": "test"}

    report = architect_mode.MODE.evaluate(tmp_path, verify=admitted, session_id=SID)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    assert "strategic_value_appraisal" in architect_mode.MODE.load_contract()


def test_cli_appraise_prints_the_record_and_refuses_an_eliminated_appraisal(
    tmp_path: Path,
) -> None:
    script = str(REPO / "ops/autonomy/architect_mode.py")
    path = tmp_path / "alternatives.yaml"
    path.write_text(
        yaml.safe_dump([_feasible("pattern:a", objective=_answer()), _eliminated("pattern:b")]),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, script, "appraise", "--alternatives", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    record = json.loads(proc.stdout)
    assert record["schema"] == "l9.architect-sv-appraisal/v1"
    assert [e["ref"] for e in record["eliminated"]] == ["pattern:b"]
    path.write_text(
        yaml.safe_dump([_feasible("pattern:a"), {**_eliminated("pattern:b"), "answers": {}}]),
        encoding="utf-8",
    )
    refused = subprocess.run(
        [sys.executable, script, "appraise", "--alternatives", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode == 1
    assert "APPRAISAL_OF_ELIMINATED_ALTERNATIVE" in json.loads(refused.stdout)["reason"]
