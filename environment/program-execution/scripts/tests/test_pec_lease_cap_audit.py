"""Auditor tests for lane P-LEASE.

Written by the campaign auditor; builders never edit this file.

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P-LEASE.md.
1. The effective worker timeout is min(dispatch timeout, remaining lease - margin),
   lower-only; TASK_BUDGET_MINUTES and the lease are never raised.
2. A lease under the margin fails closed before dispatch, naming the lease.
3. An expired or near-expired lease is reported as such; a PASS that says "blocked"
   is a FAIL naming the lease, never a ValueError reported as SAFE_BEFORE_DISPATCH.
5. No gate is weakened.

These pin each item in both directions at the boundaries the builder's tests reach only
indirectly: the cap the peer adapter actually applies, a later dispatch inside the same
front-door call, a non-PASS result that reports the lease, and the unchanged refusals.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

PE_ROOT = Path(__file__).resolve().parents[2]
# APPEND, never insert(0): see peer_execution.imports.pe_script.
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution.execution import PeerExecutionAdapter  # noqa: E402
from peer_execution.provider import (  # noqa: E402
    AUTONOMY_AUTHORITY_SCHEMA,
    CanonicalProviderResult,
)

NOW = datetime(2026, 12, 7, 4, 0, tzinfo=UTC)


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pe_worker = _load("p_lease_audit_pe_worker", PE_ROOT / "scripts/pe_worker.py")


@pytest.fixture(scope="module")
def run_campaign() -> Any:
    return _load("p_lease_audit_run_campaign", PE_ROOT / "scripts/run_campaign.py")


def _in(seconds: float, *, now: datetime = NOW) -> str:
    return (now + timedelta(seconds=seconds)).isoformat()


def _authority(expires_at: str | None) -> dict[str, Any]:
    return {"program_parent": {"task_id": "TASK-1", "expires_at": expires_at}}


MARGIN = pe_worker.LEASE_SAFETY_MARGIN_S


# --------------------------------------------------------- item 1: lower-only cap


@pytest.mark.parametrize("timeout", [60, 780, 1200, 1800, 7200])
@pytest.mark.parametrize("lease_minutes", [3, 5, 15, 60, 240])
def test_the_cap_never_exceeds_the_timeout_nor_the_lease_less_the_margin(
    timeout: int, lease_minutes: int
) -> None:
    capped = pe_worker.lease_capped_timeout_s(timeout, _in(lease_minutes * 60), now=NOW)
    assert 1 <= capped <= timeout
    assert capped <= lease_minutes * 60 - MARGIN


def test_the_margin_boundary_fails_closed_at_the_margin_and_admits_one_second_past() -> None:
    with pytest.raises(pe_worker.LeaseExhausted, match="lease"):
        pe_worker.lease_capped_timeout_s(1800, _in(MARGIN), now=NOW)
    assert pe_worker.lease_capped_timeout_s(1800, _in(MARGIN + 1), now=NOW) == 1


@pytest.mark.parametrize("expires_at", ["not-a-time", "2026-12-07T04:15:00", "0"])
def test_an_unreadable_or_zoneless_lease_expiry_fails_closed(expires_at: str) -> None:
    with pytest.raises(pe_worker.LeaseExhausted, match="LEASE_EXHAUSTED"):
        pe_worker.lease_capped_timeout_s(1800, expires_at, now=NOW)


def test_neither_the_task_budget_nor_any_ceiling_is_raised(run_campaign: Any) -> None:
    assert run_campaign.TASK_BUDGET_MINUTES == 15
    assert run_campaign._budgets().budget_ceilings() == {
        "dispatch_seconds": 7200,
        "task_budget_minutes": 240,
        "validation_timeout_seconds": 3600,
    }


def _read_budgets(workspace: Path) -> dict[str, Any]:
    return json.loads((workspace / "runtime" / "budgets.json").read_text(encoding="utf-8"))


def _adapter(
    root: Path, *, dispatch_seconds: int = 60, overrides: dict | None = None
) -> PeerExecutionAdapter:
    class _Provider:
        provider_id = "synthetic-a"

    return PeerExecutionAdapter(
        root / "runtime" / "peer-execution",
        descriptor={
            "adapter_id": "synthetic-a",
            "adapter_version": "1.0.0",
            "capabilities": {"actions": ["inspect"], "cancellation": "unsupported"},
            "receipts": {"terminal_core_receipt": "attempt"},
        },
        provider=_Provider(),
        execution_profile={
            "profile_ref": "worker-default",
            "permission_profile_ref": "read-only",
            "inference_budget": {"max_turns": 4},
            "timeout_budget": {"dispatch_seconds": dispatch_seconds, "poll_seconds": 1},
            "retry_policy": {"max_attempts": 1, "backoff_seconds": 0},
            "context_policy_ref": "contract-minimal-v1",
        },
        dispatch_overrides=overrides,
    )


def test_a_campaign_wide_long_cap_is_held_under_the_lease_where_the_adapter_reads_it(
    tmp_path: Path, run_campaign: Any
) -> None:
    """The cap reaches the window the peer adapter builds its request with."""
    module = run_campaign._budgets()
    campaign = {**run_campaign.budget_defaults(), "dispatch_seconds": 7200}
    module.write_resolved_budgets(
        tmp_path,
        {
            "schema": module.RESOLVED_BUDGETS_SCHEMA,
            "ceilings": module.budget_ceilings(),
            "campaign": campaign,
            "tasks": {},
        },
    )
    applied = run_campaign.cap_dispatch_to_lease(
        tmp_path, "TASK-1", _authority(_in(15 * 60)), now=NOW
    )
    assert applied == 15 * 60 - MARGIN
    assert _read_budgets(tmp_path)["campaign"] == campaign
    loader = _load("p_lease_audit_provider_loader", PE_ROOT / "scripts/provider_loader.py")
    overrides = loader._dispatch_overrides(tmp_path / "runtime" / "peer-execution")
    adapter = _adapter(tmp_path, dispatch_seconds=1800, overrides=overrides)
    assert adapter.timeout_budget_for("TASK-1")["dispatch_seconds"] == applied
    assert adapter.timeout_budget_for("TASK-2")["dispatch_seconds"] == 7200


def test_an_unreadable_lease_fails_closed_before_writing_any_cap(
    tmp_path: Path, run_campaign: Any
) -> None:
    with pytest.raises(run_campaign.CampaignError) as refused:
        run_campaign.cap_dispatch_to_lease(tmp_path, "TASK-1", _authority("soon"), now=NOW)
    assert refused.value.error_code == "LEASE_EXHAUSTED"
    assert not (tmp_path / "runtime" / "budgets.json").exists()


def test_a_later_dispatch_in_the_same_call_is_held_under_what_is_left_of_the_lease(
    tmp_path: Path,
) -> None:
    """Finding: the cap is computed once, before the front door's whole call.

    `front_door.execute` dispatches up to 1 + maximum_automatic_retries (2) times in one
    call, each window from `timeout_budget_for`. A second dispatch after a transient
    failure late in the first window gets the full first-dispatch cap again, so the worker
    outlives the lease it runs under. The window the adapter builds a request with must be
    held under what is left of the lease it is bound to at that dispatch.
    """
    adapter = _adapter(tmp_path, dispatch_seconds=1800)
    adapter.bind_autonomy_authority(
        {
            "schema": AUTONOMY_AUTHORITY_SCHEMA,
            "task_id": "TASK-1",
            "adapter_session_id": "session-1",
            "lease_id": "lease-1",
            "agent_id": "agent-1",
            "runtime_database": str(tmp_path / "runtime.db"),
            "owns_program_state": False,
            "program_parent": {
                "task_id": "TASK-1",
                "expires_at": _in(5 * 60, now=datetime.now(UTC)),
            },
        }
    )
    window = adapter.timeout_budget_for("TASK-1")["dispatch_seconds"]
    assert window <= 5 * 60 - MARGIN


# ----------------------------------------------- item 3: the lease is reported as such


def _apply(
    root: Path, payload: dict[str, Any], *, status: str = "PASS"
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    adapter = _adapter(root)
    contract = {
        "task_id": "TASK-1",
        "program_digest": "a" * 64,
        "contract_digest": "b" * 64,
        "base_sha": "c" * 40,
        "worktree": str(root),
    }
    result = CanonicalProviderResult(
        execution_id="exec-1", status=status, structured_payload=payload
    )
    record: dict[str, Any] = {
        "contract": contract,
        "admitting_probe": {"program_lock_digest": "d" * 64, "capabilities": []},
    }
    invocation = types.SimpleNamespace(
        status=status, state={}, evidence=(), adapter_error_code=None, result=result
    )
    request = types.SimpleNamespace(program_lock_digest="d" * 64)
    with (
        patch("peer_execution.execution.validate_provider_invocation", lambda *_a: None),
        patch.object(adapter.schemas, "validate_provider_result", lambda _value: []),
    ):
        outcome, evidence = adapter._apply_invocation(record, request, invocation)
    return outcome, evidence, record


EXPIRED = "PROGRAM_PARENT_EXPIRED: task 'TASK-1' lease expired at 2026-12-07T03:45:00+00:00"


def _payload(claimed: str, unknowns: list[str]) -> dict[str, Any]:
    return {
        "candidate_sha": None,
        "changed_files": [],
        "validation_results": [],
        "residual_unknowns": unknowns,
        "claimed_status": claimed,
    }


def test_a_pass_claiming_failed_under_an_expired_lease_is_a_lease_fail(
    tmp_path: Path,
) -> None:
    outcome, _evidence, record = _apply(tmp_path, _payload("failed", [EXPIRED]))
    assert outcome == "FAIL"
    assert record["error_codes"]["canonical"] == "LEASE_EXPIRED"


def test_a_failed_dispatch_whose_worker_reports_the_lease_names_the_lease(
    tmp_path: Path,
) -> None:
    """Finding: item 3 covers an expired lease, not only a PASS that says blocked.

    A worker whose task lease ended under it and that reports FAIL carries the same
    PROGRAM_PARENT_EXPIRED cause; the dispatch must name the lease, not a bare FAIL.
    """
    outcome, _evidence, record = _apply(tmp_path, _payload("blocked", [EXPIRED]), status="FAIL")
    assert outcome == "FAIL"
    assert (record.get("error_codes") or {}).get("canonical") == "LEASE_EXPIRED"


def test_a_completed_pass_is_still_a_pass(tmp_path: Path) -> None:
    """The other direction: a completed claim is unaffected, whatever text it carries."""
    outcome, evidence, record = _apply(
        tmp_path, _payload("completed", ["notes mention LEASE_EXPIRED handling"])
    )
    assert outcome == "PASS"
    assert "error_codes" not in record
    assert not [item for item in evidence if item["type"] == "provider_claim_not_completed"]


def test_an_invalid_claim_is_still_refused(tmp_path: Path) -> None:
    """Item 5: relaxing the PASS/blocked raise did not relax the claim vocabulary."""
    with pytest.raises(ValueError, match="claimed_status is invalid"):
        _apply(tmp_path, _payload("done", []))
