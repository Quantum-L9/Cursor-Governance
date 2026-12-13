# Lane AUTONOMY-PROJECTION-REBIND — campaign cg-consolidation-12-11

HELD — do not merge: `l9.projection/autonomy@1` + `l9.projection/technical-coordination@3` await
operator admission (M-ASN-FND-170). CTO ASSIGN under master M-ASN-CG-171.

Operator ruling, typed in the master session 2026-12-12: "Autonomy doesn't belong in
[coordination] it belongs as a separate profile/projection that should be included in LCTO mode
like architect and coordinate separately."

## SPEC

Foundation is preparing `l9.projection/autonomy@1`, plus `l9.projection/technical-coordination@3`
with autonomy split out, for operator admission (M-ASN-FND-170). This lane pre-stages the consumer
rebind.

- `governance/cto-mode/MODE.yaml` lists `l9.projection/autonomy@1` as its own required projection
  alongside `architecture@1`, and moves `technical-coordination@2` to `@3`. Matching binding entries
  are made the way #1960 did for TC@2.
- The `/lcto` projection table (`commands/lcto.md`) and the projection named in
  `ops/autonomy/cto_mode.py` are updated. `commands/lcto-pec.md` lists no projections, so it is
  unchanged.
- The tests that pin the projection list are updated.
- Bundles are not hand-authored. If the consumer bundle for `autonomy@1` or `TC@3` must be produced,
  the sanctioned producer is used at the candidate revision. The candidate is not published in
  `.github` yet, so the bundle step is a documented TODO below.

Acceptance: targeted tests pass against the candidate, or are documented as pending admission. The
PR is titled "HELD — do not merge: autonomy@1 + technical-coordination@3 await operator admission
(M-ASN-FND-170)".

## Where bindings live

The brief says `governance/authority-bindings/`. `MODE.yaml` and #1960 use
`governance/projection-bindings/` for the CTO-mode projections (`authority-bindings/` holds the
coding-agent, auditor and org-invariant bindings), so the new binding is
`governance/projection-bindings/autonomy.yaml` and the TC binding stays in
`governance/projection-bindings/technical-coordination.yaml` (bumped to 3.0.0).

## What changed

| Path | Change |
|---|---|
| `governance/cto-mode/MODE.yaml` | TC@2 → TC@3; new required `l9.projection/autonomy@1` (binding `governance/projection-bindings/autonomy.yaml`); decision note |
| `governance/projection-bindings/technical-coordination.yaml` | refs → `technical-coordination@3` / `compose@3`; every unpublished coordinate is `PENDING_ADMISSION`; @1/@2 decision records kept as history; version 3.0.0 |
| `governance/projection-bindings/autonomy.yaml` | new, status `held`; no decision record (this consumer authors none) |
| `commands/lcto.md` | projection table: TC@3 + autonomy@1, HELD note |
| `ops/autonomy/cto_mode.py` | `BOUNDED_REPLANNING_PROJECTION` → `l9.projection/autonomy@1`; wording |
| `tests/ops/autonomy/test_cto_mode.py`, `test_cto_mode_bounded_replanning.py`, `test_cto_sv_appraisal.py`, `test_planner_mode.py`, `test_strategic_value_reach.py` | selection pins updated; bundle-dependent tests carry one narrow, non-strict `xfail` keyed on the autonomy bundle lock being absent |

No digest, schema name or source class is invented. Each unpublished value is the literal
`PENDING_ADMISSION`, so the shared verifier cannot resolve the binding and `/lcto` reports the exact
blocker rather than activating (`role_activation.missing_or_stale_required_projection:
block_role_activation`). That is the intended HELD state; merging this PR before admission would
block `/lcto` on every session, which is why it is held.

## Assumption to verify at the candidate

`BOUNDED_REPLANNING_PROJECTION` now names `autonomy@1` because the operator ruling splits autonomy
(including `L9-AUTONOMY-003`, which TC@2 added) out of coordination. Confirm against the admitted
`autonomy@1` entry that `L9-AUTONOMY-003` is carried there; if it stays in `technical-coordination@3`,
point that constant and the matching test constant back at TC@3.

## Pending admission (exact steps, in order)

1. Operator admits `l9.projection/autonomy@1` and `l9.projection/technical-coordination@3` (and the
   `l9.compose/*` successors) in `Quantum-L9/.github` (M-ASN-FND-170).
2. Fill every `PENDING_ADMISSION` in the two bindings from the admitted registry entries (profile,
   composition, payload and composed schemas, `projection_profile_consumer`, `expected_source_classes`),
   digests via the producer's `_canonical_digest`, and transcribe the operator's admission as
   `admission.decisions` records with their `authority_ref`.
3. Add `l9.projection/autonomy@1` and move `technical-coordination@2` → `@3` in the producer registry
   (`tools/authority/produce_projection_bundle.py:103`) and the trusted-replay matrix
   (`.github/workflows/l9-projection-bundle-trusted-replay.yml:103`).
4. Produce the bundles with the sanctioned producer at the admitted revision (never by hand):
   `python3 tools/authority/produce_projection_bundle.py --profile l9.projection/autonomy@1 --authority-root "$HOME/.l9/authority/.github" --authority-revision <admitted .github main sha> --compiler-revision <compiler rev recorded in the other bundle locks>`
   and the same with `--profile l9.projection/technical-coordination@3`; then run each with `--check`
   (trusted replay) to confirm both are current. The flags are those of the producer's `--help`
   (`--profile`, `--authority-root`, `--authority-revision`, `--compiler-revision`, `--check`);
   `--profile` accepts only profiles registered in step 3, and the candidate is not published, so
   this was not run.
5. Remove the `PENDING_ADMISSION` xfail markers (they XPASS once the bundles exist) and update the
   `REPINNED` set in `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` if it lists the
   TC revision.
6. Re-run the targeted tests below with no xfail.

## Targeted tests (this lane, before admission)

`tests/ops/autonomy/test_cto_mode.py`, `test_cto_mode_bounded_replanning.py`, `test_cto_sv_appraisal.py`, `test_planner_mode.py`,
`test_strategic_value_reach.py` and the other tests that read the CTO-mode bindings: all pass except
the bundle-dependent cases, which are `xfail` (non-strict) until the bundles are produced.

## Completed at the v3.59.0 admission (2026-12-13, CG-4 control-plane integration)

Admission: Quantum-L9/.github v3.59.0 (ADR-051), in force at main `bf6016cbb0fec687c3c327c2ef1c1cdc77800c01`
(#390/#395). Owner record: issue comment 7651916740, `ADMIT-SUBJECT v3.59.0
b48f67cf0998e10ce13d52e355c9774d54360db3 sha256:32cd0bf16e4aab854ca43ad4876d8316c63e8f6fe74130e2d8adad56d7fb6759
verify=PASS`; packet `docs/semantic-foundation/v3.59.0/admission-decision.json` (candidate `e36936ed`).

- **Assumption checked:** at `bf6016cb`, `l9.projection/autonomy@1` selects L9-AUTONOMY-001/002/003
  and `technical-coordination@3` selects no L9-AUTONOMY invariant, so `BOUNDED_REPLANNING_PROJECTION`
  stays `l9.projection/autonomy@1`.
- **Bindings:** every `PENDING_ADMISSION` filled from the admitted registry entries (consumer
  `bounded_autonomy`, source classes `[vocabulary, invariants]`, schemas `l9.projection.autonomy/v1`,
  `l9.composed-projection.autonomy/v1`, `l9.projection.technical-coordination/v3`,
  `l9.composed-projection.technical-coordination/v3`); the owner's admission transcribed as
  `admission.decisions` for all four refs. Autonomy binding status `active`.
- **Producer registry and workflows:** TC@2 → TC@3, `autonomy@1` added (output
  `generated/governance/autonomy`); trusted-replay and verify workflows list `autonomy`.
- **Bundles:** produced by `tools/authority/produce_projection_bundle.py` at `bf6016cb`, compiler
  `eeac5d28` (unchanged pin); `--check` current for both. Digests: autonomy@1 profile
  `sha256:8c7a9830…f119`, compose `sha256:03101ee5…e97c`; TC@3 profile `sha256:43daf32b…5789`,
  compose `sha256:2ade0595…48c0`.
- **Tests:** the temporary `PENDING_ADMISSION` xfail is removed (its prerequisite, the produced
  autonomy bundle, exists). g28 `REPINNED` moves TC@2/8dfbd788 → TC@3 and autonomy@1/bf6016cb; the
  produced-bundle count is 16.
- **Dependency:** `/lcto` activation in admitted mode needs the pinned admission loader fix
  (#2077 and its successor PINNED-SIBLING-MATERIALIZE). On a loader without it, admitted-mode
  resolution is `BLOCKED ADMISSION_RESOLVER_UNAVAILABLE` for every projection, on main as well.
