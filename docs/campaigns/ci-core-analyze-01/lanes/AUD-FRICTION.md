# AUD-FRICTION — the four Cursor-Governance items in AUD-322W's friction brief

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Priority P2. Source: Foundation auditor AUD-322W's
friction brief of 2026-12-08, relayed by the master as `[M-87]`.

## Task (restated from the CTO brief)

| Item | Friction | Fix |
|---|---|---|
| F1 | The git guardrail fails closed on `git clone <url> <fresh scratch dir> && git fetch … && git checkout --detach <sha>`. | Classify that chain as disposable by effect: the clone target is a new, empty directory, and fetch and the detached checkout stay inside it. Anything that touches an existing worktree stays guarded. No other case loosens. |
| F2 | `audit_verdict.parse_comment` rejects any text after `n/m success` on the required-CI line (`REQUIRED_CI_MALFORMED`), and a prose `Lane spec:` line fails `LANE_SPEC_MALFORMED` (#1669, #1677, core#460, Gate_SDK#101). | Document the exact verdict grammar in the auditor-facing text (the `auditor_system_prompt` in MODE.yaml, append-only) and in the `audit_verdict.py` docstring and `--help`. The parser's errors name the expected form. The parser stays strict. |
| F6 | Stack-base branches have no ruleset, so required CI reads `0/0 success`. | The verdict and the ready-check record that state explicitly, as `required CI: none declared (stack base)`, instead of the formally valid `0/0 success`. The lane-spec text says what a stack base requires. |
| F8 | Concurrent background jobs sharing one clone race on checkout. | The auditor and builder guidance states: one clone or worktree per lane or PR for concurrent jobs. |

Out of scope, noted in the PR body for Foundation: F3 and F4
(`l9-projection-admission` in `.github`, read-only to this lane), F5 (the
full-suite gate is intentional), F7 (a known degraded mode).

## Acceptance criteria

1. F1: a fresh clone → fetch → detached-checkout chain runs from a non-repository
   cwd and from a dirty session root, in both the `git -C <dir>` and the
   `cd <dir> &&` spellings. A target that exists with content, a target named by a
   segment before its clone, a bare clone, and a segment that runs outside the
   clone are judged exactly as before (failing-first tests).
2. F2: each malformed required-CI and lane-spec line is refused, and the refusal
   names the exact expected line with an example. The grammar appears verbatim
   in the docstring, `--help` and the auditor system prompt (pinned doc checks).
3. F6: `Required CI at <sha>: none declared (stack base)` parses and is recorded
   as `none_declared`. `0/0 success` is refused as malformed and names that form.
   A PASS stating none declared, and a live head whose base declares no required
   checks, each surface the explicit `REQUIRED_CI_NONE_DECLARED` finding.
4. F8: the one-clone-per-concurrent-job rule is in the auditor and builder
   guidance (pinned doc check).

## Decisions (lane-local)

- **F1 is judged by effect, at evaluation time.** A target qualifies only when the
  clone names it literally, it does not exist or is an empty directory when the
  command is judged, and no segment before the clone runs in it. Its segments
  form their own repository group, judged as a disposable checkout with nothing
  at risk (`disposable_repo`, a probe with no dirt). `--bare`, `--mirror`,
  `--separate-git-dir` and `--no-checkout` clones, and dynamic targets, are not
  fresh. The worktree-isolation gate already allows this chain and is untouched.
- **F6 keeps the merge precondition where it is.** A stack base still does not
  satisfy the required-CI condition: required CI is judged once the PR is
  retargeted to the default branch (bottom-up stack merge). This lane makes the
  state explicit; it does not decide that "none declared" is green.
- **CTO ANSWER (F6): a non-default base is never ready on its own.** A PR whose
  base is not the default branch (a stack base, or a PR stacked on an unmerged
  PR) is reported by `ready-check` as NOT READY with
  `STACKED_ON_UNMERGED_BASE`, naming the base, `required CI: none declared
  (stack base)`, and the way out. A base `ready-check` cannot read is
  `STACK_BASE_UNREADABLE`, also not ready (fail closed). `fetch_pull` now reads
  the base and the repository's default branch.
- **F2 stays strict.** No new tolerance: trailing prose after `success`, and prose
  in place of a lane-spec reference, are still refused. Only the messages, the
  docstring, `--help` and the prompt change.

## What a stack base requires (F6)

A PR whose base is a stack parent, not the repository's default branch, has no
ruleset and therefore no required checks. Its auditor writes
`Required CI at <head sha>: none declared (stack base)`, never `0/0 success`.
Every check run at the head must still be green (FIX-FIRST), and the verdict and
ready-check report `REQUIRED_CI_NONE_DECLARED`. The PR becomes ready to merge
once it is retargeted to the default branch, where its required checks are
declared and judged.

## Tests

- `tests/ops/autonomy/test_git_guardrails_fresh_clone.py` (F1)
- `tests/ops/autonomy/test_audit_friction_verdict.py` (F2, F6, F8)
- `tests/ops/autonomy/test_ready_check_stack_base.py` (F6, CTO ANSWER)
