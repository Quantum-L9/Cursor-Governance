Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TRIAL-MAIN
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 4448ebed2f14e6046e410be04f1fcb6f02ab3583352bb416543086ed1a8536f4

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
