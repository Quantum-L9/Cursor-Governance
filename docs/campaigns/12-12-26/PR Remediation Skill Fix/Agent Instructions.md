# PR Remediation Skill Fix

Corrected pack for repairing `l9-pr-remediation`. A downstream planning agent
uses `PLANNING_PROMPT.md`. Build, after the user presses it, executes the
admitted plan under `CORRECTED_DIRECTIVE.md`.

The advisory candidate is `PLAN_DOCUMENT.json`. Its convergence status is
`blocked`. Native plan admission was not run. Use it as a finding map, not as
the executable plan.

Inspected against audit revision `11c9b6a2cc6515ad3c5cb0db0313e6ba55abeb9a`.
Rechecked on live SSOT `main` `7234be316`: `skills/l9-pr-remediation` and
`ops/autonomy/pr_fleet.py` are unchanged since that revision. Live skill
version is **5.12.0**.

The workspace copy of `SKILL.md` differs from SSOT in one Diagnose failure
line. Plan and execute against SSOT / `origin/main`, not that local drift.

An unpublished branch, `feat/nonblocking-agent-execution`, carries skill
version 5.13.0 and changes poll wording. That text is not live. Re-read law 10
on the execution base before editing it. Do not mix this repair into that
branch.

## Findings

| ID    | Finding                                                   | Recheck                                                                                                                                                                                            |
| ----- | --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| F-001 | Check-run object pagination is lossy                      | Holds. `_gh_json` returns a single object page, and `collect` flattens `check_runs` only when the payload is a dict. Multiple object pages stay a list of page objects.                            |
| F-002 | Pending checks become findings                            | Holds. `_from_check` drops only `success`, `skipped`, `neutral`, and `stale`. An in-progress check with a null conclusion becomes a finding.                                                       |
| F-003 | Distinct source findings collapse by location             | Holds. `merge_findings` collapses two findings that share file and line.                                                                                                                           |
| F-004 | Enumeration order is treated as finding identity          | Holds. Ids are `inline-{index}`, `ci-{index}`, `review-{index}`, and `thread-{index}`.                                                                                                             |
| F-005 | Scanner binding does not establish live head              | Holds for Sonar. A snapshot bound to the same pull-request number is accepted with no head SHA. CodeQL records `analyzed_commit_sha`. Debt records `head_sha`. Bind each scanner to the live head. |
| F-006 | Completeness measures discarded ledger                    | Holds. Completeness inspects the pre-merge list and does not prove that final finding identities survived.                                                                                         |
| F-007 | Audit packet selection shadows other findings             | Holds. Discovery sorts by mtime and binds the first matching repository.                                                                                                                           |
| F-008 | Audit eligibility loses exact head at consumer boundary   | Holds as a consumer gap. `load_audit_bind` copies `hold_merge` and `eligible_prs` and does not re-check the live head.                                                                             |
| F-009 | One audit finding holds independent merges                | Holds. While `hold_merge` is set, ready merges outside the forced set are held for the whole board.                                                                                                |
| F-010 | Declared local verify accepted without execution binding  | Holds. Gate D accepts `result: Passed`, a command containing `precommit-repo`, and `exit_code` 0.                                                                                                  |
| F-011 | Valid zero-thread result rejected                         | Holds, and the zero count is also treated as missing. `threads_replied` of `0` is falsy, so `0 or -1` fails the equality check. `batch_summary_posted` must be true.                               |
| F-012 | Retry rule conflates recurrence with stale evidence       | Holds. Cycle 2 or later rejects any ingested id that existed at plan time.                                                                                                                         |
| F-013 | Single-PR target expands to entire repository             | Holds. A single `{owner}/{repo}#{pr}` argument starts there, then continues through the remaining open PRs.                                                                                        |
| F-014 | Fleet fingerprint omits changed topology                  | Holds. The fingerprint is PR number plus head SHA. The same heads with a different base produce the same fingerprint.                                                                              |
| F-015 | Thread reply executor lacks live subject binding          | Holds as a live-subject gap. Replies check inspected dispositions and cited commits. They do not re-read the live head or thread state before the write.                                           |
| F-016 | Issue handoff is non-idempotent and validates output late | Holds. `--create` calls `gh issue create` with no existing-issue reconciliation, then validates the output path.                                                                                   |
| F-017 | Unknown path defaults to codebase edit hint               | Holds. An empty or missing path returns `CODEBASE`.                                                                                                                                                |
| F-018 | Initial board census and polling duplicate observations   | Holds on live 5.12.0. Law 1 runs `plan --board`, then binds the audit, then runs `plan --board` again. Law 10 polls on 15-second snapshots.                                                        |
| F-019 | Local verification contract lags richer evidence path     | Holds as a documentation lag. `convergence-loop.md` names `make precommit-repo` as the local gate and does not bind that result to the candidate evidence.                                         |

## Probe map

The advisory plan assigns eleven source-excerpt probes. The probe source is
not in this folder. Native tests must cover these behaviors:

| Probe | Finding area | Required corrected result                                                        |
| ----- | ------------ | -------------------------------------------------------------------------------- |
| P01   | F-001        | Every check-run page is flattened, including later object pages.                 |
| P02   | F-002        | A pending or in-progress check is wait evidence, not a repair finding.           |
| P03   | F-003        | Distinct findings at the same file and line both survive.                        |
| P04   | F-004        | Finding identity stays stable when input order changes.                          |
| P05   | F-005        | Scanner evidence for another head is rejected.                                   |
| P06   | F-006        | Completeness fails when the final ledger lost an identity.                       |
| P07   | F-017        | A missing path does not authorize a codebase edit.                               |
| P08   | F-010        | A declared verify result without execution binding is rejected.                  |
| P09   | F-011        | Zero review threads is a valid zero-obligation result.                           |
| P10   | F-007        | An invalid schema version is rejected, and every applicable handoff is consumed. |
| P11   | F-012        | The same finding identity may recur at a new head with fresh evidence.           |

## Corrections the plan must carry

Keep the repair inside the existing owners named by the advisory plan. Do not
add a control plane, scheduler, or universal receipt.

Pending checks wait. They do not become repair findings.

A single-PR request stays on that PR unless the user widens the scope.

An audit hold covers the affected PR and its true dependency closure.
Independent eligible PRs stay available.

A missing path stays unknown and does not grant a codebase edit.

Zero threads do not require a batch summary, and a zero count is a real zero.

A recurring finding at a new head is eligible for a new diagnosis. A repeat
against unchanged evidence stays rejected.

Issue creation validates the output path and reconciles an existing matching
issue before `gh issue create`.

Fingerprint identity includes base branch and retarget state, not only PR
number and head SHA.

Consume `pr_board.py` check identity. Do not add a second check interpreter.

Preserve the current merge-authority switch. `ops/config/merge-authority.json`
currently says `"enforcement": "disabled"`. Do not change that file. Do not
weaken required checks, thread resolution, stack safety, or `--admin` denial.

Do not change `skills/l9-issue-remediation` in this repair. If that skill still
requires `open_issues=0` before PR remediation, record the incompatible reverse
handoff and continue independent PR work.

Qualification is read-only against the current open PR cohort. Do not comment,
merge, push, or close issues during shadow comparison.

`PLAN_DOCUMENT.json` marks root policy and `CANONICAL_LAW.md` as out of scope.
Keep that boundary unless a corrected instruction would otherwise contradict a
live law fragment. In that case, append a named fragment and do not rewrite
historical paragraphs.

The advisory `gmp_handoff.may_modify` list omits board and merge tests that T6
runs. Update those tests only when the corresponding owner behavior changes.
Do not hand-edit generated registries.

Publication of the repair must show the opened PR URL. Do not stack that PR
onto an unrelated newest open PR.
