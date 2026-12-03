# Lane CIP-LIFECYCLE — scanner lifecycle and per-worktree commit marker

Campaign: CG-GOV-FRICTION-2026-12-03-v3 · Repository: Quantum-L9/Cursor-Governance ·
One bounded change, one PR, stacked on
`claude/determined-pascal-tqnjoh-ci-parity-no-codeql`.

## Problem (observed 2026-12-03, master CTO session)

1. **Orphaned scanners.** `ops/ci_parity/run.py --commit SHA --background` runs
   whole-tree lanes (`semgrep-l9`, `semgrep-pro`, `osv-scanner`). When a newer
   commit supersedes the run (`cancel_older`) or the run is terminated, child
   `semgrep-core` processes survive, reparented, at ~140% CPU each for 7-10+
   minutes. On a 4-core container the load average reached 10 and `make pr`'s
   own `semgrep-l9` gate lane timed out ("Semgrep execution timed out: no
   output").
2. **Scan ping-pong across worktrees.**
   `environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py` keyed
   its `last-head` marker by repository slug. Worktrees of one repository sit at
   different HEADs, so every Bash call in a different worktree flipped the
   marker and started a fresh whole-tree background scan, taking the shared
   snapshot-clone lock the gate waits on.

## Required change

a. Every scanner subprocess a lane starts runs in its own process group.
   Cancellation (`cancel_older`), a lane timeout, and SIGTERM/SIGINT of the
   commit run terminate that whole group, escalating to SIGKILL after a short
   grace. No scanner may outlive the run that started it.
b. The post-commit hook's marker is per worktree (keyed by a digest of the
   resolved `git rev-parse --show-toplevel`, beside the repository slug
   directory), and no background scan starts for a HEAD whose receipts already
   exist.

## Paths

- `ops/ci_parity/run.py`
- `environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py`
- `tests/ops/ci_parity/` (lifecycle tests in `test_run.py`)
- `environment/agents/adapters/claude-code/tests/test_ci_parity_hooks.py`
- `ops/ci_parity/README.md`
- this spec

Out of scope: `ops/scripts/run_pr_gate.sh` (owned by the base PR), CodeQL (the
base PR removes the local lane; it is not re-added).

## Acceptance

- A superseded or cancelled `run.py --commit` run leaves no scanner process
  alive (a test spawns a long-lived child in a lane, cancels, and asserts the
  child exited).
- A lane timeout and SIGTERM of the commit run terminate the lane's whole
  process group (SIGTERM, then SIGKILL after a short grace).
- The post-commit hook's marker is per worktree: alternating Bash calls between
  two worktrees of one repository at different HEADs starts no new scan once
  each HEAD was seen.
- No background scan starts for a HEAD whose receipts already exist.
- The ci_parity suites keep passing and no CodeQL lane reappears.

## Decisions (lane-local)

- `_run` spawns each scanner with `start_new_session=True` and records its pgid
  in-process and on disk (`<cache>/scanners/<pgid>` = owner pid). On-disk
  records let a newer run cancel, and a later run reap, the scanners of a run
  that was SIGKILLed and could not clean up. A recorded group is reaped only
  when its owner is dead and its pgid still leads its group (pid-reuse guard).
- Escalation is one shared grace for all targets (`KILL_GRACE` = 5 s): SIGTERM
  everything, wait, SIGKILL whatever is left.
- The SIGTERM/SIGINT handler is installed for the duration of a commit or gate
  run only and restored afterwards, so a caller (pytest, `make`) keeps its own
  handling. When the run leads its own process group (a background run), the
  handler finally SIGKILLs that group, covering helpers not started through
  `_run` (`semgrep-pro` via `capability_exec`).
- A foreground commit run records no pgid in `inflight.json`: it shares its
  caller's group, which a newer run must never signal; it is cancelled by pid.
- A scanner that finished normally has any descendants still in its group
  killed (0.5 s grace).
- The hook's receipt check globs `receipts/<sha[:12]>__*/*.json`, mirroring
  `run.receipt_dir`, rather than resolving a merge base on every Bash call; the
  gate still judges each receipt's reusability.
