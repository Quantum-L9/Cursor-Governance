"""Executive view derivation (WP2).

Historical activity (interval counts in the window) and current readiness
(point-in-time inventory) are separate observations. Every count follows its
coverage: a repository whose section was denied, rate-limited or truncated makes
the fleet value ``partial``; nothing missing becomes zero.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from ops.command_center import model
from ops.command_center.derive_ci import ci_coverage
from ops.command_center.github_source import OK, TRUNCATED
from ops.command_center.model import Coverage, Observation
from ops.command_center.window import Window


def _section_read(evidence: dict[str, Any], section: str) -> bool:
    """Same admission rule as ``ci_coverage``: pages already read are evidence."""
    state = evidence.get("sections", {}).get(section) or {}
    outcome = state.get("outcome")
    if outcome in (OK, TRUNCATED):
        return True
    return outcome != "denied" and bool(state.get("pages_fetched"))


def _items(evidences: list[dict[str, Any]], section: str) -> list[tuple[str, dict[str, Any]]]:
    return [
        (evidence["repository"], item)
        for evidence in evidences
        if evidence.get("access") == OK and _section_read(evidence, section)
        for item in evidence.get(section) or []
    ]


def uncovered_repositories(
    evidences: list[dict[str, Any]], fleet: dict[str, Any], section: str
) -> list[dict[str, str]]:
    """Repositories whose ``section`` a count does not fully cover, with why."""
    rows = []
    visited = set()
    for evidence in evidences:
        visited.add(evidence["repository"])
        if evidence.get("access") != OK:
            rows.append({"repository": evidence["repository"], "outcome": "access denied"})
            continue
        outcome = (evidence.get("sections", {}).get(section) or {}).get("outcome")
        if outcome != OK:
            rows.append({"repository": evidence["repository"], "outcome": str(outcome)})
    rows.extend(
        {"repository": name, "outcome": "not visited"}
        for name in fleet.get("in_scope") or []
        if name not in visited
    )
    return rows


def derive(
    evidences: list[dict[str, Any]],
    *,
    fleet: dict[str, Any],
    local: dict[str, Any],
    window: Window,
    observed_at: str,
    locator: str,
) -> list[dict[str, Any]]:
    declared = len(fleet.get("in_scope") or [])
    common: dict[str, Any] = {"observed_at": observed_at, "source_locator": locator}
    obs: list[Observation] = []

    accessible = [e["repository"] for e in evidences if e.get("access") == OK]
    denied = [e["repository"] for e in evidences if e.get("access") != OK]
    scope_state = fleet.get("state")
    scope_cov = Coverage(
        declared,
        len(accessible),
        excluded=tuple(row["repository"] for row in fleet.get("excluded") or []),
        denied=tuple(denied),
        incomplete=(f"{declared - len(evidences)} not visited",)
        if declared > len(evidences)
        else (),
    )
    obs.append(
        Observation(
            "exec.repositories",
            "Repositories in scope / readable",
            model.STALE
            if scope_state == "stale"
            else (model.AVAILABLE if scope_cov.complete else model.PARTIAL),
            model.POINT_IN_TIME,
            value=len(accessible),
            reason=fleet.get("reason", "")
            if scope_state == "stale"
            else (
                ""
                if scope_cov.complete
                else f"{len(denied)} denied, {declared - len(evidences)} unvisited"
            ),
            coverage=scope_cov,
            detail={
                "scope_kind": fleet.get("kind"),
                "declared": declared,
                "excluded": fleet.get("excluded") or [],
                "denied": denied,
            },
            limitations=tuple(fleet.get("limitations") or ()),
            observed_at=observed_at,
            source_locator=str(fleet.get("source_locator")),
        )
    )

    commits = _items(evidences, "commits")
    commit_cov = ci_coverage(evidences, declared, "commits")
    advancing = sorted({repo for repo, _ in commits})
    obs.append(
        model.counted(
            "exec.commits.default_branch",
            "Default-branch commits",
            len(commits),
            coverage=commit_cov,
            measure_kind=model.INTERVAL,
            detail={
                "advancing_repositories": advancing,
                "uncovered_repositories": uncovered_repositories(evidences, fleet, "commits"),
            },
            **common,
        )
    )

    pulls = _items(evidences, "pulls")
    pull_cov = ci_coverage(evidences, declared, "pulls")
    opened = [(r, p) for r, p in pulls if window.contains(p.get("created_at"))]
    merged = [(r, p) for r, p in pulls if window.contains(p.get("merged_at"))]
    closed_unmerged = [
        (r, p) for r, p in pulls if window.contains(p.get("closed_at")) and not p.get("merged_at")
    ]
    open_now = [(r, p) for r, p in pulls if p.get("state") == "open"]
    for metric, label, rows, kind in (
        ("exec.prs.opened", "PRs opened", opened, model.INTERVAL),
        ("exec.prs.merged", "PRs merged", merged, model.INTERVAL),
        ("exec.prs.closed_unmerged", "PRs closed without merge", closed_unmerged, model.INTERVAL),
        ("exec.prs.open_inventory", "Open PR inventory (now)", open_now, model.POINT_IN_TIME),
    ):
        obs.append(
            model.counted(
                metric,
                label,
                len(rows),
                coverage=pull_cov,
                measure_kind=kind,
                detail={
                    "by_repository": dict(sorted(Counter(r for r, _ in rows).items())),
                    "uncovered_repositories": uncovered_repositories(evidences, fleet, "pulls"),
                },
                links=tuple(
                    {"label": f"{r}#{p['number']}", "url": str(p.get("html_url"))}
                    for r, p in rows[:15]
                ),
                **common,
            )
        )
    obs.append(
        model.unavailable(
            "exec.prs.readiness",
            "PR readiness (merge / fix / wait)",
            reason="per-PR readiness is ops/autonomy/pr_board.py's verdict and was not requested "
            "for this snapshot",
            next_proof="refresh with --pr-readiness <owner/repo> to read pr_board verdicts",
            **common,
        )
    )

    releases = _items(evidences, "releases")
    release_cov = ci_coverage(evidences, declared, "releases")
    published = [
        (r, x) for r, x in releases if not x.get("draft") and window.contains(x.get("published_at"))
    ]
    obs.append(
        model.counted(
            "exec.releases.published",
            "Releases published (incl. pre-releases)",
            len(published),
            coverage=release_cov,
            measure_kind=model.INTERVAL,
            detail={
                "prerelease": sum(1 for _, x in published if x.get("prerelease")),
                "drafts_created_in_window": sum(
                    1
                    for _, x in releases
                    if x.get("draft") and window.contains(x.get("created_at"))
                ),
                "uncovered_repositories": uncovered_repositories(evidences, fleet, "releases"),
            },
            limitations=(
                "a published release is not a deployment; deployment needs its own receipt",
            ),
            links=tuple(
                {"label": f"{r} {x['tag_name']}", "url": str(x.get("html_url"))}
                for r, x in published[:15]
            ),
            **common,
        )
    )

    for kind, label in (
        ("code_scanning", "Open code-scanning alerts"),
        ("dependabot", "Open Dependabot alerts"),
        ("secret_scanning", "Open secret-scanning alerts"),
    ):
        section = f"security:{kind}"
        cov = ci_coverage(evidences, declared, section)
        rows = _items(evidences, section)
        obs.append(
            model.counted(
                f"exec.security.{kind}",
                label,
                len(rows),
                coverage=cov,
                measure_kind=model.POINT_IN_TIME,
                reason_if_incomplete=(
                    f"alerts readable for {cov.scope_observed} of {cov.scope_declared}; "
                    f"denied: {len(cov.denied)}, other gaps: {list(cov.incomplete)[:5]}; "
                    "an unreadable alert API is unknown, not zero"
                ),
                detail={
                    "by_severity": dict(
                        sorted(Counter(x.get("severity") for _, x in rows).items())
                    ),
                    "uncovered_repositories": uncovered_repositories(evidences, fleet, section),
                },
                **common,
            )
        )

    obs.append(_conformance(local.get("conformance") or {}, observed_at))
    obs.append(_registry_campaigns(local.get("cto_registry") or {}, observed_at))
    obs.append(_campaigns(local.get("campaigns") or {}, observed_at))
    obs.append(_reserved(local, observed_at))
    obs.append(
        model.unavailable(
            "exec.assurance",
            "Assurance decisions",
            reason="no hosted assurance decision feed exists to read",
            next_proof="a published l9-assurance decision location "
            "(schemas/v1/decision.schema.json)",
            **common,
        )
    )
    return [o.to_dict() for o in obs]


def _from_source(
    metric: str, label: str, source: dict[str, Any], observed_at: str
) -> Observation | None:
    if source.get("state") == "unavailable":
        return model.unavailable(
            metric,
            label,
            reason=str(source.get("reason")),
            next_proof=str(source.get("next_proof", "")),
            observed_at=observed_at,
            source_locator=str(source.get("source_locator")),
        )
    return None


def _conformance(source: dict[str, Any], observed_at: str) -> Observation:
    missing = _from_source(
        "exec.conformance", "Conformance receipts (verbatim)", source, observed_at
    )
    if missing:
        return missing
    items = source.get("items") or []
    verdicts = Counter(str(i.get("overall_verdict")) for i in items)
    return Observation(
        "exec.conformance",
        "Conformance receipts (verbatim)",
        model.PARTIAL if source.get("state") == "partial" else model.AVAILABLE,
        model.POINT_IN_TIME,
        value=len(items),
        reason=str(source.get("reason", "")),
        detail={"by_verdict": dict(sorted(verdicts.items())), "receipts": items},
        limitations=tuple(source.get("limitations") or ()),
        links=tuple(
            {"label": f"{i['product']} {i.get('overall_verdict')}", "url": i["link"]}
            for i in items[:10]
        ),
        observed_at=observed_at,
        source_locator=str(source.get("source_locator")),
    )


_OPEN_LANES = ("planned", "active", "published")


def _registry_campaigns(source: dict[str, Any], observed_at: str) -> Observation:
    missing = _from_source("exec.campaigns", "CTO campaigns (lane registry)", source, observed_at)
    if missing:
        return missing
    items = source.get("items") or []
    open_campaigns = [
        i for i in items if any(lane.get("state") in _OPEN_LANES for lane in i.get("lanes") or [])
    ]
    absent = source.get("no_registry_record") or []
    return Observation(
        "exec.campaigns",
        "CTO campaigns with open lanes (lane registry)",
        model.PARTIAL if source.get("state") == "partial" or absent else model.AVAILABLE,
        model.POINT_IN_TIME,
        value=len(open_campaigns),
        unit="campaigns with a planned, active or published lane",
        reason=(
            f"{source.get('reason', '')}; unknown (no registry record): {absent}".strip("; ")
            if source.get("state") == "partial" or absent
            else ""
        ),
        detail={
            "open": open_campaigns,
            "held": [i["campaign"] for i in items if i.get("held")],
            "pending_decisions": [
                {**d, "campaign": i["campaign"], "repository": i["repository"]}
                for i in items
                for d in i.get("pending_decisions") or []
            ],
            "unknown_no_registry_record": absent,
        },
        limitations=tuple(source.get("limitations") or ()),
        links=tuple(
            {"label": f"{i['repository']} {i['campaign']}", "url": i["link"]}
            for i in open_campaigns[:15]
        ),
        observed_at=observed_at,
        source_locator=str(source.get("source_locator")),
    )


def _campaigns(source: dict[str, Any], observed_at: str) -> Observation:
    missing = _from_source(
        "exec.campaigns.ledger",
        "Program Execution ledger (historical)",
        source,
        observed_at,
    )
    if missing:
        return missing
    items = source.get("items") or []
    return Observation(
        "exec.campaigns.ledger",
        f"Program Execution ledger (historical, updated {source.get('ledger_updated')})",
        model.AVAILABLE,
        model.POINT_IN_TIME,
        value=sum(1 for i in items if i.get("lifecycle") in ("in_progress", "planned")),
        unit="open (planned or in progress)",
        detail={
            "by_lifecycle": dict(sorted(Counter(str(i.get("lifecycle")) for i in items).items())),
            "ledger_updated": source.get("ledger_updated"),
            "open": [i for i in items if i.get("lifecycle") in ("in_progress", "planned")],
        },
        limitations=tuple(source.get("limitations") or ()),
        observed_at=observed_at,
        source_locator=str(source.get("source_locator")),
    )


def _reserved(local: dict[str, Any], observed_at: str) -> Observation:
    decisions = local.get("founder_decisions") or {}
    debt = local.get("session_debt") or {}
    handoffs = local.get("handoffs") or {}
    parts = {
        "founder_decision_candidates": decisions,
        "session_debt": debt,
        "handoffs": handoffs,
    }
    readable = {k: v for k, v in parts.items() if v.get("state") == "available"}
    unread = {k: v.get("reason") for k, v in parts.items() if v.get("state") != "available"}
    items: dict[str, Any] = {
        "founder_decision_candidates": decisions.get("items") or [],
        "deferred_or_open_debt": [
            i for i in debt.get("items") or [] if i.get("state") in ("open", "deferred")
        ],
        "human_actions": [
            a for h in handoffs.get("items") or [] for a in h.get("human_actions") or []
        ],
    }
    total = sum(len(v) for v in items.values())
    state = model.AVAILABLE if not unread else (model.PARTIAL if readable else model.UNAVAILABLE)
    return Observation(
        "exec.reserved_decisions",
        "Reserved decisions and blockers",
        state,
        model.POINT_IN_TIME,
        value=total if readable else None,
        reason="" if not unread else f"unread sources: {unread}",
        detail=items,
        limitations=("a candidate document's presence is not its decision status",),
        observed_at=observed_at,
        source_locator="; ".join(str(v.get("source_locator")) for v in parts.values()),
    )
