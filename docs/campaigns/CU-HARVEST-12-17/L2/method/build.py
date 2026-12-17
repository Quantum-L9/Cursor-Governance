#!/usr/bin/env python3
"""Build L2/findings.jsonl and L2/REPORT.md from the committed evidence directory.

Usage: build.py <lane_dir>   (lane_dir = docs/campaigns/CU-HARVEST-12-17/L2)
Reads only <lane_dir>/evidence/*. Every number in the outputs is computed here from those files.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

CAMPAIGN = "CU-HARVEST-12-17"
LANE = "L2"
REL = "docs/campaigns/CU-HARVEST-12-17/L2"
UNIT = "wall-clock runner minutes (billable unavailable: timing billable_ms=0)"
T0 = "2026-12-17T00:50:00Z"
WINDOW = {"start": "2026-12-03T00:00:00Z", "end": T0}
REACHED = ["l9-deploy", "l9-meta-injector", "l9-constellation-topology", "l9-state", "l9-repo-template"]
UNREACHED = [
    "l9-ci-core", "l9-ci-sdk", "l9-ci-debt-resolver", "l9-ci-debt-intelligence", "l9-ci-debt-lsp", "l9-assurance",
    "l9-harness", "l9-conformance", "l9-graphiti-memory", "l9-semantic-compiler-engine", "Cognitive.Engine.Graphs",
    "Enrichment.Inference.Engine", "l9-pr-repair",
]
# Owner of each repository's work for routing (CU4). Peer ownership as named in the lane brief.
PEER = {
    "Cursor-Governance": "peer CTO 12-16 (cg-drain-12-16)",
    "l9-meta-injector": "peer Meta-Topology Loop",
    "l9-constellation-topology": "peer Meta-Topology Loop",
    "l9-ci-core": "peer CI Constellation integration",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ev(lane: Path, name: str, pointer: str | None = None) -> dict:
    p = lane / "evidence" / name
    d = {"path": f"{REL}/evidence/{name}", "sha256": sha(p)}
    if pointer:
        d["pointer"] = pointer
    return d


def route(repo: str, what: str) -> dict:
    if repo in PEER:
        return {"to": PEER[repo], "via": "CTO NOTICE", "ref": "proposed", "subject": what}
    return {"to": f"Quantum-L9/{repo}", "via": "issue (one per upstream cause)", "ref": "proposed", "subject": what}


def main() -> int:
    lane = Path(sys.argv[1])
    evd = lane / "evidence"
    waste = json.loads((evd / "waste.json").read_text())
    manifest = json.loads((evd / "raw-manifest.json").read_text())
    triage = json.loads((evd / "triage.json").read_text())
    phases = json.loads((evd / "phases.json").read_text())
    census = json.loads((evd / "comment-census.json").read_text())
    interventions = [json.loads(x) for x in (evd / "interventions.jsonl").read_text().splitlines() if x.strip()]
    rows: list[dict] = []

    def raw(repo: str) -> dict:
        m = manifest["files"][f"{repo}/jobs.json"]
        return {"raw": f"{repo}/jobs.json (not committed: {m['bytes']} bytes > 1 MB)", "sha256": m["sha256"],
                "reproduce": "GET repos/Quantum-L9/{repo}/actions/runs/{run_id}/jobs?filter=all&per_page=100 for each cited run id"}

    def add(**kw) -> None:
        kw.setdefault("campaign", CAMPAIGN)
        kw.setdefault("lane", LANE)
        kw.setdefault("window", WINDOW)
        rows.append(kw)

    # ---------- waste rows
    tot = waste["totals"]
    org_runs = sum(waste["repos"][r]["identical_tree_repeat"]["org_ci_runs"] for r in waste["repos"])
    add(id="L2-W-ITR-ORGCI-BASELINE", kind="waste", cls="identical_tree_repeat", repo="Quantum-L9/l9-ci-core (org-ci callers in reached repos)",
        summary=f"Core #655 savings baseline (upper bound): org-ci executions repeating an identical head tree after a conclusive earlier org-ci run, over {len(waste['repos'])} reached repos.",
        measure={"value": tot["identical_tree_repeat_org_ci_min"], "unit": UNIT, "runs": org_runs, "bound": "upper"},
        avoidable_minutes=tot["identical_tree_repeat_org_ci_min"],
        evidence=[ev(lane, "waste.json", f"/repos/{r}/identical_tree_repeat/org_ci_run_ids") for r in waste["repos"]]
        + [raw(r) for r in waste["repos"]],
        disposition="ROUTED", route={"to": PEER["l9-ci-core"], "via": "CTO NOTICE (baseline for existing issue Quantum-L9/l9-ci-core#655)", "ref": "proposed",
                                     "subject": "receipt-reuse savings baseline"})
    for repo, rw in waste["repos"].items():
        full = f"Quantum-L9/{repo}"
        itr = rw["identical_tree_repeat"]
        other = round(itr["min"] - itr["org_ci_min"], 1)
        if other > 0:
            add(id=f"L2-W-ITR-{repo}", kind="waste", cls="identical_tree_repeat", repo=full,
                summary="Repo-workflow executions (excluding org-ci) on a head tree an earlier execution of the same workflow already concluded.",
                measure={"value": other, "unit": UNIT, "runs": itr["runs"] - itr["org_ci_runs"]}, avoidable_minutes=other,
                evidence=[ev(lane, "waste.json", f"/repos/{repo}/identical_tree_repeat/run_ids"), raw(repo)],
                disposition="ROUTED", route=route(repo, "identical-tree repeats across pull_request / merge_group / push triggers"))
        sup = rw["superseded"]
        if sup["min"] > 0:
            add(id=f"L2-W-SUP-{repo}", kind="waste", cls="superseded", repo=full,
                summary=f"Minutes run after the branch head moved ({sup['after_head_move_min']}) plus cancelled-run minutes before any move ({sup['cancelled_before_move_min']}).",
                measure={"value": sup["min"], "unit": UNIT, "runs": sup["runs"]}, avoidable_minutes=sup["min"],
                evidence=[ev(lane, "waste.json", f"/repos/{repo}/superseded/run_ids"), raw(repo)],
                disposition="ROUTED", route=route(repo, "superseded runs keep consuming runners after the head moves (concurrency cancel-in-progress)"))
        rr = rw["rerun_attempts"]
        if rr["min"] > 0:
            add(id=f"L2-W-RR-{repo}", kind="waste", cls="rerun_attempts", repo=full,
                summary="Attempts > 1 of a run (same head by construction); split by the prior attempt's conclusion: " + json.dumps(rr["by_prior_attempt_conclusion_min"], sort_keys=True),
                measure={"value": rr["min"], "unit": UNIT, "runs": rr["runs"]}, avoidable_minutes=rr["min"],
                evidence=[ev(lane, "waste.json", f"/repos/{repo}/rerun_attempts/run_ids"), raw(repo)], disposition="MEASURED")
        di = rw["dependency_install"]
        ph = phases["repos"].get(repo, {})
        add(id=f"L2-W-DEP-{repo}", kind="waste", cls="dependency_install", repo=full,
            summary=f"Install/setup step seconds are {di['install_share']} of job seconds (step-name method); Core phase-duration artifacts ({ph.get('artifacts', 0)}) put setup at {ph.get('setup_share_of_phase_seconds')} of phase seconds.",
            measure={"value": di["install_min"], "unit": UNIT, "share_of_job_time": di["install_share"],
                     "phase_artifact_setup_share": ph.get("setup_share_of_phase_seconds"), "phase_artifacts": ph.get("artifacts", 0)},
            avoidable_minutes=0.0,
            evidence=[ev(lane, "waste.json", f"/repos/{repo}/dependency_install"), ev(lane, "phases.json", f"/repos/{repo}"), raw(repo)],
            disposition="MEASURED")
        low = rw["low_decision_value_candidates"]
        if low:
            add(id=f"L2-W-LDV-{repo}", kind="waste", cls="low_decision_value", repo=full,
                summary=f"{len(low)} PR/merge-group checks (>= 20 executions) never failed in the window, so none changed a merge outcome. CANDIDATES only; not asserted removable.",
                measure={"value": rw["low_decision_value_min"], "unit": UNIT, "checks": len(low), "candidate": True},
                avoidable_minutes=0.0,
                evidence=[ev(lane, "waste.json", f"/repos/{repo}/low_decision_value_candidates"), raw(repo)], disposition="MEASURED")
    # repeated central failure
    by_repo: dict[str, Counter] = {}
    mins: dict[str, float] = {}
    for t in triage:
        by_repo.setdefault(t["repo"], Counter())[t["verdict"] + (":core_owned" if t.get("core_owned") else "")] += 1
        if t["verdict"] == "upstream:core" or t.get("core_owned"):
            mins[t["repo"]] = mins.get(t["repo"], 0.0) + t["s"] / 60
    for repo, c in sorted(by_repo.items()):
        central = round(mins.get(repo, 0.0), 1)
        n_central = c.get("upstream:core", 0) + c.get("gate_config:core_owned", 0)
        add(id=f"L2-W-RCF-{repo}", kind="waste", cls="repeated_central_failure", repo=f"Quantum-L9/{repo}",
            summary=f"Failed org-ci jobs classified by shipped ci_triage.classify_run: {dict(sorted(c.items()))}. Central (upstream:core or Core-owned REPO_TEST_FULL gate_config): {n_central} jobs. L1 cause ids not readable (L1 ledger absent at T0).",
            measure={"value": central, "unit": UNIT, "jobs": n_central, "upstream_core_jobs": c.get("upstream:core", 0)},
            avoidable_minutes=central,
            evidence=[ev(lane, "triage.json"), ev(lane, "waste.json", f"/repos/{repo}/org_ci_failed_jobs"), raw(repo)],
            disposition="ROUTED" if n_central > 1 else "MEASURED",
            **({"route": {"to": PEER["l9-ci-core"], "via": "CTO NOTICE", "ref": "proposed",
                          "subject": "Core expense guard REPO_TEST_FULL refusals recur on consumer org-ci runs"}} if n_central > 1 else {}))
    # ci_triage tool defects observed while measuring
    unk = sum(1 for t in json.loads((evd / "triage-shipped-fetch.json").read_text()) if "terminal escape sequences" in (t.get("evidence") or ""))
    node = sum(1 for t in triage if t["verdict"] == "code" and (t.get("evidence") or "").startswith("Node.js 20 is deprecated"))
    add(id="L2-D-TRIAGE-LOGS", kind="defect", cls="tooling", repo="Quantum-L9/Cursor-Governance",
        summary=f"ops/autonomy/ci_triage.py _gh_text calls `gh api <logs>` without --allow-escape-sequences; gh 2.106.1 refuses log text with escape sequences, so {unk} of {len(triage)} failed-job classifications fell to unknown until a lane-local fetch adapter added the flag.",
        measure={"count": unk, "of": len(triage)}, evidence=[ev(lane, "triage-shipped-fetch.json"), ev(lane, "triage.json")],
        disposition="ROUTED", route=route("Cursor-Governance", "ci_triage log fetch fails under gh 2.106 escape-sequence refusal"))
    add(id="L2-D-TRIAGE-NODE20", kind="defect", cls="tooling", repo="Quantum-L9/Cursor-Governance",
        summary=f"ci_triage classifies {node} failed jobs as `code` on a Node.js 20 deprecation warning annotation, a warning that names no failing code.",
        measure={"count": node, "of": sum(1 for t in triage if t['verdict'] == 'code')}, evidence=[ev(lane, "triage.json")],
        disposition="ROUTED", route=route("Cursor-Governance", "ci_triage treats warning annotations as code evidence"))
    # access gaps
    for repo in UNREACHED:
        add(id=f"L2-U-{repo}", kind="access", cls="UNKNOWN", repo=f"Quantum-L9/{repo}",
            summary="Actions runs/jobs UNKNOWN: add_repo read gives git only; REST GET refused (HTTP 403, not enabled for this session).",
            measure={"value": "UNKNOWN", "unit": UNIT}, evidence=[ev(lane, "access.json", f"/{repo}")],
            disposition="ROUTED", route={"to": "Founder", "via": "BLOCKERS", "ref": "proposed", "subject": "REST access for read-only lane repos"})
    add(id="L2-U-Cursor-Governance", kind="access", cls="UNKNOWN", repo="Quantum-L9/Cursor-Governance",
        summary="22008 runs listed in the window (runs list sha256 in raw-manifest.json); per-run jobs NOT fetched: ~22k REST calls exceed the shared 5000/hour account limit (HTTP 403 rate limit at 2026-12-17T01:32Z). Minutes UNKNOWN pending a CTO ruling on the quota spend.",
        measure={"value": "UNKNOWN", "unit": UNIT, "runs_listed": 22008}, evidence=[ev(lane, "raw-manifest.json", "/files/Cursor-Governance~1runs.json")],
        disposition="PARKED", parked_reason="CTO-QUESTION: shared API quota for the Cursor-Governance jobs fetch")
    add(id="L2-U-command-center", kind="access", cls="UNKNOWN", repo="Quantum-L9/<command-center>",
        summary="No command-center repository is listed for this account (list_repos query 'command' empty).",
        measure={"value": "UNKNOWN", "unit": UNIT}, evidence=[ev(lane, "access.json", "/command-center")], disposition="PARKED",
        parked_reason="repository not identifiable")
    # ---------- founder interventions
    for i, it in enumerate(interventions, 1):
        add(id=f"L2-F-{i:03d}", kind="founder_intervention", cls=it["class"], repo="Quantum-L9/Cursor-Governance",
            summary=it["summary"], source=it["source"], ref=it["ref"], at=it["at"], avoidable=it["avoidable"],
            capability_or_ruling=it["capability_or_ruling"], reason=it["reason"],
            evidence=[ev(lane, "interventions.jsonl"), {"path": it["ref"].split("#")[0], "sha256": it["sha256"]}],
            disposition="MEASURED")
    tc = {k: sum(v[k] for v in census["comments"].values()) for k in ("total", "agent_marked", "unmarked", "merge_line")}
    add(id="L2-F-COMMENTS", kind="founder_intervention", cls="attribution", repo="Quantum-L9/* (reached repos)",
        summary=f"Of {tc['total']} issue/PR comments by the operator account, {tc['agent_marked']} carry agent markers, {tc['unmarked']} carry none, {tc['merge_line']} are merge-authorization lines: agents post as the operator, so the account does not measure Founder interventions.",
        measure={"count": tc["total"], **tc}, avoidable=None, capability_or_ruling=None,
        evidence=[ev(lane, "comment-census.json")], disposition="MEASURED")
    add(id="L2-F-SESSIONS", kind="founder_intervention", cls="UNKNOWN", repo="claude.ai sessions",
        summary="Source (a), the CTO's session dump, not yet received; session-level interventions (tool-prompt approvals, L-1 re-pastes, cto-grants, credential setup) are UNKNOWN.",
        measure={"count": "UNKNOWN"}, avoidable=None, capability_or_ruling=None, evidence=[],
        disposition="PARKED", parked_reason="awaiting CTO ASSIGN with session dump (brief TASK 4a)")
    with (lane / "findings.jsonl").open("w") as fh:
        for r in rows:
            r["class"] = r.pop("cls")
            fh.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
    write_report(lane, rows, waste, phases, triage, census, tc)
    print(len(rows), "rows")
    return 0


def write_report(lane: Path, rows: list[dict], waste: dict, phases: dict, triage: list, census: dict, tc: dict) -> None:
    tot = waste["totals"]
    W = "wall-clock min"
    ranked = sorted([r for r in rows if r["kind"] == "waste"], key=lambda r: -(r.get("avoidable_minutes") or 0))
    L = []
    L.append(f"# {CAMPAIGN} L2: avoidable CI expenditure and Founder interventions\n")
    L.append(f"Window {WINDOW['start']} to T0 {T0}. Repositories reached over REST: {', '.join(REACHED)}. "
             f"Every minute figure is **{UNIT}**. No money is computed.\n")
    L.append("## Core #655 identical-tree baseline\n")
    L.append(f"**{tot['identical_tree_repeat_org_ci_min']} {W}** (upper bound), row `L2-W-ITR-ORGCI-BASELINE`.\n")
    L.append("Method: for every org-ci execution (workflow `Organization CI (Core)` or a workflow file that calls "
             "`Quantum-L9/l9-ci-core`), first attempt only, group by (repository, workflow id, `git/commits/{head_sha}` tree sha). "
             "An execution is a repeat when its first job started at or after the earliest completion of a conclusive "
             "(success or failure) execution in its group. The baseline is the sum of the repeats' job wall-clock seconds "
             "÷ 60. It is an upper bound because a `pull_request` run tests the merge ref, whose tree also depends on the "
             "base, so an identical head tree is not always an identical tested tree. Reruns (attempt > 1) are counted "
             "under `rerun_attempts`, not here. Repositories without REST access are UNKNOWN and add nothing.\n")
    L.append("## Totals over reached repositories\n")
    L.append(f"| measure | {W} |\n|---|---|")
    for k in ("total_wallclock_min", "identical_tree_repeat_min", "identical_tree_repeat_org_ci_min", "superseded_min",
              "rerun_attempts_min", "org_ci_failed_jobs_min", "install_min", "low_decision_value_min",
              "identical_tree_non_tree_event_min", "stepless_wait_excluded_min"):
        L.append(f"| {k.removesuffix('_min')} | {tot[k]} |")
    L.append("\nClasses overlap (a superseded execution can also be an identical-tree repeat); do not add the rows. "
             "`identical_tree_non_tree_event` is repeats on an identical tree by events whose input is more than the tree "
             "(schedule, repository_dispatch, workflow_dispatch, workflow_run, issues, Dependabot): reported, not counted "
             "avoidable. `stepless_wait_excluded` is the started→completed span of jobs that never started a step "
             "(an environment-approval or queue wait, no runner held): excluded from every total above.\n")
    L.append("## Waste ranked by avoidable minutes\n")
    L.append(f"| rank | row | class | repo | avoidable {W} | measured {W} | disposition |\n|---|---|---|---|---|---|---|")
    for i, r in enumerate(ranked, 1):
        d = r["disposition"] + (f" → {r['route']['to']} ({r['route']['via']})" if r.get("route") else "")
        L.append(f"| {i} | `{r['id']}` | {r['class']} | {r['repo']} | {r.get('avoidable_minutes')} | {r['measure']['value']} | {d} |")
    L.append("\n`dependency_install` and `low_decision_value` rows carry 0 avoidable minutes: the first is a share, "
             "the second lists candidates that are never asserted removable.\n")
    L.append("## Per repository\n")
    L.append(f"| repo | runs | executions | total {W} | identical-tree | org-ci identical-tree | superseded | reruns | install share (steps) | setup share (phase artifacts) |\n|---|---|---|---|---|---|---|---|---|---|")
    for repo, rw in waste["repos"].items():
        ph = phases["repos"].get(repo, {})
        L.append(f"| {repo} | {rw['runs']} | {rw['executions']} | {rw['total_wallclock_min']} | {rw['identical_tree_repeat']['min']} | "
                 f"{rw['identical_tree_repeat']['org_ci_min']} | {rw['superseded']['min']} | {rw['rerun_attempts']['min']} | "
                 f"{rw['dependency_install']['install_share']} | {ph.get('setup_share_of_phase_seconds')} ({ph.get('artifacts', 0)} artifacts) |")
    L.append("\n## Methods\n")
    L.append("- Runs: `GET repos/Quantum-L9/{r}/actions/runs?created=<range>&per_page=100&page=N`, the window split by day and halved again "
             "while a range reports more than 1000 results (the API returns at most 1000 per filtered query).")
    L.append("- Jobs: `GET repos/Quantum-L9/{r}/actions/runs/{id}/jobs?filter=all&per_page=100&page=N`, every attempt. "
             "An execution is one (run id, attempt). Minutes = Σ(job completed_at − started_at) ÷ 60 over jobs that "
             "started at least one step; a job with no started step held no runner and is reported as stepless wait.")
    L.append("- identical_tree_repeat and superseded count only tree-determined executions: events pull_request, "
             "pull_request_target, push, merge_group, and GitHub code-scanning / code-quality analyses.")
    L.append("- superseded: on branches other than `main`, a head sha's move time is the creation time of the first run on the "
             "branch's next head sha. Minutes counted are each job's seconds after that time, plus a cancelled execution's "
             "seconds before it (or all of them when the head never moved).")
    L.append("- rerun_attempts: executions with attempt > 1, split by the previous attempt's conclusion.")
    L.append("- repeated_central_failure: every failed job of an org-ci execution, classified with the shipped "
             "`ops/autonomy/ci_triage.py` `classify_run` and `core_owned` (Cursor-Governance main), through a lane-local "
             "fetch adapter that adds `--allow-escape-sequences` to log reads (see `L2-D-TRIAGE-LOGS`). Central = "
             "`upstream:core`, or `gate_config` that `core_owned` attributes to Quantum-L9/l9-ci-core (REPO_TEST_FULL). "
             "L1 cause ids were not readable at T0.")
    L.append("- dependency_install: job steps named like setup/install/cache/dependency (regex in `waste.json`'s producer, "
             "excluding GitHub's `Set up job`) ÷ job seconds; and, where present, `l9-core-phase-durations-*` artifacts "
             "(`l9.core-phase-durations/v1`) phase `setup` ÷ all phase seconds.")
    L.append("- low_decision_value: a (workflow, job) on pull_request / pull_request_target / merge_group events with at least "
             "20 non-skipped executions and zero failures in the window. Candidate only.")
    L.append("\n## Founder interventions\n")
    fi = [r for r in rows if r["kind"] == "founder_intervention" and r["class"] not in ("attribution", "UNKNOWN")]
    L.append(f"Ranked by count × avoidability. Sources: (b) committed decisions files, (c) operator-account comments; "
             f"(a) session dump PARKED (`L2-F-SESSIONS`).\n")
    L.append("| row | class | avoidable | capability or ruling | ref |\n|---|---|---|---|---|")
    for r in sorted(fi, key=lambda r: (not r["avoidable"], r["id"])):
        L.append(f"| `{r['id']}` | {r['class']} | {'yes' if r['avoidable'] else 'no'} | {r['capability_or_ruling'] or '—'} | {r['ref']} |")
    by_cls = Counter(r["class"] for r in fi)
    L.append(f"\nCounts by class: {dict(sorted(by_cls.items()))}; avoidable: {sum(1 for r in fi if r['avoidable'])} of {len(fi)}.\n")
    L.append(f"Comments: {tc['total']} by the operator account in reached repos; {tc['agent_marked']} carry agent markers, "
             f"{tc['unmarked']} carry none, {tc['merge_line']} are `authorize merge` lines. Agents post under the operator's "
             f"account, so that account is not a Founder-intervention signal (`L2-F-COMMENTS`).\n")
    L.append("## UNKNOWN\n")
    L.append("- Actions data for " + ", ".join(UNREACHED) + ": REST refused (HTTP 403) with read-only attachment; routed to Founder BLOCKERS (proposed).")
    L.append("- Cursor-Governance minutes: 22008 runs listed, jobs not fetched (shared API quota); row `L2-U-Cursor-Governance` PARKED.")
    L.append("- Command-center repository: not identifiable.")
    L.append("- Session-level Founder interventions: awaiting the CTO's session dump.")
    L.append("\n## Validation\n")
    L.append("`tests/campaigns/test_cu_harvest_ledgers.py` (lane L1) was not on main at T0; NOT RUN against this ledger until "
             "L1's schema and test are readable. Full suite NOT RUN (gate).\n")
    (lane / "REPORT.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    sys.exit(main())
