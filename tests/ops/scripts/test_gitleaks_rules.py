"""GITLEAKS-RULES: the local `make pr` secret scan loads gitleaks' default rules.

`run_pr_security.sh` passes `-c $GOV_ROOT/.gitleaks.toml` to gitleaks. A config
with no `[[rules]]` and no `[extend]` loads zero rules, so the scan found
nothing. These tests pin the fix: the config extends the built-in defaults, and
it keeps the path allowlist exactly as it was.

The behavioural tests run `make pr`'s secret step itself (`run_pr_security.sh
--mode gate`) against a throwaway workspace whose one changed file holds a token
generated at run time. No literal secret appears in this file.
"""

from __future__ import annotations

import os
import secrets
import shutil
import string
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / ".gitleaks.toml"
SECURITY = ROOT / "ops" / "scripts" / "run_pr_security.sh"

#: The path allowlist as it stood before GITLEAKS-RULES; it must not change.
ALLOWLIST_PATHS = [
    r"(?i)(^|/)current_work/",
    r"(?i)(^|/)_archived/",
    r"(?i)(^|/)_archive/",
    r"(?i)(^|/)archive(d)?/",
    r"(?i)(^|/)C_GOV_FILES/",
    r"(?i)(^|/)\.venv/",
    r"(?i)(^|/)node_modules/",
    r"(?i)(^|/)reports/",
]


def _config() -> dict:
    with CONFIG.open("rb") as fh:
        return tomllib.load(fh)


def test_config_extends_the_default_rules() -> None:
    extend = _config().get("extend")
    assert isinstance(extend, dict), ".gitleaks.toml has no [extend] table"
    assert extend.get("useDefault") is True
    # useDefault and path cannot be combined (gitleaks v8.24.3 README).
    assert "path" not in extend
    assert not extend.get("disabledRules")


def test_path_allowlist_is_unchanged() -> None:
    cfg = _config()
    assert cfg["allowlist"]["paths"] == ALLOWLIST_PATHS
    assert set(cfg["allowlist"]) == {"paths"}
    assert "rules" not in cfg and "allowlists" not in cfg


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


def _secret_step(tmp_path: Path, rel: str) -> str:
    """Run make pr's secret step over a workspace whose only change is ``rel``."""
    gitleaks = _gitleaks()
    if gitleaks is None:
        # Condition: the gitleaks binary is not installed on this runner. The
        # step under test *is* that binary; a fake would test nothing. The
        # static tests above still pin the config everywhere. Removal trigger:
        # gitleaks provisioned on every test runner.
        pytest.skip("gitleaks binary not installed on this runner")
    ws = tmp_path / "ws"
    target = ws / rel
    target.parent.mkdir(parents=True)
    target.write_text(f'token = "{_token()}"\n', encoding="utf-8")
    changed = tmp_path / "changed.txt"
    changed.write_text(rel + "\n", encoding="utf-8")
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


def test_secret_step_fails_on_a_planted_token(tmp_path: Path) -> None:
    out = _secret_step(tmp_path, "planted.txt")
    assert "gitleaks found secrets in changed files" in out, out
    assert "RESULT: FAIL" in out, out


def _gitleaks_dir(tmp_path: Path, rel: str) -> int:
    """gitleaks itself, with this repository's config, over one planted file.

    ``run_pr_security.sh`` drops several allowlisted trees before gitleaks
    runs, so the config's own path allowlist is exercised here directly.
    """
    gitleaks = _gitleaks()
    if gitleaks is None:
        pytest.skip("gitleaks binary not installed on this runner")  # see _secret_step
    tree = tmp_path / "tree"
    target = tree / rel
    target.parent.mkdir(parents=True)
    target.write_text(f'token = "{_token()}"\n', encoding="utf-8")
    proc = subprocess.run(  # noqa: S603
        [gitleaks, "dir", "--redact", "--no-banner", "--exit-code=1", "-c", str(CONFIG), str(tree)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    return proc.returncode


def test_config_detects_a_planted_token(tmp_path: Path) -> None:
    assert _gitleaks_dir(tmp_path, "planted.txt") == 1


@pytest.mark.parametrize(
    "rel", ["reports/planted.txt", "node_modules/x/planted.txt", "current_work/planted.txt"]
)
def test_allowlisted_path_still_suppresses_a_planted_token(tmp_path: Path, rel: str) -> None:
    assert _gitleaks_dir(tmp_path, rel) == 0
