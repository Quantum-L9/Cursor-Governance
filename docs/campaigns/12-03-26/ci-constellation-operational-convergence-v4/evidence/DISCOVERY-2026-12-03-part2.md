# V4 source discovery, part 2 — Core and independent lanes (read-only)

Continuation of `DISCOVERY-2026-12-03.md`; same method and verdict vocabulary.

## Core (`e59d14cb`; PRs #418 `9bddb5ee`, #419 `91bf5d12`, #420 `ad1f9e6d`)

1. **DX03 CONFIRMED, still red, reproduced.** `tools/shadow_mismatch.py:88` `ISSUE_BODY_LIMIT = 65_536`; `render()`
   lines 675-693 truncate the human run table but always keep the full JSON snapshot, then raise
   `CounterError("the snapshot no longer fits an issue body; nothing posted")` (690-692). Workflow
   `.github/workflows/shadow-mismatch.yml` (id 438266492, cron `41 */6 * * *`): 4 of 6 runs failed, latest
   47178624196 (2026-12-03 18:52Z) with that error. #425 did not touch the file; last change #417 (`e8ffa4b`).
   Scratch repro: 170 minimal records fit (59,934 bytes), 200 raise (~185-record ceiling). State: one rolling
   issue, hidden comment `<!-- l9-shadow-snapshot {json} -->`, schema `l9.shadow-mismatch-snapshot/v1`, dedup by
   run id (`run()` 734-759), rescan overlap 1 day, **no retirement or pruning: unbounded growth**. Tests cover
   170 records only (`tests/tools/test_shadow_mismatch.py:1038-1058`); the raise path is untested.
   **New collision:** open #420 edits `tools/shadow_mismatch.py` (+61/-7, schema v2, per-record `reason`, larger
   records) and its test, the same write surface as CORE-SHADOW.
2. **#419 CONFIRMED.** Raw NUL-split paths (`_nul_paths`/`resolve_scope`) flow into `changed_selection` (349-399)
   reasons and `declare_selection` (402-422) and are joined into `GITHUB_STEP_SUMMARY` (`main()` ~4058-4090).
   Only `Unit tests` fails (run 46916242350, job 143585102270): the PR's own new test at
   `tests/workflows/test_pr_expense_guard.py:2211`, cases selected / full-set reason / carriage return. Base
   `e6cee1ee`, main 6 ahead with no overlap on #419 files; `mergeable=true`, `unstable`. Scratch repro: one path
   becomes 3 summary lines. Files: `tools/pr_expense_guard.py`, its test,
   `docs/campaigns/ci-core-analyze-01/lanes/DEEP-GUARD.md`.
3. **#418** (`tools/nightly_sink.py` + test + doc): checks green, `clean`, 6 behind; main changed `nightly_sink.py`
   since its base (local merge-tree NOT RUN). **#420**: green, `clean`, 5 behind; overlaps DX03.
4. **DX02 CONFIRMED.** Attestation workflow 350580642: last 5 runs failed (latest 47203329621 @ `e59d14cb`).
   `.l9/release-plane.yaml:39-41` requires strict freshness or a merge queue; check at
   `tools/verify_control_plane.py:690-770`. `UNKNOWN immutable releases` because `L9_CONTROL_PLANE_TOKEN` is unset in
   environment `control-plane-attestation` (HTTP 403).
5. Distribution: org required-workflow ruleset from Core `main` (`docs/ACTIVATION.md:3-10`,
   `.l9/release-plane.yaml:23-32`); a merge to Core main is fleet production. Per-repository admission files are
   the sanctioned staging mechanism: `.l9/pr-classes.json`, `.l9/pr-test-scope.json`, `.l9/promotion-canary.json`,
   `.github/nightly/deep-entrypoints.json`.
6. Facade generator: `python -m tools.l9_repo` (`stamp` at `__main__.py:1248`), templates
   `tools/l9_repo/facades/make-v{1,2}.mk`, `tools/l9_repo/contract.py:59,82,97,175,207`, `tools/l9_repo/stamp.py`,
   validator `core_validate` (`__main__.py:550`).

## Assurance (`42fd8d57`), Harness (`dcd461c2`), Observability (`45d925fc`), PR Repair (`921b2fc4`)

- **A: CONFIRMED, no production trust.** `registry/producers.yaml:5-11` trusts `l9-ci-sdk` by range
  `>=2.0.0 <3.0.0` only (no digest, key or commit); `profiles/pull-request/policy.yaml` `requireSignature: false`,
  trust-status `development-unactivated`. **New:** SDK `pyproject.toml:7` is `2.0.0` while SDK tags are only
  `v1.0.0` and `v0.1.0` (observed by the planner): the trusted range names a version with **no immutable
  release**. Assurance has no release or tag. Run 47051485524 checks out SDK at `inputs.sdk-ref || 'main'`
  (`.github/workflows/cross-repo-sdk.yml:52`): a moving-main seam test, not a trust tuple. No consumer on the
  authoritative path (Core `org-ci.yml:20` names Assurance only as a future decision source).
- **H: CONFIRMED, all blockers open.** `VALIDATION.md:13` `BLOCKED_EXTERNAL_AUTHORITY`, 8 blockers (67-76);
  `src/l9_harness/assurance/versioning.py:9-21` requires an 11-field Assurance release tuple;
  `profiles/release-zero-local.yaml:35-36` digest/version `UNKNOWN`. No release, no consumer.
- **O: CONFIRMED, zero producers.** `docs/ADOPTION_CONTRACT.md:12-24` ladder; no import of
  `l9_observability_core` in any of the other eight repositories. Every producer is below `CONTRACT_ONLY`.
- **P: PR Repair.** No `.l9/repo-workflow.json`, no `Repo.mk`; `Makefile:1-15` holds only `pr-fix*`.
  `.github/workflows/l9-nightly.yml:15` pins Core `nightly.yml@0d3d8d3c` (2026-09-02); **`nightly.yml` no longer
  exists at Core main**; scheduled runs 11-30..12-03 failed with 0 jobs (startup text not exposed by REST:
  UNKNOWN). Sibling precedent: l9-assurance #58 replaced the dead nightly caller with `deep-plan.yml` plus a Core
  `deep-entrypoints.json` admission. #102 (`1b573bc6`) still `blocked`: central expense guard (Core `20261b6`)
  reports `UNKNOWN_SCRIPT pytest selection is not literal` (inferred source `l9-lint-test.yml:144`
  `pytest "${TEST_DIR}"`) and `FULL_PYTEST` (`pr-checks.yml:70`).
- Facades: Assurance, Harness and Observability are `make-v2`, byte-identical to Core's template, with literal
  fast-test leaves.

## Correction after independent review (2026-12-04)

- PR Repair nightly: the caller pins Core `nightly.yml` by SHA `0d3d8d3c`, and that file **exists at the pin**
  (`gh api repos/Quantum-L9/l9-ci-core/contents/.github/workflows/nightly.yml?ref=0d3d8d3c…` returns it). Its
  deletion at Core `main` does not explain the failure. Cause: **UNKNOWN** (startup failure, 0 jobs). The
  "no longer exists" sentence above describes `main` only.
- `.github/nightly/deep-entrypoints.json` has 11 entries, not eight.
