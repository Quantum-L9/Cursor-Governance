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
| 1 | [`od1-skill-version.patch`](PLANNER-SUCC-PRESTAGE/od1-skill-version.patch) | applied in the same PR as 2 (CTO ANSWER Q1; `1.0.0` confirmed) | `ff91fa7d` | 1 | `3db883d724a05e2e3d04a421bf21810fb35f72d7562658298c07b6f03b6ece34` |
| 2 | [`sv2.patch`](PLANNER-SUCC-PRESTAGE/sv2.patch) | (a) F-PLN-SV2 PASS | `ff91fa7d` + 1 | 23 (incl. 12 produced bundle files) | `4b55e6a0eaf6160bd24553c59eb7c1cdf595f27861bce9ce33e54aed47370ff9` |
| 3 | [`dcb.patch`](PLANNER-SUCC-PRESTAGE/dcb.patch) | (b) F-PLN-DCB admission | `ff91fa7d` + 1 + 2 | 5 | `5ef532c17637dcad06a21a07ad211b9abd69d81058b9a7ea51ef5a8134a50f7d` |
| 4 | [`g28-repin.patch`](PLANNER-SUCC-PRESTAGE/g28-repin.patch) | with 2 (CTO ANSWER Q5) | `7d98f4d8` + 1 + 2 + 3 | 1 (`tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`) | `7cd6fbce4aa1256d5885218eb0f5ff8fa67ce01938f5d622884f123de7d14fb8` |
| 5 | [`test_sv_binding.founder.patch`](PLANNER-SUCC-PRESTAGE/test_sv_binding.founder.patch) | with 2; **founder applies** (auditor-authored file, CNV-25 precedent) | `7d98f4d8` + 1–4 | 1 (`skills/l9-strategic-plan/scripts/test_sv_binding.py`, base blob `a036a1fa`) | patch `66335eef38f91d89bb24e7f2d6a708c83c4a81a1e226967f32b556be5066627a`; resulting file `666c986ac911ec629f1f499a95c994356352788394c09307e6e2a4a9fa9c1cd1` |
| — | [`test_sv_binding.scratch-prerebind.patch`](PLANNER-SUCC-PRESTAGE/test_sv_binding.scratch-prerebind.patch) | **never apply**; preservation only (founder steering, 2026-12-11) | the resulting file of 5 | 1 (same file) | patch `1d4fc42478b22461f58f6859a24686e291be926e108c37e91a5ca3671916da88`; resulting file `fd073736e00146e4ffedea96b6d63e229d2f1f18cacf7755ad3417c1a756ee58` |

The last row preserves the uncommitted rewrite left in the scratch worktree
`/root/.l9/gov-worktrees/claude-code__planner-succ-prestage` before that worktree is
archived. It is the only content of that worktree that is not already on `main`: the pre-REBIND
variant of three `CurrentGenerationTests` cases, which assume the shipped V2 lock is still
pending. Patch 5 supersedes it, because the lock is now filled from the §4.0 producer run. It
applies on top of patch 5's resulting file and reproduces the scratch file byte for byte
(sha256 `fd073736…`).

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
| `generated/governance/strategic_planner_value/` | SV2 | **Staged (REBIND).** Produced by the existing producer with compiler `5226b027` at `88f6f96c`; 12 files (5 projections, composed view, 6 receipts, `bundle.lock.json`). Record in §4.0. | 2 |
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
| (new) `references/strategic-value-admission-lock.v2.json` | SV2 | Release v3.55.0, `88f6f96c`, ADR-046, both profile digests, and the five projection digests, composition digest and compiler revision `5226b027` copied from the produced `bundle.lock.json` (§4.0). The pending-lock refusal in the verifier remains for any future lock that is not yet recorded. | 2 |
| `references/strategic-value-binding-manifest.template.json` | SV2 | Request schema v1 → v2 | 2 |
| `README.md` (skill) | SV2 | The `verify_sv_binding.py` sentence names @2 and `--historical v1` | 2 |
| `references/strategic-value-alignment-verification.md` | SV2 | **No change.** It is a dated 2026-11-08 receipt, historical by construction. | — |
| `check_sv_assessment.py`, `compare_sv_claims.py`, `validate_working_plan.py`, `evaluate_behavior.py`, method references | none | no change (P05 F4) | — |
| §4 tests: `scripts/test_sv_binding.py` | SV2 | **Not in the patch: the file is auditor-authored** (the binding gate refuses builder edits; ONE PR PER LANE). Its `setUp` reads the default lock with a v1 request and asserts release `v3.32.0`, so it pins V1 as current law. With the pre-REBIND `sv2.patch` (pending lock), all 12 cases failed with `ADMISSION_LOCK_PRODUCER_DIGESTS_UNRECORDED`. With the REBIND patch (lock filled) 11 still fail, on the request schema, profile and release. **Auditor migration needed (Q3):** run the 12 cases as historical replay (`generation="v1"`, `lock_path` = the V1 lock), and rerun them for `v2` against a recorded synthetic lock. Add cases for: the report carries `generation`/`law_status`; current is v2 and `HISTORICAL_GENERATIONS == ("v1",)`; the shipped pending V2 lock refuses; a blocked V2 run never falls back to V1; a V2 request is refused as a V1 replay. A builder rehearsal of exactly that migration (not shipped) passed 30/30 against the patched verifier. | — (auditor) |
| §4 tests: `tests/ops/autonomy/test_planner_mode.py` | DCB | **No change.** The file is auditor-authored (the binding gate refuses builder edits). Its `@1` mention is a comment, and no assertion reads the basis. | — |
| §4 tests: `test_planner_sv_appraisal*.py`, other skill tests | none | no change | — |
| `governance/host-bindings/cursor.yaml:88` | — | **No change.** It cites `strategic-planner@1 … (:143)` as a historical line reference that stays true. | — |

## 4. Re-pin and qualification steps

### 4.0 SV@2 producer run (CTO REBIND, 2026-12-11)

l9-semantic-compiler-engine#176 merged as `5226b027546ae3b4693d594421e7fb53ed506583`. At admitted
v3.55.0 it projects `strategic-planner-value@2` without the pending-admission gate. The
compiler is installed from that commit (`git archive 5226b027` → isolated venv; version
string `0.20.0`) and is driven only through the existing producer, with `od1` + `sv2` applied
in a scratch tree:

```bash
python tools/authority/produce_projection_bundle.py \
  --profile l9.projection/strategic-planner-value@2 \
  --authority-root "$HOME/.l9/authority/.github" \
  --authority-revision 88f6f96c2c1d7b61d7be3ede05df603f2174110b \
  --compiler-revision 5226b027546ae3b4693d594421e7fb53ed506583 \
  --compiler <venv>/bin/l9-semantic-compiler --output <scratch>/bundle-sv2      # exit 0
#   (same command) --check                                                       # exit 0:
#   "projection bundle l9.projection/strategic-planner-value@2 is current at 88f6f96c…"
l9-semantic-compiler verify-projection --authority-root "$HOME/.l9/authority/.github" \
  --revision 88f6f96c2c1d7b61d7be3ede05df603f2174110b --repository Quantum-L9/.github \
  --artifact <each of the 5 projections>   # no --pending-admission-gate
#   5/5: exit 0, result: pass, unresolved_criteria: [], PROJECTION-014 pass
#   (predecessor digest sha256:0ccf2184…14a5 = strategic-planner-value@1, matching §1)
```

| Output (`bundle.lock.json`) | Value |
|---|---|
| projection / composition profile digests | `6e8d62f1…64301b` / `03720697…d70d23`: equal to §1 |
| `strategic_value_model` | `sha256:391c54b3b094b00825116943a491b79d2eff242974b9c15e416ec51c3c7a283b` |
| `vocabulary` | `sha256:694399c97e6b694191f26d868a345fc4e0d548833a088991afedd311fdc5845d` |
| `invariants` (`reference_closure`, **13 members**: L9-AUTH-001/002, DERIVED-001, EVIDENCE-001, ASSURANCE-001, UNKNOWN-001, HARD-001, PROV-001, COORD-001, PROJECTION-001, STRATEGY-001, SV-001, SV-002) | `sha256:43920d5dd4d585267c64262de09648933479a0c5739d183cd2c0ed6331ba4af6` |
| `contracts` | `sha256:5f2de79fbf497755d6d57a877bc55e3f386914fcbc5d2b83a6bb1502c8ffec97` |
| `authority_model` | `sha256:9b72b0a699edf3b59af27c1051ad4108aa2ed48a9ecc78ebcad6f54b57f96bee` |
| composition digest | `sha256:8b6b26003f500d454de29045015fd9698770dbe5ddea777537b4b39f962ea68b` |
| producer | `l9-semantic-compiler` `5226b027…`, `revision_basis: caller_asserted` |

The bundle (12 files) and the V2 lock filled from it are in `sv2.patch`. Consumer adapter on
that tree:
- `verify_architecture_intelligence.py --binding governance/projection-bindings/strategic-planner-value.yaml --mode candidate`:
  exit 5, `BUNDLE_VERIFIED`. This is what CI accepts.
- The same in `--mode admitted`: `NOT_ADMITTED / ADMISSION_AUTHORITY_NOT_ACCEPTED` (Q4).

**Compiler re-pin at release:** the bundle pins the merge commit `5226b027` (version string
0.20.0). When compiler **v0.21.0** is released, re-produce at its tagged commit with the same
command and replace the bundle and the lock's `producer_compiler_revision` from the new
`bundle.lock.json`. Trusted replay requires the pinned compiler commit to be on the compiler's
protected main, which `5226b027` is.

### 4a. Trigger (a): Foundation relays F-PLN-SV2 **PASS**

**Trigger, and nothing earlier:** Foundation's relay that the downstream rung passes for
`l9.projection/strategic-planner-value@2` / `l9.compose/strategic-planner-value@2` at the
v3.55.0 subject (`check_admission_closure.py --require downstream` → pass, per FND-L4 task 1
acceptance). A FAIL relay stops here. Report it, and leave the patch unapplied.

1. On a branch off current `origin/main`, apply in order:
   `git apply docs/campaigns/convergence-12-10/lanes/PLANNER-SUCC-PRESTAGE/od1-skill-version.patch`
   (skip it if OD-1 has already landed), then `…/sv2.patch` and `…/g28-repin.patch`. The founder
   applies `…/test_sv_binding.founder.patch` (CNV-25) and checks that the resulting file's sha256
   is `666c986a…c1cd1`. If a target moved since `7d98f4d8`, use `git apply -3` and keep each
   hunk's meaning.
2. **The bundle is already in `sv2.patch`** (§4.0, authority `88f6f96c`, compiler `5226b027`).
   If `<ADM_SV2>` equals `88f6f96c…` and the compiler pin is unchanged, run the command below
   with `--check` only: it must exit 0. Otherwise (a different `<ADM_SV2>`, or the v0.21.0
   re-pin), re-produce with the owning generator at the admitted revision and the compiler CI
   pins, the compiler whose lock binds v3.55.0. ADR-046 lists that as a prerequisite for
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
3. **The V2 lock is already filled from the §4.0 bundle.** Refill it only if step 2
   re-produced, again copying from `bundle.lock.json`. Nothing is typed by hand:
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
   must report `ADMITTED_AND_CURRENT`. At `5226b027`/`88f6f96c` it reports
   `ADMISSION_AUTHORITY_NOT_ACCEPTED`, and it will keep doing so until Q4 is resolved. A
   consumer replay with real artifacts is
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
CTO answers (session `session_01X2K62G4gz7eGteAusXJhge`, 2026-12-11):

- **Q1 OD-1 skill version: ANSWERED.** `1.0.0` is confirmed for
  `skills/l9-strategic-plan/SKILL.md` (CG owns skill machinery; the CG CTO decided it).
  `od1-skill-version.patch` does **not** land before admission. It goes in the same apply PR as
  the `@2` binding, once Foundation relays DOWNSTREAM_USABLE for `strategic-planner-value@2`
  (and `strategic-planner@2` is admitted). On its own it changes nothing.
- **Q2 `--binding` trusted replay: ANSWERED, deferred.** No lane will add it: it is new
  verification infrastructure, which ARCHITECTURE FROZEN rules out, and P05 M3 forbids it anyway.
  The apply PR verifies the binding with the existing verifiers: `verify-projection`, the
  bundle-verify CI jobs, and admitted-mode `verify_canonical_binding` once #1959 merges. Recorded
  as deferred finding `planner-succ-binding-trusted-replay` (`ops/autonomy/session_debt.py`,
  reason "architecture freeze 2026-12-10/11; P05 M3"), so the next campaign inherits it.
- **Q3 auditor-owned `test_sv_binding.py`: ANSWERED** by the CNV-25 precedent: a per-file sha256
  patch for the founder. That is patch 5 (§2). It was rehearsed against the patched verifier
  and filled V2 lock: 31/31 pass, ruff check and format clean under the repo config. It replaces
  the pending-lock case with two cases: the shipped V2 lock is recorded (every digest
  `sha256:` + 64 hex, compiler a 40-hex SHA), and a pending lock in tmp refuses. The no-fallback
  case uses that pending lock.
- **Q4 ADR-046 wording vs the shared verifier: ANSWERED.** The re-pin `authority_ref` is
  `Quantum-L9/.github ADR-046` at `88f6f96c2c1d7b61d7be3ede05df603f2174110b` (v3.55.0, admitting
  session `session_0144YsS2u9QRagLBMTLstqma`). The verifier's literal-`admitted` check
  (`verify_canonical_binding.py:1951-1978`) refuses it until lane ADM-CANONICAL-FORM merges. This
  lane does not touch the verifier.
- **Q5 G28: ANSWERED.** Do not re-pin every bundle. Use the test's existing `REPINNED` table,
  following the PROJECTION-CONVERGE precedent that #1960 also used. That is patch 4 (§2): SV@2 at
  `88f6f96c` (v3.55.0, ADR-046) with its digest-equality check intact, and the expected count
  moves to sixteen. G28 also pins one compiler (`eeac5d28`, 0.10.0), which cannot project
  `reference_closure`. So the patch adds a `RECOMPILED` entry for SV@2 at `5226b027` (0.20.0),
  to be re-pinned to v0.21.0 at release. The gate allowed the edit (the file is not
  auditor-authored), but it ships as a patch: on `main` without `sv2.patch` it would fail the
  count. Nothing is pinned to v3.56.0 (FND-D8).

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
  `validate_skill_pack.py skills/l9-strategic-plan` reports PASS. With the REBIND `sv2.patch`
  (produced bundle and filled lock), the result is **366 passed, 13 failed**. The two extra
  collected cases are G28's parametrization over the new SV@2 entry. Every failure is listed:

| Test | Cause | Clears at |
|---|---|---|
| `test_g28_contracts_conformance_v2_rebind.py::test_each_produced_lock_pins_the_admitted_head_and_compiler[…strategic-planner-value@2]` | the SV@2 lock pins `88f6f96c`; G28 requires every bundle at the one common head `acbd296b` | Q5: common v3.55.0+ re-pin, or the owner's exception |
| `…::test_all_fifteen_bundles_are_produced_none_excluded` | the registry now has 16 bundles | Q5: the test's owner moves the count to sixteen |
| `skills/l9-strategic-plan/scripts/test_sv_binding.py::BindingTests::*` (11 of 12 cases; `test_reject_wrong_admission_sha` passes because the revision mismatch it expects fires first) | the auditor-authored test pins V1 as current law (§3 row): v1 request schema, v1 profile and release `v3.32.0` against the default V2 lock | **Not admission-only:** auditor migration (Q3) |

  `test_each_produced_bundle_matches_its_lock_byte_for_byte[…strategic-planner-value@2]` now
  passes: the produced bundle matches its lock. In the first pre-stage run (before REBIND, no
  bundle) the result was 364 passed, 15 failed. The extra failure there was the byte-for-byte
  case with the bundle absent, and all 12 SV-binding cases failed on the then-pending lock.

- The DCB hunks cause no failure: no test reads the basis, and the `BINDINGS` registration is
  only read by `--binding`. DCB@2 qualification (§4b steps 4-5) needs the admitted record,
  which is not testable before admission.
- A rehearsal of the `verify_sv_binding.py` migration against a builder-authored migrated test
  (not shipped, because the file is the auditor's) passed 30/30.
- **Rehearsal on `main` `7d98f4d8` after the CTO answers.** Patches 1–5 apply in order
  (`git apply --cached` chain on a scratch index). With 1–4 applied in a worktree,
  `test_g28_contracts_conformance_v2_rebind.py`, `test_planner_mode.py`,
  `test_strategic_value_reach.py`, `test_architecture_intelligence_binding.py`,
  `test_produce_binding_bundle.py` and `test_sv_binding.py` gave **171 passed, 11 failed**. All
  of G28 is green. The 11 failures are exactly the auditor-owned `test_sv_binding.py` cases that
  patch 5 replaces. Patch 5's resulting file, run in scratch against the patched verifier and
  the filled V2 lock, gave **31 passed**. Admitted-mode `verify_canonical_binding` still refuses
  ADR-046 until ADM-CANONICAL-FORM (Q4). Full suite NOT RUN (CI owns it).

## 7. Applied by re-derivation, 2026-12-24 (STRATEGIC-PLANNER-ACTIVATION-01)

Additive record. Nothing above is rewritten, and the patches stay in
[`PLANNER-SUCC-PRESTAGE/`](PLANNER-SUCC-PRESTAGE/) as history. Applied on a branch off
`origin/main` `8e2f1a04`, where only `test_sv_binding.founder.patch` still applied whole, so each
hunk was re-derived against the tree instead of forced in.

**Trigger (a) was not on record when this was applied.** §4a says "Trigger, and nothing earlier"
and "A FAIL relay stops here". No relay of F-PLN-SV2 (the downstream rung, `DOWNSTREAM_USABLE`,
Foundation's `check_admission_closure.py --require downstream`) exists for
`strategic-planner-value@2` at `.github` `a30754a60427402fd13bb99114f862acbf783a09`: its status is
UNKNOWN. The apply ran under the campaign plan, which did not mention the trigger. The binding's
admission records, the V2 lock (`limitations`) and
`skills/l9-strategic-plan/references/strategic-value-admitted-binding.md` each state that. The
founder decides by merging or not.

**If Foundation relays FAIL,** making V1 current again takes three things:

- [`skills/l9-strategic-plan/scripts/verify_sv_binding.py`](../../../../skills/l9-strategic-plan/scripts/verify_sv_binding.py):
  the one switch `CURRENT_GENERATION = "v2"` becomes `"v1"`. Every `law_status`, the default
  profile pair and the verdict token follow from it. The V1 lock and its checks are intact.
- [`skills/l9-strategic-plan/SKILL.md`](../../../../skills/l9-strategic-plan/SKILL.md), section
  "Admitted Strategic Value consumer binding": the sentence beginning "The current SV context is
  `Quantum-L9/.github` v3.55.0 (ADR-046)" goes back to naming the v3.32.0 pair as the retained
  verifier's binding.
- The tests that pin the current generation, in
  [`skills/l9-strategic-plan/scripts/test_sv_binding.py`](../../../../skills/l9-strategic-plan/scripts/test_sv_binding.py).
  Find them by running that file after the flip: every failure is one. Flipping only the
  constant fails 50 of its 72 tests: all of `CurrentGenerationTests` (its fixture builds a V2
  lock, request and bundle), `GenerationSwitchTests` (it asserts the constant reads `"v2"`),
  two `CommandLineTests` cases and one `HistoricalGenerationTests` case. `BindingTests`, the V1
  replay cases, keep passing. `GenerationSwitchTests` already runs the verifier with the constant
  flipped and holds that the default profile pair, lock, request schema, verdict token,
  `law_status` and `--historical` choices follow it.

The `@2` bundle, binding and lock can stay in place unread: the binding is a per-task conditional
input and no mode selects it.

| Patch / hunk | Disposition on `8e2f1a04` |
|---|---|
| `od1-skill-version.patch` | already on main |
| `dcb.patch` (all five files) | already on main (#2245; `v3.60.0, ADR-052` filled in) |
| `sv2`: producer `BUNDLES` entry | applied as written |
| `sv2`: both workflows | adapted: context had moved; mirrored on `strategic_metacognition` |
| `sv2`: 13 bundle files | not applied as bytes; re-produced by the producer at `88f6f96c` / compiler `5226b027`. The result is byte-identical to the patch's files |
| `sv2`: `governance/projection-bindings/strategic-planner-value.yaml` | adapted: `load_condition.when` is `planner_mode_task_requirement` (conditional, never mode-selected); admission records say the downstream rung is not on record |
| `sv2`: `verify_sv_binding.py` | applied, then extended: lock fields are required and typed, a V2 request names the producer's bundle lock, and a historical replay reports `HISTORICAL_BINDING_VERIFIED` |
| `sv2`: V2 lock | digests as written (equal to the produced `bundle.lock.json`); `status` changed from `…qualified_producer_run…` to `admitted_source_digests_from_unattested_producer_run_not_consumer_binding`, with `limitations` |
| `sv2`: manifest template | applied, plus `bundle_lock_path` |
| `sv2`: `strategic-value-admitted-binding.md`, SKILL.md SV paragraph | adapted: coordinates re-verified, limitations stated |
| `sv2`: skill `README.md` | not applied by this slice: the file belongs to the campaign's convergence slice |
| `g28-repin`: count and `REPINNED` entry | adapted: seventeen to eighteen |
| `g28-repin`: `RECOMPILED` table | not needed: every bundle already pins `5226b027` |
| `test_sv_binding.founder.patch` | applied as written (resulting sha256 `666c986a…c1cd1`), then extended. Applied by the builder under the founder ruling of 2026-12-21 that auditor-authored tests are ordinary tests |
| `test_sv_binding.scratch-prerebind.patch` | never applied |

§4b step 4 (the `strategic-planner@2` binding bundle) was also run: the producer wrote
`generated/governance/domain_bindings/strategic_planner/` at `.github` `218057b0`, and
`verify_canonical_binding.py --binding-bundle` reports `BUNDLE_VERIFIED`, activation `BLOCKED`
(`cross_domain_composition`), `admitted: false`. §4b step 6 is still open: no CI job verifies or
replays a binding bundle.
