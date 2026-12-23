"""l9-pr-audit remediation regressions.

Each test replays a failure met in the 2026-12-17 Quantum-L9/.github 14-PR deep audit and
names its defect id (D1..D10) from that run's remediation plan. The fix tests fail on skill
revision 433293b; the refusal and golden-id tests guard behaviour that must not change. D4
(evidence by ``proves``) and D7 (judgment unknown shape) are fixed by PRs #2172 and #2173, which
this work stacks on; their tests here confirm the stack still holds them. The synthetic run
directory, helpers and constants are those of ``test_audit_pipeline.py``, loaded rather than
copied.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

_PIPELINE_PATH = Path(__file__).with_name("test_audit_pipeline.py")
_spec = importlib.util.spec_from_file_location("_l9_pr_audit_pipeline", _PIPELINE_PATH)
assert _spec is not None and _spec.loader is not None
pipeline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pipeline)

run_dir = pipeline.run_dir  # the shared synthetic two-PR run directory fixture
run = pipeline.run
evidence = pipeline.evidence
refused = pipeline.refused
SCRIPTS = pipeline.SCRIPTS
HEAD = pipeline.HEAD
REPO = pipeline.REPO


def edit_finding(run_dir: Path, **changes: object) -> None:
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["findings"][0].update(changes)
    path.write_text(json.dumps(lane))


def finalized(run_dir: Path, *extra: object) -> subprocess.CompletedProcess[str]:
    return run(SCRIPTS / "run_audit.py", "finalize", "--run-dir", run_dir, *extra)


def output(done: subprocess.CompletedProcess[str]) -> str:
    return done.stdout + done.stderr


def measurement() -> dict:
    return evidence(
        "hosted job 101 vs 102",
        "1316.5s on the head vs 1008.6s on the base, same 763 tests",
        evidence_type="MEASUREMENT",
        result="FAIL",
    )


# ---- D3: the lane contract carries every evidence kind the bundle validator requires


def test_d3_performance_finding_with_lane_measurement_validates(run_dir: Path) -> None:
    edit_finding(
        run_dir,
        finding_class="PERFORMANCE",
        confidence="Probable",
        evidence=[evidence(f"src/b.py:1@{HEAD[2]}", "slow path added"), measurement()],
    )
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-4000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    assert "MEASUREMENT" in {e["evidence_type"] for e in audit["shared_evidence_index"]}


def test_d3_performance_finding_without_measurement_is_still_refused(run_dir: Path) -> None:
    edit_finding(run_dir, finding_class="PERFORMANCE", confidence="Probable")
    done = finalized(run_dir)
    assert done.returncode != 0
    assert "requires MEASUREMENT evidence" in output(done)


def test_d3_pre_existing_blocking_finding_with_relevance_proof_validates(run_dir: Path) -> None:
    proof = evidence(
        "main:src/b.py:1",
        "present on base; this PR is the first caller to reach it",
        proves=["merge_blocking_basis", "pre_existing_blocking_relevance", "finding_origin"],
    )
    edit_finding(
        run_dir,
        origin="PRE_EXISTING",
        evidence=[evidence(f"src/b.py:1@{HEAD[2]}", "signature changed"), proof],
    )
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-4000:]


def test_d3_pre_existing_blocking_finding_without_relevance_is_still_refused(
    run_dir: Path,
) -> None:
    edit_finding(run_dir, origin="PRE_EXISTING")
    done = finalized(run_dir)
    assert done.returncode != 0
    # The lane schema refuses it: no record proves pre_existing_blocking_relevance.
    assert "findings/0/evidence" in output(done)


# ---- D4: each projected property cites the records whose `proves` claims it


def test_d4_property_evidence_is_selected_by_proves_not_position(run_dir: Path) -> None:
    edit_finding(
        run_dir,
        evidence=[
            evidence("review note", "callers break", proves=["behavior_mismatch"]),
            evidence("src/b.py:1", "line to change", proves=["implementation_surface"]),
            evidence(
                "main:src/b.py:1",
                "absent on base",
                proves=["finding_origin", "merge_blocking_basis"],
            ),
        ],
    )
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-4000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    finding = next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")
    assert finding["origin_evidence_ids"] == ["E-F-2-1-3"]
    assert "E-F-2-1-3" in finding["merge_blocking_basis"]["evidence_ids"]
    surface = next(s for s in audit["remediation_surface_index"] if s["finding_id"] == "F-2-1")
    assert surface["surface_evidence"][0]["evidence_ids"] == ["E-F-2-1-2"]


def test_d4_finding_with_no_origin_proof_is_refused_with_the_origin_message(
    run_dir: Path,
) -> None:
    edit_finding(
        run_dir,
        evidence=[
            evidence(
                "src/b.py:1",
                "line to change",
                proves=["implementation_surface", "merge_blocking_basis"],
            )
        ],
    )
    done = finalized(run_dir)
    assert done.returncode != 0
    assert "finding_origin" in output(done)


# ---- D6, D7: judgment contract failures are schema errors with a path


def _judgment(run_dir: Path) -> dict:
    return json.loads((run_dir / "judgment.json").read_text())


def test_d6_judgment_without_a_mutation_guard_fails_the_schema(run_dir: Path) -> None:
    doc = _judgment(run_dir)
    doc["authorities"] = [a for a in doc["authorities"] if a["kind"] != "MUTATION_GUARD"]
    doc.pop("mutation_guard")
    (run_dir / "judgment.json").write_text(json.dumps(doc))
    out = refused(run_dir)
    assert "judgment.json violates judgment.schema.json" in out
    assert "authorities" in out


def test_d7_judgment_unknown_missing_what_is_a_schema_error_not_a_crash(run_dir: Path) -> None:
    doc = _judgment(run_dir)
    doc["unknowns"] = [{"blocks": "x", "evidence_needed": "y"}]
    (run_dir / "judgment.json").write_text(json.dumps(doc))
    out = refused(run_dir)
    assert "judgment.json violates judgment.schema.json" in out
    assert "unknowns/0" in out


def _ledger_for(tmp_path: Path, failures: list[dict]) -> dict:
    snap = pipeline.snapshot(2, [pipeline.pyfile("src/b.py", "x = 1\n", "x = 2\n")])
    snap["ci_failures"] = failures
    src = tmp_path / "pr-2.json"
    src.write_text(json.dumps(snap))
    out = tmp_path / "pr-2-ledger.json"
    done = run(SCRIPTS / "build_change_ledger.py", "--snapshot", src, "--output", out)
    assert done.returncode == 0, output(done)
    return json.loads(out.read_text())


def _ci_ids(ledger: dict) -> tuple[list[str], list[str]]:
    obligations = [o["obligation_id"] for o in ledger["obligations"] if o["kind"] == "CI_FAILURE"]
    closures = [
        c["closure_id"] for c in ledger["closure_seeds"] if c["closure_kind"] == "CI_CAUSALITY"
    ]
    return obligations, closures


def test_d2_same_name_check_runs_get_distinct_ids(tmp_path: Path) -> None:
    # Quantum-L9/.github #418: two cancelled `body / body` runs from separate check suites.
    ledger = _ledger_for(
        tmp_path,
        [
            {"name": "body / body", "conclusion": "cancelled", "check_run_id": 152965232367},
            {"name": "body / body", "conclusion": "cancelled", "check_run_id": 152965213779},
        ],
    )
    obligations, closures = _ci_ids(ledger)
    assert len(obligations) == 2 and len(set(obligations)) == 2
    assert len(closures) == 2 and len(set(closures)) == 2


def test_d2_a_unique_check_name_keeps_its_name_only_id(tmp_path: Path) -> None:
    closure = pipeline.load_script("deterministic_closure")
    ledger = _ledger_for(tmp_path, [{"name": "ci", "conclusion": "failure", "check_run_id": 7}])
    obligations, closures = _ci_ids(ledger)
    # The pre-fix, name-only ids (433293b) are unchanged for a name that does not repeat.
    payload = "\x1f".join(["2", "ci"])  # build_change_ledger.oid("CI", 2, "ci")
    assert obligations == [f"CI-{hashlib.sha256(payload.encode()).hexdigest()[:12]}"]
    assert closures == [closure.stable_id("CLOSE", 2, "CI_CAUSALITY", "ci")]


# ---- D1: an unbound canonical authority is announced, with its repair, before any lane runs


def test_d1_shallow_authority_warning_names_reason_consequence_and_repair() -> None:
    audit_run = pipeline.load_script("run_audit")
    record = {"status": "UNAVAILABLE", "refusal_reason": "AUTHORITY_CHECKOUT_SHALLOW"}
    text = audit_run.canonical_warning(record, Path("/work/.github"))
    assert text.startswith("WARNING: canonical authority UNAVAILABLE (AUTHORITY_CHECKOUT_SHALLOW)")
    assert "cannot reach CONVERGED" in text
    assert "git -C /work/.github fetch --unshallow" in text


def test_d1_single_branch_authority_clone_names_the_main_fetch() -> None:
    audit_run = pipeline.load_script("run_audit")
    record = {"status": "UNAVAILABLE", "refusal_reason": "AUTHORITY_MAIN_UNRESOLVED"}
    assert "git -C /g fetch origin main" in audit_run.canonical_warning(record, Path("/g"))


def test_d1_unmapped_refusal_still_names_reason_and_points_at_the_law() -> None:
    audit_run = pipeline.load_script("run_audit")
    text = audit_run.canonical_warning({"status": "STALE", "refusal_reason": "X"}, None)
    assert "STALE (X)" in text and "law 28" in text


# ---- D8: a verifier binds exactly the finding's PRs; the refusal says so


def test_d8_verification_bound_to_a_stack_base_is_refused_with_the_rule(run_dir: Path) -> None:
    path = run_dir / "lanes" / "verify-checker.json"
    doc = json.loads(path.read_text())
    doc["verifications"][0]["pr_heads"].append({"pr": 1, "head_sha": HEAD[1]})
    path.write_text(json.dumps(doc))
    out = refused(run_dir)
    assert "pr_heads must name exactly the finding's prs [2]" in out
    assert "stack base" in out


def test_d8_verification_bound_to_exactly_the_finding_prs_is_accepted(run_dir: Path) -> None:
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 0, output(done)


# ---- D5: a lane can check its own file; refusals name the file that must change


def _tree_digest(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_d5_check_attributes_refusals_and_leaves_the_run_untouched(run_dir: Path) -> None:
    edit_finding(
        run_dir,
        evidence=[evidence("src/b.py:1", "x", proves=["implementation_surface"])],
    )
    before = _tree_digest(run_dir)
    done = finalized(run_dir, "--check")
    assert done.returncode == 1, output(done)
    assert "CHECK FAIL at validate" in done.stdout
    assert "-- lanes/all.json" in done.stdout and "F-2-1" in done.stdout
    assert _tree_digest(run_dir) == before


def test_d5_check_passes_a_valid_run_without_writing_it(run_dir: Path) -> None:
    before = _tree_digest(run_dir)
    done = finalized(run_dir, "--check")
    assert done.returncode == 0, output(done)
    assert "CHECK PASS" in done.stdout
    assert _tree_digest(run_dir) == before
    assert not (run_dir / "audit.json").exists()


def test_d5_check_ignores_the_test_tree_cache(run_dir: Path) -> None:
    # run_tests.py checks trees out under work/trees/; a checked-out repository can hold
    # dangling symlinks, which once made the check's copy of the run raise before any stage ran.
    tree = run_dir / "work" / "trees" / "abc"
    tree.mkdir(parents=True)
    (tree / "dangling").symlink_to(tree / "missing-target")
    done = finalized(run_dir, "--check")
    assert done.returncode == 0, output(done)
    assert "CHECK PASS" in done.stdout


# ---- D9: run_audit.py verify produces the verification-run receipt (v2: blockers only)


def verify(run_dir: Path, *extra: object) -> subprocess.CompletedProcess[str]:
    return run(SCRIPTS / "run_audit.py", "verify", "--run-dir", run_dir, *extra)


def verifier_verdicts(run_dir: Path, verdict: str = "REPRODUCED", **override: object) -> None:
    """The checker lane (it judged no PR) gives one verdict per planned blocking finding."""
    plan = json.loads((run_dir / "runs" / "verification" / "assignments.json").read_text())
    doc = {
        "verifier_lane": "checker",
        "verifications": [
            {
                "finding_id": item["finding_id"],
                "pr_heads": [{"pr": int(n), "head_sha": h} for n, h in item["heads"].items()],
                "verdict": verdict,
                "evidence": ["re-ran the caller on the head"],
                "rationale": "independent re-run",
                **override,
            }
            for item in plan["findings"]
        ],
    }
    (run_dir / "lanes" / "verify-checker.json").write_text(json.dumps(doc))


def produced(run_dir: Path, snapshots: Path | None = None, **override: object) -> dict:
    (run_dir / "runs" / "verification" / "receipt.json").unlink()
    done = verify(run_dir, "--plan")
    assert done.returncode == 0, output(done)
    verifier_verdicts(run_dir, **override)
    done = verify(run_dir, "--fresh-snapshots", snapshots or run_dir / "snapshots", "--offline")
    assert done.returncode == 0, output(done)
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    return json.loads((run_dir / "audit.json").read_text())


def receipt_unknown(audit: dict) -> dict | None:
    return next((u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT"), None)


def uncovered(run_dir: Path) -> dict:
    return json.loads((run_dir / "runs" / "verification" / "uncovered.json").read_text())


def test_d9_plan_lists_only_merge_blocking_findings(run_dir: Path) -> None:
    (run_dir / "runs" / "verification" / "receipt.json").unlink()
    assert verify(run_dir, "--plan").returncode == 0
    plan = json.loads((run_dir / "runs" / "verification" / "assignments.json").read_text())
    assert [f["finding_id"] for f in plan["findings"]] == ["F-2-1"]
    assert plan["findings"][0]["heads"] == {"2": HEAD[2]}
    assert plan["ineligible"] == {"all": [1, 2]}
    assert not (run_dir / "runs" / "verification" / "worklist.json").exists()


def test_d9_verify_produces_a_receipt_that_needs_no_hand_edit(run_dir: Path) -> None:
    audit = produced(run_dir)
    assert receipt_unknown(audit) is None
    verdicts = {v["pr_number"]: v for v in audit["per_pr_verdicts"]}
    assert verdicts[1]["merge_readiness"] == "READY"
    receipt = json.loads((run_dir / "runs" / "verification" / "receipt.json").read_text())
    assert receipt["produced_by"] == "run_audit.py verify"
    assert receipt["census"] == {"1": "REBUILT_IDENTICAL", "2": "REBUILT_IDENTICAL"}
    assert receipt["verdicts"]["F-2-1"]["verdict"] == "REPRODUCED"
    assert receipt["missing_verdicts"] == []


def test_d9_ready_is_reachable_with_blockers_verified_and_no_row_coverage(run_dir: Path) -> None:
    # The receipt lists no claim, obligation or probe id at all, yet the clean PR is READY:
    # a decided row is lane evidence, and only the blocking findings are re-verified.
    audit = produced(run_dir)
    receipt = json.loads((run_dir / "runs" / "verification" / "receipt.json").read_text())
    assert not {"claim_ids", "obligation_ids", "probe_ids", "commands"} & set(receipt)
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)
    assert verdict["merge_readiness"] == "READY"
    blocked = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 2)
    assert blocked["blocking_finding_ids"] == ["F-2-1"]


def test_d9_a_missing_verdict_is_named_in_u_receipt(run_dir: Path) -> None:
    audit = produced(run_dir, verdict="INCONCLUSIVE")
    unknown = receipt_unknown(audit)
    assert unknown is not None and "F-2-1" in unknown["description"]
    assert uncovered(run_dir)["missing_verdicts"] == ["F-2-1"]
    # F-2-1 is PR 2's finding: its missing verdict says nothing about PR 1.
    assert unknown["affected_prs"] == [2]
    verdict = {v["pr_number"]: v["merge_readiness"] for v in audit["per_pr_verdicts"]}
    assert verdict == {1: "READY", 2: "NOT_READY"}


def test_d9_not_reproduced_is_a_decided_verdict(run_dir: Path) -> None:
    # The one verifier outcome that changes a result: the finding stops blocking.
    audit = produced(run_dir, verdict="NOT_REPRODUCED")
    assert receipt_unknown(audit) is None
    finding = next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")
    assert not finding["merge_blocking"]


def test_d9_finalize_refuses_a_receipt_older_than_the_judgment(run_dir: Path) -> None:
    produced(run_dir)
    path = run_dir / "judgment.json"
    judgment = json.loads(path.read_text())
    judgment["merge_order"] = [2, 1]
    path.write_text(json.dumps(judgment))
    done = finalized(run_dir)
    assert done.returncode != 0
    assert "re-run run_audit.py verify" in output(done)


def test_d9_finalize_refuses_a_receipt_older_than_a_verdict_file(run_dir: Path) -> None:
    produced(run_dir)
    path = run_dir / "lanes" / "verify-checker.json"
    doc = json.loads(path.read_text())
    doc["verifications"][0]["rationale"] = "edited after verify"
    path.write_text(json.dumps(doc))
    done = finalized(run_dir)
    assert done.returncode != 0
    assert "verify-*.json changed after verify" in output(done)


def test_d9_a_lane_cannot_verify_a_pr_it_judged(run_dir: Path) -> None:
    (run_dir / "runs" / "verification" / "receipt.json").unlink()
    assert verify(run_dir, "--plan").returncode == 0
    verifier_verdicts(run_dir)
    path = run_dir / "lanes" / "verify-checker.json"
    doc = json.loads(path.read_text())
    doc["verifier_lane"] = "all"  # the semantic lane that judged both PRs
    path.unlink()
    # The file names the verifier (F-2206-9), so the judging lane writes its own file.
    (run_dir / "lanes" / "verify-all.json").write_text(json.dumps(doc))
    done = verify(run_dir, "--fresh-snapshots", run_dir / "snapshots", "--offline")
    assert done.returncode == 0, output(done)
    gaps = uncovered(run_dir)
    assert gaps["rejected"] and all("judged PR" in r["reason"] for r in gaps["rejected"])
    assert gaps["missing_verdicts"] == ["F-2-1"]


# ---- D10: a verdict that read another revision, or a moved head, verifies nothing


def test_d10_a_verdict_observed_on_another_head_is_stale(run_dir: Path) -> None:
    audit = produced(run_dir, observed_head_sha="3" * 40)
    gaps = uncovered(run_dir)
    assert len(gaps["stale"]) == 1
    assert "not a frozen head" in gaps["stale"][0]["reason"]
    assert gaps["missing_verdicts"] == ["F-2-1"]
    assert receipt_unknown(audit) is not None


def test_d10_a_moved_head_marks_the_pr_stale_and_blocks_the_receipt(run_dir: Path) -> None:
    fresh = run_dir / "fresh"
    fresh.mkdir()
    for n in (1, 2):
        snap = json.loads((run_dir / "snapshots" / f"pr-{n}.json").read_text())
        if n == 2:
            snap["head_sha"] = "4" * 40
        (fresh / f"pr-{n}.json").write_text(json.dumps(snap))
    audit = produced(run_dir, snapshots=fresh)
    assert [s.get("pr") for s in uncovered(run_dir)["stale"]] == [2]
    receipt = json.loads((run_dir / "runs" / "verification" / "receipt.json").read_text())
    assert receipt["census"]["2"] == "STALE"
    unknown = receipt_unknown(audit)
    assert unknown is not None and "#2 STALE" in unknown["description"]


def test_prepare_next_steps_reproduce_per_lane_then_close_in_one_command() -> None:
    audit_run = pipeline.load_script("run_audit")
    text = audit_run.next_steps(Path("RUN"), "AUTH-X")
    lane = text.index("run_audit.py finalize --run-dir RUN --check --lane <lane>")
    judgment = text.index("RUN/judgment.json")
    close = text.index("run_audit.py close --run-dir RUN")
    assert lane < judgment < close
    assert "reproduction" in text and "verify-<verifier>" not in text
    assert "authority_id AUTH-X" in text and "MUTATION_GUARD" in text


# ---- domain dispositions carry execution evidence the bundle validator accepts


def test_a_domain_disposition_may_cite_a_test_run(run_dir: Path) -> None:
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["domain_dispositions"] = [
        {
            "domain": "SECURITY",
            "status": "PASS",
            "basis": "the validator suite passes on the head",
            "evidence": [
                evidence(
                    "pytest tests/ -q",
                    "12 passed on the head",
                    evidence_type="TEST",
                    revision=HEAD[1],
                    result="PASS",
                )
            ],
        }
    ]
    path.write_text(json.dumps(lane))
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-4000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    (dom,) = [e for e in audit["shared_evidence_index"] if e["evidence_id"].startswith("E-DOM-")]
    assert dom["evidence_type"] == "TEST"
    assert dom["tested_revision_sha"] == HEAD[1]
    assert dom["validation_result"] == "PASS"


# ---- the census is an index: no claim, obligation or probe per changed symbol


def test_no_changed_symbol_claims_or_obligations_are_seeded(run_dir: Path) -> None:
    machine = json.loads((run_dir / "machine-rows.json").read_text())
    assert machine["changed_symbol_ledger"]
    assert not [
        c for c in machine["claim_validation_matrix"] if c["claim_kind"] == "CHANGED_SYMBOL"
    ]
    assert not [o for o in machine["audit_obligation_ledger"] if o["kind"] == "CHANGED_SYMBOL"]
    for n in (1, 2):
        ledger = json.loads((run_dir / "ledgers" / f"pr-{n}-ledger.json").read_text())
        assert not [c for c in ledger["claim_seeds"] if c["claim_kind"] == "CHANGED_SYMBOL"]
        assert not [o for o in ledger["obligations"] if o["kind"] == "CHANGED_SYMBOL"]


def test_symbol_index_survives_and_matches_the_census(run_dir: Path) -> None:
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    census = {
        s["symbol_id"]: s
        for n in (1, 2)
        for s in json.loads((run_dir / "ledgers" / f"pr-{n}-ledger.json").read_text())[
            "changed_symbols"
        ]
    }
    rows = {s["symbol_id"]: s for s in audit["changed_symbol_ledger"]}
    assert set(rows) == set(census)
    for sid, row in rows.items():
        assert row["scope_disposition"] == "INDEX_ONLY" and row["claim_ids"] == []
        assert row["materiality"] == census[sid]["materiality"]
    # An index row never holds convergence back on its own.
    assert not [u for u in audit["residual_unknowns"] if "CHANGED_SYMBOL" in u["description"]]


def test_an_audit_with_no_changed_symbols_fits_the_schema() -> None:
    from jsonschema import Draft202012Validator

    schema = json.loads((SCRIPTS.parent / "schemas" / "audit-output.schema.json").read_text())
    ledger_schema = schema["properties"]["changed_symbol_ledger"]
    assert not list(Draft202012Validator(ledger_schema).iter_errors([]))


# ---- finalize --check --lane: a lane checks itself before any other lane exists


def lane_check(run_dir: Path, name: str = "all") -> subprocess.CompletedProcess[str]:
    return finalized(run_dir, "--check", "--lane", name)


def test_lane_check_passes_alone_without_other_lanes_or_judgment(run_dir: Path) -> None:
    (run_dir / "lanes" / "verify-checker.json").unlink()
    (run_dir / "judgment.json").unlink()
    before = _tree_digest(run_dir)
    done = lane_check(run_dir)
    assert done.returncode == 0, output(done)
    assert "CHECK PASS (lane all)" in done.stdout and "authority ids not checked" in done.stdout
    assert _tree_digest(run_dir) == before


def test_lane_check_reports_every_refusal_not_just_the_first(run_dir: Path) -> None:
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["prs"][0]["head_sha"] = "e" * 40
    lane["prs"][0]["scope_fidelity"] = lane["prs"][0]["scope_fidelity"][:-1]
    lane["findings"][0]["authority"] = "AUTH-UNDECLARED"
    path.write_text(json.dumps(lane))
    before = _tree_digest(run_dir)
    done = lane_check(run_dir)
    assert done.returncode == 1, output(done)
    assert "frozen head is" in done.stdout
    assert "must disposition every changed file" in done.stdout
    assert "AUTH-UNDECLARED is not declared" in done.stdout
    assert _tree_digest(run_dir) == before


def test_lane_check_refuses_a_missing_lane_file(run_dir: Path) -> None:
    done = lane_check(run_dir, "nope")
    assert done.returncode == 1 and "no " in done.stdout


def test_whole_run_check_still_refuses_missing_lane_coverage(run_dir: Path) -> None:
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["prs"] = lane["prs"][:1]
    lane["findings"] = [f for f in lane["findings"] if 2 not in f["prs"]]
    path.write_text(json.dumps(lane))
    done = finalized(run_dir, "--check")
    assert done.returncode == 1
    assert "lanes must cover the frozen PR set exactly" in done.stdout


# ---- probes the census rules out are derived NOT_APPLICABLE


def probe_facts():  # noqa: ANN201 - the module object
    return pipeline.load_script("probe_facts")


def _facts(classes: list[str], **pr: object) -> tuple[dict, dict, dict]:
    frozen = {"prs": [{"pr": 1, "stacked_on": None, "overlaps_with": [], **pr}]}
    ledger = {
        "artifact_inventory": [{"classification": c} for c in classes],
        "closure_seeds": [],
    }
    return frozen, {"ci_failures": []}, ledger


def test_docs_only_pr_derives_runtime_probes_not_applicable() -> None:
    frozen, snap, ledger = _facts(["DOCUMENTATION"])
    derived = probe_facts().derived_probes(1, frozen, snap, ledger)
    assert set(derived) == {
        "adversarial_input",
        "base_discrimination",
        "merged_tree",
        "ci_causality",
        "ingress_reachability",
    }


def test_source_change_keeps_runtime_probes_required() -> None:
    frozen, snap, ledger = _facts(["SOURCE", "DOCUMENTATION"])
    derived = probe_facts().derived_probes(1, frozen, snap, ledger)
    assert set(derived) == {"merged_tree", "ci_causality"}


def test_workflow_change_keeps_adversarial_input_required() -> None:
    # A workflow reads event payloads: it can add an external-input path.
    frozen, snap, ledger = _facts(["WORKFLOW"])
    derived = probe_facts().derived_probes(1, frozen, snap, ledger)
    assert "adversarial_input" not in derived
    assert {"base_discrimination", "ingress_reachability"} <= set(derived)


def test_lock_only_change_keeps_base_discrimination_required() -> None:
    frozen, snap, ledger = _facts(["DEPENDENCY_MANIFEST"])
    derived = probe_facts().derived_probes(1, frozen, snap, ledger)
    assert "base_discrimination" not in derived
    assert {"adversarial_input", "ingress_reachability"} <= set(derived)


def test_external_stack_edge_keeps_merged_tree_required() -> None:
    frozen, snap, ledger = _facts(["DOCUMENTATION"], stacked_on_external=9)
    assert "merged_tree" not in probe_facts().derived_probes(1, frozen, snap, ledger)
    frozen, snap, ledger = _facts(["DOCUMENTATION"], stacked_under_external=[9])
    assert "merged_tree" not in probe_facts().derived_probes(1, frozen, snap, ledger)


def test_failing_check_keeps_ci_causality_required() -> None:
    frozen, _, ledger = _facts(["DOCUMENTATION"])
    snap = {"ci_failures": [{"name": "lint"}]}
    assert "ci_causality" not in probe_facts().derived_probes(1, frozen, snap, ledger)


def test_lane_na_contradicting_the_facts_is_refused(run_dir: Path) -> None:
    path = run_dir / "snapshots" / "pr-1.json"
    snap = json.loads(path.read_text())
    snap["ci_failures"] = [{"name": "lint", "conclusion": "failure"}]
    path.write_text(json.dumps(snap))
    lane_path = run_dir / "lanes" / "all.json"
    lane = json.loads(lane_path.read_text())
    lane["prs"][0]["probes"]["ci_causality"] = {"status": "NOT_APPLICABLE", "evidence": "green"}
    lane_path.write_text(json.dumps(lane))
    assert "ci_causality probe cannot be NOT_APPLICABLE" in refused(run_dir)


def test_omitted_derivable_probe_is_recorded_not_applicable(run_dir: Path) -> None:
    lane_path = run_dir / "lanes" / "all.json"
    lane = json.loads(lane_path.read_text())
    del lane["prs"][0]["probes"]["merged_tree"]
    lane_path.write_text(json.dumps(lane))
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    probes = next(e for e in audit["shared_evidence_index"] if e["evidence_id"] == "E-PROBES-1")
    assert "merged_tree=NOT_APPLICABLE: derived:" in probes["fact_proven"]
    assert "U-PROBE-1-merged_tree" not in {u["unknown_id"] for u in audit["residual_unknowns"]}


def test_omitted_nonderivable_probe_withholds_ready(run_dir: Path) -> None:
    lane_path = run_dir / "lanes" / "all.json"
    lane = json.loads(lane_path.read_text())
    del lane["prs"][0]["probes"]["adversarial_input"]  # PR 1 changes source
    lane_path.write_text(json.dumps(lane))
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)
    assert verdict["merge_readiness"] not in {"READY", "READY_WITH_NON_BLOCKING_NOTES"}
    assert any(u["unknown_id"].startswith("U-PROBE-1") for u in audit["residual_unknowns"])


def test_prepare_writes_the_derived_probe_plan() -> None:
    frozen, snap, ledger = _facts(["DOCUMENTATION"])
    doc = probe_facts().plan(frozen, {1: snap}, {1: ledger})
    assert doc["schema"] == "l9.pr-audit.derived-probes/v1"
    assert "merged_tree" in doc["prs"]["1"]


# ---- lanes cross-verify: each blocking finding goes to a lane that judged none of its PRs


def split_lanes(run_dir: Path, extra_pr2_lane: bool = False) -> None:
    """Lane one judges PR 1, lane two judges PR 2 and authors F-2-1."""
    path = run_dir / "lanes" / "all.json"
    doc = json.loads(path.read_text())
    one = {**doc, "lane": "one", "prs": doc["prs"][:1], "findings": []}
    two = {**doc, "lane": "two", "prs": doc["prs"][1:]}
    path.unlink()
    (run_dir / "lanes" / "one.json").write_text(json.dumps(one))
    (run_dir / "lanes" / "two.json").write_text(json.dumps(two))
    if extra_pr2_lane:
        twob = {**doc, "lane": "twob", "prs": doc["prs"][1:], "findings": []}
        (run_dir / "lanes" / "twob.json").write_text(json.dumps(twob))
    (run_dir / "lanes" / "verify-checker.json").unlink()


def plan(run_dir: Path) -> dict:
    (run_dir / "runs" / "verification" / "receipt.json").unlink(missing_ok=True)
    done = verify(run_dir, "--plan")
    assert done.returncode == 0, output(done)
    return json.loads((run_dir / "runs" / "verification" / "assignments.json").read_text())


def test_plan_gives_a_finding_to_a_lane_that_judged_none_of_its_prs(run_dir: Path) -> None:
    split_lanes(run_dir)
    doc = plan(run_dir)
    (item,) = doc["findings"]
    assert item["finding_id"] == "F-2-1" and item["author_lane"] == "two"
    assert item["verifier_lane"] == "one"
    assert doc["ineligible"] == {"one": [1], "two": [2]}


def test_plan_gives_a_fresh_verifier_when_no_lane_is_eligible(run_dir: Path) -> None:
    doc = plan(run_dir)  # one lane judged both PRs
    assert [f["verifier_lane"] for f in doc["findings"]] == [None]


def test_plan_balances_findings_across_eligible_lanes(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audit_run = pipeline.load_script("run_audit")
    frozen = json.loads((run_dir / "frozen-pr-set.json").read_text())
    frozen["prs"] = [
        {"pr": n, "head_sha": f"{n}" * 40, "base_ref": "main", "stacked_on": None}
        for n in (1, 2, 3)
    ]
    (run_dir / "frozen-pr-set.json").write_text(json.dumps(frozen))
    lanes = [
        {"lane": "a", "prs": [{"pr": 1}], "findings": [{"id": f"F-1-{i}"} for i in (1, 2, 3, 4)]},
        {"lane": "b", "prs": [{"pr": 2}], "findings": []},
        {"lane": "c", "prs": [{"pr": 3}], "findings": []},
    ]
    monkeypatch.setattr(audit_run, "_lanes", lambda run: (lanes, []))
    monkeypatch.setattr(
        audit_run, "required_verifications", lambda run: {f"F-1-{i}": [1] for i in (1, 2, 3, 4)}
    )
    doc = audit_run.write_verification_plan(run_dir)
    picks = [f["verifier_lane"] for f in doc["findings"]]
    assert sorted(picks) == ["b", "b", "c", "c"]
    assert "a" not in picks


def test_a_semantic_lane_may_verify_another_lanes_finding(run_dir: Path) -> None:
    split_lanes(run_dir)
    doc = plan(run_dir)
    lane = doc["findings"][0]["verifier_lane"]
    pipeline.write_verification(run_dir, "REPRODUCED", verifier=lane)
    done = verify(run_dir, "--fresh-snapshots", run_dir / "snapshots", "--offline")
    assert done.returncode == 0, output(done)
    assert uncovered(run_dir) == {
        "missing_verdicts": [],
        "stale": [],
        "rejected": [],
        "census": {},
    }
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    assert receipt_unknown(audit) is None


def test_a_lane_that_judged_the_pr_cannot_verify_it_even_if_it_did_not_author_it(
    run_dir: Path,
) -> None:
    split_lanes(run_dir, extra_pr2_lane=True)
    pipeline.write_verification(run_dir, "NOT_REPRODUCED", verifier="twob")
    assert "which judged PR [2]" in refused(run_dir)


# ---- dogfood findings F-2206-3 / F-2206-4: the receipt is cross-checked, verdicts rank


def receipt_path(run_dir: Path) -> Path:
    return run_dir / "runs" / "verification" / "receipt.json"


def test_f3_a_receipt_that_omits_an_unverified_blocker_still_records_u_receipt(
    run_dir: Path,
) -> None:
    audit = produced(run_dir, verdict="INCONCLUSIVE")
    assert "F-2-1" in receipt_unknown(audit)["description"]
    doc = json.loads(receipt_path(run_dir).read_text())
    doc["missing_verdicts"] = []
    receipt_path(run_dir).write_text(json.dumps(doc))
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    gap = receipt_unknown(json.loads((run_dir / "audit.json").read_text()))
    assert gap is not None and "receipt omits" in gap["description"]
    assert "F-2-1" in gap["description"]


@pytest.mark.parametrize("field", ["judgment_sha256", "verify_sha256"])
def test_f3_a_receipt_without_digests_is_refused(run_dir: Path, field: str) -> None:
    produced(run_dir)
    doc = json.loads(receipt_path(run_dir).read_text())
    del doc[field]
    receipt_path(run_dir).write_text(json.dumps(doc))
    done = finalized(run_dir)
    assert done.returncode != 0
    assert "re-run run_audit.py verify" in output(done)
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 0, output(done)
    gap = receipt_unknown(json.loads((run_dir / "audit.json").read_text()))
    assert gap is not None and "digests" in gap["description"]


def one_verdict(run_dir: Path, lane: str, verdict: str) -> None:
    (run_dir / "lanes" / f"verify-{lane}.json").write_text(
        json.dumps(
            {
                "verifier_lane": lane,
                "verifications": [
                    {
                        "finding_id": "F-2-1",
                        "pr_heads": [{"pr": 2, "head_sha": HEAD[2]}],
                        "verdict": verdict,
                        "evidence": ["re-ran the caller on the head"],
                        "rationale": "independent re-run",
                    }
                ],
            }
        )
    )


@pytest.mark.parametrize(
    "first,second", [("INCONCLUSIVE", "NOT_REPRODUCED"), ("NOT_REPRODUCED", "INCONCLUSIVE")]
)
def test_f4_the_receipt_verdict_does_not_depend_on_file_order(
    run_dir: Path, first: str, second: str
) -> None:
    receipt_path(run_dir).unlink()
    assert verify(run_dir, "--plan").returncode == 0
    for stale in (run_dir / "lanes").glob("verify-*.json"):
        stale.unlink()
    one_verdict(run_dir, "aa", first)
    one_verdict(run_dir, "zz", second)
    done = verify(run_dir, "--fresh-snapshots", run_dir / "snapshots", "--offline")
    assert done.returncode == 0, output(done)
    doc = json.loads(receipt_path(run_dir).read_text())
    assert doc["verdicts"]["F-2-1"]["verdict"] == "NOT_REPRODUCED"
    assert doc["missing_verdicts"] == []


# ---- dogfood finding F-2206-6: CI facts refute as derivation reads them; classes never do


def test_f6_a_ci_causality_seed_refutes_a_lane_na() -> None:
    frozen, snap, ledger = _facts(["DOCUMENTATION"])
    ledger["closure_seeds"] = [{"closure_kind": "CI_CAUSALITY"}]
    probes = {"ci_causality": {"status": "NOT_APPLICABLE", "evidence": "green"}}
    errors = probe_facts().contradictions(1, probes, frozen, snap, ledger)
    assert errors and "ci_causality probe cannot be NOT_APPLICABLE" in errors[0]
    # derived_probes reads the same facts: it does not derive ci_causality here either.
    assert "ci_causality" not in probe_facts().derived_probes(1, frozen, snap, ledger)


@pytest.mark.parametrize(
    "probe", ["adversarial_input", "base_discrimination", "ingress_reachability"]
)
def test_f6_a_class_na_on_a_source_pr_stays_the_lanes_judgment(probe: str) -> None:
    # A source file can be dead code (offline profiler scripts nothing runs), so the classes
    # cannot prove the probe applies; the lane's NOT_APPLICABLE is carried with its evidence.
    frozen, snap, ledger = _facts(["SOURCE"])
    probes = {probe: {"status": "NOT_APPLICABLE", "evidence": "nothing reads these scripts"}}
    assert probe_facts().contradictions(1, probes, frozen, snap, ledger) == []


# ---- dogfood finding F-2206-2: lane runs are labelled lane-reported, never re-run evidence


def test_f2_lane_runs_and_probes_are_labelled_lane_reported(run_dir: Path) -> None:
    audit = produced(run_dir)
    records = {e["evidence_id"]: e for e in audit["shared_evidence_index"]}
    runs = [e for i, e in records.items() if i.startswith("E-VAL-")]
    assert runs, "the fixture lane records validation runs"
    for record in runs + [records["E-PROBES-1"]]:
        assert record["fact_proven"].startswith("lane-reported: "), record["evidence_id"]


# ---- dogfood finding F-2206-8: a class NOT_APPLICABLE the facts do not derive needs a reason


@pytest.mark.parametrize("evidence", ["", "n/a", "not applicable"])
def test_f8_a_bare_class_na_on_a_source_pr_is_refused(evidence: str) -> None:
    frozen, snap, ledger = _facts(["SOURCE"])
    probes = {"adversarial_input": {"status": "NOT_APPLICABLE", "evidence": evidence}}
    errors = probe_facts().contradictions(1, probes, frozen, snap, ledger)
    assert errors and "adversarial_input probe is NOT_APPLICABLE" in errors[0]


def test_f8_a_derived_class_na_needs_no_reason() -> None:
    # Docs only: the census itself rules the probe out, so a terse lane note is not refused.
    frozen, snap, ledger = _facts(["DOCUMENTATION"])
    probes = {"adversarial_input": {"status": "NOT_APPLICABLE", "evidence": "n/a"}}
    assert probe_facts().contradictions(1, probes, frozen, snap, ledger) == []


# ---- dogfood finding F-2206-9: the verify file names its verifier; digests bind the assembler


def test_f9_verify_rejects_a_file_that_names_another_verifier(run_dir: Path) -> None:
    receipt_path(run_dir).unlink()
    assert verify(run_dir, "--plan").returncode == 0
    verifier_verdicts(run_dir)
    path = run_dir / "lanes" / "verify-checker.json"
    doc = json.loads(path.read_text())
    doc["verifier_lane"] = "outsider"
    path.write_text(json.dumps(doc))
    done = verify(run_dir, "--fresh-snapshots", run_dir / "snapshots", "--offline")
    assert done.returncode == 0, output(done)
    gaps = uncovered(run_dir)
    assert gaps["rejected"]
    assert all("must be verify-outsider.json" in r["reason"] for r in gaps["rejected"])
    assert gaps["missing_verdicts"] == ["F-2-1"]


def test_f9_the_assembler_refuses_a_file_that_names_another_verifier(run_dir: Path) -> None:
    path = run_dir / "lanes" / "verify-checker.json"
    doc = json.loads(path.read_text())
    doc["verifier_lane"] = "outsider"
    path.write_text(json.dumps(doc))
    assert "a verify file is named verify-<verifier_lane>.json" in refused(run_dir)


def test_f9_a_direct_assembler_run_checks_the_receipt_digests(run_dir: Path) -> None:
    produced(run_dir)
    path = run_dir / "lanes" / "verify-checker.json"
    doc = json.loads(path.read_text())
    doc["verifications"][0]["rationale"] = "edited after verify"
    path.write_text(json.dumps(doc))
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 0, output(done)
    gap = receipt_unknown(json.loads((run_dir / "audit.json").read_text()))
    assert gap is not None and "changed after verify" in gap["description"]


# ---- the scripted close: machine verdicts in place of a verifier lane, and `close`


def machine_verdict(run_dir: Path, verdict: str = "REPRODUCED") -> None:
    """Give F-2-1 a check and the verdict a per-lane hand-back check would have kept for it."""
    repro = pipeline.load_script("reproduce_findings")
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    target = next(f for f in lane["findings"] if f["id"] == "F-2-1")
    target["reproduction"] = {
        "kind": "source",
        "ref": "pr/2",
        "path": "src/b.py",
        "pattern": r"def b\(x\)",
        "expect": "PRESENT",
    }
    path.write_text(json.dumps(lane))
    frozen = json.loads((run_dir / "frozen-pr-set.json").read_text())
    heads = {p["pr"]: p["head_sha"] for p in frozen["prs"]}
    kept = run_dir / repro.MACHINE_DIR
    kept.mkdir(parents=True, exist_ok=True)
    (kept / "F-2-1.json").write_text(
        json.dumps(
            {
                "schema": repro.SCHEMA,
                "digest": repro.digest(target, heads),
                "verification": {
                    "finding_id": "F-2-1",
                    "verdict": verdict,
                    "evidence": [f"/def b\\(x\\)/ is PRESENT in src/b.py@{heads[2][:12]} (pr/2)"],
                    "rationale": "The finding's own check, run by script on the frozen head.",
                    "pr_heads": [{"pr": 2, "head_sha": heads[2]}],
                },
            }
        )
    )


def test_verify_reads_machine_verdicts_with_no_verifier_lane(run_dir: Path) -> None:
    (run_dir / "runs" / "verification" / "receipt.json").unlink()
    (run_dir / "lanes" / "verify-checker.json").unlink()
    machine_verdict(run_dir)
    done = verify(run_dir, "--fresh-snapshots", run_dir / "snapshots", "--offline")
    assert done.returncode == 0, output(done)
    assert "reproduce merge-blocking findings by script: REPRODUCED 1" in done.stdout
    assert json.loads((run_dir / "lanes" / "verify-machine.json").read_text())["verifier_lane"] == (
        "machine"
    )
    done = finalized(run_dir)
    assert done.returncode == 0, output(done)[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    assert not any(u["unknown_id"] == "U-VERIFY-F-2-1" for u in audit["residual_unknowns"])
    assert next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")["merge_blocking"]


def test_the_plan_assigns_a_checked_finding_to_the_machine(run_dir: Path) -> None:
    machine_verdict(run_dir)
    assert verify(run_dir, "--plan").returncode == 0
    plan = json.loads((run_dir / "runs" / "verification" / "assignments.json").read_text())
    assert [i["verifier_lane"] for i in plan["findings"] if i["finding_id"] == "F-2-1"] == [
        "machine"
    ]


def test_close_is_verify_then_finalize(run_dir: Path, tmp_path: Path) -> None:
    import shutil

    (run_dir / "runs" / "verification" / "receipt.json").unlink()
    (run_dir / "lanes" / "verify-checker.json").unlink()
    machine_verdict(run_dir)
    twin = tmp_path / "twin"
    shutil.copytree(run_dir, twin)
    done = run(
        SCRIPTS / "run_audit.py", "close", "--run-dir", run_dir,
        "--fresh-snapshots", run_dir / "snapshots", "--offline",
    )  # fmt: skip
    assert done.returncode == 0, output(done)[-3000:]
    assert verify(twin, "--fresh-snapshots", twin / "snapshots", "--offline").returncode == 0
    assert finalized(twin).returncode == 0

    def verdicts(d: Path) -> list:
        audit = json.loads((d / "audit.json").read_text())
        return [audit["per_pr_verdicts"], [f["finding_id"] for f in audit["findings"]]]

    assert verdicts(run_dir) == verdicts(twin)
    assert (run_dir / "runs" / "verification" / "receipt.json").is_file()
