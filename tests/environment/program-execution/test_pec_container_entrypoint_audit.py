"""Auditor tests for lane L3-P2A (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L3-P2A.md — "`make pec-container
CAMPAIGN=... WS=...` is the one entrypoint" and "no secret value is in argv, the
YAML, a file or the log". Both directions where a protection is involved.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNNER = REPO / "environment" / "program-execution" / "container" / "pec_container.py"
SENTINELS = {
    "GH_TOKEN": "SENTINEL-GH-TOKEN-0001",
    "GITHUB_TOKEN": "SENTINEL-GITHUB-TOKEN-0002",
    "L9_INFISICAL_CLIENT_ID": "SENTINEL-INFISICAL-ID-0003",
    "L9_INFISICAL_CLIENT_SECRET": "SENTINEL-INFISICAL-SECRET-0004",
    "DEEPSEEK_API_KEY": "SENTINEL-DEEPSEEK-0005",
    "ANTHROPIC_API_KEY": "SENTINEL-ANTHROPIC-0006",
}


def _campaign(tmp_path: Path) -> Path:
    path = tmp_path / "CAMPAIGN_SOURCE.yaml"
    path.write_text("schema: l9.program-execution.campaign-source.v2\n", encoding="utf-8")
    return path


def test_make_pec_container_resolves_from_the_repository_root(tmp_path: Path) -> None:
    """The spec's entrypoint is `make pec-container`, not `make -f <fragment>`."""
    proc = subprocess.run(
        [
            "make",
            "-n",
            "--no-print-directory",
            "pec-container",
            f"CAMPAIGN={_campaign(tmp_path)}",
            f"WS={tmp_path}",
            "DRY_RUN=1",
        ],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "pec_container.py" in proc.stdout


def test_dry_run_output_carries_no_secret_value(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    env = {**os.environ, **SENTINELS}
    proc = subprocess.run(
        [
            sys.executable,
            str(RUNNER),
            "run",
            "--campaign",
            str(_campaign(tmp_path)),
            "--workspace",
            str(workspace),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=120,
    )
    output = proc.stdout + proc.stderr
    assert "docker run" in output, output
    for name, value in SENTINELS.items():
        assert value not in output, f"{name} value leaked into the dry-run output"
    # Credentials travel by NAME only; an `execute` run forwards no GitHub token at all.
    assert "--env GH_TOKEN" not in output and "--env GITHUB_TOKEN" not in output
    assert "DEEPSEEK_API_KEY" not in output.split("# host steps")[0]
