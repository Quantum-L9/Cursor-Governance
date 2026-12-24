# OIC-R1: `l9-issue-remediation` 1.9.0, repaired from cycle 1

Campaign: ORG-ISSUE-CONVERGENCE-01, lane OIC-R1, ledger item L-2, dispatch [OIC-S2]. Base `main`
`a94894bc`.

Brief-SHA256: 256c86362c85464324232a140450c797263f92ac2ce729cd621bc918f9e40050

The digest is over the brief as the lane received it, from its `Brief-Kind:` line to the last line
of `## DECISIONS`, without the message's four-space indent and HTML escapes, with one final newline.

## Requirements

- Each of the fifteen findings has its reproduction on `main`, the change, and a regression test
  that fails on `main` and passes on the head.
- `self_test.py`, `validate_skill_pack.py` and `pytest tests/skills/l9_issue_remediation` pass.
- The version is 1.9.0 in every file that carries it; earlier history lines stay as written.
- The improvement ledger has a "Cycle 1" section with the measured values.
- No check is weakened. No new skill, framework or orchestration layer.

The evidence from the run itself is in
[`cycle-1-debrief.md`](../campaigns/12-24-26/org-issue-convergence-01/cycle-1-debrief.md).

## Reproduction

The regression tests drive the pack's scripts as subprocesses, with a recorded fake `gh` first on
`PATH`. Run them against `main`'s pack:

```bash
mkdir -p "$D" && git archive -o "$D/main.tar" a94894bc skills ops commands tests/skills pyproject.toml
tar -x -f "$D/main.tar" -C "$D"
cp tests/skills/l9_issue_remediation/test_cycle1_findings.py "$D/tests/skills/l9_issue_remediation/"
(cd "$D" && "$OLDPWD/.venv/bin/pytest" -q tests/skills/l9_issue_remediation/test_cycle1_findings.py -k finding_01)
```

On `main`, the tests of the fifteen findings (`-k finding_`): 77 failed, 12 passed, with failures
for every finding. On this branch: 89 passed. The
twelve that pass are guards for what must stay as it is: ten look-alike markers that are not
markers, a source cause that is already patched, and `--dry-run` reaching nothing. Where `main` has
no such script or option (findings 13 and 14, one test of 4), the test fails because it is missing,
which is the finding. The test that compares the new schema checker with `jsonschema` cannot import
that checker there. The tests for findings 9 and 12 fail on the behaviour the table states.

What `main` does, observed directly before anything was changed:

| # | Reproduced on `main` (`-k finding_NN`) |
|---|---|
| 1 | An unverified issue that only mentions a workflow gets `leave_ci`, and the run reports `COMPLETE`. A verified workflow defect also gets `leave_ci`. |
| 2 | The plan has no row per finding. It also lists advisory findings, which the tracker says are not counted. |
| 3 | `ask_human`, and the skill says to ask and resume after the letter. |
| 4 | The marker is not recognised, and a verified bot-managed issue gets `close`. |
| 5 | A record with misspelled keys is accepted without a word. There is no template. |
| 6 | `--output` defaults to `issues.json` in the current directory. |
| 7 | A tracker's unreadable link puts an error on the inventory, so it is partial. |
| 8 | A file path gives a `JSONDecodeError` traceback. Nothing reads the open pull requests. |
| 9 | A misspelled actions file is accepted, and so is a corrective row with no usable field. |
| 10 | The comment and close helpers send `GH_TOKEN` as a bearer, or call `gh pr view` and `gh issue close`. |
| 11 | The only publish command in `SKILL.md` is `PR_REMEDIATE=0 make pr`. |
| 12 | The gate exits 2 on `issues.json` (`automatable_issues_remain`) and on the plan (`inventory_incomplete`). |
| 13 | No disposition per issue and no post-merge step. An issue closed by the merge returns before the evidence comment. |
| 14 | No way to record a failed attempt. |
| 15 | No way to record friction. |

## Changes

| # | Change | Where |
|---|---|---|
| 1 | Labels and phrases are hints: only a bound verification drains an issue. A verified defect in a workflow or action file becomes a `workflow_defect` item in `pr-handoff.json`. `accept_issue_handoff.py` answers it with a work order or a named refusal, and the run stays incomplete until the item is ACCEPTED at the tip it was verified at. Settings, rulesets and secrets stay BLOCKED. | `converge_action.py`, `ownership.py`, `dispositions.py`, `accept_issue_handoff.py` |
| 2 | Each counted finding is a row with the id `{tracker}/{alert}`, verified and routed like an issue, `UNVERIFIED` until then. An `UNVERIFIED` finding is recorded, not finished: the run is not `COMPLETE` and exits 2. Full evidence makes a resolved finding `ALREADY_SATISFIED`. Advisory sections are skipped. | `ownership.py`, `dispositions.py` |
| 3 | A blocked issue needs `blocker: {name, owner, unblock_action}`. The receipt lists it and the run goes on. A missing part gives `blocker_unnamed`. `commands/issues.md` says the same. | `dispositions.py`, `human-blocker-mcq.md`, `commands/issues.md` |
| 4 | The marker must be a whole line of the body, outside a code fence or last, and the creator must be the publisher `l9-ci-core` names. The issue ends as `AWAITING_PUBLISHER_CLOSE`, the close helper refuses it, and its pull request says `Refs`. | `ownership.py`, `close_resolved_issue.py`, `pr_landing.py` |
| 5 | `schemas/verification.schema.json`, `--template verification`, and `INVALID_VERIFICATION`. | `pack_io.py`, `converge_run.py` |
| 6 | One run directory per session under `~/.l9/issue-remediation/runs/`, or `L9_ISSUE_RUN_DIR`. Paths in a governance clone and run directories in a work tree are refused. | `pack_io.py` |
| 7 | Links of trackers and bot-managed issues are not followed. An unreadable link marks its issue `UNREADABLE`, with GitHub's answer. | `issue_ingest.py` |
| 8 | `pr_landing.py` reads the pull requests and the issue over REST. `--open-prs-json` still takes offline input, inline or as a file. | `pr_landing.py` |
| 9 | Schemas and templates for the actions file and the corrective rows. `--pr` reads a row live, so no file is needed. | `converge_run.py`, `open_issues_gate.py` |
| 10 | Every GitHub call is `gh api`. | `pack_io.py`, both helpers |
| 11 | `pr_landing.py` prints the publish command for the role in `session_role.py`. An unreadable role record counts as a child. | `pr_landing.py`, `SKILL.md` |
| 12 | The plan carries the inventory's completeness fields, and the gate reads either file. An unverified issue is owed unless a pull request covers it. | `converge_run.py`, `open_issues_gate.py` |
| 13 | `FIX_PUBLISHED` is separate from `FIXED`. `post_merge.py` confirms the merged files are unchanged at the tip, then closes each issue named with a closing keyword, with evidence, or says why not. `Refs` closes nothing. Neither closing script closes a standing tracker, a bot-managed issue or a pull request. `converge_run.py --post-merge` reads the result, and only that makes a row `FIXED`. The gate writes the handoff, and the receipt names the audit state. | `post_merge.py`, `open_issues_gate.py`, `accept_issue_handoff.py` |
| 14 | `--memory-error` records `memory: UNKNOWN {error}`, redacted. The skill allows one attempt. | `converge_run.py` |
| 15 | `--friction` appends to the run's friction file, and the receipt collects it. | `pack_io.py`, `converge_run.py` |

## Decisions

- **The pack validates its schemas itself.** Its scripts run on a bare `python3`, so they cannot
  depend on `jsonschema`. The checker covers the keywords these schemas use, raises on any other
  keyword, and is compared with `jsonschema` in the tests.
- **A merged fix is confirmed by content, not by the merge.** If a merged file changed since, the
  script refuses to conclude anything and asks for a confirmation read from the code.
- **`l9-pr-audit` is unchanged.** The receipt reads the audit state with the existing
  `require_audit.bind`, so item 13 needed no edit there. `no_handoff` in cycle 1 meant that no audit
  existed yet for that head; the receipt now says so.
- **`l9-pr-remediation` keeps its version.** It gains one script and the entries that name it.

## Repairs after the audit of `b329cccd`

The lane's audit found six defects. Run against the audited code (`def5529d`), the tests of this
revision give 28 failures; here they all pass.

| Finding | Repair |
|---|---|
| F-2350-1 | `post_merge.py` treated `Refs` as a request to close, so it could close a tracker. Now a reference is `LEFT_OPEN` and is not read. `refuse_unclosable` guards both closing scripts. |
| F-2350-2 | A run with an unverified counted finding could be `COMPLETE`. The CTO ruled that it is not finished. |
| F-2350-3 | A marker alone made an issue bot-managed. It now takes the marker and the creator, as in `l9-ci-core` `tools/remediation_items.py`, read from the body only. A nested fence stays a fence. |
| F-2350-4 | `commands/issues.md` step 8 showed the old gate command. The "never waits" test now reads that file too. |
| F-2350-5 | Tests for findings 9 and 12 failed on `main` for reasons of the harness. They now fail on the stated behaviour. |
| F-2350-6 | `--dry-run` takes the live read path; a finding with full evidence no longer reads `CLOSE_OWED`; `FIXED` needs a pull request that was read; the list of changed tests is corrected; the golden test pins `pr_handoff_items`. |

## Repairs after the audit of `a78a11a1`

The second audit found one blocking defect and five others. Findings 7, 11 and 12 had one cause: the
status and the rows were computed separately. `run_status` in `dispositions.py` now computes the
status from the rows, and `STATES` is the one list of states with what each means for the run.
`converge_run.py` no longer calls `converge_complete`, which stays for the command line of
`converge_action.py`.

Their tests are named `test_audit_*` and `test_paging_*`. Run against `a78a11a1`, 72 fail and 11 pass;
the ones that pass guard what must stay. The table test puts every state on an issue and on a
counted finding, and fails when a state has no entry. It has nothing to run against there, because
the table is new.

| Finding | Repair |
|---|---|
| F-2350-7 | A resolved verdict without its evidence flags reads `UNVERIFIED` and holds the run, on an issue as on a finding. |
| F-2350-8 | A known vulnerability a tracker lists is a counted finding with its own row. A tracker that states more findings than were read is `TRACKER_UNREAD` and holds the run. Waived and fixed listings are not counted. The fixtures are l9-node-template#77 and Gate_SDK#107, trimmed. |
| F-2350-9 | A closing keyword counts only in prose. The title, the body and each commit message are read on their own. `Fixes: #5` is a candidate. A pull request that names no issue gives `NAMES_NO_ISSUE` and exit 2. |
| F-2350-10 | An issue reopened after the merge, or closed as not planned or duplicate, is `LEFT_ALONE` with the reason: no comment, no close, not `FIXED`. A confirmation does not change that. In the run, a reopened issue reads `REOPENED` and holds it. |
| F-2350-11 | A partial or errored inventory holds the run, and `holds` in the receipt names the gap. |
| F-2350-12 | A recorded commit without a pull request reads `FIX_COMMITTED`, not `FIX_OWED`, and must be a commit id. The older rule that such a commit settles the row is unchanged. |

The fake `gh` pages its lists as GitHub does, and five listings are tested past their first page.

## Checks beyond the tests

- **Mutation.** Twenty-two rules of this change were broken one at a time. Nineteen broke a test at
  once. The other three (a hint draining an issue, an ordinary issue's handoff, a merge outside the
  default branch) got a test each, and those mutants now fail too. Twelve for the rules the
  first audit's repairs add, and sixteen for the second's, each broke a test at once.
- **Live, read-only.** On l9-ci-debt-resolver at `cacccb64`, `post_merge.py` confirmed #129's fix from
  #134 (`WOULD_CLOSE` without `--apply`). #110's counted finding went from `HANDOFF_OWED` to an
  ACCEPTED receipt with a work order, and then to `HANDED_OFF`. Nothing was written to GitHub.

## Tests that changed

Eight existing tests pinned what these findings replace:

- `test_posted_body_carries_attribution_footer` and
  `test_merged_pr_title_and_body_are_observed_evidence` fake `gh api` instead of a bearer request
  and a GraphQL answer. Their assertions stay.
- `test_comment_listing_pages_until_short` reads the paging from `pack_io.gh_pages`, where it moved.
- `test_close_requires_closed_state_after_reread` runs the check instead of searching for its text.
- `test_meta_injector_qualification_is_read_only` compares every key of the unchanged golden file,
  and pins the content of the two keys the plan adds.
- `test_linked_fetch_error_is_partial` is now
  `test_linked_fetch_error_marks_the_linkage_unreadable`: finding 7 changes that outcome.
- `test_unverified_trackers_do_not_make_the_run_incomplete` is now
  `test_a_tracker_owes_nothing_but_its_counted_findings_do`. A tracker still owes nothing itself.
  Its counted findings hold the run, by the CTO's ruling on F-2350-2.
- `test_an_unverified_defect_beside_trackers_is_still_outstanding` expects the tracker's unverified
  finding in `outstanding` beside the issue, by the same ruling.
