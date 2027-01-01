"""Planner State reader (STRATEGIC-PLANNER-ACTIVATION-01 PR-3): reads only, never a mirror.

State is the in-process double of l9-state's pinned v1.0 contract (``PublishedContractState``
in test_cto_state_backend.py), so every request the reader sends is validated against the
published request schema. Seeding goes through the existing writer on the raw double; the
reader always goes through :class:`planner_state.ReadOnlyStatePort`.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_state_backend as backend  # noqa: E402
import planner_state  # noqa: E402
from constellation_node_sdk.gate import errors as gate_errors  # noqa: E402


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_sb = _load("test_cto_state_backend.py", "_cto_state_backend_double_planner_state")

ON = {backend.SWITCH_ENV: "1"}
REPO = "Quantum-L9/Cursor-Governance"
SECRET_MARKER = "PAYLOAD-MARKER-never-persisted"


def _campaign(name: str, lane: str, session: str) -> dict[str, Any]:
    return {
        **_sb.CAMPAIGN,
        "campaign": name,
        "cto_session": f"session_cto_{name}",
        "pool": [
            {"agent": "a", "session": session, "lane": lane, "state": "working", "prs": [7]},
            {"agent": "b", "session": "", "lane": None, "state": "idle", "prs": []},
        ],
    }


def _decisions(*states: str) -> dict[str, Any]:
    return _sb._ledger(*[{**_sb.DECISION, "id": f"D{i}", "state": s} for i, s in enumerate(states)])


def _ledger_doc(campaign: str) -> dict[str, Any]:
    def item(n: int, state: str) -> dict[str, Any]:
        return {
            "id": f"L-{n}",
            "kind": "request",
            "state": state,
            "request": f"obligation {n} {SECRET_MARKER}",
            "authorization": {"status": "not_required"},
            "dispatches": [],
            "history": [],
        }

    return {
        "schema": "l9.cto-campaign-ledger/v1",
        "campaign": campaign,
        "owner_session": "session_cto",
        "next_id": 4,
        "items": [item(1, "recorded"), item(2, "done"), item(3, "blocked")],
    }


def _session(session: str) -> dict[str, Any]:
    return {
        "kind": "l9.session",
        "grants_permission": False,
        "session": session,
        "actor": "claude-code",
        "surface": "claude-code-web",
        "repositories": [REPO],
        "objective": f"finish the lane {SECRET_MARKER}",
        "owned_prs": [{"repo": REPO, "number": 7}],
        "holds": [],
        "blockers": [],
        "pushes": [],
        "started_at": "2026-12-12T01:00:00Z",
        "updated_at": "2026-12-12T02:00:00Z",
    }


def _reservations(*campaigns: str) -> dict[str, Any]:
    return {
        "kind": "cto.reservations",
        "grants_permission": False,
        "repo": REPO,
        "reservations": [
            {
                "campaign": name,
                "lane": "L1",
                "cto_session": "session_cto",
                "paths": ["ops/a.py", "ops/b.py"],
                "reserved_at": "2026-12-12T01:00:00Z",
            }
            for name in campaigns
        ],
    }


@pytest.fixture
def state() -> Any:
    """State holding campaign c1 (lane L1, ledger, session) and c2, both reserving in REPO."""
    double = _sb.PublishedContractState()
    store = backend.CtoStateStore(double)
    choice = backend.BackendChoice("state", [], store)
    observed = {f"{REPO}#7": {"state": "open", "head": "a" * 40}}
    assert not backend.sync_campaign(
        choice, _campaign("c1", "L1", "session_a"), _decisions("pending", "answered"), observed
    )
    assert not backend.sync_campaign(choice, _campaign("c2", "L9", "session_z"), _decisions())
    backend.write_ledger(store, _ledger_doc("c1"), {"L-1": "# item"}, current=None, label="add")
    assert store.put(
        planner_state.SESSION_SCOPE_PREFIX + "session_a",
        "session",
        "session",
        _session("session_a"),
        label="start",
    ).committed
    assert store.put(
        backend.repo_scope(REPO),
        backend.RESERVATIONS_OBJECT,
        "reservations",
        _reservations("c1", "c2"),
        label="reserve",
    ).committed
    double.calls.clear()
    return double


def _snap(double: Any, **kwargs: Any) -> dict[str, Any]:
    return planner_state.snapshot(env=ON, port_factory=lambda _tenant: double, **kwargs)


def _by_object(document: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(s["scope"], s["object"]): s for s in document["scopes"]}


# --------------------------------------------------------------------------- read-only guard


class _Spy:
    principal = "cg-cto"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(action)
        return {"status": "failed", "code": "OBJECT_NOT_FOUND"}


NON_READ_ACTIONS = sorted(
    (set(backend._CLIENT_ACTIONS) - planner_state.READ_ACTIONS)
    | {"state.list", "state.history", "state.tombstone", "state.restore"}
)


def test_the_non_read_actions_include_every_mutation_and_ack() -> None:
    for action in ("create", "transition", "claim", "renew", "release", "ack", "tombstone"):
        assert f"state.{action}" in NON_READ_ACTIONS
    assert frozenset({"state.get", "state.events"}) == planner_state.READ_ACTIONS


@pytest.mark.parametrize("action", NON_READ_ACTIONS)
def test_every_non_read_action_is_refused_before_it_reaches_the_port(action: str) -> None:
    spy = _Spy()
    with pytest.raises(planner_state.StateWriteRefused, match="PLANNER_STATE_READ_ONLY"):
        planner_state.ReadOnlyStatePort(spy).call(action, {"scope_ref": "s"})
    assert spy.calls == []


def test_reads_pass_through_the_guard() -> None:
    spy = _Spy()
    port = planner_state.ReadOnlyStatePort(spy)
    port.call("state.get", {})
    port.call("state.events", {})
    assert spy.calls == ["state.get", "state.events"]
    assert port.principal == "cg-cto"


def test_the_existing_writer_cannot_write_through_the_guard(state: Any) -> None:
    store = backend.CtoStateStore(planner_state.ReadOnlyStatePort(state))
    scope = backend.campaign_scope("c1")
    with pytest.raises(backend.StateUnavailable):
        store.put(scope, "campaign", "campaign", {"kind": "cto.campaign"}, label="tick")
    with pytest.raises(backend.StateUnavailable):
        store.claim(scope, backend.lane_object("L1"))
    with pytest.raises(backend.StateUnavailable):
        store.ack("session_a", "cg-cto", "cur:x:cg-cto:1")
    assert {action for action, _ in state.calls} <= {"state.get"}


def test_a_full_snapshot_sends_only_get_and_events(state: Any) -> None:
    first = _snap(state, campaigns=["c1"], sessions=["session_a"], repos=[REPO])
    _snap(state, campaigns=["c1"], since=first)
    actions = {action for action, _ in state.calls}
    assert actions == {"state.get", "state.events"}
    assert state.checkpoints == {}  # nothing was acknowledged


# --------------------------------------------------------------------------- discovery


def test_the_walk_follows_campaign_to_lanes_sessions_repos_and_other_campaigns(state: Any) -> None:
    document = _snap(state, campaigns=["c1"])
    found = _by_object(document)
    c1, c2 = backend.campaign_scope("c1"), backend.campaign_scope("c2")
    assert found[(c1, "campaign")]["kind"] == "campaign"
    assert found[(c1, "lane.L1")]["kind"] == "lane"
    assert found[(c1, "ledger")]["kind"] == "ledger"
    assert found[(planner_state.SESSION_SCOPE_PREFIX + "session_a", "session")]["kind"] == "session"
    assert found[(backend.repo_scope(REPO), "reservations")]["kind"] == "reservations"
    # c2 was never named: it is reached only through its live reservation in the repository.
    assert found[(c2, "campaign")]["summary"]["campaign"] == "c2"
    assert found[(c2, "lane.L9")]["summary"]["lane"] == "L9"
    sources = {(r["kind"], r["name"]): r["source"] for r in document["roots"]}
    assert sources[("campaign", "c1")] == "named"
    assert sources[("campaign", "c2")] == "walk"
    assert sources[("repo", REPO)] == "walk"


def test_discovery_is_always_reported_partial_and_says_why(state: Any) -> None:
    document = _snap(state, campaigns=["c1"])
    assert document["coverage"]["discovery"] == "partial"
    assert "state.list is not admitted" in document["coverage"]["reason"]
    assert document["persistable"]["coverage"] == "partial"
    assert document["authority_effect"] == "none"


def test_a_session_root_reaches_its_repositories_reservations_and_campaigns(state: Any) -> None:
    document = _snap(state, sessions=["session_a"])
    kinds = {(s["kind"], s["summary"].get("campaign")) for s in document["scopes"]}
    assert ("campaign", "c1") in kinds
    assert ("campaign", "c2") in kinds


def test_summaries_hold_what_the_planner_reasons_over(state: Any) -> None:
    found = _by_object(_snap(state, campaigns=["c1"]))
    scope = backend.campaign_scope("c1")
    campaign = found[(scope, "campaign")]["summary"]
    assert campaign["status"] == "open"
    assert campaign["lane_ids"] == ["L1"]
    assert campaign["decisions"] == {"total": 2, "pending": 1, "pending_ids": ["D0"]}
    lane = found[(scope, "lane.L1")]["summary"]
    assert lane["state"] == "working"
    assert lane["prs"] == [{"number": 7, "state": "open", "head": "a" * 40}]
    ledger = found[(scope, "ledger")]["summary"]
    assert (ledger["open_count"], ledger["closed_count"]) == (2, 1)
    assert [row["id"] for row in ledger["open"]] == ["L-1", "L-3"]
    assert [row["id"] for row in ledger["closed"]] == ["L-2"]
    reservations = found[(backend.repo_scope(REPO), "reservations")]["summary"]
    assert reservations["campaigns"] == {
        "c1": {"lanes": 1, "paths": 2},
        "c2": {"lanes": 1, "paths": 2},
    }


PLAN_DIGEST = "sha256:" + "a" * 64


def test_a_campaigns_work_record_names_the_plan_node_it_serves(state: Any) -> None:
    line = planner_state.plan_ref_line("plan:l9@r1", "target/usable", PLAN_DIGEST, "handoff, m1")
    scope = backend.campaign_scope("c1")
    work = {**_session("s1"), "decisions": ["kept (source: x)", line, line]}
    store = backend.CtoStateStore(state)
    assert store.put(scope, "work.L1", "session", work, label="work.note").committed
    found = _by_object(_snap(state, campaigns=["c1"]))[(scope, "work.L1")]
    assert found["kind"] == "work"
    assert found["summary"]["plan_refs"] == [
        {
            "plan_revision_ref": "plan:l9@r1",
            "node_ref": "target/usable",
            "graph_digest": PLAN_DIGEST,
        }
    ]


@pytest.mark.parametrize(
    "line",
    [
        f"strategic-plan-node plan:l9@r1#t graph {PLAN_DIGEST}",  # names no source
        f"we chose strategic-plan-node plan:l9@r1#t graph {PLAN_DIGEST} (source: x)",
        "strategic-plan-node plan:l9@r1#t graph sha256:short (source: x)",
        f"strategic-plan-node plan:l9@r1 graph {PLAN_DIGEST} (source: x)",
        7,
    ],
)
def test_only_the_exact_line_is_an_association(line: Any) -> None:
    assert planner_state.plan_refs([line]) == []


@pytest.mark.parametrize("parts", [("a b", "t"), ("r#1", "t"), ("r", ""), ("r", "t" * 500)])
def test_a_link_that_could_not_be_read_back_is_never_written(parts: tuple[str, str]) -> None:
    with pytest.raises(ValueError):
        planner_state.plan_ref_line(*parts, PLAN_DIGEST, "x")


def test_every_scope_is_cited_by_its_exact_locator(state: Any) -> None:
    for entry in _snap(state, campaigns=["c1"])["scopes"]:
        revision = planner_state.state_ref.parse(entry["state_ref"])
        assert (revision.scope_ref, revision.object_id) == (entry["scope"], entry["object"])
        assert (revision.revision, revision.state_digest) == (entry["revision"], entry["digest"])


def test_the_scope_bound_is_reported_never_silent(state: Any) -> None:
    document = _snap(state, campaigns=["c1"], max_scopes=2)
    assert document["status"] == "PARTIAL"
    assert any(reason.startswith("SCOPE_BOUND_REACHED") for reason in document["reasons"])


def test_the_closed_ledger_states_are_the_campaign_ledgers_own() -> None:
    import cto_campaign

    assert planner_state.LEDGER_CLOSED == cto_campaign.LEDGER_TERMINAL


# --------------------------------------------------------------------------- outcomes


class _Faults:
    """The double, with chosen scopes answering a problem code, a failure or a fixed page."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.principal = inner.principal
        self.problems: dict[tuple[str, str], str] = {}
        self.raises: dict[tuple[str, str], Exception] = {}
        self.pages: dict[str, list[dict[str, Any]]] = {}
        self.event_requests: list[dict[str, Any]] = []
        #: ``(scope, object_id) -> the whole answer`` of one ``state.get``.
        self.answers: dict[tuple[str, str], Any] = {}

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        key = (action, request.get("scope_ref", ""))
        if key in self.raises:
            raise self.raises[key]
        answered = (request.get("scope_ref", ""), request.get("object_id", ""))
        if action == "state.get" and "revision" not in request and answered in self.answers:
            return self.answers[answered]
        if key in self.problems:
            return {"status": "failed", "code": self.problems[key], "scope_ref": key[1]}
        if action == "state.events":
            self.event_requests.append(dict(request))
            if self.pages.get(key[1]):
                return self.pages[key[1]].pop(0)
        return self.inner.call(action, request)


def test_a_missing_campaign_is_not_found_and_never_no_active_campaigns(state: Any) -> None:
    document = _snap(state, campaigns=["c1", "ghost"])
    assert document["status"] == "PARTIAL"
    assert "NOT_FOUND: campaign ghost" in document["reasons"]
    assert not any(reason.startswith("EMPTY_STORE_POSSIBLE") for reason in document["reasons"])
    ghost = [row for row in document["absent"] if row["scope"].endswith("/ghost")]
    assert {row["outcome"] for row in ghost} == {"NOT_FOUND"}


def test_every_named_root_missing_says_the_store_may_be_empty() -> None:
    document = _snap(_sb.PublishedContractState(), campaigns=["c1"], sessions=["s"], repos=[REPO])
    assert document["status"] == "PARTIAL"
    assert document["scopes"] == []
    assert any(reason.startswith("EMPTY_STORE_POSSIBLE") for reason in document["reasons"])
    assert "not evidence that no campaign is active" in " ".join(document["reasons"])


def test_states_scope_refusal_is_forbidden_not_unavailable(state: Any) -> None:
    port = _Faults(state)
    scope = backend.campaign_scope("c2")
    port.problems[("state.get", scope)] = "SCOPE_FORBIDDEN"
    document = _snap(port, campaigns=["c1"])
    refused = [row for row in document["absent"] if row["scope"] == scope]
    assert refused
    assert {row["outcome"] for row in refused} == {"FORBIDDEN"}
    assert {row["detail"] for row in refused} == {"state:SCOPE_FORBIDDEN"}
    assert document["status"] == "PARTIAL"
    assert (backend.campaign_scope("c1"), "campaign") in _by_object(document)


def _gate_error(status: int, code: str | None = None) -> Exception:
    """The SDK's own error for a Gate HTTP status, built the way GateClient builds it."""
    body = json.dumps({"detail": {"code": code, "message": "refused"}}) if code else None
    return gate_errors.gate_http_error(
        f"HTTP {status} https://gate.invalid/v1", status_code=status, response_text=body
    )


@pytest.mark.parametrize(
    ("status", "code", "detail"),
    [
        (403, "action_not_permitted", "gate:403:action_not_permitted"),
        (403, None, "gate:403:no_code"),
        (403, "route_forbidden", "gate:403:route_forbidden"),
        (401, None, "gate:401:no_code"),
        (401, "signature_rejected", "gate:401:signature_rejected"),
    ],
)
def test_any_gate_authority_refusal_is_forbidden_never_unavailable(
    state: Any, status: int, code: str | None, detail: str
) -> None:
    error = _gate_error(status, code)
    assert isinstance(error, gate_errors.GateAuthorizationError)
    port = _Faults(state)
    scope = backend.repo_scope(REPO)
    port.raises[("state.get", scope)] = error
    document = _snap(port, campaigns=["c1"])
    (row,) = [r for r in document["absent"] if r["scope"] == scope]
    assert (row["outcome"], row["detail"]) == ("FORBIDDEN", detail)
    assert document["status"] == "PARTIAL"
    assert "gate.invalid" not in json.dumps(document)  # no exception text, so no host


def test_gate_refusing_every_read_is_forbidden_not_a_state_outage(state: Any) -> None:
    class Refusing:
        principal = "cg-cto"

        def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
            raise _gate_error(403)

    document = _snap(Refusing(), campaigns=["c1"], sessions=["session_a"])
    assert document["status"] == "PARTIAL"
    assert {row["outcome"] for row in document["absent"]} == {"FORBIDDEN"}
    assert not any(r.startswith("EMPTY_STORE_POSSIBLE") for r in document["reasons"])


@pytest.mark.parametrize(
    ("error", "detail"),
    [
        (_gate_error(500), "gate:500"),
        (_gate_error(503), "gate:503"),
        (gate_errors.GateConnectionError("refused: SCOPE_FORBIDDEN"), "GateConnectionError"),
        (gate_errors.GateTimeoutError("timed out", timeout_seconds=30.0), "GateTimeoutError"),
        (gate_errors.GateResponseError("not a packet: SCOPE_FORBIDDEN"), "GateResponseError"),
    ],
)
def test_a_gate_outage_is_unavailable_whatever_its_message_says(
    state: Any, error: Exception, detail: str
) -> None:
    port = _Faults(state)
    scope = backend.repo_scope(REPO)
    port.raises[("state.get", scope)] = error
    document = _snap(port, campaigns=["c1"])
    (row,) = [r for r in document["absent"] if r["scope"] == scope]
    assert (row["outcome"], row["detail"]) == ("STATE_UNAVAILABLE", detail)


def test_a_wrapped_gate_refusal_is_still_read_from_its_cause(state: Any) -> None:
    wrapped = backend.StateUnavailable("state.get scope: HTTP 403")
    wrapped.__cause__ = _gate_error(403, "action_not_permitted")
    assert planner_state.classify_failure(wrapped) == ("FORBIDDEN", "gate:403:action_not_permitted")
    plain = backend.StateUnavailable("state.get scope/object: SCOPE_FORBIDDEN")
    assert planner_state.classify_failure(plain) == ("STATE_UNAVAILABLE", "StateUnavailable")


def test_a_refused_event_read_is_forbidden_for_that_scope(state: Any) -> None:
    port = _Faults(state)
    scope = backend.campaign_scope("c1")
    port.raises[("state.events", scope)] = _gate_error(403, "action_not_permitted")
    document = _snap(port, campaigns=["c1"])
    (page,) = [p for p in document["events"] if p["scope"] == scope]
    assert (page["outcome"], page["detail"]) == ("FORBIDDEN", "gate:403:action_not_permitted")
    assert f"EVENTS_FORBIDDEN: {scope} (gate:403:action_not_permitted)" in document["reasons"]


def test_a_transport_failure_on_one_scope_is_unavailable_for_that_scope(state: Any) -> None:
    port = _Faults(state)
    scope = backend.repo_scope(REPO)
    port.raises[("state.get", scope)] = TimeoutError("https://gate.invalid timed out")
    document = _snap(port, campaigns=["c1"])
    (row,) = [r for r in document["absent"] if r["scope"] == scope]
    assert (row["outcome"], row["detail"]) == ("STATE_UNAVAILABLE", "TimeoutError")
    assert document["status"] == "PARTIAL"
    assert "gate.invalid" not in json.dumps(document)


def test_every_read_failing_is_state_unavailable_not_an_empty_snapshot(state: Any) -> None:
    port = _Faults(state)
    for name in ("c1",):
        port.raises[("state.get", backend.campaign_scope(name))] = ConnectionError("down")
    document = _snap(port, campaigns=["c1"])
    assert document["status"] == "STATE_UNAVAILABLE"
    assert document["scopes"] == []
    assert document["persistable"] is None


def test_the_switch_off_is_state_unavailable_and_opens_nothing() -> None:
    def never(_tenant: str) -> Any:
        raise AssertionError("the port must not be opened with the switch off")

    document = planner_state.snapshot(campaigns=["c1"], env={}, port_factory=never)
    assert document["status"] == "STATE_UNAVAILABLE"
    assert backend.SWITCH_ENV in document["reasons"][0]
    assert document["authority_effect"] == "none"


def test_an_unconfigured_gate_identity_is_state_unavailable() -> None:
    def unbound(_tenant: str) -> Any:
        raise backend.StateUnavailable("Gate identity not bound: L9_STATE_SIGNING_PRIVATE_KEY")

    document = planner_state.snapshot(campaigns=["c1"], env=ON, port_factory=unbound)
    assert document["status"] == "STATE_UNAVAILABLE"
    assert "Gate identity not bound" in document["reasons"][0]


def test_the_module_works_with_the_state_client_not_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Gate SDK absent: importable, and the live port reports unavailable, cleanly."""
    sdk = "constellation_node_sdk"
    for name in [m for m in sys.modules if m == sdk or m.startswith(f"{sdk}.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, sdk, None)  # importing it -> ImportError
    backend._shared_port.cache_clear()
    alias = "_planner_state_no_client"
    spec = importlib.util.spec_from_file_location(
        alias, REPO_ROOT / "ops/autonomy/planner_state.py"
    )
    assert spec and spec.loader
    reloaded = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, alias, reloaded)  # dataclasses resolve their own module
    spec.loader.exec_module(reloaded)
    document = reloaded.snapshot(campaigns=["c1"], env=ON)
    backend._shared_port.cache_clear()
    assert document["status"] == "STATE_UNAVAILABLE"
    assert "l9-state client not installed" in document["reasons"][0]


def test_no_roots_is_partial_and_names_why(state: Any) -> None:
    document = _snap(state)
    assert document["status"] == "PARTIAL"
    assert any(reason.startswith("NO_ROOTS") for reason in document["reasons"])


def test_a_workspace_cache_only_names_a_campaign_to_ask_state_about(
    state: Any, tmp_path: Path
) -> None:
    cache = tmp_path / planner_state.LOCAL_CAMPAIGN_CACHE
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"campaign": "c1", "pool": [{"lane": "INVENTED"}]}), "utf-8")
    document = _snap(state, workspace=tmp_path)
    sources = {(r["kind"], r["name"]): r["source"] for r in document["roots"]}
    assert sources[("campaign", "c1")] == "workspace_cache"
    assert "INVENTED" not in json.dumps(document)  # the cache names a root; State is the record


# --------------------------------------------------------------------------- changed since


def _transition_lane(state: Any, campaign: str, lane: str, new_state: str) -> None:
    store = backend.CtoStateStore(state)
    scope, object_id = backend.campaign_scope(campaign), backend.lane_object(lane)
    current = store.read(scope, object_id)
    assert current is not None
    payload = {**current["payload"], "state": new_state}
    assert store.put(scope, object_id, "lane", payload, label="tick", current=current).committed


def test_without_a_previous_snapshot_the_answer_is_baseline_and_no_diff(state: Any) -> None:
    document = _snap(state, campaigns=["c1"])
    assert document["changed_since_basis"] == "BASELINE"
    assert document["changed_since"] == []
    for page in document["events"]:
        assert page["basis"] == "BASELINE"
        assert "events" not in page  # history is not presented as change
        assert page["cursor"]
        assert page["coverage"] == "complete"
    cursors = {row["scope"] for row in document["persistable"]["cursors"]}
    assert backend.campaign_scope("c1") in cursors


def test_changed_since_lists_only_what_moved_and_reads_events_from_the_saved_cursor(
    state: Any,
) -> None:
    first = _snap(state, campaigns=["c1"])
    _transition_lane(state, "c1", "L1", "blocked")
    state.calls.clear()
    second = _snap(state, campaigns=["c1"], since=first["persistable"])
    assert second["changed_since_basis"] == "SINCE"
    (change,) = second["changed_since"]
    before = planner_state.state_ref.parse(change["state_ref_before"])
    now = planner_state.state_ref.parse(change["state_ref_now"])
    assert (before.object_id, now.object_id) == ("lane.L1", "lane.L1")
    assert now.revision == before.revision + 1
    assert change["before_resolution"] == "resolved"  # the cited revision is still retained
    scope = backend.campaign_scope("c1")
    (page,) = [p for p in second["events"] if p["scope"] == scope]
    assert page["basis"] == "SINCE_CURSOR"
    assert [e["object"] for e in page["events"]] == ["lane.L1"]
    assert page["events"][0]["state_ref"] == change["state_ref_now"]
    saved = {row["scope"]: row["cursor"] for row in first["persistable"]["cursors"]}
    sent = [r for a, r in state.calls if a == "state.events" and r["scope_ref"] == scope]
    assert sent[0]["cursor"] == saved[scope]
    assert sent[0]["consumer_ref"] == state.principal
    untouched = [p for p in second["events"] if p["scope"] != scope]
    assert all(p["events"] == [] for p in untouched)


def test_a_full_previous_snapshot_is_accepted_as_since(state: Any) -> None:
    first = _snap(state, campaigns=["c1"])
    assert _snap(state, campaigns=["c1"], since=first)["changed_since"] == []


def test_a_scope_new_since_the_last_snapshot_has_no_before(state: Any) -> None:
    first = _snap(state, sessions=["nobody"])
    second = _snap(state, campaigns=["c1"], since=first)
    assert second["changed_since"]
    assert all(change["state_ref_before"] is None for change in second["changed_since"])


def test_a_previously_cited_scope_that_is_gone_is_reported_not_dropped(state: Any) -> None:
    first = _snap(state, campaigns=["c1"])
    empty = _sb.PublishedContractState()
    second = _snap(empty, since=first)
    assert second["status"] == "PARTIAL"
    assert any(reason.startswith("EMPTY_STORE_POSSIBLE") for reason in second["reasons"])
    assert {change["outcome"] for change in second["changed_since"]} == {"NOT_FOUND"}
    assert all(change["state_ref_now"] is None for change in second["changed_since"])
    assert len(second["changed_since"]) == len(first["persistable"]["scopes"])


def test_resync_required_is_named_and_answered_by_the_aggregate_reread(state: Any) -> None:
    first = _snap(state, campaigns=["c1"])
    _transition_lane(state, "c1", "L1", "blocked")
    scope = backend.campaign_scope("c1")
    port = _Faults(state)
    port.pages[scope] = [
        {
            "contract_version": "1.0",
            "scope_ref": scope,
            "consumer_ref": state.principal,
            "events": [],
            "coverage": "resync_required",
            "retained_from_seq": 9,
            "high_water_seq": 12,
            "observed_at": "2026-12-12T03:00:00Z",
        }
    ]
    second = _snap(port, campaigns=["c1"], since=first)
    (page,) = [p for p in second["events"] if p["scope"] == scope]
    assert page["resync"] is True
    assert page["basis"] == "BASELINE"  # events from the checkpoint are not "since the cursor"
    assert "events" not in page
    assert page["cursor"]  # a fresh cursor to resume from
    assert any(r.startswith(f"EVENTS_RESYNC_REQUIRED: {scope}") for r in second["reasons"])
    # the aggregates were re-read: the moved lane is still reported from its revision
    assert [c for c in second["changed_since"] if c["state_ref_now"]]
    requests = [r for r in port.event_requests if r["scope_ref"] == scope]
    assert "cursor" in requests[0]
    assert "cursor" not in requests[1]


@pytest.mark.parametrize(
    "code", ["CURSOR_INVALID", "CURSOR_SCOPE_MISMATCH", "CURSOR_CONSUMER_MISMATCH"]
)
def test_a_saved_cursor_state_rejects_is_named_and_the_scope_is_read_again(
    state: Any, code: str
) -> None:
    assert code in planner_state.CURSOR_REJECTED
    first = _snap(state, campaigns=["c1"])
    scope = backend.campaign_scope("c1")
    port = _Faults(state)
    port.pages[scope] = [{"status": "failed", "code": code, "scope_ref": scope}]
    second = _snap(port, campaigns=["c1"], since=first)
    (page,) = [p for p in second["events"] if p["scope"] == scope]
    assert page["cursor_invalid"] is True
    assert page["basis"] == "BASELINE"
    assert page["outcome"] == "FOUND"
    assert page["cursor"]
    assert any(r.startswith(f"EVENTS_CURSOR_INVALID: {scope}") for r in second["reasons"])
    assert second["changed_since"] == []  # nothing moved; the aggregates say so


def test_a_since_document_this_module_did_not_write_is_refused(state: Any) -> None:
    with pytest.raises(planner_state.SinceInvalid, match="SINCE_INVALID"):
        _snap(state, campaigns=["c1"], since={"schema": "something/else"})
    bad = {"schema": planner_state.PERSISTABLE_SCHEMA, "scopes": [{"state_ref": "not-a-locator"}]}
    with pytest.raises(planner_state.SinceInvalid, match="SINCE_INVALID"):
        _snap(state, campaigns=["c1"], since=bad)


@pytest.mark.parametrize(
    "fields",
    [
        {"scopes": 5},
        {"scopes": "text"},
        {"scopes": {"a": 1}},
        {"scopes": [5]},
        {"scopes": [{"state_ref": 5}]},
        {"scopes": [{"state_ref": ["a"]}]},
        {"scopes": [], "cursors": "x"},
        {"scopes": [], "cursors": [5]},
        {"scopes": [], "cursors": [{"scope": "s", "cursor": 9}]},
    ],
)
def test_a_since_document_of_the_wrong_shape_is_a_refusal_never_a_traceback(
    state: Any,
    fields: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    document = {"schema": planner_state.PERSISTABLE_SCHEMA, **fields}
    with pytest.raises(planner_state.SinceInvalid, match="SINCE_INVALID"):
        _snap(state, campaigns=["c1"], since=document)
    since = tmp_path / "since.json"
    since.write_text(json.dumps(document), "utf-8")
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    assert planner_state.main(["snapshot", "--campaign", "c1", "--since", str(since)]) == 1
    printed = json.loads(capsys.readouterr().out)
    assert printed["status"] == "REFUSED"
    assert printed["reason"].startswith("SINCE_INVALID")


def test_a_json_document_too_deep_to_read_is_a_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    since = tmp_path / "deep.json"
    since.write_text("[" * 100_000 + "]" * 100_000, "utf-8")
    assert planner_state.main(["snapshot", "--campaign", "c1", "--since", str(since)]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "UNREADABLE: RecursionError"


@pytest.mark.parametrize(
    ("answer", "detail"),
    [
        (
            {"contract_version": "1.0", "payload_status": "present", "payload": {}},
            "WITHOUT_STATE_REF",
        ),
        ({"state_ref": {"scope_ref": "s", "object_id": "o"}, "payload": {}}, "WITHOUT_STATE_REF"),
        ({"state_ref": "a string", "payload": {}}, "WITHOUT_STATE_REF"),
        (["not", "an", "object"], "NOT_AN_OBJECT"),
        (None, "NOT_AN_OBJECT"),
    ],
)
def test_an_answer_without_a_state_ref_is_unavailable_with_a_named_reason(
    state: Any, answer: Any, detail: str
) -> None:
    port = _Faults(state)
    scope = backend.campaign_scope("c1")
    port.answers[(scope, "ledger")] = answer
    document = _snap(port, campaigns=["c1"])
    (row,) = [r for r in document["absent"] if (r["scope"], r["object"]) == (scope, "ledger")]
    assert (row["outcome"], row["detail"]) == ("STATE_UNAVAILABLE", f"state:ANSWER_{detail}")
    assert document["status"] == "PARTIAL"
    assert (scope, "campaign") in _by_object(document)  # the rest was still read


def test_an_event_answer_that_is_not_an_object_is_unavailable(state: Any) -> None:
    port = _Faults(state)
    scope = backend.campaign_scope("c1")
    port.pages[scope] = [["not", "a", "page"]]  # type: ignore[list-item]
    document = _snap(port, campaigns=["c1"])
    (page,) = [p for p in document["events"] if p["scope"] == scope]
    assert (page["outcome"], page["detail"]) == ("STATE_UNAVAILABLE", "state:ANSWER_NOT_AN_OBJECT")


def test_a_revision_whose_locator_does_not_fit_is_reported_uncitable() -> None:
    """A locator is never truncated: a scope too long to cite is named STATE_REF_UNCITABLE."""
    double = _sb.PublishedContractState()
    name = "x" * 250
    choice = backend.BackendChoice("state", [], backend.CtoStateStore(double))
    assert not backend.sync_campaign(choice, _campaign(name, "L1", "session_a"), _decisions())
    document = _snap(double, campaigns=[name])
    scope = backend.campaign_scope(name)
    assert f"STATE_REF_UNCITABLE: {scope}|campaign" in document["reasons"]
    entry = _by_object(document)[(scope, "campaign")]
    assert entry["state_ref"] is None
    assert entry["revision"] == 0 and len(entry["digest"]) == 64
    assert document["persistable"]["scopes"] == []  # nothing uncitable is persisted


def test_a_port_that_declares_no_principal_reads_no_journal(state: Any) -> None:
    class NoPrincipal:
        def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
            return state.call(action, request)

    document = _snap(NoPrincipal(), campaigns=["c1"])
    assert document["status"] == "PARTIAL"
    assert any(r.startswith("EVENT_CONSUMER_UNRESOLVED") for r in document["reasons"])
    assert document["events"] == []
    assert document["persistable"]["cursors"] == []
    assert {action for action, _ in state.calls} == {"state.get"}


def test_a_tombstoned_object_is_reported_withdrawn_with_its_event(state: Any) -> None:
    """State no longer holds a lane the last snapshot cited: an observation, not a gap."""
    first = _snap(state, campaigns=["c1"])
    scope, lane = backend.campaign_scope("c1"), backend.lane_object("L1")
    (before,) = [s for s in first["scopes"] if s["object"] == lane]
    live = state.objects[(scope, lane)][-1]
    tombstone = {
        "contract_version": "1.0",
        "event_id": "evt-tombstone",
        "journal_seq": len(state.journal[scope]) + 1,
        "event_kind": "tombstoned",
        "state_ref": {
            "contract_version": "1.0",
            "object_id": lane,
            "scope_ref": scope,
            "revision": before["revision"] + 1,
            "state_digest": live["state_digest"],
            "schema_ref": live["schema_ref"],
            "schema_digest": live["schema_digest"],
            "lifecycle": "tombstoned",
        },
        "prior_revision": before["revision"],
        "operation_id": "op-tombstone",
        "principal_ref": state.principal,
        "committed_at": "2026-12-12T04:00:00Z",
    }
    port = _Faults(state)
    port.answers[(scope, lane)] = {"status": "failed", "code": "OBJECT_NOT_FOUND"}
    port.pages[scope] = [
        {
            "contract_version": "1.0",
            "scope_ref": scope,
            "consumer_ref": state.principal,
            "events": [tombstone],
            "next_cursor": f"cur:{scope}:{state.principal}:{tombstone['journal_seq']}",
            "coverage": "complete",
            "high_water_seq": tombstone["journal_seq"],
            "observed_at": "2026-12-12T04:00:01Z",
        }
    ]
    second = _snap(port, campaigns=["c1"], since=first)
    (change,) = second["changed_since"]
    assert change["state_ref_before"] == before["state_ref"]
    assert change["state_ref_now"] is None
    assert (change["outcome"], change["withdrawn"]) == ("NOT_FOUND", True)
    (page,) = [p for p in second["events"] if p["scope"] == scope]
    assert [(e["event_kind"], e["object"]) for e in page["events"]] == [("tombstoned", lane)]
    assert page["events_of_uncited_objects"] == 0
    assert page["events_at_or_before_cited_revision"] == 0


def test_a_bounded_baseline_never_reports_old_history_as_change(
    state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Small pages: the first read stops short of the journal head. Nothing moved afterwards,
    so the next run must list no event; a real change after that is listed alone."""
    for step in range(6):
        _transition_lane(state, "c1", "L1", f"step-{step}")
    scope = backend.campaign_scope("c1")
    assert len(state.journal[scope]) == 9
    monkeypatch.setattr(planner_state, "EVENT_PAGE_LIMIT", 2)
    monkeypatch.setattr(planner_state, "MAX_EVENT_PAGES", 2)
    first = _snap(state, campaigns=["c1"])
    (page,) = [p for p in first["events"] if p["scope"] == scope]
    assert page["coverage"] == "bounded"  # 4 of 9 events read
    assert first["status"] == "PARTIAL"
    assert any(reason.startswith(f"EVENTS_BOUNDED: {scope}") for reason in first["reasons"])

    second = _snap(state, campaigns=["c1"], since=first)
    assert second["changed_since"] == []
    (page,) = [p for p in second["events"] if p["scope"] == scope]
    assert page["basis"] == "SINCE_CURSOR"
    assert page["events"] == []  # events 5-8 predate the first snapshot's cited revisions
    assert page["events_at_or_before_cited_revision"] == 4

    _transition_lane(state, "c1", "L1", "moved")
    third = _snap(state, campaigns=["c1"], since=second)
    (change,) = third["changed_since"]
    (page,) = [p for p in third["events"] if p["scope"] == scope]
    assert [event["state_ref"] for event in page["events"]] == [change["state_ref_now"]]
    assert page["events_at_or_before_cited_revision"] == 1  # the ninth, still history


# --------------------------------------------------------------------------- persistable


def test_the_persistable_projection_carries_no_state_payload(state: Any) -> None:
    document = _snap(state, campaigns=["c1"], sessions=["session_a"])
    assert SECRET_MARKER in json.dumps(document["scopes"])  # the session view does carry text
    persistable = document["persistable"]
    assert SECRET_MARKER not in json.dumps(persistable)
    assert persistable["schema"] == planner_state.PERSISTABLE_SCHEMA
    assert persistable["tag"] == "strategic-state-observation"
    assert persistable["authority_effect"] == "none"
    assert set(persistable) == {
        "schema",
        "tag",
        "scopes",
        "cursors",
        "coverage",
        "authority_effect",
    }
    for row in persistable["scopes"]:
        assert set(row) == {"state_ref", "scope", "object", "revision", "digest"}
    for row in persistable["cursors"]:
        assert set(row) == {"scope", "cursor"}
    assert len(persistable["scopes"]) == len(document["scopes"])


# --------------------------------------------------------------------------- CLI


def test_cli_reports_unavailable_with_exit_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    assert planner_state.main(["snapshot", "--campaign", "c1"]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "STATE_UNAVAILABLE"
    assert out["schema"] == planner_state.SNAPSHOT_SCHEMA


def test_cli_prints_the_snapshot_and_refuses_a_bad_since(
    state: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    choice = backend.BackendChoice("state", [], backend.CtoStateStore(state))
    monkeypatch.setattr(planner_state.backend, "resolve_backend", lambda *_a, **_k: choice)
    assert planner_state.main(["snapshot", "--campaign", "c1", "--campaign", "c2"]) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["status"] == "OK"
    since = tmp_path / "since.json"
    since.write_text(json.dumps(first["persistable"]), "utf-8")
    assert planner_state.main(["snapshot", "--campaign", "ghost", "--since", str(since)]) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "PARTIAL"
    since.write_text(json.dumps({"schema": "nope"}), "utf-8")
    assert planner_state.main(["snapshot", "--campaign", "c1", "--since", str(since)]) == 1
    assert "SINCE_INVALID" in json.loads(capsys.readouterr().out)["reason"]
    assert planner_state.main(["snapshot", "--since", str(tmp_path / "absent.json")]) == 1
    assert {action for action, _ in state.calls} == {"state.get", "state.events"}


def test_every_snapshot_this_reader_prints_passes_the_episodes_shape_check(state: Any) -> None:
    """``strategic_reconcile.py episode --state`` refuses a snapshot of any other shape."""
    import strategic_reconcile

    first = _snap(state, campaigns=["c1"], sessions=["session_a"], repos=[REPO])
    snapshots = [
        first,
        _snap(state, campaigns=["c1", "absent-campaign"], since=first),
        planner_state.snapshot(campaigns=["c1"], env={}, port_factory=lambda _tenant: state),
    ]
    assert [s["status"] for s in snapshots] == ["OK", "PARTIAL", "STATE_UNAVAILABLE"]
    for snapshot in snapshots:
        printed = json.loads(json.dumps(snapshot))
        assert strategic_reconcile.state_snapshot_problems(printed) == []
