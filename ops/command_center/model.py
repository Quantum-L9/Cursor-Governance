"""Observation envelope for the founder command center (ADR-0062).

Every value the dashboard or the brief export shows is an ``Observation``. It
carries where the value came from, when it was observed, what it is about, how
much of the declared scope it covers and what limits it. The read model has no
authority: an observation describes a source; it never replaces it.

Truth rules encoded here, not in the views:

* a zero is ``available`` only with complete coverage (``Coverage.complete``);
  otherwise the value is ``partial`` or ``unavailable``;
* ``unavailable`` carries no value, so nothing can render it as a number;
* states are never upgraded by a view: only the producing derivation sets them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

AVAILABLE = "available"
UNAVAILABLE = "unavailable"
STALE = "stale"
PARTIAL = "partial"
CONFLICTING = "conflicting"
NOT_APPLICABLE = "not_applicable"
STATES = (AVAILABLE, UNAVAILABLE, STALE, PARTIAL, CONFLICTING, NOT_APPLICABLE)

POINT_IN_TIME = "point_in_time"
INTERVAL = "interval"
MEASURE_KINDS = (POINT_IN_TIME, INTERVAL)


@dataclass(frozen=True)
class Coverage:
    """How much of the declared scope an observation actually saw."""

    scope_declared: int
    scope_observed: int
    excluded: tuple[str, ...] = ()
    denied: tuple[str, ...] = ()
    incomplete: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return (
            self.scope_declared > 0
            and self.scope_observed == self.scope_declared
            and not self.denied
            and not self.incomplete
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "scope_declared": self.scope_declared,
            "scope_observed": self.scope_observed,
            "excluded": sorted(self.excluded),
            "denied": sorted(self.denied),
            "incomplete": sorted(self.incomplete),
            "complete": self.complete,
        }


@dataclass(frozen=True)
class Observation:
    metric_id: str
    label: str
    state: str
    measure_kind: str
    source_locator: str
    observed_at: str
    value: Any = None
    unit: str = ""
    reason: str = ""
    next_proof: str = ""
    subject: dict[str, Any] = field(default_factory=dict)
    coverage: Coverage | None = None
    limitations: tuple[str, ...] = ()
    detail: Any = None
    links: tuple[dict[str, str], ...] = ()
    conflicts: tuple[dict[str, Any], ...] = ()

    def __post_init__(self) -> None:
        if self.state not in STATES:
            raise ValueError(f"unknown observation state {self.state!r}")
        if self.measure_kind not in MEASURE_KINDS:
            raise ValueError(f"unknown measure kind {self.measure_kind!r}")
        if self.state in (UNAVAILABLE, NOT_APPLICABLE) and self.value is not None:
            raise ValueError(f"{self.metric_id}: {self.state} observation must not carry a value")
        if self.state in (UNAVAILABLE, PARTIAL, STALE, CONFLICTING) and not self.reason:
            raise ValueError(f"{self.metric_id}: {self.state} observation needs a reason")
        if self.state == AVAILABLE and self.coverage is not None and not self.coverage.complete:
            raise ValueError(f"{self.metric_id}: incomplete coverage cannot be 'available'")
        if self.state == CONFLICTING and len(self.conflicts) < 2:
            raise ValueError(f"{self.metric_id}: a conflict needs both observations")

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "metric_id": self.metric_id,
            "label": self.label,
            "state": self.state,
            "measure_kind": self.measure_kind,
            "value": self.value,
            "unit": self.unit,
            "source_locator": self.source_locator,
            "observed_at": self.observed_at,
            "subject": self.subject,
            "coverage": self.coverage.to_dict() if self.coverage else None,
            "limitations": list(self.limitations),
            "links": list(self.links),
        }
        if self.reason:
            out["reason"] = self.reason
        if self.next_proof:
            out["next_proof"] = self.next_proof
        if self.detail is not None:
            out["detail"] = self.detail
        if self.conflicts:
            out["conflicts"] = list(self.conflicts)
        return out


def counted(
    metric_id: str,
    label: str,
    value: int | float | None,
    *,
    coverage: Coverage,
    measure_kind: str,
    source_locator: str,
    observed_at: str,
    unit: str = "",
    reason_if_incomplete: str = "",
    additive: bool = True,
    **extra: Any,
) -> Observation:
    """Build a value whose state follows its coverage, never the other way round.

    ``additive`` says whether the value is a sum over the observed scope. Only a sum
    is a lower bound on the fleet value; a rate, median or percentile of a partial
    population is a sample statistic and bounds nothing.
    """
    if coverage.scope_observed == 0 or value is None:
        return Observation(
            metric_id,
            label,
            UNAVAILABLE,
            measure_kind,
            source_locator,
            observed_at,
            unit=unit,
            reason=reason_if_incomplete or "no in-scope source could be read",
            coverage=coverage,
            **extra,
        )
    if not coverage.complete:
        return Observation(
            metric_id,
            label,
            PARTIAL,
            measure_kind,
            source_locator,
            observed_at,
            value=value,
            unit=unit,
            reason=reason_if_incomplete
            or (
                f"observed {coverage.scope_observed} of {coverage.scope_declared} in scope; "
                + (
                    "value is a lower bound, not a fleet total"
                    if additive
                    else "a statistic of the observed population only; not a bound on the "
                    "fleet value"
                )
            ),
            coverage=coverage,
            **extra,
        )
    return Observation(
        metric_id,
        label,
        AVAILABLE,
        measure_kind,
        source_locator,
        observed_at,
        value=value,
        unit=unit,
        coverage=coverage,
        **extra,
    )


def unavailable(
    metric_id: str,
    label: str,
    *,
    reason: str,
    next_proof: str,
    source_locator: str,
    observed_at: str,
    measure_kind: str = POINT_IN_TIME,
    **extra: Any,
) -> Observation:
    return Observation(
        metric_id,
        label,
        UNAVAILABLE,
        measure_kind,
        source_locator,
        observed_at,
        reason=reason,
        next_proof=next_proof,
        **extra,
    )
