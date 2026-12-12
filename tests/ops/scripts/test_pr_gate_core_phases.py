"""`make pr` runs the workspace's own Core phases before publishing (PREPUB-PARITY).

Core runs a consumer's repository execution contract (.l9/repo-workflow.json,
l9.repo-execution/v2) on every pull request: setup, validate, check, then test-fast
(make-v2) or test (make-v1), through the consumer's generated facade, stopping at the
first failure. A replay of 25 first-run-red Cursor-Governance PRs found 13 that those
phases would have caught locally (lane spec
docs/campaigns/cg-consolidation-12-11/lanes/PREPUB-PARITY.md). These tests execute the
gate's own core-phases block against a throwaway workspace whose Makefile records the
phases it is asked to run, and pin where the stage sits in the gate, the repair guard
before a second repair publish, and the first-pass-yield measurement.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
GATE = REPO / "ops" / "scripts" / "run_pr_gate.sh"
OPEN_PR = REPO / "ops" / "scripts" / "open_pr_after_gate.sh"
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import pr_board  # noqa: E402

V2 = ["setup", "validate", "check", "test-fast"]
V1 = ["setup", "validate", "check", "test"]


def _block() -> str:
    text = GATE.read_text(encoding="utf-8")
    return text[text.index("# >>> core-phases") : text.index("# <<< core-phases")]


def _workspace(tmp_path: Path, facade: str | None, fail: str = "") -> Path:
    ws = tmp_path / "ws"
    (ws / ".l9").mkdir(parents=True)
    log = ws / "phases.log"
    recipes = []
    for phase in (*V1, "test-fast"):
        line = f'\techo {phase} >> "{log}"; echo "MAKEFLAGS=[$$MAKEFLAGS]" >> "{log}"'
        if phase == fail:
            line += "; exit 7"
        recipes.append(f"{phase}:\n{line}\n")
    (ws / "Makefile").write_text("\n".join(recipes), encoding="utf-8")
    if facade is not None:
        contract = {"schema": "l9.repo-execution/v2", "facade": facade}
        (ws / ".l9" / "repo-workflow.json").write_text(json.dumps(contract), encoding="utf-8")
    return ws


def _run(ws: Path, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    script = "\n".join(
        [
            "set -euo pipefail",
            f'WS="{ws}"',
            "_now_ms() { echo 0; }",
            _block(),
            "_gate_run_core_phases",
        ]
    )
    env = {"PATH": "/usr/bin:/bin", **(env_extra or {})}
    return subprocess.run(
        ["bash", "-c", script], capture_output=True, text=True, check=False, env=env
    )


def _phases(ws: Path) -> list[str]:
    log = ws / "phases.log"
    if not log.exists():
        return []
    return [line for line in log.read_text().splitlines() if not line.startswith("MAKEFLAGS=")]


def test_a_workspace_without_the_contract_is_not_gated(tmp_path: Path) -> None:
    ws = _workspace(tmp_path, None)
    proc = _run(ws)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "skip core phases" in proc.stdout
    assert _phases(ws) == []


@pytest.mark.parametrize(("facade", "phases"), [("make-v2", V2), ("make-v1", V1)])
def test_the_declared_phases_run_in_cores_order(
    tmp_path: Path, facade: str, phases: list[str]
) -> None:
    ws = _workspace(tmp_path, facade)
    proc = _run(ws)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert _phases(ws) == phases
    for phase in phases:
        assert f"core phase: make {phase}" in proc.stdout


def test_the_first_failing_phase_stops_the_run_and_fails_the_gate(tmp_path: Path) -> None:
    ws = _workspace(tmp_path, "make-v2", fail="check")
    proc = _run(ws)
    assert proc.returncode != 0
    assert _phases(ws) == ["setup", "validate", "check"]
    assert "FAIL: core phase 'check' failed" in proc.stdout


@pytest.mark.parametrize(
    "contract",
    [
        {"schema": "l9.repo-execution/v1", "facade": "make-v2"},
        {"schema": "l9.repo-execution/v2", "facade": "make-v9"},
        {"schema": "l9.repo-execution/v2"},
    ],
)
def test_an_unrecognised_contract_fails_closed(tmp_path: Path, contract: dict[str, str]) -> None:
    ws = _workspace(tmp_path, "make-v2")
    (ws / ".l9" / "repo-workflow.json").write_text(json.dumps(contract), encoding="utf-8")
    proc = _run(ws)
    assert proc.returncode != 0
    assert _phases(ws) == []


def _donor_isolate(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A donor-backed isolate whose facade resolves PYTHON at parse time (CG's Repo.mk:45).

    Each phase records the PYTHON it ran with, what ``python3`` and ``bandit`` resolve to
    on its PATH, and the PYTHON a nested ``make`` resolves when started the way a test
    does (``l9_release`` copies ``os.environ``, MAKEFLAGS and MAKELEVEL included). The
    donor's bin holds a decoy ``bandit``: a consumer tool the donor must not shadow.
    """
    ws = tmp_path / "iso"
    (ws / ".l9").mkdir(parents=True)
    contract = {"schema": "l9.repo-execution/v2", "facade": "make-v2"}
    (ws / ".l9" / "repo-workflow.json").write_text(json.dumps(contract), encoding="utf-8")
    log = ws / "env.log"
    (ws / "nested.mk").write_text(
        f'PYTHON := nested-own-python\nnested:\n\t@echo "nested $(PYTHON)" >> "{log}"\n',
        encoding="utf-8",
    )
    (ws / "Makefile").write_text(
        "PYTHON := $(CURDIR)/.venv/bin/python\n"
        "venv gov-python:\n\tmkdir -p .venv\n"
        "setup:\n\t$(MAKE) venv\n"
        "validate check test-fast: venv gov-python\n"
        f'\t@echo "$@ $(PYTHON)" >> "{log}"\n'
        f'\t@echo "python3 $$(command -v python3)" >> "{log}"\n'
        f'\t@echo "bandit $$(command -v bandit || echo none)" >> "{log}"\n'
        "\t@make --no-print-directory -f nested.mk nested\n",
        encoding="utf-8",
    )
    donor_root = tmp_path / "donor"
    donor = donor_root / ".venv" / "bin"
    donor.mkdir(parents=True)
    (donor / "python").symlink_to(sys.executable)
    (donor / "bandit").write_text("#!/bin/sh\necho donor-bandit\n", encoding="utf-8")
    (donor / "bandit").chmod(0o755)
    return ws, donor_root, log


def test_a_donor_override_never_reaches_a_nested_make(tmp_path: Path) -> None:
    """CIR-L9: the donor PYTHON binds the facade only, not a make a phase's test starts.

    Night Two (CIR-L8 gate run 2): ``make PYTHON=<donor>`` travelled through MAKEFLAGS
    into the nested ``make`` Core's tests/release_engine/test_build_phases.py runs, so a
    fixture Repo.mk's own ``PYTHON :=`` lost to the donor ("PYTHON resolved to <donor>
    before setup created .venv") and 8 passing tests failed in the gate only.
    """
    ws, donor_root, log = _donor_isolate(tmp_path)
    proc = _run_git_script(
        ws,
        ["is_l9_isolate_workspace() { return 0; }", f'GOV_TOOLCHAIN_ROOT="{donor_root}"'],
        "_gate_run_core_phases",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = log.read_text(encoding="utf-8").splitlines()
    donor_py = str(donor_root / ".venv" / "bin" / "python")
    phase_lines = [line for line in lines if line.split()[0] in ("validate", "check", "test-fast")]
    assert [line.split()[0] for line in phase_lines] == ["validate", "check", "test-fast"]
    # The facade itself still runs on the donor (CG's Repo.mk `PYTHON :=` loses to it).
    assert all(line.endswith(donor_py) for line in phase_lines), lines
    # ...but a nested make resolves its own PYTHON.
    nested = [line for line in lines if line.startswith("nested ")]
    assert nested == ["nested nested-own-python"] * 3, lines


def test_the_donor_bin_never_shadows_a_consumer_tool(tmp_path: Path) -> None:
    """CIR-L9: only the donor interpreter is put on PATH, not the donor's whole bin.

    Night Two: with the donor venv's bin first on PATH, Core's bandit test ran the
    donor's bandit 1.8.6 (no ``-f sarif``) and failed in the gate only.
    """
    ws, donor_root, log = _donor_isolate(tmp_path)
    proc = _run_git_script(
        ws,
        ["is_l9_isolate_workspace() { return 0; }", f'GOV_TOOLCHAIN_ROOT="{donor_root}"'],
        "_gate_run_core_phases",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = log.read_text(encoding="utf-8").splitlines()
    donor_bin = str(donor_root / ".venv" / "bin")
    bandits = [line for line in lines if line.startswith("bandit ")]
    assert bandits and all(donor_bin not in line for line in bandits), lines
    # `python3` on the phase's PATH is the donor interpreter (through the shim).
    pythons = [line.split(" ", 1)[1] for line in lines if line.startswith("python3 ")]
    assert pythons, lines
    for found in pythons:
        assert found and donor_bin not in found
        out = subprocess.run(
            [found, "-c", "import sys; print(sys.executable)"],
            capture_output=True,
            text=True,
            check=False,
        )
        # The shim may be gone once the run ended; when present it must exec the donor.
        if out.returncode == 0:
            assert out.stdout.strip() == str(donor_root / ".venv" / "bin" / "python")


def test_the_outer_make_flags_do_not_leak_into_the_phases(tmp_path: Path) -> None:
    ws = _workspace(tmp_path, "make-v2")
    proc = _run(ws, {"MAKEFLAGS": "-j7 --no-builtin-rules", "MAKELEVEL": "3"})
    assert proc.returncode == 0, proc.stdout + proc.stderr
    flags = [line for line in (ws / "phases.log").read_text().splitlines() if "MAKEFLAGS" in line]
    assert flags and all("-j7" not in line for line in flags)


def test_the_gate_and_outer_make_bindings_never_reach_a_phase(tmp_path: Path) -> None:
    """Repo.mk exports PYTHON and the gate binds the governance venv; CI's phases see neither."""
    ws = tmp_path / "envws"
    (ws / ".l9").mkdir(parents=True)
    contract = {"schema": "l9.repo-execution/v2", "facade": "make-v2"}
    (ws / ".l9" / "repo-workflow.json").write_text(json.dumps(contract), encoding="utf-8")
    log = ws / "env.log"
    (ws / "Makefile").write_text(
        "setup validate check test-fast:\n"
        f'\t@echo "$@ PY=[$$PYTHON] UVE=[$$UV_PROJECT_ENVIRONMENT] VENV=[$$VIRTUAL_ENV] '
        f'LOCKED=[$$UV_LOCKED] PATH=[$$PATH]" >> "{log}"\n',
        encoding="utf-8",
    )
    script = "\n".join(
        [
            "set -euo pipefail",
            f'WS="{ws}"',
            "_now_ms() { echo 0; }",
            '_GATE_ORIG_PATH="/usr/bin:/bin"',
            'export PATH="/gov/.venv/bin:/usr/bin:/bin"',
            "export PYTHON=/gov/.venv/bin/python UV_PROJECT_ENVIRONMENT=/gov/.venv",
            "export VIRTUAL_ENV=/gov/.venv UV_LOCKED=1",
            _block(),
            "_gate_run_core_phases",
        ]
    )
    proc = subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(V2)
    for line in lines:
        assert "PY=[]" in line and "UVE=[]" in line and "VENV=[]" in line
        assert "LOCKED=[]" in line
        assert "PATH=[/usr/bin:/bin]" in line, line


# --- base-aware (master ruling M-BLK-CG-254) ----------------------------------
# A git workspace whose `check` prints one line per entry of lint.txt and fails
# when it has any, and whose `test-fast` runs real pytest over tests/test_a.py and
# tests/test_b.py; each fails when its letter is listed in the commit's "fail" set.
# The base commit is `main`; HEAD is a branch on top of it. The base re-run uses
# the interpreter on PATH (this test's own, which has pytest).
_PY_DIR = str(Path(sys.executable).parent)

_GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
    "HOME": "/nonexistent",
}

_BASE_AWARE_MAKEFILE = """\
setup validate:
\t@echo ok $@
check:
\t@cat lint.txt; test ! -s lint.txt
test-fast:
\t@python3 -m pytest -q -rfE -p no:cacheprovider tests
"""


def _write_tests(ws: Path, failing: str) -> None:
    (ws / "tests").mkdir(exist_ok=True)
    for letter in ("a", "b"):
        outcome = "False" if letter in failing else "True"
        (ws / "tests" / f"test_{letter}.py").write_text(
            f"def test_{letter}():\n    assert {outcome}\n", encoding="utf-8"
        )


def _git(ws: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(ws), *args],
        check=True,
        capture_output=True,
        env={"PATH": "/usr/bin:/bin", **_GIT_ENV},
    )


def _git_workspace(tmp_path: Path, base: dict[str, str], head: dict[str, str]) -> Path:
    ws = tmp_path / "gws"
    (ws / ".l9").mkdir(parents=True)
    contract = {"schema": "l9.repo-execution/v2", "facade": "make-v2"}
    (ws / ".l9" / "repo-workflow.json").write_text(json.dumps(contract), encoding="utf-8")
    (ws / "Makefile").write_text(_BASE_AWARE_MAKEFILE, encoding="utf-8")
    (ws / ".gitignore").write_text(".l9/autonomy/\n", encoding="utf-8")
    (ws / "lint.txt").write_text(base.get("lint.txt", ""), encoding="utf-8")
    _write_tests(ws, base.get("fail", ""))
    _git(ws, "init", "-q", "-b", "main")
    _git(ws, "add", "-A")
    _git(ws, "commit", "-q", "-m", "base")
    _git(ws, "switch", "-q", "-c", "feature")
    (ws / "lint.txt").write_text(head.get("lint.txt", ""), encoding="utf-8")
    _write_tests(ws, head.get("fail", ""))
    _git(ws, "commit", "-q", "--allow-empty", "-am", "head")
    return ws


def _run_git(ws: Path) -> subprocess.CompletedProcess[str]:
    script = "\n".join(
        [
            "set -euo pipefail",
            f'WS="{ws}"',
            f'GOV_ROOT="{REPO}"',
            "PR_BASE=main",
            "_now_ms() { echo 0; }",
            _block(),
            "_gate_run_core_phases",
        ]
    )
    return subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": f"{_PY_DIR}:/usr/bin:/bin", **_GIT_ENV},
    )


def _findings(ws: Path) -> list[dict[str, Any]]:
    ledger = ws / ".l9" / "autonomy" / "session-debt.json"
    if not ledger.exists():
        return []
    return list(json.loads(ledger.read_text(encoding="utf-8")).get("findings", []))


def test_a_failure_the_change_introduces_blocks(tmp_path: Path) -> None:
    ws = _git_workspace(tmp_path, base={}, head={"lint.txt": "bad.py:1: E1 new\n"})
    proc = _run_git(ws)
    assert proc.returncode != 0, proc.stdout
    assert "passes at the base" in proc.stdout
    assert "FAIL: core phase 'check' failed" in proc.stdout
    assert "BASE-RED" not in proc.stdout
    assert _findings(ws) == []
    # The base worktree is removed again.
    listed = subprocess.run(
        ["git", "-C", str(ws), "worktree", "list"], capture_output=True, text=True, check=True
    )
    assert len(listed.stdout.splitlines()) == 1


def test_a_failure_present_at_the_base_is_reported_recorded_and_not_blocking(
    tmp_path: Path,
) -> None:
    lint = "bad.py:1: E1 old\n"
    ws = _git_workspace(tmp_path, base={"lint.txt": lint}, head={"lint.txt": lint})
    proc = _run_git(ws)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "BASE-RED: core phase 'check' fails identically at the merge base" in proc.stdout
    # Printed verbatim, not hidden.
    assert "bad.py:1: E1 old" in proc.stdout
    # The later phase still ran (an inherited failure masks nothing after it).
    assert "OK: core phase test-fast" in proc.stdout
    ids = [str(f.get("id", "")) for f in _findings(ws)]
    assert any(i.startswith("core-phase-base-red-check-") for i in ids), _findings(ws)


def test_a_base_failure_plus_a_new_one_blocks_and_names_the_new_one(tmp_path: Path) -> None:
    ws = _git_workspace(
        tmp_path,
        base={"lint.txt": "bad.py:1: E1 old\n"},
        head={"lint.txt": "bad.py:1: E1 old\nnew.py:2: E2 new\n"},
    )
    proc = _run_git(ws)
    assert proc.returncode != 0, proc.stdout
    assert "these failures are new" in proc.stdout
    assert "new.py:2: E2 new" in proc.stdout


@pytest.mark.parametrize(
    ("base_fail", "head_fail", "blocks"),
    [
        ("a", "a", False),
        ("a", "ab", True),
        ("", "a", True),
    ],
)
def test_pytest_phases_rerun_only_the_failing_node_ids_at_the_base(
    tmp_path: Path, base_fail: str, head_fail: str, blocks: bool
) -> None:
    ws = _git_workspace(tmp_path, base={"fail": base_fail}, head={"fail": head_fail})
    proc = _run_git(ws)
    assert (proc.returncode != 0) is blocks, proc.stdout + proc.stderr
    base_log = (ws / ".l9" / "pr" / "core-phase-base-test-fast.log").read_text()
    # Only HEAD's failing node ids ran at the base, never the whole suite.
    ran = sum(int(n) for n in re.findall(r"(\d+) (?:failed|passed)", base_log))
    assert ran == len(head_fail), base_log
    if not blocks:
        assert "BASE-RED: core phase 'test-fast'" in proc.stdout
        assert "FAILED tests/test_a.py::test_a" in proc.stdout


def _run_git_script(ws: Path, prelude: list[str], call: str) -> subprocess.CompletedProcess[str]:
    script = "\n".join(
        [
            "set -euo pipefail",
            f'WS="{ws}"',
            f'GOV_ROOT="{REPO}"',
            "PR_BASE=main",
            "_now_ms() { echo 0; }",
            *prelude,
            _block(),
            call,
        ]
    )
    return subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": f"{_PY_DIR}:/usr/bin:/bin", **_GIT_ENV},
    )


def _expected_red(tmp_path: Path, contributed: list[str]) -> Path:
    path = tmp_path / "expected-red.json"
    path.write_text(json.dumps({"contributed": contributed}), encoding="utf-8")
    return path


def test_an_admitted_auditors_contributed_failures_stay_expected_red(tmp_path: Path) -> None:
    """Codex P1 on #2058: the A3b expected-red admission is not undone by test-fast."""
    ws = _git_workspace(tmp_path, base={}, head={"fail": "ab"})
    marker = _expected_red(tmp_path, ["tests/test_a.py", "tests/test_b.py"])
    proc = _run_git_script(ws, [f'_EXPECTED_RED="{marker}"'], "_gate_run_core_phases")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "EXPECTED-RED: core phase 'test-fast' fails only on the admitted" in proc.stdout
    assert "BASE-RED" not in proc.stdout
    assert _findings(ws) == []


def test_a_failure_outside_the_contributed_criteria_still_blocks(tmp_path: Path) -> None:
    ws = _git_workspace(tmp_path, base={}, head={"fail": "ab"})
    marker = _expected_red(tmp_path, ["tests/test_a.py"])
    proc = _run_git_script(ws, [f'_EXPECTED_RED="{marker}"'], "_gate_run_core_phases")
    assert proc.returncode != 0, proc.stdout
    assert "EXPECTED-RED" not in proc.stdout
    assert "passes at the base" in proc.stdout


def test_a_coverage_threshold_failure_is_never_inherited(tmp_path: Path) -> None:
    """Codex P2 on #2058: a new fail-under cannot hide behind an inherited failing node."""
    ws = _git_workspace(tmp_path, base={"fail": "a"}, head={"fail": "a"})
    head_log = tmp_path / "head.log"
    head_log.write_text(
        "FAILED tests/test_a.py::test_a - assert False\n"
        "FAIL Required test coverage of 55% not reached. Total coverage: 40.00%\n",
        encoding="utf-8",
    )
    proc = _run_git_script(ws, [], f'_core_failure_inherited test-fast "{head_log}"')
    assert proc.returncode != 0, proc.stdout
    assert "coverage threshold or internal error" in proc.stdout


def test_a_donor_backed_isolate_never_materializes_a_venv(tmp_path: Path) -> None:
    """Codex P1 on #2058: an isolate without .venv runs on its donor's interpreter."""
    ws = tmp_path / "iso"
    (ws / ".l9").mkdir(parents=True)
    contract = {"schema": "l9.repo-execution/v2", "facade": "make-v2"}
    (ws / ".l9" / "repo-workflow.json").write_text(json.dumps(contract), encoding="utf-8")
    log = ws / "py.log"
    (ws / "Makefile").write_text(
        "venv gov-python:\n\tmkdir -p .venv\n"
        "setup:\n\t$(MAKE) venv\n"
        f'validate check test-fast: venv gov-python\n\t@echo "$@ $(PYTHON)" >> "{log}"\n',
        encoding="utf-8",
    )
    donor = tmp_path / "donor" / ".venv" / "bin"
    donor.mkdir(parents=True)
    (donor / "python").symlink_to(sys.executable)
    proc = _run_git_script(
        ws,
        [
            "is_l9_isolate_workspace() { return 0; }",
            f'GOV_TOOLCHAIN_ROOT="{tmp_path / "donor"}"',
        ],
        "_gate_run_core_phases",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not (ws / ".venv").exists()
    assert "setup skipped" in proc.stdout
    lines = log.read_text(encoding="utf-8").splitlines()
    assert [line.split()[0] for line in lines] == ["validate", "check", "test-fast"]
    assert all(line.endswith(str(donor / "python")) for line in lines)


def test_changed_dependency_manifests_make_the_base_incomparable(tmp_path: Path) -> None:
    ws = _git_workspace(tmp_path, base={"lint.txt": "x\n"}, head={"lint.txt": "x\n"})
    (ws / "uv.lock").write_text("changed\n", encoding="utf-8")
    _git(ws, "add", "uv.lock")
    _git(ws, "commit", "-q", "-m", "deps")
    proc = _run_git(ws)
    assert proc.returncode != 0, proc.stdout
    assert "dependency manifests changed since the base" in proc.stdout
    assert "BASE-RED" not in proc.stdout


def test_the_stage_runs_after_the_reader_wave_and_is_timed() -> None:
    text = GATE.read_text(encoding="utf-8")
    wave_end = text.index('echo "FAIL: reader wave had a failing job"')
    call = text.index("_gate_run_core_phases > >(tee")
    receipt = text.rindex("_gate_write_receipt pass")
    assert wave_end < call < receipt
    assert "_wave_start core-phases" not in text
    assert "core-phases=$(($(_now_ms) - _core_t0))" in text
    # The core phases never set the environment-block flag: a failing phase is a
    # red tree and latches like every other gate failure.
    assert "_gate_env_block=1" not in text[call:]


def test_the_repair_guard_runs_before_the_push_on_an_open_pr_only() -> None:
    text = OPEN_PR.read_text(encoding="utf-8")
    guard = text.index("--repair-guard")
    push = text.index("\n_push_with_bounded_recover\n")
    assert guard < push
    block = text[text.rindex("if [[", 0, guard) : push]
    assert '"$pr_identity" == "open"' in block
    # The guard runs the board shipped with this script: $GOV_ROOT can be an older
    # clone whose pr_board.py has no --repair-guard.
    assert '"$SCRIPT_DIR/../autonomy/pr_board.py"' in block
    assert "$GOV_ROOT/ops/autonomy/pr_board.py" not in block


# --- pr_board: first-pass yield and the repair guard --------------------------

REQUIRED = ["Analyze", "Lint"]


def _install(monkeypatch: pytest.MonkeyPatch, heads: list[tuple[str, dict[str, str]]]) -> None:
    """Stub GitHub: commits in order, each with its required-check states."""
    runs = {
        sha: [
            {"name": name, "status": "completed", "conclusion": state.lower()}
            for name, state in states.items()
        ]
        for sha, states in heads
    }

    def gh_json(args: list[str]) -> Any:
        path = args[-1]
        if path.endswith("/commits?per_page=100&page=1"):
            return [{"sha": sha} for sha, _ in heads]
        if "/pulls/" in path:
            return {"base": {"ref": "main", "repo": {"default_branch": "main"}}}
        raise AssertionError(path)

    monkeypatch.setattr(pr_board, "_gh_json", gh_json)
    monkeypatch.setattr(pr_board, "required_checks", lambda repo, branch: (REQUIRED, False))
    monkeypatch.setattr(pr_board, "_rest_check_runs", lambda repo, sha: runs.get(sha, []))


GREEN = {"Analyze": "SUCCESS", "Lint": "SUCCESS"}
RED = {"Analyze": "FAILURE", "Lint": "SUCCESS"}


def test_first_pass_yield_counts_only_completed_initial_ci(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outcomes = {
        "1": [("a1", GREEN)],
        "2": [("b1", RED), ("b2", RED), ("b3", GREEN)],
        "3": [("c1", {"Analyze": "CANCELLED", "Lint": "SUCCESS"}), ("c2", GREEN)],
        # Codex P2 on #2058: a red check beside a cancelled one is still incomplete.
        "5": [("e1", {"Analyze": "FAILURE", "Lint": "CANCELLED"}), ("e2", GREEN)],
        "4": [("d0", {}), ("d1", GREEN), ("d2", GREEN)],
    }

    def first_pass(repo: str, pr: str) -> dict[str, Any]:
        _install(monkeypatch, outcomes[pr])
        return original(repo, pr)

    original = pr_board.pr_first_pass
    monkeypatch.setattr(pr_board, "pr_first_pass", first_pass)
    report = pr_board.first_pass_yield("o/r", ["1", "2", "3", "4", "5"])
    by_pr = {r["pr"]: r for r in report["prs"]}
    assert by_pr[1]["initial"] == "pass"
    assert by_pr[2]["initial"] == "fail" and by_pr[2]["failing"] == ["Analyze"]
    assert by_pr[2]["repair_publishes"] == 2
    # A cancelled initial run was superseded: incomplete, not a failure.
    assert by_pr[3]["initial"] == "incomplete"
    # A head with no required check is not a CI'd head; a base merge onto a green
    # head is not a repair.
    assert by_pr[4]["initial"] == "pass" and by_pr[4]["ci_heads"] == 2
    assert by_pr[4]["repair_publishes"] == 0
    assert by_pr[5]["initial"] == "incomplete" and by_pr[5]["failing"] == ["Analyze"]
    # The red head was still followed by a repair publish.
    assert by_pr[5]["repair_publishes"] == 1
    assert report["completed_initial_required_ci"] == 3
    assert report["passed_initial_required_ci"] == 2
    assert report["first_pass_yield"] == round(2 / 3, 4)
    # PR 2's two repairs plus PR 5's one.
    assert report["repair_publishes_total"] == 3


def test_first_pass_yield_with_nothing_completed_is_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install(monkeypatch, [])
    report = pr_board.first_pass_yield("o/r", ["9"])
    assert report["first_pass_yield"] is None
    assert report["prs"][0]["initial"] == "none"


def _intent(tmp_path: Path, head: str, diagnosis: str | None) -> Path:
    doc: dict[str, Any] = {"schema": "l9.pr_intent.v1", "head": head[:12]}
    if diagnosis is not None:
        doc["causal_diagnosis"] = diagnosis
    path = tmp_path / "pr-intent.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


HEAD = "f" * 40
DIAGNOSIS = "Analyze fails because test_x reads a stale generated receipt; regenerate it"


@pytest.mark.parametrize(
    ("heads", "expected"),
    [
        ([], pr_board.GUARD_OK),
        ([("a1", GREEN)], pr_board.GUARD_OK),
        ([("a1", RED)], pr_board.GUARD_OK),
        ([("a1", RED), ("a2", GREEN)], pr_board.GUARD_OK),
        ([("a1", RED), ("a2", RED)], pr_board.GUARD_REFUSE),
    ],
)
def test_the_repair_guard_refuses_only_a_second_repair_without_diagnosis(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    heads: list[tuple[str, dict[str, str]]],
    expected: int,
) -> None:
    _install(monkeypatch, heads)
    rc, message = pr_board.repair_guard("o/r", "5", HEAD, _intent(tmp_path, HEAD, None))
    assert rc == expected, message


@pytest.mark.parametrize(
    ("head", "diagnosis", "expected"),
    [
        (HEAD, DIAGNOSIS, pr_board.GUARD_OK),
        # Bound to another head: the diagnosis does not describe this publish.
        ("e" * 40, DIAGNOSIS, pr_board.GUARD_REFUSE),
        # Too short to be a diagnosis.
        (HEAD, "Analyze flaky", pr_board.GUARD_REFUSE),
        # Long, but names no red required check.
        (HEAD, "fixed it by changing a few things in the scripts directory", 3),
    ],
)
def test_a_head_bound_diagnosis_naming_the_red_check_admits_the_repair(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, head: str, diagnosis: str, expected: int
) -> None:
    _install(monkeypatch, [("a1", RED), ("a2", RED)])
    intent = _intent(tmp_path, head, diagnosis)
    rc, message = pr_board.repair_guard("o/r", "5", HEAD, intent)
    assert rc == expected, message


def test_unreadable_telemetry_fails_closed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def broken(args: list[str]) -> Any:
        raise RuntimeError("HTTP 502")

    monkeypatch.setattr(pr_board, "_gh_json", broken)
    rc, message = pr_board.repair_guard("o/r", "5", HEAD, _intent(tmp_path, HEAD, DIAGNOSIS))
    assert rc == pr_board.GUARD_TELEMETRY
    assert "HTTP 502" in message
