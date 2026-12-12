# Planner successor — file map (read-only prep)

Scope documents are in [`docs/campaigns/12-10-25/planner-agent/`](../../12-10-25/planner-agent/), cited as `P01:`…`P05:<line>`. The brief named `docs/campaigns/planner-agent/`; that path does not exist (README §5 G-P0).
Repository state: Cursor-Governance `828ee72e`; authority `Quantum-L9/.github` `55eb7aad`.
Admission coordinates (`F-*`) are defined in [README.md §2](README.md#2-foundation-admission-coordinates).

Each row gives the artifact as it exists today (path:line), the disposition the scope documents ask for, and the admission coordinate it waits on. "none" means the step does not need Foundation admission. Where P02 conflicts with P01/P04/P05, this map follows P05, because P05 is the downstream PR scope. The conflict is recorded in README §5.

## 1. Mode, command and projection consumption

| Artifact (today) | What it is today | Scope disposition | Waits on |
|---|---|---|---|
| [`governance/planner-mode/MODE.yaml`](../../../../governance/planner-mode/MODE.yaml) :14-16, :25-32 (skill `l9-strategic-plan`, "not the Plan Keeper"), :33-45 activation, :46-60 basis comment (`strategic-planner@1`, legacy profiles not selected), :61-95 seven required projections, :96-103 no-fallback activation, :104-120 plan access via Memory, :171-252 SV appraisal | Mode contract `l9.cursor-governance.planner-mode/v1`, `status: complete` (:63) | CHANGE: rebind from `strategic-planner@1` to the admitted successor (P05:565-567, P05:1755) | F-PLN-DCB |
| [`commands/planner.md`](../../../../commands/planner.md) :1-62 | `/planner` entrypoint: on/status/off, bound-projection table :15-29 | CHANGE: follow the rebinding (P05:1756) | F-PLN-DCB |
| [`ops/autonomy/planner_mode.py`](../../../../ops/autonomy/planner_mode.py) :1-26, :45-60 (`l9.planner-sv-appraisal/v1`), :112 `check_appraisal`, :185 `appraise`, :254-283 `PlannerMode` | Mode control plus the 8-question qualitative SV appraisal | REUSE the appraisal; reconcile its coordinates (P05:106, P05:809-822, P05:1767) | F-PLN-DCB |
| [`ops/autonomy/projection_mode.py`](../../../../ops/autonomy/projection_mode.py) :134-135, :690-711, :836-867, :942-946 | Shared mode lifecycle | PRESERVE. Change it only if strictly needed (P05:621-623, P05:1766) | none |
| [`governance/projection-bindings/strategic-planning-context.yaml`](../../../../governance/projection-bindings/strategic-planning-context.yaml) :13, :16, :30, :34 (`consumer: plan_keeper`), :35, :66-86 (admit at `1f034a9`, ADR-032) | Binds `strategic-planning-context@2`, already admitted (v3.35.0) | REUSE and qualify (P01:232-242, P04:666-670) | none |
| `governance/projection-bindings/{strategic-value,architecture,signals,governance,evidence-provenance,capabilities-dependencies}.yaml` (each `status: active` :16, ref :27) | The six domain bindings planner mode loads | REUSE. Reconcile versions with any admitted successors (P04:383, P05:1768) | F-PLN-DCB, for version reconciliation only |
| [`generated/governance/strategic_planning_context/`](../../../../generated/governance/strategic_planning_context/) and `generated/governance/domain_{strategic_value,architecture,signals,governance,evidence_provenance,capabilities_dependencies}/` | Producer bundles pinned at `acbd296` | REUSE. Do not duplicate (P05:321-332, P05:369) | none |
| `generated/governance/domain_bindings/strategic_planner/` | **Absent** (`domain_bindings/` does not exist yet) | CREATE through the producer (P05:290-298) | F-PLN-DCB |
| `generated/governance/strategic_planner_value/`, `.../strategic_planner_interaction/` | **Absent** | CREATE only "if required" (P05:361-366) | F-PLN-SV2 |
| [`tools/authority/produce_projection_bundle.py`](../../../../tools/authority/produce_projection_bundle.py) :12, :130-140 `BINDINGS` (only `coding-agent@1`), :632 `--binding` | Shared producer. Records the cross-domain composition blocker | CHANGE: register the Planner successor in `BINDINGS` (P05:288, P05:1763) | F-PLN-DCB |
| [`skills/l9-coding-agent/scripts/verify_canonical_binding.py`](../../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py) | Shared consumer verifier | REUSE. Add no new verifier (P05:479-490, P05:1764) | none |
| [`skills/l9-global-architect/scripts/verify_architecture_intelligence.py`](../../../../skills/l9-global-architect/scripts/verify_architecture_intelligence.py) | GAR binding verifier | REUSE (P05:1765) | none |
| `.github/workflows/l9-projection-bundle-verify.yml`, `.github/workflows/l9-projection-bundle-trusted-replay.yml` | Bundle CI and trusted replay | CHANGE: close the Planner replay-coverage gaps (P05:1596-1636) | F-PLN-DCB |
| [`governance/authority-bindings/org-invariants.yaml`](../../../../governance/authority-bindings/org-invariants.yaml) :48-53 | Planner role block | UNCHANGED (no scope reference) | none |

## 2. Skill

| Artifact (today) | What it is today | Scope disposition | Waits on |
|---|---|---|---|
| [`skills/l9-strategic-plan/SKILL.md`](../../../../skills/l9-strategic-plan/SKILL.md) | The planner's skill (MODE.yaml:28). No `skill_version` (P04:305) | CHANGE: publish the bound version (P05:1750, P05:1757). Sole current Planner (P05:1699) | F-PLN-DCB |
| `skills/l9-strategic-plan/integrations/CANONICAL_AUTHORITY_BINDING.yaml` | **Absent** | CREATE, or reference a common `governance/` declaration instead (P05:434-445, P05:1754). P05 is inconsistent on this (README §5 G-P9) | F-PLN-DCB |
| [`references/l9-consumer-binding.md`](../../../../skills/l9-strategic-plan/references/l9-consumer-binding.md) | Blocked-handoff procedure | CHANGE after qualification only (P05:1708-1716, P05:1751) | F-PLN-DCB |
| [`references/strategic-value-admitted-binding.md`](../../../../skills/l9-strategic-plan/references/strategic-value-admitted-binding.md), [`references/l9-memory.md`](../../../../skills/l9-strategic-plan/references/l9-memory.md) | Binding and Memory references | CHANGE (P05:1752-1753) | F-PLN-SV2 / none |
| [`scripts/verify_sv_binding.py`](../../../../skills/l9-strategic-plan/scripts/verify_sv_binding.py), [`references/strategic-value-admission-lock.json`](../../../../skills/l9-strategic-plan/references/strategic-value-admission-lock.json) | Strategic-value V1 binding and lock | MIGRATE, then retire the V1 current-law fallback. Keep historical locks (P05:853-883, P05:1780) | F-PLN-SV2 |
| `scripts/check_sv_assessment.py`, `compare_sv_claims.py`, `validate_working_plan.py`, `evaluate_behavior.py` | SV checks, plan validator, behavior receipt ledger | PRESERVE / REUSE (P05:887-888, P05:1090-1091, P05:1781-1785, P05:1940) | none |
| `references/{branch-reasoning,source-and-placement,priority,artifact-assurance,acceptance-probes}.md`, `references/behavioral-cases.json` | Method references | RECONCILE, do not replace (P05:766-776) | none |
| `skills/l9-plan/`, `skills/l9-plan-simple/` | Execution planners | KEEP independent (P05:1702) | none |
| `l9-planner-agent` (WIP #32, outside this repository) | Historical donor | DEMOTE to design lineage (P01:121, P05:1698). P02:33 says the opposite (README §5 G-P1) | none |

## 3. Plan Keeper

| Artifact (today) | Finding | Scope disposition | Waits on |
|---|---|---|---|
| Plan Keeper implementation, CLI, storage | **Absent.** "Plan Keeper" exists only as the consumer id `plan_keeper` ([`strategic-planning-context.yaml:34`](../../../../governance/projection-bindings/strategic-planning-context.yaml)) and as role text: `governance/cto-mode/MODE.yaml:106,126`, `governance/architect-mode/MODE.yaml:105`, `governance/planner-mode/MODE.yaml:31,95,119`, `ops/autonomy/planner_mode.py:6`, `skills/l9-strategic-plan/SKILL.md:17` | None of the five scope documents asks for a Plan Keeper implementation. Plan mutation stays a `strategic_plan_revision_candidate` the Plan Keeper admits (MODE.yaml:104-120). "Rehydrate the existing Plan" is stage 7 (P05:2145-2163) | UNKNOWN (README §5 G-P10) |

## 4. Tests

| Path | `def test_` count |
|---|---|
| `tests/ops/autonomy/test_planner_mode.py` | 9 |
| `tests/ops/autonomy/test_planner_sv_appraisal.py` | 12 |
| `tests/ops/autonomy/test_planner_sv_appraisal_audit.py` | 2 |
| `skills/l9-strategic-plan/scripts/test_*.py` (evaluate_behavior 3, policy 1, sv_assessment 19, sv_binding 12, sv_compare 8, validate_working_plan 1) | 44 |
| Plan Keeper tests | absent |

Related: `tests/ops/autonomy/test_strategic_value_reach.py`, `test_architect_sv_appraisal.py`, `test_cto_sv_appraisal.py`, and `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`.

## 5. Authority side (`Quantum-L9/.github` @`55eb7aad`, read-only)

| Coordinate | Where | State |
|---|---|---|
| `l9.domain-consumer-binding/strategic-planner@1` | `semantics/domain_consumer_bindings.yaml:133-166` | Exists but blocked: `repository_ref: unresolved`, `entrypoint: unresolved`, each `blocks: binding_activation` |
| `strategic-planning-context@2` | `semantics/projection_profiles.yaml:2842` | Admitted, v3.35.0 (ADR-032) |
| `strategic-planner-value@1` / `strategic-planner-interaction@1` | `projection_profiles.yaml:2652`, `:2724` | Admitted, v3.32.0 / v3.33.0 (historical) |
| `strategic-planner-value@2` + `l9.compose/strategic-planner-value@2` | `projection_profiles.yaml:3658`; `composition_profiles.yaml:480` | Pending: in the v3.55.0 cumulative subject, not admitted |
| `l9.domain-consumer-binding/strategic-planner@2`, `.../chatgpt@1` | — | **Absent.** To be created and admitted by the `.github` planner PR (P04:297, P04:1176-1180). Not in the v3.55.0 subject |
