# ADR-0057: CI-parity is retired from the PR path; edit-time file lanes stay

## Status

Accepted

Lane CIP-RETIRE, campaign CG-GOV-FRICTION-2026-12-03-v3. Supersedes the PR-path
parts of `CI_PARITY_HOSTED_CLAUDE_V1` and `CI_PARITY_CORE_GATE_AT_PUBLISH_V1`
(AGENTS.md); the edit-time part of those contracts stands.

## Date

2026-12-03

## Context

`ops/ci_parity` was built to run CI's scanners before the push on hosted Claude
Code: fast lanes on each edited file, heavy lanes (Semgrep through Core's SDK
gate, Semgrep Pro, osv-scanner, earlier CodeQL) on every commit in a background
snapshot clone, and a `make pr` reader-wave job that re-ran Biome and the SDK
Semgrep gate as "parity" with Analyze (central Core).

Two things changed under it:

- **The PR check it mirrored no longer exists.** l9-ci-core removed Semgrep from
  PR CI on 2026-11-21 (l9-ci-core `docs/semgrep-runs-nightly.md`: "Semgrep no
  longer judges pull requests, merge groups or pushes"). Analyze (central Core)
  now runs repository verification, Biome, toolchain alignment and the security
  scan. Whole-tree Semgrep and CodeQL run in Core's nightly sink
  (`central-semgrep.yml`; l9-ci-core AGENTS.md §60).
- **It was the main source of `make pr` failures.** Every `make pr` failure on
  2026-12-03 came from the heavy half: snapshot-clone lock waits, whole-tree
  `semgrep-l9` timeouts ("INCOMPLETE semgrep-l9 (python): gate incomplete —
  Semgrep execution timed out: no output", four runs, ~5.5 minutes each),
  and orphaned `semgrep-core` workers loading a 4-core container to load
  average 10. One `semgrep-l9` run of this repository took 98.8 s of semgrep
  time on an idle 4-core container (2026-12-03).

The operator decided, verbatim: "CI-parity is an older concept and must be
either retired or renovated". The CTO chose to retire its PR-path role.

## Options Considered

1. Retire the PR-path role: no `make pr` job, no commit-time scan, no
   whole-tree lane; keep only the edit-time file lanes that have a live caller.
   This is the decision. It removes the failure source and the stale parity
   claim together, and CI plus the nightly sink already cover every retired
   check.
2. Renovate: keep `semgrep-l9` in `make pr` but bound it, with an explicit
   short run budget (a 180 s gate budget was built and measured in lane
   CIP-SEMGREP-BUDGET), then a changed-files-only scan whose incomplete verdict
   is a non-blocking notice. Rejected. It still mirrors a PR check that no
   longer exists, still spends minutes per publish (one head plus merge-base
   run took 221 s on a 4-core container), and keeps the snapshot clone, lock
   and orphan-reaping machinery alive for an advisory result.
3. Keep everything and only fix the lifecycle (orphaned scanners, per-worktree
   commit marker; PR #1429, CIP-LIFECYCLE). Rejected: it repairs the
   background scan's side effects but leaves the 300 s whole-tree timeout on
   the publish path, which caused the four failed `make pr` runs.

## Decision

1. **`make pr` runs no CI-parity job on any surface.** `run_pr_gate.sh` loses
   `_gate_run_ci_parity`, its `ci-parity` reader-wave job, the
   `ci-parity.env-block` marker and the env-only wave suppression that read it,
   and the `ops/ci_parity/*` entries in its gate-code digest. A test asserts the
   gate has no ci-parity job (`tests/ops/scripts/test_pr_gate_overlap_routing.py`).
2. **The heavy half is retired:** `run.py --commit`, `--background`, `--gate`
   and `--status`; the snapshot clone and its flock; the receipts cache;
   `cancel_older` and the in-flight record; the whole-tree lanes `semgrep-l9`,
   `semgrep-pro` and `osv-scanner` with their `l9-ci` and `osv-scanner` pins;
   the posttool hook's commit trigger; and `ci_parity_push_gate.py` with its
   PreToolUse registration (it already scanned nothing).
3. **Edit-time file mode stays**, because it has a live caller: the Claude
   PostToolUse observer `ci_parity_posttool.py` runs `run.py --file` on each
   edited file and returns findings on the edited lines as context. Its lanes
   are the fast ones: ruff, shellcheck, actionlint, zizmor, yamllint, biome.
   It never blocks. The same hook keeps refreshing the SonarCloud PR read after
   a `git push` (`sonar_status.py`); that is a read of CI, not a scan.
4. **What the security wave uses stays:** `install.py` (`--resolve semgrep`),
   the `semgrep` pin in `tools.yaml`, and `fixtures.py` with
   `expect_fail_fixtures.json` (Bandit fixtures). `extract_tar_inside` moves
   from `run.py` to `install.py`, its only remaining user.

## Where each former check runs now

| Former check | Where it ran | Where it runs now |
|---|---|---|
| Biome (`biome ci`, blocking) | `make pr` ci-parity job; edit time | **CI required check** Analyze (central Core); edit-time lane `biome` (advisory) |
| Core SDK Semgrep gate (`semgrep-l9`, whole tree) | `make pr` ci-parity job; commit-time background scan | **Nightly sink** `central-semgrep.yml` (l9-ci-core `docs/semgrep-runs-nightly.md`); the `make pr` security wave still runs the pinned Semgrep on the PR's changed files (`run_pr_security.sh`) |
| Semgrep Pro (`semgrep-pro`, advisory) | commit-time background scan | CI's `semgrep-cloud-platform/scan` check, the check this lane only ever tried to mirror (its requiredness is Core's to state; UNKNOWN here) |
| osv-scanner (lockfiles, advisory) | commit-time background scan | **CI required check** Analyze (central Core) security scan; `pip-audit` in the `make pr` security wave when dependency files change |
| CodeQL | removed earlier the same day (operator, 2026-12-03) | **Nightly sink** (l9-ci-core AGENTS.md §60) |
| `ci_parity_push_gate.py` | PreToolUse observer | nothing: it had scanned nothing since it stopped waiting on the gate |
| ruff, shellcheck, actionlint, zizmor, yamllint (advisory) | edit time and commit time | **Edit time** (`run.py --file`); ruff also in the `make pr` writer/reader passes |

## Consequences

- `make pr` no longer waits on a snapshot lock or a whole-tree scan, so it
  cannot fail on one, and no ci-parity scanner process can outlive a session.
- A Biome or Semgrep finding is learned from CI (or the nightly sink) instead
  of before the push. The edit-time `biome` lane still shows Biome findings in
  the edited file as it is written.
- Code no longer needed is deleted, not disabled: no switch brings the heavy
  half back. Renovating it would be a new decision.
- Out of this lane, recorded for follow-up rather than changed here:
  - AGENTS.md (append-only) still describes `CI_PARITY_HOSTED_CLAUDE_V1` and
    `CI_PARITY_CORE_GATE_AT_PUBLISH_V1`; a dated amendment there should point
    at this record.
  - `ops/secrets` keeps the `semgrep-pro` capability-exec entry, which no lane
    calls now.
  - `session_deps_cloud.sh` and `web/setup.sh` still run `install.py`, which
    now installs only the fast-lane tools, Semgrep and pip-audit; the web
    `environment.env.example` still documents `L9_CI_PARITY_WAIT`, which
    nothing reads.
