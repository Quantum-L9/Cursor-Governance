"""Credential gate for the exact-head memory lifecycle proof.

Covers ``ops/scripts/memory_proof_credential_gate.py`` and its wiring in
``.github/workflows/memory-cross-repo.yml``: the token-present path runs the
proof, the Dependabot pull_request path without a token is a declared NOT RUN
that FAILS the job with the named state ``NOT_RUN: Dependabot run lacks
GH_TOKEN`` (never a proof, never a pass, never silent; ruling
Q-1333-NEUTRAL), and every other empty-token case fails closed.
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


# --- Dependabot pull_request without a token: declared NOT RUN, job FAILS --

NOT_RUN_STATE = "NOT_RUN: Dependabot run lacks GH_TOKEN"


def test_not_run_state_authority_and_owner_are_named() -> None:
    assert gate.NOT_RUN_STATE == NOT_RUN_STATE
    assert gate.NOT_RUN_EXIT != 0
    assert "Q-1333-NEUTRAL" in gate.AUTHORITY
    assert "master CTO" in gate.AUTHORITY
    assert "repository owner" in gate.OWNER
    assert "repository owner provisions GH_TOKEN" in gate.REMOVAL_TRIGGER
    assert "Dependabot secret" in gate.REMOVAL_TRIGGER


def test_dependabot_pull_request_without_token_fails_with_the_named_not_run_state(
    tmp_path: Path,
) -> None:
    proc, files = _run(
        tmp_path, HAS_GH_TOKEN="false", ACTOR="dependabot[bot]", EVENT_NAME="pull_request"
    )
    # Fail closed: NOT RUN is never PASS. The step, and so the job, fails.
    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert proc.returncode == gate.NOT_RUN_EXIT
    assert files["output"].read_text() == "proof=not_run\n"
    # Never silent: an error annotation carrying the named state, a summary
    # section and a record.
    assert f"::error title={NOT_RUN_STATE}::{NOT_RUN_STATE}." in proc.stdout
    assert "::warning" not in proc.stdout
    assert "did NOT run" in proc.stdout
    assert "This is not a proof and the job fails" in proc.stdout
    for named in (gate.AUTHORITY, gate.OWNER, gate.REMOVAL_TRIGGER):
        assert named in proc.stdout
    summary = files["summary"].read_text()
    assert summary.startswith("## Memory cross-repo proof — NOT RUN (job fails)")
    assert f"**{NOT_RUN_STATE}**" in summary
    for named in (gate.AUTHORITY, gate.OWNER, gate.REMOVAL_TRIGGER):
        assert named in summary
    record = json.loads(files["record"].read_text())
    assert record["schema"] == "cursor.memory-cross-repo-proof-not-run/v1"
    assert record["proof"] == "not_run"
    assert record["state"] == NOT_RUN_STATE
    assert record["conclusion"] == "failure"
    assert record["actor"] == "dependabot[bot]"
    assert record["cursor_sha"] == "a" * 40
    assert record["authority"] == gate.AUTHORITY
    assert record["owner"] == gate.OWNER
    assert record["removal_trigger"] == gate.REMOVAL_TRIGGER
    # The not-run record is never mistaken for a proof record.
    assert record["schema"] != "cursor.memory-cross-repo-proof/v1"


def test_only_run_lets_main_succeed(tmp_path: Path) -> None:
    outcomes = {}
    for name, env in {
        "run": {"HAS_GH_TOKEN": "true", "ACTOR": "dependabot[bot]", "EVENT_NAME": "pull_request"},
        "not_run": {
            "HAS_GH_TOKEN": "false",
            "ACTOR": "dependabot[bot]",
            "EVENT_NAME": "pull_request",
        },
        "fail": {"HAS_GH_TOKEN": "false", "ACTOR": "cryptoxdog", "EVENT_NAME": "pull_request"},
    }.items():
        case = tmp_path / name
        case.mkdir()
        assert gate.decide(env["HAS_GH_TOKEN"], env["ACTOR"], env["EVENT_NAME"])[0] == name
        outcomes[name] = gate.main(
            {
                **env,
                "GITHUB_OUTPUT": str(case / "out"),
                "GITHUB_STEP_SUMMARY": str(case / "summary"),
                "NOT_RUN_RECORD": str(case / "record.json"),
                "CURSOR_SHA": "b" * 40,
            }
        )
    assert outcomes["run"] == 0
    assert outcomes["not_run"] != 0
    assert outcomes["fail"] != 0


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
    # The guard also keys on the record file, so it does not depend on the
    # outputs of the credential step, which has failed on NOT_RUN.
    gate_env = next(s for s in _steps() if s.get("id") == "credential")["env"]
    assert record["env"]["NOT_RUN_RECORD"] == gate_env["NOT_RUN_RECORD"]
    run = record["run"]
    guard = run.index('if [ "${PROOF_GATE}" = "not_run" ] || [ -f "${NOT_RUN_RECORD}" ]; then')
    assert guard < run.index("## Memory cross-repo proof")


def test_nothing_turns_a_not_run_back_into_a_pass() -> None:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = doc["jobs"]["proof"]
    assert "continue-on-error" not in job
    assert doc["env"]["MEMORY_PROOF_ADVISORY"] == "false"
    gate_step = next(s for s in job["steps"] if s.get("id") == "credential")
    assert "continue-on-error" not in gate_step
    # No step is gated on a not_run decision except to stay out of the way.
    for step in job["steps"]:
        assert "not_run" not in str(step.get("if", "")), step["name"]


def test_doctrine_text_matches_the_fail_closed_behaviour() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    header = text[: text.index("\nname:")]
    assert "required, never skippable" in header
    assert "NOT_RUN: Dependabot run lacks GH_TOKEN" in header
    assert "FAILS" in header
    assert "NOT RUN is never PASS" in header
    assert "Q-1333-NEUTRAL" in header
    assert "repository owner" in header
    # The superseded success-with-warning wording is gone.
    assert "reports the proof\n# as NOT RUN (warning" not in header
    assert "(warning," not in header
    doc = gate.__doc__ or ""
    assert "``not_run`` (exit 1)" in doc
    assert "Q-1333-NEUTRAL" in doc
    assert "Residual risk: a Dependabot PR merges without this proof" not in doc


def test_not_run_record_is_uploaded() -> None:
    upload = {s["name"]: s for s in _steps()}["Upload the proof record"]
    assert "memory-cross-repo-not-run.json" in upload["with"]["path"]
    gate_env = next(s for s in _steps() if s.get("id") == "credential")["env"]
    assert gate_env["NOT_RUN_RECORD"].endswith("/memory-cross-repo-not-run.json")
