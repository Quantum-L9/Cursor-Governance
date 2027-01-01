# Doctrine → Cursor mechanism map

Maps Claude Code autonomy law onto Cursor SOP behavior. Do not weaken these mappings.

## Authority sources

| Source | Path | Role |
|---|---|---|
| ADR-0001 | `docs/decisions/ADR-0001-claude-code-bounded-concurrent-autonomy.md` | Autonomy ON, ordinary merge ON after remediation, force/admin OFF |
| Settings | `environment/agents/adapters/claude-code/settings.template.json` | Allow scoped push/PR create; omit merge; deny force/admin |
| Runtime | `autonomy/` | provider-neutral authorization, leases, scheduling, capability mediation, and receipts |
| Claude adapter | `environment/agents/adapters/claude-code/` | the hooks and settings that bind Claude Code |
| Hooks | `environment/agents/adapters/claude-code/hooks/*` | Thin fail-open adapters over `ops/skill_routing/` (SessionStart, route hint, usage log) |
| Routing | `ops/skill_routing/` + `ops/generated/skill-registry.json`; rule `rules/23-l9-skill-routing.mdc` (+ generated `environment/generated/llm-rules/l9-skill-routing.md`) | Recommendation ≠ authority; `hint_allowed` may surface Read (`explicit_hint`); mutate only with packet |

## Settings posture (summary)

> **Merge-authority switch (CANONICAL_LAW §6.2.16).** While `ops/config/merge-authority.json`
> says `"enforcement": "disabled"` (the shipped value), merge authorization is not checked:
> when the operator asks for a merge or invokes `/l9-pr-remediation`, a ready PR is merged with
> `stack_safe_merge.py --run`, with no grant and no MERGE_PENDING. What this page says about
> human authorization, grants and `authorize_merge.py` applies unless the switch says
> `disabled`. Two merges still need the operator's own instruction: one that starts a release
> (§6.2.25 item 9) and one that changes a listed path of `Quantum-L9/.github` (§6.2.26).
> Force-push, `--admin` and hard reset stay denied either way.

- **Allow:** scoped local git commits; non-force push + PR create/update **only after L4 release_authorized**.
- **Deny:** mid-execution push/PR (`ops/autonomy/local_execution_gate.py`), `.env` / `.mcp.json` reads, `rm -rf`, force-push, `reset --hard`, `clean -fd`, `gh pr merge --admin`.
- **Allow ordinary merge:** `Bash(gh pr merge:*)` on the `/l9-pr-remediation` path (green + mergeable + threads resolved), under human authorization bound to the repo, PR and exact head — the operator's typed `/l9-pr-remediation` (CANONICAL_LAW §6.2.15), their recorded chat instruction, or a GitHub record — transcribed by the parent agent with `authorize_merge.py --operator-instruction` and merged with `stack_safe_merge.py --run` (or a human `L9_MERGE_AUTHORIZED=<reason>`); no environment boolean is consulted.
- **Env:** `L9_AUTONOMY_ENABLED=true`, `L9_AUTONOMY_MAX_PARALLEL` / `L9_AUTONOMY_MAX_MUTATION_LANES` (Cursor and Claude: `480` / `128` — saturation, bounded by claims), `L9_L4_LOCAL_AUTONOMY=1` (default). There is no autonomous-merge env boolean.

## L4 local autonomy (standing)

| Step | Mechanism |
|---|---|
| Stacked local execution | Feature branch commits only; no mid-exec remote |
| Release receipt | `python3 ops/autonomy/l4_local.py authorize-release` |
| Scoped PR | `make pr` / `PULL_REQUEST_TEMPLATE.md` |
| Gate | Claude PreToolUse + Cursor `beforeShellExecution` → `local_execution_gate.py` |

## Hooks posture

SessionStart / skill-router hooks are **fail-open** (context/telemetry).
**Fail-closed** remote gates (do not weaken): `ops/autonomy/merge_gate.py` and
`ops/autonomy/local_execution_gate.py` (L4 no mid-execution push).

## Parallelism flags → Cursor

| Profile flag | Cursor SOP mechanism |
|---|---|
| `require_dependency_ready` | Phase-0 `depends_on[]` — never guess |
| `require_declared_resource_locks` | Every mutation declares `lock_keys[]` |
| `require_isolated_mutation_lane` | `isolation_key` / `best-of-n-runner` for mutation |
| `waiting_external_releases_compute_lane` | `kind:poll` → `Task(run_in_background: true)`; main continues |
| `waiting_external_preserves_declared_locks` | Poll owns `pr:<n>` until join/hand-back |
| `require_join_barrier` | All Tasks terminal + evidence before merge-ready claim |
| `autonomous_merge: false` | No standing random merges; an L4 program/plan Build launch is not merge authority (§6.2.12) — merge needs a per-PR human authorization (§6.2.13–§6.2.15) |
| `concurrency_budget` | The execution profile's `max_parallel` in total and `max_mutation_lanes` for `mutation: true` (`rules/07-max-velocity-research.mdc`); the host's own launch limit still applies |

## Dual-surface rule

- **Claude Code surface:** its hooks and settings are in
  `environment/agents/adapters/claude-code/`. Provider-specific code does not own a scheduler.
  Claude multi-lane scheduling is unavailable from this skill.
- **Cursor surface:** this skill + `/autonomy` + agent-requested rule — Task/background poll SOP only; no second Python scheduler.
