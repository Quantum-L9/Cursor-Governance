"""CAMPAIGN-STATE-CONVERGENCE C3: lane ownership and repository-scope reservations in State.

Proven against the in-process double of l9-state's published contract:

* two agents racing for one lane cannot both execute it: State's fenced claim admits one
  holder, and the runtime gateway (``autonomy/runtime`` CapabilityGateway) authorises a lease
  that names the lane only while that holder's claim still renews (execution authority and
  ownership must both agree);
* overlapping campaigns cannot mutate overlapping scopes concurrently without authorisation:
  reservations are admitted at repository scope, fenced on the record's revision, so a
  concurrent overlapping admission loses and is refused; a recorded authorisation lets it in;
* a lease that names no lane is judged exactly as before.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_claims  # noqa: E402
import cto_state_backend as backend  # noqa: E402

from autonomy.compiler.graph_compiler import compile_graph  # noqa: E402
from autonomy.models import CampaignAuthorization, DeploymentManifest  # noqa: E402
from autonomy.policy_loader import load_example  # noqa: E402
from autonomy.runtime.engine import AutonomyRuntime  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
AGENT = "coordinator-1"


def _double() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_c3_state_double", Path(__file__).with_name("test_cto_state_backend.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PublishedContractState()


@pytest.fixture
def state() -> Any:
    return _double()


@pytest.fixture
def store(state: Any) -> backend.CtoStateStore:
    return backend.CtoStateStore(state)


def _register(store: Any, ws: Path, campaign: str, lane: str, paths: list[str], **kw: Any):
    return cto_claims.register_state(
        store, ws, repo=REPO, campaign=campaign, session=f"session_{campaign}", lane=lane,
        paths=paths, **kw,
    )  # fmt: skip


def _runtime(tmp: Path, verifier: Any) -> tuple[AutonomyRuntime, str]:
    campaign_payload = load_example("w7-campaign.json")
    campaign_payload["base_state"]["commit_sha"] = "abc1234"
    deployment = load_example("w7-deployment.json")
    compiled = compile_graph(
        CampaignAuthorization.from_dict(campaign_payload),
        DeploymentManifest.from_dict(deployment),
        load_example("w7-actions.json"),
    )
    runtime = AutonomyRuntime.from_repository(
        repository_root=ROOT,
        database_path=tmp / "runtime.sqlite3",
        signing_key="test-signing-key",
        lane_ownership=verifier,
    )
    runtime.bootstrap(
        campaign_payload=campaign_payload,
        deployment_payload=deployment,
        graph_payload=compiled.to_dict(),
    )
    return runtime, campaign_payload["campaign_id"]


def _authorize(runtime: AutonomyRuntime, campaign_id: str, metadata: dict | None) -> Any:
    lease = runtime.leases.issue(
        campaign_id=campaign_id,
        action_id="campaign-coordinator",
        agent_id=AGENT,
        metadata=metadata,
    )
    runtime.leases.acknowledge(
        lease_id=lease.lease_id, agent_id=AGENT, accepted_capabilities=["campaign.inspect"]
    )
    decision = runtime.gateway.authorize(
        lease_id=lease.lease_id, agent_id=AGENT, capability="campaign.inspect"
    )
    runtime.leases.release(lease_id=lease.lease_id, actor=AGENT)
    return decision


LANE = {"lane_claim": {"campaign": "c1", "lane": "L1"}}


def test_two_agents_racing_for_one_lane_cannot_both_execute_it(
    store: Any, state: Any, tmp_path: Path
) -> None:
    first, second = tmp_path / "agent-a", tmp_path / "agent-b"
    first.mkdir()
    second.mkdir()
    _register(store, first, "c1", "L1", ["ops/x/**"])
    with pytest.raises(cto_claims.ClaimsError, match="CLAIM_ACTIVE"):
        _register(store, second, "c1", "L1", ["ops/x/**"])
    # The loser left the winner's reservation intact.
    rows = state.objects[(backend.repo_scope(REPO), "reservations")][-1]["payload"]
    assert [(r["campaign"], r["lane"]) for r in rows["reservations"]] == [("c1", "L1")]

    with tempfile.TemporaryDirectory() as tmp:
        runtime_a, cid = _runtime(Path(tmp), cto_claims.lane_ownership_verifier(store, first))
        assert _authorize(runtime_a, cid, LANE).allowed
    with tempfile.TemporaryDirectory() as tmp:
        runtime_b, cid = _runtime(Path(tmp), cto_claims.lane_ownership_verifier(store, second))
        denied = _authorize(runtime_b, cid, LANE)
        assert not denied.allowed and denied.code == "LANE_CLAIM_INVALID"
        assert "holds no State claim" in denied.message

    # The claim lapses and the second agent takes it: the first agent's lease stops executing.
    state.now += timedelta(seconds=cto_claims.CLAIM_TTL_SECONDS + 60)
    _register(store, second, "c1", "L1", ["ops/x/**"])
    with tempfile.TemporaryDirectory() as tmp:
        runtime_a, cid = _runtime(Path(tmp), cto_claims.lane_ownership_verifier(store, first))
        stale = _authorize(runtime_a, cid, LANE)
        assert not stale.allowed and stale.code == "LANE_CLAIM_INVALID"
        assert "no longer held" in stale.message


def test_a_lease_naming_a_lane_without_a_verifier_fails_closed_and_others_are_unchanged(
    tmp_path: Path,
) -> None:
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    runtime, cid = _runtime(tmp_path / "one", None)
    unverifiable = _authorize(runtime, cid, LANE)
    assert not unverifiable.allowed and unverifiable.code == "LANE_CLAIM_UNVERIFIABLE"
    plain, cid = _runtime(tmp_path / "two", None)
    assert _authorize(plain, cid, None).allowed  # no lane named: judged exactly as before


def test_overlapping_campaigns_cannot_reserve_overlapping_scopes_without_authorisation(
    store: Any, state: Any, tmp_path: Path
) -> None:
    _register(store, tmp_path, "c1", "L1", ["ops/autonomy/**"])
    with pytest.raises(cto_claims.ClaimsError, match="RESERVATION_OVERLAP") as refused:
        _register(store, tmp_path, "c2", "L2", ["ops/autonomy/cto_claims.py"])
    assert "c1/L1 (ops/autonomy/cto_claims.py)" in str(refused.value)
    # The refused register released the claim it had just taken.
    assert backend.held_claim(tmp_path, "c2", "L2") is None
    _register(store, tmp_path, "c3", "L3", ["docs/**"])  # disjoint: admitted
    allowed = _register(
        store,
        tmp_path,
        "c2",
        "L2",
        ["ops/autonomy/cto_claims.py"],
        overlap_authorized={"c1": "decision D-7: founder approved the shared edit"},
    )
    assert allowed["claim"]["paths"] == ["ops/autonomy/cto_claims.py"]
    rows = state.objects[(backend.repo_scope(REPO), "reservations")][-1]["payload"]
    by_lane = {r["lane"]: r for r in rows["reservations"]}
    assert by_lane["L2"]["overlap_authorized"] == {
        "c1": "decision D-7: founder approved the shared edit"
    }
    assert set(by_lane) == {"L1", "L2", "L3"}


class _Racing:
    """A store whose first reservation write is preceded by a competing campaign's admission."""

    def __init__(self, inner: backend.CtoStateStore, rival: Any) -> None:
        self.inner, self.rival, self.raced = inner, rival, False

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def put(self, scope: str, object_id: str, kind: str, payload: Any, **kw: Any) -> Any:
        if kind == "reservations" and not self.raced:
            self.raced = True
            self.rival()
        return self.inner.put(scope, object_id, kind, payload, **kw)


def test_concurrent_overlapping_admissions_cannot_both_succeed(store: Any, tmp_path: Path) -> None:
    def rival() -> None:
        cto_claims.reserve_state(
            store, repo=REPO, campaign="c1", lane="L1", session="session_c1",
            paths=["ops/autonomy/**"],
        )  # fmt: skip

    racing = _Racing(store, rival)
    with pytest.raises(cto_claims.ClaimsError, match="RESERVATION_OVERLAP"):
        cto_claims.reserve_state(
            racing, repo=REPO, campaign="c2", lane="L2", session="session_c2",
            paths=["ops/autonomy/x.py"],
        )  # fmt: skip
    found = store.read(backend.repo_scope(REPO), "reservations")
    assert [r["campaign"] for r in found["payload"]["reservations"]] == ["c1"]


def test_release_drops_the_reservation(store: Any, tmp_path: Path) -> None:
    _register(store, tmp_path, "c1", "L1", ["ops/a/**"])
    cto_claims.release_state(
        store, tmp_path, repo=REPO, campaign="c1", lane="L1",
        stood_down={"L1": "CTO-STATUS: stood-down"},
    )  # fmt: skip
    found = store.read(backend.repo_scope(REPO), "reservations")
    assert found["payload"]["reservations"] == []
    _register(store, tmp_path, "c2", "L2", ["ops/a/b.py"])  # the scope is free again
