# Lane PREPUB-PARITY — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ (master M-ASN-CG-225, queued overnight).
Copy of the CTO brief, followed by the builder's evidence and decisions.

## Spec (brief)

Operator, verbatim: "Que this up for whenever there's an available agent to take it don't
interrupt I want it qued up and done over night."

Repos: Quantum-L9/Cursor-Governance (changed here) and Quantum-L9/l9-ci-core (read-only;
Core changes go through the CI CTO's pool via the master, never a direct PR).

Objective: close the gap between local coding-agent verification and central CI. Today
CG's PR gate skips consumer tests ("consumer tests are owned by the consumer repository
and its CI; this gate did not run them"), while Core runs the consumer repo contract:
setup, validate, check, test-fast. Make `make pr` run the consumer's applicable Core
phases locally before publishing, so a revision is published once and CI only confirms
it.

Reuse ONLY: Core's repository execution runtime (l9.repo-execution/v2, Repo.mk) and its
toolchain lock; Core's impact-scoped test selector; CG's content-bound receipt reuse and
the STOP LOOPING latch; the existing generators. NEVER: a new checker, a new receipt
format, or a revival of the CI-parity system retired 2026-12-03.

Step 1 (evidence first): replay recent failed first-run PRs; classify whether local
execution of the applicable Core phases would have caught each.
Step 2: implement only that change. Keep hosted-only checks and the nightly suite hosted.
Reuse receipts on unchanged inputs. Before a second repair publish on the same PR,
require a causal diagnosis. A Core interface need is a CTO-QUESTION.
Step 3: add first-pass-yield measurement (PRs passing initial required CI / PRs with
completed initial required CI), repair publishes per PR and local verification
duration. Measured values only.

Acceptance: the replay table; the gate change, green, with targeted tests; local
verification duration measured on 3 real PRs; no gate weakened; nightly, canary and
scheduler config untouched.

## Step 1 — replay (evidence)

Gathered read-only through `gh api` (REST). Scope limit: only Quantum-L9/Cursor-Governance
was readable from this session; l9-ci-core, l9-graphiti-memory, l9-meta-injector and
l9-node-template answered HTTP 403, so every row is a Cursor-Governance PR (CG is itself a
make-v2 Core consumer: `.l9/repo-workflow.json`, `Repo.mk`). Of the 300 most recently
updated PRs (back to 2026-12-07), 54 had a failing check run on their first CI'd head; 25
were classified from their logs. "Caught" means the failure is a deterministic in-repo
failure of a setup/validate/check/test-fast target; nothing was re-run per PR.

| PR | failed check(s) on the first head | root cause (from the log) | phase | local Core phases catch? |
|---|---|---|---|---|
| 2030 | replay (architecture_intelligence, domain_contracts_conformance) | trusted replay `REPLAY_MISMATCH_OR_ERROR` | hosted-only | no |
| 2011 | Analyze (central Core) | test-fast: g28 conformance-history test lists 6 receipts | test-fast | yes |
| 2044 | verify (technical_coordination) | `PROJECTION_PROFILE_MISMATCH` (@3 expected, @2 observed) | validate | unknown |
| 1939 | Test Suite | `AUDIT_EVIDENCE_MISSING` in audit_verdict tests | test-fast | yes |
| 1930 | Test Suite | same `AUDIT_EVIDENCE_MISSING` | test-fast | yes |
| 1960 | verify (technical_coordination, operating_plane_v2) | `ADMISSION_AUTHORITY_NOT_ACCEPTED` (authority repo main) | hosted-only | no |
| 2016 | Test Suite | g28 test: 6 conformance receipts | test-fast | yes |
| 2017 | Analyze (central Core) | memory-pin consumer audit: `still binds package 2.6.0` | test-fast | yes |
| 1871 | Analyze (central Core) | memory-pin consumer audit: `remains ==2.6.0` | test-fast | yes |
| 2018 | Analyze (central Core) | CI-coverage pair: test file in no PR job / not in REPO_TEST_FAST_PATHS | test-fast | yes |
| 1782 | Analyze (central Core) | same CI-coverage pair | test-fast | yes |
| 1828 | Analyze (central Core) | `ModuleNotFoundError: launch_record_fixture` at collection | test-fast | yes |
| 1643 | Analyze (central Core) | hook token issuance timing test `assert 0 == 1` | test-fast | unknown (timing) |
| 1617 | Analyze (central Core) | literal check name in functional files (core_contract test) | test-fast | yes |
| 1696 | Test Suite | `FileExistsError '/bin/grub-ntldr-img'` (runner filesystem) | test-fast | unknown (runner) |
| 1816 | governance-self-check | adapter suite `FileNotFoundError SETUP_SCRIPT.md` | test-fast | unknown |
| 1800 | governance-self-check | repo-docs ADR contract violation | validate | unknown |
| 1914 | governance-self-check | stacked base ref gone (`couldn't find remote ref`) | hosted-only | no |
| 1760 | Lint and Type Check; Analyze | `ruff format --check`: 1 file would be reformatted | check | yes |
| 1676 | Biome | `File content differs from formatting output` | check | yes |
| 1608 | Lint and Type Check | conflict marker `=======` in a TODO.md | check | yes |
| 1849 | CodeQL | overly permissive chmod mask | hosted-only | no |
| 1853 | gitleaks | committed secret | hosted-only | no |
| 1729 | gitleaks, CodeQL, GitGuardian | committed secrets | hosted-only | no |
| 1603 | pip-audit, memory lifecycle proof | dependabot: CVE, no GH_TOKEN | hosted-only | no |

Counts: 25 kept — caught 13, not caught 7 (all hosted-only), unknown 5. By phase: setup 0,
validate 2, check 3, test-fast 13, hosted-only 7. Wider pattern over the 54: the
`/bin/grub-ntldr-img` runner failure hit 9 first heads; the CI-coverage test pair hit 7.
In 2016, 1828 and 1939 the failing tests are outside the PR's diff, so the changed-file
gate could not have selected them; the whole `make test-fast` does.

Core's impact-scoped selector (`tools/pr_test_scope.py`, run locally on the 6 most recent
main merges) returned `mode: full` for all 6 ("adding tests/... can change which tests CI
collects", "a change to tests/ops/autonomy/conftest.py can change every test", ...), so
CI runs the whole test-fast for CG in practice.

## Step 2 — the change, and decisions

- **Core phases in the gate** (`ops/scripts/run_pr_gate.sh`, `_gate_run_core_phases`): a
  workspace with `.l9/repo-workflow.json` (schema `l9.repo-execution/v2`) runs
  `make setup validate check test-fast` (make-v2) or `... test` (make-v1) through its own
  facade, in Core's order (`v2_run_phases` for a pull_request event), first failure
  stops. A workspace without the contract is not gated; an unrecognised contract fails
  closed. Outer `MAKEFLAGS`/`MAKELEVEL` are dropped so the phase runs as CI calls it.
- **Base-aware (master ruling M-BLK-CG-254, option b)**: a failing phase is re-run at
  the merge base with `PR_BASE` in a temporary detached worktree. A failure the change
  introduces blocks. A failure present identically at the base (every failing pytest node
  id, or for other phases every failure line, also fails there) is printed verbatim,
  recorded with `ops/autonomy/session_debt.py record core-phase-base-red-<phase>-<base>`,
  does not block the local publish, and the later phases still run; CI enforces
  FIX-FIRST at merge. A base that cannot be built or compared counts as introduced.
  This replaces "stops at the first failure" above for inherited failures only.
  The base re-run uses HEAD's provisioned environment (the workspace `.venv`) and never
  provisions a second one, so it compares the code change alone: a pytest phase re-runs
  only HEAD's failing node ids at the base (1.4 s for this lane's three, against a second
  ~17 min test-fast); another phase runs `make <phase>` there. A changed dependency
  manifest (uv.lock, pyproject.toml, requirements*.txt, package*.json) or a failing setup
  counts as introduced. (The first design re-provisioned an environment in the base
  worktree; under `make pr` that setup failed and the verdict compared HEAD's failures
  with setup output, calling inherited failures new.)
- **Sequential, after the reader wave**: Cursor-Governance's `repo-setup` re-syncs the
  `.venv` the wave's pytest job uses, so the phases never run beside it.
- **Receipts and latch reused**: an unchanged tree reuses the existing PASS receipt
  (the gate exits before any stage); a failing phase is a red tree and latches STOP
  LOOPING like every other stage. No new receipt format; no environment-block flag after
  the wave (pinned).
- **Selector not wired**: with every recent CG merge scoping to `full`, the selector buys
  nothing locally today; Core exposes it only through a GitHub-event-shaped wrapper, so
  wiring it would also mean re-implementing that wrapper's misfire fallback. Not a
  CTO-QUESTION for this lane: no Core interface is needed for the evidence-justified change.
- **Hosted-only stays hosted**: replay, admission, CodeQL, secret-scanning services,
  dependency review, pip-audit and the PR body checks are not run locally. Nightly,
  canary and scheduler configuration are untouched.
- **No CI-parity revival**: no wave job or text names parity; `test_pr_gate_overlap_routing`
  and `test_ci_parity_hooks` guards stay green.
- **Repair guard** (`ops/scripts/open_pr_after_gate.sh` → `ops/autonomy/pr_board.py
  --repair-guard`): publishing onto an open PR whose latest CI'd head has a red required
  check is a repair publish. Before the second one, the head-bound
  `.l9/pr/pr-intent.json` (existing `l9.pr_intent.v1`, new optional key
  `causal_diagnosis`, ignored by the composer) must state a diagnosis of at least 40
  characters naming a red required check. Unreadable telemetry fails closed (E6). Only
  `make pr` is guarded.

- **Clean phase environment**: a phase runs without the outer make's or the gate's
  bindings (`PYTHON` exported by Repo.mk; the gate's `UV_PROJECT_ENVIRONMENT`,
  `UV_LOCKED`, `VIRTUAL_ENV` and governance-venv `PATH`), as CI runs it. Without this a
  consumer's or a base worktree's `make setup` targeted the governance/HEAD venv; the
  first publish attempt reported inherited failures as new because of it.
- **Base log kept** at `.l9/pr/core-phase-base-<phase>.log` with the base exit status
  printed, so a base-aware verdict can be checked.
- **Test isolation defect fixed**: `test_pec_velocity`'s refill-failure test pointed
  `L9_PEC_QUEUE` at `/nonexistent/queue.json`; `pec_fill`'s lock creates its parent,
  which as root created `/nonexistent` on the host and failed
  `test_publish_path_gate`'s `git -C /nonexistent` case in every later run (CI runs
  non-root, so CI never saw it). The test now uses a missing path under `tmp_path`.

## Local verification duration (measured)

Core phases (`make setup validate check test-fast`) timed sequentially at three real
merged PR heads in wired worktrees on this 4-core container:

| PR | head | setup | validate | check | test-fast | total |
|---|---|---|---|---|---|---|
| #2040 | 7c22592f | 1 s | 2 s | 3 s | 985 s | 991 s |
| #2027 | 977a0778 | 1 s | 3 s | 4 s | 1511 s* | 1519 s* |
| #2017 | af846645 | 1 s | 2 s | 4 s | 1293 s* | 1300 s* |

\* overlapped this lane's own `make pr` run on the same 4 cores (contended).
A clean full test-fast at 9a95aca took 1069 s. CI's Analyze (central Core) took 4-20 min
on the same PRs. All three heads' test-fast exited 2 here, on this container's own
faults only: the `/nonexistent` pollution above and `test_cross_repo_lifecycle` binding
the stale primary checkout's venv (memory 3.4.7 vs expected 3.4.8). An unchanged tree
reuses the PASS receipt and runs nothing.

## Step 3 — measurement

`python3 ops/autonomy/pr_board.py --repo <o/n> --first-pass-yield (--prs N,M | --recent N)
[--workspace <checkout>]` prints, as JSON on stdout (no receipt written):
first-pass yield = PRs passing initial required CI / PRs with completed initial required
CI; per-PR initial outcome, CI'd heads and repair publishes; and the last local gate's
`total_ms` and `core-phases` duration from `.l9/pr/gate-timing.json`. A CI'd head is a
commit that reported a required check; a cancelled/stale initial run is incomplete (left
out of the denominator); a base merge onto a green head is not a repair. The required set
is today's (live protection, default branch for a stacked PR).
