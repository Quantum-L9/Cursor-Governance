"""Architect mode: opt-in binding of the architecture and strategic-planning domain projections."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import architect_mode  # noqa: E402
import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

SID = "session-a"
# The union of the required domains of l9.domain-consumer-binding/gar@3 (Quantum-L9/.github
# v3.65.0, ADR-060) and l9.domain-consumer-binding/strategic-planner@2 (v3.60.0, ADR-052).
GAR_REQUIRED = [
    "architecture",
    "governance",
    "evidence-provenance",
    "contracts-conformance",
    "capabilities-dependencies",
]
PLANNER_ADDED = ["strategic-value", "signals"]
# gar@3 names @2 of every domain it requires; strategic-planner@2 adds two @1 domains.
SELECTED = [f"l9.projection/{n}@2" for n in GAR_REQUIRED] + [
    f"l9.projection/{n}@1" for n in PLANNER_ADDED
]
# strategic-planner@2 names @1 of these, and architect mode binds the @2 gar@3 names.
SUCCEEDED = [n for n in GAR_REQUIRED if n != "contracts-conformance"]


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in architect_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def _verify(status: str):
    def verify(_binding: Path, _root: Path | None) -> dict:
        return {
            "status": status,
            "reason": "ADMITTED" if status == architect_mode.ADMITTED else "X",
        }

    return verify


def test_contract_is_opt_in_and_selects_the_canonical_union() -> None:
    doc = architect_mode.load_contract()
    assert doc["activation"]["default"] is False
    assert doc["activation"]["always_enabled"] is False
    assert doc["activation"]["repository_presence_alone_activates"] is False
    projections = doc["selection"]["projections"]
    assert [p["ref"] for p in projections] == SELECTED
    assert all(p["required"] is True for p in projections)
    refs = {p["ref"] for p in projections}
    assert "l9.projection/cursor-governance-operating-plane@2" not in refs
    assert "l9.projection/identity-attribution@1" not in refs


@pytest.mark.parametrize("ref", SELECTED)
def test_each_binding_pins_its_committed_bundle_and_records_admission(ref: str) -> None:
    entry = next(
        p for p in architect_mode.load_contract()["selection"]["projections"] if p["ref"] == ref
    )
    binding = yaml.safe_load((REPO / entry["binding"]).read_text())
    pins = binding["input"]["authority"]
    lock = json.loads((REPO / binding["input"]["bundle"]["path"] / "bundle.lock.json").read_text())
    assert lock["projection_profile"] == {
        "ref": ref,
        "digest": pins["projection_profile_digest"],
    }
    assert lock["composition_profile"] == {
        "ref": pins["composition_profile_ref"],
        "digest": pins["composition_profile_digest"],
    }
    assert [c["source_class"] for c in lock["components"]] == pins["expected_source_classes"]
    decided = {
        (d["candidate_ref"], d["candidate_digest"]) for d in binding["admission"]["decisions"]
    }
    assert decided == {
        (ref, pins["projection_profile_digest"]),
        (pins["composition_profile_ref"], pins["composition_profile_digest"]),
    }
    assert binding["load_condition"]["repository_presence_alone_loads"] is False


def test_bundles_are_registered_with_the_producer() -> None:
    sys.path.insert(0, str(REPO / "tools" / "authority"))
    import produce_projection_bundle as producer

    for ref in SELECTED:
        name, version = ref.split("/")[1].split("@")
        directory = f"domain_{name.replace('-', '_')}" + ("_v2" if name in SUCCEEDED else "")
        assert producer.BUNDLES[ref] == {
            "composition_profile": f"l9.compose/{name}@{version}",
            "output": Path(f"generated/governance/{directory}"),
        }


def _not_carried(old: object, new: object, at: str) -> list[str]:
    """Where *new* does not carry *old*: mappings by key, id-keyed lists by id, the rest exactly."""
    if isinstance(old, dict) and isinstance(new, dict):
        return [
            gap
            for key, value in old.items()
            for gap in (
                _not_carried(value, new[key], f"{at}.{key}") if key in new else [f"{at}.{key}"]
            )
        ]
    if isinstance(old, list) and isinstance(new, list) and old != new:
        if all(isinstance(item, dict) and "id" in item for item in old + new):
            return _not_carried({i["id"]: i for i in old}, {i["id"]: i for i in new}, at)
    return [] if old == new else [at]


@pytest.mark.parametrize("name", SUCCEEDED)
def test_the_bound_successor_carries_everything_strategic_planner_2_names(name: str) -> None:
    root = REPO / "generated/governance"
    directory = f"domain_{name.replace('-', '_')}"
    old, new = (
        json.loads((root / d / "composed.json").read_text())["payload"]
        for d in (directory, f"{directory}_v2")
    )
    assert old and _not_carried(old, new, "$") == []
    assert _not_carried(new, old, "$"), "the successor adds nothing"


def test_a_successor_that_drops_or_changes_a_row_is_seen() -> None:
    old = {"rules": [{"id": "a", "v": 1}, {"id": "b", "v": 1}]}
    assert _not_carried(old, {"rules": [{"id": "a", "v": 1}]}, "$") == ["$.rules.b"]
    changed = {"rules": [{"id": "b", "v": 1}, {"id": "a", "v": 2}]}
    assert _not_carried(old, changed, "$") == ["$.rules.a.v"]


def test_off_by_default(tmp_path: Path) -> None:
    report = architect_mode.evaluate(
        tmp_path, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "OFF"


def test_active_loads_every_composed_view(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id=SID)
    report = architect_mode.evaluate(
        tmp_path, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "ACTIVE"
    assert [item["ref"] for item in report["load"]] == SELECTED
    assert all(Path(item["composed_view"]).is_file() for item in report["load"])


def test_one_unadmitted_domain_blocks_the_mode(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id=SID)

    def verify(binding: Path, root: Path | None) -> dict:
        status = "STALE" if binding.name == "signals.yaml" else architect_mode.ADMITTED
        return {"status": status, "reason": status}

    report = architect_mode.evaluate(tmp_path, verify=verify, session_id=SID)
    assert report["mode"] == "BLOCKED"
    assert [b["ref"] for b in report["blockers"]] == ["l9.projection/signals@1"]
    assert report["load"] == []


def test_modes_keep_separate_state(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id=SID)
    assert (tmp_path / ".l9/architect-mode/session.json").is_file()
    cto = cto_mode.evaluate(tmp_path, verify=_verify(cto_mode.ADMITTED), session_id=SID)
    assert cto["mode"] == "OFF"
    assert architect_mode.release(tmp_path) is True
    assert not (tmp_path / ".l9/cto-mode").exists()


def test_cli_without_authority_checkout_blocks_admission(tmp_path: Path) -> None:
    script = REPO / "ops/autonomy/architect_mode.py"
    on = subprocess.run(
        [sys.executable, str(script), "on", "--workspace", str(tmp_path), "--session-id", SID],
        capture_output=True,
        text=True,
        check=False,
    )
    report = json.loads(on.stdout)
    # Admission is resolved against an authority checkout; without one nothing is loaded.
    assert on.returncode == 3, on.stdout + on.stderr
    assert report["mode"] == "BLOCKED"
    assert {p["reason"] for p in report["projections"]} == {"AUTHORITY_ROOT_REQUIRED"}
    assert report["load"] == []


def _git(root: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    out = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return out.stdout.strip()


def test_authority_main_checkout_detaches_origin_main_and_leaves_the_branch(tmp_path: Path) -> None:
    root = tmp_path / "authority"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "README").write_text("v1\n")
    _git(root, "add", "README")
    _git(root, "commit", "-q", "-m", "one")
    main = _git(root, "rev-parse", "HEAD")
    _git(root, "update-ref", "refs/remotes/origin/main", main)
    _git(root, "checkout", "-q", "-b", "feature")
    (root / "README").write_text("operator work\n")
    with projection_mode.authority_main_checkout(root) as pinned:
        assert pinned is not None and pinned != root
        assert _git(pinned, "rev-parse", "HEAD") == main
        assert _git(pinned, "status", "--porcelain") == ""
    assert _git(root, "branch", "--show-current") == "feature"
    assert (root / "README").read_text() == "operator work\n"


def test_authority_main_checkout_without_origin_main_yields_the_checkout(tmp_path: Path) -> None:
    root = tmp_path / "authority"
    root.mkdir()
    _git(root, "init", "-q")
    with projection_mode.authority_main_checkout(root) as pinned:
        assert pinned == root


def test_run_verifier_passes_the_detached_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    live = tmp_path / "live"
    detached = tmp_path / "detached"
    live.mkdir()
    detached.mkdir()

    @contextmanager
    def fake(root: Path | None) -> Iterator[Path | None]:
        assert root == live
        yield detached

    captured: dict[str, list[str]] = {}

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["cmd"] = cmd
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({"status": projection_mode.ADMITTED, "reason": "ADMITTED"}),
            stderr="",
        )

    monkeypatch.setattr(projection_mode, "authority_main_checkout", fake)
    monkeypatch.setattr(projection_mode.subprocess, "run", fake_run)
    report = projection_mode.run_verifier(
        REPO / "governance/projection-bindings/architecture.yaml", live
    )
    index = captured["cmd"].index("--authority-root")
    assert captured["cmd"][index + 1] == str(detached)
    assert report["status"] == projection_mode.ADMITTED


# --- Pattern-first consumption (campaign scu-2026-12, lane A1) -------------------------------
# The output fields of the architecture_synthesis contract, as admitted in Quantum-L9/.github
# semantics/architecture_patterns.yaml@a960d98ac2719fc912f959c1495d33dce068b140 and carried by
# the bound l9.projection/architecture@2 bundle (source class architecture_patterns).
SYNTHESIS_OUTPUT = [
    "architecture_ir",
    "selected_pattern_refs",
    "rejected_pattern_refs",
    "unresolved_pattern_gaps",
    "architecture_validation_requirements",
]
PROCEDURE = [
    "resolve_obligations",
    "find_applicable_patterns",
    "evaluate_preconditions_guarantees_forbidden_uses",
    "compose",
    "find_residual_demand",
    "express_delta",
]
ARCHITECTURE = "l9.projection/architecture@2"


def _section() -> dict:
    return architect_mode.load_contract()["pattern_first_consumption"]


def _bound_synthesis() -> dict:
    entry = next(
        p
        for p in architect_mode.load_contract()["selection"]["projections"]
        if p["ref"] == ARCHITECTURE
    )
    binding = yaml.safe_load((REPO / entry["binding"]).read_text())
    composed = (
        REPO / binding["input"]["bundle"]["path"] / binding["input"]["bundle"]["composed_view"]
    )
    doc = json.loads(composed.read_text())
    return doc["payload"]["architecture_patterns"]["architecture_synthesis"]


def test_pattern_first_procedure_is_declared_in_order_and_grants_nothing() -> None:
    section = _section()
    assert section["grants_permission"] is False
    assert [step["step"] for step in section["procedure"]] == PROCEDURE
    evaluate_step = section["procedure"][2]
    assert evaluate_step["pattern_fields"] == ["preconditions", "guarantees", "forbidden"]


def test_pattern_first_reads_the_existing_architecture_projection_not_a_new_artifact() -> None:
    doc = architect_mode.load_contract()
    section = doc["pattern_first_consumption"]
    assert section["projection"] == ARCHITECTURE
    assert ARCHITECTURE in {p["ref"] for p in doc["selection"]["projections"]}
    assert (section["source_class"], section["synthesis_contract"]) == (
        "architecture_patterns",
        "architecture_synthesis",
    )
    # No binding, bundle or schema of its own: only the selected projections are bound.
    assert not {"binding", "bundle", "schema", "path"} & set(section)
    assert section["authority"] == {
        "repository": "Quantum-L9/.github",
        "path": "semantics/architecture_patterns.yaml",
        "revision": "a960d98ac2719fc912f959c1495d33dce068b140",
    }


def test_delta_uses_exactly_the_bound_synthesis_output_fields() -> None:
    delta = _section()["delta"]
    assert delta["output"] == SYNTHESIS_OUTPUT == _bound_synthesis()["output"]
    mapped = [field for fields in delta["parts"].values() for field in fields]
    assert sorted(mapped) == sorted(SYNTHESIS_OUTPUT)
    assert len(mapped) == len(set(mapped))
    # The delta parts name the three meanings of the delta; none is a competing field name.
    assert list(delta["parts"]) == [
        "existing_obligations",
        "selected_patterns",
        "new_domain_meaning",
        "composed_architecture",
    ]
    assert not set(delta["parts"]) & set(SYNTHESIS_OUTPUT)
    assert set(delta) == {"output", "parts", "new_domain_meaning_status"}
    assert delta["parts"]["new_domain_meaning"] == ["unresolved_pattern_gaps"]
    assert delta["new_domain_meaning_status"] == "candidate_requires_admission"


def test_procedure_covers_the_bound_synthesis_process_exactly_once() -> None:
    covered = [p for step in _section()["procedure"] for p in step["synthesis_process"]]
    assert sorted(covered) == sorted(_bound_synthesis()["process"])
    assert len(covered) == len(set(covered))


def test_active_emits_the_pattern_first_effective_view(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id=SID)
    report = architect_mode.evaluate(
        tmp_path, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "ACTIVE"
    assert report["pattern_first_consumption"] == _section()
    view = report["pattern_first_effective_view"]
    assert view["projection"] == ARCHITECTURE
    assert view["source_class"] == "architecture_patterns"
    assert view["synthesis"] == _bound_synthesis()
    assert view["composition_digest"].startswith("sha256:")
    assert view["projection_ref"] == f"{ARCHITECTURE}#l9.source/architecture-patterns@1"


def test_blocked_mode_still_names_the_procedure_without_an_effective_view(
    tmp_path: Path,
) -> None:
    architect_mode.request(tmp_path, session_id=SID)

    def verify(binding: Path, root: Path | None) -> dict:
        status = "STALE" if binding.name == "architecture-v2.yaml" else architect_mode.ADMITTED
        return {"status": status, "reason": status}

    report = architect_mode.evaluate(tmp_path, verify=verify, session_id=SID)
    assert report["mode"] == "BLOCKED"
    assert report["pattern_first_consumption"]["procedure"][0]["step"] == PROCEDURE[0]
    assert "pattern_first_effective_view" not in report


def test_drift_from_the_bound_synthesis_contract_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = architect_mode._composed_view

    def drifted(report: dict, ref: str) -> Path | None:
        source = real(report, ref)
        assert source is not None
        doc = json.loads(source.read_text())
        doc["payload"]["architecture_patterns"]["architecture_synthesis"]["output"].append(
            "gar_architecture_delta"
        )
        out = tmp_path / "composed.json"
        out.write_text(json.dumps(doc))
        return out

    monkeypatch.setattr(architect_mode, "_composed_view", drifted)
    workspace = tmp_path / "ws"
    architect_mode.request(workspace, session_id=SID)
    report = architect_mode.evaluate(
        workspace, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "BLOCKED"
    assert report["load"] == []
    assert [b["status"] for b in report["blockers"]] == [architect_mode.DRIFT]
    assert "gar_architecture_delta" in report["blockers"][0]["reason"]


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda s: s.update(grants_permission=True), "MUST_GRANT_NO_PERMISSION"),
        (lambda s: s["procedure"].reverse(), "PROCEDURE_ORDER"),
        (
            lambda s: s["delta"]["parts"]["new_domain_meaning"].append("gar_domain_meaning"),
            "DELTA_FIELDS_OUTSIDE_OUTPUT",
        ),
        (lambda s: s["delta"]["output"].pop(), "DELTA_FIELDS_OUTSIDE_OUTPUT"),
        (lambda s: s.pop("authority"), "AUTHORITY_UNCITED"),
    ],
)
def test_malformed_pattern_first_section_is_rejected(mutate, reason: str) -> None:
    section = json.loads(json.dumps(_section()))
    mutate(section)
    with pytest.raises(architect_mode.ContractError, match=reason):
        architect_mode.check_pattern_first(section)


def test_contract_without_pattern_first_section_is_rejected(tmp_path: Path) -> None:
    doc = yaml.safe_load(architect_mode.MODE_CONTRACT.read_text())
    doc.pop("pattern_first_consumption")
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc))
    with pytest.raises(architect_mode.ContractError, match="PATTERN_FIRST_CONSUMPTION_ABSENT"):
        architect_mode.load_contract(path)


# --- Alternative evaluation (campaign scu-2026-12, lane A2) ----------------------------------
# Hard constraints eliminate first; a qualitative Strategic Value comparison through the bound
# l9.projection/strategic-value@1 orders only the feasible survivors. Nothing numeric.
STRATEGIC_VALUE = "l9.projection/strategic-value@1"
EVALUATION_ORDER = ["hard_constraints", "strategic_value_comparison"]
NUMERIC_KEYS = ("score", "weight", "numeric", "points", "threshold", "rank_value", "utility")


def _evaluation() -> dict:
    return architect_mode.load_contract()["alternative_evaluation"]


def _bound_comparisons() -> dict:
    entry = next(
        p
        for p in architect_mode.load_contract()["selection"]["projections"]
        if p["ref"] == STRATEGIC_VALUE
    )
    binding = yaml.safe_load((REPO / entry["binding"]).read_text())
    composed = (
        REPO / binding["input"]["bundle"]["path"] / binding["input"]["bundle"]["composed_view"]
    )
    doc = json.loads(composed.read_text())
    return doc["payload"]["strategic_value_model"]["comparisons"]


def _walk(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key, item
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield None, item
            yield from _walk(item)


def test_evaluation_order_is_hard_constraints_then_strategic_value() -> None:
    section = _evaluation()
    assert section["grants_permission"] is False
    assert section["order"] == EVALUATION_ORDER
    hard = section["hard_constraints"]
    assert hard["eliminates_on"] == [
        "obligations",
        "preconditions",
        "forbidden_uses",
        "guarantees",
    ]
    assert hard["within_steps"] == [
        "resolve_obligations",
        "evaluate_preconditions_guarantees_forbidden_uses",
    ]
    assert hard["records_in"] == ["rejected_pattern_refs", "architecture_validation_requirements"]
    assert hard["elimination_reason_required"] is True
    # SV runs after the last hard-constraint step of the pattern-first procedure.
    procedure = [
        s["step"] for s in architect_mode.load_contract()["pattern_first_consumption"]["procedure"]
    ]
    sv = section["strategic_value_comparison"]
    assert procedure.index(sv["after_step"]) >= max(
        procedure.index(s) for s in hard["within_steps"]
    )


def test_strategic_value_compares_feasible_survivors_only_and_never_rescues() -> None:
    sv = _evaluation()["strategic_value_comparison"]
    assert sv["applies_to"] == "feasible_alternatives_only"
    assert sv["may_admit_eliminated_alternative"] is False
    assert sv["may_outrank_hard_constraint"] is False
    assert sv["method"] == "qualitative"


def test_strategic_value_source_is_the_bound_projection_by_ref() -> None:
    doc = architect_mode.load_contract()
    sv = doc["alternative_evaluation"]["strategic_value_comparison"]
    assert sv["source"] == STRATEGIC_VALUE
    assert STRATEGIC_VALUE in {p["ref"] for p in doc["selection"]["projections"]}
    assert sv["source_class"] == "strategic_value_model"
    # No binding, bundle or schema of its own: the source is the already-bound projection.
    assert not {"binding", "bundle", "schema", "path"} & set(sv)


def test_evaluation_records_only_in_the_bound_synthesis_output_fields() -> None:
    section = _evaluation()
    output = _section()["delta"]["output"]
    for part in ("hard_constraints", "strategic_value_comparison"):
        assert set(section[part]["records_in"]) <= set(output)
    assert _section()["delta"]["output"] == _bound_synthesis()["output"]


def test_qualitative_outcomes_are_a_subset_of_the_bound_comparison_returns() -> None:
    sv = _evaluation()["strategic_value_comparison"]
    bound = _bound_comparisons()
    assert sv["outcomes"] == [
        "conditional_rank",
        "tied_frontier",
        "decision_boundary",
        "unresolved",
    ]
    assert set(sv["outcomes"]) <= set(bound["may_return"])
    # The numeric allocation return is never a qualitative outcome.
    assert "portfolio_or_allocation_vector" not in sv["outcomes"]
    assert bound["valuation_does_not_override_mandatory_constraints"] is True


def test_no_numeric_strategic_value_field_score_or_weight() -> None:
    section = _evaluation()
    for key, value in _walk(section):
        assert not isinstance(value, (int, float)) or isinstance(value, bool), (key, value)
        if isinstance(key, str):
            assert not any(word in key for word in NUMERIC_KEYS), key


def test_active_emits_the_alternative_evaluation_effective_view(tmp_path: Path) -> None:
    architect_mode.request(tmp_path, session_id=SID)
    report = architect_mode.evaluate(
        tmp_path, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "ACTIVE"
    assert report["alternative_evaluation"] == _evaluation()
    view = report["alternative_evaluation_effective_view"]
    assert view["source"] == STRATEGIC_VALUE
    assert view["composition_digest"].startswith("sha256:")
    assert view["comparisons"] == _bound_comparisons()


def test_bound_comparisons_that_let_valuation_override_constraints_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = architect_mode._composed_view

    def drifted(report: dict, ref: str) -> Path | None:
        source = real(report, ref)
        assert source is not None
        if ref != STRATEGIC_VALUE:
            return source
        doc = json.loads(source.read_text())
        comparisons = doc["payload"]["strategic_value_model"]["comparisons"]
        comparisons["valuation_does_not_override_mandatory_constraints"] = False
        out = tmp_path / "sv-composed.json"
        out.write_text(json.dumps(doc))
        return out

    monkeypatch.setattr(architect_mode, "_composed_view", drifted)
    workspace = tmp_path / "ws"
    architect_mode.request(workspace, session_id=SID)
    report = architect_mode.evaluate(
        workspace, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "BLOCKED"
    assert [b["status"] for b in report["blockers"]] == [architect_mode.EVALUATION_DRIFT]
    assert "valuation_does_not_override_mandatory_constraints" in report["blockers"][0]["reason"]
    assert "alternative_evaluation_effective_view" not in report


def _mutated_contract(tmp_path: Path, mutate) -> Path:
    doc = yaml.safe_load(architect_mode.MODE_CONTRACT.read_text())
    mutate(doc["alternative_evaluation"])
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    return path


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda s: s["order"].reverse(), "ALTERNATIVE_EVALUATION_ORDER"),
        (
            lambda s: s["strategic_value_comparison"].update(after_step="find_applicable_patterns"),
            "ALTERNATIVE_EVALUATION_ORDER",
        ),
        (
            lambda s: s["hard_constraints"].update(
                within_steps=["resolve_obligations", "find_applicable_patterns"]
            ),
            "ALTERNATIVE_EVALUATION_ORDER",
        ),
        (
            lambda s: s["strategic_value_comparison"].update(may_admit_eliminated_alternative=True),
            "ALTERNATIVE_EVALUATION_SV_ADMITS_ELIMINATED",
        ),
        (
            lambda s: s["strategic_value_comparison"].update(may_outrank_hard_constraint=True),
            "ALTERNATIVE_EVALUATION_SV_ADMITS_ELIMINATED",
        ),
        (
            lambda s: s["strategic_value_comparison"].update(applies_to="all_candidates"),
            "ALTERNATIVE_EVALUATION_SV_ADMITS_ELIMINATED",
        ),
        (
            lambda s: s["strategic_value_comparison"].update(source="l9.projection/signals@1"),
            "ALTERNATIVE_EVALUATION_SV_SOURCE",
        ),
        (
            lambda s: s["strategic_value_comparison"].update(method="numeric"),
            "ALTERNATIVE_EVALUATION_NUMERIC",
        ),
        (
            lambda s: s["strategic_value_comparison"].update(weight=0.5),
            "ALTERNATIVE_EVALUATION_NUMERIC",
        ),
        (
            lambda s: s["strategic_value_comparison"]["outcomes"].append(
                "portfolio_or_allocation_vector"
            ),
            "ALTERNATIVE_EVALUATION_NUMERIC",
        ),
        (
            lambda s: s["hard_constraints"]["records_in"].append("gar_feasibility_matrix"),
            "ALTERNATIVE_EVALUATION_RECORDS_OUTSIDE_OUTPUT",
        ),
        (
            lambda s: s.update(grants_permission=True),
            "ALTERNATIVE_EVALUATION_MUST_GRANT_NO_PERMISSION",
        ),
    ],
)
def test_contract_violating_the_evaluation_order_is_rejected_by_the_mode(
    tmp_path: Path, mutate, reason: str
) -> None:
    path = _mutated_contract(tmp_path, mutate)
    with pytest.raises(architect_mode.ContractError, match=reason):
        architect_mode.load_contract(path)
    workspace = tmp_path / "ws"
    report = architect_mode.evaluate(
        workspace, contract_path=path, verify=_verify(architect_mode.ADMITTED), session_id=SID
    )
    assert report["mode"] == "REJECTED"
    assert reason in report["reason"]


def test_contract_without_alternative_evaluation_is_rejected(tmp_path: Path) -> None:
    doc = yaml.safe_load(architect_mode.MODE_CONTRACT.read_text())
    doc.pop("alternative_evaluation")
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    with pytest.raises(architect_mode.ContractError, match="ALTERNATIVE_EVALUATION_ABSENT"):
        architect_mode.load_contract(path)
