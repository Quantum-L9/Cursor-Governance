"""Agents, Strategy, Infrastructure and Semantics views (WP4): sourced or unavailable.

Each panel shows a verified source or an explicit ``unavailable`` with the reason
and the proof that would make it available. Configured agent bindings are never
shown as running sessions; a candidate Foundation release is never shown as
admitted; a schema is never shown as runtime health.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections import Counter
from typing import Any

from ops.command_center import model
from ops.command_center.model import Observation


def _missing(
    metric: str, label: str, reason: str, proof: str, locator: str, at: str
) -> Observation:
    return model.unavailable(
        metric, label, reason=reason, next_proof=proof, source_locator=locator, observed_at=at
    )


def agents(local: dict[str, Any], observed_at: str) -> list[dict[str, Any]]:
    source = local.get("agents") or {}
    out: list[Observation] = []
    if source.get("state") == "available":
        items = source.get("items") or []
        out.append(
            Observation(
                "agents.configured",
                "Configured agent bindings (not running sessions)",
                model.AVAILABLE,
                model.POINT_IN_TIME,
                value=len(items),
                detail={
                    "bindings": items,
                    "by_binding_status": dict(Counter(str(i.get("binding_status")) for i in items)),
                },
                limitations=tuple(source.get("limitations") or ()),
                observed_at=observed_at,
                source_locator=str(source.get("source_locator")),
            )
        )
    else:
        out.append(
            _missing(
                "agents.configured",
                "Configured agent bindings",
                str(source.get("reason")),
                "restore environment/agents/agent_registry.yaml",
                str(source.get("source_locator")),
                observed_at,
            )
        )
    out.append(
        _missing(
            "agents.active_sessions",
            "Active agent sessions",
            "no runtime session registry is readable; a configured role is not an active agent",
            "a runtime session record (autonomy/runtime receipt chain or hosted session list) "
            "readable by the collector",
            "autonomy/runtime/receipts.py (RuntimeStore, machine-local)",
            observed_at,
        )
    )
    handoffs = local.get("handoffs") or {}
    if handoffs.get("state") == "available":
        out.append(
            Observation(
                "agents.handoffs",
                "Latest session handoffs (this workspace)",
                model.AVAILABLE,
                model.POINT_IN_TIME,
                value=len(handoffs.get("items") or []),
                detail=handoffs.get("items"),
                limitations=tuple(handoffs.get("limitations") or ()),
                observed_at=observed_at,
                source_locator=str(handoffs.get("source_locator")),
            )
        )
    else:
        out.append(
            _missing(
                "agents.handoffs",
                "Session handoffs",
                str(handoffs.get("reason")),
                str(handoffs.get("next_proof")),
                str(handoffs.get("source_locator")),
                observed_at,
            )
        )
    return [o.to_dict() for o in out]


def strategy(local: dict[str, Any], observed_at: str) -> list[dict[str, Any]]:
    out = [
        _missing(
            "strategy.plan_graph",
            "Strategic plan graph (Planner persistence)",
            "only the plan-graph schema projection exists; no persisted plan-graph instance",
            "a Planner plan-graph instance (docs/campaigns/founder-promotion/06)",
            "generated/governance/strategic_planning_context/projections/"
            "strategic_plan_graph_schema.projection.json",
            observed_at,
        ),
        _missing(
            "strategy.capability_realization",
            "Capability realization (planned -> operational)",
            "no source records planned/implemented/qualified/deployed/operational per capability; "
            "no progress percentage is inferred",
            "Plan Keeper realization records (docs/campaigns/founder-promotion/07)",
            "docs/campaigns/founder-promotion/07-plan-keeper-and-governed-mutation-path.md",
            observed_at,
        ),
    ]
    campaigns = local.get("campaigns") or {}
    if campaigns.get("state") == "available":
        items = campaigns.get("items") or []
        out.append(
            Observation(
                "strategy.campaign_lifecycle",
                "Campaign lifecycle (ledger, verbatim)",
                model.AVAILABLE,
                model.POINT_IN_TIME,
                value=len(items),
                detail={
                    "by_lifecycle": dict(
                        sorted(Counter(str(i.get("lifecycle")) for i in items).items())
                    ),
                    "campaigns": items,
                },
                limitations=tuple(campaigns.get("limitations") or ()),
                observed_at=observed_at,
                source_locator=str(campaigns.get("source_locator")),
            )
        )
    return [o.to_dict() for o in out]


def _probe_health(url: str, timeout: float = 5.0) -> tuple[int, Any]:
    request = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - operator-set URL
            return response.status, json.loads(response.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return 0, str(exc)


def _sourced(
    metric: str,
    label: str,
    source: dict[str, Any],
    observed_at: str,
    *,
    value: Any,
    unit: str = "",
    detail: dict[str, Any] | None = None,
    fallback: tuple[str, str, str] = ("source not collected", "", ""),
) -> Observation:
    """One observation from a producer reader: unavailable stays unavailable, with its reason."""
    if source.get("state") not in ("available", "partial"):
        return _missing(
            metric,
            label,
            str(source.get("reason") or fallback[0]),
            str(source.get("next_proof") or fallback[1]),
            str(source.get("source_locator") or fallback[2]),
            observed_at,
        )
    return Observation(
        metric,
        label,
        model.PARTIAL if source.get("state") == "partial" else model.AVAILABLE,
        model.POINT_IN_TIME,
        value=value,
        unit=unit,
        reason=str(source.get("reason", "")),
        detail=detail or {},
        limitations=tuple(source.get("limitations") or ()),
        links=tuple(
            {"label": str(i.get("artifact") or i.get("repository")), "url": i["link"]}
            for i in (source.get("items") or [])[:10]
            if i.get("link")
        ),
        observed_at=str(source.get("observed_at") or observed_at),
        source_locator=str(source.get("source_locator")),
    )


def ci_producers(local: dict[str, Any], observed_at: str) -> list[dict[str, Any]]:
    """CI Core and CI Debt Intelligence evidence, copied from their own outputs."""
    receipts = local.get("analyze_receipts") or {}
    rows = receipts.get("items") or []
    read = [r for r in rows if r.get("receipt") == "read"]
    bindings = local.get("core_bindings") or {}
    intelligence = local.get("debt_intelligence") or {}
    out = [
        _sourced(
            "ci.analyze_receipts",
            "Core Analyze receipts not passing (newest per repository, verbatim)",
            receipts,
            observed_at,
            value=sum(1 for r in read if r.get("result") != "pass"),
            unit=f"of {len(read)} receipts read",
            detail={
                "by_result": dict(sorted(Counter(str(r.get("result")) for r in read).items())),
                "by_mode": dict(sorted(Counter(str(r.get("mode")) for r in read).items())),
                "by_failure_kind": dict(
                    sorted(Counter(str(r.get("failure_kind")) for r in read).items())
                ),
                "not_read": [r for r in rows if r.get("receipt") != "read"][:20],
                "not_passing": [r for r in read if r.get("result") != "pass"][:20],
                "repositories_without_receipt": receipts.get("repositories_without_receipt"),
            },
            fallback=(
                "Analyze receipts were not collected",
                "actions read access for the collector",
                "GitHub Actions artifacts l9-core-analyze-receipt-*",
            ),
        ),
        _sourced(
            "ci.core_bindings",
            "Declared producer bindings (.l9/bindings.yaml, verbatim)",
            bindings,
            observed_at,
            value=len(bindings.get("items") or []),
            unit="declared bindings",
            detail={
                "bindings": (bindings.get("items") or [])[:60],
                "no_declaration_read": bindings.get("no_declaration_read"),
            },
            fallback=(
                "bindings declarations were not collected",
                "contents read access for the collector",
                "repository .l9/bindings.yaml",
            ),
        ),
        _sourced(
            "ci.debt_intelligence",
            "CI Debt Intelligence published defense-pack channels",
            intelligence,
            observed_at,
            value=len(intelligence.get("items") or []),
            unit="channels with an active pack",
            detail={"channels": intelligence.get("items") or []},
            fallback=(
                "CI Debt Intelligence output was not collected",
                "a published l9-intelligence storage root",
                "Quantum-L9/l9-ci-debt-intelligence",
            ),
        ),
    ]
    return [o.to_dict() for o in out]


def infrastructure(
    observed_at: str, probe: Any = _probe_health, local: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    out: list[Observation] = []
    local = local or {}
    state = local.get("state") or {}
    deployments = local.get("deployments") or {}
    deployed = deployments.get("items") or []
    base = os.environ.get("L9_MEMORY_HEALTH_URL", "").rstrip("/")
    if base:
        for path in ("/healthz", "/readyz"):
            status, body = probe(base + path)
            metric = f"infra.memory{path.replace('/', '.')}"
            if status == 200 and isinstance(body, dict):
                reported = str(body.get("status", "unknown"))
                out.append(
                    Observation(
                        metric,
                        f"Memory {path} (public probe body, verbatim)",
                        model.AVAILABLE,
                        model.POINT_IN_TIME,
                        value=reported,
                        detail={
                            k: body.get(k)
                            for k in (
                                "status",
                                "package_version",
                                "schema_version",
                                "degraded_reasons",
                                "checked_at",
                            )
                            if k in body
                        },
                        limitations=("runtime health, not release or admission proof",),
                        observed_at=observed_at,
                        source_locator=base + path,
                    )
                )
            else:
                out.append(
                    _missing(
                        metric,
                        f"Memory {path}",
                        f"probe failed (HTTP {status}): {body if isinstance(body, str) else ''}"[
                            :300
                        ],
                        "a reachable Memory endpoint from the collector host",
                        base + path,
                        observed_at,
                    )
                )
    else:
        out.append(
            _missing(
                "infra.memory",
                "Memory runtime health",
                "no Memory health URL configured for the collector",
                "set L9_MEMORY_HEALTH_URL to the Memory service base URL (/healthz, /readyz)",
                "l9-graphiti-memory server.py /healthz /readyz",
                observed_at,
            )
        )
    out += [
        _sourced(
            "infra.state",
            "State campaign aggregates read through Gate",
            state,
            observed_at,
            value=sum(1 for i in state.get("items") or [] if i.get("present")),
            unit=f"present of {len(state.get('items') or [])} read",
            detail={
                "aggregates": state.get("items") or [],
                "not_read": state.get("not_read") or [],
            },
            fallback=(
                "State reads route only through Gate, which is not live for this collector",
                "a Gate-routed read action with a live Gate (l9-state README)",
                "Quantum-L9/l9-state",
            ),
        ),
        _sourced(
            "infra.deployments",
            "Deployment receipts (l9-deploy, verbatim)",
            deployments,
            observed_at,
            value=len(deployed),
            unit="receipts read",
            detail={
                "latest_by_project": {
                    f"{i.get('project_id')}/{i.get('environment')}": {
                        k: i.get(k)
                        for k in ("status", "completed_at", "source_commit_sha", "image_ref")
                    }
                    for i in deployed
                },
                "by_status": dict(sorted(Counter(str(i.get("status")) for i in deployed).items())),
            },
            fallback=(
                "l9-deploy writes receipts at runtime on its host; none are readable here",
                "a readable l9-deploy receipt ledger (receipt ledger-verify)",
                "Quantum-L9/l9-deploy schemas/v1/deployment-receipt.schema.json",
            ),
        ),
        _missing(
            "infra.observability",
            "Telemetry backend",
            "Observability Core defines contracts only; there is no telemetry backend to read",
            "an operating telemetry store bound to Observability Core contracts",
            "Quantum-L9/l9-observability-core README",
            observed_at,
        ),
    ]
    return [o.to_dict() for o in out]


def semantics(local: dict[str, Any], observed_at: str) -> list[dict[str, Any]]:
    out: list[Observation] = []
    foundation = local.get("foundation") or {}
    if foundation.get("state") == "available":
        items = foundation.get("items") or []
        admitted = [i for i in items if i["classification"] == "admitted"]
        candidates = [i for i in items if i["classification"] == "candidate"]
        out.append(
            Observation(
                "semantics.foundation",
                "Foundation releases: admitted vs candidate",
                model.AVAILABLE,
                model.POINT_IN_TIME,
                value=admitted[-1]["version"] if admitted else None,
                unit="latest record classified admitted",
                detail={
                    "latest_candidates": [i["version"] for i in candidates[-5:]],
                    "records": items[-10:],
                },
                limitations=tuple(foundation.get("limitations") or ()),
                links=tuple({"label": i["version"], "url": i["link"]} for i in items[-5:]),
                observed_at=observed_at,
                source_locator=str(foundation.get("source_locator")),
            )
            if admitted
            else _missing(
                "semantics.foundation",
                "Foundation releases",
                "no release record classified as admitted",
                "an admitted Semantic Foundation release record",
                str(foundation.get("source_locator")),
                observed_at,
            )
        )
    else:
        out.append(
            _missing(
                "semantics.foundation",
                "Foundation releases",
                str(foundation.get("reason")),
                str(foundation.get("next_proof")),
                str(foundation.get("source_locator")),
                observed_at,
            )
        )
    conformance = local.get("conformance") or {}
    if conformance.get("state") in ("available", "partial"):
        items = conformance.get("items") or []
        out.append(
            Observation(
                "semantics.consumer_qualification",
                "Consumer qualification (conformance receipts, verbatim)",
                model.PARTIAL if conformance.get("state") == "partial" else model.AVAILABLE,
                model.POINT_IN_TIME,
                value=len(items),
                reason=str(conformance.get("reason", "")),
                detail={
                    "by_verdict_and_grade": dict(
                        Counter(
                            f"{i.get('overall_verdict')}/{i.get('evidence_grade')}" for i in items
                        )
                    ),
                    "by_verification": dict(
                        Counter(str(i.get("verification", "not verified"))[:60] for i in items)
                    ),
                },
                limitations=("an 'unresolved' verdict or a rehearsal grade is not qualification",),
                observed_at=observed_at,
                source_locator=str(conformance.get("source_locator")),
            )
        )
    else:
        out.append(
            _missing(
                "semantics.consumer_qualification",
                "Consumer qualification",
                str(conformance.get("reason")),
                str(conformance.get("next_proof")),
                str(conformance.get("source_locator")),
                observed_at,
            )
        )
    bound = local.get("consumer_bindings") or {}
    revisions = Counter(str(i.get("authority_revision")) for i in bound.get("items") or [])
    out.append(
        _sourced(
            "semantics.consumer_bindings",
            "Foundation revisions the projection bundles here are bound to",
            bound,
            observed_at,
            value=len(revisions),
            unit="distinct Foundation revisions bound",
            detail={
                "by_revision": dict(sorted(revisions.items())),
                "bundles": bound.get("items") or [],
            },
            fallback=("projection bundle locks were not collected", "", "generated/governance"),
        )
    )
    out.append(
        _missing(
            "semantics.compilation",
            "Compiler receipts",
            "compiler receipts are produced per run and are not published to a readable location",
            "a published l9.compiler-receipt/v1 location",
            "Quantum-L9/l9-semantic-compiler-engine engine/receipts.py",
            observed_at,
        )
    )
    return [o.to_dict() for o in out]
