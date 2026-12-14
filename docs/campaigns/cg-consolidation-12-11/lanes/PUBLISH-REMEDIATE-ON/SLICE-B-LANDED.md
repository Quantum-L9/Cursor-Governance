# PUBLISH-REMEDIATE-ON slice B: landed (supersedes held #2036)

Operator decision: "I meant 1 for both" (M-DIR-CG-61, M-ANS-CG-63). `cto_mode.py judge_brief` now
refuses `PR_REMEDIATE=0` in a child brief's `## PUBLISH` (`BRIEF_PUBLISH_STEP_MISSING`). Slice A
already refused an unset value. The publication amendment in `governance/cto-mode/MODE.yaml`,
`commands/lcto.md` and rules 48, 88 and 99 say so.

## What was applied

Both patches were staged on #2036, and both apply cleanly to main `f75ea016`.

- `slice-b.patch` (sha256 `ecb404e78f0e9c562f310d63a0efa2d98c6e70e82cc35a8407ef9778989a6caf`):
  the code, the amendment text and `test_cto_mode_publish_remediate_on.py`.
- `auditor-files.patch` (sha256 `f26e76a0cfa46d14ade293d33d65595a6117ebcc1203121c82e99bb740726e41`):
  the brief fixtures move from `PR_REMEDIATE=0 make pr` to `=1`. The `/lcto` byte-identity test now
  runs a pre-slice-B base on the `=0` form of the same brief, so it still proves that nothing else
  in `/lcto`'s output moved. No assertion is weakened.

## Authority for the auditor-owned files

On current main, two of the four fixture files are auditor-authored (`session_role.auditor_authored`,
full history): `test_lcto_pec_mode.py` and `test_cto_mode_read_only_preauth.py`.

AUD-PATCH-ROUTE was unavailable, because `docs/campaigns/cg-consolidation-12-11/cto-grants.json`
has no `auditors` field. The campaign CTO and the auditor stood down.

The operator then instructed the builder in session `session_01FYrDGaGRLy7ARhyS4WVy6R`: "the cto
and auditor have stood down - finish the work yourself - rewrite the tests if you have to without
changing them".

- The two auditor-authored hunks were applied under `L9_CODING_BINDING_AUTHORIZED`, with that text
  as the reason.
- The operator approved that single command explicitly.
- The commit carries no auditor trailer.
- The other two fixture files are builder-owned and were applied normally.

## Evidence

- Before the fixture change: 9 failures, all of them fixtures that still said `=0`.
- After: 302 passed across the CTO-mode, `/lcto-pec` and launch-spec suites.
- The generated projections of rules 48, 88 and 99 were regenerated with
  `ops/scripts/sync_generated_artifacts.py`.
