# Lane EVPROV-CURRENCY-ADMITTED — campaign cg-consolidation-12-11

Copy of the CTO lane spec (`.l9/cto-mode/lanes/EVPROV-CURRENCY-ADMITTED.md`, CTO
workspace), carried in the lane's pull request.

## Spec

- The "verify (domain_evidence_provenance)" check judges bundle currency against
  `Quantum-L9/.github` main's tip (reason `NOT_CURRENT_AT_AUTHORITY_MAIN`, e.g.
  job 150296941205 on #2011). Main holds unadmitted v3.57.0 candidate bytes
  (`d8ad145`, `artifact_model.yaml` `product_authored_source`). Consumers bind
  only to ADMITTED authority (M-ANS-CG-14; M-BLK-STATE-60), so "current" means
  current against the latest ADMITTED Foundation release (v3.56.0 @ `8dfbd788`).
  Master ruling: M-ANS-CG-68.
- Fix the check to resolve the admitted head through the EXISTING admission
  resolver/registry (no new source) and judge currency against it. Scope is the
  check and its tests only.
- Tests: an admitted bundle at v3.56.0 is CURRENT while main carries a
  candidate; a bundle bound to a candidate is refused. Existing bundle-verify
  tests stay green.

## Builder decisions (lane-local)

- The judgement was in two places, both in the admitted-mode path the workflow
  step runs (`verify_architecture_intelligence.py --authority-root ../org-main`,
  mode admitted):
  1. `resolve_admission` currency at main's tip
     (`skills/l9-coding-agent/scripts/verify_canonical_binding.py`, the
     `currency(main_tip)` call that raised `NOT_CURRENT_AT_AUTHORITY_MAIN`);
  2. `anchor` re-verified the bundle with `verify_profile_bundle` pinned at
     main's tip (`SOURCE_DIGEST_NOT_CURRENT` for `artifact_model`).
- Admitted head: `.github`'s own resolver,
  `.claude/skills/l9-projection-admission/scripts/check_admission_closure.py`
  (`release_versions`, `release_status`, `admission_commit`), loaded exactly as
  the selector evaluator already is (same file, read through `PinnedTree` at the
  pinned main tip). Newest release first; candidates are passed over; an
  unclassifiable status or no admitted release blocks
  (`ADMITTED_HEAD_UNRESOLVED`); it never falls back to an older release.
- `resolve_admission` now judges currency at the admitted head (new refusal
  reason `NOT_CURRENT_AT_ADMITTED_HEAD`, carrying `admitted_release` and
  `admitted_head`) and records both on an admitted result.
- `verify_profile_bundle` gains an optional `currency_revision`: the checkout's
  provenance is still proven at its HEAD (main's tip), but law and currency are
  read at the admitted head, which must lie in that history
  (`CURRENCY_REVISION_NOT_IN_PIN_HISTORY` otherwise). The architecture /
  domain verifier's `anchor` passes the admitted head; `currentness` reports
  `basis: admitted_release`.
- An authority with no `docs/semantic-foundation/` release records keeps the
  main-tip basis and reason (test fixtures; the real `.github` always has them).
- Scope held to this check: the pr-audit and coding-projection verifiers'
  own `anchor` calls still pin main's tip; they share `resolve_admission`, so
  their admission currency follows the admitted head too.
