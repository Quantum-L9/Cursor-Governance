"""L9 Projection Bundle Verify runs every leg in one job, and drops none.

Covers ``ops/scripts/verify_projection_bundles.py`` and its wiring in
``.github/workflows/l9-projection-bundle-verify.yml``. Until 2026-12-29 the job was
a matrix of one runner per bundle. The data below is that matrix as it stood: its
bundle list, which steps each bundle ran, each step's environment and the SHA-256
of each step's shell text. The single job must run exactly that.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "verify_projection_bundles.py"
WORKFLOW = ROOT / ".github" / "workflows" / "l9-projection-bundle-verify.yml"

sys.path.insert(0, str(SCRIPT.parent))
import verify_projection_bundles as legs  # noqa: E402

#: ``strategy.matrix.bundle`` of the job before it became one job, and the domain successors the
#: PR audit binds (l9.domain-consumer-binding/pr-audit@2), each beside its predecessor.
MATRIX_BEFORE = [
    "architecture_intelligence",
    "coding_agent_execution",
    "operating_plane_v2",
    "domain_architecture",
    "domain_architecture_v2",
    "domain_governance",
    "domain_governance_v2",
    "domain_evidence_provenance",
    "domain_evidence_provenance_v2",
    "domain_contracts_conformance",
    "domain_contracts_conformance_v3",
    "domain_capabilities_dependencies",
    "domain_capabilities_dependencies_v2",
    "domain_strategic_value",
    "domain_signals",
    "domain_identity_attribution",
    "technical_coordination",
    "autonomy",
    "strategic_planning_context",
    "strategic_metacognition",
    "strategic_planner_value",
]

#: Step name -> (sha256 of its ``run`` text, its ``env`` names besides
#: PYTHONDONTWRITEBYTECODE, whether PYTHONDONTWRITEBYTECODE was set).
STEPS_BEFORE: dict[str, tuple[str, tuple[str, ...], bool]] = {
    "Verify the architecture-intelligence bundle at the revision it names (candidate mode)": (
        "4992022d1277ff48b201a9f27951887223ed0a15e0c0a9ea63e1fbcde3f7686a",
        ("REVISION",),
        True,
    ),
    "Resolve admission against authority main (admitted mode)": (
        "e4fd7367e5ceac88464123dec53a11b343c765aab28dfb19c81efbd3f33835b4",
        (),
        True,
    ),
    "Verify the coding-agent-execution bundle at the revision it names": (
        "8f30859329c2dd21acd32ecba777c26846fd68cd212019f599b518d29d9f192d",
        ("REVISION",),
        True,
    ),
    "Report the coding projection status against authority main": (
        "e16b07e89e47b3a68a907cfcf047900b39e53f1b017a6b8eaa9f3568e9c17b71",
        (),
        True,
    ),
    "Resolve pr-audit admission against authority main (admitted mode)": (
        "03e643af36ec750b839594a9e1a3c142caf225398da57130658911771d30b708",
        (),
        True,
    ),
    "Verify operating-plane v2 against the exact bundle revision (candidate only)": (
        "1eed3b918a96fa3f34376d83cee5dc0d122c43f60039e9e7cdd2cd71365d65a9",
        ("REVISION",),
        False,
    ),
    "Verify operating-plane v2 admission and currency independently": (
        "05ef664cf06b4ffdac9620365f6d859383a0fe192b36ebab95bc8b8526118eba",
        (),
        True,
    ),
    "Verify the architect-mode domain bundle at the revision it names (candidate mode)": (
        "f0c8fb383fb8342dd559418ca40fdb665c2062fb0c86d481f6058eac9774a2b4",
        ("REVISION", "BUNDLE"),
        True,
    ),
    "Resolve architect-mode domain admission against authority main (admitted mode)": (
        "9a5dec2a0c03e9b1c359a6152103bf413ae23fd145d55cee1c9b9ee646a9657f",
        ("BUNDLE",),
        True,
    ),
}

#: The steps each kind of bundle ran, from the matrix steps' ``if:`` conditions. The
#: second of each pair ran after the independent checkout of authority main, which
#: the coding-agent bundle never had.
ARCHITECTURE = (
    "Verify the architecture-intelligence bundle at the revision it names (candidate mode)",
    "Resolve admission against authority main (admitted mode)",
)
CODING = (
    "Verify the coding-agent-execution bundle at the revision it names",
    "Report the coding projection status against authority main",
)
OPERATING_PLANE = (
    "Verify operating-plane v2 against the exact bundle revision (candidate only)",
    "Verify operating-plane v2 admission and currency independently",
)
BINDING_ADAPTER = (
    "Verify the architect-mode domain bundle at the revision it names (candidate mode)",
    "Resolve architect-mode domain admission against authority main (admitted mode)",
)
SPECIAL = {
    "architecture_intelligence": ARCHITECTURE,
    "coding_agent_execution": CODING,
    # Also judges the PR audit's six domains and its admitted consumer binding, as one set.
    "domain_contracts_conformance_v3": (
        *BINDING_ADAPTER,
        "Resolve pr-audit admission against authority main (admitted mode)",
    ),
    "operating_plane_v2": OPERATING_PLANE,
}


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


# --- the legs are the matrix's legs ----------------------------------------------------


def test_every_leg_the_matrix_ran_is_still_a_leg_in_the_same_order() -> None:
    assert list(legs.BUNDLES) == MATRIX_BEFORE
    assert len(set(legs.BUNDLES)) == 21


@pytest.mark.parametrize("bundle", MATRIX_BEFORE)
def test_each_leg_runs_the_steps_the_matrix_ran_for_it(bundle: str) -> None:
    expected = SPECIAL.get(bundle, BINDING_ADAPTER)
    steps = legs.plan(bundle)
    assert tuple(step.name for step in steps) == expected
    # Only the coding-agent leg had no independent checkout of authority main.
    later = [bundle != "coding_agent_execution"] * (len(expected) - 1)
    assert [step.needs_main for step in steps] == [False, *later]


def test_each_step_keeps_its_shell_text_and_environment_byte_for_byte() -> None:
    seen = {step.name: step for bundle in legs.BUNDLES for step in legs.plan(bundle)}
    assert set(seen) == set(STEPS_BEFORE)
    for name, (digest, env, no_bytecode) in STEPS_BEFORE.items():
        step = seen[name]
        assert hashlib.sha256(step.script.encode()).hexdigest() == digest, name
        assert step.env == env, name
        assert step.no_bytecode is no_bytecode, name


def test_steps_run_in_the_shell_github_uses_for_shell_bash() -> None:
    assert legs.SHELL == ("bash", "--noprofile", "--norc", "-eo", "pipefail", "-c")


def test_a_bundle_with_no_defined_verification_is_refused() -> None:
    with pytest.raises(ValueError, match="auditor_execution"):
        legs.plan("auditor_execution")


# --- the workflow is one job, and the leg list has one home ----------------------------


def test_the_workflow_is_one_job_with_no_matrix() -> None:
    doc = _workflow()
    assert list(doc["jobs"]) == ["verify"]
    job = doc["jobs"]["verify"]
    assert "strategy" not in job
    assert "continue-on-error" not in job
    assert job["permissions"] == {"contents": "read"}
    assert 10 <= job["timeout-minutes"] <= 30
    assert all("continue-on-error" not in step for step in job["steps"])
    assert all("if" not in step for step in job["steps"])
    run = job["steps"][-1]
    assert run["run"] == "python ops/scripts/verify_projection_bundles.py"
    assert run["working-directory"] == "governance"
    assert set(run) == {"name", "working-directory", "shell", "run"}


def test_the_leg_list_lives_only_in_the_script() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "matrix." not in text and "strategy:" not in text
    jobs = text[text.index("\njobs:") :]
    for bundle in MATRIX_BEFORE:
        assert bundle not in jobs, bundle
    # A change to the script runs the workflow, on a pull request and on main.
    assert text.count('      - "ops/scripts/verify_projection_bundles.py"\n') == 2


def test_the_authority_is_cloned_once_with_every_ref_by_checkout_alone() -> None:
    steps = _workflow()["jobs"]["verify"]["steps"]
    clones = [s for s in steps if (s.get("with") or {}).get("repository") == "Quantum-L9/.github"]
    (clone,) = clones
    assert clone["uses"].startswith("actions/checkout@")
    assert clone["with"] == {
        "repository": "Quantum-L9/.github",
        "ref": "main",
        "path": "org-source",
        "fetch-depth": 0,
        "persist-credentials": False,
        "token": "${{ secrets.L9_GITHUB_READ_TOKEN }}",
    }
    # No step that runs pull-request code is handed a secret or an expression.
    for step in steps:
        if "run" in step:
            assert "${{" not in json.dumps(step), step["name"]
    # No other checkout names a ref: the only one is the constant ``main`` above.
    assert [s["with"].get("ref") for s in steps if "uses" in s and "checkout" in s["uses"]] == [
        None,
        "main",
    ]


# --- behaviour: every leg runs, failures are named, each leg starts clean --------------


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def workspace(tmp_path: Path) -> tuple[Path, Path, str, str]:
    """A governance tree and an authority clone with two commits; returns both SHAs."""
    source = tmp_path / "org-source"
    source.mkdir()
    _git(source, "init", "-q", "-b", "main")
    (source / "law.txt").write_text("one\n", encoding="utf-8")
    _git(source, "add", "law.txt")
    _git(source, "commit", "-q", "-m", "one")
    first = _git(source, "rev-parse", "HEAD")
    (source / "law.txt").write_text("two\n", encoding="utf-8")
    _git(source, "commit", "-q", "-am", "two")
    second = _git(source, "rev-parse", "HEAD")
    governance = tmp_path / "governance"
    (governance / "generated" / "governance").mkdir(parents=True)
    return governance, source, first, second


def _lock(governance: Path, bundle: str, revision: str, compiler: str = "c" * 40) -> None:
    directory = governance / "generated" / "governance" / bundle
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "bundle.lock.json").write_text(
        json.dumps({"authority": {"revision": revision}, "producer": {"revision": compiler}}),
        encoding="utf-8",
    )


def _run(
    governance: Path, source: Path, monkeypatch: pytest.MonkeyPatch, *bundles: str
) -> tuple[int, str]:
    summary = governance.parent / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    argv = ["--governance", str(governance), "--authority-source", str(source)]
    for bundle in bundles:
        argv += ["--bundle", bundle]
    code = legs.main(argv)
    return code, summary.read_text(encoding="utf-8")


def _fake_plan(monkeypatch: pytest.MonkeyPatch, scripts: dict[str, tuple[str, ...]]) -> None:
    def plan(bundle: str) -> tuple[legs.Step, ...]:
        return tuple(
            legs.Step(f"{bundle} step {i}", script, env=("REVISION", "BUNDLE"), needs_main=i > 0)
            for i, script in enumerate(scripts[bundle])
        )

    monkeypatch.setattr(legs, "plan", plan)


def test_a_failed_leg_fails_the_job_after_every_other_leg_ran(
    workspace: tuple[Path, Path, str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    governance, source, first, second = workspace
    _lock(governance, "architecture_intelligence", first)
    _lock(governance, "autonomy", second)
    # operating_plane_v2 has no lock: nothing to verify, as in the matrix.
    _fake_plan(
        monkeypatch,
        {
            "architecture_intelligence": ("echo before; false", "echo never > reached.txt"),
            "operating_plane_v2": ("exit 9",),
            "autonomy": ("echo ok", 'echo "status: fine" | tee -a "$GITHUB_STEP_SUMMARY"'),
        },
    )
    code, summary = _run(
        governance,
        source,
        monkeypatch,
        "architecture_intelligence",
        "operating_plane_v2",
        "autonomy",
    )
    out = capsys.readouterr().out
    assert code == 1
    # The leg stopped at its first failing step, and the later legs still ran.
    assert not (governance / "reached.txt").exists()
    for bundle in ("architecture_intelligence", "operating_plane_v2", "autonomy"):
        assert f"::group::{bundle}\n" in out
        assert f"### `{bundle}`" in summary
    assert out.count("::endgroup::") == 3
    assert "no operating_plane_v2 bundle in this tree; nothing to verify" in out
    # One annotation per failed leg, naming the leg and the step, outside any group.
    errors = [line for line in out.splitlines() if line.startswith("::error")]
    assert errors == [
        "::error title=Bundle Verify: architecture_intelligence::leg architecture_intelligence "
        "failed at step: architecture_intelligence step 0 (exit 1)"
    ]
    assert out.rindex("::endgroup::") < out.index("::error")
    assert "| `architecture_intelligence` | FAILED |" in summary
    assert "| `operating_plane_v2` | absent |" in summary
    assert "| `autonomy` | verified |" in summary
    assert "3 legs, 1 failed: architecture_intelligence." in summary
    assert "| Leg | Result | Seconds | Detail |" in summary
    # A step's own summary line lands under its leg's heading.
    assert summary.index("### `autonomy`") < summary.index("status: fine")


def test_every_leg_passing_is_exit_zero(
    workspace: tuple[Path, Path, str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    governance, source, first, _ = workspace
    _lock(governance, "autonomy", first)
    _fake_plan(monkeypatch, {"autonomy": ("true", "true")})
    code, summary = _run(governance, source, monkeypatch, "autonomy")
    assert code == 0
    assert "1 legs, 0 failed." in summary


def test_each_leg_gets_its_own_checkouts_and_leaves_nothing_behind(
    workspace: tuple[Path, Path, str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    governance, source, first, second = workspace
    _lock(governance, "architecture_intelligence", first)
    _lock(governance, "autonomy", second)
    record = governance.parent / "record.txt"
    # Each leg records what it sees, then dirties both checkouts and the workspace.
    script = f"""
    {{
      echo "$BUNDLE authority $(git -C ../org-authority rev-parse HEAD)"
      echo "$BUNDLE law $(cat ../org-authority/law.txt) expects $REVISION"
      echo "$BUNDLE dirt $(ls ../org-*/dirt admission.json 2>/dev/null | wc -l)"
    }} >> {record}
    """
    dirty = f"""
    echo "$BUNDLE main $(git -C ../org-main rev-parse HEAD)" >> {record}
    touch ../org-authority/dirt ../org-main/dirt admission.json
    """
    _fake_plan(
        monkeypatch, {"architecture_intelligence": (script, dirty), "autonomy": (script, dirty)}
    )
    code, _ = _run(governance, source, monkeypatch, "architecture_intelligence", "autonomy")
    assert code == 0
    lines = record.read_text(encoding="utf-8").splitlines()
    assert lines == [
        f"architecture_intelligence authority {first}",
        f"architecture_intelligence law one expects {first}",
        "architecture_intelligence dirt 0",
        f"architecture_intelligence main {second}",
        f"autonomy authority {second}",
        f"autonomy law two expects {second}",
        "autonomy dirt 0",
        f"autonomy main {second}",
    ]
    assert not (governance.parent / "org-authority").exists()
    assert not (governance.parent / "org-main").exists()
    assert not (governance / "admission.json").exists()
    # The shared clone is never the thing a leg works in.
    assert _git(source, "status", "--porcelain") == ""
    assert _git(source, "rev-parse", "HEAD") == second


@pytest.mark.parametrize(
    ("revision", "compiler"),
    [("abc123", "c" * 40), ("a" * 40, "main"), ("A" * 40, "c" * 40)],
)
def test_a_lock_that_does_not_name_full_shas_fails_its_leg(
    workspace: tuple[Path, Path, str, str],
    monkeypatch: pytest.MonkeyPatch,
    revision: str,
    compiler: str,
) -> None:
    governance, source, _, _ = workspace
    _lock(governance, "autonomy", revision, compiler)
    _fake_plan(monkeypatch, {"autonomy": ("true",)})
    code, summary = _run(governance, source, monkeypatch, "autonomy")
    assert code == 1
    assert "bundle.lock.json revisions must be full 40-hex SHAs" in summary


def test_a_revision_the_clone_does_not_hold_fails_its_leg(
    workspace: tuple[Path, Path, str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    governance, source, _, _ = workspace
    _lock(governance, "autonomy", "d" * 40)
    _fake_plan(monkeypatch, {"autonomy": ("true",)})
    code, summary = _run(governance, source, monkeypatch, "autonomy")
    assert code == 1
    assert "Checkout canonical Semantic Foundation at the bundle revision" in summary


def test_a_missing_authority_clone_is_a_usage_error_not_a_pass(
    workspace: tuple[Path, Path, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    governance, source, _, _ = workspace
    code = legs.main(["--governance", str(governance), "--authority-source", str(source / "x")])
    assert code == 2
    assert "::error title=Bundle Verify::" in capsys.readouterr().out
