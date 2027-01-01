<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: remediation_plan
tags: [pr, plan, preflight, tracking, one-commit, makefile, board]
owner: igor_beylin
status: active
version: 3.1.0
updated: 2026-12-18
/L9_META -->

# Remediation Plan (this PR → one commit)

## Purpose

After `RUN_CONTRACT` ([run-contract.md](run-contract.md)), write a **structured plan for the PR about to be edited**, then execute the codebase batch and publish **one** commit. Remote CI is confirmation, not a discovery loop.

This is an inline working ledger (cycle proof), not a packaged report.

## Hard order

```text
RUN_CONTRACT (once) → THIS PR'S FINDINGS → PLAN → FIX BATCH + COMPANIONS →
MAKEFILE + CITED-PATH VERIFY → ONE COMMIT → SANCTIONED PUBLISH → REPLY
```

- **No fleet-wide census** after `RUN_CONTRACT` exists. Ingest the PR you are editing — complete census (CI + threads + reviews; Sonar when `sonar-project.properties` exists).
- **No file edits** until `validate_plan.py --findings` PASSes for that PR (required on Converge). Cycle 2 is rejected when finding ids were already in the plan-time ingest.
- **No commit** until the Makefile primary gate is green and cited/planned paths were checked.
- **No second commit** to "see what CI says."
- **No merge** because this PR is now green. Merge waits for FIRST_MERGE_GATE.

A locked `Remediation-Cycle` / plan whose files still match is executed, not rewritten.

## 1. This PR's findings (not a second fleet census)

Ingest open surfaces on **this** head. Always include Sonar when `sonar-project.properties` exists. Skip CodeQL/Semgrep/debt unless that check is failing or configured-and-blocking.

| Surface | How | Track as |
|---------|-----|----------|
| Required + failed checks | `gh pr checks`, `gh run view --log-failed`, annotations | `ci` |
| Human reviews + inline + issue comments | REST + GraphQL threads | `review` |
| Code-review agents | `github-code-quality[bot]`, Copilot — [code-review-agents.md](code-review-agents.md) | `code_review_agent` |
| Other bots | CodeRabbit, Gemini, `github-advanced-security` | `bot` |
| Sonar / CodeQL / Semgrep / debt | fetch scripts only when failing or blocking; output under `$PWD` | `scanner` / `debt` |

Completeness for **this PR**: every unresolved thread, every failed check, every Code Quality / Copilot comment. Do not block the plan on a green-check scanner fetch.

## 2. Plan schema (working ledger)

```yaml
remediation_plan:
  pr: "{owner}/{repo}#{n}"
  head_sha: "{40-char}"
  locked_plan_reused: false
  one_and_done: true

  # PR-level board verdict, straight from ops/autonomy/pr_board.py at head_sha.
  # It belongs here once, never on a finding: findings are about files (the edit
  # axis), the board is about the pull request.
  board: merge | fix | wait | leftover
  board_reason: "{helper reason}"
  board_declaration: ""      # --human-decision / --unfixable-check; required for leftover
  required_checks: ["{context}"]
  failing_required: []
  board_receipt: ".l9/pr/board-{n}.json"

  findings:
    - id: "cq-1"
      source: github-code-quality | copilot | human | bot | ci | sonar | codeql | semgrep | debt
      author: "{login}"
      file: "path"          # null if none
      line: 12              # null if none
      message: "{one line}"
      ownership: CODEBASE | CI_PIPELINE | ENVIRONMENT | HUMAN | FALSE_POSITIVE
      disposition: fix | reply_ack | reply_disagree | defer | already_fixed | note_pipeline | note_environment
      cluster: "{root-cause id}"
      root_cause: "{verified cause or Unknown}"
      confidence: high | medium | low | Unknown
      status: pending | done
      evidence: "{observed command or file:line that justifies this disposition}"

  clusters:
    - id: "{root-cause}"
      finding_ids: ["cq-1", "ci-2"]
      files: ["path"]
      companions: []        # generator outputs required in the same commit
      action: "{one-line fix}"

  verify:
    makefile_targets: ["pr"]   # the make pr gate is the local verify
    cited_paths: ["path"]
    extra_local_commands: []
    all_green: false

  commit_policy:
    commits: 1
    publish: "make pr"   # or "PR_STACK=auto PR_REMEDIATE=0 make pr" when the fix conflicts with another open PR
    no_verify: false
```

**Plan gate (blocks edits):** run `scripts/validate_plan.py --plan plan.json --findings findings.json` (`--findings` is required). Disposition *choice* stays here; the script only refuses a missing field, a `fix` without cause, a per-finding `board`, an ingested id with no row, or a cycle-2 plan that repeats a plan-time id against unchanged evidence. A recurring id at a new verified head with fresh evidence is a new diagnosis.

- [ ] `RUN_CONTRACT` exists for the run
- [ ] `board` + `board_reason` came from `pr_board.py` at `head_sha`; `leftover` carries its `board_declaration`
- [ ] No finding carries a `board` field (board is PR-level; ownership is per finding)
- [ ] Every ingested finding on **this** PR has `ownership` + `disposition` + `evidence` + `root_cause` (or `Unknown`)
- [ ] Every `disposition: fix` has `confidence` of `high` or `medium` and a cited-file read at the current head
- [ ] Every `fix` item is in a cluster with files + action
- [ ] Companion list is complete when touching `pec/*`, `skills/*`, or `rules/*`
- [ ] `verify.makefile_targets` lists the discovered make gate when a Makefile exists
- [ ] `verify.cited_paths` lists every finding path (even if the default toolchain excludes it)
- [ ] `commit_policy.commits == 1`

Companion miss is a plan-gate failure. Cursor-Governance: skill edits → `sync_generated_artifacts.py` → both `skill-registry.json` copies.

## 3. Local verify (blocks the push)

Local verify **is** the gate `make pr` runs before it pushes: changed-file hooks and locked ruff, once, at publish. Do not run `make precommit-repo` first (the same gate twice). Do not run `OPEN_PR=0 make pr`. Do not require `pre-commit --all-files`. Do not invoke INTERNAL `precommit` / `pr-preflight` / `pr-full`. `improve` is optional kernels, not verify.

Before publishing, run only what proves each fix: its **Proves the fix** command, never a suite ([fix-engine.md](fix-engine.md) § Test Fixes).

Rules:

1. Cited/planned paths get a real check even when `pyproject` / ruff excludes them.
2. **Never** `--no-verify` / `--no-gpg-sign`.
3. Native-ext import fail is `ENVIRONMENT`, not a lock-pin or source edit. Do not use `uv python find --system`.
4. Gate runs ≤ 5. A repair after a red gate goes into the same commit (`publish_cycle.py --amend`); still one commit at the end.
5. Do not replay every workflow `run:`.

### No Makefile

Fall back to the workflow `run:` list in [fix-engine.md](fix-engine.md). Record that fallback on the plan.

## 4. One commit, one scope-invariant remediation publish

After every `fix` cluster is `done` and its proof ran:

```bash
"$GOV_PY" skills/l9-pr-remediation/scripts/publish_cycle.py --repo {owner}/{repo} --pr {n} --plan plan.json
# → one commit + .l9/pr/cycle-{n}.json; then, as two separate tool calls:
python3 ops/autonomy/l4_local.py authorize-release
{the receipt's publish}   # make pr, or PR_STACK=auto PR_REMEDIATE=0 make pr on {branch}--fix
```

- `publish_cycle.py` stages exactly the plan's fix paths and writes the message (finding ids, deferrals, trailer `Remediation-Cycle: {repo}#{pr}/cycle-{n}`). It refuses an unpublished commit, a repeated cycle trailer, a planned fix with no change and a foreign dirty path.
- Exactly one remediator publish: the receipt's command. Only a fix that conflicts with another open PR goes to a `{branch}--fix` child and a stacked PR (CANONICAL_LAW §6.2.24, ADR-0060).
- Hook rewrites made by the `make pr` gate are committed by the gate; nothing to amend.
- **Forbidden:** a hand-typed commit or push, commit-per-finding, publish-to-probe-CI, "wip" then fixup.

## 5. Tracking during the batch

- [ ] Every `disposition: fix` is `done` or reverted + `defer` with reason
- [ ] Every non-fix disposition already has the reply text ready
- [ ] `verify.all_green: true`
- [ ] Staged names ⊆ planned files + companions (+ hook autofix tolerance)
- [ ] FIRST_MERGE_GATE still closed for this PR

## 6. When a second cycle is allowed

Only if, **after** the single publish, a **new** signal appears:

- a new review / Code Quality / Copilot / advanced-security comment with `created_at` after the publish
- a remote CI failure whose cause is an environment delta not reproducible locally

Not allowed as cycle 2: a finding that was on the PR at plan time and was skipped; an unrun local gate; splitting the batch because it looked large.

Cycle 2: re-ingest the **new** signals only, one plan, one commit. Never start cycle 4. Still no merge until FIRST_MERGE_GATE.
