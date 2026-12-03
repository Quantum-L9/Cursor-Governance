# Lane GV2-02: Every publish-path refusal names commands the gate accepts

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-02`, priority P1.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` (V2-BASE; not `origin/main`).
- Sequenced before GV2-06 (both touch `ops/scripts/open_pr_after_gate.sh`).

## OBJECTIVE

When `make pr` refuses, the agent copies the command the refusal prints. Today several refusal
messages print commands that `ops/autonomy/local_execution_gate.py` itself refuses, or steps that no
longer exist, so every retry costs a second refusal and a diagnosis.

## EVIDENCE (origin/main `62b1a635`)

- `ops/scripts/open_pr_after_gate.sh:280`: "Re-run: python3 ops/autonomy/l4_local.py authorize-release && make pr".
  The gate refuses a chained release + publish (`rules/88-l4-local-autonomy.mdc` item 4: "never chain
  them with `&&` or `;`", `_compound_stage_note`, #933).
- `ops/scripts/open_pr_after_gate.sh:273`: "authorize-release + make pr" (ambiguous; same defect).
- `ops/scripts/open_pr_after_gate.sh:211-216`: "make improve", "Apply kernels/Recursive Alignment.md ...".
  `make pr` runs no kernel (`rules/88` item 5); the steps are stale.
- `ops/scripts/open_pr_after_gate.sh:596-598`: branch reused after merge suggests
  `git checkout -b ${branch}-followup && PR_REMEDIATE=0 make pr` (chained publish; a branch switch the
  shared-worktree gate refuses on a dirty tree).
- `ops/autonomy/l4_local.py:412` "branch drift" names no command (C9 friction 16).
- `ops/scripts/main_bound_check.py:95-97` E4 refusal names only the env breakglass.
- Friction: `docs/end-session-briefs/2026-12-01-website-seo-bot-campaign-9/GOVERNANCE_FRICTION_BRIEF.md` rows 1, 2, 16.

## CHANGE

Rewrite each refusal so that every command it suggests is one the execution gate accepts as a
single tool call, printed one per line in the order to run them (release, then publish, as separate
lines). Remove the stale kernel steps. The refusal conditions themselves do not change.

## WRITE PATHS

- `ops/scripts/open_pr_after_gate.sh` (refusal message text only)
- `ops/autonomy/l4_local.py` (refusal message text only)
- `ops/scripts/main_bound_check.py` (refusal message text only)
- `tests/ops/scripts/test_refusal_commands_runnable.py` (new)
- `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/GV2-02_RUNNABLE_REFUSALS.md` (this spec)

## ACCEPTANCE

- A test collects every suggested command line from the refusal messages in the three files (a stable marker such as a `Run:` prefix the builder introduces), and each one is accepted by `local_execution_gate.py` when judged alone (with an L4 release present where the step needs it).
- No suggested line chains `authorize-release` with `make pr`/`l9 pr`, or chains a branch change with a publish, by `&&`, `;` or `|`.
- `git grep -n "kernels/Recursive Alignment" ops/scripts/open_pr_after_gate.sh` finds nothing.
- The branch-reuse refusal names a fresh branch name and a way to move the commits there that the shared-worktree gate accepts on a dirty tree.
- Every refusal still exits non-zero at the same condition as before (existing tests for these refusals stay green, unchanged).

## NON-GOALS

- No change to what is refused, to any gate, or to the L4 receipt rules. Message text and the new test only.

## PUBLISH

`PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2 PR_STACK= PR_REMEDIATE=0 make pr`; one PR against the campaign integration branch, not `main`; own it to ready-to-merge.
