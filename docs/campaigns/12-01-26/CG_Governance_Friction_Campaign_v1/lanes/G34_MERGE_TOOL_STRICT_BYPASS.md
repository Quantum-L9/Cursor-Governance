# Lane G34: `stack_safe_merge.py --run` must honour the base branch's rules when the credential can bypass them

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G34` (MERGE_TOOL_STRICT_BYPASS), red-first
  (CTO ASSIGN G34-SPEC, 2026-12-01).
- Spec and failing test by the auditor (lane-g). The builder (per CTO) writes the fix; the auditor
  does not. The builder does not edit the test.
- Base: `main` @ `78cc3748d25bda2a8ce17b1c018e36844660ab08`. Write: `Quantum-L9/Cursor-Governance` only, the
  paths under BUILDER WRITE PATHS.

## FINDING

- Ruleset `main-protection` (id 20855699, enforcement `active`) on `main` requires strict
  up-to-date status checks for `Lint and Type Check`, `Test Suite`, `Root-file append-only gate`,
  `governance-self-check` and `repo-hygiene`, and `required_review_thread_resolution: true`.
  Organization ruleset 21895545 requires `Analyze (central Core)` without the strict policy, and a
  `workflows` rule (`.github/workflows/org-ci.yml`). There is no classic branch protection
  (`GET repos/Quantum-L9/Cursor-Governance/branches/main/protection` → `404 Branch not protected`).
  Read over REST on 2026-12-01 (`GET repos/Quantum-L9/Cursor-Governance/rules/branches/main`,
  `GET …/rulesets/20855699`).
- `GET …/rulesets/20855699` reports `current_user_can_bypass: "always"` for this environment's
  credential (bypass actor `EnterpriseOwner`, mode `always`).
- Per the master: `ops/autonomy/stack_safe_merge.py --run` merged #1281 and #1278 while each was
  `mergeable_state=behind`, and GitHub accepted both through the bypass. The auditor did not
  re-verify the historical `mergeable_state` (GitHub does not keep it); the rules and bypass right
  above are verified.
- Cause in code (`main` @ `78cc3748`): `main()` checks dead base, authorization, live head and merge
  queue, then calls `_execute()`, which issues `PUT …/pulls/{n}/merge` with `sha`. Nothing reads
  `required_status_checks`, the strict policy or `required_review_thread_resolution`. The module
  docstring says "Failing required checks stay GitHub's refusal", which is false for a credential
  that can bypass: GitHub does not refuse.

## OBJECTIVE

Before any merge transport, `--run` refuses a PR that a **non-bypassing** actor could not merge under
the base branch's rules. At minimum:

- (a) **strict up-to-date:** `mergeable_state` is `behind` and any applicable rule requires strict
  up-to-date status checks (ruleset `strict_required_status_checks_policy: true`, or classic
  `required_status_checks.strict: true`);
- (b) **required contexts:** any required status context (union over every applicable ruleset rule
  and classic protection, strict or not) is absent, pending, or not `success` at the exact bound
  head (`--head-sha`), reading check runs and commit statuses;
- (c) **thread resolution:** the rules require review-thread resolution (ruleset
  `required_review_thread_resolution`, or classic `required_conversation_resolution.enabled`) and
  the PR has an unresolved review thread.

Further rules:

- The refusal prints a `MERGE_PENDING` record naming the unmet rule (the word `behind`, the context
  name, `thread`, or `rules` for unreadable) and exits `MERGE_PENDING_EXIT`. It does not call any
  merge transport (REST `PUT …/merge`, `gh pr merge`, auto-merge, a GraphQL merge mutation).
- The refusal is identical whatever bypass right the credential holds. The check must not read or
  branch on `current_user_can_bypass` or bypass actors.
- No override flag, no environment opt-out.
- Read the rules from `GET repos/{o}/{r}/rules/branches/{base}`, and classic protection from
  `GET repos/{o}/{r}/branches/{base}/protection`. A `404 Branch not protected` means no classic
  protection. Any other failure on either read, or on the status, check-run or thread reads that a
  rule makes necessary, refuses (fail closed) and says the rules could not be read.
- Placement: after authorization and the live-head recheck, before the merge-queue hand-off and
  before `_execute()`. Whether the queue path also runs the check is the builder's choice; state it
  in the PR.
- GitHub reads go through the module's existing REST helper (`_gh_rest_json`, i.e. the `gh`
  executable). Review threads may be read with `GET …/pulls/{n}/ccr/review_threads` (`resolved`
  field) or the GraphQL `reviewThreads { nodes { isResolved } }` query; the test serves both.

### Offline probe mode (binding, from the auditor's prototype)

`tests/ops/autonomy/test_stack_safe_merge.py` and `test_stack_safe_merge_queue.py` drive `--run`
offline through `L9_STACK_PROBE_FILE`, with no `gh` reads. A check that always reads live rules
breaks 17 of their tests (prototype, below). Those files are read-only for this lane and must stay
green. So: when `L9_STACK_PROBE_FILE` supplies an entry for the PR, the rules check reads its inputs
from that entry (for example `branch_rules`, `mergeable_state`, `required_statuses`, `threads`), and
an entry that declares no branch rules is treated as a branch with no rules. With no probe file the
check reads GitHub, as the new test requires. Name the probe fields in the PR.

## TEST (created by the auditor: `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py`)

The file in this PR is the test; the builder does not edit it. Seam: a fake `gh` executable on
`PATH` that serves every REST GET and the GraphQL thread query from a fixture modelled on the live
rules above, and logs every invocation; authorization, the stack probe and `long_lived_head` are
patched at their existing module seams. No probe file is set.

| Case | Expectation |
|---|---|
| `test_behind_pr_under_a_strict_rule_is_refused` | `behind` + strict rule → MERGE_PENDING naming `behind`; no merge transport |
| `test_refusal_is_identical_whatever_bypass_right_the_credential_holds` | `current_user_can_bypass` `always` vs `never` → both refused, identical exit and output |
| `test_required_context_pending_is_refused` | `Test Suite` `in_progress` → refused naming it |
| `test_required_context_absent_is_refused` | `Test Suite` has no run or status → refused naming it |
| `test_required_non_strict_context_failed_is_refused` | `Analyze (central Core)` (non-strict rule) `failure` → refused naming it |
| `test_unresolved_threads_under_the_thread_rule_are_refused` | 2 unresolved threads → refused naming `thread` |
| `test_unreadable_rules_are_refused[branch-rules-endpoint-fails]` | rules endpoint HTTP 502 → refused naming `rules` |
| `test_unreadable_rules_are_refused[classic-protection-endpoint-forbidden]` | classic protection HTTP 403 (not 404) → refused naming `rules` |
| `test_clean_pr_merges` | every rule met → exactly one merge transport carrying the head sha; `MERGED` |
| `test_repository_with_no_strict_rule_is_unaffected` | non-strict rule only, head behind base, an unresolved thread (no thread rule), required context green → merges as today |

## RED OUTPUT on `78cc3748d25bda2a8ce17b1c018e36844660ab08`

Command: `.venv/bin/python -m pytest tests/ops/autonomy/test_stack_safe_merge_strict_rules.py -q -p no:cacheprovider --tb=line`

```text
E   AssertionError: a merge transport was called on a refusal: [['api', '--method', 'PUT', 'repos/Quantum-L9/Fixture-Repo/pulls/53/merge', '-f', 'merge_method=squash', '-f', 'sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa']]
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_behind_pr_under_a_strict_rule_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_refusal_is_identical_whatever_bypass_right_the_credential_holds
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_required_context_pending_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_required_context_absent_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_required_non_strict_context_failed_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_unresolved_threads_under_the_thread_rule_are_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_unreadable_rules_are_refused[branch-rules-endpoint-fails]
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_unreadable_rules_are_refused[classic-protection-endpoint-forbidden]
8 failed, 2 passed in 2.82s
```

Every red case fails the same way: today's code issues the REST merge. The two passing cases are the
positive controls (`clean`, `no strict rule`); they must stay green after the fix.

## PROTOTYPE (auditor scratch, not published)

A ~50-line `_branch_rules_refusal(repo, pr, head_sha)` called in `main()` right after
`bound_sha = str(auth["head_sha"])` (rules endpoint plus classic protection with 404 = none; strict
plus `mergeable_state == "behind"`; union of required contexts against check runs and the combined
status at the head; `ccr/review_threads` when the thread rule applies; every read failure refuses):

| Run (scratch copy) | Result |
|---|---|
| this test | 10 passed |
| `test_stack_safe_merge.py` + `test_stack_safe_merge_queue.py`, check always live | 17 failed (probe-mode tests now hit `gh`) |
| same, with the probe-mode branch above | no failure caused by the check; the 10 that remain fail identically with the unmodified module in the scratch copy (scratch has no git checkout) |

In the real worktree, unmodified, those two files give 72 passed. The builder proves them green at
the PR head.

## BUILDER WRITE PATHS

- `ops/autonomy/stack_safe_merge.py`

Read-only: `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py` (this lane's test, the
auditor's), `tests/ops/autonomy/test_stack_safe_merge.py` (G02's), `test_stack_safe_merge_queue.py`,
`ops/autonomy/merge_gate.py`, `ops/autonomy/pr_board.py`.

## ACCEPTANCE

- `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py`: 10 passed, unchanged from this PR.
- `tests/ops/autonomy/test_stack_safe_merge.py` and `test_stack_safe_merge_queue.py` green and
  unchanged; `tests/ops/autonomy/test_merge_gate.py` green.
- The module docstring no longer claims failing required checks "stay GitHub's refusal"; it states
  the pre-merge rules check and that it is bypass-independent.
- No override flag or environment opt-out was added (auditor reviews `--help` and the diff).
- `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
- The auditor re-audits the builder PR at its exact head.

## RUNTIME IMPACT (grounded in `main`'s rules as read on 2026-12-01)

Merges on `Quantum-L9/Cursor-Governance` `main` that succeed today through the bypass and are refused
afterwards:

| Today | After G34 | Rule |
|---|---|---|
| head `behind` main, all checks green (#1281, #1278 per the master) | refused; merge `main` into the branch, wait for CI | strict policy on the five `main-protection` contexts |
| any of the six required contexts pending (CI still running), e.g. #1271 at `fc0cb6dc` during this audit | refused until it completes `success` | required contexts at the exact head |
| a required context absent (job not triggered, renamed, path-filtered out) | refused | same; a renamed job needs the ruleset updated, not a bypass |
| a required context `failure`/`cancelled`/`neutral`/`skipped` | refused | same. A `skipped` required job may be accepted by GitHub for a non-bypassing actor in some setups; G34 refuses it, and the builder states the choice in the PR |
| an unresolved review thread | refused until resolved | `required_review_thread_resolution` |
| rules or protection unreadable (gateway 403/5xx) | refused, "rules could not be read" | fail closed |

Unaffected: a repository or branch whose rules have no strict policy, no required contexts and no
thread rule (positive control); PRs already merge-clean; the merge-queue hand-off for a
queue-protected base, if the builder places the check after it (stated in the PR).

## NON-GOALS AND HOW G34 LEAVES OTHER LANES

- **G02** (declared method, repository merge settings, stacked-child stop, audit verdict): not folded
  in. G34 adds one pre-merge rules check inside `main()`'s `--run` path; G02 keeps it when it
  restructures the run path, and `test_stack_safe_merge_strict_rules.py` is the pin that it did.
  G34 does not touch `test_stack_safe_merge.py`.
- **G19** (single merge path, `merge_gate.py`): not folded in. `merge_gate.py` is untouched. Once
  G19 makes `stack_safe_merge.py --run` the only merge path, G34's check is what makes that one path
  honour the rules for a bypassing credential; G19 relies on it and adds nothing for it.
- Not evaluated by G34 (record, no lane): the `workflows` rule (org ruleset 21895545,
  `org-ci.yml`), `required_approving_review_count` (0 on `main` today), code-owner review,
  last-push approval, signed commits and deployments. With bypass these are skipped too; a later
  lane can extend the same check. The CTO decides.
- No change to the rulesets, their bypass list, or the credential.
- Residual risk, recorded only: `L9_STACK_PROBE_FILE` already replaces the live head and stack reads
  for anyone who sets it; under the probe-mode rule above it also supplies the branch rules. G34
  does not change who can set it.
