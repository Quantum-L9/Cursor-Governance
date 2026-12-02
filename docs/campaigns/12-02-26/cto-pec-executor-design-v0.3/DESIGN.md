# Converged design (v0.3)

## 1. What stays from v0.2

- One dedicated Hetzner x86-64 Linux executor, used for nothing else (v0.2 D04). Not C1: C1 is the production host of
  the engines and is out of scope for every lane.
- Program Controller owns execution state; PEC is the worker substrate; the worker host interface is the Claude Code
  CLI through the existing `claude-code-direct` provider; DeepSeek is a backend setting, not a new provider (v0.2 D08).
- Workers never publish, merge or deploy. Publication is the governed `make pr`; merge is `stack_safe_merge.py`.
- The auditor stays an independent Claude session.
- Model workers hold no publishing or production credential (v0.2 D13).

## 2. What changes

| # | Change | Why |
| --- | --- | --- |
| C1 | **Pull, not push.** A scheduled workflow on the host's own runner drains a queue of approved plan files on `main`. v0.2's cloud-CTO `workflow_dispatch` becomes an optional manual trigger, not the path. | Runs while Claude sessions sleep. Whether a cloud session can dispatch a workflow through this surface is untested and cannot be probed without dispatching. |
| C2 | **Approving the plan is the grant.** The owner's approval of the pull request that adds a plan file is the authorization for that plan, bound to the file's digest, write paths, budget and expiry. | Today `make campaign <plan.md>` refuses without the operator's own statement for each run; one approval per job makes the owner the bottleneck. This is the one law change the design needs, made at the existing admission seam, not a second authorization engine. Open: HX1. |
| C3 | **The lane flow is the owner's AUDIT-FLOW.** The worker codes to the CTO's spec and publishes one pull request carrying the spec and the code; the Claude auditor audits the code against the spec and adds failing tests to that pull request; a worker fixes the code until they pass, never editing the tests. | Owner decisions AUDIT-FLOW and SPEC-IN-PR (2026-12-02). It replaces this pack's earlier "tests first" proposal, which the owner rejected as inefficient. |
| C4 | **Escalation ladder.** A cap on repair rounds per lane (proposed: two); then the lane goes to a Claude builder and the cost is recorded. | Stops a cheaper model looping overnight on one lane. |
| C5 | **Same-pull-request repair is built before the queue.** v0.2 P4 moves ahead of P3. | `campaign_publish.py` publishes its own `campaign/<id>` branch; repair on the same pull request with auditor tests protected does not exist yet, and it is needed from the first lane. |
| C6 | **Fence the executor from itself.** The host runs from a pinned governance checkout separate from the target worktree; the pin advances only by a merged, audited change; the gates, the law files and the executor are outside hosted write scope. | A worker in Cursor-Governance would otherwise edit the code that governs it. Open: HX3. |
| C7 | **Campaign state in git.** Queue, decisions and receipts live in the repository. | Sessions die and resume; the registry mirror refused every CTO ledger on 2026-12-02 because archived sessions still own the claims. |
| C8 | **Spend limits that stop work.** Per-lane and daily ceilings, a kill switch, one metric: cost per audited, merged lane against the Claude-only baseline. | An unattended loop needs a hard stop. Open: HX5. |
| C9 | **The worker runtime is the repaired Claude Code CLI bootstrap.** The host's worker environment is produced by the one supported CLI entry that lane `CLI-BOOTSTRAP` delivers: governance clone, authority checkout, workspace trust, coding-agent mode ACTIVE by default, and the DeepSeek route from the shared settings template with the key bound from Infisical at start. No wrapper, no key file, no bare `claude`. | The pre-pilot showed a clean container fails closed at the first edit. The owner ruled that the CLI reuses the Claude Code Web bootstrap code and is a coding agent by default. |
| C10 | **Manus is not part of this.** The Manus adapter (the `l9-governance` MCP server deployed on C1, its install and session bootstrap) is a separate, working bootstrap and is not shared with, refactored into or edited by this work. | Owner decision BOOTSTRAP-SEPARATE: "Claude Code cli and Manius have separate bootstraps Because Mani's works and Claude Code cli doesn't." |
| C11 | **The privacy premise is corrected.** v0.2 says the repository becomes private "before deployment to any host". An older release is already deployed on C1 for Manus. The rule that survives: private before the *executor* host receives the governance runtime, a runner or credentials. | Owner statement 2026-12-02. Open facts: HX7. |
| C12 | **A live run is an acceptance gate.** No hosted lane's output is trusted on audit and CI alone where a live rail exists. | On 2026-12-02 EIE's guard passed a full independent audit and 52 checks and was wrong in a way only the live docker rail showed (decision X-CEG-ROWREFUSE). |

## 3. Roles

| Role | Runs on | Does |
| --- | --- | --- |
| Owner | — | Money and accounts, secrets, production, GitHub settings, law, the DeepSeek data decision; approves plans or delegates that inside a budget |
| Master CTO (Claude) | cloud session | Objectives, decisions, plan approval inside the owner's budget (decision OP-DELEGATE; not yet law), merges on ready lines |
| Repo CTO (Claude) | cloud session | Writes lane specs and plan files, reads results, routes audit findings; dispatches no worker by hand in the pull model |
| Worker (Claude Code CLI on DeepSeek) | the executor host | Codes to the spec, publishes through the governed publisher |
| Auditor (Claude) | cloud session | Audits the code against the spec in the pull request; findings are failing tests on that pull request |

## 4. Build order

| Step | What | Depends on | State on 2026-12-02 |
| --- | --- | --- | --- |
| 0 | Lane `CLI-BOOTSTRAP` in Cursor-Governance | — | Assigned as a lane, spec not written, no builder, no pull request; behind the queue and protocol pull requests by the owner's priority |
| 1 | Pre-pilot in a clean container through the repaired entry: one low-risk lane, DeepSeek worker, stopped at local commits | 0, and the owner's start sentence (the invocation gate needs the operator's own words) | First attempt ran outside the governed path and was stopped by the gate; inconclusive |
| 2 | v0.2 P0 read-only discovery, including what breaks when the repository goes private | — | Not started |
| 3 | Law: plan approval as the grant (C2) and the delegation (OP-DELEGATE) | HX1 | Not drafted |
| 4 | Privacy cutover, then the executor host (v0.2 P1) | 2, HX5, HX7 | Owner acts |
| 5 | Same-pull-request repair (v0.2 P4) | 0 | Not started |
| 6 | Queue workflow on the host's runner (replaces v0.2 P3) | 3, 4, 5 | Not started |
| 7 | CTO integration (v0.2 P5), then recovery and cost comparison (v0.2 P6) | 6, and the Cursor-Governance protocol pull requests merged | Not started |

Steps 0 to 2 can run before any purchase. Step 7 edits `governance/cto-mode/MODE.yaml`, `ops/autonomy/cto_mode.py` and
`ops/autonomy/cto_campaign.py`, which open pull requests #1334 and #1324 also touch, so it waits for them.

## 5. What this buys, and what it does not

- **Throughput:** `EXECUTION_CONCURRENCY_POLICY.yaml` enforces 4 active dispatches, 2 mutating, 1 per target lineage.
  That is fewer parallel builders than a Claude swarm in a burst; it runs all day with no session to keep alive.
- **Spend:** builders are most of today's tokens. Claude remains for specs, audits and exceptions. No saving figure is
  claimed: none has been measured.
- **Not solved by this design:** an existing backlog of open pull requests (the worker publishes its own branch until
  step 5 lands); any lane in the gates, the law files or the executor (C6).

## 6. Unproven

1. A DeepSeek-backed worker passing audit at an acceptable repair rate on this codebase.
2. Unattended coding-agent mode binding on a CLI host.
3. `Dockerfile`-level isolation and credential separation on the executor host (v0.2 A-criteria; nothing run).
4. Whether the pull model's scheduled workflow can be restricted to a protected ref and a dedicated runner as v0.2
   requires for its dispatch workflow.
