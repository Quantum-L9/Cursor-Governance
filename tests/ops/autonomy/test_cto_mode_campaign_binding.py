"""L9-STATE-CAMPAIGN-CONTINUITY-01, seam S1: a launch or ASSIGN states its campaign.

A child's session hooks bind it to a campaign only from an explicit ``Campaign: <id>`` line in
the head of the prompt it is launched or assigned with. Before this, whether a child was bound
depended on the brief's author writing that line. Now ``cto_mode.py launch-spec`` and
``assign-spec`` add it from the workspace's own campaign ledger, outside the brief, and refuse
a brief that names another campaign. A workspace with no campaign behaves exactly as before.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CTO_MODE = ROOT / "ops" / "autonomy" / "cto_mode.py"
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402  (read-only: the expected stub revision)
import session_state  # noqa: E402

CAMPAIGN = "CAMPAIGN-A"
BRIEF = """Lane L1

Brief-Kind: builder

## SPEC
docs/campaigns/x/lanes/L1.md
- the child is bound to the campaign its launch states

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`.
"""


def _env() -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_SESSION_ID",
        "L9_SESSION_ID",
        "CLAUDE_CODE_REMOTE_SESSION_ID",
    ):
        env.pop(name, None)
    return env


def _workspace(tmp_path: Path, campaign: str | None) -> Path:
    workspace = tmp_path / "ws"
    (workspace / ".l9" / "cto-mode").mkdir(parents=True, exist_ok=True)
    if campaign is not None:
        (workspace / ".l9" / "cto-mode" / "campaign.json").write_text(
            json.dumps({"campaign": campaign}), encoding="utf-8"
        )
    return workspace


def _run(tmp_path: Path, command: str, campaign: str | None, brief: str) -> tuple[int, dict]:
    workspace = _workspace(tmp_path, campaign)
    path = tmp_path / "L1.md"
    path.write_text(brief, encoding="utf-8")
    if command == "launch-spec":
        argv = ["launch-spec", "--cto-session", "session_cto", "--lane-repo", "acme/lane"]
        argv += ["--model", "child-model-x"]
    else:
        argv = ["assign-spec", "--session", "session_child"]
    done = subprocess.run(
        [sys.executable, str(CTO_MODE), *argv, "--workspace", str(workspace), "--brief", str(path)],
        capture_output=True,
        text=True,
        env=_env(),
        timeout=120,
    )
    return done.returncode, json.loads(done.stdout)


def _delivered(command: str, spec: dict) -> str:
    if command == "launch-spec":
        return spec["create_session"]["prompt"]
    return spec["send_message"]["message"]


@pytest.mark.parametrize("command", ["launch-spec", "assign-spec"])
def test_the_workspace_campaign_is_stated_to_the_child(tmp_path: Path, command: str) -> None:
    code, spec = _run(tmp_path, command, CAMPAIGN, BRIEF)
    assert code == 0
    prompt = _delivered(command, spec)
    assert f"Campaign: {CAMPAIGN}" in prompt.splitlines()
    named, problem = session_state.binding_of(prompt)
    assert problem is None and named is not None, "the child's own hook reads the binding"
    assert named["campaign"] == CAMPAIGN
    assert spec["brief"]["campaign"]["line"] == f"Campaign: {CAMPAIGN}"
    assert spec["brief"]["sha256"] == hashlib.sha256(BRIEF.encode()).hexdigest(), (
        "the line is added outside the brief"
    )
    assert BRIEF in prompt


def _decide(tmp_path: Path, campaign: str | None, brief: str) -> tuple[str | None, dict]:
    """The producer's decision itself: both commands call it before they print anything."""
    return cto_mode.campaign_binding(_workspace(tmp_path, campaign), brief)


def test_a_brief_that_already_states_the_campaign_is_sent_as_written(tmp_path: Path) -> None:
    brief = BRIEF.replace("Lane L1\n", f"Lane L1\n\nCampaign: {CAMPAIGN}\n", 1)
    refused, record = _decide(tmp_path, CAMPAIGN, brief)
    assert refused is None
    assert record == {"id": CAMPAIGN, "workspace": CAMPAIGN, "brief": CAMPAIGN, "line": None}
    code, spec = _run(tmp_path, "assign-spec", CAMPAIGN, brief)
    assert code == 0
    assert _delivered("assign-spec", spec).count(f"Campaign: {CAMPAIGN}") == 1


@pytest.mark.parametrize(
    "stated, reason",
    [
        ("Campaign: OTHER-CAMPAIGN\n", "BRIEF_CAMPAIGN_MISMATCH"),
        (f"Campaign: {CAMPAIGN}\nCampaign: OTHER-CAMPAIGN\n", "BRIEF_CAMPAIGN_AMBIGUOUS"),
        ("Campaign: ../elsewhere\n", "BRIEF_CAMPAIGN_AMBIGUOUS"),
    ],
)
def test_a_brief_naming_another_campaign_is_refused(
    tmp_path: Path, stated: str, reason: str
) -> None:
    refused, _record = _decide(tmp_path, CAMPAIGN, stated + BRIEF)
    assert refused == reason
    assert reason in cto_mode.REFUSAL_EXPECTED, "the refusal names the form that clears it"


@pytest.mark.parametrize("command", ["launch-spec", "assign-spec"])
def test_a_refused_brief_is_not_sent_by_either_command(tmp_path: Path, command: str) -> None:
    code, verdict = _run(tmp_path, command, CAMPAIGN, "Campaign: OTHER-CAMPAIGN\n" + BRIEF)
    assert code != 0
    assert verdict["mode"] == "REFUSED" and verdict["reason"] == "BRIEF_CAMPAIGN_MISMATCH"
    assert "expected" in verdict and "create_session" not in verdict


def test_a_workspace_with_no_campaign_sends_the_brief_unchanged(tmp_path: Path) -> None:
    assert _decide(tmp_path, None, BRIEF) == (
        None,
        {"id": None, "workspace": None, "brief": None, "line": None},
    )
    code, spec = _run(tmp_path, "launch-spec", None, BRIEF)
    assert code == 0
    assert "campaign" not in spec["brief"], "nothing is added where there is nothing to state"
    assert spec["create_session"]["prompt"] == BRIEF


def test_a_campaign_id_a_child_could_not_bind_to_is_refused(tmp_path: Path) -> None:
    refused, _record = _decide(tmp_path, "campaign with spaces", BRIEF)
    assert refused == "WORKSPACE_CAMPAIGN_ID_UNUSABLE"
