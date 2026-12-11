# Lane AUTO-REBIND-PRESTAGE — doc-05 A/B/C pre-staged as a patch against the .github#353 candidates

**Applied 2026-12-11 (CTO DIRECTIVE, #358 ADMITTED).** v3.56.0 is admitted by ADR-047, which is
in force from `.github` main `8dfbd788cd76d92ee2861ddd891815f8237baaea` (#358 merged as
`e2e0bab9`, finalized by #368). The §3 re-pin was run on branch `agent/claude-code/AUTO-REBIND-APPLY`:

1. `rebind.patch` was applied cleanly to `origin/main` `45f3e356`.
2. The digests were recomputed with the producer's `_canonical_digest` at `8dfbd788`: TC@2
   `77d49360…`, compose@2 `ecd851ec…`, OP@3 `358c34a9…`. All three are identical to §1a, so no
   digest was swapped.
3. Both bindings got the admitted revision and their decision records (authority_ref
   `Quantum-L9/.github ADR-047`), and their versions moved to `2.0.0`.
4. Both bundles were regenerated at `8dfbd788` with compiler `eeac5d28`. Trusted replay (`--check`)
   reports both current at `8dfbd788`.
5. `REPINNED` in `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` now lists both
   successors at `8dfbd788`.

Targeted tests: 447 passed. The shared admission resolver refuses ADR-047 with
`ADMISSION_AUTHORITY_NOT_ACCEPTED`. That is a known verifier defect, fixed in lane
ADM-CANONICAL-FORM, and it is not changed here.

**Status (before apply):** pre-staged, not applied. The committed tree keeps the admitted
`l9.projection/technical-coordination@1` / `l9.compose/technical-coordination@1` and
`l9.projection/cursor-governance-operating-plane@2` bindings. The whole A/B/C rebind is
[`AUTO-REBIND-PRESTAGE/rebind.patch`](AUTO-REBIND-PRESTAGE/rebind.patch), to be applied only when
the successors are admitted (CTO ANSWER (a), 2026-12-10). Nothing here claims admission. Once
applied, the patch leaves the successors `ADMISSION_UNRESOLVED (ADMISSION_DECISION_RECORD_ABSENT)`
until their decision records are filled in from the owner's admission (§3). It authors no decision
itself (L9-ADMISSION-001; `authority_model.yaml`
`admission_rules.self_admission_without_target_class_authority_forbidden`).

**Authority:** master CTO closure directive, item 2 (2026-12-10 22:27Z); universal autonomy
activation doc 05, items A/B/C
(`docs/campaigns/12-10-26/autonomy/05-pr-scope-universal-bounded-autonomy-activation.md`);
CTO REBIND and CTO ANSWER (a) of 2026-12-10. Mode: coding-agent ACTIVE,
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`, authority checkout
`$HOME/.l9/authority/.github` at origin/main `f45e1d3407ef`.

## 1. Successor coordinates

### 1a. As registered in `.github#358` (v3.56.0 apply; open, not merged, not admitted)

These are the coordinates the patch pins (CTO REBIND, 23:45Z). Read-only from
`pull/358/head` at **`4a74376c2c5a42b5e1f94eed5370f5c655c9e3d6`** (`a8de607e` registers the
successors, `25b301c7` cuts the v3.56.0 candidate record and proposes ADR-047). `.github` main is
still `f45e1d34`.

| Coordinate | Value | Source (#358 `4a74376c` path:line) |
|---|---|---|
| `l9.projection/technical-coordination@2` profile digest | `sha256:77d493602aa19cc28acb5c64de611ed890632ef9d52a252a6ee04538565ea6ca` | `semantics/projection_profiles.yaml:3723-3796` |
| `l9.compose/technical-coordination@2` profile digest | `sha256:ecd851ecc7d25b01f639af245df544178b5a8bb495af6ee379559f37b1c5c3f2` | `semantics/composition_profiles.yaml:522-539` |
| `l9.projection/cursor-governance-operating-plane@3` profile digest | `sha256:358c34a9c2adaa3faa9de6a3072ad44282f00047dfcbe0ce00e03148eeddc026` | `semantics/projection_profiles.yaml:3797-3907` |
| payload schemas | TC v2 `:3789`, compose v2 `composition_profiles.yaml:537`, OP v3 `:3903` | same files |
| `L9-AUTONOMY-003` / `bounded_replanning` selectors | TC@2 `:3771` / `:3745`; OP@3 `bounded_replanning` `:3833` | `semantics/projection_profiles.yaml` |
| Schema files (sha256 of file) | OP v3 `e753e133…`; TC v2 projection `c4dabccd…`; TC v2 composition `28661f29…` | `semantics/*.schema.yaml` |

Each digest was computed with the producer's own `_canonical_digest` over the registered entry.
The predecessors in the same files reproduce exactly (TC@1 `68c2727e…`, compose@1 `d41f63be…`,
OP@2 `eeb6ccea…`).

**Difference from the `docs/candidates` package (§1b):** none in any profile digest, payload
schema or selector. The TC v2 projection and composition schema files differ (`4848c822…` →
`c4dabccd…`, `a27f4fea…` → `28661f29…`) because they were re-rendered at the #358 base. The
pack's README predicted this: their `derivation.candidate_digest` binds the authority revision.
The OP v3 schema is unchanged. No Cursor-Governance binding pins a schema file hash, so the
patch needs no change for it.

### 1b. Earlier candidate package (history)

#353 merged to `.github` main as `3e2f48f`. The coordinates are cited at main
**`f45e1d3407ef0a21f407f4eb82ccff349b70a17a`**, which follows the v3.55.0 admission through
#349 at `88f6f96c`. Pack root `docs/candidates/autonomy-activation-successors/` (abbreviated
`PACK/`). Its two record files and three schemas are byte-identical to the #353 head `b680d2e2`
this lane first read (file sha256: projection records `9ba2fb68…`, composition records
`d645a489…`, schemas as below). The pack is a **candidate package**: it declares itself
unregistered and unadmitted (`PACK/README.md:3`). At `f45e1d34`,
`semantics/projection_profiles.yaml` contains neither `technical-coordination@2` nor
`cursor-governance-operating-plane@3`. Application is HOLD (`PACK/README.md:90`).

| Coordinate | Candidate value | Source (main `f45e1d34` path:line) |
|---|---|---|
| `l9.projection/technical-coordination@2` profile digest | `sha256:77d493602aa19cc28acb5c64de611ed890632ef9d52a252a6ee04538565ea6ca` | `PACK/records/projection_profiles.append.yaml:1-74` |
| `l9.compose/technical-coordination@2` profile digest | `sha256:ecd851ecc7d25b01f639af245df544178b5a8bb495af6ee379559f37b1c5c3f2` | `PACK/records/composition_profiles.append.yaml:1-18` |
| `l9.projection/cursor-governance-operating-plane@3` profile digest | `sha256:358c34a9c2adaa3faa9de6a3072ad44282f00047dfcbe0ce00e03148eeddc026` | `PACK/records/projection_profiles.append.yaml:75-185` |
| TC@2 payload schema | `l9.projection.technical-coordination/v2` | `PACK/records/projection_profiles.append.yaml:66-67` |
| compose@2 payload schema | `l9.composed-projection.technical-coordination/v2` | `PACK/records/composition_profiles.append.yaml:15-16` |
| OP@3 payload schema | `l9.projection.cursor-governance-operating-plane/v3` | `PACK/records/projection_profiles.append.yaml:180-181` |
| Admission subject | OP@3, TC@2, compose@2 and three schemas | `PACK/evidence/subject.json:4-15` |
| Schema files (sha256 of file) | OP v3 `e753e133…26e8`; TC v2 projection `4848c822…2f8a`; TC v2 composition `a27f4fea…d4c7` | `PACK/schemas/*.yaml` |

Digest method: the canonical-JSON `semantic_digest` of the catalog entry
(`tools/authority/produce_projection_bundle.py::_canonical_digest`). Checked twice. (a) It
reproduces the three admitted predecessor digests exactly from `.github` main
`semantics/{projection,composition}_profiles.yaml`: TC@1 `68c2727e…c036`, compose@1
`d41f63be…afb`, OP@2 `eeb6ccea…87c8`. (b) The producer itself wrote the same three candidate
digests into its bundle locks during the rehearsal (§4).

| Successor | Invariant/term delta | Source |
|---|---|---|
| TC@2 | `L9-AUTONOMY-003` (with 001/002 kept from @1) | `PACK/records/projection_profiles.append.yaml:49` (001/002 at `:27-28`) |
| TC@2 | `bounded_replanning` (with `decision_resolution_class`, `material_decision_escalation`, `bounded_autonomy` kept) | `:23` (`:17-19`) |
| OP@3 | `decision_resolution_class`, `material_decision_escalation`, `bounded_replanning` | `:109-111` |
| OP@3 | all global invariants, AUTONOMY-001/002/003 included | `:149` |

The invariants themselves are on `.github` (`semantics/invariants.yaml:324` 001, `:337` 002,
`:349` 003; terms in `semantics/vocabulary.yaml:716,1515,1527,1539`).

## 2. What the patch changes

`rebind.patch`: base Cursor-Governance `b3d95ef24855` (this branch after merging `main`), 18 files, sha256
`849527923cd20424eff8c3a4f47158f93f454b7347da100ee657480ef1b5afb4`, pinned to `.github#358` `4a74376c` (§1a). `git apply --check`
passes on this branch's tree.

| Item | File | Change |
|---|---|---|
| B | `ops/autonomy/cto_mode.py` | `BOUNDED_REPLANNING_INVARIANT` `L9-AUTONOMY-002` → `L9-AUTONOMY-003`; `BOUNDED_REPLANNING_PROJECTION` `@1` → `@2`; comment and docstring. The function, provenance extraction and emission are unchanged. New `AFFECTED_CLOSURE_INVARIANT = "L9-AUTONOMY-002"` for the SV boundary's `closure_invariant` (D1). |
| A | `governance/projection-bindings/technical-coordination.yaml` | refs @2, schemas v2, both candidate digests, version stamp, commented admission template |
| A | `governance/cto-mode/MODE.yaml` | selection ref @2 and its decided note; `separate_from` OP@3; version 1.11.0. The other seven projections are unchanged. |
| A | `commands/lcto.md` | table ref @2 |
| A | `tools/authority/produce_projection_bundle.py` | registry keys TC@2 / compose@2 and OP@3 (same output directories) |
| A/C | `.github/workflows/l9-projection-bundle-trusted-replay.yml` | matrix profiles TC@2, OP@3 |
| C | `governance/authority-bindings/operating-plane-v2.yaml` | `profile_ref` @3, `payload_schema` v3, candidate `profile_digest`, candidate revision, commented admission template |
| C | `ops/scripts/operating_plane_v2_projection.py` | `PROFILE_REF` @3, `PAYLOAD_SCHEMA` v3 |
| C | `governance/host-bindings/{cursor,claude-code,manus}.yaml` | `base.ref` @3 (all hosts share one base) |
| C | `ops/autonomy/host_binding.py` | failure-report base ref @3 |
| tests | `tests/ops/autonomy/test_cto_mode{,_bounded_replanning}.py`, `test_cto_sv_appraisal.py`, `test_host_binding.py`, `test_planner_mode.py`, `tests/test_operating_plane_v2_projection.py` | coordinate expectations moved to @2/@3 and 003. The replanning statement guard now asserts AUTONOMY-003's own phrase (`evidence-backed trigger`) instead of 002's. No assertion is removed or loosened. |

Not in the patch:
- Prose mentions of OP@2 in the other four mode `MODE.yaml`s and in the command and adapter
  READMEs. Those are left to the doc-05 D/F lane.
- `skills/l9-coding-agent/scripts/verify_canonical_binding.py:1868`. It is the G29 grandfather
  entry for the admitted @2 record and stays as is.

### Decisions (lane-local)

- **D1 — closure invariant split.** The SV reporting boundary (`reporting_cto_bounded_replanning`,
  `requires: choice_within_affected_closure`) read its `closure_invariant` from
  `BOUNDED_REPLANNING_INVARIANT`. The affected dependency closure is L9-AUTONOMY-002's text, not
  003's. Retargeting the shared constant would silently move that boundary to the wrong law,
  so the closure keeps 002 under its own constant. `test_cto_sv_appraisal.py:77,255` still pin
  it at 002.
- **D2 — no authored admission.** Each binding keeps its predecessor decision record as history
  and carries a commented successor template.
- **D3 — file and bundle paths keep their names** (`operating-plane-v2.yaml`,
  `generated/governance/operating_plane_v2`, binding schema `…-v2-binding/v1`). Doc 05 asks for
  a "minimal version-coordinate migration", and renaming would move every consumer.
- **D4 — candidate pins live only in the two binding files.** No test or code pins a digest.
  Profile refs (`@2`/`@3`) do not change on admission.
- **D5 — patch, not committed rebind (CTO ANSWER (a)).** Applied before admission, the
  rebind fails the publish gate in two places. The committed bundles cannot be regenerated:
  the successors are not registered at any admitted authority revision, and trusted replay
  refuses an authority pin that is not on `.github` protected main. The binding-pin test also
  needs a decision record. `cto_mode.py` and `MODE.yaml` stay free for another lane.

## 3. Re-pin on admission (run these and nothing else)

**Trigger (not before):** at an admitted release, `.github` `semantics/projection_profiles.yaml`
registers `technical-coordination@2` and `cursor-governance-operating-plane@3`, and
`semantics/composition_profiles.yaml` registers `compose/technical-coordination@2`. That means
the FND-A5 application (`PACK/README.md:90`), the release record and the owner's ADMIT are all
on main. The candidate-package merge (`3e2f48f`) is not that event. Concretely: `.github#358`
(v3.56.0) merges to main and the owner admits it (ADR-047).

**Short form:** bump the `.github` coordinate from the #358 head `4a74376c` to #358's merge
commit `<ADM>`, swap any digest that changed, regenerate, done. The patch already pins every
digest to the entries registered in #358 (§1a). If #358 merges unchanged, steps 2's digest
fields stay as they are and only `<ADM>`, the decision records and the comments change.

Inputs from the CTO relay: `<ADM>`, the admission ADR id and the release version. Recompute
each digest with the producer's `_canonical_digest` over the registered entry at `<ADM>`, and
compare it with §1a.

1. **Apply the patch** on a branch off current `origin/main`:
   `git apply docs/campaigns/convergence-12-10/lanes/AUTO-REBIND-PRESTAGE/rebind.patch`.
   If `cto_mode.py` or `MODE.yaml` moved since `b3d95ef24855`, use `git apply -3`, merge by
   hand, and keep each hunk's meaning.
2. **Bump the coordinate to `<ADM>`, swap any changed digest:**
   - `governance/projection-bindings/technical-coordination.yaml`: set
     `projection_profile_digest` and `composition_profile_digest` to the admitted values.
     Uncomment the two `admission.decisions` templates and fill `candidate_digest`,
     `admitted_revision: <ADM>`, `decided_at` and `authority_ref` (which must cite
     `Quantum-L9/.github ADR-NNN`, rule G29). Drop the `PRE-ADMISSION PIN` comments. Change
     `version: 2.0.0-candidate` to `2.0.0`.
   - `governance/authority-bindings/operating-plane-v2.yaml`: set `upstream.profile_digest` to
     the admitted OP@3 value and `upstream.admitted_revision` to `<ADM>`. Uncomment and fill the
     OP@3 decision template the same way. Drop the `PRE-ADMISSION` comments and drop `-candidate`
     from the version.
3. **Regenerate** with the owning generator, at the compiler revision CI pins:

   ```bash
   for pair in "l9.projection/technical-coordination@2 technical_coordination" \
               "l9.projection/cursor-governance-operating-plane@3 operating_plane_v2"; do
     set -- $pair
     python tools/authority/produce_projection_bundle.py --profile "$1" \
       --authority-root "$HOME/.l9/authority/.github" --authority-revision <ADM> \
       --compiler-revision <compiler pin> --compiler l9-semantic-compiler \
       --output "generated/governance/$2"
   done
   ```

4. Run the §5 targeted tests, then `make pr`. CI's bundle verify and trusted replay run against
   `<ADM>`.

If an admitted digest equals the §1a digest, its field does not change in step 2.

## 4. Rehearsal (scratch only, not committed)

- Authority: the `#353` head with `PACK/tools/apply_records.py`, the three `PACK/schemas/` and
  `PACK/records/registration.diff` applied, committed locally as `c577071b` (on no remote).
- Compiler `Quantum-L9/l9-semantic-compiler-engine` at `eeac5d28f9f1a44e72287190b9087d06aeb4d574`
  (the pin in the current bundle locks), installed in an isolated venv.
- Producer run with the patch's registry: both bundles written, exit 0. The locks carry exactly
  the three digests in §1. The TC@2 composed view carries `L9-AUTONOMY-001/002/003`,
  `bounded_autonomy`, `bounded_replanning`, `decision_resolution_class` and
  `material_decision_escalation`. The OP@3 vocabulary projection carries the same four terms.
- Targeted tests on that tree (patch plus regenerated bundles): every test passed except the
  binding-pin test, which needs the decision record from re-pin step 2.
- Reader on the rehearsal bundle: `UNVERIFIED`, because the bundle revision is not in the
  authority checkout. That is the expected result for a local-only revision.

## 5. Targeted tests

Command: `.venv/bin/pytest -q tests/ops/autonomy/test_cto_mode.py
tests/ops/autonomy/test_cto_mode_bounded_replanning.py tests/ops/autonomy/test_host_binding.py
tests/ops/autonomy/test_planner_mode.py tests/ops/autonomy/test_cto_sv_appraisal.py
tests/test_operating_plane_v2_projection.py tests/ops/autonomy/test_architect_mode.py
tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`. Full suite NOT RUN
(gate; CI owns it).

- **This branch** (patch not applied): 358 passed, 0 failed. The tree equals `origin/main`
  outside this directory.
- **Patch applied on base `b56447378dd0`, before admission:** 351 passed, 7 failed. Every
  failure is admission-dependent:

| Test | Cause | Clears at |
|---|---|---|
| `test_cto_mode.py::test_requested_and_admitted_is_active_with_composed_view` | committed TC bundle is @1 without L9-AUTONOMY-003, so mode blocks `BOUNDED_REPLANNING_INVARIANT_ABSENT` | step 3 |
| `test_cto_mode.py::test_operating_protocol_is_emitted_when_active_or_blocked[admitted]` | same | step 3 |
| `test_cto_mode_bounded_replanning.py::test_active_carries_bounded_replanning_from_the_bound_projection` | same | step 3 |
| `test_cto_mode_bounded_replanning.py::test_bounded_replanning_reads_only_the_bound_record` | same | step 3 |
| `test_cto_sv_appraisal.py::test_active_view_carries_exactly_the_two_boundary_appraisals` | same | step 3 |
| `test_cto_sv_appraisal.py::test_unloaded_strategic_value_names_both_entries_unavailable` | same | step 3 |
| `test_cto_mode.py::test_each_selected_binding_names_cto_mode_and_pins_its_bundle[TC@2]` | bundle lock is @1 and no `admit` record exists for the bound digest | steps 2 and 3 |
