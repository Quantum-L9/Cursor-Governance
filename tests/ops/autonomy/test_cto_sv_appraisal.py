"""V1cd: qualitative SV appraisal at exactly the two CTO boundaries.

(c) master CTO cross-repository scheduling and (d) reporting CTO bounded replanning, the latter
tied to L9-AUTONOMY-002's affected closure. V1a's question set and normalization are reused by
reference; the appraisal is never global, never per-task, never a coding-agent duty, never in the
child launch prompt, and never numeric.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import planner_mode  # noqa: E402
import projection_mode  # noqa: E402

SID = "session-v1cd"
SV = "l9.projection/strategic-value@1"
MASTER = "master_cto_cross_repo_scheduling"
REPORTING = "reporting_cto_bounded_replanning"


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in cto_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def _admitted(binding: Path, _root: Path | None) -> dict:
    return {"status": cto_mode.ADMITTED, "reason": "ADMITTED"}


def _active(tmp_path: Path, verify=_admitted, **kwargs) -> dict:
    cto_mode.request(tmp_path, session_id=SID, **kwargs)
    return cto_mode.evaluate(tmp_path, verify=verify, session_id=SID, **kwargs)


def _evidenced(text: str = "x") -> dict:
    return {"answer": text, "status": "observed", "evidence": ["PR #1526 reach matrix"]}


# --- effective view --------------------------------------------------------------------------


def test_active_view_carries_exactly_the_two_boundary_appraisals(tmp_path: Path) -> None:
    report = _active(tmp_path)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    projected = report["projected_operating_protocol"]
    entries = projected["strategic_value_appraisals"]
    assert sorted(entries) == sorted([MASTER, REPORTING])
    for boundary, entry in entries.items():
        assert entry["boundary"] == boundary
        assert entry["source_projection"] == SV
        # D-3 (2026-12-18): CTO mode no longer binds strategic-value@1, so both
        # boundary entries report UNAVAILABLE. Appraisal code and CLI stay.
        assert entry["status"] == "UNAVAILABLE"
        assert SV in str(entry.get("reason") or "")
        assert entry["kind"] == "qualitative_strategic_value_screen"
        assert entry["questions_ref"] == (
            "governance/planner-mode/MODE.yaml#/strategic_value_appraisal/questions"
        )
        assert entry["numeric_score"] is False and entry["grants_permission"] is False
    assert entries[MASTER]["requires"] == "cross_repository_choice"
    reporting = entries[REPORTING]
    # The affected-closure scope stays L9-AUTONOMY-002; the replanning entry it attaches to
    # is L9-AUTONOMY-003 (doc 05 item B).
    assert reporting["closure_invariant"] == "L9-AUTONOMY-002"
    assert reporting["attached_to"] == "bounded_replanning"
    assert projected["bounded_replanning"]["invariant"] == "L9-AUTONOMY-003"
    # The contract's own operating_protocol stays exactly the contract's.
    assert report["operating_protocol"] == cto_mode.load_contract()["operating_protocol"]


def test_explicit_contract_that_still_loads_strategic_value_keeps_bound_coverage(
    tmp_path: Path,
) -> None:
    """BOUND coverage stays: an explicit contract that still selects the view binds it."""
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    refs = [entry["ref"] for entry in doc["selection"]["projections"]]
    if SV not in refs:
        doc["selection"]["projections"].append(
            {
                "ref": SV,
                "binding": "governance/projection-bindings/strategic-value.yaml",
                "required": True,
                "purpose": "Portfolio prioritization, value tradeoffs",
            }
        )
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    report = _active(tmp_path, contract_path=path)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    entries = report["projected_operating_protocol"]["strategic_value_appraisals"]
    composed = json.loads(
        (REPO / "generated/governance/domain_strategic_value/composed.json").read_text()
    )
    for entry in entries.values():
        assert entry["status"] == "BOUND"
        assert entry["composition_digest"] == composed["composition_digest"]


def test_questions_are_v1a_by_reference_not_a_copy() -> None:
    section = cto_mode.planner_sv_section()
    assert [q["id"] for q in section["questions"]] == list(planner_mode.QUESTIONS)
    source = (REPO / "ops/autonomy/cto_mode.py").read_text()
    for question in section["questions"]:
        assert question["asks"] not in source


def test_unloaded_strategic_value_names_both_entries_unavailable(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    for entry in doc["selection"]["projections"]:
        if entry["ref"] == SV:
            entry["required"] = False
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))

    def sv_blocked(binding: Path, _root: Path | None) -> dict:
        ref = yaml.safe_load(binding.read_text())["input"]["authority"]["projection_profile_ref"]
        status = "BLOCKED" if ref == SV else cto_mode.ADMITTED
        return {"status": status, "reason": status}

    report = _active(tmp_path, verify=sv_blocked, contract_path=path)
    assert report["mode"] == "ACTIVE"
    entries = report["projected_operating_protocol"]["strategic_value_appraisals"]
    assert {e["status"] for e in entries.values()} == {"UNAVAILABLE"}


def test_off_mode_carries_no_appraisal(tmp_path: Path) -> None:
    report = cto_mode.evaluate(tmp_path, verify=_admitted, session_id=SID)
    assert report["mode"] == "OFF"
    assert "projected_operating_protocol" not in report


# --- never in the child launch prompt --------------------------------------------------------


def test_child_launch_prompt_carries_no_appraisal_duty(tmp_path: Path) -> None:
    env = {
        **os.environ,
        "L9_STUB_REVISION": projection_mode.launch_preflight({}, Path("/nonexistent"))[
            "stub_revision_expected"
        ],
    }
    for name in cto_mode.SESSION_ENVS:
        env.pop(name, None)
    child = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy/cto_mode.py"),
            "child-prompt",
            "--cto-session",
            "s",
            "--workspace",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert child.returncode == 0, child.stdout + child.stderr
    text = child.stdout.lower()
    for marker in ("appraisal", "strategic value", "strategic_value", "qualitative_strategic"):
        assert marker not in text, marker


# --- contract refusals -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda s: s["scope"].update(global_invariant=True), "SV_APPRAISAL_GLOBAL_INVARIANT"),
        (lambda s: s["scope"].update(per_task_preflight=True), "SV_APPRAISAL_PER_TASK_PREFLIGHT"),
        (lambda s: s["scope"].update(coding_agent_duty=True), "SV_APPRAISAL_CODING_AGENT_DUTY"),
        (lambda s: s["scope"].update(child_launch_prompt=True), "SV_APPRAISAL_CODING_AGENT_DUTY"),
        (lambda s: s.update(numeric_score=True), "SV_APPRAISAL_NUMERIC_SCORE"),
        (lambda s: s.update(weights={"objective": 2}), "SV_APPRAISAL_NUMERIC_SCORE"),
        (lambda s: s.update(result_shape="score"), "SV_APPRAISAL_NUMERIC_SCORE"),
        (lambda s: s.update(unknown_literal="n/a"), "SV_APPRAISAL_UNKNOWN_LITERAL"),
        (
            lambda s: s.update(source_projection="l9.projection/x@1"),
            "SV_APPRAISAL_SOURCE_NOT_BOUND",
        ),
        (
            lambda s: s["boundaries"].update(campaign_allocation={"requires": "x"}),
            "SV_APPRAISAL_BOUNDARY",
        ),
        (
            lambda s: s["boundaries"][REPORTING].update(closure_invariant="L9-X"),
            "SV_APPRAISAL_CLOSURE_UNBOUND",
        ),
    ],
)
def test_contract_that_widens_or_scores_the_appraisal_is_rejected(mutate, reason: str) -> None:
    section = copy.deepcopy(cto_mode.SV_APPRAISALS)
    mutate(section)
    with pytest.raises(cto_mode.ContractError, match=reason):
        cto_mode.check_sv_appraisals(section)


def test_mode_rejects_a_contract_section_that_makes_it_global(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    section = copy.deepcopy(cto_mode.SV_APPRAISALS)
    section["scope"]["global_invariant"] = True
    doc["strategic_value_appraisals"] = section
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    report = cto_mode.evaluate(tmp_path, contract_path=path, verify=_admitted, session_id=SID)
    assert report["mode"] == "REJECTED"
    assert report["reason"] == "SV_APPRAISAL_GLOBAL_INVARIANT"


# --- boundary appraisals ---------------------------------------------------------------------


def test_unevidenced_answers_are_unknown_never_defaulted() -> None:
    record = cto_mode.appraise_boundary(
        MASTER,
        {
            "repositories": ["Quantum-L9/Cursor-Governance", "Quantum-L9/.github"],
            "answers": {
                "objective": _evidenced("ship the gate"),
                "beneficiary": {"answer": "operators", "status": "hypothesized"},
            },
        },
    )
    assert record["boundary"] == MASTER and record["numeric"] is False
    assert record["answers"]["objective"]["evidence"] == ["PR #1526 reach matrix"]
    assert record["answers"]["beneficiary"] == "UNKNOWN"
    assert "beneficiary" in record["downgraded_for_missing_evidence"]
    assert set(record["unknown"]) == set(planner_mode.QUESTIONS) - {"objective"}
    assert record["boundary_scope"] == {
        "repositories": ["Quantum-L9/.github", "Quantum-L9/Cursor-Governance"]
    }


@pytest.mark.parametrize(
    ("answers", "reason"),
    [
        ({"objective": {**_evidenced(), "evidence": "PR #1"}}, "evidence is not a list"),
        (
            {"objective": {**_evidenced(), "quantities": "founder_attention"}},
            "quantities is not a list",
        ),
        ({"objective": 3}, "APPRAISAL_NUMERIC_VALUE"),
        ({"objective": {**_evidenced(), "score": "high"}}, "APPRAISAL_NUMERIC_VALUE"),
        (
            {
                "objective": {
                    **_evidenced(),
                    "quantities": ["recovered_agent_time", "founder_attention"],
                }
            },
            "APPRAISAL_NON_EQUIVALENT_QUANTITIES_COMBINED",
        ),
    ],
)
def test_scalar_evidence_quantities_and_numbers_are_refused(answers: dict, reason: str) -> None:
    with pytest.raises(planner_mode.AppraisalError, match=reason):
        cto_mode.appraise_boundary(MASTER, {"repositories": ["a/b", "c/d"], "answers": answers})


def test_master_boundary_requires_a_cross_repository_choice() -> None:
    with pytest.raises(planner_mode.AppraisalError, match="APPRAISAL_NOT_CROSS_REPOSITORY"):
        cto_mode.appraise_boundary(MASTER, {"repositories": ["a/b", "a/b"], "answers": {}})


def test_reporting_boundary_stays_inside_the_affected_closure() -> None:
    closure = {"blocker": "G1 AUDIT FAIL #1523", "affected": ["G1"], "choice": ["G1"]}
    record = cto_mode.appraise_boundary(REPORTING, {"closure": closure, "answers": {}})
    assert record["boundary_scope"]["closure_invariant"] == "L9-AUTONOMY-002"
    assert record["boundary_scope"]["choice"] == ["G1"]
    assert record["unknown"] == list(planner_mode.QUESTIONS)
    outside = {**closure, "choice": ["G1", "A1"]}
    with pytest.raises(planner_mode.AppraisalError, match="APPRAISAL_OUTSIDE_AFFECTED_CLOSURE"):
        cto_mode.appraise_boundary(REPORTING, {"closure": outside, "answers": {}})
    with pytest.raises(planner_mode.AppraisalError, match="APPRAISAL_CLOSURE_MALFORMED"):
        cto_mode.appraise_boundary(REPORTING, {"closure": {"blocker": "x"}, "answers": {}})


def test_unknown_boundary_is_refused() -> None:
    with pytest.raises(planner_mode.AppraisalError, match="APPRAISAL_BOUNDARY_UNKNOWN"):
        cto_mode.appraise_boundary("campaign_allocation", {"answers": {}})


def test_cli_appraise_normalizes_and_refuses(tmp_path: Path) -> None:
    request = tmp_path / "request.yaml"
    request.write_text(
        yaml.safe_dump({"repositories": ["a/b", "c/d"], "answers": {"objective": _evidenced()}})
    )
    script = str(REPO / "ops/autonomy/cto_mode.py")
    ok = subprocess.run(
        [sys.executable, script, "appraise", "--boundary", MASTER, "--request", str(request)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert json.loads(ok.stdout)["boundary"] == MASTER
    request.write_text(yaml.safe_dump({"repositories": ["a/b"], "answers": {}}))
    refused = subprocess.run(
        [sys.executable, script, "appraise", "--boundary", MASTER, "--request", str(request)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode == 1
    assert json.loads(refused.stdout) == {
        "status": "REJECTED",
        "reason": "APPRAISAL_NOT_CROSS_REPOSITORY",
    }
