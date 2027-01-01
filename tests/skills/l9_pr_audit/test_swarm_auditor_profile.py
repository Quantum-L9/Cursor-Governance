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


def test_a_failing_composition_obligation_cannot_be_judged_pass(tmp_path: Path) -> None:
    _composition_run(tmp_path, [_evidence("owner_authority", passed=False)])
    bundle = tmp_path / "out"
    doc = _doc(bundle)
    assert "composition:owner_authority" in doc["judgment"]["adverse"]
    done = _conclude(
        bundle,
        tmp_path / "judged",
        _judgment(doc, [_entry("composition:owner_authority", "PASS")]),
    )
    assert done.returncode == 2
    assert "adverse deterministic evidence" in done.stderr
    assert not (tmp_path / "judged").exists()


def test_verify_rejects_an_edited_composition_obligation(tmp_path: Path) -> None:
    _composition_run(tmp_path, [])
    bundle = tmp_path / "out"

    def close(doc: dict) -> None:
        doc["composition"]["obligations"]["owner_authority"]["status"] = "PASS"
        doc["composition"]["open"].remove("owner_authority")

    _edit(bundle, close)
    errors = swarm.verify(bundle)
    assert any("composition obligations do not re-derive" in e for e in errors), errors


# ------------------------------------------- Bind, judgment, conclusion, evidence binding
# Lane AUD-SUCC-SKILL (AUD:185-229, AUD:353-370, AUD:485-486): the bundle binds its subject and
# every file to one digest, the auditor dispositions every owed item in its own judgment, and
# the conclusion keeps Unknown work and the pending F-AUD-DCB Bind as blockers.

BIND_BLOCKER = "bind:F-AUD-DCB"


def _doc(bundle: Path) -> dict:
    return json.loads((bundle / "swarm-audit.json").read_text())


def _entry(item: str, disposition: str, **extra: object) -> dict:
    row: dict = {"item": item, "disposition": disposition, "rationale": f"auditor on {item}"}
    if disposition in ("PASS", "FINDING"):
        row["evidence"] = [f"{item}: observed on the head"]
    if disposition == "FINDING":
        row["requirement"] = {"statement": "the change must hold", "authority": "repo-law-1"}
    if disposition == "UNKNOWN":
        row["needed"] = "a run on the head"
    row.update(extra)
    return row


def _judgment(doc: dict, entries: list[dict], **subject: object) -> dict:
    return {
        "schema": "l9.pr-audit.swarm-judgment/v1",
        "repository": subject.get("repository", doc["repository"]),
        "pr_number": subject.get("pr_number", doc["pr_number"]),
        "head_sha": subject.get("head_sha", doc["head_sha"]),
        "dispositions": entries,
    }


def _conclude(bundle: Path, out: Path, judgment: dict) -> subprocess.CompletedProcess:
    path = bundle.parent / "judgment-input.json"
    path.write_text(json.dumps(judgment))
    return _run_cli("conclude", "--bundle", bundle, "--judgment", path, "--out", out)


def _judge_all(bundle: Path, disposition: str = "PASS") -> dict:
    doc = _doc(bundle)
    return _judgment(doc, [_entry(item, disposition) for item in doc["judgment"]["owed"]])


def test_run_without_an_authority_records_the_bind_step_as_pending(bundle: Path) -> None:
    doc = _doc(bundle)
    assert doc["schema"] == "l9.pr-audit.swarm-audit/v4"
    assert doc["inputs"]["canonical_binding"] is None
    assert "no --authority-root" in doc["bind"]["canonical_authority"]["reason"]
    assert doc["bind"]["canonical_authority"]["status"] == "PENDING"
    assert doc["bind"]["canonical_authority"]["coordinate"] == "F-AUD-DCB"
    assert doc["bind"]["commission"]["status"] == "NOT_EVALUATED"
    assert doc["grants_permission"] is False


def test_run_lists_every_owed_item_and_concludes_unresolved(bundle: Path) -> None:
    doc = _doc(bundle)
    judgment = doc["judgment"]
    assert judgment["supplied"] is False
    assert doc["inputs"]["judgment"] is None
    probes_owed = {f"probe:{n}" for n in doc["auditor_judgment_required"]}
    assert probes_owed <= set(judgment["owed"])
    assert "probe:merged_tree" in judgment["owed"]  # UNKNOWN without a frozen set
    assert "probe:ci_causality" not in judgment["owed"]  # NOT_APPLICABLE is not owed
    if doc["mutation_candidates_unexecuted"]:
        assert "mutation:unexecuted" in judgment["owed"]
    assert judgment["undispositioned"] == judgment["owed"]
    assert judgment["complete"] is False
    assert doc["conclusion"]["outcome"] == "UNRESOLVED"
    # CIR-L10 (operator CIR-D1 A): the pending Bind is reported, never a blocker by itself.
    assert doc["conclusion"]["blockers"] == judgment["owed"]
    assert doc["bind"]["canonical_authority"]["status"] == "PENDING"


def test_evidence_binding_names_the_subject_and_every_file(bundle: Path) -> None:
    doc = _doc(bundle)
    binding = doc["evidence_binding"]
    assert binding["subject"] == {
        "repository": REPO_NAME,
        "pr_number": 7,
        "base_sha": BASE,
        "head_sha": HEAD,
    }
    files = {
        p.relative_to(bundle).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in bundle.rglob("*")
        if p.is_file() and p.name != "swarm-audit.json"
    }
    assert binding["files"] == files
    body = {k: v for k, v in doc.items() if k != "evidence_binding"}
    document = hashlib.sha256(
        (json.dumps(body, indent=2, sort_keys=True) + "\n").encode()
    ).hexdigest()
    assert binding["document"] == document
    canonical = json.dumps(
        {"subject": binding["subject"], "files": files, "document": document},
        indent=2,
        sort_keys=True,
    )
    assert binding["digest"] == hashlib.sha256((canonical + "\n").encode()).hexdigest()


def test_document_only_observations_are_in_the_digest(workspace: dict[str, Path]) -> None:
    """Base discrimination lives only in swarm-audit.json; opposite outcomes must not share a
    digest, and an edit to it must fail verify (Codex review on PR #1911)."""
    weak = "from src.calc import is_adult\n\n\ndef test_adult():\n    assert callable(is_adult)\n"
    digests = {}
    for name, test_src in (("strong", TEST_SRC), ("weak", weak)):
        snap = _snapshot(
            [_file("src/calc.py", BASE_SRC, HEAD_SRC), _file("tests/test_calc.py", None, test_src)]
        )
        workspace["snapshot"].write_text(json.dumps(snap))
        out = workspace["root"] / name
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
        doc = _doc(out)
        digests[doc["probes"]["base_discrimination"]["outcome"]] = doc["evidence_binding"]["digest"]
    assert set(digests) == {"FAILS_ON_BASE", "PASSES_ON_BASE"}
    assert digests["FAILS_ON_BASE"] != digests["PASSES_ON_BASE"]

    strong = workspace["root"] / "strong"
    _edit(
        strong,
        lambda d: d["probes"]["base_discrimination"].__setitem__("outcome", "PASSES_ON_BASE"),
    )
    errors = swarm.verify(strong)
    assert any("evidence binding does not re-derive" in e for e in errors), errors


def test_verify_rejects_an_added_file(bundle: Path) -> None:
    (bundle / "notes.json").write_text("{}")
    errors = swarm.verify(bundle)
    assert any("evidence binding does not re-derive" in e for e in errors), errors


def test_verify_rejects_an_assumed_canonical_binding(bundle: Path) -> None:
    _edit(bundle, lambda d: d["bind"]["canonical_authority"].__setitem__("status", "BOUND"))
    errors = swarm.verify(bundle)
    assert any("bind" in e for e in errors), errors


def test_verify_rejects_a_hand_edited_conclusion(bundle: Path) -> None:
    def clear(doc: dict) -> None:
        doc["conclusion"] = {"outcome": "NO_FINDINGS", "findings": [], "blockers": []}

    _edit(bundle, clear)
    errors = swarm.verify(bundle)
    assert any("conclusion does not re-derive" in e for e in errors), errors


def test_conclude_binds_a_complete_judgment_and_reads_the_source_only(
    bundle: Path, tmp_path: Path
) -> None:
    before = _digest_tree(bundle)
    out = tmp_path / "judged"
    done = _conclude(bundle, out, _judge_all(bundle))
    assert done.returncode == 0, done.stderr
    assert _digest_tree(bundle) == before

    doc = _doc(out)
    assert doc["inputs"]["judgment"]["path"] == "evidence/auditor-judgment.json"
    assert doc["judgment"]["supplied"] is True
    assert doc["judgment"]["complete"] is True
    assert set(doc["judgment"]["dispositions"].values()) == {"PASS"}
    # CIR-L10 (operator CIR-D1 A): the pending F-AUD-DCB Bind no longer forces UNRESOLVED; it
    # stays reported, named, in ``bind`` and ``pending_bindings``.
    assert doc["conclusion"] == {"outcome": "NO_FINDINGS", "findings": [], "blockers": []}
    assert doc["bind"]["canonical_authority"]["status"] == "PENDING"
    assert swarm.pending_bindings(doc["bind"]) == [BIND_BLOCKER]
    assert "evidence/auditor-judgment.json" in doc["evidence_binding"]["files"]
    assert swarm.verify(out) == []
    summary = json.loads(done.stdout)
    assert summary["evidence_digest"] == doc["evidence_binding"]["digest"]
    assert (
        summary["document_sha256"]
        == hashlib.sha256((out / "swarm-audit.json").read_bytes()).hexdigest()
    )


def test_a_finding_concludes_findings(bundle: Path, tmp_path: Path) -> None:
    doc = _doc(bundle)
    owed = doc["judgment"]["owed"]
    entries = [_entry(owed[0], "FINDING")] + [_entry(i, "PASS") for i in owed[1:]]
    out = tmp_path / "judged"
    assert _conclude(bundle, out, _judgment(doc, entries)).returncode == 0
    concluded = _doc(out)["conclusion"]
    assert concluded["outcome"] == "FINDINGS"
    assert concluded["findings"] == [owed[0]]


def test_unknown_and_undispositioned_items_stay_blockers(bundle: Path, tmp_path: Path) -> None:
    doc = _doc(bundle)
    owed = doc["judgment"]["owed"]
    assert len(owed) >= 2
    out = tmp_path / "judged"
    assert _conclude(bundle, out, _judgment(doc, [_entry(owed[0], "UNKNOWN")])).returncode == 0
    judged = _doc(out)
    assert judged["judgment"]["unknown"] == [owed[0]]
    assert judged["judgment"]["undispositioned"] == owed[1:]
    assert judged["judgment"]["complete"] is False
    assert judged["conclusion"]["outcome"] == "UNRESOLVED"
    # Real Unknown and undispositioned work still blocks (CIR-L10 criterion 3).
    assert judged["conclusion"]["blockers"] == [*owed[1:], owed[0]]


def test_a_bundle_concluded_before_cir_l10_still_verifies(bundle: Path, tmp_path: Path) -> None:
    """CIR-L10: a bundle a verdict already cites listed ``bind:F-AUD-DCB`` among its blockers.
    It still verifies, so the change voids no published evidence; any other edit still fails."""
    out = tmp_path / "judged"
    assert _conclude(bundle, out, _judge_all(bundle)).returncode == 0
    legacy = {"outcome": "UNRESOLVED", "findings": [], "blockers": [BIND_BLOCKER]}

    def rebound(conclusion: dict) -> None:
        # What the pre-CIR-L10 ``conclude`` wrote: that conclusion, bound into the digest.
        def mutate(doc: dict) -> None:
            doc["conclusion"] = conclusion
            doc["evidence_binding"] = swarm.bind_evidence(out, doc)

        _edit(out, mutate)

    rebound(legacy)
    assert swarm.verify(out) == []
    rebound({**legacy, "blockers": []})
    assert any("conclusion does not re-derive" in e for e in swarm.verify(out))


def test_the_pending_bind_is_reported_never_assumed_bound() -> None:
    """CIR-L10 criterion 3: the binding check stays, reported by name, never as bound."""
    assert swarm.pending_bindings() == [BIND_BLOCKER]
    assert swarm.pending_bindings(swarm.derive_bind(None)) == [BIND_BLOCKER]
    assert swarm.pending_bindings(swarm.derive_bind(_admitted_report())) == []


def _admitted_report() -> dict:
    """The shape verify_canonical_authority.py prints when every domain is admitted."""
    row = {
        "projection_profile": {"ref": "l9.projection/governance@2", "digest": "sha256:" + "1" * 64},
        "composition_digest": "sha256:" + "2" * 64,
    }
    return {
        "status": "ADMITTED_AND_CURRENT",
        "reason": "ADMITTED",
        "canonical_authority_binding": {
            "status": "ADMITTED_AND_CURRENT",
            "load_status": "LOADED",
            "authority_revision": "a" * 40,
            "consumer_binding": {
                "ref": "l9.domain-consumer-binding/pr-audit@2",
                "digest": "sha256:" + "3" * 64,
                "revision": "a" * 40,
            },
            "domains": [row],
        },
    }


def test_the_bind_is_bound_only_from_an_admitted_report() -> None:
    bound = swarm.derive_bind(_admitted_report())["canonical_authority"]
    assert bound["status"] == "BOUND"
    assert bound["consumer_binding"]["ref"] == "l9.domain-consumer-binding/pr-audit@2"
    assert bound["domains"] == [
        {
            "projection_profile": "l9.projection/governance@2",
            "composition_digest": "sha256:" + "2" * 64,
        }
    ]


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(status="BUNDLE_VERIFIED"),
        lambda r: r["canonical_authority_binding"].update(status="STALE"),
        lambda r: r["canonical_authority_binding"].update(load_status="NOT_LOADED"),
        lambda r: r["canonical_authority_binding"].update(consumer_binding=None),
        lambda r: r["canonical_authority_binding"].update(domains=[]),
        lambda r: r.pop("canonical_authority_binding"),
    ],
)
def test_any_weaker_report_leaves_the_bind_pending(change) -> None:  # noqa: ANN001
    report = _admitted_report()
    change(report)
    assert swarm.derive_bind(report)["canonical_authority"]["status"] == "PENDING"


def _with_report(bundle: Path, report: dict) -> None:
    """The bundle ``run --authority-root`` writes when the verifier prints *report*."""
    path = bundle / swarm.BIND_REPORT_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(swarm.dump(report))

    def mutate(doc: dict) -> None:
        doc["inputs"]["canonical_binding"] = {
            "path": swarm.BIND_REPORT_REL,
            "sha256": swarm.sha256_file(path),
        }
        doc["bind"] = swarm.derive_bind(report)
        doc["evidence_binding"] = swarm.bind_evidence(bundle, doc)

    _edit(bundle, mutate)


def test_a_bound_bundle_verifies_and_a_claimed_bind_does_not(bundle: Path) -> None:
    _with_report(bundle, _admitted_report())
    assert swarm.verify(bundle) == []
    assert _doc(bundle)["bind"]["canonical_authority"]["status"] == "BOUND"

    # The same claim over a report that refused, with every hash made to agree.
    refused = {"status": "STALE", "reason": "NOT_CURRENT_AT_ADMITTED_HEAD"}
    claimed = swarm.derive_bind(_admitted_report())
    _with_report(bundle, refused)
    assert swarm.verify(bundle) == []

    def forge(doc: dict) -> None:
        doc["bind"] = claimed
        doc["evidence_binding"] = swarm.bind_evidence(bundle, doc)

    _edit(bundle, forge)
    assert any("bind does not re-derive" in e for e in swarm.verify(bundle))


def test_run_keeps_the_verifier_report_it_bound_from(tmp_path: Path) -> None:
    """A directory that is no authority checkout is refused by the real verifier, and the
    bundle says so instead of claiming a Bind."""
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("docs/a.md", "a\n", "b\n")])))
    root = tmp_path / "not-a-checkout"
    root.mkdir()
    out = tmp_path / "o"
    done = _run_cli("run", "--snapshot", snap, "--out", out, "--authority-root", root)
    assert done.returncode == 0, done.stderr
    doc = _doc(out)
    report = json.loads((out / doc["inputs"]["canonical_binding"]["path"]).read_text())
    assert report["status"] != "ADMITTED_AND_CURRENT"
    bind = doc["bind"]["canonical_authority"]
    assert bind["status"] == "PENDING" and report["reason"] in bind["reason"]
    assert swarm.verify(out) == []
    missing = _run_cli(
        "run", "--snapshot", snap, "--out", tmp_path / "p", "--authority-root", tmp_path / "absent"
    )
    assert missing.returncode == 2 and "is not a directory" in missing.stderr


@pytest.mark.parametrize(
    ("change", "why"),
    [
        (lambda doc: {"head_sha": "f" * 40}, "not the audited subject"),
        (lambda doc: {"pr_number": 8}, "not the audited subject"),
        (lambda doc: {"repository": "Quantum-L9/other"}, "not the audited subject"),
    ],
)
def test_conclude_refuses_a_judgment_for_another_subject(
    bundle: Path, tmp_path: Path, change, why: str
) -> None:
    doc = _doc(bundle)
    out = tmp_path / "judged"
    judgment = _judgment(doc, [], **change(doc))
    done = _conclude(bundle, out, judgment)
    assert done.returncode == 2
    assert why in done.stderr
    assert not out.exists()


def test_conclude_refuses_to_override_a_deterministic_disposition(
    bundle: Path, tmp_path: Path
) -> None:
    doc = _doc(bundle)
    assert doc["probes"]["ci_causality"]["status"] == "NOT_APPLICABLE"
    done = _conclude(
        bundle, tmp_path / "judged", _judgment(doc, [_entry("probe:ci_causality", "FINDING")])
    )
    assert done.returncode == 2
    assert "not owed" in done.stderr


def test_conclude_refuses_a_repeated_item(bundle: Path, tmp_path: Path) -> None:
    doc = _doc(bundle)
    item = doc["judgment"]["owed"][0]
    judgment = _judgment(doc, [_entry(item, "PASS"), _entry(item, "UNKNOWN")])
    done = _conclude(bundle, tmp_path / "judged", judgment)
    assert done.returncode == 2
    assert "more than once" in done.stderr


@pytest.mark.parametrize(
    ("disposition", "drop"),
    [
        ("FINDING", "requirement"),
        ("FINDING", "evidence"),
        ("PASS", "evidence"),
        ("UNKNOWN", "needed"),
    ],
)
def test_a_disposition_without_its_evidence_fails_its_schema(
    bundle: Path, tmp_path: Path, disposition: str, drop: str
) -> None:
    doc = _doc(bundle)
    row = _entry(doc["judgment"]["owed"][0], disposition)
    del row[drop]
    done = _conclude(bundle, tmp_path / "judged", _judgment(doc, [row]))
    assert done.returncode == 2
    assert "judgment fails its schema" in done.stderr


def test_a_finding_with_empty_evidence_fails_its_schema(bundle: Path, tmp_path: Path) -> None:
    doc = _doc(bundle)
    row = _entry(doc["judgment"]["owed"][0], "FINDING", evidence=[])
    done = _conclude(bundle, tmp_path / "judged", _judgment(doc, [row]))
    assert done.returncode == 2
    assert "judgment fails its schema" in done.stderr


def test_adverse_probe_evidence_cannot_be_judged_pass(tmp_path: Path) -> None:
    probe = _merged_run(tmp_path, _receipt({"7": HEAD, "8": OTHER_HEAD}, verdict="fail"))
    assert (probe["status"], probe["outcome"]) == ("DONE", "FAIL")
    bundle = tmp_path / "out"
    doc = _doc(bundle)
    assert "probe:merged_tree" in doc["judgment"]["adverse"]
    pass_it = _judgment(doc, [_entry("probe:merged_tree", "PASS")])
    done = _conclude(bundle, tmp_path / "judged", pass_it)
    assert done.returncode == 2
    assert "adverse deterministic evidence" in done.stderr
    finding = _judgment(doc, [_entry("probe:merged_tree", "FINDING")])
    assert _conclude(bundle, tmp_path / "judged", finding).returncode == 0
    assert _doc(tmp_path / "judged")["conclusion"]["outcome"] == "FINDINGS"


def test_conclude_refuses_a_bundle_that_does_not_verify(bundle: Path, tmp_path: Path) -> None:
    judgment = _judge_all(bundle)
    (bundle / "notes.json").write_text("{}")
    done = _conclude(bundle, tmp_path / "judged", judgment)
    assert done.returncode == 2
    assert "--bundle does not verify" in done.stderr


def test_conclude_refuses_a_bundle_already_judged(bundle: Path, tmp_path: Path) -> None:
    first = tmp_path / "judged"
    assert _conclude(bundle, first, _judge_all(bundle)).returncode == 0
    done = _conclude(first, tmp_path / "again", _judge_all(bundle))
    assert done.returncode == 2
    assert "already carries a judgment" in done.stderr


def test_conclude_refuses_a_non_empty_or_overlapping_out(bundle: Path, tmp_path: Path) -> None:
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "keep.txt").write_text("x")
    done = _conclude(bundle, busy, _judge_all(bundle))
    assert (done.returncode, "not empty" in done.stderr) == (2, True)
    inside = _conclude(bundle, bundle / "nested", _judge_all(bundle))
    assert (inside.returncode, "overlap" in inside.stderr) == (2, True)


def test_verify_rejects_an_altered_judgment(bundle: Path, tmp_path: Path) -> None:
    out = tmp_path / "judged"
    assert _conclude(bundle, out, _judge_all(bundle)).returncode == 0
    path = out / "evidence" / "auditor-judgment.json"
    doc = json.loads(path.read_text())
    doc["dispositions"][0]["disposition"] = "UNKNOWN"
    doc["dispositions"][0]["needed"] = "x"
    path.write_text(json.dumps(doc))
    errors = swarm.verify(out)
    assert any("does not match its hash" in e for e in errors), errors


def test_verify_rejects_a_hand_edited_disposition(bundle: Path, tmp_path: Path) -> None:
    out = tmp_path / "judged"
    assert _conclude(bundle, out, _judge_all(bundle, "UNKNOWN")).returncode == 0

    def resolve(doc: dict) -> None:
        for item in doc["judgment"]["dispositions"]:
            doc["judgment"]["dispositions"][item] = "PASS"
        doc["judgment"].update(unknown=[], complete=True)

    _edit(out, resolve)
    errors = swarm.verify(out)
    assert any("judgment does not re-derive" in e for e in errors), errors


def test_verify_rejects_independent_verifier_provenance_in_the_judgment(
    bundle: Path, tmp_path: Path
) -> None:
    out = tmp_path / "judged"
    assert _conclude(bundle, out, _judge_all(bundle)).returncode == 0
    path = out / "evidence" / "auditor-judgment.json"
    doc = json.loads(path.read_text())
    doc["provenance"] = "independent-verifier"
    path.write_text(json.dumps(doc))
    errors = swarm.verify(out)
    assert any("independent-verifier" in e for e in errors), errors


# --------------------------------------------------------------------- law_conformance

LAW = (
    "# Law\n\n- No job is skipped by `if:`; gate inside the\n  step instead.\n"
    "- Keep `CHANGELOG.md` current; you must.\n"
)
WF_BASE = "jobs:\n  binding:\n    runs-on: x\n"
WF_HEAD = "jobs:\n  binding:\n    if: github.event_name == 'push'\n    runs-on: x\n"


def _law_run(tmp_path: Path, *extra: object, law: str | None = LAW) -> tuple[Path, dict]:
    """A PR adding an `if:` skip, audited against a head whose AGENTS.md forbids it."""
    files = {".github/workflows/ci.yml": WF_HEAD}
    if law is not None:
        files["AGENTS.md"] = law
    head = _write_tree(tmp_path / "head", files)
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file(".github/workflows/ci.yml", WF_BASE, WF_HEAD)])))
    out = tmp_path / "out"
    done = _run_cli("run", "--snapshot", snap, "--out", out, "--head-tree", head, *extra)
    assert done.returncode == 0, done.stderr
    return out, _doc(out)


def test_law_rule_the_diff_breaks_is_owed_per_seed(tmp_path: Path) -> None:
    out, doc = _law_run(tmp_path, "--law-file", "AGENTS.md")
    probe = doc["probes"]["law_conformance"]
    assert probe["status"] == "NOT_DONE" and probe["owner"] == "auditor"
    [seed] = probe["law_seeds"]
    assert seed["source"] == "AGENTS.md:3-4" and seed["matched_on"] == ["if:"]
    assert f"law:{seed['seed_id']}" in doc["judgment"]["owed"]
    assert "probe:law_conformance" not in doc["judgment"]["owed"]
    assert doc["inputs"]["law"][0]["path"] == "inputs/law/AGENTS.md"
    assert swarm.verify(out) == []


def test_a_violated_law_seed_concludes_as_a_finding(tmp_path: Path) -> None:
    out, doc = _law_run(tmp_path, "--law-file", "AGENTS.md")
    seed = doc["probes"]["law_conformance"]["law_seeds"][0]
    item = f"law:{seed['seed_id']}"
    entries = [
        _entry(
            i,
            "FINDING" if i == item else "PASS",
            **(
                {
                    "evidence": [".github/workflows/ci.yml:3 against AGENTS.md:3-4"],
                    "requirement": {"statement": seed["rule"], "authority": seed["source"]},
                }
                if i == item
                else {}
            ),
        )
        for i in doc["judgment"]["owed"]
    ]
    judged = tmp_path / "judged"
    done = _conclude(out, judged, _judgment(doc, entries))
    assert done.returncode == 0, done.stderr
    concluded = _doc(judged)
    assert item in concluded["judgment"]["findings"]
    assert concluded["conclusion"]["outcome"] == "FINDINGS"
    assert swarm.verify(judged) == []


def test_an_undisposed_law_seed_keeps_the_audit_unresolved(tmp_path: Path) -> None:
    out, doc = _law_run(tmp_path, "--law-file", "AGENTS.md")
    item = f"law:{doc['probes']['law_conformance']['law_seeds'][0]['seed_id']}"
    entries = [_entry(i, "PASS") for i in doc["judgment"]["owed"] if i != item]
    judged = tmp_path / "judged"
    assert _conclude(out, judged, _judgment(doc, entries)).returncode == 0
    concluded = _doc(judged)
    assert concluded["judgment"]["undispositioned"] == [item]
    assert concluded["conclusion"]["outcome"] == "UNRESOLVED"


def test_an_altered_bundled_law_file_fails_verify(tmp_path: Path) -> None:
    out, _ = _law_run(tmp_path, "--law-file", "AGENTS.md")
    (out / "inputs" / "law" / "AGENTS.md").write_text("# Law\n\nAnything goes.\n")
    assert any("input law" in e for e in swarm.verify(out))


def test_no_law_file_leaves_law_conformance_to_the_auditor(tmp_path: Path) -> None:
    _, doc = _law_run(tmp_path)
    assert doc["probes"]["law_conformance"]["status"] == "NOT_DONE"
    assert doc["inputs"]["law"] is None
    assert "probe:law_conformance" in doc["judgment"]["owed"]


def test_law_that_names_nothing_in_the_diff_is_not_applicable(tmp_path: Path) -> None:
    _, doc = _law_run(tmp_path, "--law-file", "AGENTS.md", law="# Law\n\nYou must log.\n")
    assert doc["probes"]["law_conformance"]["status"] == "NOT_APPLICABLE"
    assert not any(i.startswith(("law:", "probe:law")) for i in doc["judgment"]["owed"])


def test_a_law_file_absent_at_the_head_is_unknown(tmp_path: Path) -> None:
    _, doc = _law_run(tmp_path, "--law-file", "docs/LAW.md", law=None)
    probe = doc["probes"]["law_conformance"]
    assert probe["status"] == "UNKNOWN" and "docs/LAW.md" in probe["reason"]
    assert doc["inputs"]["law"] == [{"source": "docs/LAW.md", "unreadable": True}]


@pytest.mark.parametrize("bad", ["../AGENTS.md", "/etc/passwd"])
def test_law_file_outside_the_head_tree_is_refused(tmp_path: Path, bad: str) -> None:
    head = _write_tree(tmp_path / "head", {"AGENTS.md": LAW})
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("docs/a.md", "a\n", "b\n")])))
    done = _run_cli(
        "run", "--snapshot", snap, "--out", tmp_path / "o", "--head-tree", head, "--law-file", bad
    )
    assert done.returncode == 2 and "repository-relative" in done.stderr


def test_law_file_needs_the_head_tree(tmp_path: Path) -> None:
    snap = tmp_path / "pr.json"
    snap.write_text(json.dumps(_snapshot([_file("docs/a.md", "a\n", "b\n")])))
    done = _run_cli("run", "--snapshot", snap, "--out", tmp_path / "o", "--law-file", "AGENTS.md")
    assert done.returncode == 2 and "--head-tree" in done.stderr


def _as_v3(bundle: Path) -> None:
    """Rewrite a v4 bundle into what the v3 swarm_audit.py wrote: no binding report, the
    fixed pending Bind record."""

    def mutate(doc: dict) -> None:
        doc["schema"] = "l9.pr-audit.swarm-audit/v3"
        doc["inputs"].pop("canonical_binding")
        doc["bind"] = json.loads(json.dumps(swarm.LEGACY_BIND))
        doc["evidence_binding"] = swarm.bind_evidence(bundle, doc)

    _edit(bundle, mutate)


def test_a_published_v3_bundle_still_verifies_and_cannot_claim_a_bind(bundle: Path) -> None:
    _as_v3(bundle)
    assert swarm.verify(bundle) == []
    assert swarm.pending_bindings(_doc(bundle)["bind"]) == [BIND_BLOCKER]

    def forge(doc: dict) -> None:
        doc["bind"] = swarm.derive_bind(_admitted_report())
        doc["evidence_binding"] = swarm.bind_evidence(bundle, doc)

    _edit(bundle, forge)
    assert swarm.verify(bundle), "a v3 bundle holds no report, so it cannot be bound"


def _as_v2(bundle: Path) -> None:
    """Rewrite a v4 bundle into what the v2 swarm_audit.py wrote: no law probe, no law input."""

    def mutate(doc: dict) -> None:
        doc["schema"] = "l9.pr-audit.swarm-audit/v2"
        doc["probes"].pop("law_conformance")
        doc["inputs"].pop("law")
        doc["inputs"].pop("canonical_binding")
        doc["bind"] = json.loads(json.dumps(swarm.LEGACY_BIND))
        doc["auditor_judgment_required"] = [
            n for n in doc["auditor_judgment_required"] if n != "law_conformance"
        ]
        owed = swarm.owed_items(
            doc["probes"],
            doc["composition"],
            doc["mutation_probes"],
            doc["mutation_candidates_unexecuted"],
        )
        doc["judgment"] = swarm.judge(owed, None, doc)
        doc["conclusion"] = swarm.conclusion(doc["judgment"])
        doc["evidence_binding"] = swarm.bind_evidence(bundle, doc)

    _edit(bundle, mutate)


def test_a_published_v2_bundle_still_verifies(bundle: Path) -> None:
    """audit_verdict.py re-verifies bundles verdicts already cite; v3 must not void them."""
    _as_v2(bundle)
    assert swarm.verify(bundle) == []
    assert "probe:law_conformance" not in _doc(bundle)["judgment"]["owed"]


def test_a_v2_bundle_cannot_carry_a_law_probe(bundle: Path) -> None:
    law = _doc(bundle)["probes"]["law_conformance"]
    _as_v2(bundle)
    _edit(bundle, lambda d: d["probes"].__setitem__("law_conformance", law))
    assert any("predates law_conformance" in e for e in swarm.verify(bundle))


def test_a_v3_bundle_without_the_law_probe_fails_its_schema(bundle: Path) -> None:
    _edit(bundle, lambda d: d["probes"].pop("law_conformance"))
    assert any("law_conformance" in e for e in swarm.verify(bundle))
