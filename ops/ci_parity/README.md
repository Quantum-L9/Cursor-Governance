# ops/ci_parity — CI's scanners, before the push (hosted Claude Code)

CI used to be the first place a CodeQL or Semgrep finding appeared: push, wait,
read the alert, fix, push again. On #659 that cost three rounds. This package
runs the same scanners, at the same versions, at the cheapest moment that still
precedes the push, and keeps only what CI would flag: NEW findings on lines the
change touched.

Doctrine: `AGENTS.md` → `CI_PARITY_HOSTED_CLAUDE_V1`. Cursor never invokes any
of this (the hooks and the `make pr` wave entry are Claude-surface only).

**2026-12-03 (operator): CodeQL is no longer a local lane.** Every commit built
a full-repository CodeQL database in the background, holding the snapshot-clone
lock past `make pr`'s gate wait (`DEFAULT_WAIT`, 600 s), so publishing failed
with "scan still running". CI's org-wide CodeQL check now analyses only a pull
request's head and judges only its changed lines (l9-ci-core AGENTS.md §60); it
is the one CodeQL verdict. The CodeQL rows below are history.

## Files

| File | Role |
|---|---|
| `tools.yaml` | The one pin manifest: tool versions, sha256, CI evidence (`ci_ref`), lanes |
| `manifest.py` | Loader shared by every consumer; the kill switch `L9_CI_PARITY=0` |
| `validate_manifest.py` | Fails when a recorded CI pin moves without a re-pin |
| `install.py` | sha256-verified, flock single-flight, idempotent install (`--check` to audit) |
| `findings.py` | One finding shape; SARIF/JSON parsers; changed-line filter |
| `fixtures.py` | Declared expect-fail fixtures: named rules must fire on fixture paths and do not block |
| `expect_fail_fixtures.json` | Consumer-repository data for `fixtures.py`: fixture roots and per-file rule ids |
| `run.py` | Lanes, CPU budget, snapshot clone, receipts; `--file` / `--commit` / `--gate` / `--status` |
| `sonar_status.py` | Read-only SonarCloud PR quality gate + issues (never a scanner run) |
| `lanes/yamllint.yaml` | yamllint config for the lane (relaxed; errors block) |

Paid-tier Semgrep runs through `ops/secrets/capability_exec.py` (entry
`semgrep-pro` in `ops/secrets/capability-exec.json`).

## When each lane runs

| Moment | Trigger | Lanes | Where | Blocks |
|---|---|---|---|---|
| Edit | PostToolUse Edit/Write (`ci_parity_posttool.py`) | fast: ruff, shellcheck, actionlint, zizmor, yamllint, biome | the edited file, in the workspace | no — findings on the edited lines go back to the agent |
| Commit | PostToolUse Bash when this worktree's HEAD moved and no receipt for it exists | every applicable lane | background, `~/.cache/l9-ci-parity/<repo>/clone` at the commit | no — writes receipts |
| Publish | `make pr` reader wave (non-Cursor surfaces) | `biome`, `semgrep-l9` only: Analyze (central Core)'s two blocking checks | snapshot clones at HEAD and at the merge-base | yes — exit 2 (a new finding) or 3 (incomplete) fails the gate |
| CI | GitHub | CodeQL and every other check | GitHub | CI |
| After push | PostToolUse on `git push` | SonarCloud read | API | no |

A lane applies only when the change touches a file it globs. `osv-scanner`
compares the changed lockfile against the base and reports vulnerabilities the
change introduced. pip-audit is installed but has no lane: the `make pr`
security wave already runs that exact pin when dependency files change.

## Only what the change introduces blocks (2026-11-21)

Operator decision: on a PR a check blocks only on what the incoming change
introduces; the nightly run is the one that scans the whole repository. Every
lane therefore classifies each finding as **new** or **pre-existing**:

| Lane kind | Baseline | How |
|---|---|---|
| default (changed lines) | `changed-lines` | the merge-base line diff: a finding off every changed line is pre-existing |
| `semgrep-pro`, `osv-scanner` | `native` | the tool subtracts the base itself (`--baseline-commit`; base lockfile diff) |
| `scope: changed-files` / `whole-tree` (`biome`, `semgrep-l9`) | `merge-base` | the lane re-runs on a snapshot of the merge-base and findings are matched by fingerprint |

The fingerprint follows Semgrep's `match_based_id`: tool, rule, path (through
`git diff -M` renames) and the matched code, approximated by the finding's
whitespace-normalized source line, counted per repeat. A finding whose line
moved within its file, or whose file was renamed, stays pre-existing. Known
limits, both erring toward blocking: code moved into another file, or a
finding whose own line was edited, counts as new. A Core refusal
(`core/...`) is never pre-existing. `semgrep-l9` runs through the SDK
wrapper, which has no baseline flag, so it uses the re-scan rather than
Semgrep's own `--baseline-commit`.

- A **new** finding blocks exactly as before (exit 2).
- A **pre-existing** finding never blocks and is never dropped silently: the
  gate prints `WARN  <lane>: N pre-existing finding(s)` and one
  `WARN  pre-existing <path:line>` per finding that would have blocked.
- **Unknown never passes** (exit 3, `BLOCK cannot-evaluate` / `INCOMPLETE`):
  an unresolvable merge-base, a merge-base scan that fails, a lane whose scan
  did not finish (a non-`SKIP` notice, such as Core's gate exiting 6), or a
  scan still running at `L9_CI_PARITY_WAIT`. When the baseline is unavailable
  every finding stays new. `skip` (tool absent, lane not applicable, Core
  disabled) is unchanged.
- Each lane's receipt records `new`, `preexisting`, `preexisting_blocking`,
  `baseline` and `incomplete`; an incomplete receipt is never reused.

## What blocks, and why it matches CI

- **Diff scope.** Findings are kept only when they land on a line added or
  modified between the merge-base and the commit. The base is the open PR's
  base branch (REST GET), else `PR_BASE`, else `origin/main`. A lane whose CI
  check judges more declares `scope:` in `tools.yaml`: `changed-files` keeps
  every finding in a changed file (Biome), `whole-tree` keeps every finding
  (Core's Semgrep gate).
- **CodeQL.** CI's analysis is diff-informed: a data-flow result counts when
  its source or sink is in the diff. `findings.py` keeps every flow location for
  that reason; checking only the reported sink line misses real alerts.
  Blocks on error level or security-severity ≥ 7.0, like code scanning.
- **Semgrep (`semgrep-l9`) is Core's central Semgrep SDK gate.** Since
  l9-ci-core `docs/semgrep-runs-nightly.md` (2026-11-21) Core runs it in
  `central-semgrep.yml` (nightly sink, promotion canary), no longer inside
  Analyze (central Core). It runs the pinned `l9-ci` SDK the way
  `central-semgrep.yml` does: `semgrep run` then
  `gate evaluate`. The SDK source sits at `.l9/runtime/sdk/source` in the
  snapshot, because Semgrep names each rule by its config path and Core's policy
  keys read `l9.runtime.sdk.source.l9_ci...`. The governance is resolved by
  Core's own actions, fetched from l9-ci-core at `core_ref` and run exactly as
  `central-semgrep.yml` runs them: `resolve-consumer-metadata` reads the scanned repository's
  `.l9/ci.json`, then `resolve-governance` takes its `product-kind` and stages
  the `pr_fast` strictness, requiredness, `semgrep-policy.yaml` and identity
  maps under `.l9/runtime/org-governance`; Core never uses this repository's
  `.github/governance` files for this gate. **Constellation scope** (Core #237):
  only a repository declaring `product_kind: node` gets the policy unchanged.
  Any other repository gets Core's scoped policy, in which the four Gate routing
  rules are `disabled`: they still run and the lane reports them as `note`, but
  they cannot block. An inadmissible `product_kind` makes Core's action exit
  non-zero; the lane then blocks with Core's own message (rule
  `core/resolve-consumer-metadata` or `core/resolve-governance`) without running
  Semgrep. The rule list and the scoping live only in Core. Core judges
  the whole tree, so the lane scans the whole tree, and blocks on a finding
  Core's gate blocks only when it is not already at the merge-base. The
  verdict is `gate evaluate`'s exit (0 pass, 1 fail, 6 incomplete): `semgrep
  run` exits 0 even when semgrep wrote no report. Behind an HTTPS proxy the SDK
  hands semgrep only PATH/HOME/TMP*, so a mode-0700 shim first on PATH restores
  the proxy settings for that one process and is deleted when the lane ends.
- **Semgrep Pro.** `semgrep ci --dry-run` fetches the org policy with the token
  and creates no scan. Advisory until probe U1 proves parity with the
  `semgrep-cloud-platform/scan` check.
- **Biome** blocks only when the scanned tree has `biome.json` or `biome.jsonc`
  at its root, the same predicate as Analyze (central Core)
  (`hashFiles('biome.json', 'biome.jsonc')`; otherwise `not_applicable`). Core
  runs `biome ci` in blocking mode with its locked 2.5.8 binary, so any finding
  in a changed file blocks. A repo with neither file skips the lane and does
  not fail the gate.
- **New tools** (actionlint, zizmor, shellcheck, yamllint) block on error level
  on changed lines only, so existing debt never blocks.

## Expect-fail fixtures (canaries and parity witnesses)

A canary deliberately carries code a central rule must flag. Without a
declared class the gate either blocks it, so the witness can never be
published, or is relaxed by hand, so nothing proves the rule still fires.
`expect_fail_fixtures.json` declares the class as consumer-repository data:
per repository, fixture `roots`, and per file under them the exact rule ids
each lane must report (`semgrep-l9`, `bandit`, ...). `fixtures.py` applies it:

| Finding | Outcome |
|---|---|
| A named rule on its declared file | `expect` line; does not block |
| A named rule that did not fire on a file the lane scanned | FAIL, rule `ci-parity/expected-finding-missing`, so a witness cannot rot silently |
| Any other finding on a fixture path, including a file under a root with no entry | classified exactly as before (blocks on the lane's `block` list) |
| Any finding outside every root, or in a repository with no entry | unchanged |
| A malformed manifest | FAIL, rule `ci-parity/fixture-manifest-invalid`; never read as "no fixtures" |

The Bandit step of `ops/scripts/run_pr_security.sh` routes fixture files
through the same manifest (`fixtures.py split`, then `fixtures.py bandit` on a
JSON report), so a fixture needs no `# nosec`. The manifest bytes are part of
the receipt digest. Evidence (2026-11-20): EIE `canary/ci-ul-eie` @ `411f9ef8`,
`semgrep-l9` lane `blocking=0 expected=2` (both central rules on
`central_rule_bad.py:8`); Bandit 1.9.4 on the same files: three declared
B602, verdict pass.

## Parity proof (2026-09-24)

| Commit | CI verdict (CodeQL) | Local `run.py --gate` |
|---|---|---|
| `745a1b06` (#659 before its fix) | 3 new high alerts: `py/clear-text-logging-sensitive-data` at `ops/secrets/infisical_cli_login.py:73`, `ops/secrets/session_start_secrets.py:228`, `ops/scripts/session_start_runtime_report.py:933` | `blocking=3`, the same rule at the same three lines, nothing else |
| `29c767df` (#659 fixed) | CodeQL green | `blocking=0`, exit 0 |

Both runs: 4 CPU container, ~2.5 min wall-clock (CodeQL dominates). That scan
stays on CI. `make pr` does not start it, and the push hook does not wait on it.

### Core Semgrep gate (2026-11-06)

| Commit | CI verdict (Analyze (central Core)) | Local `semgrep-l9` |
|---|---|---|
| `0f3612da` (#829 before its fix) | `gate-result.json` status fail, 7 blocking: `hardcoded-credential` at `ops/memory/agent_assertion.py:34,39`, `ops/scripts/validate_legacy_doctrine_residue.py:229`, `ops/secrets/infisical_cli_login.py:60`, `ops/secrets/login_registry.py:18,20`; `sql-string-format` at `ops/memory/store_compat.py:96` | `blocking=7`, the same rules at the same seven lines, ~71 s |
| `3cd61988` (main) | green | `blocking=0`, ~69 s |

### Constellation scope (2026-11-13, Core `ff4d6c9`)

| Tree | Before (unscoped node policy) | After (Core's resolver) |
|---|---|---|
| Quantum-L9/Gate_SDK `cbfd8d8` (no `product_kind`) | `blocking=3`: `httpx-direct-node-dispatch` at `src/constellation_node_sdk/gate/registration.py:274`; `hardcoded-peer-node-url` at `examples/application_client/app_client.py:38`, `examples/worker_node/worker_node_template.py:174` | `blocking=0 advisory=3`: the same three, as `note` |
| the same tree with `product_kind: node` | — | `blocking=3`, the same three |
| the same tree with `product_kind: bogus` | — | `blocking=1`: `core/resolve-consumer-metadata` — `product_kind must be one of ['dependency', 'node']` |

## Concurrency without collision

- Scans read a `git clone --shared` checkout of the commit, never the working
  tree, so edits in progress are neither read nor dirtied (the make pr gate's
  dirtiness detector stays quiet).
- One flock per repository serializes the snapshot clone; a newer commit
  cancels an older commit's run (latest wins).
- No scanner outlives the run that started it (2026-12-03). Every scanner runs
  in its own process group, recorded under `<cache>/scanners/<pgid>` with its
  owner's pid. A lane timeout, a cancellation (`cancel_older`) and SIGTERM or
  SIGINT of the run each end the scanner's whole group: SIGTERM, then SIGKILL
  after `KILL_GRACE` (5 s). Descendants a finished scanner left behind are
  killed too, and the next run reaps the recorded groups of a run that died
  without cleaning up (SIGKILL). Before this, `semgrep-core` workers of a
  cancelled run kept ~140% CPU each for minutes and starved the gate's own
  `semgrep-l9` lane into a timeout.
- The commit hook keeps its last-seen HEAD per worktree
  (`<cache>/<repo>/worktrees/<sha256(toplevel)[:16]>/last-head`), so moving
  between worktrees of one repository never starts a scan, and it starts none
  for a HEAD whose receipts already exist.
- Lanes share a weighted semaphore of nproc slots at nice 10, so `pytest -n auto`
  in `make pr` keeps priority.
- Receipts are keyed by (commit, merge-base, lane config, tool version, runner
  code digest): any change to how a finding is judged voids them.

## Operating

```bash
python3 ops/ci_parity/install.py --check      # 11/11 OK at pinned versions
python3 ops/ci_parity/run.py --status         # receipts + in-flight run
python3 ops/ci_parity/run.py --gate HEAD      # manual scan of every applicable lane
python3 ops/ci_parity/run.py --gate HEAD --lanes biome,semgrep-l9   # what make pr runs
python3 ops/ci_parity/validate_manifest.py --remote   # pins still match l9-ci-core main
python3 ops/ci_parity/sonar_status.py --auto  # SonarCloud for this branch's PR
L9_CI_PARITY=0                                # session kill switch
```

## Re-pinning

When `validate_manifest.py` reports a moved CI pin: read the CI log for the
version it now runs, update `version`, `url`, `sha256` and `ci_ref` in
`tools.yaml` together, then `install.py` and re-run the parity replay.

`l9-ci` is not re-pinned by hand. It declares `track: ci_ref`: `install.py`
reads the SDK revision Core provisions, `default.revision` of l9-ci-core
`.l9/sdk-compatibility.yaml` (the allowlist `provision-sdk` enforces; the one
full SHA `ci_ref.extract` finds there), installs exactly that commit and records
`source: ci_ref` in `state.json`, so a Core bump reaches `make pr` on the next
install with no change here. `validate_manifest.py --remote` prints an `INFO`
line when Core has moved past the hand pin and fails only when `extract` no
longer finds exactly one revision. When Core cannot be read, `install.py` keeps
the revision it last read from CI, or installs the hand pin `version` when none
was recorded, and prints a `WARN` line either way. `version` and `contains`
remain the reviewed fallback and its exact evidence; update them only when you
want a newer offline fallback.
