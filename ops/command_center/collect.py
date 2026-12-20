"""One refresh: scope -> permissions -> evidence -> views -> validated, atomic publish.

A refresh never needs every source. Each repository and section is collected on
its own; a denied or failed one is recorded and the rest continue. If the whole
refresh fails (or its snapshot does not validate), nothing is published and the
last valid snapshot stays current; the failure is written to
``refresh-status.json`` so the dashboard can label the served snapshot stale.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import sys
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ops.command_center import (
    derive_ci,
    derive_executive,
    derive_progressive,
    github_source,
    model,
    receipts_source,
)
from ops.command_center import (
    fleet as fleet_mod,
)
from ops.command_center import (
    snapshot as store,
)
from ops.command_center.window import Window, iso, make_window


class RefreshFailed(RuntimeError):
    """The refresh produced no usable evidence; nothing is published."""


PROBE_FAMILIES = {
    "repository_metadata": "repos/{repo}",
    "pull_requests": "repos/{repo}/pulls?per_page=1",
    "commits": "repos/{repo}/commits?per_page=1",
    "releases": "repos/{repo}/releases?per_page=1",
    "actions_runs": "repos/{repo}/actions/runs?per_page=1",
    "code_scanning_alerts": "repos/{repo}/code-scanning/alerts?per_page=1",
    "dependabot_alerts": "repos/{repo}/dependabot/alerts?per_page=1",
    "secret_scanning_alerts": "repos/{repo}/secret-scanning/alerts?per_page=1",
}


def permissions(client: github_source.Client, repos: list[str], observed_at: str) -> dict[str, Any]:
    """Probe each endpoint family once, before collection, on the first in-scope repo.

    The probe is informative only: collection still runs every section for every
    repository, because permissions can differ per repository.
    """
    out: dict[str, Any] = {
        "observed_at": observed_at,
        "probe_repository": repos[0] if repos else None,
    }
    try:
        limit = client.get("rate_limit")
        core = ((limit.body or {}).get("resources") or {}).get("core") or {}
        out["rate_limit"] = {k: core.get(k) for k in ("limit", "remaining", "reset")}
    except github_source.StopCollection as stop:
        out["rate_limit"] = {"error": stop.detail}
    families: dict[str, Any] = {}
    for family, template in PROBE_FAMILIES.items():
        if not repos:
            families[family] = {"status": "not_probed", "reason": "empty scope"}
            continue
        try:
            response = client.get(template.format(repo=repos[0]))
        except github_source.StopCollection as stop:
            families[family] = {"status": stop.outcome, "reason": stop.detail}
            continue
        families[family] = {
            "http_status": response.status,
            "status": "readable" if response.status == 200 else "denied_or_missing",
            "accepted_permissions": response.headers.get("x-accepted-github-permissions"),
        }
    out["families"] = families
    return out


class RefreshBusy(Exception):
    """Another refresh holds the state root; this one did nothing and failed nothing."""


@contextlib.contextmanager
def _single_writer(root: Path) -> Iterator[None]:
    """One refresh at a time per state root, so overlapping runs cannot interleave."""
    root.mkdir(parents=True, exist_ok=True)
    with (root / "refresh.lock").open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RefreshBusy(f"another refresh is running in {root}") from exc
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


@contextlib.contextmanager
def _recorded(window_kind: str, root: Path, observed_at: str) -> Iterator[None]:
    """Record a failed attempt; the last valid snapshot stays and is then shown stale."""
    try:
        yield
    except Exception as exc:
        store.record_status(
            "failed", f"{type(exc).__name__}: {exc}", window_kind, root, at=observed_at
        )
        raise


class _RegistryRest:
    """GET-only ``cto_claims.Rest`` over the collector's budgeted client.

    The registry read shares the refresh's request budget, rate-limit handling
    and transport; it can never send a write.
    """

    def __init__(self, client: github_source.Client) -> None:
        self.client = client

    def get(self, path: str) -> Any:
        from ops.autonomy.cto_claims import ClaimsError  # noqa: PLC0415

        try:
            response = self.client.get(path)
        except github_source.StopCollection as exc:
            raise ClaimsError(f"collection stopped: {exc.detail}") from exc
        if response.status != 200:
            raise ClaimsError(f"{path.split('?')[0]}: HTTP {response.status}")
        return response.body

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        raise RuntimeError("the command center is read-only")


def refresh(
    window_kind: str = "today",
    *,
    repos: list[str] | None = None,
    scope: str | None = None,
    job_budget: int = 400,
    request_budget: int = 4000,
    pr_readiness: list[str] | None = None,
    fetch: github_source.Fetch = github_source.gh_fetch,
    fleet_reader: fleet_mod.Reader | None = None,
    registry_rest: Any | None = None,
    download: Callable[[str], bytes | None] = github_source.gh_download,
    state_resolver: Any | None = None,
    now: datetime | None = None,
    root: Path | None = None,
    log: Callable[[str], None] = lambda line: print(line, file=sys.stderr),
) -> dict[str, Any]:
    root = root or store.state_root()
    moment = now or datetime.now(UTC)
    observed_at = iso(moment)
    window = make_window(window_kind, moment)
    with _single_writer(root), _recorded(window_kind, root, observed_at):
        previous = store.load_current(window_kind, root)
        reader = fleet_reader or fleet_mod.default_reader
        prior_scope = (previous or {}).get("fleet")
        if scope and not repos:
            fleet = fleet_mod.load_scope(scope, observed_at, previous=prior_scope, reader=reader)
        else:
            fleet = fleet_mod.load_fleet(
                observed_at, explicit=repos, previous=prior_scope, reader=reader
            )
        log(f"scope: {fleet['state']} ({len(fleet['in_scope'])} repositories, {fleet.get('kind')})")
        client = github_source.Client(fetch=fetch, budget=request_budget)
        perms = permissions(client, fleet["in_scope"], observed_at)
        log(
            f"permissions: {json.dumps({k: v.get('status') for k, v in perms['families'].items()})}"
        )
        evidences: list[dict[str, Any]] = []
        per_repo_jobs = max(0, job_budget // max(1, len(fleet["in_scope"])))
        for repo in fleet["in_scope"]:
            if client.stopped is not None:
                break
            try:
                evidences.append(
                    github_source.collect_repo(client, repo, window, job_budget=per_repo_jobs)
                )
            except Exception as exc:  # noqa: BLE001 - one repository never sinks the refresh
                evidences.append(
                    {
                        "repository": repo,
                        "access": github_source.ERROR,
                        "sections": {
                            "meta": {"outcome": "error", "detail": f"{type(exc).__name__}: {exc}"}
                        },
                    }
                )
            log(f"  {repo}: {evidences[-1].get('access')}")
        if fleet["in_scope"] and not any(e.get("access") == github_source.OK for e in evidences):
            # Nothing in scope was readable: the transport or credential failed. Publishing
            # an all-unknown snapshot would replace the last valid evidence, so this is a
            # failed refresh; the last valid snapshot stays current and is shown stale.
            details = sorted({str(e["sections"]["meta"].get("detail"))[:120] for e in evidences})
            raise RefreshFailed(f"no in-scope repository was readable ({details[:3]})")
        local = receipts_source.collect_local(
            observed_at,
            repos=list(fleet["in_scope"]),
            registry_rest=registry_rest or _RegistryRest(client),
            state_resolver=state_resolver,
        )
        readable = [e["repository"] for e in evidences if e.get("access") == github_source.OK]

        def get_json(path: str) -> Any:
            try:
                response = client.get(path)
            except github_source.StopCollection:
                return None
            return response.body if response.status == 200 else None

        def get_archive(path: str) -> bytes | None:
            if client.stopped is not None or client.calls >= client.budget:
                return None
            client.calls += 1
            return download(path)

        local["analyze_receipts"] = receipts_source.analyze_receipts(
            observed_at, readable, get_json, get_archive
        )
        local["core_bindings"] = receipts_source.core_bindings(observed_at, readable, get_json)
        locator = (
            f"GitHub REST (GET) for {window.kind} window {iso(window.start)}..{iso(window.end)}"
        )
        views = {
            "executive": derive_executive.derive(
                evidences,
                fleet=fleet,
                local=local,
                window=window,
                observed_at=observed_at,
                locator=locator,
            ),
            "ci": derive_ci.derive(
                evidences,
                declared=len(fleet["in_scope"]),
                window=window,
                observed_at=observed_at,
                locator=locator,
            ),
            "agents": derive_progressive.agents(local, observed_at),
            "strategy": derive_progressive.strategy(local, observed_at),
            "infrastructure": derive_progressive.infrastructure(observed_at, local=local),
            "semantics": derive_progressive.semantics(local, observed_at),
        }
        views["ci"] += derive_progressive.ci_producers(local, observed_at)
        if pr_readiness:
            _replace(views["executive"], _readiness(pr_readiness, evidences, observed_at))
        candidate: dict[str, Any] = {
            "schema": store.SCHEMA_ID,
            "authority": "derived",
            "derivation_version": store.DERIVATION_VERSION,
            "generated_at": observed_at,
            "window": window.to_dict(),
            "fleet": fleet,
            "permissions": perms,
            "collection": {
                "requests": client.calls,
                "not_modified": client.not_modified,
                "request_budget": request_budget,
                "job_budget": job_budget,
                "stopped": {"outcome": client.stopped.outcome, "detail": client.stopped.detail}
                if client.stopped
                else None,
                "repositories": {e["repository"]: e.get("sections", {}) for e in evidences},
            },
            "views": views,
        }
        candidate["comparison"] = store.comparison(candidate, root)
        sealed = store.seal(candidate)
        path = store.publish(sealed, root)
        store.prune(root, moment)
    store.record_status(
        "published", path.name, window_kind, root, at=observed_at, digest=sealed["digest"]
    )
    return sealed


def _replace(observations: list[dict[str, Any]], replacement: dict[str, Any]) -> None:
    for index, obs in enumerate(observations):
        if obs["metric_id"] == replacement["metric_id"]:
            observations[index] = replacement
            return
    observations.append(replacement)


def _readiness(
    repos: list[str], evidences: list[dict[str, Any]], observed_at: str
) -> dict[str, Any]:
    """pr_board verdicts for open PRs of the named repositories (its own reader, reused)."""
    autonomy = str(Path(__file__).resolve().parents[1] / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    import pr_board  # noqa: PLC0415

    verdicts = []
    for evidence in evidences:
        if evidence["repository"] not in repos:
            continue
        for pr in [p for p in evidence.get("pulls") or [] if p.get("state") == "open"][:20]:
            verdict = pr_board.board_for(evidence["repository"], str(pr["number"]))
            verdicts.append(
                {
                    "repository": evidence["repository"],
                    "pr": pr["number"],
                    "board": verdict.get("board"),
                    "reason": str(verdict.get("reason", ""))[:300],
                    "url": pr.get("html_url"),
                }
            )
    by_board: dict[str, int] = {}
    for row in verdicts:
        by_board[str(row["board"])] = by_board.get(str(row["board"]), 0) + 1
    return model.Observation(
        "exec.prs.readiness",
        "PR readiness (pr_board verdict, current head)",
        model.PARTIAL,
        model.POINT_IN_TIME,
        value=len(verdicts),
        reason=f"read for {', '.join(repos)} only (at most 20 open PRs each), not the fleet",
        detail={"by_board": by_board, "verdicts": verdicts},
        limitations=("unknown telemetry degrades to 'wait' by pr_board's own rule",),
        observed_at=observed_at,
        source_locator="ops/autonomy/pr_board.py board_for()",
    ).to_dict()


def window_of(kind: str, now: datetime | None = None) -> Window:
    return make_window(kind, now)
