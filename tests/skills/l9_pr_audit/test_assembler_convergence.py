"""PRAUDIT-ASM: lane domain adjudication and the judgment shape gaps of the l9-pr-audit assembler.

Before this lane a lane had no way to state a domain disposition, so every domain no finding
touched stayed UNKNOWN and no audit could be COMPLETE or CONVERGED (defect 1). Defects 4 and 5:
an undeclared judgment `unknowns` item shape, and an unstated empty `merge_order` for one PR.
Defects 2 and 3 (evidence projection, out-of-set PRs) are delivered by PR #2172, which this
work is stacked on, and are tested there.

Offline and synthetic. The run-directory helpers come from the sibling pipeline suite, which
is loaded by path (the repository runs pytest with --import-mode=importlib).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "l9_pr_audit_pipeline_helpers", Path(__file__).with_name("test_audit_pipeline.py")
)
assert _SPEC and _SPEC.loader
pipeline = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = pipeline
_SPEC.loader.exec_module(pipeline)

HEAD = pipeline.HEAD
SCRIPTS = pipeline.SCRIPTS
run = pipeline.run
assembled = pipeline.assembled
refused = pipeline.refused
run_dir = pipeline.run_dir  # the two-PR fixture, reused as-is

DOMAINS = [
    "CHANGE_DISCIPLINE",
    "COMMUNICATION_CONTRACTS",
    "CROSS_PR",
    "INTENT_SCOPE",
    "LEVERAGE_SIMPLICITY",
    "OWNERSHIP_AUTHORITY",
    "RELIABILITY_OBSERVABILITY",
    "ROUTING_INTEGRATION",
    "SCHEMA_CONFIGURATION",
    "SECURITY",
    "STRUCTURE_SOURCE_OF_TRUTH",
    "TESTING_VALIDATION",
]
NOT_APPLICABLE_DOMAINS = {"CROSS_PR", "ROUTING_INTEGRATION", "SCHEMA_CONFIGURATION"}


def disposition(domain: str, status: str | None = None) -> dict:
    status = status or ("NOT_APPLICABLE" if domain in NOT_APPLICABLE_DOMAINS else "PASS")
    evidence = [
        {
            "locator": f"src/a.py:1@{HEAD[1]}",
            "path": "src/a.py",
            "revision": HEAD[1],
            "evidence_type": "SOURCE",
            "status": "CONFIRMED",
            "fact": f"{domain}: inspected a() on the head",
        }
    ]
    return {
        "domain": domain,
        "status": status,
        "basis": f"{domain} judged on the head",
        "evidence": [] if status == "UNKNOWN" else evidence,
    }


def judgment_doc(merge_order: list[int]) -> dict:
    return {
        "audit_id": "audit.single.test",
        "validation_authority": "AUTH-LAW",
        "mutation_guard": "AUTH-GUARD",
        "authorities": [
            {
                "authority_id": "AUTH-LAW",
                "kind": "REPOSITORY_LAW",
                "source": "LAW.md",
                "scope": "public API is stable",
                "precedence": 1,
            },
            {
                "authority_id": "AUTH-GUARD",
                "kind": "MUTATION_GUARD",
                "source": "LAW.md#guard",
                "scope": "who may edit",
                "precedence": 1,
            },
        ],
        "components": [
            {
                "component_id": "core",
                "responsibilities": ["core logic"],
                "path_prefixes": ["src/", "tests/"],
                "authority_ids": ["AUTH-LAW"],
            }
        ],
        "boundaries": [],
        "reconcile": {},
        "merge_order": merge_order,
    }


@pytest.fixture()
def single_run(tmp_path: Path) -> Path:
    files = [
        pipeline.pyfile("src/a.py", "def a():\n    return 1\n", "def a():\n    return 2\n"),
        pipeline.pyfile("tests/test_a.py", None, "def test_a():\n    assert True\n"),
    ]
    for sub in ("snapshots", "ledgers", "lanes"):
        (tmp_path / sub).mkdir()
    (tmp_path / "snapshots" / "pr-1.json").write_text(json.dumps(pipeline.snapshot(1, files)))
    done = run(
        SCRIPTS / "build_change_ledger.py",
        "--snapshot",
        tmp_path / "snapshots" / "pr-1.json",
        "--output",
        tmp_path / "ledgers" / "pr-1-ledger.json",
    )
    assert done.returncode == 0, done.stderr
    (tmp_path / "frozen-pr-set.json").write_text(
        json.dumps(
            {
                "repository": pipeline.REPO_NAME,
                "default_branch": "main",
                "default_branch_sha": pipeline.MAIN,
                "prs": [{"pr": 1, "head_sha": HEAD[1], "base_ref": "main", "stacked_on": None}],
            }
        )
    )
    binding = run(SCRIPTS / "verify_canonical_authority.py", "--mode", "admitted")
    (tmp_path / "canonical-binding.json").write_text(binding.stdout)
    done = run(
        SCRIPTS / "build_audit_bundle.py",
        "--materialize-machine-rows",
        tmp_path / "machine-rows.json",
        "--authority-id",
        "AUTH-LAW",
        "--change-ledger",
        tmp_path / "ledgers" / "pr-1-ledger.json",
    )
    assert done.returncode == 0, done.stdout + done.stderr
    machine = json.loads((tmp_path / "machine-rows.json").read_text())
    receipt_dir = tmp_path / "runs" / "verification"
    receipt_dir.mkdir(parents=True)
    (receipt_dir / "receipt.json").write_text(
        json.dumps(
            {
                "schema": pipeline.RECEIPT_SCHEMA,
                "head_by_pr": {"1": HEAD[1]},
                "commands": [
                    {
                        "command": "pytest -q",
                        "head_sha": HEAD[1],
                        "exit_code": 0,
                        "measured_result": "passed",
                        "provenance": "independent-verifier",
                    }
                ],
                "claim_ids": [str(c["claim_id"]) for c in machine["claim_validation_matrix"]],
                "obligation_ids": sorted(
                    {str(o["obligation_id"]) for o in machine["audit_obligation_ledger"]}
                    | {"OB-O-1", "OB-TD-1"}
                ),
                "probe_ids": {"1": list(pipeline.PROBES)},
                "observed_finding_ids": [],
            }
        )
    )
    (tmp_path / "lanes" / "all.json").write_text(
        json.dumps(
            {
                "lane": "all",
                "prs": [pipeline.lane_pr(1, "READY", ["src/a.py", "tests/test_a.py"])],
                "findings": [],
                "cross_pr": [],
                "unknowns": [],
                "domain_dispositions": [disposition(d) for d in DOMAINS],
            }
        )
    )
    (tmp_path / "judgment.json").write_text(json.dumps(judgment_doc([])))
    return tmp_path


def lane(run_dir: Path) -> dict:
    return json.loads((run_dir / "lanes" / "all.json").read_text())


def edit_lane(run_dir: Path, **changes: object) -> None:
    doc = lane(run_dir)
    doc.update(changes)
    (run_dir / "lanes" / "all.json").write_text(json.dumps(doc))


def edit_judgment(run_dir: Path, **changes: object) -> None:
    doc = json.loads((run_dir / "judgment.json").read_text())
    doc.update(changes)
    (run_dir / "judgment.json").write_text(json.dumps(doc))


def finalize(run_dir: Path) -> dict:
    done = run(SCRIPTS / "run_audit.py", "finalize", "--run-dir", run_dir)
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-4000:]
    return json.loads((run_dir / "audit.json").read_text())


def domain_rows(audit: dict) -> dict[str, str]:
    return {r["domain"]: r["status"] for r in audit["audit_coverage"]["domain_assessments"]}


def without(run_dir: Path, domain: str) -> list[dict]:
    return [d for d in lane(run_dir)["domain_dispositions"] if d["domain"] != domain]


# ---- (1) domain dispositions ------------------------------------------------------------


# Convergence gates this fixture cannot meet offline, and which no domain disposition touches:
# U-CANON (CI has no authority checkout, so the canonical binding is UNAVAILABLE) and U-OBL
# (changed-symbol and test-discrimination machine rows have no lane adjudication field yet).
NON_DOMAIN_GATES = {"U-CANON", "U-OBL-1"}


def test_every_domain_adjudicated_leaves_no_domain_gate(single_run: Path) -> None:
    audit = finalize(single_run)
    assert domain_rows(audit) == {
        d: ("NOT_APPLICABLE" if d in NOT_APPLICABLE_DOMAINS else "PASS") for d in DOMAINS
    }
    blocking = {u["unknown_id"] for u in audit["residual_unknowns"] if u["blocks_convergence"]}
    assert blocking <= NON_DOMAIN_GATES
    # Every PASS domain claim survived its probe; NOT_APPLICABLE domains have NOT_APPLICABLE probes.
    fals = {f["falsification_id"]: f for f in audit["falsification_ledger"]}
    for c in audit["claim_validation_matrix"]:
        if c["claim_kind"] != "AUDIT_DOMAIN" or c["subject"] == "CHANGE_DISCIPLINE":
            continue
        want = "NOT_APPLICABLE" if c["subject"] in NOT_APPLICABLE_DOMAINS else "SURVIVED"
        assert {fals[f]["result"] for f in c["falsification_ids"]} == {want}, c["subject"]
    # A ready PR under PARTIAL coverage projects combined UNKNOWN, which validates; it used to
    # project READY and fail validation ("combined READY requires COMPLETE audit coverage").
    assert audit["per_pr_verdicts"][0]["merge_readiness"] == "READY"
    assert audit["combined_merge_readiness"] == "UNKNOWN"


def domain_convergence_errors(audit: dict) -> list[str]:
    """The validator's domain-level objections to this audit claiming CONVERGED."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        bab = pipeline.load_script("build_audit_bundle")
    finally:
        sys.path.remove(str(SCRIPTS))
    claimed = json.loads(json.dumps(audit))
    claimed["executive_verdict"]["convergence_status"] = "CONVERGED"
    claimed["audit_coverage"]["status"] = "COMPLETE"
    return [e for e in bab.validate_audit(claimed) if "domain" in e and "UNKNOWN" in e]


def test_adjudicated_domains_give_the_validator_no_domain_objection(single_run: Path) -> None:
    assert domain_convergence_errors(finalize(single_run)) == []


def test_unadjudicated_domain_stays_unknown_and_blocks_convergence(single_run: Path) -> None:
    edit_lane(single_run, domain_dispositions=without(single_run, "SECURITY"))
    audit = finalize(single_run)
    assert domain_rows(audit)["SECURITY"] == "UNKNOWN"
    assert audit["executive_verdict"]["convergence_status"] != "CONVERGED"
    assert audit["combined_merge_readiness"] != "READY"
    errors = domain_convergence_errors(audit)
    assert any("SECURITY" in e for e in errors), errors
    assert any("CONVERGED cannot retain UNKNOWN audit-domain assessments" in e for e in errors)


def test_unknown_disposition_is_never_promoted_to_pass(single_run: Path) -> None:
    edit_lane(
        single_run,
        domain_dispositions=without(single_run, "SECURITY") + [disposition("SECURITY", "UNKNOWN")],
    )
    audit = finalize(single_run)
    assert domain_rows(audit)["SECURITY"] == "UNKNOWN"
    assert audit["executive_verdict"]["convergence_status"] != "CONVERGED"


def test_fail_disposition_without_a_finding_is_refused(single_run: Path) -> None:
    edit_lane(
        single_run,
        domain_dispositions=without(single_run, "SECURITY") + [disposition("SECURITY", "FAIL")],
    )
    assert "needs the finding that fails it" in refused(single_run)


def test_pass_disposition_without_evidence_fails_the_lane_schema(single_run: Path) -> None:
    empty = {**disposition("SECURITY"), "evidence": []}
    edit_lane(single_run, domain_dispositions=without(single_run, "SECURITY") + [empty])
    assert "lane-findings.schema.json" in refused(single_run)


def test_pass_disposition_on_inference_only_is_refused(single_run: Path) -> None:
    weak = disposition("SECURITY")
    weak["evidence"][0]["status"] = "INFERENCE"
    edit_lane(single_run, domain_dispositions=without(single_run, "SECURITY") + [weak])
    assert "PASS without CONFIRMED evidence" in refused(single_run)


def test_finding_in_a_domain_overrides_a_pass_disposition(run_dir: Path) -> None:
    edit_lane(run_dir, domain_dispositions=[disposition("COMMUNICATION_CONTRACTS")])
    audit = assembled(run_dir)
    assert domain_rows(audit)["COMMUNICATION_CONTRACTS"] == "FAIL"


def test_domain_needs_a_disposition_for_every_frozen_pr(run_dir: Path) -> None:
    # The two-PR fixture's single lane covers both PRs: SECURITY PASS holds for both.
    edit_lane(run_dir, domain_dispositions=[disposition("SECURITY")])
    assert domain_rows(assembled(run_dir))["SECURITY"] == "PASS"
    # Split the PRs across two lanes, only one of which adjudicates SECURITY: it stays UNKNOWN.
    doc = lane(run_dir)
    first = {**doc, "lane": "one", "prs": doc["prs"][:1], "findings": []}
    second = {**doc, "lane": "two", "prs": doc["prs"][1:], "domain_dispositions": []}
    (run_dir / "lanes" / "all.json").unlink()
    (run_dir / "lanes" / "one.json").write_text(json.dumps(first))
    (run_dir / "lanes" / "two.json").write_text(json.dumps(second))
    assert domain_rows(assembled(run_dir))["SECURITY"] == "UNKNOWN"


# ---- (4) judgment unknowns item shape ---------------------------------------------------


def test_malformed_judgment_unknown_fails_schema_not_keyerror(single_run: Path) -> None:
    edit_judgment(
        single_run,
        unknowns=[{"what": "x", "blocks": ["not", "a", "string"], "evidence_needed": "y"}],
    )
    msg = refused(single_run)
    assert "judgment.schema.json" in msg and "KeyError" not in msg
    assert "blocks_readiness" in msg


def test_well_formed_judgment_unknown_is_projected(single_run: Path) -> None:
    edit_judgment(
        single_run,
        unknowns=[
            {"what": "x", "blocks": "readiness", "blocks_readiness": False, "evidence_needed": "y"}
        ],
    )
    audit = assembled(single_run)
    u = next(u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-J-1")
    assert u["affected_conclusion"] == "readiness" and u["blocks_readiness"] is False


# ---- (5) merge_order of a single-PR audit -----------------------------------------------


def test_single_pr_merge_order_must_be_empty(single_run: Path) -> None:
    edit_judgment(single_run, merge_order=[1])
    assert "merge_order must be empty for a single-PR audit" in refused(single_run)
