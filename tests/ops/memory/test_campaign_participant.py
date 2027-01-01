"""State–Memory operational closure: a campaign participant gets its knowledge automatically.

The real client and hook envelope run against a stub hosted Memory, and the real
``session_state.campaign_view`` against an in-process State. Binding is only ever read from
the marker the State continuity hook writes.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from memory_boundary_fixtures import hydration_payload

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_state_backend as backend  # noqa: E402
import session_state as continuity  # noqa: E402

from ops.memory import hosted_hook_transport as hht  # noqa: E402
from ops.memory import state_task as st  # noqa: E402
from ops.memory.control_plane_client import MemoryControlPlaneClient  # noqa: E402

S, A, B, LANE = "sess-1", "CAMPAIGN-A", "CAMPAIGN-B", "L1"
OBJECTIVE = "Run the adapter SessionStart tests and report the result."
BRIEF = (
    f"Lane {LANE}\n\nCampaign: {A}\n\nBrief-Kind: builder\n\nOBJECTIVE\n\n{OBJECTIVE}\n\nSPEC\n\nx"
)


class State:
    def __init__(self) -> None:
        self.records: dict[tuple[str, str], tuple[int, dict[str, Any]]] = {}
        self.calls: list[tuple[str, str]] = []
        self.down = False

    def put(self, campaign: str, object_id: str, payload: dict[str, Any]) -> None:
        key = (backend.campaign_scope(campaign), object_id)
        revision = self.records[key][0] + 1 if key in self.records else 0
        self.records[key] = (revision, payload)

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        assert action == "state.get", "retrieval never writes State"
        key = (request["scope_ref"], request["object_id"])
        self.calls.append(key)
        if self.down:
            raise ConnectionError("state unreachable")
        if key not in self.records:
            return {"status": "failed", "code": "OBJECT_NOT_FOUND"}
        revision, payload = self.records[key]
        ref = {
            "scope_ref": key[0],
            "object_id": key[1],
            "revision": revision,
            "state_digest": "d" * 64,
        }
        return {"status": "found", "state_ref": ref, "payload": payload}


class Memory:
    def __init__(self) -> None:
        self.reads: list[dict[str, Any]] = []
        self.result: hht.HostedResult | None = None

    def read(self, operation: str, arguments: dict[str, Any]) -> hht.HostedResult:
        assert operation == "hydrate"
        self.reads.append(dict(arguments))
        if self.result is not None:
            return self.result
        return hht.HostedResult(
            hht.VERDICT_OK, "memory.hydrate", payload=hydration_payload(f"rec-{len(self.reads)}")
        )


class Rig:
    def __init__(self, env: dict[str, str], bound: Any, fake_cli: Any) -> None:
        self.env, self.state, self.memory = env, State(), Memory()
        self._bound, self.cli = bound, fake_cli
        for campaign in (A, B):
            self.state.put(
                campaign,
                "campaign",
                {
                    "kind": "cto.campaign",
                    "campaign": campaign,
                    "campaign_record": {"repos": ["Quantum-L9/Cursor-Governance"], "pool": []},
                },
            )

    def client(self, session_id: str) -> MemoryControlPlaneClient:
        return MemoryControlPlaneClient(
            self._bound,
            runner=self.cli.run,
            session_id=session_id,
            surface=st.SURFACE,
            hosted_transport=self.memory,
        )

    def bind(self, campaign: str = A, lane: str = LANE, session: str = S, revision: int = 0):
        continuity.write_marker(
            session,
            self.env,
            campaign={"campaign": campaign, "lane": lane, "source": "prompt", "bound_at": "t"},
            hydration={"refs": {"campaign": {"revision": revision}}},
        )

    def prompt(self, text: str, session: str = S, **kw: Any) -> str | None:
        return st.participate(
            {"session_id": session, "prompt": text, "cwd": "/"},
            env=self.env,
            port_factory=lambda _tenant: self.state,
            client_factory=self.client,
            **{"binding_wait": 0.3, **kw},
        )

    @property
    def network(self) -> int:
        return len(self.state.calls) + len(self.memory.reads)


@pytest.fixture
def rig(tmp_path: Path, monkeypatch, bound, fake_cli) -> Rig:
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("L9_MEMORY_SESSION_STATE_DIR", str(tmp_path / "receipts"))
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", "hosted")
    env = {"L9_SESSION_STATE": "1", "L9_CTO_STATE_BACKEND": "1", "HOME": str(home)}
    return Rig(env, bound, fake_cli)


def _age(seconds: float, session: str = S) -> None:
    receipt = st.read_receipt(session)
    receipt["checked_at"] -= seconds
    st._write_receipt(session, receipt)


# --- joining -----------------------------------------------------------------------


def test_joining_a_campaign_retrieves_for_the_stated_objective(rig: Rig) -> None:
    rig.bind()
    text = rig.prompt(BRIEF) or ""
    assert "2 record(s) retrieved for campaign CAMPAIGN-A lane L1 (joined)" in text
    assert "rec-1" in text and "memory_record_reuse" in text
    assert "11111111-1111-1111-1111-111111111111" in text  # the hydrate receipt to cite
    lessons, rulings = rig.memory.reads
    assert lessons["memory_classes"] == ["procedural", "insight"]
    assert rulings["memory_classes"] == ["constraint", "decision"]
    for read in (lessons, rulings):
        assert read["task"] == OBJECTIVE
        assert read["namespaces"] == ["quantum-l9"]
        assert read["prefer_repository"] == "Quantum-L9/Cursor-Governance"
        assert "repository" not in read
    assert sum(r["token_budget"] for r in rig.memory.reads) <= st.TOKEN_BUDGET
    assert sum(r["max_records"] for r in rig.memory.reads) <= st.MAX_RECORDS
    assert rig.cli.calls == []


def test_no_cto_lane_or_lane_record_is_needed(rig: Rig) -> None:
    rig.bind(lane="")
    assert "retrieved" in (rig.prompt(f"Campaign: {A}\nOBJECTIVE: {OBJECTIVE}") or "")


def test_a_successor_without_an_objective_uses_the_one_state_holds(rig: Rig) -> None:
    recorded = f"Lane L1 | Campaign: {A} | Brief-Kind: builder | Repair the hydration budget"
    rig.state.put(A, "work.L1", {"kind": "l9.session", "objective": recorded})
    rig.bind()
    assert "retrieved" in (rig.prompt(f"Lane {LANE}\nCampaign: {A}\nContinue.") or "")
    assert rig.memory.reads[0]["task"] == "Repair the hydration budget"


def test_a_label_only_recorded_objective_falls_back_to_the_next_action(rig: Rig) -> None:
    recorded = f"Lane L1 | Campaign: {A} | Brief-Kind: builder | OBJECTIVE"
    rig.state.put(
        A, "work.L1", {"kind": "l9.session", "objective": recorded, "next_action": "Ship step 3"}
    )
    rig.bind()
    rig.prompt("go on")
    assert rig.memory.reads[0]["task"] == "Ship step 3"


def test_the_prompt_waits_for_the_state_hook_running_beside_it(rig: Rig) -> None:
    timer = threading.Timer(0.4, rig.bind)
    timer.start()
    assert "retrieved" in (rig.prompt(BRIEF, binding_wait=5.0) or "")
    timer.join()


def test_an_unverified_binding_is_never_used(rig: Rig) -> None:
    text = rig.prompt(BRIEF) or ""
    assert "NOT RETRIEVED: State has not verified campaign CAMPAIGN-A" in text
    assert f"--session {S}" in text
    assert rig.network == 0


def test_after_a_cold_start_a_bare_continue_retrieves_on_the_first_brief(rig: Rig) -> None:
    assert "NOT RETRIEVED" in (rig.prompt(BRIEF) or "")
    assert rig.network == 0
    rig.bind()
    assert "(joined)" in (rig.prompt("continue") or "")
    assert OBJECTIVE in rig.memory.reads[0]["task"]


def test_the_wait_ends_when_the_state_hook_says_state_did_not_answer(rig: Rig) -> None:
    pending = {"campaign": A, "lane": LANE, "tried": time.time() + 60}
    continuity.write_marker(S, rig.env, **{continuity.PENDING_KEY: pending})
    started = time.monotonic()
    assert "NOT RETRIEVED" in (rig.prompt(BRIEF, binding_wait=10.0) or "")
    assert time.monotonic() - started < 2


def test_a_session_bound_elsewhere_is_not_moved_by_a_prompt(rig: Rig) -> None:
    rig.bind(campaign=B)
    assert "NOT RETRIEVED" in (rig.prompt(BRIEF) or "")
    assert rig.network == 0


# --- unchanged and changed context ---------------------------------------------------


def test_an_unchanged_context_makes_no_network_call(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    before = rig.network
    assert [rig.prompt("continue"), rig.prompt("status?"), rig.prompt(BRIEF)] == [None] * 3
    assert rig.network == before


def test_after_the_window_an_unchanged_context_reads_state_and_not_memory(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    states = len(rig.state.calls)
    _age(st.FRESH_SECONDS + 1)
    assert rig.prompt("continue") is None
    assert len(rig.state.calls) > states and len(rig.memory.reads) == 2
    states = len(rig.state.calls)
    assert rig.prompt("continue") is None  # the window starts again
    assert len(rig.state.calls) == states


def test_a_new_objective_refreshes_at_once(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    text = rig.prompt("OBJECTIVE\n\nRepair the publish gate receipt.") or ""
    assert "(context changed)" in text
    assert rig.memory.reads[-1]["task"] == "Repair the publish gate receipt."
    assert rig.prompt("continue") is None  # the new objective is the current one


def test_a_blocker_another_participant_records_refreshes(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    rig.state.put(A, "work.L1", {"kind": "l9.session", "blockers": ["the gate refuses a receipt"]})
    rig.bind(revision=1)  # State moved, as the continuity hook's receipt shows
    assert "(context changed)" in (rig.prompt("continue") or "")
    assert rig.memory.reads[-1]["task"].endswith("; blocked on: the gate refuses a receipt")


def test_a_state_move_that_changes_neither_objective_nor_blocker_is_reused(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    rig.state.put(A, "work.L1", {"kind": "l9.session", "next_action": "step 2"})
    rig.bind(revision=1)
    assert rig.prompt("continue") is None
    assert len(rig.memory.reads) == 2


# --- behaviour that must not change ----------------------------------------------------


@pytest.mark.parametrize("text", ["fix the typo", BRIEF.replace("Campaign:", "Campaigns:")])
def test_a_session_in_no_campaign_makes_no_call(rig: Rig, text: str) -> None:
    assert rig.prompt(text) is None
    assert rig.network == 0


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("L9_SESSION_STATE", "0"),
        ("L9_CTO_STATE_BACKEND", "0"),
        ("L9_MEMORY_ENABLED", "0"),
        ("L9_PLAN_MEMORY_PREFETCH", "0"),
    ],
)
def test_each_switch_turns_it_off_with_no_call(rig: Rig, name: str, value: str) -> None:
    rig.bind()
    rig.env[name] = value
    assert rig.prompt(BRIEF) is None
    assert st.resume(S, rig.client(S), "/", env=rig.env) is None
    assert rig.network == 0


# --- failures ----------------------------------------------------------------------------


def test_state_unavailable_is_said_and_nothing_stands_in(rig: Rig) -> None:
    rig.bind()
    rig.state.down = True
    text = rig.prompt(BRIEF) or ""
    assert "NOT RETRIEVED: State UNAVAILABLE" in text and "nothing stands in" in text
    assert rig.memory.reads == []
    calls = len(rig.state.calls)
    assert rig.prompt("continue") is None  # an outage is not asked on every prompt
    assert len(rig.state.calls) == calls
    rig.state.down = False
    _age(st.RETRY_SECONDS + 1)
    assert "(joined)" in (rig.prompt("continue") or "")


def test_a_state_outage_does_not_spend_a_delivered_receipt(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    rig.state.down = True
    _age(st.FRESH_SECONDS + 1)
    assert "UNAVAILABLE" in (rig.prompt("continue") or "")
    rig.state.down = False
    _age(st.RETRY_SECONDS + 1)
    assert rig.prompt("continue") is None
    assert len(rig.memory.reads) == 2


def test_memory_unavailable_is_said_and_retried_later(rig: Rig) -> None:
    rig.bind()
    rig.memory.result = hht.HostedResult(hht.VERDICT_UNAVAILABLE, "memory.hydrate", reason="503")
    text = rig.prompt(BRIEF) or ""
    assert text.startswith("L9 campaign memory: UNAVAILABLE") and "503" in text
    assert rig.cli.calls == []  # never the container's local store
    reads = len(rig.memory.reads)
    assert rig.prompt("continue") is None and len(rig.memory.reads) == reads
    rig.memory.result = None
    _age(st.RETRY_SECONDS + 1)
    assert "retrieved" in (rig.prompt("continue") or "")


def test_a_refused_scope_is_said(rig: Rig) -> None:
    payload = {**hydration_payload("r1"), "namespaces_refused": ["quantum-l9"]}
    rig.memory.result = hht.HostedResult(hht.VERDICT_OK, "memory.hydrate", payload=payload)
    rig.bind()
    assert "[scope refused by Memory: quantum-l9]" in (rig.prompt(BRIEF) or "")


def test_a_corrected_record_is_named(rig: Rig) -> None:
    warning = "superseded-pending: record r1 is corrected by r2"
    payload = {**hydration_payload("r1"), "warnings": [warning, "candidate window truncated"]}
    rig.memory.result = hht.HostedResult(hht.VERDICT_OK, "memory.hydrate", payload=payload)
    rig.bind()
    text = rig.prompt(BRIEF) or ""
    assert f"[warning: {warning}]" in text


def test_a_slow_memory_ends_at_the_deadline(rig: Rig) -> None:
    rig.bind()
    rig.memory.read = lambda *_a: time.sleep(3)  # type: ignore[method-assign]
    started = time.monotonic()
    text = rig.prompt(BRIEF, deadline=0.5) or ""
    assert "UNAVAILABLE" in text and time.monotonic() - started < 2.5


def _raise_deep(secret: str) -> None:
    raise NameError(f"name 'sys' is not defined {secret[:0]}")


def test_an_unexpected_error_is_kept_with_its_place(rig: Rig, monkeypatch) -> None:
    def view(_store: Any, _binding: Any) -> None:
        local_value = "value-in-a-local"
        _raise_deep(local_value)

    monkeypatch.setattr(continuity, "campaign_view", view)
    rig.bind()
    text = rig.prompt(BRIEF + "\n\nprivate-prompt-words") or ""
    failure = st.read_receipt(S)["failure"]
    here = "tests/ops/memory/test_campaign_participant.py"
    line = _raise_deep.__code__.co_firstlineno + 1
    assert (failure["type"], failure["file"]) == ("NameError", here)
    assert (failure["line"], failure["function"]) == (line, "_raise_deep")
    assert failure["caller"]["file"] == "ops/memory/state_task.py"
    assert f"at {here}:{line}, from ops/memory/state_task.py:" in text and "\n" not in text
    kept = json.dumps(failure)
    assert set(failure) == {"type", "at", "file", "line", "function", "caller", "trace"}
    assert failure["trace"][-1] == f"{here}:{line} _raise_deep"
    for private in ("value-in-a-local", "private-prompt-words", "is not defined", str(Path.home())):
        assert private not in kept


def test_the_kept_trace_is_bounded() -> None:
    def nest(depth: int) -> None:
        nest(depth - 1) if depth else _raise_deep("x")

    _value, error = st._within(5, lambda: nest(40))
    assert error is not None
    trace = st._failure(error)["trace"]
    assert len(trace) == st.TRACE_MAX and trace[-1].endswith("_raise_deep")


def test_an_outage_keeps_the_place_of_its_cause_and_its_old_line(rig: Rig) -> None:
    rig.bind()
    rig.state.down = True
    text = rig.prompt(BRIEF) or ""
    failure = st.read_receipt(S)["failure"]
    assert (failure["type"], failure["function"]) == ("ConnectionError", "call")
    assert "; at " not in text and text.endswith("; nothing stands in for State")


def test_an_answer_writes_no_failure(rig: Rig) -> None:
    rig.bind()
    rig.prompt(BRIEF)
    assert "failure" not in st.read_receipt(S)


# --- the receipt, and resuming --------------------------------------------------------------


def test_the_receipt_holds_no_state_payload_and_no_memory_content(rig: Rig) -> None:
    private = "session_private_builder"
    rig.state.put(A, "work.L1", {"kind": "l9.session", "session": private, "decisions": ["d1x"]})
    rig.bind()
    rig.prompt(BRIEF)
    receipt = json.dumps(st.read_receipt(S))
    assert private not in receipt and "d1x" not in receipt
    assert "canonical context" not in receipt
    assert "rec-1" in receipt and "work.L1@0#" in receipt


def test_a_resumed_participant_gets_its_knowledge_back_without_a_state_read(rig: Rig) -> None:
    rig.bind()
    assert st.resume(S, rig.client(S), "/", env=rig.env) is None  # nothing retrieved yet
    rig.prompt(BRIEF)
    states = len(rig.state.calls)
    found = st.resume(S, rig.client(S), "/", env=rig.env)
    assert found is not None and found[0] == "hydrated"
    assert "(resumed)" in found[1][0]
    assert len(rig.state.calls) == states
    assert st.resume("other", rig.client("other"), "/", env=rig.env) is None


# --- the hook -------------------------------------------------------------------------------

_WRAP = ROOT / "environment/agents/adapters/claude-code/hooks/plan_memory_prefetch_wrap.py"
_spec = importlib.util.spec_from_file_location("plan_wrap_for_participant", _WRAP)
assert _spec is not None and _spec.loader is not None
wrap = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wrap)


def test_the_hook_output_is_untouched_when_nothing_is_due() -> None:
    assert wrap.with_context('{"continue": true}\n', None) == '{"continue": true}\n'
    assert wrap.with_context("", None) == ""


def test_the_hook_hands_the_knowledge_to_the_agent_as_one_document() -> None:
    for stdout in ('{"continue": true}\n', ""):
        body = json.loads(wrap.with_context(stdout, "knowledge"))
        assert body["continue"] is True
        assert body["hookSpecificOutput"] == {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": "knowledge",
        }


#: Starts a second import thread while the first import of importlib has bound its _bootstrap
#: and not yet registered it: the interleaving the hook's two threads reached by chance on
#: 2026-12-31, made certain.
_TWO_THREADS = """
import sys, threading, time
sys.path.insert(0, sys.argv[1])
if sys.argv[2] == "hook":
    import plan_memory_prefetch_wrap
def other():
    import importlib.machinery
def trace(frame, event, arg):
    if not frame.f_code.co_filename.endswith("importlib/__init__.py"):
        return None
    own = frame.f_globals.get("_bootstrap")
    if own is None or "importlib._bootstrap" in sys.modules:
        return trace
    sys.settrace(None)
    threading.Thread(target=other).start()
    ends = time.monotonic() + 10
    while frame.f_globals["_bootstrap"] is own and time.monotonic() < ends:
        time.sleep(0.01)
sys.settrace(trace)
import importlib
sys.settrace(None)
importlib.import_module("colorsys")
print("ok")
"""


@pytest.mark.parametrize("first", ["bare", "hook"])
def test_the_hooks_two_threads_cannot_break_python_imports(first: str) -> None:
    done = subprocess.run(
        [sys.executable, "-c", _TWO_THREADS, str(_WRAP.parent), first],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if first == "hook":
        assert done.stdout.strip() == "ok", done.stderr
    elif done.returncode:  # the Python defect itself; a Python that repairs it prints ok
        assert "name 'sys' is not defined" in done.stderr


def test_the_participant_part_ends_before_the_hook_does() -> None:
    assert st.DEADLINE_SECONDS < wrap.TIMEOUT_S
    assert st.BINDING_WAIT_SECONDS + st.STATE_SECONDS < st.DEADLINE_SECONDS


@pytest.mark.parametrize(
    "objective",
    [
        "CONF-COMPOSED-PRODUCT-01 | Role: Claude Code coding agent",
        "- Quantum-L9/l9-semantic-compiler-engine | - Quantum-L9/l9-wip | - Quantum-L9/.github",
        "SOME-CAMPAIGN-01 | Fix it",
        "",
    ],
)
def test_a_record_that_states_no_objective_asks_memory_about_the_next_step(objective: str) -> None:
    """2026-12-30: four live campaigns asked Memory for "Role: Claude Code coding agent"."""
    work = {"objective": objective, "next_action": "Publish the wheel, then re-run the receipts"}
    request = st.participant_request({"campaign": {}, "work": {"payload": work}})
    assert request is not None
    assert request["reads"][0]["task"] == "Publish the wheel, then re-run the receipts"


def test_a_real_recorded_objective_is_still_the_question() -> None:
    said = "Commission L9 itself as the second real operational pilot domain"
    work = {"objective": f"PILOT-01 | Mission | {said}", "next_action": "Wait for the planner"}
    request = st.participant_request({"campaign": {}, "work": {"payload": work}})
    assert request is not None
    assert said in request["reads"][0]["task"]
    assert "Wait for the planner" not in request["reads"][0]["task"]


def test_a_short_objective_is_kept_when_there_is_no_next_step() -> None:
    work = {"objective": "SOME-CAMPAIGN-01 | Fix the parser"}
    request = st.participant_request({"campaign": {}, "work": {"payload": work}})
    assert request is not None
    assert request["reads"][0]["task"] == "Fix the parser"
