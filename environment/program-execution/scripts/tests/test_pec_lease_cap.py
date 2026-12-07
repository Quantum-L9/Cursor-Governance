"""The PEC worker never outlives its task lease (lane P-LEASE).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P-LEASE.md.

* The worker's window is min(dispatch timeout, remaining lease - margin), lower-only:
  a 1800 s cap against a 15-minute lease is held under the lease, a shorter
  configured timeout is kept, and the lease itself is never changed.
* A lease with no more than the margin left fails the task closed before dispatch,
  with a reason naming the lease.
* A PASS whose worker claims "blocked" because the lease expired surfaces as a FAIL
  with LEASE_EXPIRED; it is no longer a ValueError the front door reports as
  SAFE_BEFORE_DISPATCH. An ordinary PASS is unaffected.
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

from peer_execution.errors import AdapterFailure, CanonicalErrorCode  # noqa: E402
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


pe_worker = _load("p_lease_pe_worker", PE_ROOT / "scripts/pe_worker.py")


@pytest.fixture(scope="module")
def run_campaign() -> Any:
    return _load("p_lease_run_campaign", PE_ROOT / "scripts/run_campaign.py")


def _in(minutes: float) -> str:
    return (NOW + timedelta(minutes=minutes)).isoformat()


def _authority(expires_at: str | None) -> dict[str, Any]:
    return {"program_parent": {"task_id": "TASK-1", "expires_at": expires_at}}


# --------------------------------------------------------------- the worker cap


def test_a_1800s_cap_is_held_under_a_15_minute_lease() -> None:
    capped = pe_worker.lease_capped_timeout_s(1800, _in(15), now=NOW)
    assert capped == 15 * 60 - pe_worker.LEASE_SAFETY_MARGIN_S
    assert capped < 15 * 60


def test_a_configured_timeout_below_the_lease_is_kept() -> None:
    assert pe_worker.lease_capped_timeout_s(300, _in(15), now=NOW) == 300


def test_no_known_lease_leaves_the_timeout_unchanged() -> None:
    assert pe_worker.lease_capped_timeout_s(1800, None, now=NOW) == 1800


@pytest.mark.parametrize("minutes", [-1, 0, 1, 2], ids=["expired", "now", "1min", "margin"])
def test_a_lease_at_or_under_the_margin_fails_closed_naming_the_lease(minutes: int) -> None:
    with pytest.raises(pe_worker.LeaseExhausted) as refused:
        pe_worker.lease_capped_timeout_s(1800, _in(minutes), now=NOW)
    assert "LEASE_EXHAUSTED" in str(refused.value) and "lease" in str(refused.value)


def test_the_worker_env_cap_is_held_under_the_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The container's L9_PE_WORKER_TIMEOUT_S=1800 cannot carry a worker past the lease."""
    monkeypatch.setenv(pe_worker.WORKER_TIMEOUT_ENV, "1800")
    lease = (datetime.now(UTC) + timedelta(minutes=15)).isoformat()
    timeout = pe_worker.worker_timeout_s(tmp_path, "TASK-1", lease_expires_at=lease)
    assert timeout <= 15 * 60 - pe_worker.LEASE_SAFETY_MARGIN_S


def test_the_lease_is_read_from_the_task_grant_receipt(tmp_path: Path) -> None:
    grants = tmp_path / "runtime" / "autonomy-grants"
    grants.mkdir(parents=True)
    (grants / "TASK-1.attempt-1.grant.json").write_text(
        json.dumps({"task_id": "TASK-1", "program_parent": {"expires_at": _in(15)}}),
        encoding="utf-8",
    )
    assert pe_worker.task_lease_expires_at(tmp_path, "TASK-1") == _in(15)
    assert pe_worker.task_lease_expires_at(tmp_path, "TASK-2") is None


# --------------------------------------------- the peer dispatch cap (run_campaign)


def _budgets(workspace: Path) -> dict[str, Any]:
    return json.loads((workspace / "runtime" / "budgets.json").read_text(encoding="utf-8"))


def test_an_undeclared_task_is_capped_under_a_15_minute_lease(
    tmp_path: Path, run_campaign: Any
) -> None:
    applied = run_campaign.cap_dispatch_to_lease(tmp_path, "TASK-1", _authority(_in(15)), now=NOW)
    assert applied == 15 * 60 - pe_worker.LEASE_SAFETY_MARGIN_S
    task = _budgets(tmp_path)["tasks"]["TASK-1"]
    assert task["dispatch_seconds"] == applied
    # Lower-only: the lease the task was claimed with is not touched.
    assert task["task_budget_minutes"] == run_campaign.TASK_BUDGET_MINUTES


def test_a_declared_short_dispatch_cap_is_kept(tmp_path: Path, run_campaign: Any) -> None:
    module = run_campaign._budgets()
    module.write_resolved_budgets(
        tmp_path,
        {
            "schema": module.RESOLVED_BUDGETS_SCHEMA,
            "ceilings": module.budget_ceilings(),
            "campaign": run_campaign.budget_defaults(),
            "tasks": {"TASK-1": {**run_campaign.budget_defaults(), "dispatch_seconds": 300}},
        },
    )
    before = _budgets(tmp_path)
    applied = run_campaign.cap_dispatch_to_lease(tmp_path, "TASK-1", _authority(_in(15)), now=NOW)
    assert applied == 300
    assert _budgets(tmp_path) == before


def test_a_long_lease_writes_nothing_for_an_undeclared_task(
    tmp_path: Path, run_campaign: Any
) -> None:
    assert (
        run_campaign.cap_dispatch_to_lease(tmp_path, "TASK-1", _authority(_in(240)), now=NOW)
        is None
    )
    assert not (tmp_path / "runtime" / "budgets.json").exists()


def test_an_exhausted_lease_fails_closed_before_dispatch(tmp_path: Path, run_campaign: Any) -> None:
    with pytest.raises(run_campaign.CampaignError) as refused:
        run_campaign.cap_dispatch_to_lease(tmp_path, "TASK-1", _authority(_in(1)), now=NOW)
    assert refused.value.error_code == "LEASE_EXHAUSTED"
    assert "lease" in str(refused.value)


def test_no_authority_means_no_cap(tmp_path: Path, run_campaign: Any) -> None:
    assert run_campaign.cap_dispatch_to_lease(tmp_path, "TASK-1", None, now=NOW) is None


# ------------------------------------------------ a blocked PASS is a lease FAIL


def _attempt_adapter(root: Path) -> PeerExecutionAdapter:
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
            "profile_ref": "worker-read-only",
            "permission_profile_ref": "read-only",
            "inference_budget": {"max_turns": 4},
            "timeout_budget": {"dispatch_seconds": 60, "poll_seconds": 1},
            "retry_policy": {"max_attempts": 1, "backoff_seconds": 0},
            "context_policy_ref": "contract-minimal-v1",
        },
    )


def _apply(root: Path, payload: dict[str, Any]) -> tuple[str, list[dict[str, Any]], dict]:
    adapter = _attempt_adapter(root)
    contract = {
        "task_id": "TASK-1",
        "program_digest": "a" * 64,
        "contract_digest": "b" * 64,
        "base_sha": "c" * 40,
        "worktree": str(root),
    }
    result = CanonicalProviderResult(
        execution_id="exec-1", status="PASS", structured_payload=payload
    )
    record: dict[str, Any] = {
        "contract": contract,
        "admitting_probe": {"program_lock_digest": "d" * 64, "capabilities": []},
    }
    invocation = types.SimpleNamespace(
        status="PASS", state={}, evidence=(), adapter_error_code=None, result=result
    )
    request = types.SimpleNamespace(program_lock_digest="d" * 64)
    with (
        patch("peer_execution.execution.validate_provider_invocation", lambda *_a: None),
        patch.object(adapter.schemas, "validate_provider_result", lambda _value: []),
    ):
        status, evidence = adapter._apply_invocation(record, request, invocation)
    return status, evidence, record


BLOCKED_BY_LEASE = {
    "candidate_sha": None,
    "changed_files": [],
    "validation_results": [],
    "residual_unknowns": [
        "PROGRAM_PARENT_EXPIRED: task 'TASK-1' lease expired at 2026-12-07T03:45:00+00:00"
    ],
    "claimed_status": "blocked",
}


def test_a_pass_blocked_by_an_expired_lease_is_a_lease_fail(tmp_path: Path) -> None:
    status, evidence, record = _apply(tmp_path, BLOCKED_BY_LEASE)
    assert status == "FAIL"
    assert record["error_codes"] == {"adapter": "LEASE_EXPIRED", "canonical": "LEASE_EXPIRED"}
    assert record["result"]["claimed_status"] == "blocked"
    cause = next(item for item in evidence if item["type"] == "provider_claim_not_completed")
    assert "PROGRAM_PARENT_EXPIRED" in cause["cause"] and "lease" in cause["cause"]


def test_a_pass_blocked_for_another_reason_is_a_fail_without_a_lease_code(
    tmp_path: Path,
) -> None:
    payload = {**BLOCKED_BY_LEASE, "residual_unknowns": ["the fixture repository is missing"]}
    status, evidence, record = _apply(tmp_path, payload)
    assert status == "FAIL"
    assert "error_codes" not in record
    cause = next(item for item in evidence if item["type"] == "provider_claim_not_completed")
    assert cause["cause"] == "the worker claimed blocked"


def test_a_failed_dispatch_keeps_the_code_its_provider_reported(tmp_path: Path) -> None:
    """A FAIL already carrying the provider's own code is not relabelled."""
    adapter = _attempt_adapter(tmp_path)
    contract = {
        "task_id": "TASK-1",
        "program_digest": "a" * 64,
        "contract_digest": "b" * 64,
        "base_sha": "c" * 40,
        "worktree": str(tmp_path),
    }
    result = CanonicalProviderResult(
        execution_id="exec-1", status="FAIL", structured_payload=BLOCKED_BY_LEASE
    )
    record: dict[str, Any] = {
        "contract": contract,
        "admitting_probe": {"program_lock_digest": "d" * 64, "capabilities": []},
    }
    invocation = types.SimpleNamespace(
        status="FAIL",
        state={},
        evidence=(),
        adapter_error_code="DISPATCH_TIMEOUT",
        result=result,
    )
    request = types.SimpleNamespace(program_lock_digest="d" * 64)
    with (
        patch("peer_execution.execution.validate_provider_invocation", lambda *_a: None),
        patch.object(adapter.schemas, "validate_provider_result", lambda _value: []),
    ):
        status, evidence = adapter._apply_invocation(record, request, invocation)
    assert status == "FAIL"
    assert record["error_codes"]["adapter"] == "DISPATCH_TIMEOUT"
    assert [item for item in evidence if item["type"] == "provider_lease_expired"]


# ------------------------------------- every dispatch, retries included (F-LEASE-1)


def _bound(root: Path, *, lease_seconds: float, task_id: str = "TASK-1") -> PeerExecutionAdapter:
    adapter = _attempt_adapter(root)
    adapter.execution_profile["timeout_budget"]["dispatch_seconds"] = 1800
    adapter.bind_autonomy_authority(
        {
            "schema": AUTONOMY_AUTHORITY_SCHEMA,
            "task_id": task_id,
            "adapter_session_id": "session-1",
            "lease_id": "lease-1",
            "agent_id": "agent-1",
            "runtime_database": str(root / "runtime.db"),
            "owns_program_state": False,
            "program_parent": {
                "task_id": task_id,
                "expires_at": (datetime.now(UTC) + timedelta(seconds=lease_seconds)).isoformat(),
            },
        }
    )
    return adapter


def test_each_dispatch_window_is_what_is_left_of_the_lease(tmp_path: Path) -> None:
    adapter = _bound(tmp_path, lease_seconds=15 * 60)
    window = adapter.timeout_budget_for("TASK-1")["dispatch_seconds"]
    assert window <= 15 * 60 - pe_worker.LEASE_SAFETY_MARGIN_S
    assert window > 15 * 60 - pe_worker.LEASE_SAFETY_MARGIN_S - 30


def test_a_dispatch_under_the_margin_is_refused_with_lease_exhausted(tmp_path: Path) -> None:
    adapter = _bound(tmp_path, lease_seconds=60)
    with pytest.raises(AdapterFailure) as refused:
        adapter.timeout_budget_for("TASK-1")
    assert refused.value.code is CanonicalErrorCode.LEASE_EXPIRED
    assert refused.value.adapter_code == "LEASE_EXHAUSTED"
    assert "lease" in str(refused.value)


def test_another_tasks_lease_does_not_cap_this_task(tmp_path: Path) -> None:
    adapter = _bound(tmp_path, lease_seconds=60, task_id="TASK-2")
    assert adapter.timeout_budget_for("TASK-1")["dispatch_seconds"] == 1800


def test_an_ordinary_pass_is_unaffected(tmp_path: Path) -> None:
    payload = {**BLOCKED_BY_LEASE, "residual_unknowns": [], "claimed_status": "completed"}
    status, evidence, record = _apply(tmp_path, payload)
    assert status == "PASS"
    assert "error_codes" not in record
    assert not [item for item in evidence if item["type"] == "provider_claim_not_completed"]
