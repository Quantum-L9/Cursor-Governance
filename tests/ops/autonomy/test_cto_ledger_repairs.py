"""Three ledger repairs from L9-CTO-OPERATIONAL-CONVERGENCE-01.

* the repair a broken ledger names is one that can work on that ledger;
* a session-start recovery that timed out or failed says so, instead of printing nothing;
* a sent CTO DIRECTIVE or CTO REMEDIATE is on the ledger's record, with no step for the CTO and
  no refusal.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
HOOKS = ROOT / "environment/agents/adapters/claude-code/hooks"


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_gate = _load(Path(__file__).with_name("test_cto_dispatch_gate.py"), "_dispatch_gate_fixtures")
ws = _gate.ws
cto_campaign, backend = _gate.cto_campaign, _gate.backend
IMPORT = getattr(cto_campaign, "LEDGER_IMPORT_COMMAND", "ledger import")


def _item(ws: Path) -> str:
    return str(
        cto_campaign.ledger_add(ws, kind="request", request="do it", source_quote="do it")["id"]
    )


def _state_on(monkeypatch: pytest.MonkeyPatch) -> Any:
    double = _load(Path(__file__).with_name("test_cto_state_backend.py"), "_repairs_state_double")
    _gate._pin()
    state = double.PublishedContractState()
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: state)
    return state


# --- the named repair works ---------------------------------------------------------------


def test_a_lost_ledger_is_never_told_to_run_recover(ws: Path) -> None:
    """Nothing local is left, so recover cannot work; the export can."""
    item = _item(ws)
    export = ws / "export.json"
    cto_campaign.ledger_export(ws, export)
    shutil.rmtree(ws / "cto-ledger")

    status = cto_campaign.campaign_ledger_status(ws, "cto-1")
    assert (status["status"], status["command"]) == ("missing", IMPORT)
    assert IMPORT in cto_campaign.ledger_recovery_block(ws, "cto-1")
    denial = _gate._assign(ws, item, "M-1", "session_a")
    assert denial and denial.endswith(IMPORT)
    with pytest.raises(cto_campaign.LedgerError, match="^LEDGER_MISSING") as refused:
        cto_campaign.ledger_recover(ws)
    assert IMPORT in str(refused.value)

    cto_campaign.ledger_import(ws, export, from_session="cto-1")
    assert [i["id"] for i in cto_campaign.ledger_pending(ws)] == [item]


@pytest.mark.parametrize("damage", ["deleted", "corrupt"])
def test_recover_is_named_when_a_commit_can_restore_the_ledger(ws: Path, damage: str) -> None:
    item = _item(ws)
    if damage == "deleted":
        cto_campaign.ledger_path(ws).unlink()
    else:
        cto_campaign.ledger_path(ws).write_text("{broken", encoding="utf-8")
    assert cto_campaign.campaign_ledger_status(ws, "cto-1")["command"] == "ledger recover"
    assert cto_campaign.ledger_recover(ws)["restored"] is True
    assert [i["id"] for i in cto_campaign.ledger_pending(ws)] == [item]


def test_recover_restores_a_damaged_authority_marker(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = _item(ws)
    _state_on(monkeypatch)
    cto_campaign.ledger_migrate(ws)
    cto_campaign.ledger_authority_path(ws).write_text("{broken", encoding="utf-8")
    status = cto_campaign.campaign_ledger_status(ws, "cto-1")
    assert status == {"status": "unreadable", "command": "ledger recover"}
    cto_campaign.ledger_recover(ws)
    assert cto_campaign.ledger_authority(ws) == "state"
    assert [i["id"] for i in cto_campaign.ledger_pending(ws)] == [item]


def test_a_ledger_whose_commit_is_damaged_names_no_command(ws: Path) -> None:
    _item(ws)
    cto_campaign.ledger_path(ws).write_text("{broken", encoding="utf-8")
    subprocess.run(["git", "commit", "-qam", "damaged"], cwd=ws / "cto-ledger", check=True)
    assert cto_campaign.campaign_ledger_status(ws, "cto-1") == {"status": "unreadable"}
    block = cto_campaign.ledger_recovery_block(ws, "cto-1")
    assert "UNKNOWN; no ledger command can repair it; tell the operator" in block
    with pytest.raises(cto_campaign.LedgerError, match="^LEDGER_UNREADABLE"):
        cto_campaign.ledger_recover(ws)


def test_state_that_does_not_answer_is_not_called_unreadable(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _item(ws)
    _state_on(monkeypatch)
    cto_campaign.ledger_migrate(ws)

    def down(_tenant: str) -> Any:
        raise backend.StateUnavailable("Gate unreachable")

    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", down)
    block = cto_campaign.ledger_recovery_block(ws, "cto-1")
    assert "campaign ledger unavailable: outstanding work UNKNOWN; run cto_campaign.py" in block
    assert "ledger pending" in block and "recover" not in block


# --- session-start recovery is never silent -------------------------------------------------


@pytest.mark.parametrize(
    ("python", "expected"),
    [
        ("exec sleep 30", "cto recovery: TIMED OUT after 1s — outstanding work UNKNOWN"),
        ("exit 3", "cto recovery: FAILED (exit 3) — outstanding work UNKNOWN"),
        ("echo 'L-1 recorded'", "L-1 recorded"),
        ("exit 0", ""),
    ],
)
def test_session_start_recovery_reports_a_timeout_and_a_failure(
    tmp_path: Path, python: str, expected: str
) -> None:
    source = (HOOKS / "session_start_claude_governance.sh").read_text(encoding="utf-8")
    start = source.index("emit_cto_ledger_recovery() {")
    function = source[start : source.index("\n}\n", start) + 3].replace("  cap=5\n", "  cap=1\n")
    marker = tmp_path / ".l9/cto-mode/session.json"
    marker.parent.mkdir(parents=True)
    marker.write_text('{"session_id": "s-1"}', encoding="utf-8")
    fake = tmp_path / "python"
    fake.write_text(f"#!/bin/sh\n{python}\n", encoding="utf-8")
    fake.chmod(0o755)
    script = (
        f". '{ROOT}/ops/scripts/lib/run_with_timeout.sh'\n"
        "say() { printf '%s\\n' \"$1\"; }\n_l9_budget_left() { echo 20; }\n"
        f"WORKSPACE='{tmp_path}'\nGOV='{ROOT}'\n{function}emit_cto_ledger_recovery '{fake}'\n"
    )
    done = subprocess.run(
        ["bash", "-c", script],
        env={"PATH": "/usr/bin:/bin", "CLAUDE_CODE_SESSION_ID": "s-1"},
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    assert done.stdout.startswith(expected) if expected else done.stdout == ""


# --- DIRECTIVE and REMEDIATE are on the record ------------------------------------------------


def _event(ws: Path, message: str, session: str = "cto-1") -> dict[str, Any]:
    return {
        "tool_name": _gate.PREFIX + "send_message",
        "session_id": session,
        "cwd": str(ws),
        "tool_input": {"session_id": "session_a", "message": message},
    }


def _send(ws: Path, message: str) -> str | None:
    """The gate lets it go, then the observer runs: the CTO does nothing else."""
    event = _event(ws, message)
    tool = event["tool_name"]
    assert _gate.swarm_role_gate.evaluate(tool, event, hold_reader=lambda _ws: None) is None
    return _gate._posttool().record_ledger_message(event)


def _messages(holder: dict[str, Any]) -> list[dict[str, Any]]:
    return [h for h in holder.get("history") or [] if h.get("event") == "message"]


@pytest.mark.parametrize("kind", ["DIRECTIVE", "REMEDIATE"])
def test_a_message_naming_an_item_is_recorded_on_it(ws: Path, kind: str) -> None:
    item = _item(ws)
    assert _send(ws, f"CTO {kind} [M-7] {item}: fix the red check") == f"recorded on {item}"
    held = cto_campaign.ledger_show(ws, item)
    (event,) = _messages(held)
    assert (event["kind"], event["send"], event["to"]) == (kind, "M-7", "session_a")
    assert event["summary"] == f"CTO {kind} [M-7] {item}: fix the red check"
    assert (held["state"], held["dispatches"]) == ("recorded", []), "a record, not a dispatch"
    assert cto_campaign._ledger_working_matches_head(ws), "committed, not left dirty"


def test_a_message_naming_no_item_is_recorded_on_the_ledger_and_opens_nothing(ws: Path) -> None:
    """It may also be the campaign's first record, and may name an item another ledger holds."""
    assert _send(ws, "CTO DIRECTIVE: stop pushing until the freeze ends") == "recorded on ledger"
    assert _send(ws, "CTO DIRECTIVE L-99: carry on") == "recorded on ledger"
    document = cto_campaign.ledger_show(ws)
    assert [m["kind"] for m in _messages(document)] == ["DIRECTIVE", "DIRECTIVE"]
    assert document["items"] == []


def test_a_state_held_ledger_records_it_too(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    item = _item(ws)
    state = _state_on(monkeypatch)
    cto_campaign.ledger_migrate(ws)
    assert _send(ws, f"CTO REMEDIATE {item} [M-2]") == f"recorded on {item}"
    assert _send(ws, "CTO DIRECTIVE all: rebase nothing") == "recorded on ledger"
    stored = state.objects[(backend.campaign_scope("c1"), "ledger")][-1]["payload"]["ledger"]
    assert [m["send"] for m in _messages(stored["items"][0])] == ["M-2"]
    assert len(_messages(stored)) == 1


@pytest.mark.parametrize(
    "message", ["CTO ANSWER: yes, as the last CTO DIRECTIVE said", "CTO ASSIGN L-1 [M-1]", "hi"]
)
def test_other_messages_are_not_recorded_as_directives(ws: Path, message: str) -> None:
    _item(ws)
    assert _gate._posttool().record_ledger_message(_event(ws, message)) is None
    assert _messages(cto_campaign.ledger_show(ws)) == []


def test_a_session_that_is_not_the_root_cto_records_nothing(ws: Path) -> None:
    _item(ws)
    event = _event(ws, "CTO DIRECTIVE L-1", session="someone-else")
    assert _gate._posttool().record_ledger_message(event) is None


def test_a_lost_ledger_is_not_replaced_and_the_observer_says_so(ws: Path) -> None:
    """A new ledger here would make the lost one's import diverge."""
    _item(ws)
    shutil.rmtree(ws / "cto-ledger")
    done = subprocess.run(
        [sys.executable, str(HOOKS / "swarm_pool_posttool.py")],
        input=json.dumps(_event(ws, "CTO DIRECTIVE: go on")),
        env={**os.environ, "HOME": str(ws)},  # no installed clone: this checkout's modules
        capture_output=True,
        text=True,
        check=True,
    )
    notice = json.loads(done.stdout)["hookSpecificOutput"]
    assert notice["hookEventName"] == "PostToolUse"
    assert "did not record it (LedgerError: LEDGER_MISSING" in notice["additionalContext"]
    assert not cto_campaign.ledger_path(ws).exists()
