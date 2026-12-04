from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

_TERMINAL = {"PASS", "FAIL", "BLOCKED", "CANCELLED", "UNSUPPORTED"}

#: Adapter error code for a worker killed by its execution profile's
#: `dispatch_seconds` cap. Distinct from MALFORMED_HOST_OUTPUT and
#: HOST_EXECUTION_FAILED: a kill truncates output, it does not malform it.
DISPATCH_TIMEOUT = "DISPATCH_TIMEOUT"


def dispatch_timeout_evidence(dispatch_seconds: int, elapsed_seconds: float) -> dict[str, Any]:
    """The one shape a dispatch-cap kill is reported in, naming cap and elapsed time."""
    elapsed = round(float(elapsed_seconds), 3)
    return {
        "type": "dispatch_timeout",
        "code": DISPATCH_TIMEOUT,
        "dispatch_seconds": int(dispatch_seconds),
        "elapsed_seconds": elapsed,
        "message": (
            f"{DISPATCH_TIMEOUT}: worker killed by its dispatch cap of "
            f"{int(dispatch_seconds)}s after {elapsed}s"
        ),
    }


@dataclass(frozen=True)
class ProviderRunOutcome:
    status: str
    status_receipts: tuple[dict[str, Any], ...]
    cancel_receipt: dict[str, Any] | None = None
    timed_out: bool = False
    termination: str | None = None
    #: `dispatch_timeout_evidence(...)` when `timed_out`; names cap and elapsed.
    timeout: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "status_receipts": [dict(item) for item in self.status_receipts],
            "cancel_receipt": (
                dict(self.cancel_receipt) if self.cancel_receipt is not None else None
            ),
            "timed_out": self.timed_out,
            "termination": self.termination,
            "timeout": dict(self.timeout) if self.timeout is not None else None,
        }


def _await_cancellation_ack(
    adapter: Any,
    dispatch_id: str,
    receipts: list[dict[str, Any]],
    poll_seconds: int,
    cancellation_seconds: int,
) -> str:
    """Poll until the host acknowledges termination or the ack budget expires.

    A cancel request that was merely accepted is not termination: only an
    observed terminal status confirms the dispatch is no longer live. An
    expired budget yields `unconfirmed`, which callers must treat as
    retry-blocking.
    """
    deadline = time.monotonic() + cancellation_seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return "unconfirmed"
        time.sleep(min(poll_seconds, remaining))
        receipt = adapter.status(dispatch_id)
        receipts.append(receipt.to_dict())
        if str(receipt.status) in _TERMINAL:
            return "confirmed"


def _synchronous_dispatch_timeout(adapter: Any, dispatch_id: str) -> dict[str, Any] | None:
    """Timeout evidence when a synchronous dispatch was already killed by its cap.

    A synchronous provider (claude-code) runs the worker inside `dispatch`, so
    the dispatch-cap kill happens before this poller starts: the dispatch comes
    back already terminal and the poll loop below never runs. The provider
    records `DISPATCH_TIMEOUT` on the dispatch record; read it from there
    (a read, never a new lifecycle receipt) so the kill is reported as a
    timeout and not as `provider_status_fail`.
    """
    runtime = getattr(adapter, "runtime", None)
    load = getattr(runtime, "load", None)
    if not callable(load):
        return None
    record = load(dispatch_id)
    codes = record.get("error_codes") if isinstance(record, dict) else None
    if not isinstance(codes, dict) or codes.get("adapter") != DISPATCH_TIMEOUT:
        return None
    for item in record.get("evidence") or []:
        if isinstance(item, dict) and isinstance(item.get("dispatch_timeout"), dict):
            return dict(item["dispatch_timeout"])
    # No provider evidence: name the cap the dispatched request carried (a
    # campaign-declared dispatch_seconds), not the profile default.
    cap = int(_dispatched_timeout_budget(adapter, dispatch_id).get("dispatch_seconds") or 0)
    return {
        "type": "dispatch_timeout",
        "code": DISPATCH_TIMEOUT,
        "dispatch_seconds": cap,
        "elapsed_seconds": None,
        "message": f"{DISPATCH_TIMEOUT}: worker killed by its dispatch cap of {cap}s",
    }


def _dispatched_timeout_budget(adapter: Any, dispatch_id: str) -> dict[str, Any]:
    profile_budget = dict(adapter.execution_profile.get("timeout_budget") or {})
    runtime = getattr(adapter, "runtime", None)
    load = getattr(runtime, "load", None)
    if not callable(load):
        return profile_budget
    record = load(dispatch_id)
    request = record.get("canonical_execution_request") if isinstance(record, dict) else None
    budget = request.get("timeout_budget") if isinstance(request, dict) else None
    return {**profile_budget, **budget} if isinstance(budget, dict) else profile_budget


def run_to_terminal(
    adapter: Any,
    dispatch_id: str,
    initial_status: str,
) -> ProviderRunOutcome:
    """Apply the canonical timeout/poll policy to one already-dispatched attempt.

    The cap is the dispatched request's own `timeout_budget` (which carries a
    campaign-declared `dispatch_seconds`), falling back to the profile's.
    """

    timeout_budget = _dispatched_timeout_budget(adapter, dispatch_id)
    dispatch_seconds = int(timeout_budget.get("dispatch_seconds") or 1800)
    poll_seconds = int(timeout_budget.get("poll_seconds") or 30)
    if dispatch_seconds <= 0 or poll_seconds <= 0:
        raise ValueError("execution profile timeout values must be positive")
    cancellation_seconds = int(timeout_budget.get("cancellation_seconds") or 60)
    if cancellation_seconds <= 0:
        raise ValueError("execution profile cancellation budget must be positive")

    receipts: list[dict[str, Any]] = []
    status = str(initial_status)
    if status == "FAIL":
        timeout = _synchronous_dispatch_timeout(adapter, dispatch_id)
        if timeout is not None:
            # The provider owned the process group and killed it in dispatch.
            return ProviderRunOutcome(
                status="FAIL",
                status_receipts=(),
                timed_out=True,
                termination="confirmed",
                timeout=timeout,
            )
    started = time.monotonic()
    deadline = started + dispatch_seconds
    while status not in _TERMINAL:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            cancel = adapter.cancel(dispatch_id)
            cancel_value = cancel.to_dict()
            cancel_status = str(cancel.status)
            if cancel_status == "CANCELLED":
                # The provider owns the process and terminated it synchronously.
                termination = "confirmed"
            elif cancel_status == "UNSUPPORTED":
                # No termination primitive exists; never pretend one ran.
                termination = "unsupported"
            else:
                # Request accepted but not acknowledged: only an observed
                # terminal status from the host confirms termination.
                termination = _await_cancellation_ack(
                    adapter, dispatch_id, receipts, poll_seconds, cancellation_seconds
                )
            return ProviderRunOutcome(
                status="FAIL",
                status_receipts=tuple(receipts),
                cancel_receipt=cancel_value,
                timed_out=True,
                termination=termination,
                timeout=dispatch_timeout_evidence(dispatch_seconds, time.monotonic() - started),
            )
        time.sleep(min(poll_seconds, remaining))
        receipt = adapter.status(dispatch_id)
        value = receipt.to_dict()
        receipts.append(value)
        status = str(receipt.status)

    return ProviderRunOutcome(
        status=status,
        status_receipts=tuple(receipts),
    )
