"""CAMPAIGN-STATE-CONVERGENCE C2: "first it goes in the ledger, then it gets delegated".

The PreToolUse swarm role gate lets a root /lcto CTO's ``CTO ASSIGN`` or launch through
only when a committed, current, unconsumed ledger intent authorises exactly that dispatch,
from this coordinator, to that recipient. It records the attempt before the host call; the
PostToolUse observer confirms it from the host result. Proven here:

* a superseded, canceled, deferred or declined item stops authorising work;
* the recipient, the coordinator and the exact dispatch identity are checked;
* a dispatch is consumed once: a second ASSIGN or launch needs its own intent;
* an interrupted dispatch (attempt recorded, host result never seen) is refused on retry
  until it is reconciled against host evidence, so it never executes twice;
* with State as the ledger's authority the same rules hold, and State down stops dispatch.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = (ROOT / "ops" / "autonomy").resolve()
HOOK = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
PREFIX = "mcp__claude-code-remote__"
_PINNED = ("session_role", "swarm_role_gate", "cto_campaign", "cto_mode", "cto_state_backend")


def _pin() -> None:
    """Keep this checkout's modules even when the hook put the SSOT clone first on sys.path."""
    if str(AUTONOMY) in sys.path:
        sys.path.remove(str(AUTONOMY))
    sys.path.insert(0, str(AUTONOMY))
    for name in _PINNED:
        loaded = sys.modules.get(name)
        file = getattr(loaded, "__file__", None) if loaded else None
        if loaded is not None and (not file or Path(file).resolve().parent != AUTONOMY):
            del sys.modules[name]


_pin()
import cto_campaign  # noqa: E402
import cto_state_backend as backend  # noqa: E402
import swarm_role_gate  # noqa: E402

CHILD_PROMPT = f"ROLE: CODING AGENT\n{swarm_role_gate.CHILD_REPORTING_SENTINEL}: report."


def _posttool() -> Any:
    spec = importlib.util.spec_from_file_location(
        "swarm_pool_posttool_c2", HOOK / "swarm_pool_posttool.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _pin()  # the hook inserts the SSOT clone first; the observer must use this checkout
    for name in ("cto_campaign", "swarm_role_gate"):
        __import__(name)
    return module


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cto-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    root = tmp_path / "ws"
    root.mkdir()
    for args in (
        ("init", "-q"),
        ("config", "user.email", "fixture@example.invalid"),
        ("config", "user.name", "fixture"),
    ):
        subprocess.run(["git", *args], cwd=root, check=True)
    import cto_mode

    cto_mode.request(root, session_id="cto-1")
    argv = ["--workspace", str(root), "init", "--campaign", "c1", "--cto-session", "cto-1"]
    assert cto_campaign.main([*argv, "--repo", "Quantum-L9/Cursor-Governance"]) == 0
    return root


def _assign(ws: Path, item: str, send: str, to: str, session: str = "cto-1") -> str | None:
    event = {
        "session_id": session,
        "cwd": str(ws),
        "tool_input": {"session_id": to, "message": f"CTO ASSIGN lane {item} [{send}]"},
    }
    return swarm_role_gate.evaluate(PREFIX + "send_message", event, hold_reader=lambda _ws: None)


def _launch_event(ws: Path, prompt: str) -> dict[str, Any]:
    return {
        "session_id": "cto-1",
        "cwd": str(ws),
        "tool_input": {"prompt": prompt, "append_system_prompt": CHILD_PROMPT},
    }


def _launch(ws: Path, prompt: str) -> str | None:
    return swarm_role_gate.evaluate(
        PREFIX + "create_session", _launch_event(ws, prompt), hold_reader=lambda _ws: None
    )


def _approved(ws: Path, *, to: str = "session_a", send: str = "M-1", kind: str = "ASSIGN") -> str:
    item = cto_campaign.ledger_add(ws, kind="plan", request="lane", source_quote="founder: go")
    cto_campaign.ledger_set(
        ws, item_id=item["id"], authorization_status="approved", evidence="founder: approved"
    )
    cto_campaign.ledger_dispatch(ws, item_id=item["id"], to=to, send_id=send, kind=kind)
    return str(item["id"])


def _dispatch(ws: Path, item: str) -> dict[str, Any]:
    return cto_campaign.load_ledger(ws)["items"][int(item.split("-")[1]) - 1]["dispatches"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ({"state": "superseded", "superseded_by": "L-9"}, "superseded"),
        ({"state": "canceled", "reason": "withdrawn"}, "canceled"),
        ({"state": "deferred", "reason": "later"}, "deferred"),
        ({"state": "done", "evidence": "merged"}, "done"),
    ],
)
def test_a_superseded_or_withdrawn_item_stops_authorising_work(
    ws: Path, field: dict[str, str], value: str
) -> None:
    item = _approved(ws)
    cto_campaign.ledger_set(ws, item_id=item, **field)
    denied = _assign(ws, item, "M-1", "session_a")
    assert denied and f"{item} is {value}" in denied and "no longer authorises" in denied


def test_a_declined_approval_stops_a_committed_intent(ws: Path) -> None:
    item = _approved(ws)
    cto_campaign.ledger_set(
        ws, item_id=item, authorization_status="declined", evidence="founder: no, stop"
    )
    denied = _assign(ws, item, "M-1", "session_a")
    assert denied and "authorization is declined" in denied


def test_an_open_decision_does_not_hold_an_approved_dispatch_that_needs_none(ws: Path) -> None:
    """A blocker reaches what depends on it: approved, independent work goes out meanwhile."""
    cto_campaign.decide_ask(
        ws,
        decision_id="C1-9",
        question="Approve the production deploy?",
        options=["A:yes", "B:no"],
        recommended="A",
        supersedes=None,
    )
    item = _approved(ws)
    assert _assign(ws, item, "M-1", "session_a") is None
    assert [decision["id"] for decision in cto_campaign.pending(ws)] == ["C1-9"]


def test_the_recipient_and_the_coordinator_must_match(ws: Path) -> None:
    item = _approved(ws)
    wrong = _assign(ws, item, "M-1", "session_other")
    assert wrong and "is to session_a, not session_other" in wrong
    assert cto_campaign.ledger_gate_denial(
        ws, item_id=item, send_id="M-1", kind="ASSIGN", recipient="session_a", caller="cto-2"
    ) == (
        "denied: the campaign ledger's coordinator is cto-1, not this session; "
        "run cto_campaign.py ledger adopt"
    )


def test_an_assign_is_consumed_once_and_confirmed_from_the_host_result(ws: Path) -> None:
    item = _approved(ws)
    assert _assign(ws, item, "M-1", "session_a") is None
    attempted = _dispatch(ws, item)[0]
    assert attempted["attempted_at_utc"] and attempted["attempts"] == 1
    hook = _posttool()
    event = {
        "tool_name": PREFIX + "send_message",
        "session_id": "cto-1",
        "cwd": str(ws),
        "tool_input": {"session_id": "session_a", "message": f"CTO ASSIGN lane {item} [M-1]"},
        "tool_response": {"status": "delivered"},
    }
    assert hook.confirm_ledger_dispatch(event) == f"confirmed {item}"
    assert _dispatch(ws, item)[0]["sent_at_utc"]
    again = _assign(ws, item, "M-1", "session_a")
    assert again and "was already sent" in again and "needs its own ledger dispatch" in again


def test_an_interrupted_dispatch_is_never_executed_twice(ws: Path) -> None:
    """Attempt recorded, host result never observed (the session died mid-call)."""
    item = _approved(ws)
    assert _assign(ws, item, "M-1", "session_a") is None
    retry = _assign(ws, item, "M-1", "session_a")
    assert retry and "has no host confirmation" in retry and "reconcile-dispatch" in retry
    assert _dispatch(ws, item)[0]["attempts"] == 1  # the refused retry recorded nothing

    with pytest.raises(cto_campaign.LedgerError, match="EVIDENCE"):
        cto_campaign.ledger_reconcile_dispatch(
            ws, item_id=item, send_id="M-1", evidence=" ", not_sent=True
        )
    # Host evidence shows the message never arrived: the attempt is cleared, one retry allowed.
    cto_campaign.ledger_reconcile_dispatch(
        ws, item_id=item, send_id="M-1", evidence="session_a inbox has no M-1", not_sent=True
    )
    assert _assign(ws, item, "M-1", "session_a") is None
    # Interrupted again, and this time the host shows it did arrive: consumed, never re-sent.
    cto_campaign.ledger_reconcile_dispatch(
        ws, item_id=item, send_id="M-1", evidence="session_a acked M-1", sent_to="session_a"
    )
    final = _assign(ws, item, "M-1", "session_a")
    assert final and "was already sent" in final
    assert _dispatch(ws, item)[0]["attempts"] == 2


def test_a_launch_consumes_exactly_one_launch_intent(ws: Path) -> None:
    item = _approved(ws, to="new", send="X-1", kind="LAUNCH")
    assert _launch(ws, f"lane brief for {item}") is None
    hook = _posttool()
    event = dict(_launch_event(ws, f"lane brief for {item}"))
    event["tool_name"] = PREFIX + "create_session"
    event["tool_response"] = {"session_id": "session_new1"}
    assert hook.confirm_ledger_dispatch(event) == f"confirmed {item}"
    dispatch = _dispatch(ws, item)[0]
    assert dispatch["sent_at_utc"] and dispatch["to"] == "session_new1"
    second = _launch(ws, f"lane brief for {item}")
    assert second and "was already sent" in second


def test_two_open_launch_intents_must_be_named(ws: Path) -> None:
    item = _approved(ws, to="new", send="X-1", kind="LAUNCH")
    cto_campaign.ledger_dispatch(ws, item_id=item, to="new", send_id="X-2", kind="LAUNCH")
    ambiguous = _launch(ws, f"brief {item}")
    assert ambiguous and "matches 2 open dispatches" in ambiguous
    assert _launch(ws, f"brief {item} [X-2]") is None
    sends = {d["send"]: d for d in _dispatch(ws, item)}
    assert sends["X-2"]["attempted_at_utc"] and not sends["X-1"].get("attempted_at_utc")


def test_with_state_as_authority_the_same_rules_hold_and_state_down_stops_dispatch(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    double = importlib.util.spec_from_file_location(
        "_c2_state_double", ROOT / "tests" / "ops" / "autonomy" / "test_cto_state_backend.py"
    )
    assert double and double.loader
    module = importlib.util.module_from_spec(double)
    double.loader.exec_module(module)
    _pin()
    state = module.PublishedContractState()
    item = _approved(ws)
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: state)
    cto_campaign.ledger_migrate(ws)
    assert _assign(ws, item, "M-1", "session_a") is None
    stored = state.objects[(backend.campaign_scope("c1"), "ledger")][-1]["payload"]["ledger"]
    assert stored["items"][0]["dispatches"][0]["attempted_at_utc"]
    retry = _assign(ws, item, "M-1", "session_a")
    assert retry and "has no host confirmation" in retry

    def _down(_tenant: str) -> Any:
        raise backend.StateUnavailable("Gate unreachable")

    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    other = _assign(ws, item, "M-1", "session_a")
    assert other and "STATE_REQUIRED" in other
