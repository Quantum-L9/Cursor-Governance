"""Decision-level utilization: does an architecture record account for the semantics GAR binds?

Three recorded tasks (``fixtures/architecture-synthesis``) are re-judged against the architecture
view bound today. Their prompts name no pattern. Evidence anchors live in other repositories, so
these tests stub their resolution and prove the git resolver separately; the campaign record
(docs/campaigns/L9-GAR-SUCCESSOR-CONVERGENCE-01) holds the run that resolved them for real.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills/l9-global-architect"
SCRIPT = PACK / "scripts/validate_architecture_synthesis.py"
RECORDS = PACK / "fixtures/architecture-synthesis"
VIEW = REPO / "generated/governance/domain_architecture_v2/composed.json"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("validate_architecture_synthesis", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v = _load()
COMPOSED = json.loads(VIEW.read_text(encoding="utf-8"))
CATALOG = {p["id"]: p for p in COMPOSED["payload"]["architecture_patterns"]["patterns"]}
CONTRACT = v.architect_mode.load_contract()
INVARIANTS = {
    i["id"]
    for path in (REPO / "generated/governance").glob("domain_*/composed.json")
    for i in json.loads(path.read_text(encoding="utf-8"))["payload"]
    .get("invariants", {})
    .get("invariants", [])
}
SV_DIGEST = "sha256:strategic-value-view"


def _p(name: str) -> str:
    return f"l9.pattern/{name}@1"


def _record(name: str) -> dict[str, Any]:
    """A recorded decision, re-stated against the view bound today (its own digest is history)."""
    record = v.load_record(RECORDS / f"{name}.yaml")
    record["semantics"]["composition_digest"] = COMPOSED["composition_digest"]
    record["semantics"]["strategic_value_composition_digest"] = SV_DIGEST
    return record


def _judge(record: dict[str, Any], resolve: Any = lambda _entry: None) -> dict[str, Any]:
    return v.check(
        record,
        composed=COMPOSED,
        contract=CONTRACT,
        known_invariants=INVARIANTS,
        resolve=resolve,
        strategic_value_digest=SV_DIGEST,
    )


def _codes(report: dict[str, Any]) -> set[str]:
    return {item["code"] for item in report["violations"]}


def _entry(record: dict[str, Any], field: str, name: str) -> dict[str, Any]:
    return next(e for e in record["output"][field] if e["ref"] == _p(name))


# --- recorded tasks against selections other people declared ------------------------------------

# Declared by the owning repositories, not by this test's author. The recorded decision must
# contain them; what it adds is asserted too, so a silent change of either side is visible.
DECLARED = {
    # l9-state@24f183e9 product-topology.yaml architecture.required_pattern_refs
    "state-service": {
        "runnable-node",
        "semantic-core-gate-adapter",
        "authority-candidate-admission",
        "immutable-revisioned-state",
        "provider-neutral-persistence",
        "atomic-state-receipt-journal-outbox",
    },
    # l9-graphiti-memory@1e6fe3c2 product-topology.yaml architecture.required_pattern_refs
    "memory-product": {"dependency-package"},
    # Cursor-Governance ADR-0062 decisions 1 and 2
    "evidence-page": {
        "read-model-non-authority",
        "facts-plus-lineage-compiled-views",
        "session-projection-cache",
        "control-plane-execution-plane-separation",
    },
}
ADDED = {
    "state-service": {"reference-model-conformance", "fixture-backed-conformance"},
    "memory-product": {
        "semantic-core-provider-adapter",
        "reference-model-conformance",
        "read-model-non-authority",
        "atomic-state-receipt-journal-outbox",
    },
    "evidence-page": set(),
}
REJECTED = {
    "memory-product": {"runnable-node", "semantic-core-gate-adapter"},  # forbidden_pattern_refs
    "evidence-page": {"canonical-source-derived-projections"},  # ADR-0062 decision 3
}
STATUS = {"state-service": "UNRESOLVED", "memory-product": "PASS", "evidence-page": "PASS"}


@pytest.mark.parametrize("name", sorted(DECLARED))
def test_a_recorded_task_accounts_for_the_whole_bound_catalog(name: str) -> None:
    report = _judge(_record(name))
    assert report["violations"] == []
    assert report["status"] == STATUS[name]
    used = report["utilization"]
    assert used["patterns_disposed"] == used["patterns_in_catalog"] == len(CATALOG)
    assert set(used["selected"]) == {_p(n) for n in DECLARED[name] | ADDED[name]}


@pytest.mark.parametrize("name", sorted(REJECTED))
def test_a_recorded_task_rejects_what_its_owner_excluded(name: str) -> None:
    record = _record(name)
    for pattern in REJECTED[name]:
        assert _entry(record, "rejected_pattern_refs", pattern)["reason"]["class"] in v.ELIMINATED


@pytest.mark.parametrize("name", sorted(DECLARED))
def test_a_recorded_prompt_names_no_pattern(name: str) -> None:
    prompt = v.load_record(RECORDS / f"{name}.yaml")["task"]["prompt"].lower()
    words = re.sub(r"[-_\s]+", " ", prompt)
    for ref in CATALOG:
        short = ref.removeprefix("l9.pattern/").split("@")[0]
        assert ref not in prompt and short.replace("-", " ") not in words, ref
    assert "pattern" not in words


def test_an_obliged_pattern_with_an_unmet_precondition_is_unresolved_never_a_pass() -> None:
    record = _record("state-service")
    assert _judge(record)["open_preconditions"] == [
        {
            "pattern_ref": _p("semantic-core-gate-adapter"),
            "precondition": "capability_identity_is_registered",
            "gap": "gap/state-capability-registration",
        }
    ]
    record["output"]["unresolved_pattern_gaps"] = []
    report = _judge(record)
    assert report["status"] == "FAIL" and "PRECONDITION_UNSATISFIED" in _codes(report)


# --- obligations are computed from the bound view, not read from the record ----------------------


def test_obligations_come_from_kind_archetype_lineage_and_rules() -> None:
    owed = v.obligations(COMPOSED["payload"], _record("state-service")["inputs"])
    assert set(owed["required"]) == {
        _p("runnable-node"),
        _p("semantic-core-gate-adapter"),
        _p("authority-candidate-admission"),
        _p("immutable-revisioned-state"),
    }
    # The extended archetype's recommendation reaches the archetype that extends it.
    assert (
        "l9.node-archetype/semantic-capability@1"
        in owed["recommended"][_p("semantic-core-provider-adapter")]
    )


def test_a_kind_exception_displaces_only_for_its_exact_product() -> None:
    inputs = _record("memory-product")["inputs"]
    owed = {o["obligation"] for o in v.obligations(COMPOSED["payload"], inputs)["derived"]}
    assert "local_composition" not in owed
    assert "no_independent_constellation_runtime_identity" in owed
    inputs["product_topology"]["product_ref"] = "some-other-product"
    owed = {o["obligation"] for o in v.obligations(COMPOSED["payload"], inputs)["derived"]}
    assert "local_composition" in owed
    record = _record("memory-product")
    record["inputs"] = inputs
    assert "KIND_EXCEPTION_NOT_BOUND" in _codes(_judge(record))


# --- negative controls: each defect is refused by name -------------------------------------------


def _drop(field: str, name: str) -> Any:
    def mutate(r: dict[str, Any]) -> None:
        r["output"][field] = [e for e in r["output"][field] if e["ref"] != _p(name)]

    return mutate


def _unadmitted(r: dict[str, Any]) -> None:
    r["output"]["selected_pattern_refs"].append({"ref": _p("event-sourced-everything")})


def _required_rejected(r: dict[str, Any]) -> None:
    _drop("selected_pattern_refs", "dependency-package")(r)
    r["output"]["rejected_pattern_refs"].append(
        {"ref": _p("dependency-package"), "reason": {"class": "no_demand", "statement": "x"}}
    )


def _precondition_unmet(r: dict[str, Any]) -> None:
    entry = _entry(r, "selected_pattern_refs", "semantic-core-provider-adapter")
    entry["preconditions"][0]["satisfied"] = False


def _precondition_skipped(r: dict[str, Any]) -> None:
    _entry(r, "selected_pattern_refs", "semantic-core-provider-adapter")["preconditions"].pop()


def _forbidden_exercised(r: dict[str, Any]) -> None:
    _entry(r, "selected_pattern_refs", "dependency-package")["forbidden_uses"][0]["avoided"] = False


def _claim_without_evidence(r: dict[str, Any]) -> None:
    del _entry(r, "selected_pattern_refs", "dependency-package")["preconditions"][0]["evidence"]


def _node_pattern_in_a_dependency(r: dict[str, Any]) -> None:
    _drop("rejected_pattern_refs", "runnable-node")(r)
    r["output"]["selected_pattern_refs"].append({"ref": _p("runnable-node")})


def _cross_kind_archetype(r: dict[str, Any]) -> None:
    r["inputs"]["product_archetype_resolution"]["value"] = "l9.node-archetype/worker@1"


def _invented_reason(r: dict[str, Any]) -> None:
    reason = _entry(r, "rejected_pattern_refs", "fixture-backed-conformance")["reason"]
    reason["constraint"] = "team_prefers_otherwise"


def _recommended_dismissed(r: dict[str, Any]) -> None:
    _entry(r, "rejected_pattern_refs", "fixture-backed-conformance")["reason"] = {
        "class": "no_demand",
        "statement": "not needed",
    }


def _value_rescues_eliminated(r: dict[str, Any]) -> None:
    _entry(r, "rejected_pattern_refs", "runnable-node")["appraisal"] = {}


def _scored(r: dict[str, Any]) -> None:
    entry = _entry(r, "rejected_pattern_refs", "provider-neutral-persistence")
    entry["appraisal"]["objective"]["score"] = 7


def _preference_unappraised(r: dict[str, Any]) -> None:
    del _entry(r, "rejected_pattern_refs", "provider-neutral-persistence")["appraisal"]


def _obligation_dropped(r: dict[str, Any]) -> None:
    r["output"]["architecture_validation_requirements"].pop(0)


def _silent_invention(r: dict[str, Any]) -> None:
    r["output"]["architecture_ir"]["elements"].append({"id": "new-registry", "role": "new"})


def _capability_ignored(r: dict[str, Any]) -> None:
    r["inputs"]["desired_capabilities"].append("search_by_meaning")


def _invention_before_reuse(r: dict[str, Any]) -> None:
    r["output"]["unresolved_pattern_gaps"].append(
        {
            "id": "gap/x",
            "demand": "graph_vendor_can_be_replaced",
            "considered_pattern_refs": [_p("runnable-node")],
            "status": "candidate_requires_admission",
        }
    )


def _gap_self_admitted(r: dict[str, Any]) -> None:
    _capability_ignored(r)
    r["output"]["unresolved_pattern_gaps"].append(
        {
            "id": "gap/x",
            "demand": "search_by_meaning",
            "considered_pattern_refs": [_p("runnable-node")],
            "status": "admitted",
        }
    )


def _stale(r: dict[str, Any]) -> None:
    r["semantics"]["composition_digest"] = "sha256:an-earlier-view"


def _stale_value(r: dict[str, Any]) -> None:
    del r["semantics"]["strategic_value_composition_digest"]


def _own_output_format(r: dict[str, Any]) -> None:
    r["output"]["my_summary"] = []


def _condition_unanswered(r: dict[str, Any]) -> None:
    del r["inputs"]["product_topology"]["rule_conditions"]["effect_requirement"]


NEGATIVE = [
    (_drop("rejected_pattern_refs", "session-projection-cache"), "PATTERN_NOT_CONSIDERED"),
    (_unadmitted, "PATTERN_NOT_ADMITTED"),
    (_required_rejected, "REQUIRED_PATTERN_NOT_SELECTED"),
    (_precondition_unmet, "PRECONDITION_UNSATISFIED"),
    (_precondition_skipped, "PRECONDITION_NOT_EVALUATED"),
    (_forbidden_exercised, "FORBIDDEN_USE_EXERCISED"),
    (_claim_without_evidence, "EVIDENCE_ABSENT"),
    (_node_pattern_in_a_dependency, "PROHIBITED_COMBINATION"),
    (_cross_kind_archetype, "PROHIBITED_COMBINATION"),
    (_invented_reason, "REJECTION_CONSTRAINT_NOT_DECLARED"),
    (_recommended_dismissed, "EVIDENCE_ABSENT"),
    (_value_rescues_eliminated, "STRATEGIC_VALUE_REFUSED"),
    (_scored, "STRATEGIC_VALUE_REFUSED"),
    (_preference_unappraised, "PREFERENCE_NOT_APPRAISED"),
    (_obligation_dropped, "OBLIGATION_DROPPED"),
    (_silent_invention, "ELEMENT_WITHOUT_SOURCE"),
    (_capability_ignored, "CAPABILITY_UNACCOUNTED"),
    (_invention_before_reuse, "INVENTION_BEFORE_REUSE"),
    (_gap_self_admitted, "GAP_CLAIMS_ADMISSION"),
    (_stale, "SEMANTICS_STALE"),
    (_stale_value, "SEMANTICS_STALE"),
    (_own_output_format, "OUTPUT_FIELDS"),
    (_condition_unanswered, "RULE_CONDITION_UNRESOLVED"),
]


@pytest.mark.parametrize(
    ("mutate", "code"), NEGATIVE, ids=[f"{i:02d}-{code}" for i, (_, code) in enumerate(NEGATIVE)]
)
def test_a_defective_record_is_refused_by_name(mutate: Any, code: str) -> None:
    record = copy.deepcopy(_record("memory-product"))
    mutate(record)
    report = _judge(record)
    assert report["status"] == "FAIL"
    assert code in _codes(report), report["violations"]


@pytest.mark.parametrize("junk", [{}, {"output": []}, {"output": {"selected_pattern_refs": [3]}}])
def test_a_malformed_record_fails_and_does_not_crash(junk: dict[str, Any]) -> None:
    assert _judge(junk)["status"] == "FAIL"


def test_the_report_states_its_limits() -> None:
    report = _judge(_record("evidence-page"))
    assert "private_reasoning" in report["does_not_prove"]
    assert report["grants_permission"] is False
    assert report["evidence_anchors"]


# --- evidence is read from a commit --------------------------------------------------------------


def test_evidence_is_read_from_the_named_commit(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        return subprocess.run(
            ["git", "-C", str(tmp_path), *identity, *args],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    git("init", "-q")
    (tmp_path / "a.md").write_text("one owner\nper fact\n", encoding="utf-8")
    git("add", "a.md")
    git("commit", "-qm", "x")
    revision = git("rev-parse", "HEAD")
    resolve = v.git_resolver(
        {"o/r": tmp_path}, {"product_topology": {"x": 1}, "applicable_laws": []}
    )
    entry = {"repository": "o/r", "revision": revision, "path": "a.md", "quote": "one owner per"}
    assert resolve(entry) is None
    (tmp_path / "a.md").write_text("edited later\n", encoding="utf-8")
    assert resolve(entry) is None
    assert "quote absent" in str(resolve({**entry, "quote": "edited later"}))
    assert "does not resolve" in str(resolve({**entry, "path": "b.md"}))
    assert "full revision" in str(resolve({**entry, "revision": "HEAD"}))
    assert "no --repository-root" in str(resolve({**entry, "repository": "o/other"}))
    assert "malformed" in str(resolve({"claim": "trust me"}))
    assert resolve({"input": "product_topology"}) is None
    assert "is empty" in str(resolve({"input": "applicable_laws"}))


# --- no judgment without current admitted semantics ----------------------------------------------


@pytest.mark.parametrize("status", ["STALE", "REJECTED", "BLOCKED"])
def test_a_projection_that_is_not_current_blocks_the_judgment(
    status: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(v.projection_mode, "_verdict_store", lambda: None)
    monkeypatch.setattr(
        v.projection_mode, "run_verifier", lambda *_: {"status": status, "reason": "x"}
    )
    assert v.main([str(RECORDS / "evidence-page.yaml")]) == 3
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "BLOCKED"
    assert {b["status"] for b in report["blockers"]} == {status}


def test_a_standalone_pack_is_blocked_and_never_guesses(tmp_path: Path) -> None:
    script = tmp_path / "skills/l9-global-architect/scripts" / SCRIPT.name
    script.parent.mkdir(parents=True)
    shutil.copy(SCRIPT, script)
    done = subprocess.run(
        [sys.executable, str(script), "record.yaml"], capture_output=True, text=True, check=False
    )
    assert done.returncode == 3
    assert json.loads(done.stdout)["reason"] == "MODE_CONTROL_UNRESOLVED"


# --- obligations are listed for a decision already made (GAR-EVAL-066) ---------------------------

DECISION = {
    "objective": "every program gives the same answer",
    "governing_cause": {"statement": "one rule set, many checkers", "status": "inferred"},
    "authoritative_owner": "Shipping Standards",
    "decisive_intervention": "one checker package",
    "intervention_class": "BUILD_NEW",
    "work_expected_to_become_unnecessary": ["separate checkers"],
    "residual_work_still_required": ["approve the rules"],
}


@pytest.fixture
def owed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Any:
    """Run --owed on a record against the committed view, with whatever decision file is given."""
    ref = CONTRACT[v.architect_mode.SECTION]["projection"]
    monkeypatch.setattr(v, "bound_views", lambda _root: (CONTRACT, {ref: VIEW}, []))

    def run(record: dict[str, Any], decision: Any = None) -> tuple[int, dict[str, Any]]:
        paths = {"record": record, "decision": decision}
        for name, content in paths.items():
            (tmp_path / f"{name}.json").write_text(json.dumps(content), encoding="utf-8")
        flags = [] if decision is None else ["--first-order", str(tmp_path / "decision.json")]
        code = v.main([str(tmp_path / "record.json"), "--owed", *flags])
        return code, json.loads(capsys.readouterr().out)

    return run


def _inputs_only() -> dict[str, Any]:
    record = _record("state-service")
    del record["output"]
    return record


@pytest.mark.parametrize(
    "decision",
    [None, {}, [], {"candidates": []}, {"first_order_decision": {"objective": "x"}}],
)
def test_no_obligations_without_a_complete_first_order_decision(owed: Any, decision: Any) -> None:
    code, report = owed(_inputs_only(), decision)
    assert (code, report["reason"]) == (1, "INTERVENTION_SELECTION_UNBOUND")
    assert "derived" not in report


def test_the_listed_obligations_carry_the_event_a_run_must_show(owed: Any) -> None:
    code, report = owed(_inputs_only(), {"first_order_decision": DECISION, "other": 1})
    assert code == 0
    assert report["derived"]
    event = report["first_order_event"]
    assert event["event_type"] == "FIRST_ORDER_DECISION_BOUND"
    assert event["evidence_refs"] == [v.validate_run_state.decision_ref(DECISION)]
    assert v.validate_run_state._issued(event)


def test_a_record_that_already_holds_a_design_gets_no_event(owed: Any) -> None:
    """Asking again after designing lists obligations; it cannot show a decision came first."""
    code, report = owed(_record("state-service"), {"first_order_decision": DECISION})
    assert code == 0
    assert report["derived"]
    assert report["first_order_event"] is None
