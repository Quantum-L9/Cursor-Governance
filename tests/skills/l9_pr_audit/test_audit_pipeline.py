"""l9-pr-audit end-to-end pipeline: census -> lanes -> assemble -> derive -> validate -> bundle.

Offline and synthetic. The multi-PR case is the one that used to be unrepresentable: a clean
PR audited beside a PR with a merge-blocking finding must still project as ready, because an
audit-wide FAIL domain owned by another PR's finding is not this PR's defect.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills/l9-pr-audit/scripts"
# Fixture runs never post finding threads to GitHub (scripts/finding_threads.py).
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "L9_PR_AUDIT_NO_POST": "1"}
MAIN = "a" * 40
HEAD = {1: "b" * 40, 2: "c" * 40}
REPO_NAME = "Quantum-L9/example"
RULES = {
    "branch": "main",
    "source": "repos/x/rules/branches/main",
    "required_status_checks": ["ci"],
    "required_workflows": [".github/workflows/org-ci.yml"],
    "required_approving_review_count": 0,
    "required_review_thread_resolution": True,
    "classic_protection": {
        "status": "ABSENT",
        "source": "repos/x/branches/main/protection",
        "required_status_checks": [],
    },
}
PROBES = [
    "adversarial_input",
    "base_discrimination",
    "merged_tree",
    "ci_causality",
    "ingress_reachability",
    "law_conformance",
]
RECEIPT_SCHEMA = "l9.pr-audit.verification-run-receipt/v2"


def seal_fixture_receipt(run_dir: Path) -> None:
    """Bind a fixture receipt to the run's current judgment and verdict files.

    ``run_audit.py verify`` writes these digests; a fixture receipt stands in for it, so it is
    sealed just before each script reads it, as a fresh verify would. A receipt the real
    ``verify`` wrote carries no ``_fixture`` mark and is never resealed.
    """
    path = run_dir / "runs" / "verification" / "receipt.json"
    if not path.is_file():
        return
    doc = json.loads(path.read_text())
    if not doc.get("_fixture"):
        return
    judgment = run_dir / "judgment.json"
    doc["judgment_sha256"] = (
        hashlib.sha256(judgment.read_bytes()).hexdigest() if judgment.is_file() else ""
    )
    doc["verify_sha256"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((run_dir / "lanes").glob("verify-*.json"))
    }
    # Every run_tests.py record a lane cites, pinned by its bytes as verify pins them.
    cited = {
        entry["test_run"]
        for lane in (run_dir / "lanes").glob("*.json")
        if not lane.name.startswith("verify-")
        for rec in json.loads(lane.read_text()).get("prs", [])
        for entry in rec.get("validation_runs", [])
        if entry.get("test_run")
    }
    doc["test_runs"] = {
        rel: hashlib.sha256((run_dir / rel).read_bytes()).hexdigest()
        for rel in sorted(cited)
        if (run_dir / rel).is_file()
    }
    path.write_text(json.dumps(doc))


def run(*args: object) -> subprocess.CompletedProcess[str]:
    flat = [str(a) for a in args]
    # finalize --check reads the run without writing it, and compares no digests: leave it be.
    if "--run-dir" in flat and "--check" not in flat:
        seal_fixture_receipt(Path(flat[flat.index("--run-dir") + 1]))
    return subprocess.run(
        [sys.executable, *map(str, args)], capture_output=True, text=True, env=ENV
    )


def snapshot(n: int, files: list[dict]) -> dict:
    return {
        "repository": REPO_NAME,
        "pr_number": n,
        "base_sha": MAIN,
        "head_sha": HEAD[n],
        "base_ref": "main",
        "base_ref_sha": MAIN,
        "head_ref": f"feature-{n}",
        "title": f"PR {n}",
        "draft": False,
        "author": "dev",
        "intent": {"source_kind": "PR_BODY", "original_pr_prompt_available": False, "pr_body": ""},
        "files": files,
        "check_runs": [{"id": n, "name": "ci", "status": "completed", "conclusion": "success"}],
        "ci_failures": [],
        "review_threads": [],
        "approvals": [],
        "workflow_runs": [
            {
                "path": ".github/workflows/org-ci.yml",
                "name": "Org CI",
                "status": "completed",
                "conclusion": "success",
            }
        ],
        "merge_rules": dict(RULES),
    }


def pyfile(path: str, base: str | None, head: str) -> dict:
    return {
        "path": path,
        "previous_path": None,
        "status": "added" if base is None else "modified",
        "additions": head.count("\n"),
        "deletions": 0,
        "patch": "".join(f"+{x}\n" for x in head.splitlines()),
        "base_content": base,
        "head_content": head,
    }


def evidence(locator: str, fact: str, **extra: object) -> dict:
    return {
        "locator": locator,
        "path": "src/b.py",
        "revision": HEAD[2],
        "evidence_type": "SOURCE",
        "status": "CONFIRMED",
        "fact": fact,
        "proves": [
            "implementation_surface",
            "behavior_mismatch",
            "finding_origin",
            "merge_blocking_basis",
        ],
        **extra,
    }


def lane_pr(n: int, readiness: str, files: list[str]) -> dict:
    return {
        "pr": n,
        "head_sha": HEAD[n],
        "objective": f"objective of PR {n}",
        "objective_source": "USER",
        "requirements": [
            {"id": "R1", "text": f"PR {n} does what was asked", "status": "MET", "evidence": "diff"}
        ],
        "probes": {
            "adversarial_input": {"status": "DONE", "evidence": "fed malformed payloads; rejected"},
            "base_discrimination": {
                "status": "DONE",
                "evidence": "new tests fail on base revision",
            },
            "merged_tree": {"status": "NOT_APPLICABLE", "evidence": "no stack or overlap"},
            "ci_causality": {"status": "NOT_APPLICABLE", "evidence": "no failing checks"},
            "ingress_reachability": {"status": "DONE", "evidence": "traced from the public entry"},
            "law_conformance": {
                "status": "DONE",
                "evidence": "read the repository law; no rule broken",
            },
        },
        "scope_fidelity": [
            {
                "path": p,
                "disposition": "VALIDATION_REQUIRED" if p.startswith("tests/") else "REQUIRED",
                "basis": "named by the objective",
            }
            for p in files
        ],
        "ci": [],
        "review_threads": [],
        "validation_runs": [
            {
                "command": "pytest -q",
                "tested_revision": HEAD[n],
                "result": "PASS",
                "properties_discriminated": "new tests fail on base",
            }
        ],
        "merge_conflict_with_main": False,
        "readiness": readiness,
        "readiness_basis": "lane verdict",
    }


def complete_receipt(prs: list[int], verdicts: dict[str, dict] | None = None) -> dict:
    """A v2 verification-run receipt with nothing missing, stale or drifted."""
    return {
        "schema": RECEIPT_SCHEMA,
        "produced_by": "run_audit.py verify",
        "head_by_pr": {str(n): HEAD[n] for n in prs},
        "census": {str(n): "REBUILT_IDENTICAL" for n in prs},
        "verdicts": verdicts
        if verdicts is not None
        else {"F-2-1": {"verdict": "REPRODUCED", "verifier_lane": "checker", "head_sha": HEAD[2]}},
        "missing_verdicts": [],
        "stale": [],
        "rejected": [],
        "_fixture": True,
        "judgment_sha256": "",
        "verify_sha256": {},
    }


def write_verification(
    run_dir: Path, verdict: str, verifier: str = "checker", head: str = HEAD[2]
) -> None:
    (run_dir / "lanes" / f"verify-{verifier}.json").write_text(
        json.dumps(
            {
                "verifier_lane": verifier,
                "verifications": [
                    {
                        "finding_id": "F-2-1",
                        "pr_heads": [{"pr": 2, "head_sha": head}],
                        "verdict": verdict,
                        "evidence": ["re-ran the caller against b(x) on the head"],
                        "rationale": "independent re-run",
                    }
                ],
            }
        )
    )


@pytest.fixture()
def run_dir(tmp_path: Path) -> Path:
    files = {
        1: [
            pyfile("src/a.py", "def a():\n    return 1\n", "def a():\n    return 2\n"),
            pyfile(
                "tests/test_a.py",
                None,
                "def test_a():\n    payload = {'k': 1}\n    assert payload\n",
            ),
        ],
        2: [pyfile("src/b.py", "def b():\n    return 1\n", "def b(x):\n    return x\n")],
    }
    (tmp_path / "snapshots").mkdir()
    (tmp_path / "ledgers").mkdir()
    (tmp_path / "lanes").mkdir()
    for n, fs in files.items():
        (tmp_path / "snapshots" / f"pr-{n}.json").write_text(json.dumps(snapshot(n, fs)))
        done = run(
            SCRIPTS / "build_change_ledger.py",
            "--snapshot",
            tmp_path / "snapshots" / f"pr-{n}.json",
            "--output",
            tmp_path / "ledgers" / f"pr-{n}-ledger.json",
        )
        assert done.returncode == 0, done.stderr
    (tmp_path / "frozen-pr-set.json").write_text(
        json.dumps(
            {
                "repository": REPO_NAME,
                "default_branch": "main",
                "default_branch_sha": MAIN,
                "prs": [
                    {"pr": n, "head_sha": HEAD[n], "base_ref": "main", "stacked_on": None}
                    for n in files
                ],
            }
        )
    )
    binding = run(SCRIPTS / "verify_canonical_authority.py", "--mode", "admitted")
    (tmp_path / "canonical-binding.json").write_text(binding.stdout)
    ledgers = [
        a for n in files for a in ("--change-ledger", tmp_path / "ledgers" / f"pr-{n}-ledger.json")
    ]
    done = run(
        SCRIPTS / "build_audit_bundle.py",
        "--materialize-machine-rows",
        tmp_path / "machine-rows.json",
        "--authority-id",
        "AUTH-LAW",
        *ledgers,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    # The verification-run receipt, as run_audit.py verify writes it: bound to the frozen
    # heads, every census rebuilt byte-identically, every merge-blocking finding verdicted.
    # Lane prose alone never projects SURVIVED / validation_result PASS / CONVERGED.
    receipt_dir = tmp_path / "runs" / "verification"
    receipt_dir.mkdir(parents=True)
    (receipt_dir / "receipt.json").write_text(json.dumps(complete_receipt(sorted(files))))
    finding = {
        "id": "F-2-1",
        "prs": [2],
        "title": "b() changed its public signature",
        "finding_class": "CONTRACT",
        "severity": "High",
        "confidence": "Confirmed",
        "origin": "PR_INTRODUCED",
        "merge_blocking": True,
        "merge_blocking_basis": "LAW forbids public signature changes",
        "authority": "AUTH-LAW",
        "expected": "b() keeps its signature",
        "observed": "b(x) breaks every caller",
        "evidence": [evidence(f"src/b.py:1@{HEAD[2]}", "signature changed")],
        "root_cause_state": "CONFIRMED",
        "closure_condition": "b() keeps its signature",
        "implementation_surfaces": ["src/b.py"],
        "closing_validation": {"kind": "COMMAND", "procedure": "pytest -q"},
        "detection": {
            "ci": "MISSED",
            "bot_review": "MISSED",
            "evidence": "CI green, no review thread",
        },
    }
    (tmp_path / "lanes" / "all.json").write_text(
        json.dumps(
            {
                "lane": "all",
                "prs": [
                    lane_pr(1, "READY", ["src/a.py", "tests/test_a.py"]),
                    lane_pr(2, "NOT_READY", ["src/b.py"]),
                ],
                "findings": [finding],
                "cross_pr": [],
                "unknowns": [],
            }
        )
    )
    write_verification(tmp_path, "REPRODUCED")
    (tmp_path / "judgment.json").write_text(
        json.dumps(
            {
                "audit_id": "audit.pipeline.test",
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
                "merge_order": [1, 2],
            }
        )
    )
    return tmp_path


def test_clean_pr_is_ready_beside_a_blocked_pr(run_dir: Path) -> None:
    done = run(SCRIPTS / "run_audit.py", "finalize", "--run-dir", run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    verdicts = {v["pr_number"]: v for v in audit["per_pr_verdicts"]}
    assert verdicts[1]["merge_readiness"] == "READY"
    assert verdicts[2]["merge_readiness"] == "NOT_READY"
    verification = audit["audit_passes"][-1]
    assert verification["pass_type"] == "VERIFICATION"
    assert "verification executed" in verification["measurable_result"]
    assert verdicts[2]["blocking_finding_ids"] == ["F-2-1"]
    # Derive recorded the refutation of PR 2's mirrored readiness claim on a probe.
    refuted = [f for f in audit["falsification_ledger"] if f["result"] == "FALSIFIED"]
    assert refuted and all(
        e.startswith("E-DERIVED-REFUTE-") for f in refuted for e in f["evidence_ids"]
    )
    assert list((run_dir / "bundle").glob("*.zip"))


def test_clean_pr_with_a_note_shares_a_domain_with_another_prs_blocker(run_dir: Path) -> None:
    # PR 1 carries a non-blocking CONTRACT note; PR 2's blocker is CONTRACT too, so both land in
    # one audit-wide FAIL domain. PR 2's blocker must not hold PR 1's notes-only readiness.
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    note = {
        "id": "F-1-1",
        "prs": [1],
        "title": "a() docstring does not mention the new return value",
        "finding_class": "CONTRACT",
        "severity": "Low",
        "confidence": "Confirmed",
        "origin": "PR_INTRODUCED",
        "merge_blocking": False,
        "authority": "AUTH-LAW",
        "expected": "a() documents its return value",
        "observed": "a() returns 2 with no documentation",
        "evidence": [
            evidence(
                f"src/a.py:1@{HEAD[1]}",
                "return value changed without documentation",
                path="src/a.py",
                revision=HEAD[1],
                proves=["implementation_surface", "behavior_mismatch", "finding_origin"],
            )
        ],
        "root_cause_state": "CONFIRMED",
        "closure_condition": "a() documents its return value",
        "implementation_surfaces": ["src/a.py"],
        "closing_validation": {"kind": "COMMAND", "procedure": "pytest -q"},
        "detection": {
            "ci": "MISSED",
            "bot_review": "MISSED",
            "evidence": "CI green, no review thread",
        },
    }
    lane["findings"].append(note)
    path.write_text(json.dumps(lane))
    done = run(SCRIPTS / "run_audit.py", "finalize", "--run-dir", run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    verdicts = {v["pr_number"]: v for v in audit["per_pr_verdicts"]}
    assert verdicts[1]["merge_readiness"] == "READY_WITH_NON_BLOCKING_NOTES"
    assert verdicts[2]["merge_readiness"] == "NOT_READY"
    shared = [
        d
        for d in audit["audit_coverage"]["domain_assessments"]
        if {"F-1-1", "F-2-1"} <= set(d["finding_ids"])
    ]
    assert shared and all(d["status"] == "FAIL" for d in shared)


def test_added_test_file_dict_keys_are_not_symbols(run_dir: Path) -> None:
    ledger = json.loads((run_dir / "ledgers" / "pr-1-ledger.json").read_text())
    names = {s["symbol_name"] for s in ledger["changed_symbols"] if s["path"] == "tests/test_a.py"}
    assert names == {"test_a"}


def test_stale_lane_head_is_refused(run_dir: Path) -> None:
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    lane["prs"][0]["head_sha"] = "d" * 40
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 2 and "re-run the lane" in done.stdout


def test_undispositioned_changed_file_is_refused(run_dir: Path) -> None:
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    lane["prs"][0]["scope_fidelity"] = lane["prs"][0]["scope_fidelity"][:1]
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 2 and "tests/test_a.py" in done.stdout


def set_rules(run_dir: Path, pr: int, **changes: object) -> None:
    path = run_dir / "snapshots" / f"pr-{pr}.json"
    snap = json.loads(path.read_text())
    snap["merge_rules"].update(changes)
    path.write_text(json.dumps(snap))


def readiness(run_dir: Path, pr: int) -> tuple[str, str]:
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 0, done.stdout
    audit = json.loads((run_dir / "audit.json").read_text())
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == pr)
    why = next(
        (
            u["description"]
            for u in audit["residual_unknowns"]
            if u["unknown_id"] == f"U-READY-{pr}"
        ),
        "",
    )
    return verdict["merge_readiness"], why


def test_empty_required_check_set_is_satisfied_vacuously(run_dir: Path) -> None:
    set_rules(run_dir, 1, required_status_checks=[], required_workflows=[])
    done = run(SCRIPTS / "run_audit.py", "finalize", "--run-dir", run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    binding = next(p for p in audit["pr_bindings"] if p["pr_number"] == 1)
    assert binding["required_check_resolution"]["status"] == "NONE"
    assert (
        next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)["merge_readiness"]
        == "READY"
    )


def test_failing_required_workflow_withholds_ready(run_dir: Path) -> None:
    path = run_dir / "snapshots" / "pr-1.json"
    snap = json.loads(path.read_text())
    snap["workflow_runs"][0]["conclusion"] = "failure"
    path.write_text(json.dumps(snap))
    state, why = readiness(run_dir, 1)
    assert state == "UNKNOWN" and "required workflows" in why


def test_approvals_count_distinct_reviewers_latest_state() -> None:
    # Load without writing bytecode: the skill self-test rejects __pycache__ in the pack.
    spec = importlib.util.spec_from_file_location(
        "collect_snapshot", SCRIPTS / "collect_snapshot.py"
    )
    assert spec is not None and spec.loader is not None
    collect_snapshot = importlib.util.module_from_spec(spec)
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(collect_snapshot)
    finally:
        sys.dont_write_bytecode = previous

    def review(login: str, state: str, at: str, commit: str = "h") -> dict:
        return {
            "state": state,
            "user": {"login": login, "type": "User"},
            "commit_id": commit,
            "submitted_at": at,
        }

    reviews = [
        review("a", "APPROVED", "1"),
        review("a", "APPROVED", "2"),
        review("a", "COMMENTED", "5"),
        review("b", "APPROVED", "1"),
        review("b", "CHANGES_REQUESTED", "3"),
        review("c", "APPROVED", "1", commit="old"),
    ]
    approvals = collect_snapshot.effective_approvals(reviews, "h")
    assert [(a["login"], a["on_head"]) for a in approvals] == [("a", True), ("c", False)]


def edit_lane(run_dir: Path, pr_index: int, **changes: object) -> None:
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["prs"][pr_index].update(changes)
    path.write_text(json.dumps(lane))


def assembled(run_dir: Path) -> dict:
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 0, done.stdout
    return json.loads((run_dir / "audit.json").read_text())


def refused(run_dir: Path) -> str:
    done = run(SCRIPTS / "assemble_audit.py", "--run-dir", run_dir)
    assert done.returncode == 2, done.stdout
    return done.stdout


def test_missing_probe_withholds_ready_and_names_the_gap(run_dir: Path) -> None:
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    probes = lane["prs"][0]["probes"]
    probes["adversarial_input"] = {"status": "NOT_DONE", "evidence": "no time to probe"}
    edit_lane(run_dir, 0, probes=probes)
    audit = assembled(run_dir)
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)
    assert verdict["merge_readiness"] == "UNKNOWN"
    assert "U-PROBE-1-adversarial_input" in {u["unknown_id"] for u in audit["residual_unknowns"]}


def test_merged_tree_probe_required_for_stacked_pr(run_dir: Path) -> None:
    frozen_path = run_dir / "frozen-pr-set.json"
    frozen = json.loads(frozen_path.read_text())
    frozen["prs"][1]["stacked_on"] = 1
    frozen_path.write_text(json.dumps(frozen))
    assert "merged_tree probe cannot be NOT_APPLICABLE" in refused(run_dir)


def test_unmet_requirement_needs_a_completeness_finding(run_dir: Path) -> None:
    edit_lane(
        run_dir,
        0,
        requirements=[
            {"id": "R1", "text": "handle empty input", "status": "NOT_MET", "evidence": "x"}
        ],
    )
    assert "names no COMPLETENESS/SCOPE finding" in refused(run_dir)


def test_linked_issue_must_be_the_objective_source(run_dir: Path) -> None:
    path = run_dir / "snapshots" / "pr-1.json"
    snap = json.loads(path.read_text())
    snap["intent"]["linked_issues"] = [{"number": 7, "state": "open", "title": "t", "body": "b"}]
    path.write_text(json.dumps(snap))
    edit_lane(run_dir, 0, objective_source="PR_BODY")
    assert "judge completeness against them" in refused(run_dir)


def test_pr_body_objective_is_a_recorded_gap(run_dir: Path) -> None:
    edit_lane(run_dir, 0, objective_source="PR_BODY")
    audit = assembled(run_dir)
    assert "U-OBJECTIVE-1" in {u["unknown_id"] for u in audit["residual_unknowns"]}


def test_unverified_blocking_finding_is_a_gap(run_dir: Path) -> None:
    (run_dir / "lanes" / "verify-checker.json").unlink()
    audit = assembled(run_dir)
    assert next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")["merge_blocking"]
    assert "U-VERIFY-F-2-1" in {u["unknown_id"] for u in audit["residual_unknowns"]}


def test_not_reproduced_blocking_finding_stops_blocking(run_dir: Path) -> None:
    write_verification(run_dir, "NOT_REPRODUCED")
    audit = assembled(run_dir)
    finding = next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")
    assert not finding["merge_blocking"]
    assert "could not reproduce" in finding["merge_blocking_basis"]["rationale"]


def test_author_lane_cannot_verify_its_own_finding(run_dir: Path) -> None:
    (run_dir / "lanes" / "verify-checker.json").unlink()
    write_verification(run_dir, "REPRODUCED", verifier="all")
    assert "verified by its own author lane" in refused(run_dir)


def test_summary_counts_findings_only_the_audit_caught(run_dir: Path) -> None:
    audit = assembled(run_dir)
    assert "1 of 1 were caught only by this audit" in audit["executive_verdict"]["summary"]
    assert audit["findings"][0]["detection"]["ci"] == "MISSED"


def test_test_and_private_symbols_are_not_material(run_dir: Path) -> None:
    # The symbol index carries materiality, so a lane knows which symbols deserve reading.
    ledger = json.loads((run_dir / "ledgers" / "pr-1-ledger.json").read_text())
    materiality = {
        f"{s['path']}:{s['symbol_name']}": s["materiality"] for s in ledger["changed_symbols"]
    }
    assert materiality["tests/test_a.py:test_a"] == "NON_MATERIAL"
    assert materiality["src/a.py:a"] == "MATERIAL"
    machine = json.loads((run_dir / "machine-rows.json").read_text())
    rows = {f"{s['path']}:{s['symbol_name']}": s for s in machine["changed_symbol_ledger"]}
    assert rows["tests/test_a.py:test_a"]["materiality"] == "NON_MATERIAL"


def test_closing_keywords_find_linked_issues() -> None:
    spec = importlib.util.spec_from_file_location(
        "collect_snapshot", SCRIPTS / "collect_snapshot.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    refs = module.CLOSING_REF.findall("Closes #12, fixes: #7 and resolved #3; see #9")
    assert sorted(map(int, refs)) == [3, 7, 12]


def load_script(name: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def test_verification_bound_to_a_stale_head_is_refused(run_dir: Path) -> None:
    write_verification(run_dir, "NOT_REPRODUCED", head="e" * 40)
    assert "re-run the verifier" in refused(run_dir)


def test_renamed_path_counts_as_touched_for_overlaps() -> None:
    collect = load_script("collect_snapshot")
    renamed = {"files": [{"path": "b.py", "previous_path": "a.py"}]}
    assert collect.touched_paths(renamed) == {"a.py", "b.py"}


def test_bot_pr_in_an_overlap_keeps_its_own_lane_and_its_merged_tree() -> None:
    # One lane per PR: an overlapping bot PR is judged on its own (so each partner's lane may
    # cross-verify it) and still owes the merged tree with its partner; only stand-alone bot
    # PRs are pooled.
    run_audit = load_script("run_audit")
    frozen = {
        "prs": [
            {"pr": 1, "author": "dev", "stacked_on": None, "overlaps_with": [2]},
            {"pr": 2, "author": "dependabot[bot]", "stacked_on": None, "overlaps_with": [1]},
            {"pr": 3, "author": "dependabot[bot]", "stacked_on": None, "overlaps_with": []},
        ]
    }
    lanes = {
        lane["lane"]: (lane["prs"], lane["merged_with"]) for lane in run_audit.lane_plan(frozen)
    }
    assert lanes == {"pr-1": ([1], [2]), "pr-2": ([2], [1]), "deps": ([3], [])}


def test_prose_done_without_receipt_does_not_project_survived_or_converged(run_dir: Path) -> None:
    # The lane's "fed malformed payloads; rejected" DONE sentence is prose: without the
    # separate run-directory receipt nothing survives, nothing passes and nothing converges.
    (run_dir / "runs" / "verification" / "receipt.json").unlink()
    audit = assembled(run_dir)
    ledger = audit["falsification_ledger"]
    assert ledger and all(f["result"] != "SURVIVED" for f in ledger)
    receipt_unknown = next(u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT")
    assert receipt_unknown["blocks_readiness"] is True
    assert receipt_unknown["blocks_convergence"] is True
    assert audit["executive_verdict"]["convergence_status"] == "NOT_CONVERGED"
    measured = audit["audit_passes"][-1]["measurable_result"]
    assert measured.startswith("verification not executed")
    assert "verification executed" not in measured
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)
    assert verdict["merge_readiness"] == "UNKNOWN"
    probes = next(e for e in audit["shared_evidence_index"] if e["evidence_id"] == "E-PROBES-1")
    assert probes["validation_result"] == "NOT_EXECUTED"


def test_classic_protection_unknown_withholds_ready_and_is_named(run_dir: Path) -> None:
    set_rules(
        run_dir,
        1,
        classic_protection={
            "status": "UNKNOWN",
            "source": "repos/x/branches/main/protection",
            "required_status_checks": [],
        },
    )
    state, why = readiness(run_dir, 1)
    assert state == "UNKNOWN" and "classic branch protection" in why
    audit = json.loads((run_dir / "audit.json").read_text())
    fact = next(
        e["fact_proven"]
        for e in audit["shared_evidence_index"]
        if e["evidence_id"] == "E-MERGE-RULES-1"
    )
    assert "classic protection UNKNOWN" in fact


def test_classic_protection_absent_keeps_ready(run_dir: Path) -> None:
    # The fixture's classic protection is ABSENT (the exact 404 body); PR 1 stays READY.
    audit = assembled(run_dir)
    fact = next(
        e["fact_proven"]
        for e in audit["shared_evidence_index"]
        if e["evidence_id"] == "E-MERGE-RULES-1"
    )
    assert "classic protection ABSENT" in fact
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)
    assert verdict["merge_readiness"] == "READY"


def test_review_threads_selects_graphql_when_not_rest_only() -> None:
    collect = load_script("collect_snapshot")
    seen: list[str] = []

    def fake_graphql(repo: str, n: int) -> list[dict]:
        seen.append(f"graphql:{repo}:{n}")
        return []

    def fake_rest(repo: str, n: int) -> list[dict]:
        seen.append("rest")
        raise AssertionError("REST must not run when GraphQL is selected")

    threads = collect.review_threads(
        "o/r", 5, rest=fake_rest, graphql=fake_graphql, selector=lambda: False
    )
    assert threads == [] and seen == ["graphql:o/r:5"]


def test_review_threads_selects_rest_when_rest_only() -> None:
    collect = load_script("collect_snapshot")
    seen: list[str] = []

    def fake_graphql(repo: str, n: int) -> list[dict]:
        seen.append("graphql")
        raise AssertionError("GraphQL must not run on a REST-only surface")

    def fake_rest(repo: str, n: int) -> list[dict]:
        seen.append(f"rest:{repo}:{n}")
        return []

    threads = collect.review_threads(
        "o/r", 5, rest=fake_rest, graphql=fake_graphql, selector=lambda: True
    )
    assert threads == [] and seen == ["rest:o/r:5"]


def test_review_threads_tries_the_other_transport_once_then_refuses() -> None:
    collect = load_script("collect_snapshot")
    seen: list[str] = []

    def fail_graphql(repo: str, n: int) -> list[dict]:
        seen.append("graphql")
        raise collect.ThreadsUnavailable("graphql down")

    def fail_rest(repo: str, n: int) -> list[dict]:
        seen.append("rest")
        raise subprocess.CalledProcessError(1, ["gh"], stderr="rest down")

    with pytest.raises(collect.ThreadsUnavailable):
        collect.review_threads(
            "o/r", 5, rest=fail_rest, graphql=fail_graphql, selector=lambda: False
        )
    assert seen == ["graphql", "rest"]
    seen.clear()
    with pytest.raises(collect.ThreadsUnavailable):
        collect.review_threads(
            "o/r", 5, rest=fail_rest, graphql=fail_graphql, selector=lambda: True
        )
    assert seen == ["rest", "graphql"]


def test_classic_protection_absent_only_for_the_exact_404_body() -> None:
    collect = load_script("collect_snapshot")
    source = "repos/o/r/branches/main/protection"
    absent = collect._classic_protection_result(
        1, "", "gh: Branch not protected (HTTP 404)", source
    )
    assert absent["status"] == "ABSENT"
    for stderr in (
        "gh: Not Found (HTTP 404)",
        "gh: could not resolve host (HTTP 0)",
        "gh: Resource not accessible by integration (HTTP 403)",
        "gh: Branch not protected (HTTP 403)",
    ):
        result = collect._classic_protection_result(1, "", stderr, source)
        assert result["status"] == "UNKNOWN", stderr
    malformed = collect._classic_protection_result(0, "not json", "", source)
    assert malformed["status"] == "UNKNOWN"


def test_classic_protection_200_merges_required_checks() -> None:
    collect = load_script("collect_snapshot")
    source = "repos/o/r/branches/main/protection"
    result = collect._classic_protection_result(
        0,
        json.dumps(
            {
                "required_status_checks": {
                    "strict": True,
                    "contexts": ["ci"],
                    "checks": [{"context": "ci", "app_id": 1}, {"context": "org-ci", "app_id": 2}],
                }
            }
        ),
        "",
        source,
    )
    assert result["status"] == "PRESENT"
    assert result["required_status_checks"] == ["ci", "org-ci"]


def _receipt(run_dir: Path) -> dict:
    return json.loads((run_dir / "runs" / "verification" / "receipt.json").read_text())


def _write_receipt(run_dir: Path, doc: dict) -> None:
    (run_dir / "runs" / "verification" / "receipt.json").write_text(json.dumps(doc))


def _assert_receipt_withholds_ready(audit: dict) -> None:
    verdict = next(v for v in audit["per_pr_verdicts"] if v["pr_number"] == 1)
    assert verdict["merge_readiness"] not in {"READY", "READY_WITH_NON_BLOCKING_NOTES"}
    unknown = next(u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT")
    assert unknown["blocks_readiness"] is True
    assert unknown["blocks_convergence"] is True
    assert audit["executive_verdict"]["convergence_status"] == "NOT_CONVERGED"
    measured = audit["audit_passes"][-1]["measurable_result"]
    assert measured.startswith("verification not executed")
    assert "verification executed" not in measured
    probes = next(e for e in audit["shared_evidence_index"] if e["evidence_id"] == "E-PROBES-1")
    assert probes["validation_result"] == "NOT_EXECUTED"
    vals = [e for e in audit["shared_evidence_index"] if e["evidence_id"].startswith("E-VAL-")]
    assert vals and all(e["validation_result"] != "PASS" for e in vals)
    assert all(row["result"] != "SURVIVED" for row in audit["falsification_ledger"])


def test_receipt_in_the_wrong_run_folder_is_not_verification(run_dir: Path) -> None:
    source = run_dir / "runs" / "verification" / "receipt.json"
    other = run_dir / "runs" / "discovery"
    other.mkdir()
    source.rename(other / "receipt.json")
    _assert_receipt_withholds_ready(assembled(run_dir))


def _mutated(doc: dict, change: str) -> dict:
    doc = json.loads(json.dumps(doc))
    if change == "v1 schema":
        doc["schema"] = "l9.pr-audit.verification-run-receipt/v1"
    elif change == "hand-written producer":
        doc["produced_by"] = "lane"
    elif change == "unbound head":
        doc["head_by_pr"]["1"] = "f" * 40
    elif change == "census differs":
        doc["census"]["1"] = "DIFFERS"
    elif change == "census stale":
        doc["census"]["1"] = "STALE"
    elif change == "census missing a PR":
        del doc["census"]["1"]
    elif change == "missing verdict":
        doc["missing_verdicts"] = ["F-2-1"]
    elif change == "stale verdict":
        doc["stale"] = [{"finding_id": "F-2-1", "reason": "observed another head"}]
    return doc


@pytest.mark.parametrize(
    "change",
    [
        "v1 schema",
        "hand-written producer",
        "unbound head",
        "census missing a PR",
    ],
)
def test_fake_or_unbound_receipt_attests_no_pr(run_dir: Path, change: str) -> None:
    _write_receipt(run_dir, _mutated(_receipt(run_dir), change))
    _assert_receipt_withholds_ready(assembled(run_dir))


@pytest.mark.parametrize(
    ("change", "concerned"),
    [
        ("census differs", 1),
        ("census stale", 1),
        ("missing verdict", 2),  # F-2-1 is a finding of PR 2
        ("stale verdict", 2),
    ],
)
def test_a_receipt_gap_withholds_exactly_the_pr_it_concerns(
    run_dir: Path, change: str, concerned: int
) -> None:
    """One PR's gap used to void every PR of the run (IB-Odoo_19 audit, 2026-12-22: 0 of 14)."""
    _write_receipt(run_dir, _mutated(_receipt(run_dir), change))
    audit = assembled(run_dir)
    unknown = next(u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT")
    assert unknown["affected_prs"] == [concerned]
    assert unknown["blocks_readiness"] and unknown["blocks_convergence"]
    assert audit["executive_verdict"]["convergence_status"] == "NOT_CONVERGED"
    assert audit["audit_passes"][-1]["measurable_result"].startswith("verification not executed")
    ev = {e["evidence_id"]: e for e in audit["shared_evidence_index"]}
    other = 3 - concerned
    for n, attested in ((concerned, False), (other, True)):
        assert ev[f"E-PROBES-{n}"]["validation_result"] == ("PASS" if attested else "NOT_EXECUTED")
        vals = [e for i, e in ev.items() if i.startswith(f"E-VAL-{n}-")]
        assert vals and all((e["validation_result"] == "PASS") is attested for e in vals)
    ready = {v["pr_number"]: v["merge_readiness"] for v in audit["per_pr_verdicts"]}
    assert ready[1] == ("UNKNOWN" if concerned == 1 else "READY")
    assert ready[2] == "NOT_READY"  # its merge-blocking finding stands either way


def test_a_v1_receipt_is_refused_with_a_repair_hint(run_dir: Path) -> None:
    _write_receipt(run_dir, _mutated(_receipt(run_dir), "v1 schema"))
    audit = assembled(run_dir)
    unknown = next(u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT")
    assert "re-run run_audit.py verify" in unknown["description"]


def test_receipt_gap_names_the_missing_verdict_and_drifted_census(run_dir: Path) -> None:
    doc = _mutated(_mutated(_receipt(run_dir), "missing verdict"), "census differs")
    _write_receipt(run_dir, doc)
    audit = assembled(run_dir)
    unknown = next(u for u in audit["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT")
    assert "F-2-1" in unknown["description"]
    assert "#1 DIFFERS" in unknown["description"]


def test_graphql_database_id_retrieves_the_rest_body(monkeypatch: pytest.MonkeyPatch) -> None:
    collect = load_script("collect_snapshot")
    body = "GraphQL id is not a REST comment id"
    payload = {
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [
                            {
                                "isResolved": False,
                                "isOutdated": False,
                                "path": "skills/l9-pr-audit/scripts/collect_snapshot.py",
                                "line": 119,
                                "comments": {
                                    "nodes": [
                                        {
                                            "id": "PRRC_kwDOABCDEF123",
                                            "databaseId": 4632860357,
                                            "body": body,
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                }
            }
        }
    }

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(collect.subprocess, "run", fake_run)

    def rest(repo: str, n: int) -> list[dict]:
        raise AssertionError(f"successful GraphQL must not fall back ({repo}#{n})")

    threads = collect.review_threads("o/r", 1052, rest=rest, selector=lambda: False)
    assert threads[0]["comment_ids"] == ["4632860357"]
    assert threads[0]["comment_bodies"] == [body]
    seen: list[str] = []

    def fake_gh(path: str) -> dict:
        seen.append(path)
        return {"body": body}

    monkeypatch.setattr(collect, "gh", fake_gh)
    assert collect.comment_body("o/r", threads[0]["comment_ids"][0]) == body
    assert seen == ["repos/o/r/pulls/comments/4632860357"]


def test_malformed_graphql_200_falls_back_once_and_does_not_succeed_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collect = load_script("collect_snapshot")
    envelope = json.dumps({"errors": [{"message": "denied"}], "data": {"repository": None}})

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 0, stdout=envelope, stderr="")

    monkeypatch.setattr(collect.subprocess, "run", fake_run)
    seen: list[tuple[str, int]] = []

    def rest(repo: str, n: int) -> list[dict]:
        seen.append((repo, n))
        return [{"resolved": False, "comment_ids": ["7"]}]

    threads = collect.review_threads("o/r", 5, rest=rest, selector=lambda: False)
    assert seen == [("o/r", 5)]
    assert threads == [{"resolved": False, "comment_ids": ["7"]}]

    def rest_down(repo: str, n: int) -> list[dict]:
        seen.append((repo, n))
        raise collect.ThreadsUnavailable("rest down")

    seen.clear()
    with pytest.raises(collect.ThreadsUnavailable):
        collect.review_threads("o/r", 5, rest=rest_down, selector=lambda: False)
    assert seen == [("o/r", 5)]


def test_genuine_empty_graphql_thread_list_does_not_fall_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collect = load_script("collect_snapshot")
    payload = {
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [],
                    }
                }
            }
        }
    }

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(collect.subprocess, "run", fake_run)

    def rest(repo: str, n: int) -> list[dict]:
        raise AssertionError(f"empty success must not fall back ({repo}#{n})")

    assert collect.review_threads("o/r", 5, rest=rest, selector=lambda: False) == []


# ---- evidence projection follows each record's declared property, not its position


def edit_finding(run_dir: Path, **changes: object) -> None:
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["findings"][0].update(changes)
    path.write_text(json.dumps(lane))


def finalize(run_dir: Path) -> subprocess.CompletedProcess[str]:
    return run(SCRIPTS / "run_audit.py", "finalize", "--run-dir", run_dir)


def test_origin_and_surface_proof_in_a_later_record_assembles(run_dir: Path) -> None:
    edit_finding(
        run_dir,
        evidence=[
            evidence(
                f"src/b.py:1@{HEAD[2]}",
                "callers pass no argument",
                proves=["behavior_mismatch", "merge_blocking_basis"],
            ),
            evidence(
                f"src/b.py:1@{HEAD[2]}",
                "the PR adds the parameter",
                proves=["finding_origin", "implementation_surface"],
            ),
        ],
    )
    done = finalize(run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    finding = next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")
    assert finding["origin_evidence_ids"] == ["E-F-2-1-2"]
    assert "E-F-2-1-1" in finding["merge_blocking_basis"]["evidence_ids"]
    surface = next(s for s in audit["remediation_surface_index"] if s["finding_id"] == "F-2-1")
    assert surface["surface_evidence"][0]["evidence_ids"] == ["E-F-2-1-2"]


def test_origin_never_proved_by_the_lane_is_still_refused(run_dir: Path) -> None:
    # The verifier's REPRODUCED record proves the defect is on the head, not its origin.
    edit_finding(
        run_dir,
        evidence=[
            evidence(
                f"src/b.py:1@{HEAD[2]}",
                "signature changed",
                proves=["behavior_mismatch", "merge_blocking_basis", "implementation_surface"],
            )
        ],
    )
    done = finalize(run_dir)
    assert done.returncode != 0
    assert "lacks finding_origin discriminating evidence" in done.stdout + done.stderr


def test_surface_evidence_prefers_the_record_about_that_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))  # assemble_audit imports build_audit_bundle
    assemble = load_script("assemble_audit")
    records = [
        {"eid": "E-1", "proves": {"implementation_surface"}, "path": "src/a.py"},
        {"eid": "E-2", "proves": {"implementation_surface"}, "path": "src/b.py"},
        {"eid": "E-3", "proves": {"behavior_mismatch"}, "path": "src/c.py"},
    ]
    assert assemble.pick(records, "implementation_surface", path="src/b.py") == ["E-2"]
    # No record about the path: nothing certifies it (PRAUDIT-SURF); records about other
    # paths are never a fallback.
    assert assemble.pick(records, "implementation_surface", path="src/c.py") == []
    assert assemble.pick(records, "finding_origin") == []


def _surface_record(path: str, fact: str) -> dict:
    return {**evidence(f"{path}:1@{HEAD[2]}", fact), "path": path}


def test_surface_without_a_record_about_its_path_is_refused(run_dir: Path) -> None:
    # PRAUDIT-SURF (AUD2 at dfe5daf5): src/a.py was certified by a record about src/b.py.
    edit_finding(
        run_dir,
        implementation_surfaces=["src/a.py", "src/b.py"],
        evidence=[_surface_record("src/b.py", "signature changed")],
    )
    msg = refused(run_dir)
    assert "['src/a.py']" in msg and "proving implementation_surface" in msg


def test_each_surface_is_certified_only_by_its_own_record(run_dir: Path) -> None:
    edit_finding(
        run_dir,
        implementation_surfaces=["src/a.py", "src/b.py"],
        evidence=[
            _surface_record("src/b.py", "signature changed"),
            _surface_record("src/a.py", "caller of b() still passes no argument"),
        ],
    )
    audit = assembled(run_dir)
    surface = next(s for s in audit["remediation_surface_index"] if s["finding_id"] == "F-2-1")
    cited = {r["path"]: r["evidence_ids"] for r in surface["surface_evidence"]}
    assert cited == {"src/a.py": ["E-F-2-1-2"], "src/b.py": ["E-F-2-1-1"]}


def test_blocking_pre_existing_finding_needs_relevance_evidence(run_dir: Path) -> None:
    edit_finding(run_dir, origin="PRE_EXISTING")
    assert "does not contain items matching" in refused(run_dir)
    edit_finding(
        run_dir,
        evidence=[
            evidence(f"src/b.py:1@{HEAD[2]}", "signature changed"),
            evidence(
                f"LAW.md:3@{HEAD[2]}",
                "the PR claims to close this defect",
                proves=["pre_existing_blocking_relevance"],
            ),
        ],
    )
    done = finalize(run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    finding = next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")
    assert finding["merge_blocking"] is True
    assert "E-F-2-1-2" in finding["merge_blocking_basis"]["evidence_ids"]


# ---- open PRs outside the audit set are bound, never silently dropped or refused


def test_collector_binds_unselected_open_prs_and_their_stack_edges() -> None:
    collect = load_script("collect_snapshot")

    def pr(n: int, head: str, base: str) -> dict:
        return {"number": n, "head": {"ref": head, "sha": f"{n:040x}"}, "base": {"ref": base}}

    open_prs = {
        411: pr(411, "seeder", "main"),
        420: pr(420, "seeder-fix", "seeder"),
        424: pr(424, "dependabot", "seeder-fix"),
        423: pr(423, "release", "main"),
    }
    external, on, under = collect.external_bindings(open_prs, [420, 423])
    assert [e["pr"] for e in external] == [411, 424]
    assert external[0]["head_sha"] == f"{411:040x}"
    assert on == {420: 411}
    assert under == {420: [424], 423: []}


def bind_external(run_dir: Path, pr_index: int = 1, **edges: object) -> None:
    frozen_path = run_dir / "frozen-pr-set.json"
    frozen = json.loads(frozen_path.read_text())
    frozen["prs"][pr_index].update(edges)
    frozen["external_prs"] = [
        {"pr": 7, "head_sha": "d" * 40, "head_ref": "parent", "base_ref": "main"}
    ]
    frozen_path.write_text(json.dumps(frozen))


def test_merged_tree_probe_required_for_pr_stacked_on_an_external_pr(run_dir: Path) -> None:
    bind_external(run_dir, stacked_on_external=7, stacked_under_external=[])
    assert "merged_tree probe cannot be NOT_APPLICABLE" in refused(run_dir)
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    probes = lane["prs"][1]["probes"]
    probes["merged_tree"] = {"status": "DONE", "evidence": "merge-tree with #7 clean"}
    edit_lane(run_dir, 1, probes=probes)
    done = finalize(run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    rel = next(
        r
        for r in audit["cross_pr_evidence_pack"]["relationships"]
        if r["relationship_id"] == "XPR-STACK-2-ON-7"
    )
    assert rel["prs"] == [2]
    assert rel["external_prs"] == [{"pr_number": 7, "head_sha": "d" * 40}]


def test_record_naming_an_external_pr_binds_it_to_the_frozen_head(run_dir: Path) -> None:
    bind_external(run_dir)
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    lane["findings"][0]["external_prs"] = [7]
    lane["cross_pr"] = [
        {
            "prs": [2],
            "external_prs": [7],
            "relationship": "ORDERED_DEPENDENCY",
            "evidence": "#2 calls code #7 adds",
            "consequence": "#7 merges first",
        }
    ]
    lane["unknowns"] = [
        {"what": "#7 CI", "prs": [2], "external_prs": [7], "blocks": "x", "evidence_needed": "y"}
    ]
    path.write_text(json.dumps(lane))
    done = finalize(run_dir)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    audit = json.loads((run_dir / "audit.json").read_text())
    finding = next(f for f in audit["findings"] if f["finding_id"] == "F-2-1")
    assert finding["external_prs"] == [{"pr_number": 7, "head_sha": "d" * 40}]

    # The builder refuses an external PR bound to any head but the frozen one.
    bab = load_script("build_audit_bundle")
    finding["external_prs"][0]["head_sha"] = "e" * 40
    assert any("other than the frozen one" in e for e in bab.validate_audit(audit))


def test_external_pr_must_be_bound_and_never_audited(run_dir: Path) -> None:
    edit_finding(run_dir, prs=[2, 7])
    assert "not in the frozen set" in refused(run_dir)
    edit_finding(run_dir, prs=[2], external_prs=[7])
    assert "not bound in frozen-pr-set.json external_prs" in refused(run_dir)
    bind_external(run_dir)
    edit_finding(run_dir, prs=[2, 7])
    assert "name an open PR outside the audit set in external_prs" in refused(run_dir)
    edit_finding(run_dir, prs=[2], external_prs=[1])
    assert "are audited PRs" in refused(run_dir)
