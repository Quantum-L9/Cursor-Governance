"""CAMPAIGN-STATE-CONVERGENCE C1: the master ledger's authority lives in State.

Qualification for the C1 refuse-to-ship conditions, run against the in-process double of
l9-state's published contract (``PublishedContractState`` in test_cto_state_backend.py):

* a complete ledger (every kind, state, authorization and dispatch shape) migrates with a
  byte-equal digest, and the git ledger becomes read-only history (no dual writes);
* a restarted CTO with no original workspace recovers the complete ledger from State;
* a State outage never creates a competing ledger and stops the dispatch gate;
* a stale writer is a conflict, never an overwrite.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_state_backend as backend  # noqa: E402


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _load("test_cto_campaign.py", "_cto_campaign_fixtures_ledger_state")
_sb = _load("test_cto_state_backend.py", "_cto_state_backend_double_ledger_state")
ws = _fx.ws
gh = _fx.gh


@pytest.fixture
def state() -> Any:
    return _sb.PublishedContractState()


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _root_cto(ws: Path, monkeypatch: pytest.MonkeyPatch, sid: str = "session_cto") -> None:
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", sid)
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    cto_mode.request(ws, session_id=sid)


def _state_on(monkeypatch: pytest.MonkeyPatch, port: Any) -> None:
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: port)


def _down(_tenant: str) -> Any:
    raise backend.StateUnavailable("Gate client not configured: GATE_URL")


def _full_git_ledger(ws: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """A git ledger holding every kind, state, authorization and dispatch shape."""
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _root_cto(ws, monkeypatch)
    _fx._init(ws)
    add = cto_campaign.ledger_add
    for kind in ("request", "plan", "approval", "directive", "request", "request", "request"):
        add(ws, kind=kind, request=f"{kind} work", source_quote=f"founder: {kind}")
    approve = {"authorization_status": "approved", "evidence": "founder: yes"}
    cto_campaign.ledger_set(ws, item_id="L-2", **approve)
    cto_campaign.ledger_set(
        ws, item_id="L-3", authorization_status="declined", evidence="founder: no"
    )
    cto_campaign.ledger_dispatch(ws, item_id="L-1", to="session_a", send_id="M-1", kind="ASSIGN")
    cto_campaign.ledger_sent(ws, item_id="L-1", send_id="M-1")
    cto_campaign.ledger_dispatch(ws, item_id="L-2", to="new", send_id="X-2", kind="LAUNCH")
    cto_campaign.ledger_sent(ws, item_id="L-2", send_id="X-2", session="session_b")
    cto_campaign.ledger_dispatch(ws, item_id="L-4", to="session_c", send_id="M-4", kind="ASSIGN")
    cto_campaign.ledger_set(ws, item_id="L-4", state="blocked", reason="waiting")
    cto_campaign.ledger_set(ws, item_id="L-5", state="deferred", reason="later")
    cto_campaign.ledger_set(ws, item_id="L-6", state="done", evidence="merged #1")
    cto_campaign.ledger_set(ws, item_id="L-7", state="superseded", superseded_by="L-1")
    cto_campaign.ledger_reconcile(ws, item_id="L-1", evidence="host saw the send")
    return cto_campaign.load_ledger(ws)


def test_a_complete_ledger_migrates_byte_equal_and_git_becomes_read_only(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    before = _full_git_ledger(ws, monkeypatch)
    artifacts = {
        p.stem: p.read_text(encoding="utf-8") for p in (ws / "cto-ledger" / "items").glob("*.md")
    }
    _state_on(monkeypatch, state)
    result = cto_campaign.ledger_migrate(ws)
    assert result["authority"] == "state"
    assert result["digest"] == cto_campaign._ledger_digest(before)

    record = state.objects[(backend.campaign_scope("c1"), "ledger")][-1]
    assert backend.ledger_digest(record["payload"]["ledger"]) == cto_campaign._ledger_digest(before)
    assert record["payload"]["items"] == artifacts
    assert record["schema_ref"] == backend.SCHEMAS["ledger"]
    # The campaign aggregate is a separate record and was not written by the migration.
    assert (backend.campaign_scope("c1"), "campaign") not in state.objects

    # The switch is the git ledger's last commit; its tree is clean history.
    marker = json.loads(_git(ws / "cto-ledger", "show", "HEAD:AUTHORITY.json"))
    assert marker["authority"] == "state" and marker["digest"] == result["digest"]
    assert _git(ws / "cto-ledger", "status", "--porcelain") == ""
    head, git_ledger = (
        _git(ws / "cto-ledger", "rev-parse", "HEAD"),
        (ws / "cto-ledger" / "ledger.json").read_bytes(),
    )

    # No dual writes: every later change lands in State only.
    added = cto_campaign.ledger_add(ws, kind="request", request="after", source_quote="q")
    assert added["id"] == "L-8"
    cto_campaign.ledger_set(ws, item_id="L-8", state="done", evidence="ok")
    assert _git(ws / "cto-ledger", "rev-parse", "HEAD") == head
    assert (ws / "cto-ledger" / "ledger.json").read_bytes() == git_ledger
    latest = state.objects[(backend.campaign_scope("c1"), "ledger")][-1]["payload"]
    assert [i["id"] for i in latest["ledger"]["items"]][-1] == "L-8"
    assert "L-8" in latest["items"]
    assert cto_campaign.load_ledger(ws)["next_id"] == 9

    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_ALREADY_STATE"):
        cto_campaign.ledger_migrate(ws)


def test_migration_refuses_a_divergent_state_ledger_and_switches_nothing(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    document = _full_git_ledger(ws, monkeypatch)
    other = json.loads(json.dumps(document))
    other["items"][0]["request"] = "someone else's ledger"
    store = backend.CtoStateStore(state)
    backend.write_ledger(store, other, {}, current=None, label="foreign")
    _state_on(monkeypatch, state)
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_MIGRATE_DIVERGED"):
        cto_campaign.ledger_migrate(ws)
    assert not (ws / "cto-ledger" / "AUTHORITY.json").exists()
    assert cto_campaign.ledger_authority(ws) == "git"


def test_a_restarted_cto_recovers_the_complete_ledger_with_no_original_workspace(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, state: Any, tmp_path: Path
) -> None:
    original = _full_git_ledger(ws, monkeypatch)
    _state_on(monkeypatch, state)
    cto_campaign.ledger_migrate(ws)
    assert _fx._cli(ws, "tick") == 0  # the campaign aggregate reaches State too
    full = cto_campaign.load_ledger(ws)

    successor = tmp_path / "successor"
    successor.mkdir()
    _git(successor, "init", "-q")
    _root_cto(successor, monkeypatch, sid="session_next")
    assert _fx._cli(successor, "state-restore", "--campaign", "c1") == 0
    assert not (successor / "cto-ledger").exists()
    assert cto_campaign.ledger_authority(successor) == "state"
    assert cto_campaign.ledger_show(successor) == full
    assert cto_campaign._ledger_digest(cto_campaign.ledger_show(successor)) == (
        cto_campaign._ledger_digest(full)
    )
    assert [i["id"] for i in cto_campaign.ledger_pending(successor)] == [
        i["id"] for i in cto_campaign.ledger_pending(ws, "session_cto")
    ]
    assert original["items"][0]["dispatches"] == full["items"][0]["dispatches"]
    exported = cto_campaign.ledger_export(successor, tmp_path / "export.json")
    assert exported["head"].startswith("state:l9.cto.campaign/c1#ledger@r")
    assert set(exported["artifacts"]) == {i["id"] for i in full["items"]}

    # Succession: the successor adopts in State and continues; still no git ledger.
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_NOT_OWNER"):
        cto_campaign.ledger_add(successor, kind="request", request="x", source_quote="x")
    adopted = cto_campaign.ledger_adopt(successor, from_session="session_cto")
    assert adopted["owner_session"] == "session_next"
    cto_campaign.ledger_add(successor, kind="request", request="next", source_quote="q")
    assert not (successor / "cto-ledger" / "ledger.json").exists()
    assert cto_campaign.load_ledger(successor)["owner_session"] == "session_next"


def test_a_state_outage_never_creates_a_competing_ledger(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    _full_git_ledger(ws, monkeypatch)
    _state_on(monkeypatch, state)
    cto_campaign.ledger_migrate(ws)
    head = _git(ws / "cto-ledger", "rev-parse", "HEAD")
    revisions = len(state.objects[(backend.campaign_scope("c1"), "ledger")])

    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.ledger_add(ws, kind="request", request="x", source_quote="x")
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.ledger_pending(ws)
    assert _git(ws / "cto-ledger", "rev-parse", "HEAD") == head
    assert _git(ws / "cto-ledger", "status", "--porcelain") == ""
    assert len(state.objects[(backend.campaign_scope("c1"), "ledger")]) == revisions
    status = cto_campaign.campaign_ledger_status(ws, "session_cto")
    assert status["status"] == "unavailable"

    # Switched off, a State ledger is still State's: it is never read or written from git.
    monkeypatch.delenv(backend.SWITCH_ENV)
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.ledger_add(ws, kind="request", request="x", source_quote="x")
    assert _git(ws / "cto-ledger", "rev-parse", "HEAD") == head


def test_a_new_campaign_with_state_down_creates_no_git_ledger(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _root_cto(ws, monkeypatch)
    _fx._init(ws)
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.ledger_add(ws, kind="request", request="x", source_quote="x")
    assert not (ws / "cto-ledger" / "ledger.json").exists()


def test_a_new_campaign_with_the_switch_on_starts_its_ledger_in_state(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _root_cto(ws, monkeypatch)
    _fx._init(ws)
    _state_on(monkeypatch, state)
    item = cto_campaign.ledger_add(ws, kind="request", request="go", source_quote="q")
    assert item["id"] == "L-1"
    assert not (ws / "cto-ledger" / "ledger.json").exists()
    assert (backend.campaign_scope("c1"), "ledger") in state.objects


def test_the_dispatch_gate_reads_state_and_stops_when_state_is_down(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    _full_git_ledger(ws, monkeypatch)
    _state_on(monkeypatch, state)
    cto_campaign.ledger_migrate(ws)
    cto_campaign.ledger_dispatch(ws, item_id="L-2", to="session_d", send_id="M-9", kind="ASSIGN")
    assert cto_campaign.ledger_gate_denial(ws, item_id="L-2", send_id="M-9", kind="ASSIGN") is None
    missing = cto_campaign.ledger_gate_denial(ws, item_id="L-2", send_id="M-404", kind="ASSIGN")
    assert missing and "no committed ASSIGN intent" in missing
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    denied = cto_campaign.ledger_gate_denial(ws, item_id="L-2", send_id="M-9", kind="ASSIGN")
    assert denied and "STATE_REQUIRED" in denied


def test_a_stale_ledger_writer_is_a_conflict_never_an_overwrite(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    _full_git_ledger(ws, monkeypatch)
    _state_on(monkeypatch, state)
    cto_campaign.ledger_migrate(ws)
    store = backend.CtoStateStore(state)
    stale = backend.read_ledger(store, "c1")
    cto_campaign.ledger_add(ws, kind="request", request="first", source_quote="q")
    document = json.loads(json.dumps(stale["payload"]["ledger"]))
    document["items"].append(dict(document["items"][0], id="L-99"))
    with pytest.raises(ValueError, match="LEDGER_CONFLICT"):
        backend.write_ledger(store, document, {}, current=stale, label="stale")
    ids = [i["id"] for i in cto_campaign.load_ledger(ws)["items"]]
    assert "L-99" not in ids and ids[-1] == "L-8"


def test_a_create_raced_by_another_writer_is_a_conflict_never_an_overwrite(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    """A writer that read "absent" must create: a ledger created since is never overwritten."""
    document = _full_git_ledger(ws, monkeypatch)
    store = backend.CtoStateStore(state)
    rival = json.loads(json.dumps(document))
    rival["owner_session"] = "session_rival"
    backend.write_ledger(store, rival, {}, current=None, label="rival")
    with pytest.raises(ValueError, match="LEDGER_CONFLICT"):
        backend.write_ledger(store, document, {}, current=None, label="late")
    stored = backend.read_ledger(store, "c1")["payload"]["ledger"]
    assert stored["owner_session"] == "session_rival"


def test_an_approval_that_leaves_the_item_text_alone_is_written_to_state(
    ws: Path, monkeypatch: pytest.MonkeyPatch, state: Any
) -> None:
    """2026-12-23: ``ledger set --authorization approved`` printed the item and wrote nothing.

    The document edited was the read result itself, so State's comparison saw no change."""
    _root_cto(ws, monkeypatch)
    _state_on(monkeypatch, state)
    _fx._init(ws)
    cto_campaign.ledger_add(ws, kind="approval", request="go", source_quote="founder: go")
    before = len(state.objects[(backend.campaign_scope("c1"), "ledger")])
    cto_campaign.ledger_set(
        ws, item_id="L-1", authorization_status="approved", evidence="founder: go"
    )
    revisions = state.objects[(backend.campaign_scope("c1"), "ledger")]
    assert len(revisions) == before + 1
    item = revisions[-1]["payload"]["ledger"]["items"][0]
    assert item["authorization"]["status"] == "approved"
    assert cto_campaign.load_ledger(ws)["items"][0]["authorization"]["status"] == "approved"


def test_editing_the_parsed_ledger_never_edits_what_state_returned() -> None:
    found = {"payload": {"ledger": {"x": 1}, "items": {"L-1": "text"}}}
    original = json.loads(json.dumps(found))
    validate = cto_campaign._validate_ledger
    try:
        cto_campaign._validate_ledger = lambda document: document
        document, items = cto_campaign._state_ledger_parts(found)
    finally:
        cto_campaign._validate_ledger = validate
    document["x"] = 2
    items["L-1"] = "changed"
    assert found == original
