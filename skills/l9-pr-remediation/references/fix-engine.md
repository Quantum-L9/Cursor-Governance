<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: fix_engine
tags: [pr, fix, code, methodology, local-verify, batch]
owner: igor_beylin
status: active
version: 3.6.0
updated: 2026-12-18
/L9_META -->

# Fix Engine

## Purpose

Apply fixes for classified **codebase** findings. Independent clusters run concurrently (parallel agents/Tasks), then merge into one worktree batch; `scripts/publish_cycle.py` commits it as ONE unit and `make pr` verifies and publishes it.

## Hard Rules

- MUST classify ownership before editing; never edit CI_PIPELINE surfaces.
- MUST read the target file before editing.
- MUST understand the surrounding context (imports, types, dependencies).
- MUST NOT change code unrelated to the finding.
- MUST NOT invent a fix when `root_cause` is `Unknown` or confidence is `low`.
- MUST NOT introduce new warnings or errors.
- MUST NOT edit until the [remediation plan](remediation-plan.md) has a disposition for every census finding.
- MUST NOT commit until ALL planned codebase fixes are applied; the commit is `scripts/publish_cycle.py`, never a hand-typed `git commit`, and the publish is the `make pr` command its receipt names.
- MUST use the smallest diff that resolves the finding.
- MUST parallelize independent PRs by default: the wave comes from
  `ops/autonomy/pr_fleet.py plan`, each lane from `pr_fleet.py assign`
  (managed Task type `l9-pr-remediation`, bounded `allowed_paths`), and each
  lane ends with a result document judged by `pr_fleet.py accept`
  ([fleet-waves.md](fleet-waves.md)). Serialize only on a claim conflict the
  planner reports. Inside one lane, independent clusters are one batch and
  one commit. No campaign, no admission token.
- A fix that needs a file outside the PR's file scope still lands on that PR; only a conflict with another open PR routes it to a stacked PR (CANONICAL_LAW §6.2.24).
- NEVER push partial fixes — all or nothing per cycle for the codebase batch.

## Lesson Recall (before inventing a fix)

Before proposing a new patch, search the governance learning corpus for a matching known pattern:

```bash
rg -i "<error class or key phrase>" \
  "$HOME/.cursor-governance/learning/failures/repeated-mistakes.md" \
  "$HOME/.cursor-governance/learning/patterns/quick-fixes.md"
```

- If a match is found, apply that template (smallest diff that implements it).
- If no match, proceed with the smallest original fix.
- Do **not** auto-apply unmatched regex patches.
- Do **not** write `memory_log.json` or `session_status.md` (retired; Graphiti is session SSOT).

## Gate Discovery (MANDATORY FIRST STEP)

When a Makefile exists, the remediator local gate **is** the gate `make pr` runs before it pushes (changed-file hooks, ruff, scoped checks). It runs once, at publish. Do not run `make precommit-repo` first (that pays for the same gate twice), and do not build a second suite from every workflow `run:`.

```yaml
local_verify_commands:
  - name: "pr"
    command: "make pr"          # the receipt's publish command; its gate is the verify
    source: "Makefile:pr"
```

Before publishing, run only what proves each fix: the finding's **Proves the fix** command (§ Test Fixes). Never a suite: the push starts CI, and CI runs are never duplicated.

Also record (do not all-run):
- `.pre-commit-config.yaml` hook ids that cover **cited/planned** paths; all-files pre-commit is not the gate
- `package.json` scripts only as leftover fallback when no Makefile exists
- Workflow `run:` commands only when no Makefile exists (see [run-contract.md](run-contract.md))

Never `--no-verify`. Never `pre-commit install`. Never `make precommit` as shipping verify.

## Fix Strategies by Type

### Lint Fixes

```bash
# Try auto-fix first — use the repo's owned formatter only
npx eslint --fix {file}        # JS/TS when eslint owns the file
ruff check --fix {file}         # Python
npx biome check --write {file}  # JS/TS/JSON when biome owns the file
```

If auto-fix fails, read the rule documentation and apply manually.

### Format Fixes

Use the workspace formatter owner (see `AGENTS.md` formatter table). Do not reformat a file with a competing tool. Format-on-save for Markdown is off in this host so governance docs do not churn — do not `prettier --write` Markdown unless the finding is a Markdown format gate.

```bash
ruff format {file}              # Python only
npx biome check --write {file}  # when biome owns the language
```

Format fixes are **not** always safe. A cross-owner reformat is a protocol violation.

### Type-Check Fixes

1. Read the exact error: file, line, expected type vs actual type.
2. Check the type definition source (interface, type alias, imported type).
3. Apply the minimal fix:
   - Missing property → add it with correct type.
   - Wrong type → cast, narrow, or fix the source value.
   - Missing import → add the import.
   - Optional vs required mismatch → add `?` or provide default.
4. NEVER use `any` or `@ts-ignore` as a fix.

### Test Fixes

Priority order:
1. Fix the code under test (if the test caught a real bug).
2. Fix the test assertion (if the test expectation is wrong due to intentional code change).
3. Fix test setup/fixtures (if the test environment is stale).

NEVER delete a failing test unless the feature it tests was intentionally removed in the PR.

Proof of a fix:
1. Run the finding's **Proves the fix** command (`skills/l9-pr-audit/references/finding-threads.md`) first. It is the closing validation for that finding.
2. Stop there. **CI runs are never duplicated** (founder rule, 2026-12-24): no scoped suite, no whole catalog, no re-run of a CI job. A new head gets its CI from the push; tests run in Core's nightly full suite, not on the pull request.

Before any other local run, ask what CI already proved: `"$GOV_PY" ops/autonomy/ci_receipts.py --repo {owner}/{repo} --sha {commit}`. `tests: proven` names the nightly run that passed the full suite on that exact commit; the checks line names every check that passed on it. Cite it instead of running it again. `not_proven` is reported as such: it is neither a pass nor a reason to run the suite here.

A test that passes serially and fails in parallel shares state: diagnose and fix it, never mark it serial or skip it.

### Build Fixes

1. Missing module → add import or install dependency.
2. Syntax error → fix the syntax.
3. Circular dependency → restructure imports.
4. Missing file → check if it should exist (was it deleted accidentally?).

### Security Fixes

1. Dependency vulnerability → update to patched version.
2. Code vulnerability → apply the suggested remediation.
3. NEVER suppress a security finding without explicit user approval.

### Review Comment Fixes

1. **Suggestion block**: Apply the exact suggestion if it's correct on current source.
2. **Bug report**: Read the code, confirm the bug, apply minimal fix.
3. **Property/name correction**: Verify against type definitions, then rename.
4. **Missing null check**: Add the guard.
5. **Performance suggestion**: Apply only if clearly correct and low-risk.
6. **Code-review agent** (`github-code-quality[bot]`, Copilot): inspect the cited code first. Autofix patches are suggestions — apply only when validated. Invalid or already-fixed findings get a Disagreed / Acknowledged reply, not a silent skip. See [code-review-agents.md](code-review-agents.md).

## Local Verification Protocol (BLOCKING GATE)

After applying ALL planned fixes, run each fix's **Proves the fix** command. Then `publish_cycle.py`, `authorize-release`, and the receipt's `make pr`: its gate is the blocking local verify, and it refuses to push a red tree. Do not commit on a subset.

### Verification Rules

1. **The `make pr` gate runs every changed-file check**, not just the one that was failing. A fix for one gate can break another.
2. **If the gate fails on a real finding** → repair it in the working tree, then `publish_cycle.py --amend` (the repair joins the same, still-unpublished commit), `authorize-release`, `make pr`.
3. **Hook rewrites need nothing**: the gate commits them itself and finishes in one run.
4. **If a fix for gate A breaks gate B** → the fix is wrong. Undo it and find a better fix.
5. **If stuck in a loop** (fix A breaks B, fix B breaks A) → mark both as deferred with reason "circular regression".
6. **Maximum gate runs per cycle**: 5. If not green after 5, defer the problematic findings.

### What "locally" means

- The `make pr` gate — not a reconstructed list of CI `run:` lines, and not `make precommit-repo` before it.
- Use the locked `.venv` interpreter / cached native `UV_PYTHON`.
- If a command requires env vars that are secrets (API keys), check if it has a `--ci` or `--skip-secrets` flag.
- If a command requires external services (database, API), check if it has a dry-run or mock mode.

## Batch Discipline

```text
┌─────────────────────────────────────────────────────────┐
│  ONE-AND-DONE:                                           │
│                                                          │
│  0. RUN_CONTRACT + this PR's plan (no edits)             │
│  1. Apply fix for every planned cluster + companions     │
│  2. Run each fix's "Proves the fix"; never a suite       │
│  3. publish_cycle.py — the ONE commit + cycle receipt    │
│  4. authorize-release, then the receipt's make pr        │
│     (its gate is the local verify)                       │
│  5. gate red → repair, publish_cycle.py --amend, step 4  │
│  6. reply_threads.py --push-receipt after the push lands │
│                                                          │
│  ❌ NEVER: edit before the plan is complete              │
│  ❌ NEVER: commit after each fix                         │
│  ❌ NEVER: publish to see what CI says                   │
│  ❌ NEVER: commit or push by hand; never --no-verify     │
│  ❌ NEVER: make precommit-repo before make pr            │
│  ❌ NEVER: merge this PR because it is now green         │
└─────────────────────────────────────────────────────────┘
```

## Commit Convention

`scripts/publish_cycle.py` writes the message from the plan; the model never writes it. The success path produces exactly ONE commit for the PR:

```
fix(pr-remediation): resolve {count} findings

Fixes:
- {finding-id}: {summary from the plan}

Deferred:
- {finding-id}: {defer_reason from the plan}

Remediation-Cycle: {repo}#{pr}/cycle-{n}
```

## Rollback Protocol

Nothing is committed until `publish_cycle.py` runs, so a fix that introduces a NEW failure is still only a working-tree change:

1. Undo the bad hunk in the working tree with the edit tool.
2. Mark that finding `defer` in the plan with reason "fix causes regression", and drop its cluster from the fix set.
3. Keep the rest of the batch; continue with the remaining planned fixes.
4. Report the regression in the convergence block. Never `--no-verify`. Never invent a passing result.
