"""GITLEAKS-IGNORE: `make pr`'s secret step honours the workspace's reviewed `.gitleaksignore`.

`run_pr_security.sh` copies the changed set into a temp tree and runs `gitleaks dir` over it.
gitleaks fingerprints a dir-mode finding as ``<path as scanned>:<rule>:<line>``, so a scan of an
absolute temp path produced fingerprints that no reviewed entry can name, and the workspace's
`.gitleaksignore` never applied. The step now scans the tree as ``.`` from inside it and passes
the workspace's `.gitleaksignore`.

These tests run the step itself (`run_pr_security.sh --mode gate`) against a throwaway workspace
whose changed file holds a GitHub-PAT-shaped token generated at run time; no literal secret
appears here. Only an exact reviewed fingerprint suppresses a finding: an entry for another line
or another file suppresses nothing, and with no `.gitleaksignore` the finding fails the gate.
"""

from __future__ import annotations

import os
import secrets
import shutil
import string
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / ".gitleaks.toml"
SECURITY = ROOT / "ops" / "scripts" / "run_pr_security.sh"
REL = "tests/specimens/sample/planted.txt"
# gitleaks' default rule for a ghp_ token (v8.24.3); the token sits on line 2.
FINGERPRINT = f"{REL}:github-pat:2"
FAIL = "gitleaks found secrets in changed files"


def _gitleaks() -> str | None:
    found = shutil.which("gitleaks")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / "gitleaks"
    return str(local) if local.is_file() and os.access(local, os.X_OK) else None


def _token() -> str:
    """A GitHub-PAT-shaped value made now; random, so it was never issued."""
    alphabet = string.ascii_letters + string.digits
    return "ghp_" + "".join(secrets.choice(alphabet) for _ in range(36))


def _secret_step(tmp_path: Path, ignore: str | None) -> str:
    """Run make pr's secret step over a workspace whose only change is REL."""
    gitleaks = _gitleaks()
    if gitleaks is None:
        # Condition: the gitleaks binary is not installed on this runner. The step under test
        # is that binary; a fake would test nothing. Removal trigger: gitleaks provisioned on
        # every test runner (same condition as test_gitleaks_rules.py).
        pytest.skip("gitleaks binary not installed on this runner")
    ws = tmp_path / "ws"
    target = ws / REL
    target.parent.mkdir(parents=True)
    target.write_text(f'# sample\ntoken = "{_token()}"\n', encoding="utf-8")
    if ignore is not None:
        (ws / ".gitleaksignore").write_text(f"# reviewed\n{ignore}\n", encoding="utf-8")
    changed = tmp_path / "changed.txt"
    changed.write_text(REL + "\n", encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{Path(gitleaks).parent}{os.pathsep}{os.environ.get('PATH', '')}",
        "PR_CHANGED_FILE": str(changed),
        "GITLEAKS_CONFIG": str(CONFIG),
    }
    proc = subprocess.run(  # noqa: S603
        ["bash", str(SECURITY), "--mode", "gate", str(ws)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=600,
    )
    return proc.stdout + proc.stderr


def test_reviewed_fingerprint_suppresses_exactly_its_finding(tmp_path: Path) -> None:
    out = _secret_step(tmp_path, FINGERPRINT)
    assert FAIL not in out, out
    assert "PASS: gitleaks" in out, out


def test_no_gitleaksignore_still_fails(tmp_path: Path) -> None:
    out = _secret_step(tmp_path, None)
    assert FAIL in out, out


@pytest.mark.parametrize(
    "entry",
    [
        f"{REL}:github-pat:1",  # another line
        "tests/specimens/other/planted.txt:github-pat:2",  # another file
        f"{REL}:generic-api-key:2",  # another rule
    ],
)
def test_unreviewed_finding_still_fails(tmp_path: Path, entry: str) -> None:
    out = _secret_step(tmp_path, entry)
    assert FAIL in out, out
