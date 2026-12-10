# **Memory activation — complete the common agent runtime, not the individual skills**

## Status at 2026-12-10 (campaign mem-conv-12-10)

Each fact verified on 2026-12-10 over `gh api` and `curl` (lane MEM-DOCS-NARROW,
[`../../mem-conv-12-10/lanes/MEM-DOCS-NARROW.md`](../../mem-conv-12-10/lanes/MEM-DOCS-NARROW.md)).

### DONE

| Item | Evidence |
|---|---|
| Memory 3.4.7 tagged | annotated tag `v3.4.7` (object `158415b4`, 2026-12-10T00:56:10Z) → `f7e3df4fdf0b1b02b550d07cfec3fa0eac9b0347` |
| 3.4.7 admission receipt | [l9-graphiti-memory#316](https://github.com/Quantum-L9/l9-graphiti-memory/pull/316), merged 2026-12-10T00:48:28Z as `65eae883` (`docs/receipts/l9-memory-release-3.4.7.md`) |
| PyPI publish | l9-graphiti-memory `publish.yml` run [48491482546](https://github.com/Quantum-L9/l9-graphiti-memory/actions/runs/48491482546) on `v3.4.7`, success |
| GitHub Release v3.4.7 | `release.yml` run [48609663167](https://github.com/Quantum-L9/l9-graphiti-memory/actions/runs/48609663167), success; release published 2026-12-10T17:54:18Z by `github-actions[bot]` with three assets (wheel, sdist, `SHA256SUMS`) |
| Release container | `release-container.yml` run [48609983398](https://github.com/Quantum-L9/l9-graphiti-memory/actions/runs/48609983398) on `v3.4.7`, success |
| Production deploy | Quantum-L9/l9-deploy `deploy-dispatch.yml` run [48622463207](https://github.com/Quantum-L9/l9-deploy/actions/runs/48622463207) (validate, authorize, deploy: success); its deployment receipt `sha256:75c98de0…` records `environment: production`, `source_commit_sha: f7e3df4fdf0b1b02b550d07cfec3fa0eac9b0347`, `status: PASS` |
| Live service | `GET https://memory.quantumaipartners.com/readyz` at 2026-12-10T19:44:18Z: `status: complete`, `package_version: 3.4.7`, schema `2.2.0`, store `postgres` healthy, graph enabled, healthy and ready |
| Corpus projection | [l9-graphiti-memory#317](https://github.com/Quantum-L9/l9-graphiti-memory/pull/317), merged as `9fb992c2`: canonical repository corpus projected to `.github` authority `55eb7aadb9b0` |
| Release-runner onboarding | [l9-graphiti-memory#315](https://github.com/Quantum-L9/l9-graphiti-memory/pull/315), merged as `383efa4b`, with the `CHANGELOG.md` 3.4.7 section |

### IN FLIGHT

| Step | Lane | State |
|---|---|---|
| Cursor-Governance pin 3.4.5 → 3.4.7 | MEM-REBIND-347 | No pull request open at the time of writing; `ops/config/memory-binding.json` on main still reads `expected_package_version: 3.4.5` |

### REMAINING (Convergence-Day order)

| Step | Owner | Blocker |
|---|---|---|
| (a) Effective grants, 62 read / 60 write: **UNKNOWN** | operator (CNV-6) | needs an authenticated `memory.health` / capabilities read through the L9-Memory connector |
| (b) Hook qualification canaries S5, S7, P5, P6 | lane MEM-HOOK-CANARY | starts after the MEM-REBIND-347 rebind |
| (b) Cursor SessionEnd canary | not assigned in mem-conv-12-10 | GAP: no Cursor surface in this campaign |
| (b) Operator records S8, P7 | operator | — |
| (c) Activate qualified surfaces one at a time | not assigned in mem-conv-12-10 | needs (b) and the operator records |
| (d) Retrieval reaches cognition | not assigned in mem-conv-12-10 | needs the L9-Memory connector (CNV-6) in a freshly launched session |
| (e) One cross-agent handoff by record id | not assigned in mem-conv-12-10 | needs the L9-Memory connector (CNV-6) in a freshly launched session |
| (f) MEM-GQ1 phase 2 (C1 `l9_graph_reader`) | operator | — |

Everything below is the original briefing as merged in #1848 (`915e7360`), kept for provenance; where a claim no
longer holds, a dated blockquote under its heading says so.

---

You're right. My earlier recommendation to integrate Memory into GAR, Coding Agent and Auditor individually was at the wrong architectural layer.

The repository already contains the common mechanism. More importantly, I found an explicit operator decision in the canonical law that defines your intended end state almost exactly:

> "memory reads and writes must be frictionless and 90% + of the time triggered with a hook not manually written"

That is recorded in `CANONICAL_LAW.md` §8.12, dated November 17, 2026.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



The unfinished work is not designing specialist memory integration. It is **qualifying and activating the existing agent-wide memory lifecycle**.

## **1. Confirmed: Memory 3.4.7 is released**

> **Correction (2026-12-10):** when this was written, the v3.4.7 tag existed but no GitHub Release did: the two
> files shown on the tag's page were GitHub's automatic source archives. The GitHub Release was created by
> `release.yml` run 48609663167 and published 2026-12-10T17:54:18Z, with three assets (wheel, sdist,
> `SHA256SUMS`). PyPI publication was `publish.yml` run 48491482546. 3.4.7 has since been deployed to production
> (l9-deploy run 48622463207, source `f7e3df4f`), and live `/readyz` reports `package_version: 3.4.7`.

The [v3.4.7 release](https://github.com/Quantum-L9/l9-graphiti-memory/releases/tag/v3.4.7?utm_source=chatgpt.com) was published on December 10.

| Release property            | Verified repository record                 |
| --------------------------- | ------------------------------------------ |
| Version                     | 3.4.7                                      |
| Admitted source             | `f7e3df4fdf0b1b02b550d07cfec3fa0eac9b0347` |
| Memory schema               | 2.2.0                                      |
| Control-plane contract      | `memory-control-plane/v1` — unchanged      |
| Admission policy            | `memory-admission/v4` — unchanged          |
| Targeted qualification      | 406 passed, 26 PostgreSQL-gated skips      |
| Offline preflight           | 25/25 passed                               |
| Live GRAPH-ON qualification | Not claimed                                |

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1

This release is particularly relevant to agent cognition. It corrects six read-path issues, including deterministic legacy-record conversion, isolation of unreadable rows, pagination beyond refused records and accurate `PARTIAL` results when the search candidate window is truncated.

That last correction matters enormously for autonomous agents: **an incomplete search returning nothing must not be interpreted as proof that no relevant memory exists.**

Once you deploy 3.4.7 to C1, the remaining campaign should qualify the actual hosted deployment and consumer binding, then activate the common agent lifecycle. Package publication, deployment and consumer activation remain three distinct events.

## **2. The actual integration seam is already upstream of every skill**

These are the two most important artifacts I found:

- [`rules/03-graphiti-memory.mdc`](https://github.com/Quantum-L9/Cursor-Governance/blob/main/rules/03-graphiti-memory.mdc?utm_source=chatgpt.com)
- [`rules/87-cursor-memory-kernel.mdc`](https://github.com/Quantum-L9/Cursor-Governance/blob/main/rules/87-cursor-memory-kernel.mdc?utm_source=chatgpt.com)

Both are version 1.6.0, globally scoped, always active rules. Both already define agent-wide memory behavior.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



And the existing [`claude_projection.py`](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/scripts/claude_projection.py?utm_source=chatgpt.com) reconciles canonical rules, skills, commands, settings, hooks and MCP configuration during both Setup and SessionStart.

It produces a structured `l9.claude-projection.v1` receipt. It also protects account-level projections from being redirected to an unmerged worktree.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



**That is the inheritance mechanism.** We should complete it, not add Memory instructions to every specialist's `SKILL.md`.

**Cursor-Governance canonical runtime**

Rules 03/87 · Memory skill · Canonical law · Hook envelopes

**Existing Setup + SessionStart projection**

Rules · MCP tools · hooks · identity · runtime binding

GAR

Coder

Auditor

CTO

**Shared agent memory capability**

Automatic lifecycle + explicit agent operations

**Canonical MemoryService — C1**

No specialist-specific memory adapters. No specialist-specific memory doctrine. No CTO-managed memory gateway.

## **3. You already built two complementary memory lanes**

The existing architecture is considerably more mature than a conventional memory MCP integration.

**Agent lane**

Semantic judgment and immediate collaboration

Agent identifies useful knowledge

Canonical write-contract builder

memory.write_agent

Immediately retrievable admitted record

No CTO approval, PR, session close or governance receipt required.

**Hook lane**

Deterministic lifecycle automation

Qualified lifecycle event

Bounded hook envelope

MemoryControlPlaneClient

Hosted receipt or explicitly owed record

No operator approval for each invocation. Restricted machine principal.

Both lanes terminate at the same `MemoryService`.

The agent lane is deliberately protected against interposition by Cursor-Governance. The hook lane has bounded operations, namespaces, record classes, record counts, byte limits and provenance requirements.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



The division is exactly right:

**Hooks capture deterministic events. Agents contribute semantic intelligence. MemoryService owns admission, retrieval and persistence.**

## **4. The agent write contract is already reusable**

The existing [`ops/memory/AGENT_WRITE_CONTRACT.md`](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/memory/AGENT_WRITE_CONTRACT.md?utm_source=chatgpt.com) and `agent_write.py` define a single argument builder shared by agents.

It already supports:

| Existing field                   | Swarm leverage                        |
| -------------------------------- | ------------------------------------- |
| `namespace`                      | Repository-scoped shared intelligence |
| `memory_class`                   | Canonical classification of knowledge |
| `idempotency_key`                | Duplicate-write suppression           |
| `source_id`                      | PR, commit, ADR or file evidence      |
| `subject`, `predicate`, `object` | Explicit semantic relationships       |
| `references`                     | Connect supporting records            |
| `supersedes`                     | Version architectural understanding   |
| `confidence`                     | Express epistemic uncertainty         |
| `valid_from`, `valid_to`         | Temporal applicability                |
| `task_signature`                 | Conflict-sensitive governed writes    |

The class vocabulary is resolved from the bound Memory package rather than copied into Cursor-Governance. Agents cannot set their own consent or source-trust classification.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



This means the ordinary GAR clarification, Coding Agent discovery and Auditor finding can already use the same record contract.

There is no justification for a new `swarm-memory` schema.

One qualification requirement remains: an evidence reference in a memory record must resolve to genuine session, commission and subject evidence when used for consequential decisions. The existing identity resolver distinguishes actors and surfaces, but explicitly states that role registry entries are not actors.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



That is correct. GAR, Coding Agent and Auditor should not become invented Memory actors simply because they are commissioned specialist roles.

# **5. The shared memory cognition rules already exist**

This is where I think most of your intended architecture has already been expressed.

Rule 87 contains mandatory behavioral triggers that apply independently of what skill the agent is executing.

| Existing trigger                    | Required agent behavior                                           |
| ----------------------------------- | ----------------------------------------------------------------- |
| Task requires prior context         | Hydrate relevant memory                                           |
| Operator corrects an agent          | Extract the lesson, deduplicate and write it immediately          |
| Agent encounters an error           | Search memory before debugging from scratch                       |
| Agent discovers a solution          | Preserve the reusable solution                                    |
| Agent establishes durable knowledge | Write an atomic, classified memory                                |
| Concurrent writers may conflict     | Use the governed write lane                                       |
| Session reaches completion          | Preserve continuation through the lifecycle                       |
| Agent resumes work                  | Retrieve canonical continuation; reconcile with current Git state |

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2

That is effectively an **agent cognition contract**, independent of the agent's specialization.

GAR does not need a GAR memory policy. Auditor does not need an Auditor memory policy. They already inherit the common policy that tells an agent when knowledge is worth retrieving or retaining.

The issue is that behavioral instructions alone do not guarantee the agent will actually use Memory consistently.

That is precisely where your automatic lifecycle infrastructure becomes important.

# **6. What is built but deliberately switched off**

I found your existing [Memory Hook Write Qualification Plan](https://github.com/Quantum-L9/Cursor-Governance/blob/main/docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md?utm_source=chatgpt.com).

This is the campaign we should finish.

| Existing switch                | Controls                                                                                    | Default |
| ------------------------------ | ------------------------------------------------------------------------------------------- | ------- |
| `L9_PLAN_MEMORY_PREFETCH`      | Automatic planning-context retrieval                                                        | Off     |
| `L9_MEMORY_WRITE_GATES`        | Cursor subagent prefetch and associated hydration-gate behavior                             | Off     |
| `L9_MEMORY_SESSION_END_WRITES` | Automatic session close and continuation persistence                                        | Off     |
| `L9_MEMORY_PR_PUBLISH_WRITES`  | PR publication, post-publication close, governance handoff and Stop-hook hosted relay drain | Off     |
| `L9_MEMORY_PE_INGEST_WRITES`   | Program Execution / subagent-generated-data memory ingestion                                | Off     |

The automatic reads were explicitly disabled by [PR #1621](https://github.com/Quantum-L9/Cursor-Governance/pull/1621?utm_source=chatgpt.com), merged December 8. The write paths were subsequently brought under the qualification switches, including the MEM-G12 additions.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+3



The architecture has deliberately separated **implementation readiness from activation authorization**.

You can complete qualification, authorize each surface once and activate it centrally. Agents should never require individual approval for ordinary qualified hook operations.

## **The current activation gap**

> **Correction (2026-12-10):** the hosted deployment now runs 3.4.7 (l9-deploy run 48622463207; live `/readyz`
> `package_version: 3.4.7`, store and graph healthy). Live read/write behaviour through the hook and agent lanes
> is still **UNVERIFIED** (REMAINING (a), (b), (d) and (e) in the Status section).

Canonical MemoryService

Established

Common agent memory doctrine

Established

Canonical write contract

Established

Standard runtime projection

Established

Hosted machine hook principal

Implemented

Automatic read/write hooks

Implemented; default off

Live deployment qualification

Outstanding

Universal task-context delivery

Incomplete

Swarm end-to-end memory use

Not demonstrated

Assessment of the inspected source and qualification records, not a live deployment test.

You are considerably closer than I originally assessed.

But activating the existing switches alone would not yet give you the complete memory-native CTO swarm.

There is one important missing seam.

# **7. The real remaining problem: retrieval is not cognition**

I traced the actual implementations of both automatic read hooks.

### `ops/hooks/plan_memory_prefetch.py`

This is already a fairly sophisticated bounded retrieval mechanism.

It resolves the current task, invokes canonical hydration, optionally retrieves additional search context, obtains conflicts and records a structured receipt at:

```
.l9/memory/plan-prefetch.json
```

However, there are two limitations for the swarm:

- Its planning-skill selection recognizes `l9-plan` and `l9-plan-simple`.
- In hook mode, it emits `{"continue": true}` rather than injecting the retrieved context into the agent.

The memory content is persisted in the receipt, but its existence does not establish that an agent actually consumed it.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2



### `ops/hooks/graphiti-prefetch.sh`

This is the existing Cursor subagent prefetch path.

It compiles the canonical session hydration packet, writes local state and discards stdout and stderr. It is coupled to the `L9_MEMORY_WRITE_GATES` opt-in.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



Again, that establishes prefetch machinery—not universal delivery of relevant context to a specialist's cognition.

### **Claude Code SessionStart**

The current canonical law explicitly preserves SessionStart as health-only. It performs no task hydration, search or resume-context injection.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



I would preserve that decision.

**SessionStart is too early to perform high-quality task retrieval anyway.** At that point, the system may not yet know the specialist's exact assignment, subject revision or architectural concern.

The correct trigger is task assignment.

**Existing partial seam**

Hook fires

Memory retrieved

Receipt persisted

Actual agent consumption not established

**Completed common seam**

Task assigned

Relevant memory retrieved

Delivered to agent context

Retrieval and consumption traceable

I would complete the existing prefetch and context-delivery mechanism at the common task lifecycle boundary.

Not in GAR. Not in Coding Agent. Not in Auditor.

In the infrastructure that launches or assigns work to an agent.

# **8. Complete the universal agent lifecycle**

This is the architecture I would converge on.

1

**Setup**

Project the shared rules, tools, hooks and runtime binding.

2

**SessionStart**

Report health. Resolve environment and identity.

3

**Task assignment**

Retrieve bounded, task-relevant canonical memory.

4

**Context delivery**

Make the retrieved intelligence available to the actual agent.

5

**Execution**

Agent explicitly searches when uncertainty or errors arise.

6

**Discovery**

Agent writes valuable knowledge through the direct agent lane.

7

**Publication**

Qualified hook captures deterministic contribution evidence.

8

**Completion**

Qualified hook preserves continuation and outstanding context.

9

**Next assignment**

The next agent benefits from previously retained intelligence.

The highlighted assignment and context-delivery boundaries are the principal additions I would evaluate.

Everything else has an existing owner and substantial implementation.

### **One mechanism, different task context**

The mechanism does not need to know how GAR or an Auditor reasons.

It simply receives the task's existing coordinates.

```
# Illustrative inputs to the existing prefetch mechanism,
# not a proposed new memory record schema.

task:
  objective: assigned-objective
  repository: Quantum-L9/example
  subject_ref: exact-revision-or-artifact
  relevant_topics: []
  read_namespace_hints: []
  token_budget: bounded
```

MemoryService owns relevance and retrieval. Cursor-Governance owns delivering that result through the agent's native execution surface.

The specialist owns what it does with the intelligence.

I would also avoid tying automatic task hydration to `L9_MEMORY_WRITE_GATES`. Retrieval should not accidentally activate repository-mutation restrictions. The current law explicitly separates these concerns.

# **9. The hosted carrier architecture solves the approval friction**

Your existing [hosted hook carrier](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/memory/hook_carrier.py?utm_source=chatgpt.com) is a substantial piece of the solution.

The carrier resolver already supports:

| Carrier  | Behavior                                                             |
| -------- | -------------------------------------------------------------------- |
| `hosted` | Authenticated machine-principal delivery to the shared MemoryService |
| `relay`  | Durable local outbox pending delivery to the hosted service          |
| `local`  | Local bound Memory runtime                                           |

It uses the existing secrets capability-binding infrastructure and refuses unknown carrier configurations rather than silently guessing.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



There is also an existing token-quota optimization: ordinary hook writes can be batched, with closing surfaces sending immediately and draining their workspace's owed entries.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



That architecture is useful, but there is a distinction that matters to the swarm.

## **Immediate handoffs versus eventual persistence**

| Operation                                   | Appropriate path                                             |
| ------------------------------------------- | ------------------------------------------------------------ |
| GAR disposition needed by a blocked builder | Direct agent write                                           |
| Auditor finding needed immediately          | Direct agent write plus verification artifact where required |
| Ordinary PR publication record              | Batched hook write                                           |
| Governance-friction observation             | Qualified hook write                                         |
| Session continuation                        | Qualified close                                              |
| Reusable PEC worker discovery               | Existing generated-data delivery                             |

An immediate dependency must not wait for an eventual hook flush.

A `RELAYED` result means the record is owed, not committed. The receiving agent must not be told that the handoff is available until the canonical record exists.

For general automatic retrieval, I would additionally qualify that the bound CLI and hosted transport actually read the same canonical store used by the agent's native MCP connector. The source routes hydration and search through the bound CLI, while hosted write delivery has its own carrier machinery.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2



A successful local read from a different store is not successful swarm hydration.

# **10. Another important discovery: your PEC memory seam is already built**

The existing:

[`environment/agents/generated-data/adapters/ingest_memory_candidate.py`](https://github.com/Quantum-L9/Cursor-Governance/blob/main/environment/agents/generated-data/adapters/ingest_memory_candidate.py?utm_source=chatgpt.com)

provides a memory-delivery path for Program Execution and subagent-generated data.

Its envelope permits insights, procedural knowledge, decisions and observations.

When `L9_MEMORY_PE_INGEST_WRITES` is off, ingestion reports a deferred outcome so the delivery worker keeps the candidate owed.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+1



This is especially valuable for your CTO-PEC architecture.

**Claude Code agents**

Native agent memory tools + lifecycle hooks

**PEC workers**

Existing worker context and generated-data delivery

**Common memory contract**

**MemoryService**

PEC does not need to impersonate Claude Code or depend on its account-managed MCP connector.

The appropriate requirement is equivalent memory capability and provenance through its existing authorized execution substrate.

The remaining task is to verify the complete round trip:

PEC worker receives relevant intelligence → performs authorized work → emits reusable knowledge → existing delivery mechanism admits it → another agent retrieves it.

# **11. Do not accidentally resurrect local memory cognition**

This is a boundary that became even clearer yesterday.

On December 9, [MEM-G6 #1791](https://github.com/Quantum-L9/Cursor-Governance/pull/1791?utm_source=chatgpt.com) and [MEM23 #1800](https://github.com/Quantum-L9/Cursor-Governance/pull/1800?utm_source=chatgpt.com) established that hook principals cannot invoke `distill` or `phase_lock`.

Canonical Law §8.19 now explicitly records that restriction. The session-end hook preserves continuation, but reports distillation as skipped.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



This means there are two different automation objectives:

**Automatic lifecycle persistence:** already substantially implemented through qualified hook events.

**Automatic discovery of durable semantic knowledge:** must remain with the agent or an authorized MemoryService-owned cognition mechanism.

Do not build a local LLM distiller inside Cursor-Governance to compensate. Do not give hooks the agent's credentials. Do not extract architecture decisions by blindly scraping transcripts.

The 90% automation objective should be achieved by making the common lifecycle capture everything it can establish deterministically, while making the remaining semantic writes a natural, low-friction part of agent cognition.

That percentage is an intended operational target, not a measured result today.

# **12. Remaining defects and qualification requirements**

> **Status (2026-12-10), one line per row of the table below:**
>
> - **Consumer release binding — in flight.** Lane MEM-REBIND-347. No pull request was open at the time of writing,
>   and `ops/config/memory-binding.json` on main still reads 3.4.5.
> - **Hosted deployment — deployment resolved; live read/write still open.** Production runs 3.4.7 (l9-deploy run
>   48622463207, receipt source `f7e3df4f`, `/readyz` 3.4.7). Live read/write behaviour is **UNVERIFIED**
>   (REMAINING (a), (d) and (e); operator item CNV-6).
> - **Hosted namespace authorization — still open.** l9-graphiti-memory#269 is open. The derived grant was applied
>   by #314 and redeployed with 3.4.7, but whether it is effective is **UNVERIFIED** (REMAINING (a), owner operator,
>   CNV-6).
> - **Retrieval correctness — package fix shipped; consumer proof open.** 3.4.7 carries #298 as amended by #309
>   (a truncated window that found nothing is `PARTIAL`). Proof that consumers never read partial or refused
>   results as absence is REMAINING (d), owner not assigned in mem-conv-12-10.
> - **Store correspondence — still open.** REMAINING (d) and (e), which need the L9-Memory connector (CNV-6) in a
>   freshly launched session.
> - **Context delivery — still open.** Claude Code is REMAINING (d). PEC is outside mem-conv-12-10 (operator
>   mandate NO PEC).
> - **Session provenance — still open.** No resolution found. Owner: not assigned in mem-conv-12-10.
> - **Automatic hook qualification — still open.** REMAINING (b), lane MEM-HOOK-CANARY after the rebind, and
>   operator records S8 and P7, then REMAINING (c).
> - **Documentation convergence — partly addressed.** These two documents were narrowed by lane MEM-DOCS-NARROW.
>   Retiring the stale SessionStart-hydration and hook-distillation instructions elsewhere is not assigned in
>   mem-conv-12-10.
> - **Reuse measurement — still open.** 3.4.7 ships the offline report tool `tools/assurance/reuse_value_report.py`
>   (#297, not in the wheel). Qualification is not assigned in mem-conv-12-10.

Here is where I would concentrate the actual work after you push 3.4.7 to C1.

| Priority | Concern                        | Required action                                                                 |
| -------- | ------------------------------ | ------------------------------------------------------------------------------- |
| P0       | Consumer release binding       | Rebind Cursor-Governance from 3.4.5 to admitted 3.4.7                           |
| P0       | Hosted deployment              | Verify the C1 runtime identity and live read/write behavior                     |
| P0       | Hosted namespace authorization | Verify the resolution of Memory issue #269                                      |
| P0       | Retrieval correctness          | Prove partial and refused results are never interpreted as absence              |
| P0       | Store correspondence           | Prove agent and automatic retrieval operate against the intended hosted store   |
| P0       | Context delivery               | Complete common task-scoped delivery for Claude Code and PEC                    |
| P0       | Session provenance             | Correlate consequential memory records with existing verified agent commissions |
| P0       | Automatic hook qualification   | Complete the existing evidence rows and activate authorized switches            |
| P1       | Documentation convergence      | Retire stale SessionStart hydration and hook-distillation instructions          |
| P1       | Reuse measurement              | Qualify evidence-backed memory influence and benefit tracking                   |

The current [memory-binding.json](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/config/memory-binding.json?utm_source=chatgpt.com) still selects 3.4.5 and contains its release-specific wheel and source coordinates. It also contains historical bounded-hook distillation declarations that need reconciliation with the newer prohibition.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



The existing cross-repository lifecycle proof workflow should establish the new binding. Do not manually install an unbound version in agents' environments.

### **Some qualification-plan items are already outdated**

For example, the plan lists MEM-G5 namespace-bound candidate ingestion as open, but [PR #1633](https://github.com/Quantum-L9/Cursor-Governance/pull/1633?utm_source=chatgpt.com) was merged on December 8.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



Recompute the existing plan's evidence matrix against current revisions.

Do not create another parallel memory campaign and duplicate the work already completed.

# **13. What this means for the CTO-swarm campaign**

We should amend our earlier architectural scope in one very specific way.

**Remove individual specialist Memory integration from the GAR, Coding Agent and Auditor workstreams.**

Replace it with one shared upstream dependency in Cursor-Governance.

| Component     | Memory responsibility                                                |
| ------------- | -------------------------------------------------------------------- |
| GAR           | Inherits common agent memory capability                              |
| Coding Agent  | Inherits common agent memory capability                              |
| Auditor       | Inherits common agent memory capability                              |
| CTO           | Inherits common agent memory capability                              |
| PEC           | Realizes the same capability through its existing worker lifecycle   |
| Agent runtime | Owns common retrieval delivery, lifecycle integration and provenance |
| MemoryService | Owns canonical knowledge persistence and retrieval                   |

The specialist profiles need no additional memory methodology. They may naturally supply their assignment's topics and artifact references through their existing execution contracts.

The CTO may commission a GAR question with a memory reference, but does not need to reconstruct the technical handoff.

The existing assignment and notification machinery carries the reference. Memory carries the knowledge.

# **14. Exact complementary scope I would add**

**Proposed title:** `feat(memory): complete common agent memory activation and task-context delivery`

Repository: `Quantum-L9/Cursor-Governance`

| Existing surface                               | Scope                                                         |
| ---------------------------------------------- | ------------------------------------------------------------- |
| `ops/config/memory-binding.json`               | Exact admitted 3.4.7 binding                                  |
| `pyproject.toml` / `uv.lock`                   | Verified package pins                                         |
| `memory-cross-repo.yml`                        | Cross-repository proof                                        |
| `rules/03-graphiti-memory.mdc`                 | Preserve common memory doctrine; reconcile stale instructions |
| `rules/87-cursor-memory-kernel.mdc`            | Complete common lifecycle behavior                            |
| `ops/scripts/claude_projection.py`             | Verify inherited assets on actual agent surfaces              |
| `ops/hooks/plan_memory_prefetch.py`            | Reuse and generalize bounded task retrieval where appropriate |
| Existing task launch and assignment mechanisms | Supply context and deliver retrieval results                  |
| `ops/memory/control_plane_client.py`           | Qualify canonical read/write behavior and receipt handling    |
| `ops/config/memory-hook-envelopes.json`        | Qualify existing bounded lifecycle operations                 |
| Existing PE/SGD delivery                       | Establish end-to-end worker memory use                        |
| Existing memory qualification plan             | Close evidence rows and activate authorized operations        |

Prefer completing existing components over adding new ones.

No separate memory integration PR per specialist. No new memory gateway. No replacement hook framework. No new canonical memory schema.

## **Definition of DONE**

### **Common memory activation**

0/12

Memory 3.4.7 deployed on C1 and verified

Cursor-Governance rebound to exact admitted release

Hosted read and write qualification passes

Canonical namespace authorization verified

Existing automatic hook evidence rows closed

Authorized switches activated centrally

Task-context retrieval actually reaches receiving agents

Common capability inherited by all Claude Code specialists

PEC generated-data memory round trip demonstrated

Immediate cross-agent handoff works without PR or manual relay

Stale and partial memory cannot establish false authority

No individual specialist memory integration required

# **15. The completed L9 agent architecture**

> **Correction (2026-12-10):** the verification boundary at the end of this section says the C1 deployment of 3.4.7
> had not been verified. It has since been deployed and verified: l9-deploy run 48622463207, receipt
> `environment: production`, `source_commit_sha: f7e3df4f`, `status: PASS`, and live `/readyz` reporting
> `package_version: 3.4.7`. Live read/write behaviour is still **UNVERIFIED**.

## **L9 Semantic Foundation**

Canonical meaning and authority

**Verified domain projections**

GAR

Design

Coder

Realize

Auditor

Verify

CTO

Coordinate

**Common agent runtime**

Identity · lifecycle · delegation · memory utilization

## **L9 Graphiti Memory**

Shared temporal knowledge and institutional learning

The Semantic Foundation makes every specialist semantically intelligent.

The common agent runtime makes every specialist operationally memory-aware.

Graphiti Memory makes their discoveries reusable by every other agent.

**You have already built most of these primitives.** The next move is not more architecture. It is convergence, qualification, activation and closing the gap between memory retrieval and actual agent utilization.

Once that common seam is complete, every future specialist you introduce inherits the capability without another integration campaign.

*Verification boundary:* I inspected the current canonical law through §8.19, global memory rules, agent-write contract, projection engine, prefetch implementations, hosted carrier, generated-data adapter, release binding, qualification plan and recent corrective PRs. The 3.4.7 release is confirmed, but its C1 deployment has not been independently verified. I could not obtain a full revision-frozen repository checkout, run live service tests or load the installed GAR skill. Some directory endpoints were inaccessible. The proposed common task-context delivery extension is an architectural recommendation based on the observed gaps, not an existing qualified capability. No repository or deployment was modified.
