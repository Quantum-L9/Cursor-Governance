"""Auditor tests for lane L3-P2A (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L3-P2A.md, as narrowed by the CTO
DIRECTIVE answering Q11 (option B): the one entrypoint is `make -f
ops/make/program-execution.mk pec-container CAMPAIGN= WS=`, never composed into the
root graph; and "no secret value is in argv, the YAML, a file or the log". Both
directions where a protection is involved.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNNER = REPO / "environment" / "program-execution" / "container" / "pec_container.py"
#: Credential variables the runner must forward by NAME only. Each gets an inert,
#: low-entropy marker that no secret scanner reads as a credential (CTO DIRECTIVE).
CREDENTIAL_NAMES = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "L9_INFISICAL_CLIENT_ID",
    "L9_INFISICAL_CLIENT_SECRET",
    "DEEPSEEK_API_KEY",
    "ANTHROPIC_API_KEY",
)
SENTINELS = {
    name: f"L9_TEST_SENTINEL_NOT_A_SECRET_{index}"
    for index, name in enumerate(CREDENTIAL_NAMES, start=1)
}


def _campaign(tmp_path: Path) -> Path:
    path = tmp_path / "CAMPAIGN_SOURCE.yaml"
    path.write_text("schema: l9.program-execution.campaign-source.v2\n", encoding="utf-8")
    return path


def _make(tmp_path: Path, *head: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "make",
            "-n",
            "--no-print-directory",
            *head,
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


def test_pec_container_runs_through_the_program_execution_fragment(tmp_path: Path) -> None:
    """CTO DIRECTIVE (Q11, option B): the entrypoint is
    `make -f ops/make/program-execution.mk pec-container CAMPAIGN= WS=`."""
    proc = _make(tmp_path, "-f", "ops/make/program-execution.mk")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "pec_container.py" in proc.stdout
    assert "--dry-run" in proc.stdout


def test_pec_container_is_not_composed_into_the_root_graph(tmp_path: Path) -> None:
    """Option B: no root registration; `make pec-container` at the root stays unknown."""
    proc = _make(tmp_path)
    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert "pec-container" in proc.stderr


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


# --- a rendered plan's artifacts never open a governance checkout to the worker -------------
#
# Spec: "nothing edits or patches a governance file at run time"; HX3 puts the gates, the
# law files and the executor outside hosted write scope. The runner mounts a rendered plan's
# `campaign_blueprint` directory read-write at its host path, so the path the plan names must
# never be (or contain) a governance checkout.


def _plan(tmp_path: Path, blueprint: Path) -> Path:
    source = tmp_path / "source.yaml"
    source.write_text("schema: l9.program-execution.campaign-source.v2\n", encoding="utf-8")
    plan = tmp_path / "campaign.plan.md"
    plan.write_text(
        f"---\ncampaign_source: {source}\ncampaign_blueprint: {blueprint}\n---\n# plan\n",
        encoding="utf-8",
    )
    return plan


def _dry_run(tmp_path: Path, campaign: Path) -> str:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    proc = subprocess.run(
        [
            sys.executable,
            str(RUNNER),
            "run",
            "--campaign",
            str(campaign),
            "--workspace",
            str(workspace),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    return proc.stdout + proc.stderr


def _writable_mounts(output: str) -> set[str]:
    words = output.split("# host steps")[0].split()
    specs = [words[i + 1] for i, word in enumerate(words[:-1]) if word == "--volume"]
    return {spec.split(":", 1)[0] for spec in specs if not spec.endswith(":ro")}


def test_plan_naming_a_governance_checkout_as_blueprint_never_mounts_it_writable(
    tmp_path: Path,
) -> None:
    governance = REPO.resolve()
    assert (governance / "ops" / "autonomy").is_dir(), "precondition: a governance checkout"
    output = _dry_run(tmp_path, _plan(tmp_path, governance))
    assert str(governance) not in _writable_mounts(output), output


def test_plan_blueprint_directory_is_still_mounted_writable(tmp_path: Path) -> None:
    """Other direction: an ordinary Blueprint directory is mounted read-write as designed."""
    blueprint = tmp_path / "blueprint"
    blueprint.mkdir()
    output = _dry_run(tmp_path, _plan(tmp_path, blueprint))
    assert str(blueprint) in _writable_mounts(output), output
