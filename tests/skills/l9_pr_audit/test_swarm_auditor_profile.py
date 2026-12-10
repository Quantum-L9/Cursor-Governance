"""l9-pr-audit swarm-auditor profile: one PR head, one process, one auditor.

The deep-audit profile (semantic lanes + independent verifier) is covered by
test_audit_pipeline.py and is unchanged. These tests pin what the single-auditor
profile adds (SPEC docs/campaigns/12-08-26/conformance-auditor/A5-pr-audit-swarm-profile.md):

* it runs census + deterministic closure + applicable probes in one process, writes nothing
  outside its output directory and runs no git or GitHub command;
* its output is labelled single-auditor, and the validator rejects a bundle that claims
  independent-verifier evidence;
* merged-tree claims come only from the CTO combined proof, else UNKNOWN.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills/l9-pr-audit/scripts"
BASE = "a" * 40
HEAD = "b" * 40
OTHER_HEAD = "c" * 40
REPO_NAME = "Quantum-L9/example"

BASE_SRC = "def is_adult(age):\n    return age > 18\n"
HEAD_SRC = "def is_adult(age):\n    return age >= 18\n"
TEST_SRC = "from src.calc import is_adult\n\n\ndef test_adult():\n    assert is_adult(18)\n"


def _module():
    spec = importlib.util.spec_from_file_location(
        "swarm_audit_under_test", SCRIPTS / "swarm_audit.py"
    )
    module = importlib.util.module_from_spec(spec)
    # Load without writing bytecode: the skill self-test rejects __pycache__ in the pack.
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


swarm = _module()


def _patch(base: str | None, head: str) -> str:
    old = base.splitlines() if base is not None else []
    new = head.splitlines()
    header = f"@@ -{1 if old else 0},{len(old)} +1,{len(new)} @@\n"
    return header + "".join(f"-{x}\n" for x in old) + "".join(f"+{x}\n" for x in new)


def _file(path: str, base: str | None, head: str) -> dict:
    return {
        "path": path,
        "previous_path": None,
        "status": "added" if base is None else "modified",
        "additions": head.count("\n"),
        "deletions": 0 if base is None else base.count("\n"),
        "patch": _patch(base, head),
        "base_content": base,
        "head_content": head,
    }


def _snapshot(files: list[dict], ci_failures: list[dict] | None = None) -> dict:
    return {
        "repository": REPO_NAME,
        "pr_number": 7,
        "base_sha": BASE,
        "head_sha": HEAD,
        "intent": {"source_kind": "PR_BODY", "original_pr_prompt_available": False},
        "files": files,
        "ci_failures": ci_failures or [],
        "review_threads": [],
    }


def _write_tree(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


def _digest_tree(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _git(cwd: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True, env=env
    ).stdout


@pytest.fixture()
def workspace(tmp_path: Path) -> dict[str, Path]:
    base = _write_tree(tmp_path / "base", {"src/__init__.py": "", "src/calc.py": BASE_SRC})
    head = _write_tree(
        tmp_path / "head",
        {"src/__init__.py": "", "src/calc.py": HEAD_SRC, "tests/test_calc.py": TEST_SRC},
    )
    _git(head, "init", "-q")
    _git(head, "add", "-A")
    _git(head, "commit", "-q", "-m", "head")
    snap = _snapshot(
        [_file("src/calc.py", BASE_SRC, HEAD_SRC), _file("tests/test_calc.py", None, TEST_SRC)]
    )
    snap_path = tmp_path / "inputs" / "pr-7.json"
    snap_path.parent.mkdir()
    snap_path.write_text(json.dumps(snap))
    return {"root": tmp_path, "base": base, "head": head, "snapshot": snap_path}


def _test_command() -> str:
    return f"{sys.executable} -m pytest -q -p no:cacheprovider tests/test_calc.py"


def _run_cli(*args: object, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "swarm_audit.py"), *map(str, args)],
        capture_output=True,
        text=True,
        env=env or {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def _receipt(
    heads: dict[str, str], *, verdict: str = "pass", purpose: str = "campaign_close"
) -> dict:
    return {
        "schema": "l9.cto-integration-receipt/v1",
        "campaign": "conformance-auditor-2026-12-08",
        "repo": REPO_NAME,
        "base_ref": "main",
        "base_sha": BASE,
        "candidate": "cand-1",
        "heads": heads,
        "tree_sha": "d" * 40,
        "resolutions": [],
        "results": {
            "static": {"ok": True, "detail": "ok"},
            "suite": {"ok": verdict == "pass", "passed": 3, "failed": 0, "skipped": 0},
            "runtime": None,
        },
        "verdict": verdict,
        "created_at": "2026-12-08T00:00:00Z",
        "purpose": purpose,
    }


def _frozen(overlap: bool) -> dict:
    return {
        "repository": REPO_NAME,
        "prs": [
            {
                "pr": 7,
                "head_sha": HEAD,
                "stacked_on": None,
                "overlaps_with": [8] if overlap else [],
            },
            {
                "pr": 8,
                "head_sha": OTHER_HEAD,
                "stacked_on": None,
                "overlaps_with": [7] if overlap else [],
            },
        ],
    }


# ------------------------------------------------- single process, read-only


def test_run_is_read_only_and_runs_no_git_or_github(workspace: dict[str, Path]) -> None:
    root = workspace["root"]
    shim = root / "shim"
    shim.mkdir()
    log = root / "forbidden-calls.log"
    for tool in ("git", "gh"):
        script = shim / tool
        script.write_text(f'#!/bin/sh\necho {tool} "$@" >> {log}\nexit 97\n')
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
    sandbox_tmp = root / "sandbox-tmp"
    sandbox_tmp.mkdir()
    out = root / "out"

    trees_before = {k: _digest_tree(workspace[k]) for k in ("base", "head")}
    snapshot_before = workspace["snapshot"].read_bytes()
    git_before = (
        _git(workspace["head"], "for-each-ref"),
        _git(workspace["head"], "status", "--porcelain"),
        _git(workspace["head"], "rev-parse", "HEAD"),
    )
    outside_before = sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if out not in p.parents
    )

    env = {
        **os.environ,
        "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}",
        "TMPDIR": str(sandbox_tmp),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    done = _run_cli(
        "run",
        "--snapshot",
        workspace["snapshot"],
        "--out",
        out,
        "--base-tree",
        workspace["base"],
        "--head-tree",
        workspace["head"],
        "--test-command",
        _test_command(),
        "--max-mutations",
        2,
        env=env,
    )
    assert done.returncode == 0, done.stdout + done.stderr

    assert not log.exists(), log.read_text()
    assert list(sandbox_tmp.iterdir()) == []
    assert {k: _digest_tree(workspace[k]) for k in ("base", "head")} == trees_before
    assert workspace["snapshot"].read_bytes() == snapshot_before
    assert (
        _git(workspace["head"], "for-each-ref"),
        _git(workspace["head"], "status", "--porcelain"),
        _git(workspace["head"], "rev-parse", "HEAD"),
    ) == git_before
    outside_after = sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if out not in p.parents and p != out and p != log
    )
    assert outside_after == outside_before
    assert not (out / "scratch").exists()

    doc = json.loads((out / "swarm-audit.json").read_text())
    assert doc["topology"] == "single-auditor"
    assert doc["profile"] == "swarm-auditor"
    assert doc["independent_verification"] == "NOT_PERFORMED"
    assert doc["semantic_lanes"] == 0
    assert doc["census"]["changed_files"] == 2
    assert doc["census"]["closure_seeds_by_kind"].get("MUTATION_EXECUTION", 0) >= 1
    base_probe = doc["probes"]["base_discrimination"]
    assert base_probe["status"] == "DONE"
    assert base_probe["outcome"] == "FAILS_ON_BASE"
    assert doc["probes"]["merged_tree"]["status"] == "UNKNOWN"
    assert doc["probes"]["ci_causality"]["status"] == "NOT_APPLICABLE"
    assert doc["probes"]["adversarial_input"]["status"] == "NOT_DONE"
    assert doc["mutation_probes"], "mutation probes were executed"
    assert {m["result"] for m in doc["mutation_probes"]} <= {"KILLED", "SURVIVED"}
    assert any(m["result"] == "KILLED" for m in doc["mutation_probes"])
    assert swarm.verify(out) == []


def test_base_discrimination_reports_tests_that_pass_on_base(workspace: dict[str, Path]) -> None:
    weak = "from src.calc import is_adult\n\n\ndef test_adult():\n    assert callable(is_adult)\n"
    snap = _snapshot(
        [_file("src/calc.py", BASE_SRC, HEAD_SRC), _file("tests/test_calc.py", None, weak)]
    )
    workspace["snapshot"].write_text(json.dumps(snap))
    out = workspace["root"] / "out"
    done = _run_cli(
        "run",
        "--snapshot",
        workspace["snapshot"],
        "--out",
        out,
        "--base-tree",
        workspace["base"],
        "--test-command",
        _test_command(),
    )
    assert done.returncode == 0, done.stderr
    probe = json.loads((out / "swarm-audit.json").read_text())["probes"]["base_discrimination"]
    assert (probe["status"], probe["outcome"]) == ("DONE", "PASSES_ON_BASE")


def test_base_tree_that_is_not_the_snapshot_base_is_unknown(workspace: dict[str, Path]) -> None:
    (workspace["base"] / "src/calc.py").write_text(HEAD_SRC)
    out = workspace["root"] / "out"
    done = _run_cli(
        "run",
        "--snapshot",
        workspace["snapshot"],
        "--out",
        out,
        "--base-tree",
        workspace["base"],
        "--test-command",
        _test_command(),
    )
    assert done.returncode == 0, done.stderr
    probe = json.loads((out / "swarm-audit.json").read_text())["probes"]["base_discrimination"]
    assert probe["status"] == "UNKNOWN"
    assert "does not match the snapshot base" in probe["reason"]


def test_docs_only_pr_disposes_probes_not_applicable(tmp_path: Path) -> None:
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("docs/guide.md", "old\n", "new\n")])))
    out = tmp_path / "out"
    assert _run_cli("run", "--snapshot", snap, "--out", out).returncode == 0
    probes = json.loads((out / "swarm-audit.json").read_text())["probes"]
    for name in (
        "adversarial_input",
        "base_discrimination",
        "ingress_reachability",
        "ci_causality",
    ):
        assert probes[name]["status"] == "NOT_APPLICABLE", name


def test_failing_check_leaves_ci_causality_to_the_auditor(tmp_path: Path) -> None:
    snap = tmp_path / "pr.json"
    snap.write_text(
        json.dumps(
            _snapshot(
                [_file("src/calc.py", BASE_SRC, HEAD_SRC)],
                ci_failures=[{"name": "ci", "required": True, "conclusion": "failure"}],
            )
        )
    )
    out = tmp_path / "out"
    assert _run_cli("run", "--snapshot", snap, "--out", out).returncode == 0
    doc = json.loads((out / "swarm-audit.json").read_text())
    assert doc["probes"]["ci_causality"]["status"] == "NOT_DONE"
    assert doc["probes"]["ci_causality"]["owner"] == "auditor"
    assert "ci_causality" in doc["auditor_judgment_required"]


def test_out_must_be_empty(tmp_path: Path) -> None:
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("docs/a.md", "a\n", "b\n")])))
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("x")
    done = _run_cli("run", "--snapshot", snap, "--out", out)
    assert done.returncode == 2
    assert "not empty" in done.stderr


# ------------------------------------------------- merged tree (Conflict C)


def _merged_run(tmp_path: Path, receipt: dict | None, overlap: bool = True) -> dict:
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("src/calc.py", BASE_SRC, HEAD_SRC)])))
    frozen = tmp_path / "frozen.json"
    frozen.write_text(json.dumps(_frozen(overlap)))
    args: list[object] = [
        "run",
        "--snapshot",
        snap,
        "--out",
        tmp_path / "out",
        "--frozen-set",
        frozen,
    ]
    if receipt is not None:
        proof = tmp_path / "receipt.json"
        proof.write_text(json.dumps(receipt))
        args += ["--combined-proof", proof]
    done = _run_cli(*args)
    assert done.returncode == 0, done.stderr
    return json.loads((tmp_path / "out" / "swarm-audit.json").read_text())["probes"]["merged_tree"]


def test_merged_tree_without_frozen_set_is_unknown(tmp_path: Path) -> None:
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("src/calc.py", BASE_SRC, HEAD_SRC)])))
    assert _run_cli("run", "--snapshot", snap, "--out", tmp_path / "out").returncode == 0
    probe = json.loads((tmp_path / "out" / "swarm-audit.json").read_text())["probes"]["merged_tree"]
    assert probe["status"] == "UNKNOWN"


def test_merged_tree_without_edges_is_not_applicable(tmp_path: Path) -> None:
    assert _merged_run(tmp_path, None, overlap=False)["status"] == "NOT_APPLICABLE"


def test_merged_tree_without_cto_proof_is_unknown(tmp_path: Path) -> None:
    probe = _merged_run(tmp_path, None)
    assert probe["status"] == "UNKNOWN"
    assert "CTO combined-proof evidence is absent" in probe["reason"]
    assert probe["required_heads"] == {"7": HEAD, "8": OTHER_HEAD}


def test_merged_tree_consumes_matching_cto_proof(tmp_path: Path) -> None:
    probe = _merged_run(tmp_path, _receipt({"7": HEAD, "8": OTHER_HEAD, "9": "e" * 40}))
    assert (probe["status"], probe["outcome"]) == ("DONE", "PASS")
    assert probe["evidence"]["source"] == "cto-combined-proof"
    assert swarm.verify(tmp_path / "out") == []


def test_merged_tree_records_a_failing_cto_proof(tmp_path: Path) -> None:
    probe = _merged_run(tmp_path, _receipt({"7": HEAD, "8": OTHER_HEAD}, verdict="fail"))
    assert (probe["status"], probe["outcome"]) == ("DONE", "FAIL")


@pytest.mark.parametrize(
    ("receipt", "why"),
    [
        (_receipt({"7": HEAD, "8": "f" * 40}), "!= frozen head"),
        (_receipt({"7": HEAD}), "PR 8 is not in the combined proof"),
        (_receipt({"7": HEAD, "8": OTHER_HEAD}, purpose="diagnosis"), "diagnosis receipt"),
        ({"schema": "l9.cto-integration-receipt/v1"}, "fails its schema"),
    ],
)
def test_merged_tree_rejects_unbound_cto_proof(tmp_path: Path, receipt: dict, why: str) -> None:
    probe = _merged_run(tmp_path, receipt)
    assert probe["status"] == "UNKNOWN"
    assert why in probe["reason"]


# ------------------------------------------------- no independent-verifier claims (Conflict A)


@pytest.fixture()
def bundle(tmp_path: Path) -> Path:
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("src/calc.py", BASE_SRC, HEAD_SRC)])))
    out = tmp_path / "out"
    done = _run_cli("run", "--snapshot", snap, "--out", out)
    assert done.returncode == 0, done.stderr
    assert swarm.verify(out) == []
    return out


def _edit(bundle: Path, mutate) -> None:
    path = bundle / "swarm-audit.json"
    doc = json.loads(path.read_text())
    mutate(doc)
    path.write_text(json.dumps(doc))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("topology", "multi-lane-independent-verifier"),
        ("independent_verification", "PERFORMED"),
        ("semantic_lanes", 2),
        ("profile", "deep-audit"),
    ],
)
def test_verify_rejects_a_claimed_deep_topology(bundle: Path, field: str, value: object) -> None:
    _edit(bundle, lambda d: d.__setitem__(field, value))
    errors = swarm.verify(bundle)
    assert any(field in e for e in errors), errors


def test_verify_rejects_independent_verifier_provenance_in_probe_evidence(bundle: Path) -> None:
    def claim(doc: dict) -> None:
        doc["probes"]["adversarial_input"] = {
            "status": "DONE",
            "reason": "reproduced",
            "outcome": "PASS",
            "evidence": {"provenance": "independent-verifier"},
        }

    _edit(bundle, claim)
    errors = swarm.verify(bundle)
    assert any("independent-verifier" in e for e in errors), errors


def test_verify_rejects_a_verifier_lane_document(bundle: Path) -> None:
    (bundle / "lanes").mkdir()
    (bundle / "lanes" / "verify-checker.json").write_text(
        json.dumps({"verifier_lane": "checker", "verifications": []})
    )
    errors = swarm.verify(bundle)
    assert any("lanes is present" in e for e in errors), errors
    assert any("verifier_lane" in e for e in errors), errors


def test_verify_rejects_a_verification_run_receipt(bundle: Path) -> None:
    receipt = bundle / "runs" / "verification" / "receipt.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text(
        json.dumps({"commands": [{"command": "pytest", "provenance": "independent-verifier"}]})
    )
    errors = swarm.verify(bundle)
    assert any("runs/verification is present" in e for e in errors), errors


def test_verify_rejects_a_verifier_document_anywhere(bundle: Path) -> None:
    (bundle / "evidence").mkdir(exist_ok=True)
    (bundle / "evidence" / "extra.json").write_text(json.dumps({"verifications": [{}]}))
    errors = swarm.verify(bundle)
    assert any("verifications" in e for e in errors), errors


def test_verify_cli_exits_nonzero_on_a_claim(bundle: Path) -> None:
    _edit(bundle, lambda d: d.__setitem__("topology", "independent"))
    done = _run_cli("verify", "--bundle", bundle)
    assert done.returncode == 1
    assert "topology" in done.stderr


def test_deep_assembler_refuses_a_swarm_bundle(bundle: Path) -> None:
    done = subprocess.run(
        [sys.executable, str(SCRIPTS / "assemble_audit.py"), "--run-dir", str(bundle)],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert done.returncode == 2
    assert "swarm-auditor bundle" in done.stdout


# --------------------------------------------------------------------------- integrity


def test_verify_rejects_a_hand_edited_probe(bundle: Path) -> None:
    def upgrade(doc: dict) -> None:
        doc["probes"]["merged_tree"] = {
            "status": "NOT_APPLICABLE",
            "reason": "no stack",
            "outcome": None,
        }

    _edit(bundle, upgrade)
    errors = swarm.verify(bundle)
    assert any("merged_tree does not re-derive" in e for e in errors), errors


def test_verify_rejects_an_altered_ledger(bundle: Path) -> None:
    ledger = next((bundle / "ledgers").glob("*.json"))
    doc = json.loads(ledger.read_text())
    doc["obligations"] = []
    ledger.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    errors = swarm.verify(bundle)
    assert any("change ledger" in e for e in errors), errors


def test_verify_rejects_an_altered_input(bundle: Path) -> None:
    snap = bundle / "inputs" / "snapshot.json"
    doc = json.loads(snap.read_text())
    doc["head_sha"] = "9" * 40
    snap.write_text(json.dumps(doc))
    errors = swarm.verify(bundle)
    assert any("does not match its hash" in e for e in errors), errors


def test_swarm_profile_spawns_no_lane_and_leaves_no_scratch(bundle: Path) -> None:
    produced = sorted(p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file())
    assert produced == ["inputs/snapshot.json", "ledgers/pr-7-ledger.json", "swarm-audit.json"]


# ------------------------------------------------- composition obligations (directive M-A5-2)

GITHUB_REPO = "Quantum-L9/.github"
REGISTRATION = (GITHUB_REPO, "scripts/validate-semantics.py")
NATIVE = ("Quantum-L9/Cursor-Governance", "tools/authority/produce_projection_bundle.py")
COMPOSITION = [
    "admitted_subjects_verifiable",
    "owner_authority",
    "predecessor_identity",
    "classification_preserved",
    "native_consumer_resolution",
    "integrated_subject_review",
]


def _evidence(
    obligation: str,
    mechanism: tuple[str, str] = REGISTRATION,
    *,
    passed: bool = True,
    output: str | None = "PASS SC-008 release record digests match\n",
    head: str = HEAD,
) -> dict:
    return {
        "schema": "l9.pr-audit.composition-evidence/v1",
        "obligation": obligation,
        "mechanism": {"repository": mechanism[0], "path": mechanism[1], "revision": "e" * 40},
        "subject_revision": head,
        "command": f"python3 {mechanism[1]}",
        "exit_code": 0 if passed else 1,
        "scanner_output": output if passed or output is None else output.replace("PASS", "FAIL"),
        "checks": [{"id": "SC-008", "status": "PASS" if passed else "FAIL"}],
    }


def _composition_run(
    tmp_path: Path,
    evidence: list[dict],
    *,
    declare: bool = True,
    receipt: dict | None = None,
    files: list[dict] | None = None,
    repository: str = REPO_NAME,
) -> dict:
    snap = _snapshot(files or [_file("src/calc.py", BASE_SRC, HEAD_SRC)])
    snap["repository"] = repository
    snap_path = tmp_path / "pr.json"
    snap_path.write_text(json.dumps(snap))
    args: list[object] = ["run", "--snapshot", snap_path, "--out", tmp_path / "out"]
    if declare:
        args.append("--admitted-subjects")
    for i, doc in enumerate(evidence):
        path = tmp_path / f"evidence-{i}.json"
        path.write_text(json.dumps(doc))
        args += ["--composition-evidence", path]
    if receipt is not None:
        proof = tmp_path / "receipt.json"
        proof.write_text(json.dumps(receipt))
        args += ["--combined-proof", proof]
    done = _run_cli(*args)
    assert done.returncode == 0, done.stderr
    assert swarm.verify(tmp_path / "out") == []
    return json.loads((tmp_path / "out" / "swarm-audit.json").read_text())["composition"]


def test_composition_not_applicable_without_admitted_subjects(tmp_path: Path) -> None:
    comp = _composition_run(tmp_path, [], declare=False)
    assert comp["required"] is False
    assert {v["status"] for v in comp["obligations"].values()} == {"NOT_APPLICABLE"}


@pytest.mark.parametrize(
    ("repository", "path"),
    [(GITHUB_REPO, "README.md"), (REPO_NAME, "semantics/invariants.yaml")],
)
def test_admitted_subject_repository_or_path_requires_composition(
    tmp_path: Path, repository: str, path: str
) -> None:
    comp = _composition_run(
        tmp_path,
        [],
        declare=False,
        repository=repository,
        files=[_file(path, "old\n", "new\n")],
    )
    assert comp["required"] is True


def test_composition_without_evidence_is_unknown_never_pass(tmp_path: Path) -> None:
    comp = _composition_run(tmp_path, [])
    assert {k: v["status"] for k, v in comp["obligations"].items()} == dict.fromkeys(
        COMPOSITION, "UNKNOWN"
    )
    assert comp["open"] == sorted(COMPOSITION)


@pytest.mark.parametrize("output", [None, "", "   \n"])
def test_absent_scanner_output_is_not_treated_as_fixed(tmp_path: Path, output: str | None) -> None:
    comp = _composition_run(tmp_path, [_evidence("admitted_subjects_verifiable", output=output)])
    row = comp["obligations"]["admitted_subjects_verifiable"]
    assert row["status"] == "UNKNOWN"
    assert "absent scanner output is not treated as fixed" in row["reason"]


def test_registration_passes_but_consumer_rejects_does_not_close(tmp_path: Path) -> None:
    comp = _composition_run(
        tmp_path,
        [
            _evidence("native_consumer_resolution", REGISTRATION),
            _evidence("native_consumer_resolution", NATIVE, passed=False),
        ],
    )
    row = comp["obligations"]["native_consumer_resolution"]
    assert row["status"] == "FAIL"
    assert "native_consumer_resolution" in comp["open"]


def test_registration_alone_does_not_close_native_consumer_resolution(tmp_path: Path) -> None:
    comp = _composition_run(tmp_path, [_evidence("native_consumer_resolution", REGISTRATION)])
    row = comp["obligations"]["native_consumer_resolution"]
    assert row["status"] == "UNKNOWN"
    assert "registration passes but no native compiler/consumer evidence" in row["reason"]


def test_every_obligation_closes_only_on_existing_mechanisms(tmp_path: Path) -> None:
    evidence = [_evidence(name) for name in COMPOSITION[:4]] + [
        _evidence("native_consumer_resolution", NATIVE)
    ]
    comp = _composition_run(tmp_path, evidence, receipt=_receipt({"7": HEAD, "8": OTHER_HEAD}))
    assert {k: v["status"] for k, v in comp["obligations"].items()} == dict.fromkeys(
        COMPOSITION, "PASS"
    )
    assert comp["open"] == []


def test_a_new_engine_is_not_an_existing_mechanism(tmp_path: Path) -> None:
    comp = _composition_run(
        tmp_path, [_evidence("owner_authority", (GITHUB_REPO, "scripts/new_engine.py"))]
    )
    row = comp["obligations"]["owner_authority"]
    assert row["status"] == "UNKNOWN"
    assert "not an existing verifier mechanism" in row["reason"]


def test_evidence_for_another_revision_does_not_close(tmp_path: Path) -> None:
    comp = _composition_run(tmp_path, [_evidence("predecessor_identity", head="f" * 40)])
    assert comp["obligations"]["predecessor_identity"]["status"] == "UNKNOWN"


def test_a_fail_line_in_scanner_output_fails_despite_passing_checks(tmp_path: Path) -> None:
    doc = _evidence("classification_preserved")
    doc["scanner_output"] = "PASS SC-002 ok\nFAIL SC-009 candidate snapshot changed\n"
    comp = _composition_run(tmp_path, [doc])
    row = comp["obligations"]["classification_preserved"]
    assert row["status"] == "FAIL"
    assert "SC-009" in row["reason"]


def test_an_individual_pass_beside_a_broken_admitted_subject_fails(tmp_path: Path) -> None:
    """The #331 witness: the delta passes, an already-admitted subject no longer verifies."""
    comp = _composition_run(
        tmp_path,
        [
            _evidence("admitted_subjects_verifiable"),
            _evidence("admitted_subjects_verifiable", passed=False),
        ],
    )
    assert comp["obligations"]["admitted_subjects_verifiable"]["status"] == "FAIL"


@pytest.mark.parametrize(
    ("receipt", "status"),
    [
        (_receipt({"8": OTHER_HEAD}), "UNKNOWN"),
        (_receipt({"7": HEAD}, verdict="fail"), "FAIL"),
        (_receipt({"7": HEAD}, purpose="diagnosis"), "UNKNOWN"),
        (_receipt({"7": HEAD}), "PASS"),
    ],
)
def test_integrated_subject_review_is_consumed_from_the_cto_proof(
    tmp_path: Path, receipt: dict, status: str
) -> None:
    comp = _composition_run(tmp_path, [], receipt=receipt)
    assert comp["obligations"]["integrated_subject_review"]["status"] == status


def test_verify_rejects_an_edited_composition_obligation(tmp_path: Path) -> None:
    _composition_run(tmp_path, [])
    bundle = tmp_path / "out"

    def close(doc: dict) -> None:
        doc["composition"]["obligations"]["owner_authority"]["status"] = "PASS"
        doc["composition"]["open"].remove("owner_authority")

    _edit(bundle, close)
    errors = swarm.verify(bundle)
    assert any("composition obligations do not re-derive" in e for e in errors), errors
