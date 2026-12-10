# Lane CIP-RETIRE — retire CI-parity from the PR path

Campaign: CG-GOV-FRICTION-2026-12-03-v3 · Repository: Quantum-L9/Cursor-Governance ·
One bounded change, one PR, based on fetched `origin/main` (#1423 and #1427
merged). Supersedes lane CIP-SEMGREP-BUDGET (abandoned, unpublished) and makes
CIP-LIFECYCLE (#1429) moot: the background scan it repaired is retired.

## Problem

Operator decision 2026-12-03, verbatim: "CI-parity is an older concept and must
be either retired or renovated". The CTO chose to retire its PR-path role.

- l9-ci-core removed Semgrep from PR CI on 2026-11-21
  (`docs/semgrep-runs-nightly.md`). The required check, Analyze (central Core),
  runs verification, Biome, toolchain alignment and the security scan; CodeQL
  and Semgrep run nightly.
- `run_pr_gate.sh` `_gate_run_ci_parity` already skipped on the Cursor surface.
- Every `make pr` failure on 2026-12-03 came from the heavy half: snapshot-lock
  waits, whole-tree Semgrep timeouts, orphaned `semgrep-core`.

## Required change

1. `make pr` runs no CI-parity job on any surface: remove
   `_gate_run_ci_parity`, its reader-wave job and the ci-parity `.env-block`
   marker writer/reader from `run_pr_gate.sh`; update
   `test_receipt_suppression_is_confined_to_fetch_resolution_and_overlap`.
2. Retire the commit-time background scan (`--commit` / `--background`), the
   snapshot clone and its lock, the receipts cache and `cancel_older`; the
   whole-tree lanes `semgrep-l9`, `semgrep-pro`, `osv-scanner`; the
   `ci_parity_posttool` commit trigger; `ci_parity_push_gate` and the
   registrations.
3. Keep the edit-time `--file` mode with the fast lanes only if a live caller
   uses it; otherwise retire it too.
4. A decision record maps what was retired, why, and where each former check
   now runs (CI required check, nightly sink or edit time), plus a dated README
   amendment.
5. Delete tests only for removed code; keep every surviving behaviour's tests;
   add a test that `run_pr_gate.sh` has no ci-parity job.

## Paths

- `ops/scripts/run_pr_gate.sh`
- `ops/ci_parity/**`
- `environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py`,
  `ci_parity_push_gate.py` (deleted)
- registration source `environment/agents/adapters/claude-code/settings.template.json`
  and its generated projection `.claude/settings.json` (regenerated with
  `ops/scripts/reconcile_claude_settings.py --root <worktree> --skip-user`)
- tests under `tests/ops/ci_parity/`, `tests/ops/scripts/`,
  `ops/scripts/tests/`, `environment/agents/adapters/claude-code/tests/`
- `docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md` and the
  generated index `docs/decisions/README.md`
- this spec
- `ops/config/pr-test-coverage-baseline.json` (CTO-QUESTION raised: four
  entries removed because their test files were deleted; the baseline's own
  shrink-only contract requires it; separate commit)

## Acceptance

- `run_pr_gate.sh` has no CI-parity job or marker logic, and a test asserts it.
- No commit-time background scan, snapshot clone, whole-tree lane, post-commit
  trigger or push gate remains, and nothing registers one.
- The decision record exists and maps each former check to where it runs now.
- Surviving tests pass.

## Decisions (lane-local)

- **File mode kept.** Live caller: the Claude PostToolUse observer
  `ci_parity_posttool.py` runs `run.py --file` on every Edit/Write (observed in
  this session's own edits). `run.py` is rewritten as a file-mode-only runner;
  `--gate`, `--commit`, `--background` and `--status` are refused by argparse
  (exit 2). Edit-time judging is the edited lines, or the edited file for
  `biome` (`scope: changed-files`); no merge-base re-scan.
- **SonarCloud refresh on push kept.** It reads CI and scans nothing; only the
  commit trigger went.
- **Security-wave dependencies kept.** `run_pr_security.sh` (outside this lane)
  calls `install.py --resolve semgrep` and `fixtures.py`, so the `semgrep` pin,
  `install.py`, `fixtures.py` and `expect_fail_fixtures.json` stay.
  `extract_tar_inside` moves from `run.py` to `install.py`, its one remaining
  user, with its tests.
- **Pins removed** with their only lanes: `l9-ci` (SDK) and `osv-scanner`.
  `findings.py` drops the OSV parser and the merge-base fingerprint matcher.
  The generic `track: ci_ref` install mechanism stays with its tests.
- **Decision record path.** `docs/decisions/` exists and uses `ADR-NNNN-*.md`
  with a generated index, so the record is ADR-0057 rather than the brief's
  literal `ci-parity-retired.md`.
- **Swallow ratchet** for `run_pr_gate.sh` tightened 21 → 20 (the removed
  `install.py ... || echo WARN`).
- **Hook registration count.** `test_user_scope_settings.py` expected 23
  registrations while main's template had 24 (that pinned test was red on
  main); removing the push gate makes it 23 / 17 observers / 21 scripts.
- **Out of lane, recorded in ADR-0057 for follow-up:** AGENTS.md's
  `CI_PARITY_*` sections (append-only root file), the unused `semgrep-pro`
  capability-exec entry in `ops/secrets`, and the stale `L9_CI_PARITY_WAIT`
  in the web `environment.env.example`.
- **Incidental finding, out of lane:** `session_debt.py friction` falls back to
  the current checkout for a non-governance `--workspace`; recorded with
  `session_debt.py record session-debt-friction-cwd-fallback`.
