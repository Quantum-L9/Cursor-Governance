"""CTO-CLAIMS-STATE: cto_claims lane claims through l9-state, behind L9_CTO_STATE_BACKEND.

Follow-on to CTO-STATE-BACKEND (#2041), master M-ASN-CG-36 / M-NOT-CG-41. Lane claims become
``state.claim`` / ``state.renew`` / ``state.release`` on the lane aggregate, fenced:
``fencing_token`` is monotonic per StateKey and a stale holder is refused ``CLAIM_STALE_FENCE``.
With the switch off nothing changes (switch-off parity). The harness is #2041's: the same
in-process double of l9-state's pinned published contract (``PublishedContractState`` in
``test_cto_state_backend.py``), which validates every request and answer against the pinned
schemas and answers only published reason codes.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_claims  # noqa: E402
import cto_state_backend as backend  # noqa: E402

HERE = Path(__file__).resolve().parent


def _sibling(name: str) -> ModuleType:
    """Load a sibling test module by path (the suite runs with --import-mode=importlib)."""
    spec = importlib.util.spec_from_file_location(f"_cg_{name}", HERE / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


CONTRACT = _sibling("test_cto_state_backend")
REGISTRY = _sibling("test_cto_claims")
PublishedContractState = CONTRACT.PublishedContractState
FakeRest = REGISTRY.FakeRest

REPO = "Quantum-L9/Cursor-Governance"
CAMPAIGN = "c1"
CTO = "session_cto"
SCOPE = backend.campaign_scope(CAMPAIGN)
STOOD_DOWN = "CTO-STATUS: stood-down (no unpushed work)"
LANE_SCHEMA = json.loads((REPO_ROOT / backend.SCHEMAS["lane"]).read_text(encoding="utf-8"))


def _now() -> str:
    return "2026-12-12T06:00:00Z"


@pytest.fixture
def state() -> PublishedContractState:
    return PublishedContractState()


@pytest.fixture
def store(state: PublishedContractState) -> backend.CtoStateStore:
    return backend.CtoStateStore(state)


def _register(store, workspace: Path, lane: str = "L1", paths=("ops/x.py",), **kw) -> dict:
    return cto_claims.register_state(
        store,
        workspace,
        repo=REPO,
        campaign=CAMPAIGN,
        session=CTO,
        lane=lane,
        paths=list(paths),
        now=_now,
        **kw,
    )


def _lane(state: PublishedContractState, lane: str = "L1") -> dict[str, Any]:
    return state.objects[(SCOPE, backend.lane_object(lane))][-1]["payload"]


def _actions(state: PublishedContractState) -> list[str]:
    return [action for action, _ in state.calls]


# ------------------------------------------------------------------ claim


def test_register_claims_the_lane_in_state_and_writes_its_claim_row_fenced(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    result = _register(store, tmp_path, paths=["ops/b.py", "ops/a.py"], pr=7)

    assert result["fencing_token"] == 1
    assert result["grants_permission"] is False and result["advisory"] is True
    writes = [a for a in _actions(state) if a != "state.get"]
    # C3: the lane is claimed, its paths reserved at repository scope, then its row written.
    assert writes == ["state.create", "state.claim", "state.create", "state.transition"]
    payload = _lane(state)
    jsonschema.validate(payload, LANE_SCHEMA)
    assert payload["claim"] == {
        "paths": ["ops/a.py", "ops/b.py"],
        "pr": 7,
        "state": "published",
        "cto_session": CTO,
        "repo": REPO,
        "updated_at": "2026-12-12T06:00:00Z",
    }
    transition = [r for a, r in state.calls if a == "state.transition"][-1]
    held = backend.held_claim(tmp_path, CAMPAIGN, "L1")
    assert held is not None
    assert transition["claim_id"] == held["claim_id"]
    assert transition["fencing_token"] == held["fencing_token"] == 1


def test_a_second_register_reuses_the_held_claim_and_keeps_the_fence(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path)
    again = _register(store, tmp_path, paths=["ops/y.py"], state="active")

    assert again["fencing_token"] == 1
    assert _actions(state).count("state.claim") == 1
    assert _lane(state)["claim"]["paths"] == ["ops/y.py"]
    assert _lane(state)["claim"]["state"] == "active"


def test_a_lane_another_holder_claims_is_refused_claim_active(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path / "a")
    with pytest.raises(cto_claims.ClaimsError, match="STATE_CONFLICT claim .*CLAIM_ACTIVE"):
        _register(store, tmp_path / "b")
    assert backend.held_claim(tmp_path / "b", CAMPAIGN, "L1") is None


# ------------------------------------------------------------------ renew


def test_renew_keeps_the_fence_and_moves_the_expiry(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path)
    before = state.claims[(SCOPE, "lane.L1")]["expires"]
    state.now += timedelta(minutes=30)

    renewed = cto_claims.renew_state(store, tmp_path, repo=REPO, campaign=CAMPAIGN, lane="L1")

    assert renewed["fencing_token"] == 1
    assert state.claims[(SCOPE, "lane.L1")]["expires"] > before
    assert renewed["expires_at"] == backend.held_claim(tmp_path, CAMPAIGN, "L1")["expires_at"]


def test_renew_needs_a_held_claim(store: backend.CtoStateStore, tmp_path: Path) -> None:
    with pytest.raises(cto_claims.ClaimsError, match="no State claim held on lane L1"):
        cto_claims.renew_state(store, tmp_path, repo=REPO, campaign=CAMPAIGN, lane="L1")


# ------------------------------------------------------------------ stale fence


def test_a_stale_holder_is_refused_claim_stale_fence_and_the_fence_only_grows(
    state: PublishedContractState,
    store: backend.CtoStateStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cto_claims, "CLAIM_TTL_SECONDS", 60)
    old, new = tmp_path / "old", tmp_path / "new"
    _register(store, old)
    state.now += timedelta(hours=1)  # the old holder's claim expires unrenewed

    taken = _register(store, new, paths=["ops/z.py"])
    assert taken["fencing_token"] == 2  # highest_fence + 1, never reused

    with pytest.raises(cto_claims.ClaimsError, match="CLAIM_STALE_FENCE"):
        _register(store, old, paths=["ops/stale.py"])
    assert backend.held_claim(old, CAMPAIGN, "L1") is None  # the stale claim is forgotten
    assert _lane(state)["claim"]["paths"] == ["ops/z.py"]  # nothing overwritten

    backend.remember_claim(old, CAMPAIGN, "L1", {"claim_id": "claim-2", "fencing_token": 1})
    with pytest.raises(cto_claims.ClaimsError, match="STATE_CONFLICT renew .*CLAIM_STALE_FENCE"):
        cto_claims.renew_state(store, old, repo=REPO, campaign=CAMPAIGN, lane="L1")


def test_an_expired_claim_cannot_be_renewed(
    state: PublishedContractState,
    store: backend.CtoStateStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cto_claims, "CLAIM_TTL_SECONDS", 60)
    _register(store, tmp_path)
    state.now += timedelta(hours=1)
    with pytest.raises(cto_claims.ClaimsError, match="CLAIM_EXPIRED"):
        cto_claims.renew_state(store, tmp_path, repo=REPO, campaign=CAMPAIGN, lane="L1")
    assert backend.held_claim(tmp_path, CAMPAIGN, "L1") is None


# ------------------------------------------------------------------ release


def test_release_records_the_stood_down_line_then_frees_the_claim(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path)
    with pytest.raises(cto_claims.ClaimsError, match="stood-down"):
        cto_claims.release_state(store, tmp_path, repo=REPO, campaign=CAMPAIGN, lane="L1")

    released = cto_claims.release_state(
        store, tmp_path, repo=REPO, campaign=CAMPAIGN, lane="L1", stood_down={"L1": STOOD_DOWN}
    )

    assert released["released"] == ["L1"]
    row = _lane(state)["claim"]
    assert row["state"] == "released" and row["stood_down"] == STOOD_DOWN
    jsonschema.validate(_lane(state), LANE_SCHEMA)
    assert (SCOPE, "lane.L1") not in state.claims
    assert backend.held_claim(tmp_path, CAMPAIGN, "L1") is None
    assert _register(store, tmp_path)["fencing_token"] == 2  # released keeps highest_fence


def test_release_without_a_lane_releases_every_held_lane(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path, lane="L1")
    _register(store, tmp_path, lane="L2", paths=["docs/b.md"])
    released = cto_claims.release_state(
        store,
        tmp_path,
        repo=REPO,
        campaign=CAMPAIGN,
        stood_down={"L1": STOOD_DOWN, "L2": STOOD_DOWN},
    )
    assert released["released"] == ["L1", "L2"]
    assert backend.held_lanes(tmp_path, CAMPAIGN) == {}


def test_a_supersession_release_stays_on_the_registry(
    store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path)
    with pytest.raises(cto_claims.ClaimsError, match="not available on the State backend"):
        cto_claims.release_state(
            store,
            tmp_path,
            repo=REPO,
            campaign=CAMPAIGN,
            lane="L1",
            superseded_by="c2",
            reason="renamed",
        )


# ------------------------------------------------------------------ expiry of dead lanes

OTHER = "c-other"


def _clock(state: PublishedContractState):
    return lambda: state.now.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _dead_lane(state, store, workspace: Path, lane: str = "L1", paths=("ops/x.py",), **kw) -> None:
    """A lane whose session registered it and was never heard from again."""
    cto_claims.register_state(
        store, workspace, repo=REPO, campaign=CAMPAIGN, session=CTO, lane=lane,
        paths=list(paths), now=_clock(state), **kw,
    )  # fmt: skip


def _expire(state, store, **kw) -> dict[str, Any]:
    return cto_claims.expire_lanes(store, repo=REPO, now=_clock(state), **kw)


def _reserved(state: PublishedContractState) -> list[str]:
    rows = state.objects[(backend.repo_scope(REPO), "reservations")][-1]["payload"]
    return [row["lane"] for row in rows["reservations"]]


def test_a_dead_lane_is_released_and_its_files_are_free(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=25)

    before = len(state.calls)
    named = _expire(state, store, dry_run=True)
    assert [row["lane"] for row in named["expired"]] == ["L1"] and named["dry_run"] is True
    assert {a for a, _ in state.calls[before:]} == {"state.get"}  # a dry run changes nothing

    done = _expire(state, store)
    assert [row["lane"] for row in done["expired"]] == ["L1"] and done["kept"] == []
    assert done["grants_permission"] is False
    assert _reserved(state) == []
    claim = _lane(state)["claim"]
    assert claim["state"] == "released" and "stood_down" not in claim  # nobody stood down
    jsonschema.validate(_lane(state), LANE_SCHEMA)
    assert (SCOPE, "lane.L1") not in state.claims  # the expiry's own claim is not left behind


def test_registering_a_lane_first_frees_the_dead_ones_it_overlaps(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    def other() -> dict[str, Any]:
        return cto_claims.register_state(
            store, tmp_path / "other", repo=REPO, campaign=OTHER, session="session_new",
            lane="N1", paths=["ops/x.py"], now=_clock(state),
        )  # fmt: skip

    (tmp_path / "other").mkdir()
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=23)
    with pytest.raises(cto_claims.ClaimsError, match="RESERVATION_OVERLAP"):
        other()
    state.now += timedelta(hours=2)
    assert other()["claim"]["paths"] == ["ops/x.py"]
    assert _reserved(state) == ["N1"]


def _live_claim(state, store, workspace) -> None:
    assert store.claim(SCOPE, backend.lane_object("L1"), ttl_seconds=3600).committed


def _campaign_written(state, store, workspace) -> None:
    payload = backend.campaign_aggregate(CONTRACT.CAMPAIGN, CONTRACT._ledger())
    assert store.put(SCOPE, "campaign", "campaign", payload, label="tick").committed


def _session_seen(state, store, workspace) -> None:
    payload = {
        "kind": "l9.session", "grants_permission": False, "session": CTO, "actor": "a",
        "surface": "s", "repositories": [], "objective": "", "owned_prs": [], "holds": [],
        "blockers": [], "pushes": [], "started_at": "x", "updated_at": "x",
    }  # fmt: skip
    assert store.put(f"l9.session/{CTO}", "session", "session", payload, label="stop").committed


def _builder_assigned(state, store, workspace) -> None:
    found = store.read(SCOPE, backend.lane_object("L1"))
    found["payload"]["builder"] = {"agent": "coding-1", "session": "session_child"}
    # Written in place, so its age is unchanged and only the builder can keep the lane.
    state.objects[(SCOPE, backend.lane_object("L1"))][-1]["payload"] = found["payload"]


@pytest.mark.parametrize(
    ("alive", "why"),
    [
        (_live_claim, "CLAIM_ACTIVE"),
        (_campaign_written, "campaign was written"),
        (_session_seen, "session was active"),
        (_builder_assigned, "a builder is assigned"),
    ],
)
def test_any_sign_of_life_keeps_the_lane(
    alive: Any,
    why: str,
    state: PublishedContractState,
    store: backend.CtoStateStore,
    tmp_path: Path,
) -> None:
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=25)
    alive(state, store, tmp_path)
    done = _expire(state, store)
    assert done["expired"] == [] and why in done["kept"][0]["why"]
    assert _reserved(state) == ["L1"] and _lane(state)["claim"]["state"] == "planned"


def test_a_lane_with_a_pull_request_or_under_a_day_old_is_kept(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _dead_lane(state, store, tmp_path, lane="L1", pr=7)
    state.now += timedelta(hours=2)
    _dead_lane(state, store, tmp_path, lane="L2", paths=["docs/b.md"])
    state.now += timedelta(hours=23)
    done = _expire(state, store)
    assert done["expired"] == []
    assert {row["lane"]: row["why"] for row in done["kept"]} == {
        "L1": "it has a pull request",
        "L2": "reserved in the last 24 h",
    }


def test_an_unreadable_state_frees_nothing(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=25)

    class Unreadable(backend.CtoStateStore):
        def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
            if object_id == "campaign":
                raise backend.StateUnavailable("timed out")
            return super().read(scope, object_id)

    with pytest.raises(backend.StateUnavailable):
        _expire(state, Unreadable(state))
    assert _reserved(state) == ["L1"]
    # Registration elsewhere is not stopped by housekeeping it could not finish.
    cto_claims.register_state(
        Unreadable(state), tmp_path, repo=REPO, campaign=OTHER, session="session_new",
        lane="N1", paths=["docs/n.md"], now=_clock(state),
    )  # fmt: skip
    assert sorted(_reserved(state)) == ["L1", "N1"]


def test_a_lane_that_moves_during_the_expiry_is_left_alone(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=25)

    class Racing(backend.CtoStateStore):
        """The lane's CTO comes back between the first look and the expiry's claim."""

        def claim(self, scope: str, object_id: str, *, ttl_seconds: int = 3600) -> Any:
            _campaign_written(state, store, tmp_path)
            return super().claim(scope, object_id, ttl_seconds=ttl_seconds)

    done = _expire(state, Racing(state))
    assert done["expired"] == [] and "campaign was written" in done["kept"][0]["why"]
    assert _reserved(state) == ["L1"] and (SCOPE, "lane.L1") not in state.claims


def test_two_expiries_at_once_free_a_lane_once(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=25)

    class Second(backend.CtoStateStore):
        inner: dict[str, Any] | None = None

        def claim(self, scope: str, object_id: str, *, ttl_seconds: int = 3600) -> Any:
            taken = super().claim(scope, object_id, ttl_seconds=ttl_seconds)
            self.inner = _expire(state, store)  # another session, while this one holds the claim
            return taken

    first = Second(state)
    assert [row["lane"] for row in _expire(state, first)["expired"]] == ["L1"]
    assert first.inner is not None and "CLAIM_ACTIVE" in first.inner["kept"][0]["why"]
    assert _reserved(state) == [] and _lane(state)["claim"]["state"] == "released"


def _orphan(state, store, workspace: Path) -> None:
    """A reservation State holds no lane for, as a campaign renamed on 2026-12-23 left one."""
    cto_claims.reserve_state(
        store, repo=REPO, campaign=CAMPAIGN, lane="L1", session=CTO, paths=["tests"],
        now=_clock(state),
    )  # fmt: skip
    assert (SCOPE, backend.lane_object("L1")) not in state.objects


def test_a_reservation_with_no_lane_is_cleared_after_a_day(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _orphan(state, store, tmp_path)
    state.now += timedelta(hours=23)
    young = _expire(state, store)
    assert young["expired"] == [] and "last 24 h" in young["kept"][0]["why"]

    state.now += timedelta(hours=2)
    assert [row["lane"] for row in _expire(state, store, dry_run=True)["expired"]] == ["L1"]
    assert _reserved(state) == ["L1"]
    assert [row["lane"] for row in _expire(state, store)["expired"]] == ["L1"]
    assert _reserved(state) == []
    # No lane is invented to release, and nothing is claimed.
    assert (SCOPE, backend.lane_object("L1")) not in state.objects
    assert "state.claim" not in _actions(state)


@pytest.mark.parametrize(
    ("alive", "why"),
    [(_campaign_written, "campaign was written"), (_session_seen, "session was active")],
)
def test_a_reservation_with_no_lane_is_kept_while_its_cto_is_active(
    alive: Any,
    why: str,
    state: PublishedContractState,
    store: backend.CtoStateStore,
    tmp_path: Path,
) -> None:
    _orphan(state, store, tmp_path)
    state.now += timedelta(hours=25)
    alive(state, store, tmp_path)
    done = _expire(state, store)
    assert done["expired"] == [] and why in done["kept"][0]["why"]
    assert _reserved(state) == ["L1"]


def test_a_reservation_made_again_after_it_was_judged_stays(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _orphan(state, store, tmp_path)
    state.now += timedelta(hours=25)

    class Renewed(backend.CtoStateStore):
        """The CTO reserves the same lane again while its old reservation is being judged."""

        done = False

        def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
            found = super().read(scope, object_id)
            if object_id == "session" and not self.done:
                self.done = True
                payload = store.read(backend.repo_scope(REPO), "reservations")["payload"]
                payload = json.loads(json.dumps(payload))
                payload["reservations"][0]["reserved_at"] = _clock(state)()
                assert store.put(
                    backend.repo_scope(REPO), "reservations", "reservations", payload, label="x"
                ).committed
            return found

    done = _expire(state, Renewed(state))
    assert done["expired"] == [] and done["kept"][0]["why"] == "its reservation changed"
    assert _reserved(state) == ["L1"]


def test_a_released_lane_left_holding_files_is_cleared(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    """The holder released the lane and died before it dropped the reservation."""
    _dead_lane(state, store, tmp_path)
    found = store.read(SCOPE, backend.lane_object("L1"))
    found["payload"]["claim"].update(state="released", stood_down=STOOD_DOWN)
    state.objects[(SCOPE, backend.lane_object("L1"))][-1]["payload"] = found["payload"]
    state.now += timedelta(hours=25)
    assert [row["lane"] for row in _expire(state, store)["expired"]] == ["L1"]
    assert _lane(state)["claim"]["stood_down"] == STOOD_DOWN and _reserved(state) == []


def test_the_expire_command_needs_state_and_writes_no_registry_comment(
    state: PublishedContractState,
    store: backend.CtoStateStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _dead_lane(state, store, tmp_path)
    state.now += timedelta(hours=25)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", lambda _tenant: state)
    monkeypatch.setattr(cto_claims, "_now", _clock(state))
    rest = FakeRest()

    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    assert cto_claims.main(["expire", "--repo", REPO], rest=rest) == 2
    assert "State claim operation" in json.loads(capsys.readouterr().out)["error"]
    assert _reserved(state) == ["L1"]

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    assert cto_claims.main(["expire", "--repo", REPO, "--dry-run"], rest=rest) == 0
    assert json.loads(capsys.readouterr().out)["dry_run"] is True
    assert _reserved(state) == ["L1"]
    assert cto_claims.main(["expire", "--repo", REPO], rest=rest) == 0
    assert [r["lane"] for r in json.loads(capsys.readouterr().out)["expired"]] == ["L1"]
    assert _reserved(state) == [] and rest.calls == []


class _TickBetween(backend.CtoStateStore):
    """Lets a campaign tick write the lane right after the claim command reads it."""

    def __init__(self, port: Any, tick: Any, after_reads: int) -> None:
        super().__init__(port)
        self.tick, self.left = tick, after_reads

    def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
        found = super().read(scope, object_id)
        self.left -= 1
        if self.left == 0:
            self.tick()
        return found


def test_a_claim_write_is_fenced_on_the_read_it_was_derived_from(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path)
    held = backend.held_lanes(tmp_path, CAMPAIGN)
    choice = backend.BackendChoice("state", [], store)

    def tick() -> None:
        assert backend.sync_campaign(choice, CONTRACT.CAMPAIGN, CONTRACT._ledger(), held=held) == []

    # _hold_lane's read, the C3 reservation read, then register's read
    racing = _TickBetween(state, tick, after_reads=3)
    with pytest.raises(cto_claims.ClaimsError, match="REVISION_CONFLICT"):
        _register(racing, tmp_path, paths=["ops/late.py"])
    payload = _lane(state)
    assert payload["state"] == "working"  # the tick's write survives
    assert payload["claim"]["paths"] == ["ops/x.py"]  # nothing overwritten by the older read


# ------------------------------------------------------------------ the tick keeps claims


def test_the_tick_carries_the_claim_over_and_writes_the_held_lane_fenced(
    state: PublishedContractState, store: backend.CtoStateStore, tmp_path: Path
) -> None:
    _register(store, tmp_path)
    campaign = dict(CONTRACT.CAMPAIGN)
    choice = backend.BackendChoice("state", [], store)

    unfenced = backend.sync_campaign(choice, campaign, CONTRACT._ledger())
    assert any("CLAIM_REQUIRED" in line for line in unfenced)  # a claimed lane needs the claim

    lines = backend.sync_campaign(
        choice, campaign, CONTRACT._ledger(), held=backend.held_lanes(tmp_path, CAMPAIGN)
    )
    assert lines == []
    payload = _lane(state)
    assert payload["state"] == "working"  # the tick's own fields
    assert payload["claim"]["paths"] == ["ops/x.py"]  # the claim row, carried over
    jsonschema.validate(payload, LANE_SCHEMA)


# ------------------------------------------------------------------ CLI and the switch


def _registry() -> FakeRest:
    """A repository that has its registry issue: HOME-REPO opens none for a campaign that no
    ledger knows, and these tests use one."""
    rest = FakeRest()
    cto_claims.ensure_registry(rest, REPO)
    return rest


def _main(argv: list[str], rest: FakeRest, capsys: pytest.CaptureFixture[str]) -> tuple[int, Any]:
    code = cto_claims.main(argv, rest=rest)
    out = capsys.readouterr().out
    return code, json.loads(out)


REGISTER = [
    "register",
    "--repo",
    REPO,
    "--campaign",
    CAMPAIGN,
    "--cto-session",
    CTO,
    "--lane",
    "L1",
    "--paths",
    "ops/x.py",
]


def _no_state(_tenant: str) -> Any:
    raise AssertionError("switch off must never build a State port")


def test_switch_off_is_exactly_todays_registry_comment_claim(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", _no_state)

    rest = _registry()
    code, result = _main(REGISTER, rest, capsys)
    direct = cto_claims.register(
        _registry(),
        repo=REPO,
        campaign=CAMPAIGN,
        session=CTO,
        lane="L1",
        paths=["ops/x.py"],
        now=_now,
    )

    assert code == 0
    assert "backend" not in result
    expected = json.loads(json.dumps(direct))
    for doc in (result, expected):  # register's clock default is bound at definition
        doc["claim"].pop("updated_at")
    assert result == expected
    assert len(rest.docs()) == 1
    assert not (tmp_path / backend.HELD_CLAIMS_REL).exists()


def test_switch_off_renew_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    argv = ["renew", "--repo", REPO, "--campaign", CAMPAIGN, "--cto-session", CTO, "--lane", "L1"]
    code, result = _main(argv, FakeRest(), capsys)
    assert code == 2
    assert "L9_CTO_STATE_BACKEND is off" in result["error"]


def test_switch_on_claims_through_state_and_names_the_backend(
    state: PublishedContractState,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", lambda _tenant: state)

    rest = _registry()
    code, result = _main(REGISTER, rest, capsys)
    assert code == 0
    assert result["backend"] == "STATE_BACKEND state"
    assert result["fencing_token"] == 1
    assert _lane(state)["claim"]["paths"] == ["ops/x.py"]
    # State holds the fenced claim; the registry comment stays the cross-campaign index.
    (doc,) = rest.docs()
    assert doc["lanes"] == [{"lane": "L1", "paths": ["ops/x.py"], "pr": None, "state": "planned"}]
    assert result["registry"]["comment_id"]

    renew = ["renew", "--repo", REPO, "--campaign", CAMPAIGN, "--cto-session", CTO, "--lane", "L1"]
    code, renewed = _main(renew, rest, capsys)
    assert code == 0 and renewed["fencing_token"] == 1

    release = [
        "release",
        "--repo",
        REPO,
        "--campaign",
        CAMPAIGN,
        "--cto-session",
        CTO,
        "--lane",
        "L1",
        "--stood-down",
        STOOD_DOWN,
    ]
    code, released = _main(release, rest, capsys)
    assert code == 0 and released["released"] == ["L1"]
    assert (SCOPE, "lane.L1") not in state.claims
    assert released["registry"]["released"] == ["L1"]
    (doc,) = rest.docs()
    assert doc["lanes"][0]["state"] == "released"
    assert doc["lanes"][0]["stood_down"] == STOOD_DOWN


def test_a_state_claim_is_visible_to_another_campaigns_overlap_check(
    state: PublishedContractState,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", lambda _tenant: state)
    rest = _registry()
    assert _main(REGISTER, rest, capsys)[0] == 0

    other = cto_claims.check(
        rest,
        repo=REPO,
        paths=["ops/x.py"],
        campaign="c2",
        open_prs=lambda _repo: [],
        ownership=REGISTRY.OWNERSHIP,
    )
    assert other["status"] == "overlap"


def test_a_registry_failure_after_a_state_write_is_reported_not_hidden(
    state: PublishedContractState,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise cto_claims.ClaimsError("registry unreachable")

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", lambda _tenant: state)
    monkeypatch.setattr(cto_claims, "register", broken)
    code, result = _main(REGISTER, _registry(), capsys)
    assert code == 0  # State committed the claim
    assert result["registry_error"] == "registry unreachable"
    assert _lane(state)["claim"]["paths"] == ["ops/x.py"]


def test_switch_on_reports_a_refusal_with_its_backend(
    state: PublishedContractState,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(backend.SWITCH_ENV, "on")
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", lambda _tenant: state)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    monkeypatch.chdir(tmp_path / "a")
    assert _main(REGISTER, FakeRest(), capsys)[0] == 0
    monkeypatch.chdir(tmp_path / "b")
    code, result = _main(REGISTER, FakeRest(), capsys)
    assert code == 2
    assert "CLAIM_ACTIVE" in result["error"]
    assert result["backend"] == "STATE_BACKEND state"


def test_switch_on_without_state_stops_and_writes_no_registry_claim(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Switch on, State unreachable: no claim is taken on the registry comment instead."""

    def unavailable(_tenant: str) -> Any:
        raise backend.StateUnavailable("l9-state client not installed (l9_state)")

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", unavailable)

    rest = FakeRest()
    code, result = _main(REGISTER, rest, capsys)
    assert code == 2
    assert result["error"].startswith("STATE_REQUIRED register")
    assert result["backend"] == (
        "STATE_BACKEND unavailable (skipped state: unavailable: l9-state client not installed "
        "(l9_state))"
    )
    assert rest.docs() == []  # no competing claim on the registry comment
    assert backend.load_held_claims(tmp_path) == {}  # and none cached locally


def test_the_claims_order_is_state_then_the_registry() -> None:
    off = backend.resolve_claims_backend({}, _no_state)
    assert off.name == "github" and off.store is None
    assert off.line == "STATE_BACKEND github (skipped state: off (L9_CTO_STATE_BACKEND not set))"
    on = backend.resolve_claims_backend({backend.SWITCH_ENV: "yes"}, PublishedContractState)
    assert on.name == "state" and on.store is not None

    def unreachable(_tenant: str) -> Any:
        raise backend.StateUnavailable("Gate client not configured")

    down = backend.resolve_claims_backend({backend.SWITCH_ENV: "yes"}, unreachable)
    assert down.name == "unavailable" and down.store is None
