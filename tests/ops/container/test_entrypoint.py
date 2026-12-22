"""ops/container/entrypoint.sh: the governance MCP container start (CG-RELEASE-C2).

The entrypoint is run against a fake governance root whose interpreter and
serve_mcp.sh are stubs, so each fail-closed branch and the token hand-off are
observed without starting a server.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[3]
ENTRYPOINT = REPOSITORY / "ops" / "container" / "entrypoint.sh"


def _executable(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


#: host_binding.py --format json exit codes: 0 BOUND, 3 DEGRADED or NOT_BOUND, 1 REJECTED.
EXIT = {"BOUND": 0, "DEGRADED": 3, "NOT_BOUND": 3, "REJECTED": 1}
#: host_binding.py's DEGRADED headline; it contains the word BOUND (audit F-2214-3).
DEGRADED_HEADLINE = (
    "DEGRADED — partly bound: only the projections marked BOUND below are bound; "
    "1 default domain(s) failed verification and are not"
)


def _governance(tmp_path: Path, status: str = "BOUND", exit_code: int | None = None) -> Path:
    root = tmp_path / "governance"
    # The interpreter stub stands in for ops/autonomy/host_binding.py --format json.
    code = EXIT.get(status, 2) if exit_code is None else exit_code
    headline = DEGRADED_HEADLINE if status == "DEGRADED" else f"{status} headline"
    _executable(
        root / ".venv" / "bin" / "python",
        f'#!/bin/sh\nprintf \'{{"headline": "{headline}", "status": "{status}"}}\\n\'\n'
        f"exit {code}\n",
    )
    # serve_mcp.sh stub: records its arguments and the token it was handed.
    _executable(
        root / "environment" / "agents" / "adapters" / "manus" / "serve_mcp.sh",
        "#!/bin/sh\n"
        'printf "args=%s\\n" "$*"\n'
        'token_file=""\n'
        "while [ $# -gt 0 ]; do\n"
        '  [ "$1" = "--auth-token-file" ] && token_file="$2"\n'
        "  shift\n"
        "done\n"
        'printf "token=%s\\n" "$(cat "$token_file")"\n'
        'printf "env_token=%s\\n" "${L9_GOVERNANCE_TOKEN:-<unset>}"\n'
        # GNU stat first (the image), BSD stat as the fallback (a macOS workstation).
        'mode="$(stat -c %a "$token_file" 2>/dev/null || stat -f %Lp "$token_file")"\n'
        'printf "mode=%s\\n" "$mode"\n'
        'cc="${L9_COMMAND_CENTER_TOKEN_FILE:-}"\n'
        'printf "cc_env=%s cc_file=%s\\n" "${L9_COMMAND_CENTER_TOKEN:-<unset>}" "${cc:-<unset>}"\n',
    )
    return root


def _run(tmp_path: Path, root: Path, **env: str) -> subprocess.CompletedProcess[str]:
    authority = tmp_path / "authority"
    authority.mkdir(exist_ok=True)
    base = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "L9_GOVERNANCE_ROOT": str(root),
        "L9_AUTHORITY_ROOT": str(authority),
        "L9_GOVERNANCE_TOKEN_DIR": str(tmp_path / "shm"),
        "L9_CONTAINER_TMPDIR": str(tmp_path / "shm" / "tmp"),
    }
    base.update(env)
    return subprocess.run(
        ["bash", str(ENTRYPOINT)], env=base, capture_output=True, text=True, check=False
    )


def test_a_bound_session_serves_with_the_token_in_a_private_file(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 0, result.stderr
    assert "token=s3cret" in result.stdout
    assert "env_token=<unset>" in result.stdout
    assert "mode=600" in result.stdout
    assert f"--governance {root}" in result.stdout
    assert "session binding status=BOUND" in result.stderr
    assert "s3cret" not in result.stderr


def test_the_command_center_token_reaches_the_tools_as_a_private_file(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_COMMAND_CENTER_TOKEN="cc-tok")
    assert result.returncode == 0, result.stderr
    path = tmp_path / "shm" / "command-center.token"
    assert f"cc_env=<unset> cc_file={path}" in result.stdout
    assert path.read_text() == "cc-tok" and path.stat().st_mode & 0o777 == 0o600
    assert "cc-tok" not in result.stderr


def test_without_a_command_center_token_the_mcp_still_serves(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 0, result.stderr
    assert "cc_env=<unset> cc_file=<unset>" in result.stdout
    assert "command center tools report unavailable" in result.stderr


@pytest.mark.parametrize(
    ("status", "shown"),
    [
        ("NOT_BOUND", "NOT BOUND"),
        # F-2214-3: the DEGRADED headline contains "BOUND"; it must not serve.
        ("DEGRADED", "DEGRADED"),
        ("REJECTED", "REJECTED"),
        ("SOMETHING_ELSE", "UNKNOWN"),
    ],
)
def test_a_session_that_is_not_fully_bound_refuses_to_serve(
    tmp_path: Path, status: str, shown: str
) -> None:
    root = _governance(tmp_path, status)
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 1
    assert f"session binding status={shown} " in result.stderr
    assert "refusing to serve" in result.stderr
    assert "token=" not in result.stdout


def test_a_bound_status_with_a_failing_exit_code_refuses_to_serve(tmp_path: Path) -> None:
    """The exit code is the verdict, not a status string in the output."""
    root = _governance(tmp_path, "BOUND", exit_code=3)
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 1
    assert "refusing to serve" in result.stderr


def test_strict_off_serves_an_unbound_session(tmp_path: Path) -> None:
    root = _governance(tmp_path, "NOT_BOUND")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_BINDING_STRICT="0")
    assert result.returncode == 0, result.stderr
    assert "session binding status=NOT BOUND" in result.stderr


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "on", " 1", "00", "off"])
def test_only_an_explicit_zero_turns_strict_off(tmp_path: Path, value: str) -> None:
    """F-2214-3: any L9_BINDING_STRICT value other than the literal 0 is strict."""
    root = _governance(tmp_path, "NOT_BOUND")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_BINDING_STRICT=value)
    assert result.returncode == 1
    assert "refusing to serve" in result.stderr
    assert "token=" not in result.stdout


def test_a_pre_existing_world_readable_token_file_is_replaced_0600(tmp_path: Path) -> None:
    """F-2214-4: umask does not apply to an existing file; the entrypoint recreates it."""
    shm = tmp_path / "shm"
    shm.mkdir()
    stale = shm / "governance.token"
    stale.write_text("old", encoding="utf-8")
    stale.chmod(0o644)
    root = _governance(tmp_path, "BOUND")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 0, result.stderr
    assert "token=s3cret" in result.stdout
    assert "mode=600" in result.stdout
    assert stat.S_IMODE(stale.stat().st_mode) == 0o600


def test_no_token_refuses_to_serve(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    result = _run(tmp_path, root)
    assert result.returncode == 1
    assert "L9_GOVERNANCE_TOKEN is not set" in result.stderr


def test_a_missing_interpreter_refuses_to_serve(tmp_path: Path) -> None:
    result = _run(tmp_path, tmp_path / "empty", L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 1
    assert "locked interpreter missing" in result.stderr


def test_a_missing_authority_checkout_refuses_to_serve(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    result = _run(
        tmp_path,
        root,
        L9_GOVERNANCE_TOKEN="s3cret",
        L9_AUTHORITY_ROOT=str(tmp_path / "absent"),
    )
    assert result.returncode == 1
    assert "authority checkout missing" in result.stderr


def _collector_governance(tmp_path: Path) -> tuple[Path, Path]:
    """A governance stub whose interpreter records refresh calls and the GH token it saw."""
    root = _governance(tmp_path, "BOUND")
    calls = tmp_path / "refresh-calls.log"
    _executable(
        root / ".venv" / "bin" / "python",
        "#!/bin/sh\n"
        'if [ "$1" = "-m" ]; then\n'
        f'  printf "%s gh=%s\\n" "$*" "${{GH_TOKEN:-<unset>}}" >> "{calls}"\n'
        "  exit 0\n"
        "fi\n"
        'printf \'{"headline": "BOUND headline", "status": "BOUND"}\\n\'\n',
    )
    serve = root / "environment" / "agents" / "adapters" / "manus" / "serve_mcp.sh"
    serve.write_text(
        serve.read_text(encoding="utf-8")
        + 'printf "mcp_gh=%s\\n" "${GH_TOKEN:-<unset>}${GITHUB_TOKEN:-}"\n',
        encoding="utf-8",
    )
    return root, calls


def _wait_for(path: Path, lines: int) -> list[str]:
    import time

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if path.exists() and len(path.read_text(encoding="utf-8").splitlines()) >= lines:
            break
        time.sleep(0.05)
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def test_collector_runs_hourly_and_daily_with_the_token_kept_from_the_mcp(
    tmp_path: Path,
) -> None:
    root, calls = _collector_governance(tmp_path)
    state = tmp_path / "state"
    state.mkdir()
    result = _run(
        tmp_path,
        root,
        L9_GOVERNANCE_TOKEN="s3cret",
        L9_COMMAND_CENTER_STATE=str(state),
        GITHUB_TOKEN="ghtok",
        GH_TOKEN="ghtok",
        L9_COMMAND_CENTER_INTERVAL_SECONDS="0",
        L9_COMMAND_CENTER_MAX_PASSES="2",
    )
    assert result.returncode == 0, result.stderr
    assert "mcp_gh=<unset>" in result.stdout
    assert "ghtok" not in result.stderr and "ghtok" not in result.stdout
    seen = _wait_for(calls, 3)
    assert seen[0].startswith("-m ops.command_center refresh --window 1h --scope priority")
    assert any("--window today" in line for line in seen)
    assert sum("--window 1h" in line for line in seen) == 2
    assert sum("--window today" in line for line in seen) == 1  # once per UTC day
    assert all(line.endswith("gh=ghtok") for line in seen)


def test_collector_without_a_github_token_does_not_run_and_mcp_still_serves(
    tmp_path: Path,
) -> None:
    root, calls = _collector_governance(tmp_path)
    state = tmp_path / "state"
    state.mkdir()
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_COMMAND_CENTER_STATE=str(state))
    assert result.returncode == 0, result.stderr
    assert "collector not started" in result.stderr
    assert not calls.exists()


def test_a_state_root_that_is_not_a_directory_refuses_to_start(tmp_path: Path) -> None:
    root, _calls = _collector_governance(tmp_path)
    result = _run(
        tmp_path,
        root,
        L9_GOVERNANCE_TOKEN="s3cret",
        L9_COMMAND_CENTER_STATE=str(tmp_path / "missing"),
    )
    assert result.returncode == 1
    assert "not a writable directory" in result.stderr


def test_a_read_only_root_gets_a_private_tmpdir_on_tmpfs(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    serve = root / "environment" / "agents" / "adapters" / "manus" / "serve_mcp.sh"
    serve.write_text(
        serve.read_text(encoding="utf-8") + 'printf "tmpdir=%s\\n" "$TMPDIR"\n',
        encoding="utf-8",
    )
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 0, result.stderr
    tmpdir = tmp_path / "shm" / "tmp"
    assert f"tmpdir={tmpdir}" in result.stdout
    assert stat.S_IMODE(tmpdir.stat().st_mode) == 0o700


def test_a_scratch_volume_holds_tmpdir_and_owner_only_admission_evidence(
    tmp_path: Path,
) -> None:
    root = _governance(tmp_path, "BOUND")
    serve = root / "environment" / "agents" / "adapters" / "manus" / "serve_mcp.sh"
    serve.write_text(
        serve.read_text(encoding="utf-8")
        + 'printf "tmpdir=%s evidence=%s\\\\n" "$TMPDIR" "$L9_PROJECTION_EVIDENCE_DIR"\\n',
        encoding="utf-8",
    )
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_CONTAINER_SCRATCH=str(scratch))
    assert result.returncode == 0, result.stderr
    assert f"tmpdir={scratch / 'tmp'} evidence={scratch / 'admission-evidence'}" in result.stdout
    for name in ("tmp", "admission-evidence"):
        assert stat.S_IMODE((scratch / name).stat().st_mode) == 0o700


def test_a_scratch_root_that_is_not_a_directory_refuses_to_start(tmp_path: Path) -> None:
    root = _governance(tmp_path, "BOUND")
    result = _run(
        tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_CONTAINER_SCRATCH=str(tmp_path / "nope")
    )
    assert result.returncode == 1
    assert "L9_CONTAINER_SCRATCH is not a writable directory" in result.stderr
