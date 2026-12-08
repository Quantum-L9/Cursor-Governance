"""The PEC `make pr` path fails closed (lane D2-ENV, CTO answer D15).

* missing prerequisite: a Core-locked tool absent on the host stops the proof harness
  before any container starts, naming the tool;
* missing prerequisite: an unverifiable Core lock refuses the container plan;
* publication refusal: a `make pr` that refuses inside the container is the run's result,
  never reported as a pass, and an L4 release that is refused stops before `make pr`.

The real in-container run is evidence in the PR body; these tests run with stub binaries.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
HARNESS = CONTAINER / "prove_make_pr.sh"
sys.path.insert(0, str(CONTAINER))

import pec_container as pec  # noqa: E402


def _stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text(f"#!/bin/bash\n{body}\n", encoding="utf-8")
    path.chmod(0o755)


def _base_path() -> str:
    return os.pathsep.join(
        str(Path(shutil.which(n) or "/usr/bin/" + n).parent)
        for n in ("bash", "readlink", "dirname")
    )


def test_a_locked_tool_absent_on_the_host_blocks_before_any_container(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "docker.log"
    _stub(bin_dir, "docker", f'echo "$*" >> {log}; exit 0')
    _stub(bin_dir, "python3", f'exec {sys.executable} "$@"')
    env = {"HOME": str(tmp_path / "home"), "PATH": f"{bin_dir}{os.pathsep}{_base_path()}"}
    proc = subprocess.run(
        ["bash", str(HARNESS), "--image", "img", "--repo", str(tmp_path), "--branch", "b"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 10, proc.stderr
    assert "missing prerequisite: gh at Core's lock on the host" in proc.stderr
    assert not log.exists(), "no container may start without the locked tools"


def test_an_unverifiable_core_lock_refuses_the_container_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = tmp_path / "gov"
    for rel in ("ops/scripts/core_binary_lock.py", "ops/config/core-binary-locks.source.json"):
        (tree / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, tree / rel)
    record = json.loads((tree / "ops/config/core-binary-locks.source.json").read_text())
    vendored = tree / record["locks"]["gitleaks"]["vendored_at"]
    vendored.parent.mkdir(parents=True)
    original = (REPO / record["locks"]["gitleaks"]["vendored_at"]).read_bytes()
    vendored.write_bytes(original.replace(b'"version": "', b'"version": "0'))
    assert (
        hashlib.sha256(vendored.read_bytes()).hexdigest() != record["locks"]["gitleaks"]["sha256"]
    )
    monkeypatch.setattr(pec, "GOV_ROOT", tree)
    monkeypatch.setattr(pec, "CORE_BINARY_LOCK", tree / "ops/scripts/core_binary_lock.py")
    with pytest.raises(pec.PecContainerError, match="Core binary lock for gitleaks"):
        pec.core_locked_version("gitleaks")


def _inner(
    tmp_path: Path, *, make_exit: int, release_exit: int = 0
) -> subprocess.CompletedProcess[str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    home = tmp_path / "home"
    gov = home / ".cursor-governance"
    calls = tmp_path / "calls.log"
    # The governance venv's interpreter: records its call, refuses the L4 release on demand.
    venv_python = tmp_path / "venv-python"
    venv_python.write_text(
        f'#!/bin/bash\necho "python $*" >> {calls}\n'
        f'case "$*" in *authorize-release*) exit {release_exit};; esac\nexit 0\n',
        encoding="utf-8",
    )
    venv_python.chmod(0o755)
    _stub(
        bin_dir,
        "git",
        f'echo "git $*" >> {calls}\n'
        f'if [ "$1" = clone ]; then mkdir -p {gov}/.venv/bin; '
        f"ln -sf {venv_python} {gov}/.venv/bin/python; fi\n"
        'case "$1" in rev-parse) echo 0000000;; esac\nexit 0',
    )
    _stub(bin_dir, "uv", "exit 0")
    _stub(
        bin_dir,
        "make",
        f'echo "make $* OPEN_PR=$OPEN_PR" >> {calls}\n'
        f'[ {make_exit} -eq 0 ] || echo "BLOCK: publication refused (E6)" >&2\nexit {make_exit}',
    )
    env = {
        "HOME": str(home),
        "PATH": f"{bin_dir}{os.pathsep}{_base_path()}",
        "PEC_PROOF_BRANCH": "agent/x/y",
    }
    proc = subprocess.run(
        ["bash", str(HARNESS), "--inner"], env=env, capture_output=True, text=True, check=False
    )
    proc.calls = calls.read_text(encoding="utf-8") if calls.exists() else ""  # type: ignore[attr-defined]
    return proc


def test_a_publication_refusal_inside_the_container_is_the_result(tmp_path: Path) -> None:
    proc = _inner(tmp_path, make_exit=2)
    assert proc.returncode == 2
    assert "PEC-PROOF make pr exit 2" in proc.stdout
    assert "publication refused" in proc.stderr
    calls = proc.calls  # type: ignore[attr-defined]
    assert f"make -C {tmp_path}/home/.cursor-governance pr WS={tmp_path}/home/workspace" in calls
    assert "OPEN_PR=0" in calls


def test_a_refused_l4_release_never_reaches_make_pr(tmp_path: Path) -> None:
    proc = _inner(tmp_path, make_exit=0, release_exit=1)
    assert proc.returncode == 15
    assert "make " not in proc.calls  # type: ignore[attr-defined]


def test_the_dry_run_publication_passes_through_a_clean_gate(tmp_path: Path) -> None:
    proc = _inner(tmp_path, make_exit=0)
    assert proc.returncode == 0, proc.stderr
    assert "PEC-PROOF make pr exit 0" in proc.stdout


# --- auditor-contributed criteria (re-audit of PR #1626 @ aaedced4, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). The lane changes environment/program-execution/container/*
# and adds container/prove_make_pr.sh, but environment/program-execution/MANIFEST.json still
# records the old digests and inventory, so the Program Execution manifest validator fails on
# this tree (it passes on main). Spec D2-ENV "PEC container" fold edits these files; their
# digest manifest moves with them. The producer satisfies this by changing the candidate,
# never by editing this section.
# AUDITOR-SECTION-BEGIN


def test_audit_program_execution_manifest_matches_the_container_tree() -> None:
    import subprocess as _subprocess
    import sys as _sys
    from pathlib import Path as _Path

    repo = _Path(__file__).resolve().parents[3]
    proc = _subprocess.run(
        [_sys.executable, str(repo / "environment/program-execution/scripts/validate_manifest.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0 and '"PASS"' in proc.stdout, proc.stdout + proc.stderr


# AUDITOR-SECTION-END
