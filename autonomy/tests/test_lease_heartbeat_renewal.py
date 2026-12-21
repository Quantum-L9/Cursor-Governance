"""L2-P1C (PATCH_LEDGER A3): a heartbeat on an active lease renews it, bounded.

The root autonomy lease was issued for 900 s and a heartbeat only stamped
`last_heartbeat_at`, so a long worker's root lease expired under it and every
later heartbeat was refused (`ROOT_HEARTBEAT_REFUSED: LEASE_NOT_ACTIVE`).
Operators sed-patched `default_lease_ttl_seconds` to 3600.

Both directions: a live lease is renewed; an expired or released lease is still
refused; renewal never passes `issued_at + max_lifetime` or the recorded parent
expiry, and never shortens a lease.
"""

from __future__ import annotations

import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from autonomy.compiler.graph_compiler import compile_graph
from autonomy.errors import PolicyViolation
from autonomy.models import CampaignAuthorization, DeploymentManifest
from autonomy.policy_loader import load_example
from autonomy.runtime.engine import (
    DEFAULT_MAX_LEASE_LIFETIME_SECONDS,
    MAX_LEASE_LIFETIME_CEILING_SECONDS,
    AutonomyRuntime,
)
from autonomy.runtime.timeutil import parse_timestamp, timestamp_text, utc_now

ROOT = Path(__file__).resolve().parents[2]
AGENT = "coordinator-1"
BASE = "abc1234"


class LeaseHeartbeatRenewalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        campaign_payload = load_example("w7-campaign.json")
        campaign_payload["base_state"]["commit_sha"] = BASE
        deployment_payload = load_example("w7-deployment.json")
        compiled = compile_graph(
            CampaignAuthorization.from_dict(campaign_payload),
            DeploymentManifest.from_dict(deployment_payload),
            load_example("w7-actions.json"),
        )
        self.runtime = AutonomyRuntime.from_repository(
            repository_root=ROOT,
            database_path=Path(self.tempdir.name) / "runtime.sqlite3",
            signing_key="test-signing-key",
        )
        self.runtime.bootstrap(
            campaign_payload=campaign_payload,
            deployment_payload=deployment_payload,
            graph_payload=compiled.to_dict(),
        )
        self.campaign_id = campaign_payload["campaign_id"]

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def _lease(self, *, metadata: dict | None = None):
        lease = self.runtime.leases.issue(
            campaign_id=self.campaign_id,
            action_id="campaign-coordinator",
            agent_id=AGENT,
            metadata=metadata,
        )
        self.runtime.leases.acknowledge(
            lease_id=lease.lease_id, agent_id=AGENT, accepted_capabilities=["campaign.inspect"]
        )
        return lease

    #: The only lease columns these tests move, each a fixed parameterized statement.
    _UPDATES = {
        "issued_at": "UPDATE leases SET issued_at = ? WHERE lease_id = ?",
        "expires_at": "UPDATE leases SET expires_at = ? WHERE lease_id = ?",
    }

    def _set(self, lease_id: str, **columns: str) -> None:
        unknown = sorted(set(columns) - set(self._UPDATES))
        if unknown:
            raise ValueError(f"no fixture update for lease column(s) {unknown}")
        with self.runtime.store.transaction() as connection:
            for name, value in columns.items():
                connection.execute(self._UPDATES[name], (value, lease_id))

    def _heartbeat(self, lease_id: str) -> None:
        self.runtime.leases.heartbeat(
            lease_id=lease_id, agent_id=AGENT, observed_base_sha=BASE, status="running"
        )

    def test_heartbeat_on_an_active_lease_extends_it(self) -> None:
        lease = self._lease()
        # The lease is about to expire: 30 s left of its 900 s.
        issued = utc_now() - timedelta(seconds=870)
        self._set(
            lease.lease_id,
            issued_at=timestamp_text(issued),
            expires_at=timestamp_text(issued + timedelta(seconds=900)),
        )
        before = parse_timestamp(self.runtime.leases.get(lease.lease_id).expires_at)
        self._heartbeat(lease.lease_id)
        after = parse_timestamp(self.runtime.leases.get(lease.lease_id).expires_at)
        self.assertGreater(after, before)
        self.assertGreaterEqual(after, utc_now() + timedelta(seconds=890))
        # A second heartbeat works too: the lease is still ACTIVE.
        self._heartbeat(lease.lease_id)
        self.assertEqual(self.runtime.leases.get(lease.lease_id).status.value, "ACTIVE")

    def test_a_lease_can_outlive_its_initial_ttl_through_heartbeats(self) -> None:
        lease = self._lease()
        issued = utc_now() - timedelta(seconds=3000)
        self._set(
            lease.lease_id,
            issued_at=timestamp_text(issued),
            expires_at=timestamp_text(utc_now() + timedelta(seconds=10)),
        )
        self._heartbeat(lease.lease_id)
        renewed = parse_timestamp(self.runtime.leases.get(lease.lease_id).expires_at)
        self.assertGreater(renewed, issued + timedelta(seconds=3600))

    def test_an_expired_lease_is_still_refused(self) -> None:
        lease = self._lease()
        self._set(lease.lease_id, expires_at=timestamp_text(utc_now() - timedelta(seconds=1)))
        with self.assertRaises(PolicyViolation):
            self._heartbeat(lease.lease_id)
        self.assertEqual(self.runtime.leases.get(lease.lease_id).status.value, "EXPIRED")
        with self.assertRaisesRegex(PolicyViolation, "LEASE_NOT_ACTIVE"):
            self._heartbeat(lease.lease_id)

    def test_a_released_lease_is_still_refused(self) -> None:
        lease = self._lease()
        self.runtime.leases.release(lease_id=lease.lease_id, actor=AGENT)
        with self.assertRaisesRegex(PolicyViolation, "LEASE_NOT_ACTIVE"):
            self._heartbeat(lease.lease_id)

    def test_renewal_is_bounded_by_the_declared_maximum_lifetime(self) -> None:
        lease = self._lease()
        issued = utc_now() - timedelta(seconds=DEFAULT_MAX_LEASE_LIFETIME_SECONDS - 60)
        self._set(
            lease.lease_id,
            issued_at=timestamp_text(issued),
            expires_at=timestamp_text(utc_now() + timedelta(seconds=30)),
        )
        self._heartbeat(lease.lease_id)
        renewed = parse_timestamp(self.runtime.leases.get(lease.lease_id).expires_at)
        cap = issued + timedelta(seconds=DEFAULT_MAX_LEASE_LIFETIME_SECONDS)
        self.assertLessEqual(renewed, cap + timedelta(seconds=1))
        self.assertLess(renewed, utc_now() + timedelta(seconds=900))

    def test_renewal_never_outlives_the_recorded_parent(self) -> None:
        parent_expires = utc_now() + timedelta(seconds=120)
        lease = self._lease(metadata={"program_parent_expires_at": timestamp_text(parent_expires)})
        self._set(lease.lease_id, expires_at=timestamp_text(utc_now() + timedelta(seconds=60)))
        self._heartbeat(lease.lease_id)
        renewed = parse_timestamp(self.runtime.leases.get(lease.lease_id).expires_at)
        self.assertLessEqual(renewed, parent_expires + timedelta(seconds=1))

    def test_renewal_never_shortens_a_lease(self) -> None:
        lease = self._lease()
        far = utc_now() + timedelta(seconds=3000)
        self._set(lease.lease_id, expires_at=timestamp_text(far))
        self._heartbeat(lease.lease_id)
        renewed = parse_timestamp(self.runtime.leases.get(lease.lease_id).expires_at)
        self.assertGreaterEqual(renewed, far - timedelta(seconds=1))

    def test_lifetime_default_admits_a_one_hour_root_lease_and_ceiling_is_enforced(self) -> None:
        self.assertGreater(DEFAULT_MAX_LEASE_LIFETIME_SECONDS, 3600)
        with self.assertRaises(ValueError):
            AutonomyRuntime(
                database_path=Path(self.tempdir.name) / "x.sqlite3",
                role_policy={},
                pipeline_policy={},
                resource_policy={},
                operation_aliases={},
                max_lease_lifetime_seconds=MAX_LEASE_LIFETIME_CEILING_SECONDS + 1,
            )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
