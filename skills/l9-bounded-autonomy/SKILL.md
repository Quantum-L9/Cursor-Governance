---
name: l9-bounded-autonomy
description: >-
  bounded autonomy campaign SOP for Cursor — parallel non-dependent Tasks,
  background PR-poll subagents while main continues, campaign authorization
  packet, join/merge-gate without autonomous merge. use when user runs
  /autonomy, needs PR convergence while continuing other work, or fans out
  independent lanes under ADR-0001 and root autonomy.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, autonomy, parallel, pr-poll, subagent, campaign, merge-gate]
  owner: igor_beylin
  status: active
  version: 1.0.0
  updated: 2026-08-02
---

# Bounded Autonomy (Cursor SOP)

> This is a Cursor host/presentation SOP. Root `autonomy/` is peer-neutral and
> authorization is bound through canonical peer topology.

## Purpose

Map ADR-0001 onto Cursor through root autonomy: fan out non-dependent work and deploy background PR-poll subagents while the main agent continues — without autonomous merge. Program Execution is a separate consumer of root autonomy that any agent instructed to use it may invoke (CANONICAL_LAW `PROGRAM_EXECUTION_INVOCATION_UNRESTRICTED_V1`); this skill never starts one.

> **Merge-authority switch (CANONICAL_LAW §6.2.16).** While `ops/config/merge-authority.json`
> says `"enforcement": "disabled"` (the shipped value), merge authorization is not checked:
> when the operator asks for a merge or invokes `/l9-pr-remediation`, a ready PR is merged with
> `stack_safe_merge.py --run`, with no grant and no MERGE_PENDING. What this skill says about
> human authorization, grants and `authorize_merge.py` applies unless the switch says
> `disabled`. Two merges still need the operator's own instruction: one that starts a release
> (§6.2.25 item 9) and one that changes a listed path of `Quantum-L9/.github` (§6.2.26).
> Force-push, `--admin` and hard reset stay denied either way.

## Core Contract

| Item | Value |
|---|---|
| Lanes | The execution profile (`ops/autonomy/claude-execution-profiles.json`) is the source of the task limits: `max_parallel` in total, `max_mutation_lanes` writing (`rules/07-max-velocity-research.mdc`; AGENTS.md 2026-09-10; `ops/autonomy/surface_profile.yaml` `claude_execution_profiles`). The host's own launch limit still applies |
| Merge | Campaign/make pr: no. `/l9-pr-remediation` Converge: per PR under human authorization (§6.2.15), stack-safe |
| PR wait | MUST spawn background poll; main continues |
| Authority | Campaign authorization **packet** (never “envelope”) |
| Claude runtime | Root gate only. Multi-lane scheduling is unavailable from this skill. |

## MUST

1. Create a **campaign authorization packet** via `/autonomy` or explicit user campaign phrase before remediation pushes.
2. Build Phase-0 action graph (`id`, `depends_on`, `mutation`, `lock_keys`, `isolation_key`, `kind`).
3. **MUST** launch all ready independent `work` Tasks in one message (Protocol A).
   On a governed native-Cursor host, obtain a root-Autonomy admission token per
   Task **before** launching via
   `autonomy/adapters/cursor/mint_admission.py` (thin wrapper around
   `CursorHostBridge.create_admission` — the only producer). Embed only that
   opaque marker (`L9_ADMISSION_TOKEN=…`) in the prompt. Lifecycle hooks deny
   uncorrelated native Tasks. Task prose is never authority. A Task without a
   READY Autonomy action stays denied; do not invent a campaign-free token.
   Use the managed Task type, not generic `explore`: recon → `l9-recon`,
   remediator → `l9-pr-remediation`, executor/test → `l9-test`,
   documentation/evidence_writer → `l9-documentation`,
   reviewer/verifier → `l9-verifier-reviewer`.
4. **MUST** proceed **L4 local autonomy** (CANONICAL_LAW §6.2 / Profile `l4_local_autonomy`): stacked-branch local commits through program/contract execution with **no mid-execution push**. After local finish → `ops/autonomy/l4_local.py authorize-release` → `make pr`.
   Publication validation is deterministic and fail-closed. Recursive Alignment
   and Validate & Repair are explicit capabilities outside the publication gate.
   If a repair changes tree content, re-authorize before publishing.
   Do **not** remediate. Do **not** merge. This skill does not open a Program Execution campaign.
5. Do **not** spawn `l9-pr-remediation` poll workers unless a human set `PR_REMEDIATE=1`.
6. Do **not** merge from `/autonomy` or the campaign path. Merge only on the
   `/l9-pr-remediation` path, under human authorization bound to the repo, PR and exact head — the operator's typed `/l9-pr-remediation` (CANONICAL_LAW §6.2.15), their recorded chat instruction, or a GitHub record — transcribed by the parent agent with `authorize_merge.py --operator-instruction` and merged with `stack_safe_merge.py --run`, with each PR green + mergeable. An L4 release receipt is not merge authority.
7. Close with Graphiti-primary PICKUP when ending campaign/session (Protocol D / handoff).

## MUST NOT

- Merge without a human authorization bound to the PR and head (or `L9_MERGE_AUTHORIZED`); force-push, admin merge, weaken tests for green, commit secrets, expand scope without approval.
- Mid-execution `git push` / `gh pr create` / `make pr` before L4 `release_authorized`.
- Main and poll both pushing the same PR branch.
- Silent waiver of **push/merge** outside the packet. Local commit is standing.
- Fork the root `autonomy/` runtime beneath a provider adapter or create a second scheduler.

## Authority Order

1. User instructions
2. Campaign authorization packet + Phase-0 graph
3. ADR-0001 + [references/doctrine-map.md](references/doctrine-map.md)
4. This SKILL.md and references
5. Supporting skills (`l9-pr-remediation`, optional others per skill-routing)

## Compact Workflow

```text
Packet → Phase-0 → validate locks/budgets
→ spawn ready work Tasks (parallel, one message)
→ spawn background poll Tasks (run_in_background)
→ main continues other ready work
→ join → merge-gate report → human merge
→ Graphiti-primary handoff
```

## Resource Map

- [environment/contracts/autonomy/MANIFEST.yaml](../../environment/contracts/autonomy/MANIFEST.yaml) — first-class autonomy family registry
- [references/doctrine-map.md](references/doctrine-map.md)
- [references/campaign-authorization-packet.md](references/campaign-authorization-packet.md)
- [references/parallel-nondependent.md](references/parallel-nondependent.md)
- [references/pr-poll-subagent.md](references/pr-poll-subagent.md)
- [references/prompt-templates.md](references/prompt-templates.md)
- [references/join-and-merge-gate.md](references/join-and-merge-gate.md)
- [references/claude-code-bridge.md](references/claude-code-bridge.md)
- [references/skill-routing.md](references/skill-routing.md)
- [references/campaign-handoff.md](references/campaign-handoff.md)
- [references/examples.md](references/examples.md)

## Failure Handling

- Lock conflict → serialize; do not guess.
- Poll exceeds 3 remediation cycles → escalate with blockers.
- No packet → poll watch-only; escalate pushes to main.
- Graphiti down at close → warn and continue; do **not** fall back to memory-bank/ (retired).
