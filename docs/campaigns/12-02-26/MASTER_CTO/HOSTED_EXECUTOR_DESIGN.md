# Hosted Program Execution: proposed revision of the v0.2 design

Status: design phase. Nothing here is approved, frozen or a grant; nothing was launched. It revises the candidate
pack `docs/campaigns/12-01-26/cto-pec-executor-design-v0.2/` (on pull request 1346), whose locked decisions
stand: a dedicated Hetzner Linux host only (D04), and Cursor-Governance private before anything is installed on
it (D07).

Owner's goal, 2026-12-02: use Program Execution in Cursor-Governance, with DeepSeek inside the Claude Code CLI, to
cut spend and keep production going around the clock.

## What the master found against `main` (0ece061)

1. **Authority is the constraint.** `make campaign <plan.md>` refuses without the operator's own statement
   (`campaign_authority.py`: `explicit_operator_only`, "a flag is not a statement") and an ACTIVE coding-agent
   mode in the workspace. A CTO cannot supply that. One approval per job makes the owner the bottleneck.
2. **The first gain is cost, not speed.** `EXECUTION_CONCURRENCY_POLICY.yaml` enforces 4 active dispatches, 2
   mutating, 1 per target lineage. That is fewer parallel builders than today's swarms; it runs all day.
3. **It cannot take an existing backlog.** `campaign_publish.py` publishes its own `campaign/<id>` branch;
   adopting an open lane pull request, or repairing the same one with auditor tests protected, is not built.
4. **Going private has dependents.** `l9-ci-core`'s `org-ci.yml` and seven workflows in this repository reference
   Cursor-Governance by name, and every cloud session bootstraps by cloning it. Which break is NOT VERIFIED.
5. **Cloud dispatch is unproven.** Whether a cloud CTO can call `workflow_dispatch` through this surface's REST
   proxy is untested and cannot be probed without dispatching.
6. **File collision.** The CTO-integration lane edits `MODE.yaml`, `cto_mode.py` and `cto_campaign.py`, which open
   pull requests 1334, 1324, 1338 and 1341 also touch. Implementation waits for the drain.

## The revision

| #   | Change                                                                                                                                                                                                                      | Why                                                                                                       |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| 1   | **Pull, not push.** A scheduled workflow on the host's runner drains a queue of approved plan files on `main`.                                                                                                              | Runs while CTO sessions sleep; removes the unproven cloud-dispatch dependency.                            |
| 2   | **Approving the plan is the grant.** The approval of the pull request that adds a plan file is the authorization, bound to the file's digest, write paths, budget and expiry.                                              | One approval covers a batch. This is the one law change the design needs, at the existing admission seam. |
| 3   | **Tests first, written by Claude.** The auditor writes failing acceptance tests into the plan before the build; the worker makes them green without touching them; the audit checks the test bytes and reviews the diff. | Makes a cheaper model's work mechanically checkable; spends premium tokens on planning and judging.       |
| 4   | **Escalation ladder.** A cap on repair rounds per lane (proposed: two), then the lane goes to an Opus builder and the cost is recorded.                                                                                     | Stops a cheap model looping all night on one lane.                                                        |
| 5   | **Same-pull-request repair first.** Build it before the dispatch work (the pack's P4 before P3).                                                                                                                            | Repair rounds on the same pull request are needed from the first day.                                     |
| 6   | **Fence the executor from itself.** The host runs from a pinned checkout separate from the target worktree; the pin advances only by a merged, audited change; the gates, the law files and the executor are out of scope. | The worker would otherwise edit the code that governs it.                                                 |
| 7   | **Campaign state in git.** Queue, decisions and receipts live in the repository.                                                                                                                                            | Sessions die and resume; the registry mirror refused the master all sitting.                              |
| 8   | **Spend limits that stop work.** Per-lane and daily ceilings, a kill switch, one metric: cost per audited, merged lane against the Claude-only baseline.                                                                    | An unattended loop needs a hard stop.                                                                     |

Roles: repo CTOs keep designing lanes and keep a Claude auditor; hosted workers replace builders; the master keeps
objectives, decisions and merge directives and dispatches no worker.

## Order

Read-only discovery (pack P0) -> privacy cutover (D07) -> one headless proof lane on the host -> same-PR repair ->
queue workflow -> CTO integration -> recovery and cost comparison.

## Unproven

Whether DeepSeek-backed workers pass audit at an acceptable repair rate on this codebase. Everything else is
engineering.

## Open decisions

| Id  | Question                                                                                                                                                                              | Whose                                 |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- |
| HX1 | Is approving a plan pull request an acceptable standing grant? Under OP-DELEGATE the master approves plans inside an owner-set budget; the law change that makes it real is the owner's. | owner (law)                           |
| HX2 | May Cursor-Governance source be sent to DeepSeek's API at all? Going private and sending the code to an outside provider pull in opposite directions (pack D15).                     | owner                                 |
| HX3 | Which paths are off-limits to hosted workers? Proposed: gates, law files, the executor.                                                                                               | master proposes, owner confirms (law) |
| HX4 | A cheap pre-pilot in a cloud container, stopped at local commits, before the host is bought? It tests worker quality, not isolation; DeepSeek key and egress there are NOT CHECKED.  | master                                |
| HX5 | Host size, spend ceilings, provider model version (pack D05, D17).                                                                                                                    | owner                                 |
| HX6 | Run read-only discovery during the Cursor-Governance drain, or after it?                                                                                                              | master                                |
