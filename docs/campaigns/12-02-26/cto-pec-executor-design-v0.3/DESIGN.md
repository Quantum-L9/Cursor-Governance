# Proposed design (v0.3)

Every row marked C is a proposal by the master CTO unless it cites an owner decision. Grades of evidence are in
[EVIDENCE.md](EVIDENCE.md).

## 1. What stays from v0.2

- One dedicated Hetzner x86-64 Linux executor, used for nothing else (v0.2 D04, owner-locked). Not C1.
- Program Controller owns execution state; PEC is the worker substrate; the worker host interface is the Claude Code
  CLI through the existing `claude-code-direct` provider; DeepSeek is a backend setting, not a new provider (v0.2 D08).
- A worker never pushes, opens a pull request, merges or deploys. The trusted controller publishes through the
  governed publisher (`make pr`), as v0.2 D10 has it; merge is `stack_safe_merge.py`.
- The auditor stays an independent Claude session.
- Model workers hold no publishing or production credential (v0.2 D13, still a proposal there).

## 2. What changes

| # | Change | Why |
| --- | --- | --- |
| C1 | **Pull, not push.** A scheduled workflow on the host's own runner drains a queue of approved plan files on `main`. v0.2's dispatch by a cloud CTO becomes an optional manual trigger, not the path. | Runs while Claude sessions sleep. Whether a cloud session can dispatch a workflow through this surface is untested and cannot be probed without dispatching. |
| C2 | **Approving the plan is the grant.** The approval of the pull request that adds a plan file is the authorization for that plan, bound to the file's digest, write paths, budget and expiry. Whose approval counts is open (HX1, HX9). | Today `make campaign <plan.md>` refuses without the operator's own statement for each run; one approval per job makes the owner the bottleneck. It is a law change at the existing admission seam, not a second authorization engine. Other law-class changes this design leans on are listed in section 4, step 3. |
| C3 | **The lane flow is the owner's AUDIT-FLOW.** The worker codes to the CTO's spec; one pull request carries the spec and the code; the Claude auditor audits the code against the spec and adds failing tests to that pull request; a worker fixes the code until they pass, never editing the tests. | Owner decisions AUDIT-FLOW and SPEC-IN-PR (2026-12-02). It replaces the "tests first" proposal in the master's first revision (`../MASTER_CTO/HOSTED_EXECUTOR_DESIGN.md` before this pack), which the owner rejected as inefficient. |
| C4 | **Escalation ladder.** A cap on repair rounds per lane (proposed: two); then the lane goes to a Claude builder and the cost is recorded. | Stops a cheaper model looping overnight on one lane. |
| C5 | **Same-pull-request repair is built before the queue.** v0.2 leaves its P3 (dispatch) and P4 (publication and exact-head remediation) unordered: both depend on P1 and P2. v0.3 builds P4 first. | `campaign_publish.py` publishes its own `campaign/<id>` branch; repair on the same pull request with auditor tests protected does not exist yet, and it is needed from the first lane. |
| C6 | **Fence the executor from itself.** The host runs from a pinned governance checkout separate from the target worktree; the pin advances only by a merged, audited change; the gates, the law files and the executor are outside hosted write scope. | A worker in Cursor-Governance would otherwise edit the code that governs it. HX3 answered 2026-12-03: as proposed. |
| C7 | **Campaign state in git.** Queue, decisions and receipts live in the repository. | Sessions die and resume; on 2026-12-02 the master's decision ledger could not mirror to the campaign registry (EVIDENCE section 3) and the four repo CTOs reported the same refusal (section 6). |
| C8 | **Spend limits that stop work.** Per-lane and daily ceilings, a kill switch, one metric: cost per audited, merged lane against the Claude-only baseline. | An unattended loop needs a hard stop. HX5 answered: no ceiling for now; C8 stays proposed. |
| C9 | **The worker runtime is the repaired Claude Code CLI bootstrap.** The host's worker environment is produced by the one supported CLI entry that lane `CLI-BOOTSTRAP` is to deliver: governance clone (`environment/agents/adapters/claude-code/cli/bootstrap.sh`, clone-if-absent, never reset), the shared installer, and the authority checkout. The DeepSeek route is a host-local route file (`L9_PE_INFERENCE_ROUTE`, `peer_execution/inference_route.py`) whose key is bound from Infisical into each worker's environment only (DEEPSEEK-KEY); not the settings template. Workspace trust needs no code: workers carry `--allowedTools` per run. No wrapper, no key file, no bare `claude`. The CLI matches Web: read-only host binding, coding-agent mode opt-in (HX8, answered 2026-12-03). | In the one pre-pilot attempt, made outside the governed path, a clean container failed closed at the first edit. The owner directed that the CLI reuse the Claude Code Web bootstrap code and be a coding agent by default (decision CLI-BOOTSTRAP). |
| C10 | **Manus is not part of this.** The Manus adapter (the `l9-governance` MCP server, its install and session bootstrap) is a separate bootstrap that the owner reports works; it is not shared with, refactored into or edited by this work. | Owner decision BOOTSTRAP-SEPARATE: "Claude Code cli and Manius have separate bootstraps Because Mani's works and Claude Code cli doesn't." |
| C11 | **One v0.2 sentence is corrected.** v0.2 OPERATOR_INTENT says the repository becomes private "before deployment to any host". The owner reports an older release already deployed on C1 for Manus. v0.2 D07 and ARCHITECTURE were already scoped to the Hetzner host and stand as written. | Owner statement 2026-12-02, not checked by the master. Open facts: HX7. |
| C12 | **A live run is an acceptance gate.** No hosted lane's output is trusted on audit and CI alone where a live rail exists. | On 2026-12-02 EIE pull request #473 merged with a posted audit PASS and 52 passing checks, and the live docker rail then showed it could not create a new Facility on CEG (EVIDENCE section 6; master ruling X-CEG-ROWREFUSE). |

## 3. Roles

| Role | Runs on | Does |
| --- | --- | --- |
| Owner | — | Money and accounts, secrets, production, GitHub settings, law, the DeepSeek data decision; approves plans |
| Master CTO (Claude) | cloud session | Objectives and decisions under the split recorded as OP-DELEGATE (not yet law); merges on ready lines; approves plans inside the owner's budget only if the owner decides HX9 that way |
| Repo CTO (Claude) | cloud session | Writes lane specs and plan files, reads results, routes audit findings; dispatches no worker by hand in the pull model |
| Worker (Claude Code CLI on DeepSeek) | the executor host | Codes to the spec; the controller publishes for it |
| Auditor (Claude) | cloud session | Audits the code against the spec in the pull request; findings are failing tests on that pull request |

## 4. Build order

| Step | What | Depends on | State on 2026-12-02 |
| --- | --- | --- | --- |
| 0 | Lane `CLI-BOOTSTRAP` in Cursor-Governance | None (HX8 answered: match Web) | Built on branch: CLI caller and PE inference route, with their unit coverage |
| 1 | Pre-pilot in a clean container through the repaired entry: one low-risk lane, DeepSeek worker, stopped at local commits. C12 applies from here on. | 0, and the owner's start sentence, which is also the go-ahead to send that lane's source to DeepSeek | First attempt ran outside the governed path and was stopped by the gate; inconclusive |
| 2 | v0.2 P0 read-only discovery, including what breaks when the repository goes private | The Cursor-Governance queue and protocol pull requests merged (master's choice, HX6) | Not started |
| 3 | Law: plan approval as the grant (C2); the delegation (OP-DELEGATE); The pull-request-sprawl section is already being drafted in its own lane. | HX1, HX9 | Not drafted |
| 4 | Privacy cutover, then the executor host (v0.2 P1) | 2, HX2, HX5, HX7 | Owner acts |
| 5 | Same-pull-request repair (v0.2 P4) | 0. v0.2 has P4 depend on P1 and P2; v0.3 proposes building it against the container runtime from step 0 first, and it moves after step 4 if it turns out to need the host | Not started |
| 6 | Queue workflow on the host's runner (replaces v0.2 P3), built with the repair cap (C4), the write fence (C6), state in git (C7) and the spend limits (C8) | 3, 4, 5, HX2, HX3 | Not started |
| 7 | CTO integration (v0.2 P5), then recovery and cost comparison (v0.2 P6) | 6, and the Cursor-Governance protocol pull requests merged | Not started |

Steps 0 to 2 can run before any purchase. v0.2 P5 names `governance/cto-mode/MODE.yaml`, `ops/autonomy/cto_mode.py`,
`ops/autonomy/cto_campaign.py` and `ops/autonomy/cto_claims.py` as its anchors; open pull request #1334 touches
`MODE.yaml` and #1324 touches `cto_mode.py`, so step 7 waits for them.

## 5. What this buys, and what it does not

- **Throughput:** `EXECUTION_CONCURRENCY_POLICY.yaml` enforces 4 active dispatches, 2 mutating, 1 per target lineage.
  That is fewer parallel builders than a Claude swarm in a burst; it runs all day with no session to keep alive.
- **Spend:** the expectation, not measured, is that builders are the largest share of today's tokens. Claude remains
  for specs, audits and exceptions. No saving figure is claimed.
- **Not solved by this design:** an existing backlog of open pull requests (the publisher pushes its own
  `campaign/<id>` branch until step 5 lands); any lane in the gates, the law files or the executor (C6).

## 6. Unproven

1. A DeepSeek-backed worker passing audit at an acceptable repair rate on this codebase.
2. Unattended coding-agent mode binding on a CLI host.
3. Worker isolation and credential separation on the executor host (v0.2 A08, A09, D13; nothing run).
4. Whether the pull model's scheduled workflow can be restricted to a protected ref and a dedicated runner as v0.2
   requires for its dispatch workflow.
