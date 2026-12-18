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


def _governance(tmp_path: Path, binding_line: str) -> Path:
    root = tmp_path / "governance"
    # The interpreter stub stands in for ops/autonomy/host_binding.py's output.
    _executable(root / ".venv" / "bin" / "python", f"#!/bin/sh\necho '{binding_line}'\n")
    # serve_mcp.sh stub: records its arguments and the token it was handed.
    _executable(
        root / "environment" / "agents" / "adapters" / "manus" / "serve_mcp.sh",
        "#!/bin/sh\n"
        'printf "args=%s\\n" "$*"\n'
        'token_file=""\n'
        'while [ $# -gt 0 ]; do\n'
        '  [ "$1" = "--auth-token-file" ] && token_file="$2"\n'
        "  shift\n"
        "done\n"
        'printf "token=%s\\n" "$(cat "$token_file")"\n'
        'printf "env_token=%s\\n" "${L9_GOVERNANCE_TOKEN:-<unset>}"\n'
        'printf "mode=%s\\n" "$(stat -c %a "$token_file")"\n',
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
    }
    base.update(env)
    return subprocess.run(
        ["bash", str(ENTRYPOINT)], env=base, capture_output=True, text=True, check=False
    )


def test_a_bound_session_serves_with_the_token_in_a_private_file(tmp_path: Path) -> None:
    root = _governance(tmp_path, "manus: BOUND (authority abc1234)")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 0, result.stderr
    assert "token=s3cret" in result.stdout
    assert "env_token=<unset>" in result.stdout
    assert "mode=600" in result.stdout
    assert f"--governance {root}" in result.stdout
    assert "session binding status=BOUND" in result.stderr
    assert "s3cret" not in result.stderr


@pytest.mark.parametrize("line", ["manus: NOT BOUND (no projection)", "unexpected output"])
def test_an_unbound_session_refuses_to_serve(tmp_path: Path, line: str) -> None:
    root = _governance(tmp_path, line)
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 1
    assert "refusing to serve" in result.stderr
    assert "token=" not in result.stdout


def test_strict_off_serves_an_unbound_session(tmp_path: Path) -> None:
    root = _governance(tmp_path, "manus: NOT BOUND (no projection)")
    result = _run(tmp_path, root, L9_GOVERNANCE_TOKEN="s3cret", L9_BINDING_STRICT="0")
    assert result.returncode == 0, result.stderr
    assert "session binding status=NOT BOUND" in result.stderr


def test_no_token_refuses_to_serve(tmp_path: Path) -> None:
    root = _governance(tmp_path, "manus: BOUND (authority abc1234)")
    result = _run(tmp_path, root)
    assert result.returncode == 1
    assert "L9_GOVERNANCE_TOKEN is not set" in result.stderr


def test_a_missing_interpreter_refuses_to_serve(tmp_path: Path) -> None:
    result = _run(tmp_path, tmp_path / "empty", L9_GOVERNANCE_TOKEN="s3cret")
    assert result.returncode == 1
    assert "locked interpreter missing" in result.stderr


def test_a_missing_authority_checkout_refuses_to_serve(tmp_path: Path) -> None:
    root = _governance(tmp_path, "manus: BOUND (authority abc1234)")
    result = _run(
        tmp_path,
        root,
        L9_GOVERNANCE_TOKEN="s3cret",
        L9_AUTHORITY_ROOT=str(tmp_path / "absent"),
    )
    assert result.returncode == 1
    assert "authority checkout missing" in result.stderr
