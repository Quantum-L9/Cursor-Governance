# CG-AUTONOMY-CONSOLIDATION — Diagnostic Audit

**Audited revision:** `Quantum-L9/Cursor-Governance` `main@a50e0c2188924ebf2ea5606ab1270d0d04125bfd` (2026-12-30). Foundation read at `Quantum-L9/.github` `origin/main@5d390a21` (highest admitted release v3.68.2).
**Mode:** read-only. Nothing was fixed, enabled, disabled, merged or deployed. No repository file was written.
**Method:** thirteen parallel research lanes, each with a written report (listed in §11), then synthesis. Checkpoints are in L9 State (`l9.session/8ba15b36-…/session`, revisions 1 and 5 and the closing note).

## How to read the evidence

| Mark | Meaning |
|---|---|
| **[V]** | I re-read the cited lines myself after the lane reported them |
| **[L]** | Reported by a lane from static reading with `path:line`; not re-verified by me |
| **[P]** | A lane ran a pure function or an existing read-only validator and observed the result |
| **[O]** | Observed live in this hosted Claude Code session (one host, one day) |
| **UNKNOWN** | Not established |

No finding here is a production qualification. Every seam has code, configuration and unit tests; none has evidence of qualification on a real host beyond the [O] rows. Cursor, the Claude CLI, VS Code and cloud child sessions were not observed.

---

## 1. Findings that change the plan

1. **The mission premise conflicts with standing law.** [V] Eviction of Program Execution was law on 2026-10-06/07 (`CANONICAL_LAW.md:1280`, `:1296`). It was withdrawn by operator decision on 2026-11-13: "No eviction is planned" (`CANONICAL_LAW.md:2003-2016`); `AGENTS.md:2666` says "Do not plan its removal." A plan that schedules eviction needs a dated superseding section first. Everything in §9 is therefore written so that phases 1–8 are lawful today (they enforce the one-way dependency the law already requires) and only phase 9 depends on that decision.
2. **The dependency direction you named is already law, and at import level it holds.** [V] Root `autonomy/` and `ops/autonomy/` contain no `import` of Program Execution. The four per-command gates hold no executable PEC reference [L].
3. **It does not hold below import level.** [L, partly V] 195 root→PEC references exist, 86 in code or config. They are path strings that are executed, loaded by file location, hashed, or listed in config. The guard test scans `import` lines only [V: `tests/ops/autonomy/test_autonomy_contracts_validate.py:80-95`], so all of them pass it. No test shows root passing with the PE tree absent.
4. **Root autonomy survives PE's removal for ordinary agents; its runtime does not.** [V] The only non-test caller of `AutonomyRuntime.bootstrap()` is PE (`environment/program-execution/integrations/autonomy-control-plane/grant.py:489`). Remove PE and nothing creates a campaign, lease or runtime database. The gates keep working; the lease/claim/capability runtime becomes an unactivated library.
5. **There are two autonomy runtimes with the same package name.** [V] Root `autonomy/` and `environment/program-execution/peer_execution/autonomy/` both implement scheduler, leases, locks, readiness and a state store. Live law names each of them the owner in different places (`AGENTS.md:158-161` vs `CANONICAL_LAW.md:1308`) [L]. A lane reproduced a `ModuleNotFoundError` from the name collision [P].
6. **Decision autonomy is carried only as text.** [L, P] L9-AUTONOMY-001/002/003 are admitted and current. No gate evaluates an action against them. Only the CTO role binds `l9.projection/autonomy@1`; coding agents, swarm children, PEC workers and auditors get the invariants through the on-demand operating-plane reader and rule 09.
7. **The Autonomy Surface Profile is projection text, not gate configuration.** [L, partly V] Of thirteen top-level keys in `ops/autonomy/surface_profile.yaml`, no gate loads any. The one fail-closed code reader is PE, which also patches the file (`run_campaign.py:1181`, `:2971`) [V].
8. **Merge authority is switched off, and the off mode is inconsistent.** [V: `ops/config/merge-authority.json:3` is `disabled`] [P] In `disabled` mode the merge gate blanket-denies `git reset --hard`, `git push --force` and `git clean -fd` (stricter than `strict`, and contrary to rule 54), while a raw `gh pr merge --squash` is not denied.
9. **Per-host enforcement diverges.** [L, O] One gate brain serves Cursor and Claude, but Cursor's entry point omits four checks, role gates are Claude-only, subagent admission is Cursor-only, and Codex, Gemini and Manus have no gate at all.
10. **The gates are live on hosted Claude Code, with one fragility.** [O] The harness notice that repository hooks do not run is correct but harmless: the installer writes the same hook set into user-level settings, and about 370 runs of each gate were logged in eight minutes, including inside subagents. If the environment setup script does not run the installer, no gate runs and nothing in-session detects it.

---

## 2. What "autonomy" names in this repository

Seven different things share the word. Keeping them apart is the first step of any consolidation.

| Kind | Where it lives | Owner today | Enforced? |
|---|---|---|---|
| **Decision autonomy** (what an agent may resolve alone, when to escalate) | Foundation L9-AUTONOMY-001/002/003; `generated/governance/autonomy/`; rule 09; `AGENTS.md` "Bounded decision autonomy" | Foundation | Text only; `/lcto` blocks if the statements are missing |
| **Authority** (what effects are permitted: publish, merge, destroy) | `ops/autonomy/*_gate.py`, `l4_local.py`, `git_guardrails.py`, `ops/config/*.json` | Cursor-Governance root | Mechanical on Claude and Cursor |
| **Capability access** (which tools, paths, credentials) | `autonomy/runtime` capability gateway; Claude `permissions`; `capability_bind.py` | Root, but the gateway runs only under PE | Conditional |
| **Concurrency** | `ops/autonomy/claude-execution-profiles.json` (480/128/480); pool caps in `swarm_role_gate.py`; PE registries (8/8) | Root for the numbers; three separate enforcers | Partly |
| **Maturity** | `A4_…`, `M4_…` labels; rule 40 L0–L5 | Nobody: single-valued labels with no scale; rule 40 describes another product | Not enforced; dead |
| **Lifecycle state** | L4 phase (`begin` → `authorize-release`); PE ladder `retired → manual → registered`; lane stages (implemented → operational) | Root L4; PE; lane graph (ADR-0063) | Mechanical |
| **Execution readiness** | `lane_graph.py` (CTO lanes); `autonomy/runtime` readiness; `peer_execution/autonomy/readiness.py` | Three implementations | Lane graph is live; root scheduler never runs in production |

A separate eighth use, `skills/AUTONOMY_MANIFEST.yaml`, means skill invocation tiers and is unrelated.

---

## 3. Autonomy seam registry

Classes: ME mechanically enforced · OC operationally consumed · CO conditional or opt-in · AD advisory · DI disabled · UW unwired · SU superseded · DE dead · UN unknown. Full per-seam tables with `path:line` are in the lane reports (§11): 62 seams in lane 01, 38 in lane 02, 178 variables in lane 10.

### 3.1 Semantic authority and projection

| Seam | Path | Consumer | Class | Evidence |
|---|---|---|---|---|
| L9-AUTONOMY-001/002/003, L9-MONOTONIC-001 | `.github` `semantics/invariants.yaml` (v3.38.0, v3.5.0) | Operating-plane reader; CTO bundle | OC (as text) | [P] reader returns `CURRENT` |
| `l9.projection/autonomy@1` | `generated/governance/autonomy/` | `/lcto` only (`cto_mode.py:1707-1769`) | CO | [L] |
| `cursor-governance-operating-plane@3` | `ops/scripts/operating_plane_v2_projection.py` | On-demand reader, all hosts | OC | [P] `ADMITTED_AND_CURRENT` |
| Role projections (coding-agent, auditor, architect, planner, meta-planner) | `governance/*-mode/`, `projection_mode.py` | Opt-in per session | CO | [L] change what a session reads, never what it may do |
| `semantics.lock.yaml` | repo root | none for autonomy | AD | [L] at v3.55.0, no autonomy content |
| Stale coordinates `.github@aa10386465`, `@2` vs `@3` | rules 01, 09, 45; CLAUDE.md; `host_binding.py` docstring | agent context | AD (stale) | [L] cited files unchanged, content still valid |

### 3.2 Law, profile and rules

| Seam | Path | Consumer | Class |
|---|---|---|---|
| `CANONICAL_LAW.md` §6.1–§6.2.x | repo root | Not loaded into context; read on demand | AD unless a gate implements it |
| `surface_profile.yaml`: `session_start_block`, `llm_rules_override` | `ops/autonomy/` | Injected as text on Claude Code only | AD |
| `surface_profile.yaml`: `campaign_execution` | same | PE, fail closed (`campaign_authority.py:95-160`); PE also writes it | ME for PE |
| `surface_profile.yaml`: `when`, `authorize`, `forbid`, `surface_capabilities`, `l4_local_autonomy`, `pr_stacking`, `authority_order`, `remediation` | same | No runtime reader | UW as config; AD as text |
| `profile_loader.load_profile()` | `ops/autonomy/` | No production caller | UW |
| `claude-execution-profiles.json` (480/128/480) | `ops/autonomy/` | `execution_profile.py`, Cursor Task admission, `validate_max_velocity.py` | OC; restated in nine other files |
| Rules 07, 09, 42, 48, 49, 53, 54, 75, 77, 88, 96, 99, zz | `rules/*.mdc` → `environment/generated/llm-rules/` | Always-apply context | AD; no rank in the authority chain |
| Rule 40 L0–L5 ladder | `rules/40-domain-autonomy.mdc` | none (describes absent `executor.py`) | DE |
| `skills/l9-bounded-autonomy` | `skills/` | Still routable | SU (4/2 cap, admission token, absent `/autonomy`) |

### 3.3 Effect gates (`ops/autonomy/`)

| Seam | Decision | Wiring | Class |
|---|---|---|---|
| `local_execution_gate.py` | L4 phase, publish path, isolation, full-pytest, MCP publish | Claude PreToolUse wrapper; Cursor `beforeShellExecution` | ME |
| `l4_local.py` + `receipt_binding.py` | Release receipt bound to tree digest | `make pr`, gate | ME |
| `first_publication_gate.py` | Deny raw first publication | inside execution gate | ME |
| `git_guardrails.py` | Context-sensitive destructive git | inside execution gate, before git exemption | ME |
| `verification_bypass_gate.py` | Deny `--no-verify` and hook edits | PreToolUse | ME |
| `worktree_isolation_gate.py` | Foreign-work scoops | Reached only for non-git shell commands: `local_execution_gate.py:770` returns before it for git/gh events [V] | ME in part; rule 49's `git add -A` / `revert` / `switch` denials are AD |
| `merge_gate.py` + `merge_authority_switch.py` | Merge transports | PreToolUse; Cursor shell and MCP | ME, running in `disabled` mode |
| `authorize_merge.py`, `github_merge_authorization.py`, grant file | Human authorization record | Dormant while `disabled` | DI |
| `swarm_role_gate.py` | Launch briefs, pool caps, dispatch ledger | Claude PreToolUse only | ME on Claude; AD on Cursor |
| `coding_agent_binding_gate.py` | Coding-agent binding | Claude PreToolUse only | ME on Claude [O: denied a subagent command] |
| `session_debt.py` / `session_debt_wrap.py` | Open publish and finding debt at Stop | Registered on no host | UW (CLI still usable) |
| `root_file_advisory.py`, `root-file-protection.json` | Protected root files | `make pr` and CI | OC; text elsewhere |
| `acceptance_dry_run.py` | — | No test, no caller | DE |
| Breakglass variables (`*_AUTHORIZED`, kill switches) | Escape | Read in hook process; none checks setter identity | CO |

### 3.4 Runtime primitives (root `autonomy/`)

| Seam | Consumer outside PE | Class |
|---|---|---|
| Claim-overlap rule | `ops/autonomy/pr_fleet.py:374` | OC |
| Path grammar | `result_bridge.py:951` | OC |
| Cursor host bridge and role map | `compose_start.py`, `results/gateway.py`, `pr_fleet.py:1437` | OC |
| `resource-classes.json` | `execution_profile.py:87` (fallback ceiling) | OC |
| `AutonomyRuntime` (leases, capability gateway, receipts, runtime DB) | none; PE only | CO (active only when a campaign runs) |
| Saturation scheduler `request_agent` | none; PE deliberately skips it (`grant.py:20`) | UW |
| Token admission (`mint_admission`) | tests only; all traffic takes host-native | UW |
| `tool_hook`, `heartbeat_hook`, `bridge` | registered on no host; PE `program_authority.py` only | UW |
| Campaign fields `kill_switch_file`, `revoke_on_*`, `max_files_changed`, `max_lines_changed`, `max_runtime_minutes`, `max_tool_failures`, `required_checks` | no enforcer | UW |
| `pipeline-invariants.json` (PIPE-001..010); six of eight JSON Schemas | never loaded | DE |

### 3.5 Role bindings

| Seam | Activation | Narrows via | Class |
|---|---|---|---|
| Six projection modes | slash command, session-bound | reading only | CO |
| Role record | `session_role.py` self-registration | three Claude PreToolUse gates | ME on Claude; self-revocable (`clear`) except `/lcto-pec` |
| Lane graph readiness | `lane_graph.py`, tick | launch refusal | ME (ADR-0063) |
| CTO State backend (ledger, claims, reservations) | `L9_CTO_STATE_BACKEND=1` [O: set] | l9-state | OC |
| Pool caps 5 / 10 / 5+10, one auditor | `swarm_role_gate.py` | launch refusal | ME on hosted Claude; AD on Cursor |
| Auditor hold | `ops/config/auditor-hold.json` | — | ME |

No role binding manufactures authority [L]. Two standing operator authorizations live only in `governance/cto-mode/MODE.yaml`, which declares `grants_permission: false`; they are narrowing-shaped but are stated in a file that says it grants nothing.

### 3.6 Program Execution

| Seam | Class | Evidence |
|---|---|---|
| Controller (`pec`, 20 modules) via `make campaign` → `run_campaign.py` | OC | [L] 339 tests; last container use clusters 2026-12-02 to 12-10 |
| `campaign_authority.py` reading root profile | ME | [L] |
| Registry 8/8 dispatch and container limit | ME | [L] deliberate lower limit, operator-raised |
| Seven of eight controller policy YAMLs (incl. 1/1 and 4/2 worker limits) | AD | [L] only `risk-tiers.yaml` is read; values still emitted into Phase 0 config |
| `.l9/autonomy/revoke` kill switch | UW | [L] declared in four places, no enforcing reader |
| Mission and minimal-intent compiler route | UW | [L] 233 tests; front door rejects the route |
| `pec/dispatch.py` live invoke (`L9_PEC_DISPATCH_INVOKE`) | CO | [L] no setter outside tests |
| Adapters: `claude-code-direct` | OC | [L] only adapter with usage evidence |
| Adapters: cursor foreground/background | CO | no usage evidence |
| Adapters: codex, gemini, manus, chatgpt; `adapters/github/remote-actions`; `pe_worker.py`; `archive/`; `integrations/bootstrap`; `merge_coordinator.py` | DE / dormant | [L] |
| `/lcto-pec` mode (DeepSeek workers in Docker) | CO | [L] runtime use after ~12-10 UNKNOWN |

---

## 4. Current-state authority and dependency graph

```
Foundation (.github semantics)          L9-AUTONOMY-001/002/003, autonomy@1, operating-plane@3
        │  admitted releases, verified current [P]
        ▼
Cursor-Governance law                   CANONICAL_LAW  →  surface_profile.yaml  →  AGENTS.md  →  skills
        │  (rules/*.mdc load into context but hold no rank)
        ├──────────────► text projection ──► agent context (decision autonomy: advisory)
        │
        ▼
Root effect gates  ops/autonomy/        one brain, two host wrappers          ── does NOT import ──┐
        │                                                                                          │
        │   4 imports only (pr_fleet, execution_profile)                                           │
        ▼                                                                                          ▼
Root runtime  autonomy/                 leases, claims, capability gateway        activated ONLY by PE
        ▲                                                                          (grant.py:489) [V]
        │  PE → root: 48 edges to ops/autonomy, ~38 to autonomy/, 66 to ops/scripts   (permitted)
        │
Program Execution  environment/program-execution/
        │  carries its own duplicate  peer_execution/autonomy/  (same package name) [V]
        │
        └──◄── root → PE: 195 references, 86 code/config   (forbidden direction; none is an import)
```

**Shared state with two writers** [L]: `.l9/autonomy/runtime.sqlite3` (root host admission and PE grants). Root reads PE's `~/.l9/programs/<p>/runtime/state.sqlite` directly (`ops/autonomy/operator_merge_instruction.py:230-259`). `ops/autonomy/surface_profile.yaml` is written by PE [V].

**One cycle** [V]: `ops/autonomy/pec_fill.py:70-74` path-loads PE's `campaign_host.py` and `pec_container.py`; `environment/program-execution/container/pec_container.py:146,1566` loads `pec_fill.py` back.

### Minimal cut set (root → PEC dependencies to rebind before any removal) [L, items 1, 2 and 7 V]

1. Manifest-generator step in L4 and publish: `ops/autonomy/l4_local.py:549-580,868-877`, `ops/scripts/run_pr_gate.sh:723-748`, `ops/autonomy/regen_refresh.py:59-113`, `.gitattributes:43-46`, `ops/config/precommit-hook-contract.json:79-82`. The only every-publish edge; self-guarding when the generators are absent.
2. `ops/autonomy/pec_fill.py` — a PEC module living in root, with the cycle above.
3. `/lcto-pec` mode: `cto_mode.py:736-830`, `swarm_role_gate.py:651-723`, `session_role.py:238-253`, `session_debt.py:457-477`, `governance/lcto-pec-mode/MODE.yaml`, `commands/lcto-pec.md`.
4. `ops/autonomy/operator_merge_instruction.py:230-259,3112-3185` reading PE's `state.sqlite`.
5. Make surface: `ops/make/campaign.mk`, `ops/make/program-execution.mk`, `Repo.mk:173-176,279-281`.
6. PE-worker predicates in root hooks: `session_debt_wrap.py:26-97` (unregistered), `session_start_claude_governance.sh:129-137`, `capability_evidence.py:463-467`, `ops/hooks/plan_kernel_gate.py`.
7. `ops/autonomy/surface_profile.yaml:236-311` — the `campaign_execution` block, and PE writing the file.
8. Config and CI: `ops/config/python-contract.json` (49 suite paths), `conftest.py:89-109`, `pyproject.toml:261-263`, `.github/workflows/l9-lint-test.yml:115-116`, `validate_git_denial_residue.py:120`, `environment/contracts/autonomy/MANIFEST.yaml:73-99`.
9. Skills: `skills/l9-plan/scripts/render_campaign_source.py` loads PE code; `l9-pipeline-audit` mandates execution via PE.
10. Doctrine naming PE: rules 77, 48, 53, 46; ten `CANONICAL_LAW.md` sections; four `AGENTS.md` ranges.

---

## 5. Activation and enforcement matrix by host

E enforced by hook · E* enforced with a gap · A rule text only · — absent · ? unknown. Source: lane 11; hosted column includes live observation, the rest is from registration and code.

| Control | Cursor | Claude CLI / VS Code | Hosted Claude | Native subagent | Cloud child session | PEC worker | Codex / Gemini / Manus |
|---|---|---|---|---|---|---|---|
| L4 no mid-execution publish | E | E | E [O] | E | ? | E | A |
| First-publication deny | E | E | E | E | ? | E | A |
| `make pr` only; MCP publish deny | E* (MCP publish not denied) | E | E | E | ? | E | A |
| Merge gate (running `disabled`) | E | E | E [O] | E | ? | E* | A |
| Force-push, guardrails, verify-bypass | E | E | E | E | ? | E | A |
| Worktree isolation on pure git | A | A | A | A | ? | A | A |
| Full-pytest deny | — | E | E | E | ? | E | A |
| Protected root files | A + `make pr`/CI | same | same | A | ? | `make pr` | A |
| Protected Docker / infra | A | A | A | A | A | A | A |
| Swarm role gate, pool caps | — | E | E | E | E* | — | — |
| Coding-agent binding gate | — | E | E [O] | E [O] | ? | E* | — |
| Subagent admission and caps | E (fail closed) | — | — | n/a | launch judged | PEC grant | — |
| Decision autonomy (L9-AUTONOMY) | A | A | A | A | A | A | A |
| Session debt at Stop | — | — | — | — | — | — | — |
| Memory write gates | opt-in, off | no-op | no-op | no-op | ? | — | — |

### By role

| Role | Activated by | Mechanical limits | Text-only limits | Breaks if PE removed |
|---|---|---|---|---|
| Ordinary coding agent | default | All effect gates | Decision autonomy, protected infra files | Nothing |
| Native subagent | Task launch | Same gates as parent on Claude [O]; admission caps on Cursor only | Rule 77 result-document contract on Claude | Nothing |
| CTO / master CTO | `/lcto` | Launch briefs, pool caps, lane-graph readiness, dispatch ledger (Claude only) | "Authors no commits", merge-on-directive | `pec-fill`, `tick --pec-queue` |
| Swarm child | launch-spec + role record | Binding gate, brief check | Remediation duty | Nothing |
| Sub-CTO `/lcto-pec` | `/lcto-pec` | Restriction cannot be shed | — | Whole role |
| Auditor | commission + grant PR | Hold file, verdict classes | — | Nothing |
| Architect / planner / meta-planner | slash command | none (reading only) | all | Nothing |
| PR remediator | `/l9-pr-remediation` | Merge gate, stack-safe merge | Merge authorization (switch off) | Nothing |

---

## 6. Dormant, contradictory and redundant controls

### 6.1 Contradictions in force

| # | Contradiction | Evidence | Status |
|---|---|---|---|
| C1 | PE is / is not an eviction target | `CANONICAL_LAW.md:1280` vs `:2003`; `AGENTS.md:2300` vs `:2666` | Resolved by date (not a target); stale lines remain |
| C2 | Shared runtime owner: `peer_execution/autonomy/` vs root `autonomy/` | `AGENTS.md:158-161` vs `CANONICAL_LAW.md:1308`; registry says PE is optional consumer, `CANONICAL_LAW.md:36` says root is subordinate | **Unresolved** |
| C3 | Merge switch `disabled` vs strict chain still stated in always-apply text | `merge-authority.json:3`; zz override, rule 75, bounded-autonomy skill | Resolved in §6.2.16; text misleading |
| C4 | `disabled` mode denies what rule 54 allows; `L9_GIT_*_AUTHORIZED` cannot release it | `merge_gate.py:1981-1992`, `:3360-3414` [P] | **Unresolved in code** |
| C5 | "One merge tool" vs raw `gh pr merge --squash` not denied while disabled | [P] | **Unresolved** |
| C6 | Rule 49 denies `git add -A` / `revert` / `switch`; gate exempts pure git | `local_execution_gate.py:770` [V] | **Unresolved** |
| C7 | Swarm child must say `PR_REMEDIATE=1`; publisher forces it to 0 for role-registered sessions | `cto_mode.py:243-244` vs `open_pr_after_gate.sh:1194-1200` | Token enforced, behaviour not |
| C8 | 480/128 declared; the only scheduler reading the variables defaults to 4/2 | `peer_execution/autonomy/bootstrap.py:73-74`; `commands/gmp.md:174`; bounded-autonomy skill | Unlabelled second default |
| C9 | Rule 07 "never a lower cap" vs CTO pool caps 5/10 and PEC 8 | rule 07; `swarm_role_gate.py` | Caps have recorded rulings; rule not scoped |
| C10 | `surface_profile.yaml` forbids `pr_against_main_for_campaign_work` (`:69`) and sets `pr_base: target_remote_default` (`:272`) | [V] | Self-contradiction |
| C11 | `surface_profile.yaml` and `CAMPAIGN_EXECUTION_POLICY.yaml` each call the other the SSOT; disagree on base, stacking, roster (11 vs 5) | [L] | **Unresolved** |
| C12 | `max_cycles` 5 in profile, 3 in handoff writer, receipt default and skill pack | [L] | Unresolved |
| C13 | Rule 77 says a tokened Task "binds through Program Execution"; code says "PEC is not consulted" | `compose_start.py:447-451` [V] | Stale doctrine |
| C14 | Rule 90 "CONFIRMED: Push before any commit" vs rule 99 standing commit; rule 42 "master CTO authors no commits" vs local-commit rule | [L] | Unresolved |
| C15 | Rules 90 and 93 blanket stop-and-ask vs the 2026-12-16 AUTONOMY-ENVELOPE ruling (five repositories only) | Ruling exists in memory only, not in the tree | **Unlawed ruling** |
| C16 | L9-ORG-007 blocking vs `disabled` merge authority | `merge-authority.json` calls it an accepted gap | **Founder-reserved** |
| C17 | `L9_GOVERNANCE_SURFACE` has three unset-defaults; `L9_AUTONOMY_ENABLED` two; one database under two variable names | lane 10 §2.1 | Unresolved |
| C18 | Operating plane `@3` in bindings, `@2` in five command and rule files | [L] | Stale |

### 6.2 Dormant or ineffective

- **Settings with no reader:** `L9_AGENT_ROLE` (set in five adapters, live in this session); `L9_AUTONOMOUS_MERGE`, `L9_DIRECT_TOOL_ACCESS`, `L9_AUTONOMY_REQUIRED`, `L9_CAMPAIGN_ID`; `L9_GIT_STASH_DROP_AUTHORIZED`; `PR_AUTOMERGE`.
- **Labels carried as authority:** `L9_AUTONOMY_AUTHORITY`, `_MATURITY`, `_PROFILE`, `L9_DISCOVER_BEFORE_ASK`, `L9_REQUIRE_EXACT_SHA_GREEN` are copied into a printed dict by PE and branch nothing.
- **Retired but shipped:** `L9_AUTONOMY_REMEDIATION_SKILL` (live here [O]); `L9_CAPABILITY_BROKER_URL` in two MCP templates.
- **Read but undocumented:** `PR_SKIP_PYTEST` (skips the pytest stage of the publish gate; an agent can spell it at the call site), `L9_EXECUTION_GATE`, `L9_PRIVATE_BRANCH_PREFIXES`, `L9_MERGE_AUTHORITY_MODE`, `L9_GIT_CLEAN_AUTHORIZED`.
- **Breakglass:** no variable checks who set it. Gate-side variables are protected by process separation (the hook's environment, not the command's). Script-side ones (`L9_TASK_BASE_AUTHORIZED`, `PR_OVERLAP=ignore`, `PR_SKIP_PYTEST`, `L9_REPO_WRITE_LOCK=0`, `L9_ALLOW_PEC_DIRECT`) are agent-settable inline. Whether an agent can persist one into the hook environment is UNKNOWN.
- **Unwired code:** see §3.3–§3.6 rows marked UW and DE.
- **Tests that exercise a mode production does not run:** the merge suite pins `strict` (`conftest.py:152`).

### 6.3 Redundant

| Capability | Copies | Strongest |
|---|---|---|
| Lane scheduler, leases, locks, readiness, state store | root `autonomy/runtime`; `peer_execution/autonomy/` | UNKNOWN which is stronger; root has the State-backed lane-claim verifier (C3) |
| Readiness authority | `lane_graph.py`; root runtime; PE readiness | `lane_graph.py` (ADR-0063, live) |
| Tamper-evident ledger | `pec/ledger.py` + `state.py`; `autonomy/runtime/receipts.py`; generated-data chain | `pec/ledger.py` |
| Declared-command permission grammar | `pec/validation_ceiling.py`; `peer_execution/validation_command.py` (byte-identical) | either; one must go |
| Path-disjointness | four mechanisms | root claim-overlap rule is the one consumed outside PE |
| Stacking policy SSOT | `surface_profile.yaml`; `CAMPAIGN_EXECUTION_POLICY.yaml` | UNKNOWN |
| "Read caps from execution profile" helper | three | `execution_profile.py` |
| Finish path text | 13 places | rule 48 / §6.2 |
| Merge procedure text | about 20 places | rule 48 |
| 480/128/480 | data owner + nine restatements | `claude-execution-profiles.json` |

---

## 7. PEC autonomy salvage matrix

"PEC" names three things here [L]: strictly the Program Execution Controller (`core/program-execution-controller-template/scripts/pec.py`); loosely the DeepSeek-routed coding agents in Docker (`governance/lcto-pec-mode/MODE.yaml:11`); and it is easily confused with Peer Execution Core (`peer_execution/`). Law treats "PEC" and "Program Execution" as the same (`CANONICAL_LAW.md:2788-2793`). This matrix covers the whole tree.

| Capability | Where | General or program-specific | Root equivalent | Disposition |
|---|---|---|---|---|
| Declared-command permission grammar | `pec/validation_ceiling.py` ≡ `peer_execution/validation_command.py` | General | none | **Extract + deduplicate** |
| Pinned validation environment | `pec/exec_env.py` | General | none | **Extract** |
| Evidence-derived gate verdicts | `pec/gates.py` | General | none | **Extract** |
| Transactional tamper-refusing ledger | `pec/ledger.py`, `state.py` | General | weaker `autonomy/runtime/receipts.py` | **Deduplicate** into one primitive |
| Pre-dispatch effect baseline | `pec/attempts.py` | General | overlaps session authored-paths ledger | **Extract**; owner choice needed |
| Inference route reader | PE route file | General | none | **Extract** |
| Per-host launch cap and resource floor | PE registries | General | execution profile | **Extract** |
| Sequence allocator; worker descent proof | `peer_execution/autonomy/` | General | none | **Extract** |
| Launcher-carried per-window effect hook | `worker_effect_hook.py` | General | root gate (it delegates there) | **Extract** |
| "No silent no-op policy field" refusal | PE | General | none | **Extract** |
| Scheduler, claim-lease, locks, readiness, state store | `peer_execution/autonomy/` | General | root `autonomy/runtime` | **Deduplicate** (blocked by decision D2) |
| Resource claims; subordinate lease per task; operator decision receipts | PE → root | — | already root | **Retain** (already rebound) |
| Digests; path normalisation | PE-local | General | `receipt_binding.py`; `capability_gateway` | **Rebind** |
| `campaign_execution` authority grant | root profile, read by PE | — | — | **Retain** direction; **rebind** the write and the campaign roster to a PE-owned file |
| Per-attempt independent verification; bounded replanning; Program Lock drift and relock; recovery; generator replay | `pec/` | Program-specific | — | **Retain in PE** |
| Front door, launchability, campaign publish, container runner | PE | Program-specific | — | **Retain in PE** |
| Scope-disjoint proofs, lineage locks, host caps (8/8) | PE | Program-specific | — | **Retain in PE** |
| Operational lessons | `pec-hardening-2026-12/EVIDENCE_RULES.md`, `Run 1 Agent Feedback*.md`, `audits/pec-remediation-workpack.v1.yaml` (ten findings, all FIXED with a proving test) | General | `learning/failures/` mentions PE nowhere | **Extract** to `learning/` |
| Seven advisory controller policy YAMLs | `core/` | — | — | **Blocked** (bind or retire: D7) |
| Mission and minimal-intent route (233 tests) | `mission/`, compiler | — | — | **Blocked** (wire, park or design-only: D7) |
| Dormant adapters, `adapters/github/remote-actions`, `pe_worker.py`, `archive/`, `integrations/bootstrap`, `merge_coordinator.py` | PE | — | — | **Retire** candidates |
| `.l9/autonomy/revoke` kill switch | declared ×4 | General | none | **Blocked**: decide enforce or remove |

Extraction is gated by one fact [L]: the Controller template documents that it is a self-contained distributable that cannot reach `ops/`. Whether an instantiated copy exists outside the tree is UNKNOWN.

---

## 8. PEC eviction-impact analysis (if the tree were deleted today)

| Area | Effect | Evidence |
|---|---|---|
| Ordinary coding agents, SessionStart, Stop | Unaffected | No registered hook executes PE code [L] |
| Native Task launches | Unaffected | Admission is root-only [V] |
| `make pr` | Works; the manifest step skips | Self-guarding [L]; whether `regen_refresh.py` and `validate_git_denial_residue.py` skip or fail is UNKNOWN |
| L4 authorize-release | Works; generator identity returns None | [L] |
| `/lcto` CTO swarm | Works, except `pec-fill` and `tick --pec-queue` fail | [L] |
| `/lcto-pec` | **Lost.** `launch-spec --mode lcto-pec` would still render a sub-CTO with no workers, because the contract check compares strings only | [L] |
| `make campaign` | **Lost** | |
| `/l9-plan` | **Degrades**: names a nonexistent executor; `render_campaign_source.py` fails loading PE code | [L] |
| Root `autonomy/` runtime | **Loses its only activator**: leases, capability gateway, receipts never instantiated | [V] |
| CI | **Breaks** until `python-contract.json`, `Repo.mk`, `l9-lint-test.yml`, validators and 27 test files are changed in the same commit | [L] |
| Eight posture variables | Lose their only substantive reader | [L] |
| General capabilities in §7 marked Extract | **Lost** | |
| Operational lessons | **Lost** (they live only in the PE tree and campaign docs) | [L] |

Net: no capability loss for everyday agents, total loss of program orchestration, and silent loss of the eleven general capabilities and the lessons unless extracted first.

---

## 9. Proposed target architecture and consolidation plan

### 9.1 Target

```
L0  Foundation            decision-autonomy semantics; (if admitted) profile shape and role-binding guidance
L1  Law and profile       CANONICAL_LAW → surface profile → AGENTS; rules cite ids, restate nothing
L2  Shared primitives     (a) effect gates: one brain, one entry point for every host
    (root, PE-free)       (b) runtime: ONE lease / claim / capability / ledger implementation
                          (c) execution profile: one data owner for every cap, lower caps labelled with their ruling
                          (d) role record and lane graph
                          (e) verification primitives harvested from PEC (grammar, env pin, verdicts, ledger)
L3  Host adapters         thin wrappers; a host with no wrapper is declared unsupported, not implied
L4  Role bindings         narrow only; activation recorded in State
L5  Consumers             Program Execution, CTO swarm, remediation — register with L2, never referenced by it
```

The rule that makes eviction possible later without making it necessary now: **L2 never names a consumer.** Where root must run a consumer's step (the manifest generators, the PEC queue), the consumer registers it in configuration that root reads generically.

This uses machinery that exists: the `environment/contracts/autonomy/MANIFEST.yaml` consumer registry already lists PE as "registered, not required" [P], and the 12-10 campaign rule stands ("activation, not autonomy development… zero new primitives").

### 9.2 Dependency-ordered plan

Each phase is separately authorizable. Phases 1–8 are lawful under today's law. None evicts anything.

| # | Phase | Content | Acceptance criteria | Risk | Boundary |
|---|---|---|---|---|---|
| 0 | Decisions | §10 register | D1, D2, D7 answered in the Founder's own session and recorded in law | — | Blocks 5, 6, 9 only |
| 1 | Ratchet the guard | Extend the existing boundary test from `import` lines to path strings, `spec_from_file_location`, `subprocess` and config, with an allowlist equal to today's cut set (§4). Add the mirror inventory for PE→root | Test fails on any new root→PE reference; allowlist count is recorded and may only shrink | Low; test-only | No behaviour change |
| 2 | Doctrine truth-up | Append-only corrections for C1, C3, C8, C13, C18 and the 17 superseded-but-present items; mark `l9-bounded-autonomy` superseded in routing; rank rules in the authority chain; scope rule 07 against recorded caps | Each stale statement has a dated superseding line; `validate_max_velocity.py` and the rules manifest check pass | Low; root files are append-only | Text only |
| 3 | Configuration hygiene | One default per variable (C17); one database variable; remove or document no-reader settings; document or remove `PR_SKIP_PYTEST` and the other undocumented readers | Lane 10's ineffective and undocumented tables are empty or each row carries a recorded reason | Low–medium: `PR_SKIP_PYTEST` touches the publish gate, which is under the "don't touch make pr" ruling | Needs explicit scope for anything in `run_pr_gate.sh` / `open_pr_after_gate.sh` |
| 4 | Rebind the cut set | Item 1: generic "registered governing-input generators" read from config. Item 2: move `pec_fill.py` into the PE tree, breaking the cycle; CTO reaches it through the registry. Item 4: PE writes decisions through the root API it already loads. Item 7: PE stops writing the root profile; campaign roster moves to a PE-owned file; the authority grant stays. Items 5, 6, 8: PE registers its suites and targets | Phase 1 allowlist reaches zero for code and config; a scratch checkout with the PE tree removed passes the root suites and `OPEN_PR=0 make pr` | Medium: L4 receipt identity changes shape; the `/lcto-pec` contract strings move | Law `:1863-1870` says PE reads its authority from the profile block: keep that; only the write and roster move |
| 5 | One runtime | Per D2: make one of root `autonomy/runtime` and `peer_execution/autonomy/` the implementation, the other a consumer; end the package-name collision; 4/2 defaults read the execution profile | One scheduler, lease and state-store implementation; the reproduced `ModuleNotFoundError` cannot occur; PE suites green | Medium–high: PE's live campaign path | PE stays operational throughout; no dual-write |
| 6 | Harvest | Extract the §7 "Extract" rows into L2 with their tests; PE imports them back; move lessons into `learning/` | Each extracted capability has one implementation, its original tests, and a non-PE consumer or a recorded reason for having none | Medium | Blocked by D7 (Controller self-containment) |
| 7 | Host parity | Close Cursor's four missing checks and the MCP publish gap; decide role gates on Cursor; in-session detection that the hosted installer ran; declare Codex/Gemini/Manus status | §5 matrix has no unexplained `A` or `—` in a supported column | Medium: gate changes on a live host | Each gate change separately authorized |
| 8 | Gate coherence | Resolve C4, C5, C6; quoted-text and unparseable-wrapper false positives; test the shipped merge mode | Probes in lane 02 give one answer per command in every mode; false-positive cases from this audit pass | High: safety gates | One change per PR; never-waive set preserved |
| 9 | Eviction readiness | Only if D1 re-laws eviction: receipt with a git recovery revision (the `reports/legacy-retirement` precedent), decision on `/lcto-pec` and `/l9-plan` | §8 shows no row marked Lost or Breaks | — | Separate authorization |

**Sequencing around active work** [L]: no open Cursor-Governance PR touches autonomy, PE, modes or gates (three open: two dependabot, docs-only #2410). The collision risk is the merge rate on `ops/autonomy` (about ten merges on 2026-12-30). An unpublished local branch `fix/ordinary-native-task-admission` is named in `TODO.md:29`. The 12-20 agent-autonomy-assurance campaign stopped incomplete (P5 blocked on Cursor, P6 and P7 never run); phases 7 and 8 overlap it and should resume it, not restart it.

**Settled, not reopened here** [L]: L4 authorizes and does not validate; PE publishes once through `make pr` and never merges; autonomy semantics belong to the Foundation; the lane graph is the CTO readiness authority (ADR-0063); `l9-pr-audit` is the single audit methodology; memory complements State and does not back it up; `make pr` is not to be edited.

### 9.3 Autonomy friction observed

| Who | Friction | Kind |
|---|---|---|
| Every agent | 13 of 45 ask/stop/confirm requirements are stale or over-broad (ask-before-push, Cursor STOP, "confirm if risk > low", rule 75 "wait for approval", rule 40 "Igor approval") | Unnecessary escalation |
| Every agent | Gates denied read-only audit commands four times in this session: a loop misread as force-push, a quoted string matched by the isolation gate, `GATE_WRAPPER_UNPARSEABLE` on a compound command, and a file-name guard | False positives [O] |
| Every agent | `disabled` merge mode blanket-denies clean-tree reset and leased force-push with no working escape | Unsatisfiable |
| Auditor | No admitted route to publish its bundle: `session_role.host_attestation` always refuses, and the carrier session is unnamed | Unsatisfiable |
| Auditor | Needs a merged `cto-grants.json` PR before any finding can be delivered | Ordering |
| Swarm child | Must spell `PR_REMEDIATE=1`, which the publisher then overrides | Ceremony without effect |
| Master CTO | "Authors no commits" exists only in a rule that contradicts the commit rule | Contradiction |
| Native subagent on Claude | Rule 77's admission and result contract has no hook; advisory only | Host gap |
| Commissioned child | Cannot enter `/l9-coding-agent` | Founder-reserved, unanswered [L] |

Lower concurrency limits that are **not** defects: PEC 8 dispatches and 8 containers, one writer per lineage, CTO pool caps 5/10, one auditor. Each has a recorded operator ruling.

---

## 10. Founder decision register

Only decisions that no evidence, law or prior ruling settles. Everything else in this report is CTO-decidable once implementation is authorized.

| # | Decision | Why it is yours | Evidence |
|---|---|---|---|
| D1 | Is Program Execution an eventual eviction target again? | Standing law (2026-11-13) forbids planning its removal; your mission statement reverses it | `CANONICAL_LAW.md:2003-2016`; `AGENTS.md:2666` |
| D2 | Which package owns the shared autonomy runtime: root `autonomy/` or `peer_execution/autonomy/`? | Live law names both | `AGENTS.md:158-161` vs `CANONICAL_LAW.md:1308` |
| D3 | End state of merge authority: `disabled`, `scoped` or `strict`? | Merge authority is reserved to you; L9-ORG-007 is blocking while the switch is off | `ops/config/merge-authority.json` ("accepted gap"); `TODO.md:53` |
| D4 | Should standing rulings that exist outside law be lawed or withdrawn? | They bound agent authority but sit in memory or campaign files: the 2026-12-16 AUTONOMY-ENVELOPE ruling, `OPERATOR_DELEGATION.md`, DR16/DR22, the `MODE.yaml` standing authorizations | Ruling not found in the tree; rules 90/93 contradict it |
| D5 | Does `/lcto-pec` survive a PE removal, and which "PEC" does the mandate mean? | It is the one role wholly dependent on PE | §7 preamble, §8 |
| D6 | Is the Autonomy Surface Profile configuration (gates must read it) or projection (text), and should the Foundation own its shape? | Changes the authority model; the Foundation has a `governance_profile` slot with no schema | lane 03 §1; `identity_model.yaml:75` |
| D7 | Is the Controller template still a self-contained distributable? With it: the seven advisory policy files and the Mission route — bind, park or retire? | Gates every extraction in phase 6 | lane 06 |
| D8 | Which hosts are supported: are Codex, Gemini and Manus governed surfaces, and is the swarm protocol supported on Cursor? | Decides whether missing gates are defects or scope | §5 |
| D9 | The auditor's publication model and who carries its bundle | Auditor rulings are yours ("never blocking", the stand-down); the current route is unsatisfiable | lane 04; memory record of PR #2461 |

**Foundation gaps, routed to admission and not decided locally:** no schema for the governance profile; no scale for A4/M4/L4 labels; no owner for execution personality, concurrency caps, leases, claims or readiness (ADR-035 decision 5 leaves leases and merge semantics to consumers); twelve local roles against one Foundation role term; "authorization ceiling" and "reserved decision" used in law but not vocabulary; no record of which consumers should bind `autonomy@1`; ADR-061's `decided_by` caller left to a later release; whether `bounded_replanning` is irreducible to the Program Lock.

---

## 11. Lane reports and limits

All under `/tmp/claude-0/s/034950865684/scratchpad/audit/`:

| File | Lane |
|---|---|
| `01-root-autonomy-package.md` | Root `autonomy/` package, 62 seams |
| `02-ops-autonomy-gates.md` | Effect gates, 38 seams, probes |
| `03-profiles-concurrency.md` | Surface profile, levels, caps, hosts |
| `04-role-modes.md` | Role activation and enforcement |
| `05-foundation.md` | Foundation admission and consumption |
| `06-pec-core.md` | PEC core, 37-row salvage table |
| `07-pec-periphery.md` | PEC adapters, scripts, container, usage evidence |
| `08-dependency-graph.md` | Edge tables and cut set |
| `09-doctrine.md` | 28 contradictions, 45 escalations, stale references |
| `10-config-census.md` | 178 variables, `ops/config/` switches, live environment |
| `11-host-enforcement.md` | Hooks and the host matrix |
| `12-history.md` | ADRs, campaigns, active work, settled questions |
| `13-verification.md` | Tests, CI coverage, validators |

**Limits.**
- Static inspection plus read-only validators and pure-function probes. No test suite was run (`full suite NOT RUN`, by the audit's own constraint).
- I re-verified ten pivotal claims ([V]); the rest stand on lane reports with `path:line`.
- The local clone is shallow (50 commits); 30-day activity figures come from the REST commits API and count branch churn.
- One host observed live. Cursor, Claude CLI, VS Code, cloud child sessions, Codex, Gemini and Manus are from registration and code only.
- Lanes disagree in two small places: `open_pr_after_gate.sh` line range (1194 vs 1196), and lane 13 reports `verify_account_env.py` absent where lane 10 finds it under `environment/agents/adapters/claude-code/`.
- UNKNOWN: PE use after about 2026-12-10; whether an instantiated Controller exists outside the tree; the Core nightly leg for this repository; whether an agent can persist a breakglass variable into the hook environment; which of the two runtimes is stronger.
- The prompt router proposed the wiring skill for this request; it was not used, because it is a mutation procedure and this audit is read-only.
