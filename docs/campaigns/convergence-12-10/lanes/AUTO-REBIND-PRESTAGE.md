# Lane AUTO-REBIND-PRESTAGE — doc-05 A/B/C pre-staged against the .github#353 candidates

**Status:** HOLD (awaiting Foundation admission). Nothing here is admitted. The successors stay
`ADMISSION_UNRESOLVED (ADMISSION_DECISION_RECORD_ABSENT)` until the repository owner admits
them, and this branch authors no admission decision (L9-ADMISSION-001; `authority_model.yaml`
`admission_rules.self_admission_without_target_class_authority_forbidden`).

**Authority:** master CTO closure directive, item 2 (2026-12-10 22:27Z); universal autonomy
activation doc 05, items A/B/C
(`docs/campaigns/12-10-26/autonomy/05-pr-scope-universal-bounded-autonomy-activation.md`).
Mode: coding-agent ACTIVE, `l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`,
authority checkout `$HOME/.l9/authority/.github` at origin/main `55eb7aadb9b0`.

## 1. Candidate coordinates (on `Quantum-L9/.github` main, read-only)

**REBIND 2026-12-10 (CTO):** #353 merged to `.github` main as `3e2f48f`. Coordinates are now
cited at main **`f45e1d3407ef0a21f407f4eb82ccff349b70a17a`**, which follows the v3.55.0
admission through #349 at `88f6f96c`. Pack root `docs/candidates/autonomy-activation-successors/`
(abbreviated `PACK/`). Its two record files and three schemas are byte-identical to the #353
head `b680d2e2` that this lane first read (file sha256: projection records `9ba2fb68…`,
composition records `d645a489…`, schemas as below). The digests below are therefore unchanged.
The pack is a **candidate package**: it declares itself unregistered and unadmitted
(`PACK/README.md:3`). At `f45e1d34`, `semantics/projection_profiles.yaml` contains no
`technical-coordination@2` and no `cursor-governance-operating-plane@3`. Application is HOLD
(`PACK/README.md:90`). coding-agent mode re-run against an authority checkout at `f45e1d34`:
ACTIVE, `coding-agent-execution@1` ADMITTED_AND_CURRENT.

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

Invariants and terms carried:

| Successor | Invariant/term delta | Source |
|---|---|---|
| TC@2 | `L9-AUTONOMY-003` (with 001/002 kept from @1) | `PACK/records/projection_profiles.append.yaml:49` (001/002 at `:27-28`) |
| TC@2 | `bounded_replanning` (with `decision_resolution_class`, `material_decision_escalation`, `bounded_autonomy` kept) | `:23` (`:17-19`) |
| OP@3 | `decision_resolution_class`, `material_decision_escalation`, `bounded_replanning` | `:109-111` |
| OP@3 | all global invariants, AUTONOMY-001/002/003 included | `:149` |

The invariants themselves are on `.github` (`semantics/invariants.yaml:324` 001, `:337` 002,
`:349` 003, read at `b680d2e2`; terms in `semantics/vocabulary.yaml:716,1515,1527,1539`).

## 2. What this branch changes

| Item | File | Change |
|---|---|---|
| B | `ops/autonomy/cto_mode.py` | `BOUNDED_REPLANNING_INVARIANT` `L9-AUTONOMY-002` → `L9-AUTONOMY-003`; `BOUNDED_REPLANNING_PROJECTION` `@1` → `@2`; comment and docstring. The function, provenance extraction and emission are unchanged. |
| B | same | New `AFFECTED_CLOSURE_INVARIANT = "L9-AUTONOMY-002"` for the SV reporting boundary's `closure_invariant` (three uses). See decision D1. |
| A | `governance/projection-bindings/technical-coordination.yaml` | refs @2, schemas v2, both candidate digests, version stamp, commented admission template |
| A | `governance/cto-mode/MODE.yaml` | selection ref @2 and its decided note; `separate_from` OP@3 (C); version 1.11.0. The other seven projections are unchanged. |
| A | `commands/lcto.md` | table ref @2 |
| C | `governance/authority-bindings/operating-plane-v2.yaml` | `profile_ref` @3, `payload_schema` v3, candidate `profile_digest`, candidate revision, commented admission template |
| C | `governance/host-bindings/cursor.yaml` | `base.ref` @3, version 1.2.0 |
| tests | `tests/ops/autonomy/test_cto_mode{,_bounded_replanning}.py`, `test_cto_sv_appraisal.py`, `test_host_binding.py`, `test_planner_mode.py` | coordinate expectations moved to @2/@3 and 003. The replanning statement guard now asserts AUTONOMY-003's own phrase (`evidence-backed trigger`) instead of 002's. No assertion is removed or loosened. |

### Decisions (lane-local)

- **D1 — closure invariant split.** The SV reporting boundary (`reporting_cto_bounded_replanning`,
  `requires: choice_within_affected_closure`) read its `closure_invariant` from
  `BOUNDED_REPLANNING_INVARIANT`. The affected dependency closure is L9-AUTONOMY-002's text, not
  003's. Retargeting the shared constant would silently move that boundary to the wrong law,
  so the closure keeps 002 under its own constant. `test_cto_sv_appraisal.py:77,255` still
  pin it at 002.
- **D2 — no authored admission.** Each binding keeps its predecessor decision record as
  history and carries a commented successor template. The resolver therefore reports
  `ADMISSION_UNRESOLVED` for the successors, which is true.
- **D3 — file and bundle paths keep their names** (`operating-plane-v2.yaml`,
  `generated/governance/operating_plane_v2`, binding schema `…-v2-binding/v1`). Doc 05 asks for
  a "minimal version-coordinate migration", and renaming would move every consumer.
- **D4 — candidate pins live only in the two binding files.** No test or code pins a digest.
  Profile refs (`@2`/`@3`) are not candidate-specific: they do not change on admission.
- **D5 — bundles are not regenerated on this branch.** The producer needs the successors
  registered in `semantics/` at an authority revision. At `b680d2e2` they are not; they exist
  only as pack records. A bundle compiled from a locally applied tree would bind a revision
  that resolves nowhere (L9-PROV-001), and trusted replay refuses any authority pin that is not
  on `.github` protected main (`l9-projection-bundle-trusted-replay.yml` trust gate). The
  regeneration was rehearsed instead (§4).

## 3. Re-pin steps on admission (run these and nothing else)

**Trigger (not before):** `.github` `semantics/projection_profiles.yaml` registers
`technical-coordination@2` and `cursor-governance-operating-plane@3`, and
`semantics/composition_profiles.yaml` registers `compose/technical-coordination@2`, at an
admitted release. The FND-A5 application (`PACK/README.md:90`), the release record and the
owner's ADMIT must all be on main. Merging the candidate package (`3e2f48f`) is not that event.
Until then no admitted consumption is claimed.

Inputs from the CTO relay: the admitted `.github` main SHA `<ADM>`, the admitted catalog
digests of TC@2 / compose@2 / OP@3, and the admission ADR id and release version. Verify
each digest yourself with the producer's `_canonical_digest` over the registered entry at
`<ADM>` before pinning it.

1. `governance/projection-bindings/technical-coordination.yaml`
   - `input.authority.projection_profile_digest` → admitted TC@2 digest
   - `input.authority.composition_profile_digest` → admitted compose@2 digest
   - uncomment the two `admission.decisions` templates and fill `candidate_digest`,
     `admitted_revision: <ADM>`, `decided_at`, `authority_ref` (`Quantum-L9/.github ADR-NNN`, G29)
   - drop the `CANDIDATE PIN` comment lines; `version` `2.0.0-candidate` → `2.0.0`
2. `governance/authority-bindings/operating-plane-v2.yaml`
   - `upstream.profile_digest` → admitted OP@3 digest; `upstream.admitted_revision` → `<ADM>`
   - uncomment and fill the `admission.decisions` OP@3 template the same way
   - drop the `CANDIDATE` comments; `version` `2.0.0-candidate` → `2.0.0`
3. Regenerate with the owning generator (the compiler revision is the one CI pins):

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

4. Run the targeted tests (§5 list), `make pr`, and let CI's bundle verify and trusted replay
   run against `<ADM>`.

If the admitted digests equal the candidate digests above, step 1-2's digest fields do not
change; only `<ADM>`, the decision records and the comments do.

## 4. Rehearsal (scratch only, not committed)

- Authority: `#353` head with `PACK/tools/apply_records.py`, the three `PACK/schemas/` and
  `PACK/records/registration.diff` applied, committed locally as `c577071b` (not on any remote).
- Compiler `Quantum-L9/l9-semantic-compiler-engine` `eeac5d28f9f1a44e72287190b9087d06aeb4d574`
  (the pin in the current bundle locks), isolated venv.
- Producer with the registry keys moved to `technical-coordination@2` / `operating-plane@3`:
  both bundles written, exit 0. The locks carry exactly the three digests in §1. TC@2 composed
  view carries `L9-AUTONOMY-001/002/003`, `bounded_autonomy`, `bounded_replanning`,
  `decision_resolution_class` and `material_decision_escalation`. The OP@3 vocabulary
  projection carries the same four terms.
- Targeted tests on that rehearsal tree, with the out-of-path edits (2)(4)(6)(7) of the open
  CTO-QUESTION applied: **356 passed, 2 failed**. The two failures were
  `test_cto_sv_appraisal.py:79` (pinned the old replanning id; now fixed on the branch) and
  `test_cto_mode.py::test_each_selected_binding_names_cto_mode_and_pins_its_bundle[TC@2]`, which
  is admission-dependent (needs the decision record, re-pin step 1).
- Reader on the rehearsal bundle: `UNVERIFIED` (the bundle revision is not in the authority
  checkout), as expected for a local-only revision.

## 5. Targeted tests on the branch (candidate checkout)

Command: `.venv/bin/pytest -q tests/ops/autonomy/test_cto_mode.py
tests/ops/autonomy/test_cto_mode_bounded_replanning.py tests/ops/autonomy/test_host_binding.py
tests/ops/autonomy/test_planner_mode.py tests/ops/autonomy/test_cto_sv_appraisal.py
tests/test_operating_plane_v2_projection.py`. Full suite NOT RUN (gate; CI owns it).

Result at the lane head: **237 passed, 14 failed**. Each failure, by cause:

| Test | Cause | Clears at |
|---|---|---|
| `test_cto_mode.py::test_requested_and_admitted_is_active_with_composed_view` | admission (bundle): the committed TC bundle is @1 and has no L9-AUTONOMY-003, so CTO mode blocks `BOUNDED_REPLANNING_INVARIANT_ABSENT` | re-pin step 3 |
| `test_cto_mode.py::test_operating_protocol_is_emitted_when_active_or_blocked[admitted]` | same | re-pin step 3 |
| `test_cto_mode_bounded_replanning.py::test_active_carries_bounded_replanning_from_the_bound_projection` | same | re-pin step 3 |
| `test_cto_mode_bounded_replanning.py::test_bounded_replanning_reads_only_the_bound_record` | same (bundle lacks the 003 record) | re-pin step 3 |
| `test_cto_sv_appraisal.py::test_active_view_carries_exactly_the_two_boundary_appraisals` | same | re-pin step 3 |
| `test_cto_sv_appraisal.py::test_unloaded_strategic_value_names_both_entries_unavailable` | same | re-pin step 3 |
| `test_cto_mode.py::test_each_selected_binding_names_cto_mode_and_pins_its_bundle[TC@2]` | admission (bundle lock is @1, and there is no `admit` record for the bound digest) | re-pin steps 1 and 3 |
| `test_host_binding.py::test_every_host_autobinds_at_session_start_without_a_skill[claude-code]`, `[manus]` | **not admission**: `claude-code.yaml`/`manus.yaml` base is still @2 (outside lane paths) | CTO-QUESTION item 5 |
| `test_host_binding.py::test_claude_code_degrades_to_the_operating_plane_when_the_coding_projection_fails[STALE/BLOCKED/UNVERIFIED/REJECTED]` | same | CTO-QUESTION item 5 |
| `test_host_binding.py::test_not_bound_rendering_claims_nothing_and_continues[claude-code]` | same | CTO-QUESTION item 5 |

The rehearsal (§4) shows that, with items 1-7 applied and the bundles regenerated, only the
decision-record test remains.

## 6. Outside this lane's paths (open CTO-QUESTION)

Required for A/C to be functional, not cosmetic. They are not edited here until the CTO
answers:

1. `tools/authority/produce_projection_bundle.py:61,103-104`: registry keys (re-pin step 3
   cannot target the successors without it)
2. `ops/scripts/operating_plane_v2_projection.py:42-43` `PROFILE_REF`/`PAYLOAD_SCHEMA`. Without
   it, the reader REJECTs the @3 binding (`wrong upstream profile or payload schema`) and the
   host default is NOT_BOUND (fail-open, report-only).
3. `ops/autonomy/host_binding.py:443` failure-report base ref
4. `.github/workflows/l9-projection-bundle-trusted-replay.yml:81,103` matrix profiles
5. `governance/host-bindings/claude-code.yaml:50`, `manus.yaml:50` `base.ref`. All hosts share
   one base, so `test_host_binding.py` fails for claude-code/manus while they stay at @2.
6. `tests/test_operating_plane_v2_projection.py:22`
7. Prose references to OP@2 in the other four mode `MODE.yaml`s and the command and adapter
   READMEs. Default: these are left to the doc-05 D/F lane.

`skills/l9-coding-agent/scripts/verify_canonical_binding.py:1868` is **not** in this list: it
is the G29 grandfather entry for the admitted @2 record and stays as is.
