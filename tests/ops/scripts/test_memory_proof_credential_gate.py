"""Credential gate for the exact-head memory lifecycle proof.

Covers ``ops/scripts/memory_proof_credential_gate.py`` and its wiring in
``.github/workflows/memory-cross-repo.yml``: the token-present path runs the
proof, the Dependabot pull_request path without a token is a declared NOT RUN
(never a proof, never silent), and every other empty-token case fails closed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "memory_proof_credential_gate.py"
WORKFLOW = ROOT / ".github" / "workflows" / "memory-cross-repo.yml"

sys.path.insert(0, str(SCRIPT.parent))
import memory_proof_credential_gate as gate  # noqa: E402


def _run(tmp_path: Path, **env: str) -> tuple[subprocess.CompletedProcess[str], dict[str, Path]]:
    files = {
        "output": tmp_path / "github_output",
        "summary": tmp_path / "step_summary",
        "record": tmp_path / "not-run.json",
    }
    full_env = {
        "PATH": "/usr/bin:/bin",
        "GITHUB_OUTPUT": str(files["output"]),
        "GITHUB_STEP_SUMMARY": str(files["summary"]),
        "NOT_RUN_RECORD": str(files["record"]),
        "CURSOR_SHA": "a" * 40,
        **env,
    }
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)], env=full_env, capture_output=True, text=True, check=False
    )
    return proc, files


# --- token present: the proof runs, whoever the actor is -------------------


@pytest.mark.parametrize("actor", ["dependabot[bot]", "cryptoxdog", "github-actions[bot]"])
@pytest.mark.parametrize("event", ["pull_request", "push", "workflow_dispatch"])
def test_token_present_always_runs_the_proof(tmp_path: Path, actor: str, event: str) -> None:
    proc, files = _run(tmp_path, HAS_GH_TOKEN="true", ACTOR=actor, EVENT_NAME=event)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert files["output"].read_text() == "proof=run\n"
    assert not files["summary"].exists()
    assert not files["record"].exists()
    assert "NOT RUN" not in proc.stdout


# --- Dependabot pull_request without a token: declared NOT RUN -------------


def test_dependabot_pull_request_without_token_is_a_declared_not_run(tmp_path: Path) -> None:
    proc, files = _run(
        tmp_path, HAS_GH_TOKEN="false", ACTOR="dependabot[bot]", EVENT_NAME="pull_request"
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert files["output"].read_text() == "proof=not_run\n"
    # Never silent: a warning annotation, a summary section and a record.
    assert "::warning title=Memory lifecycle proof NOT RUN::" in proc.stdout
    assert "did NOT run" in proc.stdout
    assert "This is not a proof" in proc.stdout
    assert gate.REMOVAL_TRIGGER in proc.stdout
    summary = files["summary"].read_text()
    assert summary.startswith("## Memory cross-repo proof — NOT RUN")
    assert gate.REMOVAL_TRIGGER in summary
    record = json.loads(files["record"].read_text())
    assert record["schema"] == "cursor.memory-cross-repo-proof-not-run/v1"
    assert record["proof"] == "not_run"
    assert record["actor"] == "dependabot[bot]"
    assert record["cursor_sha"] == "a" * 40
    assert record["removal_trigger"] == gate.REMOVAL_TRIGGER
    # The not-run record is never mistaken for a proof record.
    assert record["schema"] != "cursor.memory-cross-repo-proof/v1"


# --- every other empty-token case fails closed ------------------------------


@pytest.mark.parametrize(
    ("actor", "event"),
    [
        ("cryptoxdog", "pull_request"),  # a human PR with no secret
        ("dependabot[bot]", "push"),  # the exception is pull_request only
        ("dependabot[bot]", "workflow_dispatch"),
        ("Dependabot[bot]", "pull_request"),  # exact actor match only
        ("dependabot", "pull_request"),
        ("github-actions[bot]", "pull_request"),
    ],
)
def test_empty_token_outside_the_exception_fails_closed(
    tmp_path: Path, actor: str, event: str
) -> None:
    proc, files = _run(tmp_path, HAS_GH_TOKEN="false", ACTOR=actor, EVENT_NAME=event)
    assert proc.returncode == 1
    assert "::error title=Memory proof credential gate::" in proc.stdout
    assert not files["output"].exists()
    assert not files["record"].exists()


@pytest.mark.parametrize(
    "env",
    [
        {"HAS_GH_TOKEN": "", "ACTOR": "dependabot[bot]", "EVENT_NAME": "pull_request"},
        {"HAS_GH_TOKEN": "yes", "ACTOR": "dependabot[bot]", "EVENT_NAME": "pull_request"},
        {"HAS_GH_TOKEN": "false", "ACTOR": "", "EVENT_NAME": "pull_request"},
        {"HAS_GH_TOKEN": "false", "ACTOR": "dependabot[bot]", "EVENT_NAME": ""},
        {"HAS_GH_TOKEN": "true", "ACTOR": "", "EVENT_NAME": "push"},
    ],
)
def test_malformed_inputs_fail_closed(tmp_path: Path, env: dict[str, str]) -> None:
    proc, files = _run(tmp_path, **env)
    assert proc.returncode == 1
    assert "::error" in proc.stdout
    assert not files["output"].exists()


# --- workflow wiring --------------------------------------------------------


def _steps() -> list[dict]:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return doc["jobs"]["proof"]["steps"]


def test_job_name_is_unchanged_so_the_required_context_keeps_reporting() -> None:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert doc["jobs"]["proof"]["name"] == "Exact-head memory lifecycle proof"


def test_gate_runs_before_any_proof_step_and_sees_only_a_boolean() -> None:
    steps = _steps()
    ids = [s.get("id") for s in steps]
    gate_idx = ids.index("credential")
    gate_step = steps[gate_idx]
    assert gate_step["run"].strip() == "python3 ops/scripts/memory_proof_credential_gate.py"
    env = gate_step["env"]
    assert env["HAS_GH_TOKEN"] == "${{ secrets.GH_TOKEN != '' && 'true' || 'false' }}"
    assert env["ACTOR"] == "${{ github.actor }}"
    assert env["EVENT_NAME"] == "${{ github.event_name }}"
    # No secret value anywhere in the gate step.
    assert all("secrets." not in str(v) or k == "HAS_GH_TOKEN" for k, v in env.items())
    assert "continue-on-error" not in gate_step
    # Only the event checkout precedes it.
    assert gate_idx == 1
    assert steps[0]["name"] == "Checkout immutable event revision"


def test_not_run_skips_every_proof_step() -> None:
    steps = _steps()
    by_name = {s["name"]: s for s in steps}
    for name in (
        "Set up Python",
        "Install locked governance toolchain",
        "Read the binding manifest",
    ):
        assert by_name[name]["if"] == "steps.credential.outputs.proof == 'run'", name
    # Everything after the binding chains on its outcome, so it skips too.
    clone = by_name["Clone the bound memory ref without persisting credentials"]
    assert clone["if"] == "steps.binding.outcome == 'success'"
    assert clone["with"]["token"] == "${{ secrets.GH_TOKEN }}"
    assert clone["with"]["persist-credentials"] is False


def test_not_run_never_writes_a_proof_table() -> None:
    record = {s["name"]: s for s in _steps()}["Record the proof"]
    assert record["env"]["PROOF_GATE"] == "${{ steps.credential.outputs.proof }}"
    run = record["run"]
    guard = run.index('if [ "${PROOF_GATE}" = "not_run" ]; then')
    assert guard < run.index("## Memory cross-repo proof")


def test_not_run_record_is_uploaded() -> None:
    upload = {s["name"]: s for s in _steps()}["Upload the proof record"]
    assert "memory-cross-repo-not-run.json" in upload["with"]["path"]
    gate_env = next(s for s in _steps() if s.get("id") == "credential")["env"]
    assert gate_env["NOT_RUN_RECORD"].endswith("/memory-cross-repo-not-run.json")
