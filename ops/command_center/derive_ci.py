"""CI Intelligence derivation (WP3).

Five time measures are kept apart and never substituted for one another:

* workflow wall-clock: ``run_started_at -> updated_at`` of a completed attempt;
* job execution: ``started_at -> completed_at`` of a completed job;
* job queue: ``created_at -> started_at`` of a started job;
* billable minutes: GitHub's per-job rounding and runner multipliers; unknown
  without verified billing evidence;
* monetary cost: unknown without verified billing and pricing.

Counting rules:

* an attempt is ``(repository, run_id, run_attempt)``; the runs list returns only
  the latest attempt, so earlier attempts are counted from ``run_attempt`` and their
  conclusions only when they were fetched;
* compute time is the sum of job execution time per attempt, so parallel jobs add
  compute and never stretch wall-clock time, and a rerun's jobs are its own;
* a failed run is not a defect: root-defect counts need correlation evidence.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any

from ops.command_center import model
from ops.command_center.github_source import OK, TRUNCATED
from ops.command_center.model import Coverage, Observation
from ops.command_center.window import Window, parse_utc

DECISIVE = ("success", "failure")


def _seconds(start: str | None, end: str | None) -> float | None:
    a, b = parse_utc(start), parse_utc(end)
    if a is None or b is None or b < a:
        return None
    return (b - a).total_seconds()


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]


def runner_class(job: dict[str, Any]) -> str:
    group = job.get("runner_group_name")
    labels = job.get("labels") or []
    label = str(labels[0]) if labels else "unlabelled"
    if group == "GitHub Actions":
        return f"github-hosted:{label}"
    if group:
        return f"self-hosted:{group}"
    return "unknown-runner"


def outcome_of(run: dict[str, Any]) -> str:
    """The raw category: the conclusion when completed, otherwise the status."""
    if run.get("status") == "completed":
        return str(run.get("conclusion") or "completed_without_conclusion")
    return str(run.get("status") or "unknown_status")


def attempts_of(evidence: dict[str, Any], window: Window) -> dict[str, Any]:
    """Classify every attempt of every collected run by its own window membership.

    The runs list is filtered on run creation, which is attempt 1's creation. A rerun
    (attempt n > 1) can start in another reporting period, so each later attempt is
    placed by its own ``run_started_at``; it is never assumed to share the run's window.

    Returns:
      ``rows``: attempts known to be in the window with a known record (conclusion,
      timestamps); ``unknown_conclusion``: attempts known to be in the window whose
      record was not read (attempt 1 of a rerun run); ``unknown_membership``: attempts
      whose start time was not read, so their window is unknown; ``outside``: attempts
      read and found to start outside the window.
    """
    repo = evidence["repository"]
    fetched = {(a["run_id"], a["run_attempt"]): a for a in evidence.get("attempts") or []}
    rows: list[dict[str, Any]] = []
    unknown_conclusion = unknown_membership = outside = 0
    for run in evidence.get("runs") or []:
        latest = int(run.get("run_attempt") or 1)
        for number in range(1, latest + 1):
            record = fetched.get((run["id"], number))
            if number == latest:
                row: dict[str, Any] | None = dict(run)
            elif record and record.get("run"):
                row = dict(record["run"])
            else:
                row = None
            if number == 1:
                # Attempt 1 is created with the run; the collector filtered on that.
                in_window: bool | None = window.contains(run.get("created_at"))
            elif row is not None:
                start = row.get("run_started_at")
                in_window = window.contains(start) if start else None
            else:
                in_window = None
            if in_window is None:
                unknown_membership += 1
                continue
            if not in_window:
                outside += 1
                continue
            if row is None:
                unknown_conclusion += 1
                continue
            row["repository"] = repo
            row["run_attempt"] = number
            row["jobs"] = record.get("jobs") if record else None
            rows.append(row)
    return {
        "rows": rows,
        "unknown_conclusion": unknown_conclusion,
        "unknown_membership": unknown_membership,
        "outside": outside,
    }


def ci_coverage(evidences: list[dict[str, Any]], declared: int, section: str = "runs") -> Coverage:
    observed, denied, incomplete = 0, [], []
    for evidence in evidences:
        outcome = (evidence.get("sections", {}).get(section) or {}).get("outcome")
        if evidence.get("access") != OK:
            denied.append(evidence["repository"])
        elif outcome == OK:
            observed += 1
        elif outcome == TRUNCATED:
            observed += 1
            incomplete.append(f"{evidence['repository']}:{section}:truncated")
        elif outcome in ("denied",):
            denied.append(f"{evidence['repository']}:{section}")
        else:
            # Pages already read are evidence: a cut-short section is a partial
            # lower bound, never discarded and never a complete count.
            pages = (evidence.get("sections", {}).get(section) or {}).get("pages_fetched") or 0
            if pages:
                observed += 1
            incomplete.append(f"{evidence['repository']}:{section}:{outcome}")
    unvisited = declared - len(evidences)
    if unvisited > 0:
        incomplete.append(f"{unvisited} in-scope repositories not visited")
    return Coverage(declared, observed, denied=tuple(denied), incomplete=tuple(incomplete))


def derive(
    evidences: list[dict[str, Any]],
    *,
    declared: int,
    window: Window,
    observed_at: str,
    locator: str,
) -> list[dict[str, Any]]:
    base_cov = ci_coverage(evidences, declared)
    attempts: list[dict[str, Any]] = []
    unknown_attempts = unknown_membership = outside = 0
    for evidence in evidences:
        if evidence.get("access") != OK:
            continue
        split_rows = attempts_of(evidence, window)
        attempts += split_rows["rows"]
        unknown_attempts += split_rows["unknown_conclusion"]
        unknown_membership += split_rows["unknown_membership"]
        outside += split_rows["outside"]
    cov = (
        Coverage(
            base_cov.scope_declared,
            base_cov.scope_observed,
            excluded=base_cov.excluded,
            denied=base_cov.denied,
            incomplete=base_cov.incomplete
            + (f"{unknown_membership} attempts with unread start time (window unknown)",),
        )
        if unknown_membership
        else base_cov
    )
    obs: list[Observation] = []
    common: dict[str, Any] = {"observed_at": observed_at, "source_locator": locator}
    population = (
        "attempts that started in the window, of runs created in the window; reruns in "
        "this window of runs created earlier are not listed by the runs API filter"
    )

    by_outcome = Counter(outcome_of(a) for a in attempts)
    by_event = Counter(f"{a.get('event')}:{outcome_of(a)}" for a in attempts)
    total_attempts = len(attempts) + unknown_attempts
    obs.append(
        model.counted(
            "ci.attempts.total",
            "Run attempts started in window (runs created in window)",
            total_attempts,
            coverage=cov,
            measure_kind=model.INTERVAL,
            reason_if_incomplete=(
                f"{unknown_membership} attempts have an unread start time, so the count "
                f"may be up to {unknown_membership} higher; "
                f"observed {cov.scope_observed} of {cov.scope_declared} repositories"
            )
            if unknown_membership
            else "",
            detail={
                "by_outcome": dict(sorted(by_outcome.items())),
                "by_event_outcome": dict(sorted(by_event.items())),
                "in_window_with_unread_conclusion": unknown_attempts,
                "unknown_window_membership": unknown_membership,
                "reruns_started_outside_window_excluded": outside,
                "identity": "(repository, run_id, run_attempt)",
            },
            limitations=(population,),
            **common,
        )
    )
    success, failure = by_outcome.get("success", 0), by_outcome.get("failure", 0)
    if unknown_attempts:
        obs.append(
            Observation(
                "ci.success_rate.decisive",
                "Decisive success rate success/(success+failure)",
                model.PARTIAL if success + failure else model.UNAVAILABLE,
                model.INTERVAL,
                value=round(success / (success + failure), 4) if success + failure else None,
                reason=f"{unknown_attempts} in-window attempts have unread conclusions; "
                "the rate describes the read attempts only and bounds nothing",
                coverage=cov,
                detail={"numerator": success, "denominator": success + failure},
                **common,
            )
        )
    elif success + failure:
        obs.append(
            model.counted(
                "ci.success_rate.decisive",
                "Decisive success rate success/(success+failure)",
                round(success / (success + failure), 4),
                coverage=cov,
                measure_kind=model.INTERVAL,
                additive=False,
                detail={
                    "numerator": success,
                    "denominator": success + failure,
                    "excluded_from_denominator": {
                        k: v for k, v in sorted(by_outcome.items()) if k not in DECISIVE
                    },
                },
                **common,
            )
        )
    else:
        obs.append(
            Observation(
                "ci.success_rate.decisive",
                "Decisive success rate success/(success+failure)",
                model.NOT_APPLICABLE if cov.complete else model.UNAVAILABLE,
                model.INTERVAL,
                reason="no success or failure attempts in window"
                if cov.complete
                else "no decisive attempts observed and coverage is incomplete",
                coverage=cov,
                **common,
            )
        )

    walls = [
        s
        for a in attempts
        if a.get("status") == "completed"
        and (s := _seconds(a.get("run_started_at"), a.get("updated_at"))) is not None
    ]
    obs.append(
        _duration(
            "ci.workflow_wallclock",
            "Workflow wall-clock duration (completed attempts)",
            walls,
            cov,
            common,
        )
    )

    job_attempts = [a for a in attempts if a.get("jobs") is not None]
    exec_by_runner: dict[str, float] = defaultdict(float)
    queue: list[float] = []
    missing_exec = missing_queue = jobs_total = unfinished = skipped = 0
    for attempt in job_attempts:
        for job in attempt["jobs"]:
            jobs_total += 1
            if job.get("conclusion") == "skipped":
                # A skipped job never executed. GitHub reports it with no times or with
                # completed_at a second before started_at (observed 2026-12-16 on
                # l9-ci-core); either way it is zero execution, not a missing measure.
                skipped += 1
                continue
            if job.get("status") != "completed":
                unfinished += 1
            else:
                seconds = _seconds(job.get("started_at"), job.get("completed_at"))
                if seconds is None:
                    missing_exec += 1
                else:
                    exec_by_runner[runner_class(job)] += seconds
            if job.get("started_at"):
                wait = _seconds(job.get("created_at"), job.get("started_at"))
                if wait is None:
                    missing_queue += 1
                else:
                    queue.append(wait)
            else:
                missing_queue += 1
    # Retrieval completeness (were the attempt's jobs read?) and measurement
    # completeness (does every read job have a measurable duration?) are separate:
    # either gap keeps the metric partial.
    retrieval_gap = (
        (f"jobs read for {len(job_attempts)} of {total_attempts} attempts",)
        if len(job_attempts) < total_attempts
        else ()
    )
    exec_gap = (
        (f"{missing_exec} completed jobs lack a valid start/completion interval",)
        if missing_exec
        else ()
    ) + ((f"{unfinished} jobs not completed (no duration yet)",) if unfinished else ())
    exec_cov = Coverage(
        total_attempts,
        len(job_attempts),
        denied=cov.denied,
        incomplete=cov.incomplete + retrieval_gap + exec_gap,
    )
    queue_cov = Coverage(
        total_attempts,
        len(job_attempts),
        denied=cov.denied,
        incomplete=cov.incomplete
        + retrieval_gap
        + ((f"{missing_queue} jobs without a queue measure",) if missing_queue else ()),
    )
    compute_minutes = round(sum(exec_by_runner.values()) / 60, 2)
    gaps = "; ".join(retrieval_gap + exec_gap)
    obs.append(
        model.counted(
            "ci.compute_minutes.measured",
            "Measured compute minutes (sum of job execution, not billable)",
            compute_minutes if job_attempts else None,
            coverage=exec_cov,
            measure_kind=model.INTERVAL,
            unit="minutes",
            reason_if_incomplete=f"{gaps}; a lower bound, not the window total"
            if job_attempts
            else "no job records read (job budget 0 or no runs)",
            detail={
                "by_runner_class_minutes": {
                    k: round(v / 60, 2) for k, v in sorted(exec_by_runner.items())
                },
                "jobs_read": jobs_total,
                "completed_jobs_missing_timestamps": missing_exec,
                "jobs_not_completed": unfinished,
                "skipped_jobs_zero_execution": skipped,
            },
            **common,
        )
    )
    obs.append(
        _duration(
            "ci.job_queue",
            "Job queue time (created -> started)",
            queue,
            queue_cov,
            common,
            extra={"jobs_without_queue_measure": missing_queue},
        )
    )
    obs.append(
        model.unavailable(
            "ci.billable_minutes",
            "Billable minutes",
            reason="no verified billing evidence: billing is per job, rounded up to the minute "
            "with runner multipliers; the organization billing API returned 403 to this collector",
            next_proof="a billing export or billing API read with the organization's plan terms",
            measure_kind=model.INTERVAL,
            **common,
        )
    )
    obs.append(
        model.unavailable(
            "ci.cost",
            "Monetary cost",
            reason="cost requires verified billable minutes and the organization's pricing",
            next_proof="billing evidence plus the plan's included minutes and rates",
            measure_kind=model.INTERVAL,
            **common,
        )
    )
    obs.append(
        model.unavailable(
            "ci.root_defects",
            "Unique root defects",
            reason="failed attempts are not defects; no correlation evidence was read "
            f"({by_outcome.get('failure', 0)} failed attempts are not deduplicated by name)",
            next_proof="Core analyze-receipt obligations or a Debt Intelligence correlation "
            "output under authorized attribution",
            measure_kind=model.INTERVAL,
            **common,
        )
    )

    schedule = [a for a in attempts if a.get("event") == "schedule"]
    by_workflow: dict[str, Counter[str]] = defaultdict(Counter)
    for attempt in schedule:
        by_workflow[f"{attempt['repository']}:{attempt.get('path') or attempt.get('name')}"][
            outcome_of(attempt)
        ] += 1
    obs.append(
        model.counted(
            "ci.scheduled.attempts",
            "Scheduled (nightly) attempts",
            len(schedule),
            coverage=cov,
            measure_kind=model.INTERVAL,
            detail={
                "by_outcome": dict(sorted(Counter(outcome_of(a) for a in schedule).items())),
                "by_workflow": {k: dict(v) for k, v in sorted(by_workflow.items())},
            },
            links=tuple(
                {"label": f"{a['repository']} {a.get('name')}", "url": str(a.get("html_url"))}
                for a in schedule[:20]
            ),
            **common,
        )
    )

    heads = _head_split(evidences, attempts)
    unknown_heads = heads["unknown"]["count"]
    head_cov = (
        Coverage(
            cov.scope_declared,
            cov.scope_observed,
            denied=cov.denied,
            incomplete=cov.incomplete
            + (f"{unknown_heads} PR attempts whose PR's current head was not read",),
        )
        if unknown_heads
        else cov
    )
    for key, metric, label in (
        ("current", "ci.pr_runs.current_head", "PR attempts on the PR's current head"),
        (
            "superseded",
            "ci.pr_runs.superseded_head",
            "PR attempts on superseded heads (history, retained)",
        ),
    ):
        obs.append(
            model.counted(
                metric,
                label,
                heads[key]["count"],
                coverage=head_cov,
                measure_kind=model.INTERVAL,
                reason_if_incomplete=(
                    f"{unknown_heads} PR attempts could not be classified (the PR's current "
                    "head was not read); a lower bound"
                )
                if unknown_heads
                else "",
                detail={"by_outcome": heads[key]["by_outcome"]},
                limitations=("current readiness is pr_board's question; this is run history",),
                **common,
            )
        )
    obs.append(
        model.counted(
            "ci.pr_runs.unknown_head",
            "PR attempts with unknown head relationship",
            unknown_heads,
            coverage=cov,
            measure_kind=model.INTERVAL,
            detail={"by_outcome": heads["unknown"]["by_outcome"], "reasons": heads["reasons"]},
            limitations=("missing PR evidence is not evidence of supersession",),
            **common,
        )
    )

    drill: dict[str, Any] = {}
    for attempt in attempts:
        repo_row = drill.setdefault(attempt["repository"], {})
        wf = repo_row.setdefault(
            str(attempt.get("path") or attempt.get("name")), {"by_outcome": Counter(), "recent": []}
        )
        wf["by_outcome"][outcome_of(attempt)] += 1
        if len(wf["recent"]) < 5:
            wf["recent"].append(
                {
                    "run_id": attempt.get("id"),
                    "attempt": attempt.get("run_attempt"),
                    "outcome": outcome_of(attempt),
                    "url": attempt.get("html_url"),
                }
            )
    for repo_row in drill.values():
        for wf in repo_row.values():
            wf["by_outcome"] = dict(sorted(wf["by_outcome"].items()))
    obs.append(
        model.counted(
            "ci.drilldown",
            "Repository / workflow drilldown",
            len(attempts),
            coverage=cov,
            measure_kind=model.INTERVAL,
            detail=drill,
            **common,
        )
    )
    return [o.to_dict() for o in obs]


def _duration(
    metric_id: str,
    label: str,
    values: list[float],
    coverage: Coverage,
    common: dict[str, Any],
    extra: dict[str, Any] | None = None,
) -> Observation:
    if not values:
        return Observation(
            metric_id,
            label,
            model.UNAVAILABLE,
            model.INTERVAL,
            reason="no measurable intervals (missing timestamps or no completed records)",
            coverage=coverage,
            detail=extra,
            **common,
        )
    stats = {
        "count": len(values),
        "median_seconds": round(median(values), 1),
        "p95_seconds": round(_p95(values), 1),
        "sum_seconds": round(sum(values), 1),
        **(extra or {}),
    }
    return model.counted(
        metric_id,
        label,
        stats["median_seconds"],
        coverage=coverage,
        measure_kind=model.INTERVAL,
        additive=False,
        unit="seconds (median)",
        detail=stats,
        **common,
    )


def _head_split(evidences: list[dict[str, Any]], attempts: list[dict[str, Any]]) -> dict[str, Any]:
    """Classify PR attempts as current, superseded or unknown.

    Only a PR whose head was read from a completely read pulls section can confirm
    either relationship; anything else is ``unknown``, never ``superseded``.
    """
    heads_by_repo: dict[str, dict[int, str] | None] = {}
    for evidence in evidences:
        pulls_ok = (evidence.get("sections", {}).get("pulls") or {}).get("outcome") == OK
        heads_by_repo[evidence["repository"]] = (
            {
                pr["number"]: pr["head_sha"]
                for pr in evidence.get("pulls") or []
                if pr.get("head_sha")
            }
            if evidence.get("access") == OK and pulls_ok
            else None
        )
    buckets: dict[str, Counter[str]] = {
        "current": Counter(),
        "superseded": Counter(),
        "unknown": Counter(),
    }
    reasons: Counter[str] = Counter()
    for attempt in attempts:
        numbers = attempt.get("pull_requests") or []
        if not numbers:
            continue
        heads = heads_by_repo.get(attempt["repository"])
        if heads is None:
            bucket, why = "unknown", "pulls section not completely read"
        elif numbers[0] not in heads:
            bucket, why = "unknown", "PR not among the PRs read"
        elif not attempt.get("head_sha"):
            bucket, why = "unknown", "attempt has no head sha"
        elif heads[numbers[0]] == attempt["head_sha"]:
            bucket, why = "current", ""
        else:
            bucket, why = "superseded", ""
        buckets[bucket][outcome_of(attempt)] += 1
        if why:
            reasons[why] += 1
    out: dict[str, Any] = {
        name: {"count": sum(counter.values()), "by_outcome": dict(sorted(counter.items()))}
        for name, counter in buckets.items()
    }
    out["reasons"] = dict(sorted(reasons.items()))
    return out
