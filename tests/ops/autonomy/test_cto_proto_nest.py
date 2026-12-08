"""PROTO-NEST: a master CTO nests its sub-CTOs, and each sub-CTO nests its children.

Operator directive (master session, 2026-12-08, verbatim): "surgically add to cto protocol:
master cto must nest all sub-cto children under master cto to keep the workspace
organized... and each sub-cto must nest their coding-agent children under them".

(1) MODE.yaml, commands/lcto.md and commands/lcto-pec.md state it. (2) `cto_mode.py
launch-spec` refuses a --cto-session other than the calling session, since create_session
makes the caller the child's parent; a host that names no caller is not judged. (3)
`cto_campaign.py tick --children` reports MISPARENTED for a pool session whose parent is not
the campaign's CTO, and records a session with no parent as operator-launched, never as a
failure. Spec: docs/campaigns/ci-core-analyze-01/lanes/PROTO-NEST.md.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
CTO_MODE = REPO / "ops" / "autonomy" / "cto_mode.py"
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

DIRECTIVE = (
    "surgically add to cto protocol: master cto must nest all sub-cto children under master "
    "cto to keep the workspace organized... and each sub-cto must nest their coding-agent "
    "children under them"
)
MASTER = "session_master01"
OTHER = "session_otherCto02"
REFUSED_EXIT = 4

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- (1) the protocol states the directive ----------------------------------------------


def test_mode_yaml_child_launch_rules_quote_the_directive() -> None:
    rules = cto_mode.load_contract()["operating_protocol"]["child_launch_rules"]
    nesting = [rule for rule in rules if "PROTO-NEST" in rule]
    assert len(nesting) == 1
    rule = _flat(nesting[0])
    assert DIRECTIVE in rule
    for phrase in (
        "parent_session_id of each sub-CTO is the master",
        "its coding agents and its auditor from its own session",
        "LAUNCH_PARENT_NOT_CALLER",
        "recorded as operator-launched, never failed",
        "MISPARENTED",
    ):
        assert phrase in rule, phrase


@pytest.mark.parametrize("doc", ["lcto.md", "lcto-pec.md"])
def test_the_command_docs_quote_the_directive(doc: str) -> None:
    text = _flat((REPO / "commands" / doc).read_text(encoding="utf-8"))
    assert DIRECTIVE in text
    assert "LAUNCH_PARENT_NOT_CALLER" in text


# --- (2) launch-spec names the caller as parent ------------------------------------------


def _launch(tmp_path: Path, cto_session: str, caller: str | None, *extra: str):
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID", "L9_SESSION_ID"):
        env.pop(name, None)
    env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
    if caller is not None:
        env["CLAUDE_CODE_REMOTE_SESSION_ID"] = caller
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    argv = [
        sys.executable,
        str(CTO_MODE),
        "launch-spec",
        "--cto-session",
        cto_session,
        "--lane-repo",
        "acme/lane",
        "--model",
        "child-model-x",
        "--role",
        "cto",
        "--workspace",
        str(workspace),
        *extra,
    ]
    return subprocess.run(argv, capture_output=True, text=True, env=env, timeout=120)


@pytest.mark.parametrize("caller", [OTHER, "cse_01X2K62Gsomebody"], ids=["session_id", "cse_form"])
def test_a_launch_for_another_parent_is_refused(tmp_path: Path, caller: str) -> None:
    result = _launch(tmp_path, MASTER, caller)
    assert result.returncode == REFUSED_EXIT, (result.stdout, result.stderr)
    verdict = json.loads(result.stdout)
    assert verdict == {"mode": "REFUSED", "reason": "LAUNCH_PARENT_NOT_CALLER"}


def test_a_launch_from_the_master_itself_is_not_refused_for_parentage(tmp_path: Path) -> None:
    result = _launch(tmp_path, MASTER, "cse_" + MASTER.removeprefix("session_"))
    assert "LAUNCH_PARENT_NOT_CALLER" not in result.stdout
    assert result.returncode != REFUSED_EXIT, (result.stdout, result.stderr)


def test_a_sub_cto_launch_spec_is_refused_for_parentage_too(tmp_path: Path) -> None:
    result = _launch(tmp_path, MASTER, OTHER, "--mode", "lcto-pec")
    assert json.loads(result.stdout)["reason"] == "LAUNCH_PARENT_NOT_CALLER"


def test_a_host_that_names_no_caller_is_not_judged(tmp_path: Path) -> None:
    """An operator-driven or local session has no host id to compare: it is not failed."""
    result = _launch(tmp_path, MASTER, None)
    assert "LAUNCH_PARENT_NOT_CALLER" not in result.stdout


# --- (3) the check-in names a misparented pool session -----------------------------------


def _campaign(ws: Path, gh: Any) -> str:
    _fx._init(ws)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "session_childA") == 0
    assert _fx._cli(ws, "pool", "set", "--agent", "b", "--session", "session_childB") == 0
    return str(cto_campaign.load_campaign(ws)["cto_session"])


def test_a_misparented_pool_session_is_a_finding(ws: Path, gh: Any) -> None:
    cto = _campaign(ws, gh)
    dump = {
        "data": [
            {"id": "session_childA", "status": "running", "parent_session_id": cto},
            {"id": "session_childB", "status": "running", "parent_session_id": OTHER},
        ]
    }
    lines = cto_campaign.tick(ws, children=dump)["liveness"]
    misparented = [line for line in lines if line.startswith("MISPARENTED")]
    assert len(misparented) == 1
    assert "session_childB" in misparented[0] and OTHER in misparented[0]
    assert cto in misparented[0]


def test_an_operator_launched_pool_session_is_recorded_not_failed(ws: Path, gh: Any) -> None:
    _campaign(ws, gh)
    dump = {"data": [{"id": "session_childA", "status": "idle", "parent_session_id": None}]}
    lines = cto_campaign.tick(ws, children=dump)["liveness"]
    assert not any(line.startswith("MISPARENTED") for line in lines)
    recorded = [line for line in lines if line.startswith("OPERATOR-LAUNCHED")]
    assert recorded and "session_childA" in recorded[0] and "not a finding" in recorded[0]


def test_correctly_nested_pool_sessions_yield_nothing(ws: Path, gh: Any) -> None:
    cto = _campaign(ws, gh)
    dump = {
        "data": [
            {"id": "session_childA", "status": "running", "parent_session_id": cto},
            {"id": "session_childB", "status": "running", "parent_session_id": cto},
        ]
    }
    lines = cto_campaign.tick(ws, children=dump)["liveness"]
    assert not any(line.startswith(("MISPARENTED", "OPERATOR-LAUNCHED")) for line in lines)
