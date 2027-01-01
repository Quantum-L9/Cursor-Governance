"""Fail-closed simple-plan pipeline: one writer, a real GAR run, admission."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

# Shared with tests/skills/test_l9_plan_campaign_source.py, which works with this checkout's
# own plan pipeline latch: both files run on one xdist worker.
pytestmark = pytest.mark.xdist_group("plan_pipeline_latch")

REPO = Path(__file__).resolve().parents[3]
PY = sys.executable
PIPELINE = REPO / "skills" / "l9-plan-simple" / "scripts" / "run_plan_pipeline.py"
ADMIT = REPO / "skills" / "l9-plan-simple" / "scripts" / "admit_plan.py"
VALIDATOR = REPO / "skills" / "l9-plan" / "scripts" / "validate_plan_document.py"
RENDERER = REPO / "skills" / "l9-plan" / "scripts" / "render_plan_pe_autonomy.py"
FIXTURE = REPO / "skills" / "l9-plan" / "fixtures" / "plan_pass.json"
EVIDENCE = "skills/l9-plan-simple/SKILL.md"
GAR_SCRIPTS = REPO / "skills" / "l9-global-architect" / "scripts"
SIMPLE_SCRIPTS = REPO / "skills" / "l9-plan-simple" / "scripts"

sys.path.insert(0, str(SIMPLE_SCRIPTS))
sys.path.insert(0, str(GAR_SCRIPTS))
sys.dont_write_bytecode = True

from admit_plan import check_plan  # noqa: E402
from generate_plan_section_receipt import build_receipt  # noqa: E402
from validate_plan_section_receipt import check_receipt  # noqa: E402
from write_plan_run import write_run  # noqa: E402


def _bound_plan(dest: Path) -> None:
    plan = json.loads(FIXTURE.read_text(encoding="utf-8"))
    plan["success_criteria"] = ["self_test.py PASS"]
    dest.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")


def _prefetch(workspace: Path) -> None:
    path = workspace / ".l9" / "memory" / "plan-prefetch.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": "test", "status": "HIT"}) + "\n", encoding="utf-8")


def _own_git_env() -> dict[str, str]:
    """The environment without ``GIT_*``, which could name another repository."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _hold(tmp_path: Path, name: str) -> Path:
    """A folder in a small repository of its own, which has the evidence file the plans name.

    The tools write only under their working directory and want the workspace in a git work
    tree, so each test runs them from that repository: ``hold.parent``.
    """
    repo = tmp_path / "repo"
    evidence = repo / EVIDENCE
    evidence.parent.mkdir(parents=True)
    evidence.write_bytes((REPO / EVIDENCE).read_bytes())
    settings = ("user.name=t", "user.email=t@example.invalid", "commit.gpgsign=false")
    git = ["git", "-C", str(repo), *(part for item in settings for part in ("-c", item))]
    for step in (["init", "-q"], ["add", "--", EVIDENCE], ["commit", "-q", "-m", "base"]):
        subprocess.run([*git, *step], check=True, capture_output=True, env=_own_git_env())
    path = repo / f"_pipeline_hold_{name}"
    path.mkdir()
    return path


def _self_test_folder(_tmp_path: Path) -> list[str]:
    spec = importlib.util.spec_from_file_location(
        "l9_plan_simple_self_test_folder", SIMPLE_SCRIPTS / "self_test.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with module._working_folder() as hold:
        return _tracked(hold)


def _tracked(repo: Path) -> list[str]:
    listing = ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "HEAD"]
    return subprocess.run(
        listing, check=True, capture_output=True, text=True, env=_own_git_env()
    ).stdout.split()


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (lambda tmp_path: _tracked(_hold(tmp_path, "env").parent), EVIDENCE),
        (_self_test_folder, "skills/l9-plan/fixtures/plan_pass.json"),
    ],
    ids=["pipeline-hold", "self-test-folder"],
)
def test_the_small_repository_ignores_an_inherited_git_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make, expected: str
) -> None:
    other = tmp_path / "other"
    subprocess.run(["git", "init", "-q", str(other)], check=True, env=_own_git_env())
    (other / "note.txt").write_text("staged\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(other), "add", "note.txt"], check=True, env=_own_git_env())

    def files() -> dict[str, bytes]:
        return {str(p): p.read_bytes() for p in sorted(other.rglob("*")) if p.is_file()}

    before = files()
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(other / ".git" / "index"))
    assert make(tmp_path) == [expected]
    assert files() == before


def test_v1_pipeline_exits_nonzero_without_a_gar_run(tmp_path: Path) -> None:
    hold = _hold(tmp_path, "v1")
    plan = hold / "plan.json"
    _bound_plan(plan)
    _prefetch(hold)
    proc = subprocess.run(
        [
            PY,
            str(PIPELINE),
            "--plan-json",
            str(plan.relative_to(hold.parent)),
            "--execute-via",
            "cursor-build",
            "--workspace",
            str(hold.relative_to(hold.parent)),
            "--gar-run",
            str((hold / "missing-gar.json").relative_to(hold.parent)),
            "--out-md",
            str((hold / "out.plan.md").relative_to(hold.parent)),
        ],
        cwd=hold.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "GAR" in proc.stderr
    assert not (hold / "out.plan.md").exists()


def test_v2_validator_rejects_a_plan_missing_required_declarations(tmp_path: Path) -> None:
    plan = json.loads(FIXTURE.read_text(encoding="utf-8"))
    plan.pop("owner")
    plan.pop("execution_envelope")
    plan.pop("complexity")
    plan["todos"][0].pop("layer")
    (tmp_path / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    proc = subprocess.run(
        [PY, str(VALIDATOR), "plan.json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    blob = proc.stdout + proc.stderr
    assert proc.returncode != 0
    assert "owner" in blob
    assert "layer" in blob


def test_v3_pipeline_passes_when_the_gar_run_and_declarations_are_present(tmp_path: Path) -> None:
    hold = _hold(tmp_path, "v3")
    plan = hold / "plan.json"
    gar = hold / "gar-run.json"
    out = hold / "out.plan.md"
    _bound_plan(plan)
    _prefetch(hold)
    write_run(
        gar,
        governing_cause="agents were emitting a title and a paragraph",
        intervention="one pipeline is the only writer",
        evidence_paths=[EVIDENCE],
        run_id="v3",
    )
    proc = subprocess.run(
        [
            PY,
            str(PIPELINE),
            "--plan-json",
            str(plan.relative_to(hold.parent)),
            "--execute-via",
            "cursor-build",
            "--workspace",
            str(hold.relative_to(hold.parent)),
            "--gar-run",
            str(gar.relative_to(hold.parent)),
            "--out-md",
            str(out.relative_to(hold.parent)),
        ],
        cwd=hold.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    text = out.read_text(encoding="utf-8")
    assert "unknown — not declared" not in text
    assert "unbound — re-render" not in text
    assert "unbound — no " not in text
    assert "PASS:" in proc.stdout


def test_admit_exempts_built_shelf_regardless_of_case(tmp_path: Path) -> None:
    plan = tmp_path / "BUILT" / "already_filed.plan.md"
    plan.parent.mkdir()
    plan.write_text("# Filed\n\nAlready on the built shelf.\n", encoding="utf-8")
    assert check_plan(plan) == []


_LEGACY_PLAN = "# Parked\n\nWritten, never started, no section receipt.\n"


def test_admit_exempts_the_stale_shelf(tmp_path: Path) -> None:
    """#1892: a plan on the not-current ``stale/`` shelf is historical, outside the
    gate's current-plan scope, and is admitted without a section receipt."""
    for shelf in ("stale", "STALE"):
        plan = tmp_path / "docs" / "plans" / shelf / "parked.plan.md"
        plan.parent.mkdir(parents=True)
        plan.write_text(_LEGACY_PLAN, encoding="utf-8")
        assert check_plan(plan) == [], shelf


def test_admit_still_fails_closed_off_the_shelves(tmp_path: Path) -> None:
    """#1892 bound: a receipt-less plan at the plans root, in an unshelved
    directory, or named like a shelf without being on one, is still refused."""
    for rel in (
        "docs/plans/current.plan.md",
        "docs/plans/somewhere/current.plan.md",
        "docs/plans/stale_notes.plan.md",
        "docs/plans/not-stale/current.plan.md",
    ):
        plan = tmp_path / rel
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text(_LEGACY_PLAN, encoding="utf-8")
        errors = check_plan(plan)
        assert any(err.startswith("G_ADMIT: no section receipt") for err in errors), rel


def test_v4_admit_rejects_a_title_and_paragraph(tmp_path: Path) -> None:
    hold = _hold(tmp_path, "v4")
    thin = hold / "thin_title.plan.md"
    thin.write_text("# Integration PR publish\n\nShip one PR.\n", encoding="utf-8")
    errors = check_plan(thin)
    assert errors
    assert any(err.startswith("G_ADMIT") for err in errors)
    proc = subprocess.run(
        [PY, str(ADMIT), "--all", str(thin.relative_to(hold.parent))],
        cwd=hold.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "G_ADMIT" in proc.stdout


def test_v5_receipt_fails_when_invoked_and_the_run_file_is_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hold = _hold(tmp_path, "v5")
    monkeypatch.chdir(hold.parent)
    plan = hold / "plan.json"
    md = hold / "out.plan.md"
    receipt_path = hold / "out.section-receipt.json"
    _bound_plan(plan)
    rendered = subprocess.run(
        [
            PY,
            str(RENDERER),
            str(plan),
            "--execute-via=cursor-build",
            "--workspace",
            ".",
        ],
        cwd=hold.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    md.write_text(rendered.stdout, encoding="utf-8")
    receipt = build_receipt(plan, md, gar_invoked=True, gar_run_id="missing")
    receipt["status"] = "pass"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    errors = check_receipt(receipt_path)
    blob = "\n".join(errors)
    assert errors
    assert "G_GAR_UPSTREAM" in blob
    assert "run file" in blob


def test_v7_custom_out_receipt_is_refused(tmp_path: Path) -> None:
    hold = _hold(tmp_path, "v7")
    plan = hold / "plan.json"
    out = hold / "out.plan.md"
    plan.write_text("{}\n", encoding="utf-8")
    proc = subprocess.run(
        [
            PY,
            str(PIPELINE),
            "--plan-json",
            str(plan.relative_to(hold.parent)),
            "--execute-via",
            "cursor-build",
            "--workspace",
            str(hold.relative_to(hold.parent)),
            "--gar-run",
            str((hold / "missing-gar.json").relative_to(hold.parent)),
            "--out-md",
            str(out.relative_to(hold.parent)),
            "--out-receipt",
            str((hold / "custom-receipt.json").relative_to(hold.parent)),
        ],
        cwd=hold.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "--out-receipt" in proc.stderr
    assert not out.exists()


def test_v8_pipeline_clears_only_a_matching_latch(tmp_path: Path) -> None:
    hold = _hold(tmp_path, "v8")
    plan = hold / "plan.json"
    gar = hold / "gar-run.json"
    out = hold / "out.plan.md"
    hooks = REPO / "ops" / "hooks"
    sys.path.insert(0, str(hooks))
    import plan_kernel_gate

    latch = plan_kernel_gate.pipeline_required_path(hold.parent)
    _bound_plan(plan)
    _prefetch(hold)
    write_run(
        gar,
        governing_cause="the latch must clear only for the admitted plan",
        intervention="one pipeline is the only writer",
        evidence_paths=[EVIDENCE],
        run_id="v8",
    )
    plan_kernel_gate.write_pipeline_required(
        hold.parent, "other plan", str(hold.parent / "other.plan.md")
    )
    command = [
        PY,
        str(PIPELINE),
        "--plan-json",
        str(plan.relative_to(hold.parent)),
        "--execute-via",
        "cursor-build",
        "--workspace",
        str(hold.relative_to(hold.parent)),
        "--gar-run",
        str(gar.relative_to(hold.parent)),
        "--out-md",
        str(out.relative_to(hold.parent)),
    ]
    kept = subprocess.run(command, cwd=hold.parent, capture_output=True, text=True, check=False)
    assert kept.returncode == 0, kept.stderr + kept.stdout
    assert latch.is_file()
    plan_kernel_gate.write_pipeline_required(hold.parent, "this plan", str(out))
    cleared = subprocess.run(command, cwd=hold.parent, capture_output=True, text=True, check=False)
    assert cleared.returncode == 0, cleared.stderr + cleared.stdout
    assert not latch.is_file()


@pytest.mark.optional_consumer
def test_v6_renderer_default_stays_program_execution() -> None:
    proc = subprocess.run(
        [PY, str(RENDERER), str(FIXTURE)],
        cwd=FIXTURE.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "## Execute via @environment/program-execution" in proc.stdout


def test_v9_plan_written_through_a_symlink_out_of_the_checkout_warns(
    tmp_path: Path, capsys
) -> None:
    """`.cursor/plans` in a governance worktree links to the primary SSOT clone."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_plan_pipeline_v9", PIPELINE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    checkout = tmp_path / "checkout"
    elsewhere = tmp_path / "ssot" / "docs" / "plans"
    elsewhere.mkdir(parents=True)
    (checkout / ".cursor").mkdir(parents=True)
    (checkout / ".cursor" / "plans").symlink_to(elsewhere)
    (checkout / "docs" / "plans").mkdir(parents=True)

    module._warn_outside_checkout(checkout / ".cursor" / "plans" / "x.plan.md", checkout)
    err = capsys.readouterr().err
    assert "WARN: plan written outside this checkout" in err
    assert "docs/plans/<slug>.plan.md" in err

    module._warn_outside_checkout(checkout / "docs" / "plans" / "x.plan.md", checkout)
    assert capsys.readouterr().err == ""
