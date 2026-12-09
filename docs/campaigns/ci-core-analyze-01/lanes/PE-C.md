# PE-C — PE hardening: retry evidence, resume shape, retry-from-base

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Issues #1451, #1393, #1452 (PATCH_LEDGER rows E5,
G4a, E8 of `docs/campaigns/12-03-26/pec-hardening/PATCH_LEDGER.md`). Each defect
was re-verified against `origin/main@a1c2544` before any change; none was
already fixed.

## Task (restated from the lane brief)

1. **#1451** — a retry carries the prior attempt's verification evidence into
   the contract and the worker brief.
2. **#1393** — a plain prepare records the compiled source shape, so a resume
   does not stop at `RESUME_SOURCE_UNVERIFIED`. Cause: the stage cache is
   enabled only under `--fast`, so `_stage_blueprint` in `run_campaign.py` must
   call `record_compiled_source` after a fresh compile.
3. **#1452** — `run_campaign.py retry --campaign <cid> --from-base` and a
   `pec-retry` make target. Refuse while `pec status` shows live attempts or
   while `origin/campaign/<cid>` exists. Park `programs/`, `primed/` and
   `program-worktrees/<cid>` under `$L9_ROOT/parked/<cid>/<utc>/` with a
   sha256 receipt. Do not park inside `programs/<cid>` (`quarantine_occupied`
   would move it). Regenerate the MANIFEST.

## Acceptance criteria

| # | Criterion | Test (fails on main, passes here) |
|---|---|---|
| A1 | Retry attempt 2 contract carries prior failing evidence | `core/program-execution-controller-template/scripts/tests/test_retry_prior_evidence.py` |
| A2 | Plain prepare then resume succeeds without `RESUME_SOURCE_UNVERIFIED` | `scripts/tests/test_pec_retry_hardening.py::PlainPrepareRecordsSourceShapeTests` |
| A3 | `retry --from-base` refuses with live attempts and with a published campaign branch, and parks with a receipt otherwise | `scripts/tests/test_pec_retry_hardening.py::RetryFromBaseTests` |

## Implementation decisions (lane-local)

- **#1451 source of evidence.** `pec render-contract` reads the canonical
  verification receipt record (`db.receipt_by_artifact`, the same derivation as
  `verification_receipt_path`), never a file alone. It is carried only when its
  `evidence_id` names an attempt earlier than the one being rendered. The
  contract gains `prior_attempt_evidence` (declared in
  `schemas/task-contract.schema.json`), so it is bound by `contract_digest`.
  Attempt 1 contracts are byte-identical to before.
- **#1451 unknown stays explicit.** A retry whose earlier attempt has no
  canonical verification (for example a provider window that died before
  submitting) renders `status: UNAVAILABLE` with a reason, not silence
  (L9-UNKNOWN-001).
- **#1451 brief.** `WORKER_BRIEF.md` gains a "Prior attempt evidence" section
  (verdict, evidence id, receipt digest, failing gates, failing validations
  with output tails bounded to 4000 bytes). The peer context already carries
  the whole rendered contract; the hook-owned `pe_worker` brief renders the same
  field.
- **#1393.** `record_compiled_source` runs after every fresh compile in
  `_stage_blueprint`, keyed on the compile input it ran under. Drift detection is
  unchanged (A2 also asserts a program-body edit is still
  `SOURCE_DRIFT_ON_RESUME`).
- **#1452 publication probe.** `git ls-remote --heads origin campaign/<cid>` in
  the campaign's target checkout (LAUNCH.json `target_worktree`, else
  `program-worktrees/<cid>`), whose `origin` is the GitHub repository. A
  checkout with no `origin` (pre-birth) cannot have published. No checkout, or
  an unreadable origin, refuses with `RETRY_BRANCH_STATE_UNKNOWN`.
- **#1452 receipt.** `parked/<cid>/<utc>/PARK_RECEIPT.json`
  (`l9.program-execution.retry-park-receipt.v1`): per tree, its source and
  destination, the sha256 of every file (symlinks by target), a tree digest, and
  a `receipt_sha256` over the whole body. The receipt is written even if a move
  fails midway (`complete: false`). Nothing is deleted.
- **MANIFEST.** `environment/program-execution/MANIFEST.json`,
  `core/MANIFEST.yaml` and the controller template's `MANIFEST.yaml` are
  regenerated with their own generators.

## Not run

The full suite is CI's (`full suite NOT RUN (gate)`). Targeted runs are listed
in the PR body.
