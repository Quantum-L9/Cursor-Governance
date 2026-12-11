# Lane PLANNER-SUCC-PRESTAGE — Planner successor binding pre-staged as patches

**Status:** pre-staged, not applied. The committed tree keeps only admitted bindings and adds
nothing outside this directory. Everything that depends on F-PLN-SV2 (downstream-rung PASS) or
F-PLN-DCB (admission of `l9.domain-consumer-binding/strategic-planner@2`) ships as a patch in
[`PLANNER-SUCC-PRESTAGE/`](PLANNER-SUCC-PRESTAGE/). This follows the AUTO-REBIND-PRESTAGE
precedent (#1913). Nothing here claims admission or authors a decision (L9-ADMISSION-001,
L9-PROMOTION-001; `authority_model` `self_admission_without_target_class_authority_forbidden`).

**Authority:** master CTO overnight sprint, 2026-12-11 02:03Z, lane brief
PLANNER-SUCC-PRESTAGE. Mode: coding-agent ACTIVE, `l9.projection/coding-agent-execution@1`,
bundle `@acbd296b0714` (source classes `l9.source/invariants@1`, `l9.source/contracts@1`,
`l9.source/authority-model@1`). Authority checkout `$HOME/.l9/authority/.github`, non-shallow,
HEAD = origin/main = `e2e0bab9fbc3da919c63e84d938eea3553b3f7e3`. Cursor-Governance base
`origin/main` `ff91fa7d18ac98599f171df24f80f2e76991883c`.

Inputs: [`planner-file-map.md`](../../12-10-26/successor-prep/planner-file-map.md) §1, §2, §4;
[`successor-prep/README.md`](../../12-10-26/successor-prep/README.md) §2;
[`12-10-25/planner-agent/`](../../12-10-25/planner-agent/) P01–P05 (P05 wins on conflict).

## 1. Coordinate state at `.github` `e2e0bab9`

| Id | Coordinate | State | Evidence |
|---|---|---|---|
| F-PLN-SV2 | `l9.projection/strategic-planner-value@2`, `l9.compose/strategic-planner-value@2` | **Admitted** in v3.55.0 (ADR-046, admission commit `88f6f96c2c1d7b61d7be3ede05df603f2174110b`, #349). Entries unchanged since then. **Activation waits on the downstream-rung PASS** that Foundation relays. #360 (`6c3b93ce`) made the rung evaluable: `verify_admission_evidence.py` now handles `reference_closure`. | `semantics/projection_profiles.yaml:3658-3722`, `semantics/composition_profiles.yaml:480-503`; ADR-046 "Prerequisites for activation", the third bullet |
| F-PLN-DCB | `l9.domain-consumer-binding/strategic-planner@2` | **Not admitted, not on main.** FND-L3 candidate `a4cebf8`, with CTO answers at `be29682` on `origin/claude-code-mobile/pensive-mccarthy-m5oeuu`. Variant B is primary (conditional `contracts-conformance@2`); variant A is the fallback. Its entrypoint stays `unresolved` until the skill declares `metadata.version` (OD-1). | `docs/candidates/planner-binding/README.md`, `records/strategic-planner@2.variant-B.yaml` at `be29682` |

Profile digests, computed with the producer's own `_canonical_digest` over the registered entry
(script `sv2_digests.py`, scratch only). The method reproduces the V1 lock's
`composition_profile_digest` `d2227cf3…fd14` exactly.

| Profile | Digest (at `88f6f96c` and `e2e0bab9`) |
|---|---|
| `l9.projection/strategic-planner-value@2` | `sha256:6e8d62f1aac6a9ab751cb24355bac048d74a5103d63fe8612d57b6b74f64301b` |
| `l9.compose/strategic-planner-value@2` | `sha256:03720697e9cb728f6bd6c4eacd6d21b69da3c334d1c91f2437a6a4a134d70d23` |
| `l9.projection/strategic-planner-value@1` (history) | `sha256:0ccf2184b5b01f3bb892bf956f5e3d810b1f30073127a0d25b3e6c29f71014a5` |

## 2. Patches

Apply the patches in order. Each one is stacked on the one before it.

| # | File | Trigger | Base | Files | sha256 |
|---|---|---|---|---|---|
| 1 | [`od1-skill-version.patch`](PLANNER-SUCC-PRESTAGE/od1-skill-version.patch) | none (OD-1 owner value; see §5) | `ff91fa7d` | 1 | `3db883d724a05e2e3d04a421bf21810fb35f72d7562658298c07b6f03b6ece34` |
| 2 | [`sv2.patch`](PLANNER-SUCC-PRESTAGE/sv2.patch) | (a) F-PLN-SV2 PASS | `ff91fa7d` + 1 | 10 | `0e10a218bd3c02271c699cef8a2cc86429e04f4c94752793fa92a209cab5534f` |
| 3 | [`dcb.patch`](PLANNER-SUCC-PRESTAGE/dcb.patch) | (b) F-PLN-DCB admission | `ff91fa7d` + 1 + 2 | 5 | `5ef532c17637dcad06a21a07ad211b9abd69d81058b9a7ea51ef5a8134a50f7d` |

`git apply --check` passes for each patch in order on `ff91fa7d` (§6). `dcb.patch` is stacked on
`sv2.patch`: they share hunks in `SKILL.md` and in `produce_projection_bundle.py`. If (b) arrives
before (a), apply 2 and 3 together. The SV@2 binding is already admitted, and DCB@2 retains it
for the two authority nodes (FND-L3 OD-2).

## 3. File-map rows → staged change

Every row of planner-file-map §1, §2 and §4 that waits on F-PLN-SV2 or F-PLN-DCB:

| Row (file map) | Waits on | Staged change | Patch |
|---|---|---|---|
| `governance/planner-mode/MODE.yaml` | DCB | `selection.basis` and the six `basis:` lines `strategic-planner@1` → `@2`. Rewrites the basis comment (identity kept, entrypoint, conditional domains loaded per task by the skill, retained role projections not mode selections). Version 1.1.0 → 1.2.0. The seven projections and the activation are unchanged. `<RELEASE>, <ADR>` tokens are filled in §4b. | 3 |
| `commands/planner.md` | DCB | Required-set sentence `@1` → `@2`. The table is unchanged, because the six refs are identical. | 3 |
| `ops/autonomy/planner_mode.py` | DCB | Docstring coordinates `@1` → `@2` with `<RELEASE>, <ADR>`. **No code change.** The SV appraisal's `SOURCE_PROJECTION` stays `strategic-value@1`: it reads the qualitative domain, which @2 still requires (P05 F1, :805-822). | 3 |
| `projection_mode.py` | none | no change (P05:621-623) | — |
| Six domain projection bindings | DCB (version reconciliation only) | **No change.** DCB@2 requires the same six refs at the same versions (variant B record). | — |
| `generated/governance/domain_bindings/strategic_planner/` | DCB | Not stageable. Producer output at the admitted revision; §4b step 4. | — |
| `generated/governance/strategic_planner_value/` | SV2 | Not stageable. Producer output; §4a step 2. | — |
| `generated/governance/strategic_planner_interaction/` | SV2 row | **No change.** `strategic-planner-interaction@1` has no successor. P05:361-366 creates it only "if required", and DCB@2 retains it only per task (OD-3). | — |
| `tools/authority/produce_projection_bundle.py` `BUNDLES` | SV2 | Registers `l9.projection/strategic-planner-value@2` → `l9.compose/strategic-planner-value@2`, output `generated/governance/strategic_planner_value`. | 2 |
| `tools/authority/produce_projection_bundle.py` `BINDINGS` | DCB | Registers `l9.domain-consumer-binding/strategic-planner@2` → `generated/governance/domain_bindings/strategic_planner`. | 3 |
| `verify_canonical_binding.py`, `verify_architecture_intelligence.py` | none | no change (reuse) | — |
| `.github/workflows/l9-projection-bundle-verify.yml`, `…-trusted-replay.yml` (SV) | SV2 | Adds the `strategic_planner_value` path filter, matrix entry (profile `strategic-planner-value@2`) and the three domain-adapter conditions. The adapter resolves `governance/projection-bindings/strategic-planner-value.yaml`. The trusted driver is untouched (M3). | 2 |
| Same workflows (binding replay) | DCB | **Not staged; gap.** The trusted driver replays `--profile` only, and no binding bundle (`coding-agent@1` included) has a replay entry. Adding one changes the trusted driver, which M3 forbids before merge. Raised as a CTO-QUESTION. | — |
| (new) `governance/projection-bindings/strategic-planner-value.yaml` | SV2 | The binding the domain adapter needs. Pins both §1 digests. Decision records cite ADR-046 / `88f6f96c` (an admission that exists). `load_condition` is a quantified SV claim in the skill, not planner mode. `historical_v1_profile_as_current_law: forbidden`. | 2 |
| `skills/l9-strategic-plan/SKILL.md` version | DCB (OD-1) | `metadata.version: 1.0.0`. **The value is the OD-1 owner's to confirm.** It does not depend on admission, and DCB@2's entrypoint cannot resolve without it. | 1 |
| `SKILL.md` binding paragraph | DCB | Replaces "@1 blocked, successor future" with the @2 binding sentence. Admission ≠ activation; the bundle and replay stay gates. | 3 |
| `SKILL.md` SV paragraph | SV2 | Current SV context is @2 (v3.55.0); V1 is historical replay only, never a fallback. | 2 |
| `integrations/CANONICAL_AUTHORITY_BINDING.yaml` | DCB | **No change (D3).** P05:434-445 prefers referencing a common `governance/` declaration over a skill copy. That declaration is `governance/planner-mode/MODE.yaml` plus the binding bundle lock, and SKILL.md now names both. G-P9 stays recorded. | — |
| `references/l9-consumer-binding.md` | DCB | **No change in the pre-stage.** P05:1708-1716 and :1751 replace the blocked-handoff text only after qualification (P11). §4b step 7. | — |
| `references/strategic-value-admitted-binding.md` | SV2 | Current = v3.55.0 @2 coordinates and digests, the binding path and load condition. V1 becomes a historical section. Activation steps name the V2 lock and its pending refusal. Evidence status: V2 is Unknown until the rung PASS. | 2 |
| `references/l9-memory.md` | none | no change (P8, common Memory campaign) | — |
| `scripts/verify_sv_binding.py` | SV2 | **Migration with V1 retired as current law.** A `GENERATIONS` table: `v2` current, `v1` `historical_replay_only`. The default verifies V2. V1 runs only with `--historical v1`. Reports carry `generation` and `law_status`. A pending lock refuses with `ADMISSION_LOCK_PRODUCER_DIGESTS_UNRECORDED`. A blocked V2 run never retries V1. Every V1 protection is kept for both generations: five-class coverage, digest lock, receipts, composition provenance, the L9-SV-001/002 law-creep guard, the claim gate (P05:853-883: "do not delete the old verifier before its protections survive"). | 2 |
| `references/strategic-value-admission-lock.json` | SV2 | **No change.** It is the historical V1 lock, kept for replay (P05 F3 item 7). | — |
| (new) `references/strategic-value-admission-lock.v2.json` | SV2 | Release v3.55.0, `88f6f96c`, ADR-046, both profile digests. `status: pending_…`, with the producer digests and compiler revision `null` until §4a step 3. | 2 |
| `references/strategic-value-binding-manifest.template.json` | SV2 | Request schema v1 → v2 | 2 |
| `README.md` (skill) | SV2 | The `verify_sv_binding.py` sentence names @2 and `--historical v1` | 2 |
| `references/strategic-value-alignment-verification.md` | SV2 | **No change.** It is a dated 2026-11-08 receipt, historical by construction. | — |
| `check_sv_assessment.py`, `compare_sv_claims.py`, `validate_working_plan.py`, `evaluate_behavior.py`, method references | none | no change (P05 F4) | — |
| §4 tests: `scripts/test_sv_binding.py` | SV2 | **Not in the patch: the file is auditor-authored** (the binding gate refuses builder edits; ONE PR PER LANE). Its `setUp` reads the default lock with a v1 request and asserts release `v3.32.0`, so it pins V1 as current law. With `sv2.patch` applied, all 13 cases fail with `ADMISSION_LOCK_PRODUCER_DIGESTS_UNRECORDED`. Even after §4a step 3 fills the lock they still fail on the request schema and release. **Auditor migration needed (Q3):** run the 13 cases as historical replay (`generation="v1"`, `lock_path` = the V1 lock), and rerun them for `v2` against a recorded synthetic lock. Add cases for: the report carries `generation`/`law_status`; current is v2 and `HISTORICAL_GENERATIONS == ("v1",)`; the shipped pending V2 lock refuses; a blocked V2 run never falls back to V1; a V2 request is refused as a V1 replay. A builder rehearsal of exactly that migration (not shipped) passed 30/30 against the patched verifier. | — (auditor) |
| §4 tests: `tests/ops/autonomy/test_planner_mode.py` | DCB | **No change.** The file is auditor-authored (the binding gate refuses builder edits). Its `@1` mention is a comment, and no assertion reads the basis. | — |
| §4 tests: `test_planner_sv_appraisal*.py`, other skill tests | none | no change | — |
| `governance/host-bindings/cursor.yaml:88` | — | **No change.** It cites `strategic-planner@1 … (:143)` as a historical line reference that stays true. | — |

## 4. Re-pin and qualification steps

### 4a. Trigger (a): Foundation relays F-PLN-SV2 **PASS**

**Trigger, and nothing earlier:** Foundation's relay that the downstream rung passes for
`l9.projection/strategic-planner-value@2` / `l9.compose/strategic-planner-value@2` at the
v3.55.0 subject (`check_admission_closure.py --require downstream` → pass, per FND-L4 task 1
acceptance). A FAIL relay stops here. Report it, and leave the patch unapplied.

1. On a branch off current `origin/main`, apply in order:
   `git apply docs/campaigns/convergence-12-10/lanes/PLANNER-SUCC-PRESTAGE/od1-skill-version.patch`
   (skip it if OD-1 has already landed), then `…/sv2.patch`. If a target moved since `ff91fa7d`, use
   `git apply -3` and keep each hunk's meaning.
2. **Produce the bundle** with the owning generator at the admitted revision and the compiler
   CI pins, the compiler whose lock binds v3.55.0. ADR-046 lists that as a prerequisite for
   activation:

   ```bash
   python tools/authority/produce_projection_bundle.py \
     --profile l9.projection/strategic-planner-value@2 \
     --authority-root "$HOME/.l9/authority/.github" --authority-revision <ADM_SV2> \
     --compiler-revision <compiler pin> --compiler l9-semantic-compiler \
     --output generated/governance/strategic_planner_value
   ```

   `<ADM_SV2>` is the `.github` revision Foundation's PASS names. It must be on protected main
   (trusted replay refuses anything else) and carry the §1 digests unchanged. Recompute them with
   `_canonical_digest`. If either differs, update
   `governance/projection-bindings/strategic-planner-value.yaml` and the V2 lock to the admitted
   value.
3. **Fill the V2 lock** `skills/l9-strategic-plan/references/strategic-value-admission-lock.v2.json`
   from the bundle the producer just wrote. Nothing is typed by hand:
   - `producer_projection_digests.<class>` = each component's `projection_digest` from
     `bundle.lock.json`
   - `producer_composition_digest` = its `composition_digest`
   - `producer_compiler_revision` = `producer.revision`
   - `admission_revision` = `authority.revision` (that is, `<ADM_SV2>`).
     `verify_sv_binding.py` matches this field against the manifest's `authority_revision` and
     every receipt's governing revision, so it must name the revision the bundle was produced
     at. When `<ADM_SV2>` ≠ `88f6f96c…`, add `adr_admission_commit:
     88f6f96c2c1d7b61d7be3ede05df603f2174110b`, which keeps ADR-046's admission commit
     separately. The verifier does not read that field.
   - `status` = `admitted_source_digests_from_qualified_producer_run_not_consumer_binding`
   - append the bundle lock path to `evidence_paths`

   The auditor's migrated `test_sv_binding.py` (Q3) must then check that the shipped lock reads
   and that every digest is `sha256:` plus 64 hex characters. The no-fallback case keeps its
   intent with a pending lock in tmp. Builders do not edit that file.
4. Verify:
   `python skills/l9-global-architect/scripts/verify_architecture_intelligence.py --binding governance/projection-bindings/strategic-planner-value.yaml --mode admitted --authority-root "$HOME/.l9/authority/.github"`
   must report `ADMITTED_AND_CURRENT`. A consumer replay with real artifacts is
   `verify_sv_binding.py --authority-root … --manifest …` → `CANONICAL_BINDING_VERIFIED`.
5. Run the §6 targeted tests, scoped-commit, then `authorize-release` and `PR_REMEDIATE=0 make pr`.
   CI's bundle verify and trusted replay run `strategic_planner_value` at `<ADM_SV2>`.

### 4b. Trigger (b): F-PLN-DCB **admitted**

**Trigger, and nothing earlier:** `l9.domain-consumer-binding/strategic-planner@2` is on
`.github` protected main in `semantics/domain_consumer_bindings.yaml` at an admitted release,
with its ADR and the owner's ADMIT on main. The FND-L3 candidate commit is not that event, and
neither is a merge of a candidate package.

1. Pre-checks against the admitted record:
   - `consumer.identity: strategic-planner`
   - `repository_ref: l9.repository-registry/global@1#cursor-governance`
   - `entrypoint` resolved to `skills/l9-strategic-plan/SKILL.md`, `skill_name: l9-strategic-plan`,
     and a `skill_version` equal to SKILL.md `metadata.version`
   - `requires` is the six refs in MODE.yaml
   - `entrypoint` and `predecessor_migration_dispositions` are no longer in `unresolved`

   If the entrypoint is still unresolved (OD-1 not landed) or a disposition is still open,
   activation stays BLOCKED. Report it and stop.
2. Apply `od1-skill-version.patch` and `sv2.patch` if not yet applied, then `dcb.patch`.
3. Replace each `<RELEASE>, <ADR>` token with the admitted release and ADR: two in
   `governance/planner-mode/MODE.yaml`, one in `ops/autonomy/planner_mode.py`, one in
   `tools/authority/produce_projection_bundle.py`. Then run `grep -rn '<RELEASE>\|<ADR>'`; it
   must print nothing. If the admitted record selects variant A (`contracts-conformance@1`), the
   MODE.yaml comment line naming `contracts-conformance@2` changes to `@1`. Nothing else depends
   on the variant.
4. **Produce the binding bundle** with the owning generator:
   `python tools/authority/produce_projection_bundle.py --binding l9.domain-consumer-binding/strategic-planner@2 --authority-root "$HOME/.l9/authority/.github" --authority-revision <ADM_DCB> --compiler-revision <compiler pin> --compiler l9-semantic-compiler`
   It writes `generated/governance/domain_bindings/strategic_planner/`. The lock records the
   cross-domain composition blocker (`CROSS_DOMAIN_COMPOSITION_REASON`); do not imply a composed
   view.
5. Verify the mode:
   `planner_mode.py on --workspace "$PWD" --authority-root "$HOME/.l9/authority/.github"`
   must report ACTIVE with the seven loads. The SV appraisal (`planner_mode.py appraise`) is
   unchanged.
6. Binding replay coverage: when the shared trusted-tooling lane ships `--binding` replay,
   add `domain_bindings/strategic_planner` to its inventory. Until then, report it as open
   (P05 M2–M3; §5 Q2).
7. **After qualification (P10)**, not at apply: replace the blocked-handoff procedure in
   `skills/l9-strategic-plan/references/l9-consumer-binding.md` and README step 2 with the
   qualified consumer procedure. Retire the `strategic-planner@1` current-use language (P11,
   P05:1708-1716).
8. Run the §6 targeted tests, scoped-commit, then `authorize-release` and `PR_REMEDIATE=0 make pr`.

## 5. Decisions and open questions

- **D1: patches, not committed rebinds.** The DCB@2 coordinate is absent from `.github` main. The
  SV@2 bundle cannot be produced or replayed before the rung PASS, and its V2 lock has no
  producer digests. Committing either would bind an unadmitted coordinate or an unverifiable
  bundle.
- **D2: patches stacked od1 → sv2 → dcb.** The order is DCB@2 retaining SV@2 (OD-2) and the
  shared hunks in `SKILL.md` and the producer.
- **D3: no skill-local integration declaration.** P05:434-445 prefers a common `governance/`
  declaration, which here is MODE.yaml plus the binding bundle lock. This avoids a second
  maintained copy (L9-OWNER-001).
- **D4: SV@2 is a skill-conditional context, not a mode selection** (P05 B5, D3). Planner mode
  keeps its seven required loads. No `projection_mode.py` change.
- **D5: the V2 lock refuses while pending.** A lock with `null` digests is not a lock. The
  verifier blocks with a named reason instead of passing on a missing value (L9-UNKNOWN-001).
- **D6: placeholders only for facts that do not exist yet** (`<RELEASE>`, `<ADR>`, `<ADM_*>`).
  Every digest that exists is computed and pinned.
- **Q1 (CTO-QUESTION): OD-1.** Who confirms the skill version value (`1.0.0` proposed), and may
  `od1-skill-version.patch` land ahead of admission? It is admission-independent but outside
  this lane's write paths.
- **Q3 (CTO-QUESTION): auditor-owned SV binding test.** Retiring V1 as current law needs the
  auditor to migrate `skills/l9-strategic-plan/scripts/test_sv_binding.py` (row above). Until
  then, `sv2.patch` cannot land green. Which auditor lane takes it, and does it ride on the
  §4a PR?
- **Q2 (CTO-QUESTION): binding-bundle trusted replay.** It needs a `--binding` route in the
  trusted driver. That is cross-lane, and M3 forbids changing it before merge.

## 6. Verification

Targeted tests (full suite NOT RUN; the gate leaves it to CI):
`tests/ops/autonomy/test_planner_mode.py`, `test_planner_sv_appraisal.py`,
`test_planner_sv_appraisal_audit.py`, `test_strategic_value_reach.py`, `test_architect_mode.py`,
`test_cto_sv_appraisal.py`, `test_g28_contracts_conformance_v2_rebind.py`,
`tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`,
`tests/skills/l9_pr_audit/test_canonical_authority_binding.py`,
`tests/tools/authority/test_produce_binding_bundle.py`, and the skill's
`scripts/test_{sv_binding,sv_assessment,sv_compare,validate_working_plan,evaluate_behavior,policy}.py`.

- **This branch** (patches not applied; the tree equals `origin/main` `ff91fa7d` outside this
  directory): **377 passed, 0 failed.**
- **od1 + sv2 + dcb applied** on `ff91fa7d`, in order: `git apply --check` passes for each.
  `validate_skill_pack.py skills/l9-strategic-plan` reports PASS. Result: **364 passed, 15
  failed.** The two extra collected cases are G28's parametrization over the new SV@2 entry.
  Every failure is listed:

| Test | Cause | Clears at |
|---|---|---|
| `test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[…strategic-planner-value@2]` | `generated/governance/strategic_planner_value/bundle.lock.json` absent | §4a step 2 (admission/PASS only) |
| `…::test_each_produced_bundle_matches_its_lock_byte_for_byte[…strategic-planner-value@2]` | same | §4a step 2 (admission/PASS only) |
| `…::test_all_fifteen_bundles_are_produced_none_excluded` | registry has 16 bundles, and the bundle is absent | §4a step 2 produces it. The test's count of fifteen must become sixteen; its owner moves the count (check authorship before editing) |
| `skills/l9-strategic-plan/scripts/test_sv_binding.py::BindingTests::*` (13 cases) | auditor-authored test pins V1 as current law (§3 row) | **Not admission-only:** auditor migration (Q3), then §4a step 3 |

- The DCB hunks cause no failure: no test reads the basis, and the `BINDINGS` registration is
  only read by `--binding`. DCB@2 qualification (§4b steps 4-5) needs the admitted record,
  which is not testable before admission.
- A rehearsal of the `verify_sv_binding.py` migration against a builder-authored migrated test
  (not shipped, because the file is the auditor's) passed 30/30.
