Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TRIAL-MAIN
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 84294cc42b4726b1ab6af86b1bef9c78191259612de9f6f06c07ad4fab1cec3f

# TRIAL-MAIN: a release trial checks its main branch before it spends an hour

## CONTEXT
`make release DRY_RUN=1` tests in a clone of the checkout it is given. In that clone, `origin/main` is the checkout's own local `main` branch. When that branch is old, tests that compare with main measure the wrong difference and fail after about 40 minutes, although the release is sound. The release runner sets its default branch to the released commit first, so only a local trial can hit this.

## WRITE PATHS
- `ops/scripts/l9_release.py`, only the `DRY_RUN` path
- `tests/ops/scripts/test_l9_release.py`
- `skills/l9-release-publication/SKILL.md` and its `skill_intelligence_report.yaml`, only the trial step and the notes on the trial command; version and date of the skill
- generated files that the existing generators rewrite (both skill registries, the skill baseline)
- `CHANGELOG.md` (one line under Unreleased) and `docs/campaigns/12-31-26/autonomy/lanes/TRIAL-MAIN.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/TRIAL-MAIN.md`, with the `Brief-SHA256:` line in its header.

1. Before a trial starts any phase, it compares the checkout's local `main` with `main` on GitHub. Equal: go on. Different or missing: stop at once, name both commits and the one command that repairs it. It changes no branch itself.
2. When GitHub's `main` cannot be read, the trial stops and says so. It does not guess.
3. The head under trial must contain that `main`. If it does not, the trial stops and says that main has to be taken in first. This is what the skill asks for already.
4. `DISPATCH=1`, `DEPLOY_RESULT` and the plan without any variable behave as before.
5. The skill names the check in the trial step, in one or two sentences, and says how to prepare a fresh checkout.

Acceptance criteria:
- Tests with small local repositories cover: equal, older, missing, unreadable, head without main. Each refusal comes before any engine call.
- The time of a passing check is below five seconds.
- The skill's own tests, the repository-wide text tests and the registry checks pass.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.
