"""Capability-graph PR lifecycle: improve, preflight, soft-empty, gate receipt."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "ops" / "scripts"
L4 = ROOT / "ops" / "autonomy" / "l4_local.py"


def git_in(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _init_repo(tmp_path: Path, *, feature: bool = True) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git_in(repo, "init")
    git_in(repo, "config", "user.email", "test@example.com")
    git_in(repo, "config", "user.name", "test")
    (repo / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    (repo / "README.md").write_text("x\n", encoding="utf-8")
    git_in(repo, "add", ".gitignore", "README.md")
    git_in(repo, "commit", "-m", "init")
    git_in(repo, "branch", "-M", "main")
    git_in(repo, "branch", "origin-main")
    if feature:
        git_in(repo, "checkout", "-b", "feat/stack")
        (repo / "a.txt").write_text("a\n", encoding="utf-8")
        git_in(repo, "add", "a.txt")
        git_in(repo, "commit", "-m", "local work")
    return repo


def _run(
    args: list[str], *, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    merged = {**os.environ, **(env or {})}
    return subprocess.run(
        args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
        env=merged,
    )


def test_resolver_empty_fails_closed(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=False)
    proc = _run(
        ["bash", str(SCRIPTS / "resolve_changed_files.sh")],
        cwd=repo,
        env={"PR_BASE": "main", "WS": str(repo), "PR_ALLOW_EMPTY": "0"},
    )
    assert proc.returncode == 1
    assert "empty change set" in proc.stderr


def test_resolver_empty_soft_pass(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=False)
    proc = _run(
        ["bash", str(SCRIPTS / "resolve_changed_files.sh")],
        cwd=repo,
        env={"PR_BASE": "main", "WS": str(repo), "PR_ALLOW_EMPTY": "1"},
    )
    assert proc.returncode == 0
    assert proc.stdout.strip() == ""
    assert "SOURCE:empty" in proc.stderr


def test_preflight_fails_on_main(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=False)
    proc = _run(
        ["bash", str(SCRIPTS / "pr_preflight.sh"), str(repo)],
        cwd=repo,
        env={"PR_BASE": "main", "WS": str(repo), "L9_L4_LOCAL_AUTONOMY": "1"},
    )
    assert proc.returncode == 1
    assert "main" in proc.stderr or "main" in proc.stdout


def test_preflight_fails_without_l4(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    # Empty L9_AUTONOMY_STATE_DIR keeps L4 state inside this temp repo. Without
    # it the inherited developer value points at a shared directory, and this
    # brand-new repo — which never ran `begin` — inherited whichever release
    # some other checkout had authorized there. That is the same shared-state
    # defect the L4 gate itself was fixed for; pinning it here keeps the test
    # measuring pr_preflight.sh rather than the machine it runs on.
    proc = _run(
        ["bash", str(SCRIPTS / "pr_preflight.sh"), str(repo)],
        cwd=repo,
        env={
            "PR_BASE": "main",
            "WS": str(repo),
            "L9_L4_LOCAL_AUTONOMY": "1",
            "L9_AUTONOMY_STATE_DIR": "",
        },
    )
    assert proc.returncode == 1
    # GV2-02: the refusal names the release step as runnable Run: lines, one
    # call each, in order; the stale make improve step is gone.
    assert "authorize-release" in proc.stderr
    run_lines = [
        line.strip()[len("Run: ") :] for line in proc.stderr.splitlines() if "Run: " in line
    ]
    assert run_lines == [
        "python3 ops/autonomy/l4_local.py begin",
        "python3 ops/autonomy/l4_local.py authorize-release",
        "PR_REMEDIATE=0 make pr",
    ]
    assert "make improve" not in proc.stderr


def test_preflight_passes_after_authorize(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    # Empty L9_AUTONOMY_STATE_DIR keeps L4 state inside this temp repo, so the
    # authorize step and the preflight that reads it back agree on one location.
    # Inheriting the developer value put them in different places — writer and
    # reader resolve it independently — and the authorized release then looked
    # unauthorized. Same reason the other two lifecycle tests pin it.
    env = {
        "L9_L4_LOCAL_AUTONOMY": "1",
        "WS": str(repo),
        "PR_BASE": "main",
        "L9_AUTONOMY_STATE_DIR": "",
    }
    assert (
        _run(["python3", str(L4), "--workspace", str(repo), "begin"], cwd=repo, env=env).returncode
        == 0
    )
    assert (
        _run(
            ["python3", str(L4), "--workspace", str(repo), "authorize-release"],
            cwd=repo,
            env=env,
        ).returncode
        == 0
    )
    proc = _run(
        ["bash", str(SCRIPTS / "pr_preflight.sh"), str(repo)],
        cwd=repo,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK: pr-preflight" in proc.stdout


def test_improve_record_refused_without_phase(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    proc = _run(
        ["bash", str(SCRIPTS / "run_improve.sh")],
        cwd=repo,
        env={"WS": str(repo), "IMPROVE_RECORD": "1", "PR_BASE": "main"},
    )
    assert proc.returncode == 1
    assert "IMPROVE_RECORD refused" in proc.stderr


def test_improve_begin_then_record(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    # Empty L9_AUTONOMY_STATE_DIR pins L4 state to the in-worktree path this
    # test asserts. `_run` inherits os.environ, and a developer session sets
    # that variable (settings.template.json ships ~/.l9/autonomy), which puts
    # the receipt somewhere this test never looks — so the assertion below
    # failed on a correct tree purely because of the ambient environment.
    env = {
        "WS": str(repo),
        "PR_BASE": "main",
        "IMPROVE_RECORD": "0",
        "L9_AUTONOMY_STATE_DIR": "",
    }
    begin = _run(["bash", str(SCRIPTS / "run_improve.sh")], cwd=repo, env=env)
    assert begin.returncode == 0, begin.stderr
    assert "L9_AGENT_REQUIRED" in begin.stdout
    rec = _run(
        ["bash", str(SCRIPTS / "run_improve.sh")],
        cwd=repo,
        env={**env, "IMPROVE_RECORD": "1"},
    )
    assert rec.returncode == 0, rec.stderr
    receipt = json.loads((repo / ".l9" / "autonomy" / "l4-release-receipt.json").read_text())
    assert receipt["phase"] == "release_authorized"


def test_improve_migrates_a_retired_kernels_recorded_phase(tmp_path: Path) -> None:
    """A workspace left in the retired phase must still finish the two-step flow."""
    repo = _init_repo(tmp_path, feature=True)
    env = {
        "WS": str(repo),
        "PR_BASE": "main",
        "IMPROVE_RECORD": "0",
        "L9_AUTONOMY_STATE_DIR": "",
    }
    assert _run(["bash", str(SCRIPTS / "run_improve.sh")], cwd=repo, env=env).returncode == 0
    state_file = repo / ".l9" / "autonomy" / "l4-local-phase.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["phase"] = "kernels_recorded"
    state_file.write_text(json.dumps(state), encoding="utf-8")

    migrate = _run(["bash", str(SCRIPTS / "run_improve.sh")], cwd=repo, env=env)
    assert migrate.returncode == 0, migrate.stderr
    assert "retired phase 'kernels_recorded' migrated" in migrate.stdout
    assert json.loads(state_file.read_text(encoding="utf-8"))["phase"] == "executing"
    rec = _run(
        ["bash", str(SCRIPTS / "run_improve.sh")],
        cwd=repo,
        env={**env, "IMPROVE_RECORD": "1"},
    )
    assert rec.returncode == 0, rec.stderr


def test_gate_receipt_invalidates_on_tracked_deletion_leaving_bytes(tmp_path: Path) -> None:
    """git rm --cached leaves the bytes; the PASS receipt must not reuse.

    The publication candidate is now a deletion even though the worktree
    still has the same blob. Staging and an empty commit of unchanged
    tracked content must still reuse (PRESERVE-1).
    """
    repo = _init_repo(tmp_path, feature=True)
    paths, content = _state_digest(repo)
    receipt_dir = repo / ".l9" / "pr"
    receipt_dir.mkdir(parents=True)
    payload = {
        "schema": "l9.pr_gate_receipt.v2",
        "paths_digest": paths,
        "content_digest": content,
        "pr_base": "main",
    }
    (receipt_dir / "gate-receipt.json").write_text(
        json.dumps(payload) + "\n",
        encoding="utf-8",
    )
    git_in(repo, "add", "a.txt")
    git_in(repo, "commit", "--allow-empty", "-m", "no-op")
    assert _state_digest(repo) == (paths, content)
    reuse = _run(
        ["bash", str(SCRIPTS / "run_pr_gate.sh")],
        cwd=repo,
        env={"WS": str(repo), "PR_BASE": "main", "PR_LOCK_WAIT_S": "1"},
    )
    assert reuse.returncode == 0, reuse.stderr + reuse.stdout
    assert "receipt reuse" in reuse.stdout

    git_in(repo, "rm", "--cached", "a.txt")
    assert (repo / "a.txt").is_file()
    assert _state_digest(repo) != (paths, content)
    after = _run(
        ["bash", str(SCRIPTS / "run_pr_gate.sh")],
        cwd=repo,
        env={"WS": str(repo), "PR_BASE": "main", "PR_LOCK_WAIT_S": "1"},
    )
    assert "receipt reuse" not in after.stdout


def test_gate_receipt_skip_on_unchanged_state(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    paths, content = _state_digest(repo)
    receipt_dir = repo / ".l9" / "pr"
    receipt_dir.mkdir(parents=True)
    (receipt_dir / "gate-receipt.json").write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_receipt.v2",
                "paths_digest": paths,
                "content_digest": content,
                "pr_base": "main",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_gate.sh")],
        cwd=repo,
        env={"WS": str(repo), "PR_BASE": "main", "PR_LOCK_WAIT_S": "1"},
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "receipt reuse" in proc.stdout


def _state_digest(repo: Path, pr_base: str = "main") -> tuple[str, str]:
    """Ask the gate for its own digest instead of reimplementing it.

    This helper used to carry a shell copy of the algorithm. That duplication is
    what made the digest expensive to correct: every change had to be made twice,
    in two languages, and a drifting copy would let these tests pass while the
    real gate did something else. The digest now also covers the gate's own
    code, which a copy could not have known to include.
    """
    out = subprocess.check_output(
        ["bash", str(SCRIPTS / "run_pr_gate.sh"), "--print-state-digest"],
        cwd=str(repo),
        text=True,
        env={**os.environ, "WS": str(repo), "PR_BASE": pr_base},
    ).split()
    return out[0], out[1]


def test_gate_failure_receipt_refuses_second_full_gate(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    paths, content = _state_digest(repo)
    node = (
        "environment/program-execution/scripts/tests/test_run_campaign.py::"
        "RunCampaignTests::test_until_activate_from_memo"
    )
    receipt_dir = repo / ".l9" / "pr"
    receipt_dir.mkdir(parents=True)
    (receipt_dir / "gate-failure.json").write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                "paths_digest": paths,
                "content_digest": content,
                "pr_base": "main",
                "failed_nodes": [node],
                "failed_hooks": [],
                "recheck_command": f".venv/bin/pytest {node}",
                "message": "STOP LOOPING",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_gate.sh")],
        cwd=repo,
        env={"WS": str(repo), "PR_BASE": "main", "PR_LOCK_WAIT_S": "1"},
    )
    output = proc.stdout + proc.stderr
    assert proc.returncode == 2, output
    assert "STOP LOOPING" in output
    assert node in output
    assert "governance contract surface" not in output
    assert "===== test session starts" not in output


def test_gate_pass_receipt_wins_over_stale_failure(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    paths, content = _state_digest(repo)
    receipt_dir = repo / ".l9" / "pr"
    receipt_dir.mkdir(parents=True)
    payload = {"paths_digest": paths, "content_digest": content, "pr_base": "main"}
    (receipt_dir / "gate-receipt.json").write_text(
        json.dumps({"schema": "l9.pr_gate_receipt.v2", **payload}) + "\n",
        encoding="utf-8",
    )
    (receipt_dir / "gate-failure.json").write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                **payload,
                "failed_nodes": ["tests/x.py::test_x"],
                "failed_hooks": [],
                "recheck_command": "pytest tests/x.py::test_x",
                "message": "STOP LOOPING",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_gate.sh")],
        cwd=repo,
        env={"WS": str(repo), "PR_BASE": "main", "PR_LOCK_WAIT_S": "1"},
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "receipt reuse" in proc.stdout
    assert "STOP LOOPING" not in proc.stdout


def test_gate_failure_receipt_clears_when_digest_changes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    paths, content = _state_digest(repo)
    receipt_dir = repo / ".l9" / "pr"
    receipt_dir.mkdir(parents=True)
    (receipt_dir / "gate-failure.json").write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                "paths_digest": paths,
                "content_digest": content,
                "pr_base": "main",
                "failed_nodes": ["tests/x.py::test_x"],
                "failed_hooks": [],
                "recheck_command": "pytest tests/x.py::test_x",
                "message": "STOP LOOPING",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / "dirty.txt").write_text("changed\n", encoding="utf-8")
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_gate.sh")],
        cwd=repo,
        env={"WS": str(repo), "PR_BASE": "main", "PR_LOCK_WAIT_S": "1"},
    )
    output = proc.stdout + proc.stderr
    assert "FAIL receipt matches unchanged state" not in output
    assert proc.returncode != 2


def test_precommit_reuses_changed_file(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    listed = tmp_path / "changed.txt"
    listed.write_text("", encoding="utf-8")
    # CI Test Suite has no pre-commit CLI. Empty list must PASS without it.
    slim_path = "/usr/bin:/bin"
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)],
        cwd=repo,
        env={
            "WS": str(repo),
            "PR_BASE": "main",
            "PR_CHANGED_FILE": str(listed),
            "PATH": slim_path,
        },
    )
    assert proc.returncode == 0, proc.stderr
    assert "no changed files for pre-commit" in proc.stdout


def test_precommit_missing_binary_fails_after_files(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    listed = tmp_path / "changed.txt"
    listed.write_text("a.txt\n", encoding="utf-8")
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)],
        cwd=repo,
        env={
            "WS": str(repo),
            "PR_BASE": "main",
            "PR_CHANGED_FILE": str(listed),
            "PATH": "/usr/bin:/bin",
        },
    )
    assert proc.returncode == 1
    assert "INTERNAL publication-gate hook catalog" in proc.stderr
    assert "Do not run 'pre-commit install'" in proc.stderr


def test_gate_commit_writer_dirt_finishes_without_second_make_pr(tmp_path: Path) -> None:
    """make pr commits writer rewrites and continues; standalone precommit-repo still stops."""
    repo = _init_repo(tmp_path, feature=True)
    # Capture status BEFORE the dirty file is created (simulating gate start state)
    status_before_file = tmp_path / "status_before"
    status_before_file.write_text("", encoding="utf-8")  # empty = no prior dirt
    (repo / "a.txt").write_text("rewritten-by-ruff\n", encoding="utf-8")
    dirty = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "a.txt" in dirty
    src = (SCRIPTS / "run_pr_gate.sh").read_text(encoding="utf-8")
    start = src.find("_gate_commit_writer_dirt() {")
    end = src.find("\n_gate_run_precommit()")
    assert start != -1 and end != -1
    harness = (
        f'WS="{repo}"\nstatus_before="{status_before_file}"\n'
        + src[start:end]
        + "\n_gate_commit_writer_dirt\n"
    )
    proc = _run(["bash", "-c", harness], cwd=repo)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "committed" in proc.stdout
    clean = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert clean.strip() == ""
    log = subprocess.run(
        ["git", "-C", str(repo), "log", "-1", "--pretty=%s"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "make pr finishes once" in log


def test_precommit_repo_fails_closed_on_tracked_dirt(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, feature=True)
    (repo / "a.txt").write_text("dirty\n", encoding="utf-8")
    listed = tmp_path / "changed.txt"
    listed.write_text("a.txt\n", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "pre-commit"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    proc = _run(
        ["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)],
        cwd=repo,
        env={
            "WS": str(repo),
            "PR_BASE": "main",
            "PR_CHANGED_FILE": str(listed),
            "PATH": f"{bin_dir}:/usr/bin:/bin",
        },
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "tracked files dirty after precommit-repo" in proc.stdout
    assert "Do not auto-stage" in proc.stdout


def _pinned_ruff_consumer(
    tmp_path: Path, uv_body: str, *, pin_file: str = "requirements-dev.txt", pin_text: str = ""
) -> tuple[Path, Path, dict[str, str]]:
    """A consumer pinning ruff==0.16.0 with no .venv, a changed Python file, a
    logging pre-commit stub and a `uv` stub with the given behaviour."""
    repo = _init_repo(tmp_path, feature=True)
    (repo / pin_file).write_text(pin_text or "ruff==0.16.0\n", encoding="utf-8")
    (repo / "mod.py").write_text("x = 1\n", encoding="utf-8")
    git_in(repo, "add", pin_file, "mod.py")
    git_in(repo, "commit", "-m", "py")
    listed = tmp_path / "changed.txt"
    listed.write_text("mod.py\n", encoding="utf-8")
    calls = tmp_path / "calls.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "pre-commit").write_text(
        f'#!/bin/sh\necho "pre-commit $*" >> "{calls}"\nexit 0\n', encoding="utf-8"
    )
    (bin_dir / "uv").write_text(
        f'#!/bin/sh\necho "uv $*" >> "{calls}"\n{uv_body}\n', encoding="utf-8"
    )
    for name in ("pre-commit", "uv"):
        (bin_dir / name).chmod(0o755)
    env = {
        "WS": str(repo),
        "PR_BASE": "main",
        "PR_CHANGED_FILE": str(listed),
        "PR_PRECOMMIT_STAGE": "writers",
        "PR_PRECOMMIT_DEFER_DIRTY_STOP": "1",
        "PATH": f"{bin_dir}:/usr/bin:/bin",
    }
    return repo, calls, env


def test_a_consumer_ruff_pin_is_honoured_not_replaced_by_governance_ruff(
    tmp_path: Path,
) -> None:
    """CG-05: with no consumer .venv the writer fell back to governance ruff
    0.16.1 against a repository pinning 0.16.0. The pinned version must run."""
    uv_ok = 'case "$*" in *"--version"*) echo "ruff 0.16.0" ;; esac\nexit 0'
    repo, calls, env = _pinned_ruff_consumer(tmp_path, uv_ok)
    proc = _run(["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)], cwd=repo, env=env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    log = calls.read_text(encoding="utf-8")
    assert "uv tool run --from ruff==0.16.0 ruff check --fix" in log, log
    assert "uv tool run --from ruff==0.16.0 ruff format" in log, log
    assert ".venv/bin/ruff" not in proc.stdout


@pytest.mark.parametrize(
    "pyproject",
    [
        '[project]\nname = "c"\n[project.optional-dependencies]\ndev = ["ruff==0.16.0"]\n',
        '[dependency-groups]\nlint = [{include-group = "base"}, "ruff == 0.16.0"]\nbase = []\n',
    ],
    ids=["pep621-extra", "pep735-group"],
)
def test_a_ruff_pin_declared_as_a_dependency_is_honoured(tmp_path: Path, pyproject: str) -> None:
    """A pin that lives only in pyproject's dependency declarations is still the
    consumer's pin; reading only [tool.ruff] required-version fell through to
    governance ruff for these layouts."""
    uv_ok = 'case "$*" in *"--version"*) echo "ruff 0.16.0" ;; esac\nexit 0'
    repo, calls, env = _pinned_ruff_consumer(
        tmp_path, uv_ok, pin_file="pyproject.toml", pin_text=pyproject
    )
    proc = _run(["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)], cwd=repo, env=env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "uv tool run --from ruff==0.16.0 ruff check --fix" in calls.read_text(encoding="utf-8")


def test_an_unavailable_pinned_ruff_stops_before_any_writer(tmp_path: Path) -> None:
    """A missing pinned toolchain is a named prerequisite, not a substitution,
    and it is reported before any writer hook touches the tree."""
    repo, calls, env = _pinned_ruff_consumer(tmp_path, "exit 1")
    proc = _run(["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)], cwd=repo, env=env)
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "TOOLCHAIN_UNAVAILABLE ruff==0.16.0" in proc.stdout + proc.stderr
    log = calls.read_text(encoding="utf-8") if calls.exists() else ""
    assert "pre-commit run" not in log, log


def test_pr_direct_gate_does_not_double_run_precommit_repo() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    publish = (ROOT / "ops" / "make" / "publish.mk").read_text(encoding="utf-8")
    maintenance = (ROOT / "ops" / "make" / "maintenance.mk").read_text(encoding="utf-8")
    assert "pr-check:" not in makefile
    assert "pr-check:" not in publish
    assert "pr: precommit-repo" not in publish
    assert "push: precommit-repo backup" in maintenance
    assert "push: precommit backup" not in maintenance


def test_pr_full_owns_corpus_validators() -> None:
    publish = (ROOT / "ops" / "make" / "publish.mk").read_text(encoding="utf-8")
    assert "pr-full: capability-contract-validate" in publish
    for name in (
        "validate_legacy_doctrine_residue.py",
        "validate_workflow_action_pins.py",
        "validate_governance_contract_surface.py",
        "validate_git_denial_residue.py",
    ):
        assert name in publish


def test_precommit_writers_run_before_locked_ruff_and_no_kernel() -> None:
    """Deterministic preparation, then a separate reader wave; no kernel latch."""
    precommit = (ROOT / "ops" / "scripts" / "run_pr_precommit.sh").read_text(encoding="utf-8")
    assert "kernel_gate.py" not in precommit
    assert "_run_kernel" not in precommit
    readers_branch = precommit.find('if [[ "$STAGE" == "readers" ]]; then')
    reader_hooks = precommit.find('_run_hooks "$_READER_SKIP"')
    writer_hooks = precommit.find('_run_hooks "$_WRITER_SKIP"')
    locked_ruff = precommit.find("_run_locked_ruff_writer || exit $?")
    assert -1 not in (readers_branch, reader_hooks, writer_hooks, locked_ruff)
    # The reader invocation exits inside its own branch, before any writer runs.
    assert readers_branch < reader_hooks < writer_hooks < locked_ruff
    assert precommit.find('echo "OK: precommit readers clean"', reader_hooks) < writer_hooks


def test_precommit_skip_lists_are_disjoint() -> None:
    precommit = (ROOT / "ops" / "scripts" / "run_pr_precommit.sh").read_text(encoding="utf-8")
    configured = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    skipped = precommit.split("_CORPUS_SKIP=", 1)[1].split("\n", 1)[0]
    for hook in (
        "repo-hygiene",
        "legacy-doctrine-residue",
        "rules-check",
        "skills-check",
    ):
        assert f"id: {hook}" in configured
        assert hook not in skipped
    assert "_WRITER_SKIP=" in precommit
    assert "_READER_SKIP=" in precommit
    # Pass membership is read from each hook's declared mode, not re-listed.
    assert "precommit-hook-contract.json" in precommit
    assert "IFS= read -r _READER_HOOKS" in precommit
    assert "IFS= read -r _WRITER_HOOKS" in precommit
    contract = json.loads(
        (ROOT / "ops" / "config" / "precommit-hook-contract.json").read_text(encoding="utf-8")
    )["hooks"]
    reader_hooks = {h for h, e in contract.items() if e["mode"] == "read_only"}
    writer_hooks = {h for h, e in contract.items() if e["mode"] == "writer"}
    assert reader_hooks and writer_hooks
    assert not reader_hooks & writer_hooks
    assert reader_hooks | writer_hooks == set(contract)


def test_gate_domain_gates_corpus_validators() -> None:
    gate = (ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text(encoding="utf-8")
    assert "=== governance contract surface (always-run) ===" not in gate
    assert "domain-gated" in gate
    assert "validate_capability_contract.py" in gate
    assert "make pr-full owns corpus" in gate


def test_gate_does_not_rerun_ruff() -> None:
    gate = (ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text(encoding="utf-8")
    precommit = (ROOT / "ops" / "scripts" / "run_pr_precommit.sh").read_text(encoding="utf-8")
    assert "--- ruff (changed Python) ---" not in gate
    assert "--- lint-ruff (changed Python) ---" not in precommit
    assert precommit.count("--- ruff (locked writer) ---") == 1
    assert "ruff,ruff-format" in precommit
    assert "check --fix" in precommit
    assert "quiescing and retrying pre-commit once" not in gate
    assert "PR_PRECOMMIT_STAGE=writers" in gate or 'PR_PRECOMMIT_STAGE="$stage"' in gate
    assert gate.count('git status --porcelain >"$status_before"') == 1


def test_early_overlap_is_pr_goal_only() -> None:
    gate = (ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text(encoding="utf-8")
    open_pr = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    publish = (ROOT / "ops" / "make" / "publish.mk").read_text(encoding="utf-8")
    assert "pr: export PR_EARLY_OVERLAP = 1" in publish
    assert "PR_EARLY_OVERLAP:-0" in gate
    assert "--reuse-receipt" in open_pr
    assert "l4-preflight.json" in open_pr
    assert "check-remote" in open_pr
    assert "L4 preflight receipt reused" in open_pr
    early = gate.find("--- early overlap")
    wave = gate.find("=== reader wave")
    assert early != -1 and wave != -1
    assert early < wave
    assert gate.find("FAIL: early overlap blocked publish") < wave


def test_gate_hard_stop_precedes_pytest() -> None:
    gate = (ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text(encoding="utf-8")
    dirt = gate.find("Do not rebase status_before over that dirt")
    pytest_at = gate.find("--- pytest ---")
    wave = gate.find("=== reader wave")
    assert dirt != -1
    assert pytest_at != -1
    assert dirt < pytest_at
    assert dirt < wave
    assert "unset PR_OVERLAP PR_OVERLAP_TELEMETRY PR_STACK PR_REMEDIATE" in gate
    assert "quiescing and retrying pre-commit once" not in gate
    assert 'source "$SCRIPT_DIR/lib/resolve_pr_stack.sh"' in gate
    heal_at = gate.find("=== generated heal (serialized writer) ===")
    wave_at = gate.find("=== reader wave")
    assert heal_at != -1 and wave_at != -1
    assert heal_at < wave_at
    assert "_wave_start sync " not in gate
    heal_block = gate[heal_at:wave_at]
    assert "_gate_run_projection_heal" in heal_block
    assert '_gate_classify_dirtiness "generated-heal"' in heal_block
    assert (
        "FAIL: tracked files dirty after generated heal — commit the rewrite, then re-run make pr."
        not in heal_block
    )
    fn_at = gate.find("_gate_run_projection_heal() {")
    assert fn_at != -1 and fn_at < heal_at
    assert "--check --quiet --no-receipt" not in gate[fn_at:heal_at]
    assert "PR_PRECOMMIT_DEFER_DIRTY_STOP=1" in gate
    assert "_gate_commit_writer_dirt" in gate
    assert "committing rewrites and continuing this make pr" in gate
    assert "OK: skip root-file protection (no root-level path in change set)" in gate
    assert "OK: skip local-activation --check (healed this run)" in gate
    assert "OK: skip wiring (isolate/ssot_checkout; wiring sources unchanged)" in gate


def test_velocity_precommit_runs_commit_verification_contract() -> None:
    text = (ROOT / "ops" / "scripts" / "run_pr_precommit.sh").read_text(encoding="utf-8")
    skipped = text.split("_CORPUS_SKIP=", 1)[1].split("\n", 1)[0]
    assert "commit-verification-contract" not in skipped
    assert "lint-pipeline" not in skipped
    for hook in (
        "repo-hygiene",
        "legacy-doctrine-residue",
        "rules-check",
        "skills-check",
    ):
        assert hook not in skipped
    for hook in ("sync-generated-artifacts", "symlinks-check", "ruff", "ruff-format"):
        assert hook in skipped


def test_workflow_action_pins() -> None:
    proc = _run(
        ["python3", str(SCRIPTS / "validate_workflow_action_pins.py")],
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_gate_code_change_invalidates_the_receipt(tmp_path: Path) -> None:
    """A receipt must not survive a change to the gate that issued it.

    The digest hashed the workspace tree. When $WS is a linked worktree the gate
    runs from $GOV_ROOT, a different checkout, so editing run_pr_gate.sh left the
    digest identical and the previous version's verdict was reused against the
    new one. Validating a gate fix then required deleting the receipt by hand.

    Isolated on a copied gate tree so the real repository is never mutated:
    GOV_ROOT is derived as <script dir>/../.., which makes the copy authoritative.
    """
    gov = tmp_path / "gov"
    (gov / "ops").mkdir(parents=True)
    shutil.copytree(SCRIPTS, gov / "ops" / "scripts")
    shutil.copytree(ROOT / "ops" / "config", gov / "ops" / "config")
    gate = gov / "ops" / "scripts" / "run_pr_gate.sh"

    repo = _init_repo(tmp_path, feature=True)

    def digest() -> list[str]:
        return subprocess.check_output(
            ["bash", str(gate), "--print-state-digest"],
            cwd=str(repo),
            text=True,
            env={**os.environ, "WS": str(repo), "PR_BASE": "main"},
        ).split()

    before = digest()
    target = gov / "ops" / "scripts" / "run_python_test_suites.py"
    target.write_text(target.read_text(encoding="utf-8") + "\n# behaviour change\n", "utf-8")
    after = digest()

    assert before[0] == after[0], "workspace paths did not change"
    assert before[1] != after[1], "gate-code change must change the content digest"
    assert before[2] == after[2] == "main"


def test_baseline_ratchet_caller_is_absent() -> None:
    assert not (ROOT / ".github" / "workflows" / "baseline-ratchet-caller.yml").exists()
    assert not (ROOT / ".l9" / "baselines" / "test-quarantine.yml").exists()


def test_open_pr_after_gate_handles_landed_pr() -> None:
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    # A landed PR found by head-branch lookup can never carry new branch
    # commits. REST returns the state lowercase ("open"/"closed"), so the
    # keeper branch matches case-insensitively and never clears an
    # actually-open PR.
    assert 'case "$pr_state" in' in script
    assert "open | OPEN) ;;" in script
    # merged_at distinguishes the two landed outcomes: a MERGED PR means the
    # branch name is spent (AGENTS.md §17 reused_after_merge) and the gate
    # fails with move-to-a-new-branch instructions; only a closed-but-unmerged
    # PR falls through to fresh PR creation.
    assert '[.state, (.merged_at // "")] | @tsv' in script
    assert "never reused after its PR merges" in script
    assert "closed, not merged" in script
    assert "opening a new PR" in script


def test_open_pr_composer_skips_root_protect_without_workspace_config() -> None:
    """Consumer workspaces do not ship the governance root-protect policy.

    run_pr_gate.sh already skips when WS lacks ops/config/root-file-protection.json.
    The composer used to invoke validate_root_file_protection.py anyway, fail
    closed, and abort after a successful push. Both compose and reopen paths
    must use the same config-existence guard as the gate.
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    gate = (SCRIPTS / "run_pr_gate.sh").read_text(encoding="utf-8")
    assert '-f "$WS/ops/config/root-file-protection.json"' in gate
    compose = script[script.index("_compose_title_and_body() {") :]
    compose = compose[: compose.index('if [[ -z "$pr_url" || -z "$pr_number" ]]; then')]
    assert '[[ -f "$_root_protect_py" && -f "$_root_protect_cfg" ]]' in compose
    assert "skip additive_only measurement" in compose
    reopen = script[script.index('echo "PR already open: $pr_url"') :]
    reopen = reopen[: reopen.index("_pr_summary_py=")]
    assert '-f "$WS/ops/config/root-file-protection.json"' in reopen


def test_open_pr_after_gate_refreshes_only_machine_owned_regions() -> None:
    """An already-open PR gets its measured regions recomposed, and nothing else.

    #602 kept a stale description because the already-open path pushed and
    stopped. The fix that followed recomposed the whole title and body, which
    also erased every reviewer edit on each push. Now the composer refreshes
    only the machine-owned regions of the body it reads back; the title is
    never PATCHed, and an unchanged body is not PATCHed at all.
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    # One composer for both paths: the title never comes from a second git log.
    assert "_compose_title_and_body\n" in script
    assert "_compose_title_and_body --refresh\n" in script
    assert "git log \"${PR_BASE}..HEAD\" --format='%s'" not in script
    assert "--print-title" in script
    reopen = script[script.index('echo "PR already open: $pr_url"') :]
    reopen = reopen[: reopen.index("_pr_summary_py=")]
    # The composer reads the open body and decides; the shell keys on its status.
    read_at = reopen.index('--jq .body \\\n        >"$WS/.l9/pr/open-pr-body.md"')
    edit_at = reopen.index('gh api --method PATCH "repos/${owner}/${name}/pulls/${pr_number}"')
    assert read_at < edit_at
    assert reopen.index("updated|migrated)") < edit_at, "only a changed body is PATCHed"
    assert "unchanged)" in reopen and "unmanaged)" in reopen
    assert 'json.dump({"body": body}, handle)' in reopen, "the title is never rewritten"
    assert '"title"' not in reopen
    assert "gh pr edit " not in reopen, "the refresh must not reach GraphQL-backed gh pr"
    # A refresh failure is reported, never fatal: the push already happened.
    assert "could not refresh the PR body" in reopen
    # The human-authored WARN survives for bodies we do not own.
    assert "but its body predates them and lacks" in reopen
    assert '"$_refreshed" -eq 0' in reopen


def test_author_intent_reaches_title_and_body_and_retitles_only_from_intent() -> None:
    """The author's .l9/pr/pr-intent.json is the one sanctioned prose input.

    Both compose calls (title and body) receive it when it exists, so a fresh
    PR opens with the author's title, Problem and Reviewer focus. On an
    already-open PR the title is PATCHed only from `--print-intent-title`
    (empty unless the intent names this head) and only when it differs, never
    from a commit subject: a reviewer's title survives every push that carries
    no intent (EIE PR #259 governance handoff).
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    compose = script[script.index("_compose_title_and_body() {") :]
    compose = compose[: compose.index('if [[ -z "$pr_url" || -z "$pr_number" ]]; then')]
    assert '_intent_args=(--intent-file "$WS/.l9/pr/pr-intent.json")' in compose
    assert compose.count('${_intent_args[@]+"${_intent_args[@]}"}') == 2
    reopen = script[script.index('echo "PR already open: $pr_url"') :]
    reopen = reopen[: reopen.index("_pr_summary_py=")]
    retitle_at = reopen.index('-f title="$_intent_title"')
    guard = reopen.rfind(
        'if [[ -n "$_intent_title" && "$_intent_title" != "$_open_title" ]]', 0, retitle_at
    )
    assert guard != -1
    source = reopen.rfind("--print-intent-title", 0, guard)
    assert source != -1 and "--print-title" not in reopen[source:retitle_at].replace(
        "--print-intent-title", ""
    )
    assert "gh pr edit " not in reopen


def test_a_refresh_after_the_push_never_aborts_make_pr() -> None:
    """Codex/Copilot on #720: the refresh runs after the push, so a create-time
    `exit 1` reached from it reported a published PR as failed and skipped the
    summary and subscribe steps. An unmanaged (person-authored) body is not
    validated at all; every other refresh failure becomes a WARN and leaves the
    open body untouched. The create path still fails closed.
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    compose = script[script.index("_compose_title_and_body() {") :]
    compose = compose[: compose.index('if [[ -z "$pr_url" || -z "$pr_number" ]]; then')]
    assert '[[ "${1:-}" == "--refresh" ]] && _compose_refresh=1' in compose
    # Each fatal exit inside the compose function that a refresh can reach is
    # preceded by its refresh guard.
    for fatal in (
        "could not measure additive_only root files",
        "could not compose the PR body",
        "composed PR body does not satisfy the protected-root contract",
    ):
        at = compose.index(fatal)
        guard = compose.rfind('if [[ "$_compose_refresh" -eq 1 ]]; then', 0, at)
        assert guard != -1 and "_refresh_blocked=" in compose[guard:at], fatal
    # An unmanaged body returns before the protected-root check runs on it.
    unmanaged = compose.index('"status": "unmanaged"')
    assert unmanaged < compose.index("--require-pr-body")
    reopen = script[script.index('echo "PR already open: $pr_url"') :]
    reopen = reopen[: reopen.index("_pr_summary_py=")]
    assert "blocked)" in reopen
    assert "the PR body was not refreshed: $_refresh_blocked" in reopen


def test_open_pr_after_gate_composes_only_from_the_canonical_org_template() -> None:
    """A consumer-local or governance-checkout copy never chooses the schema.

    The publisher used to prefer the workspace's own template, then an unpinned
    org fetch, then the governance fork. Template resolution now belongs to the
    composer (one exact <owner>/.github commit, fail closed), so the shell must
    not name a template file at all.
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    compose = script[script.index("_compose_title_and_body() {") :]
    compose = compose[: compose.index('if [[ -z "$pr_url" || -z "$pr_number" ]]; then')]
    assert '--org-owner "$owner" --repo-name "$name"' in compose
    assert "--template" not in compose
    assert '"$WS/.github/pull_request_template.md"' not in compose
    assert '"$GOV_ROOT/.github/pull_request_template.md"' not in compose
    assert "org-pull_request_template.md" not in script
    assert "could not compose the PR body" in compose


def test_open_pr_after_gate_remediates_defaults_to_one() -> None:
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    assert 'PR_REMEDIATE="${PR_REMEDIATE:-1}"' in script
    assert 'PR_REMEDIATE="${PR_REMEDIATE:-0}"' not in script


def test_the_org_template_is_proven_before_the_branch_is_pushed() -> None:
    """CG-06: the template was first read after a successful push, so an
    unreadable one left a pushed branch with no PR. The proof, owner/name and
    the open-PR lookup it depends on now all come before the push call, and the
    proof applies only when a PR will be created (a refresh stays non-fatal)."""
    script = (ROOT / "ops" / "scripts" / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    push_call = script.index("\n_push_with_bounded_recover\n")
    helper = script[script.index("_prove_template() {") :]
    helper = helper[: helper.index("\n}\n")]
    assert "--check-template" in helper and "branch NOT pushed" in helper
    required = script.index("_template_required=1")
    proof = script.index("_prove_template || exit 1")
    assert script.index('repo="$(resolve_repo_slug)"') < required < proof < push_call
    assert script.index('pr_url="$(gh_graphql pr view --json url -q .url || true)"') < required
    guard = script.rindex("\nif [[", 0, required)
    assert '-z "$pr_url" || -z "$pr_number"' in script[guard:required]
    assert "; nothing was sent" not in script
    # A recovery merge moves HEAD before the retry push; the proof repeats there.
    recover = script[script.index("_push_with_bounded_recover() {") :]
    recover = recover[: recover.index("_push_with_bounded_recover\n")]
    reattest_at = recover.index('_reattest_recovered_head "$prior_head" || return 1')
    reprove_at = recover.index("_prove_template || return 1")
    assert reattest_at < reprove_at < recover.index("attempt=$((attempt + 1))")


def test_push_recovery_reattests_before_the_retry_push() -> None:
    """Audit R3: a recovery merge moves HEAD; the retry must not publish it unattested.

    The bounded-recover loop records the HEAD it is about to move, and between
    the recovery commit(s) and the next `git push` it re-runs the local PR gate
    on the merged tree and re-binds the L4 receipt with `extend-release` (which
    refuses unless the attested sha is an ancestor of the new HEAD). A failure
    in either returns before the loop can push.
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    recover = script[script.index("_push_with_bounded_recover() {") :]
    recover = recover[: recover.index("_push_with_bounded_recover\n")]
    assert 'prior_head="$(git rev-parse HEAD)"' in recover
    reattest_at = recover.index('_reattest_recovered_head "$prior_head" || return 1')
    assert recover.index("git merge --no-edit") < reattest_at
    assert reattest_at < recover.index("attempt=$((attempt + 1))")
    helper = script[
        script.index("_reattest_recovered_head() {") : script.index(
            "_push_with_bounded_recover() {"
        )
    ]
    assert "run_pr_gate.sh" in helper
    assert "extend-release" in helper and '--from-head "$prior"' in helper
    assert "check-remote" in helper
    assert helper.index("run_pr_gate.sh") < helper.index("extend-release")
    # A HEAD that did not move needs no re-attestation.
    assert 'if [[ "$now" == "$prior" ]]; then' in helper


def test_open_pr_after_gate_subscribes_via_graphql() -> None:
    """PUT issues/{n}/subscription 404s. GraphQL updateSubscription is live."""
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    helper = (SCRIPTS / "lib" / "gh_subscribe_pr.sh").read_text(encoding="utf-8")
    assert "gh_subscribe_pr.sh" in script
    assert "gh_subscribe_pr " in script
    assert '-X PUT "repos/${owner}/${name}/issues/${pr_number}/subscription"' not in script
    assert "updateSubscription" in helper
    assert '-X PUT "repos/' not in helper


def test_a_swarm_child_owns_its_pr_without_a_remediation_marker(
    tmp_path: Path,
) -> None:
    """governance/cto-mode/MODE.yaml OWN YOUR PR (protocol v2): the publisher remediates.

    A registered child subscribes to the PR it published, like any session, and is told it
    owns the PR until it is ready to merge. It gets no remediation handoff marker, because
    it remediates in its own session instead of handing off to a subagent.
    """
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    probe = script.index('ops/autonomy/session_role.py" status')
    assert probe < script.index('gh_subscribe_pr "$owner"')
    assert probe < script.index("=== L9_AGENT_REQUIRED ===")
    assert "subscribe: skipped" not in script
    child = script[script.index('elif [[ "$_swarm_child" == "1" ]]; then') :]
    assert child.index("CTO-STATUS: ready-to-merge") < child.index("\nfi\n")
    assert "PR_REMEDIATE=0" in script[probe : script.index('gh_subscribe_pr "$owner"')]

    # The probe the script runs: exit 0 only for a registered child.
    role = Path(__file__).resolve().parents[3] / "ops" / "autonomy" / "session_role.py"
    env = {**os.environ, "L9_SESSION_ROLE_DIR": str(tmp_path), "CLAUDE_CODE_SESSION_ID": "s1"}
    env.pop("CURSOR_SESSION_ID", None)
    status = [sys.executable, str(role), "status"]
    assert subprocess.run(status, env=env, capture_output=True, check=False).returncode == 1
    register = [sys.executable, str(role), "register-child", "--cto-session", "session_cto"]
    subprocess.run(register, env=env, capture_output=True, check=True)
    assert subprocess.run(status, env=env, capture_output=True, check=False).returncode == 0


def _gate_function(gate: str, name: str) -> str:
    start = gate.index(f"{name}() {{")
    end = gate.index("\n}\n", start) + 3
    return gate[start:end]


def test_generated_heal_skips_consumer_workspace_with_skills_dir(tmp_path: Path) -> None:
    """A consumer repo touching its own skills/ must not run the governance heal.

    The heal requires skills/AUTONOMY_MANIFEST.yaml, which only exists in a
    governance checkout; before the guard, make pr failed with
    "[Errno 2] No such file or directory: .../skills/AUTONOMY_MANIFEST.yaml".
    """
    gate = (SCRIPTS / "run_pr_gate.sh").read_text(encoding="utf-8")
    ws = tmp_path / "consumer"
    (ws / "skills" / "demo").mkdir(parents=True)
    (ws / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\n", encoding="utf-8")
    changed = tmp_path / "changed.txt"
    changed.write_text("skills/demo/SKILL.md\n", encoding="utf-8")
    fake_gov = tmp_path / "gov"
    (fake_gov / "ops" / "scripts").mkdir(parents=True)
    (fake_gov / "ops" / "scripts" / "sync_generated_artifacts.py").write_text(
        "import sys\nprint('HEAL RAN')\nsys.exit(1)\n", encoding="utf-8"
    )
    script = "\n".join(
        [
            _gate_function(gate, "_generated_sources_changed"),
            _gate_function(gate, "_gate_run_sync"),
            "_gate_run_sync",
        ]
    )
    env = {**os.environ, "WS": str(ws), "GOV_ROOT": str(fake_gov), "changed_file": str(changed)}

    proc = subprocess.run(
        ["bash", "-c", script], env=env, capture_output=True, text=True, check=False
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "OK: skip generated heal (no skills/AUTONOMY_MANIFEST.yaml" in proc.stdout
    assert "HEAL RAN" not in proc.stdout

    # A governance checkout (manifest present) still runs the heal.
    (ws / "skills" / "AUTONOMY_MANIFEST.yaml").write_text("tiers: {}\n", encoding="utf-8")
    proc = subprocess.run(
        ["bash", "-c", script], env=env, capture_output=True, text=True, check=False
    )
    assert "HEAL RAN" in proc.stdout


def _recover_harness(tmp_path: Path, *, pr_number: str, conflict: bool) -> tuple[int, str, Path]:
    """Run the real _push_with_bounded_recover against a bare remote (#935)."""
    script = (SCRIPTS / "open_pr_after_gate.sh").read_text(encoding="utf-8")
    body = script[script.index("_push_with_bounded_recover() {") :]
    body = body[: body.index("\n}\n") + 3]
    remote, work = tmp_path / "remote.git", tmp_path / "work"

    def git(*args: str, cwd: Path = work) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(work)], check=True, capture_output=True)
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    (work / "f.txt").write_text("base\n", encoding="utf-8")
    git("add", "f.txt")
    git("commit", "-qm", "base")
    git("push", "-q", "origin", "HEAD:main")
    # The remote 'feat' is a spent branch: history main never took (squash-merged).
    git("checkout", "-qb", "feat")
    (work / "f.txt").write_text("old feat\n" if conflict else "base\n", encoding="utf-8")
    (work / "old.txt").write_text("already merged\n", encoding="utf-8")
    git("add", "f.txt", "old.txt")
    git("commit", "-qm", "old feat")
    git("push", "-q", "origin", "feat")
    git("reset", "-q", "--hard", "main")
    (work / "f.txt").write_text("new work\n" if conflict else "base\n", encoding="utf-8")
    (work / "new.txt").write_text("new\n", encoding="utf-8")
    git("add", "f.txt", "new.txt")
    git("commit", "-qm", "new work")
    # SCRIPT_DIR points at a scripts/ dir whose ../autonomy/first_publication_gate.py is
    # an admitting stand-in (FOOTPRINT-1616): this harness is about recovery, not about
    # what the gate decides.
    stub = tmp_path / "gov-stub"
    (stub / "scripts").mkdir(parents=True)
    (stub / "autonomy").mkdir()
    for entry in (ROOT / "ops" / "autonomy").iterdir():
        if entry.name != "first_publication_gate.py":
            (stub / "autonomy" / entry.name).symlink_to(entry)
    (stub / "autonomy" / "first_publication_gate.py").write_text(
        "import json\nimport sys\nprint(json.dumps({'allowed': True}))\nsys.exit(0)\n",
        encoding="utf-8",
    )
    harness = (
        "set -u\n"
        f'WS="{work}"; GOV_ROOT="{ROOT}"; SCRIPT_DIR="{stub}/scripts"; BASE_REF=main; '
        f'branch=feat; pr_number="{pr_number}"\n'
        'fetch_origin_branch() { git fetch -q origin "+refs/heads/$2:refs/remotes/origin/$2"; }\n'
        "_reattest_recovered_head() { return 0; }\n_prove_template() { return 0; }\n"
        f"{body}\n_push_with_bounded_recover\n"
    )
    proc = subprocess.run(
        ["bash", "-c", harness], cwd=work, capture_output=True, text=True, check=False
    )
    return proc.returncode, proc.stdout + proc.stderr, work


def test_push_recovery_never_merges_a_spent_remote_branch(tmp_path: Path) -> None:
    """#935: no open PR means origin/<branch> is a spent name; it is never merged in."""
    code, out, work = _recover_harness(tmp_path, pr_number="", conflict=False)
    assert code == 1, out
    assert "branch name is spent" in out
    assert not (work / "old.txt").exists(), "already-merged history leaked into the branch"
    log = subprocess.run(
        ["git", "log", "--format=%s"], cwd=work, capture_output=True, text=True, check=True
    ).stdout
    assert "old feat" not in log


def test_push_recovery_aborts_a_conflicted_merge(tmp_path: Path) -> None:
    """#935: a recovery merge that conflicts leaves a clean tree, not a half-merge."""
    code, out, work = _recover_harness(tmp_path, pr_number="983", conflict=True)
    assert code == 1, out
    assert "merge aborted" in out
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=work, capture_output=True, text=True, check=True
    ).stdout
    assert status == ""
    assert not (work / ".git" / "MERGE_HEAD").exists()
