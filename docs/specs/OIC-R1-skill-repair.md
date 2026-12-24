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
mkdir -p "$D" && git archive -o "$D/main.tar" a94894bc skills ops tests/skills pyproject.toml
tar -x -f "$D/main.tar" -C "$D"
cp tests/skills/l9_issue_remediation/test_cycle1_findings.py "$D/tests/skills/l9_issue_remediation/"
(cd "$D" && "$OLDPWD/.venv/bin/pytest" -q tests/skills/l9_issue_remediation/test_cycle1_findings.py -k finding_01)
```

On `main`: 58 failed, 6 passed, with failures for every finding. The six that pass are guards for
what must stay as it is: five look-alike markers that are not markers, and `--dry-run` reaching
nothing. On this branch: 64 passed.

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
| 12 | The gate exits 2 on `issues.json` (`automatable_issues_remain`) and on the plan (`PARTIAL_INVENTORY`). |
| 13 | No disposition per issue and no post-merge step. An issue closed by the merge returns before the evidence comment. |
| 14 | No way to record a failed attempt. |
| 15 | No way to record friction. |

## Changes

| # | Change | Where |
|---|---|---|
| 1 | Labels and phrases are hints: only a bound verification drains an issue. A verified defect in a workflow or action file becomes a `workflow_defect` item in `pr-handoff.json`. `accept_issue_handoff.py` answers it with a work order or a named refusal, and the run stays incomplete until the item is ACCEPTED at the tip it was verified at. Settings, rulesets and secrets stay BLOCKED. | `converge_action.py`, `ownership.py`, `dispositions.py`, `accept_issue_handoff.py` |
| 2 | Each counted finding is a row with the id `{tracker}/{alert}`, verified and routed like an issue, `UNVERIFIED` until then. Advisory sections are skipped. | `ownership.py`, `dispositions.py` |
| 3 | A blocked issue needs `blocker: {name, owner, unblock_action}`. The receipt lists it and the run goes on. A missing part gives `blocker_unnamed`. | `dispositions.py`, `human-blocker-mcq.md` |
| 4 | The marker must be a whole line outside a code fence. The issue ends as `AWAITING_PUBLISHER_CLOSE`, the close helper refuses it, and its pull request says `Refs`. | `ownership.py`, `close_resolved_issue.py`, `pr_landing.py` |
| 5 | `schemas/verification.schema.json`, `--template verification`, and `INVALID_VERIFICATION`. | `pack_io.py`, `converge_run.py` |
| 6 | One run directory per session under `~/.l9/issue-remediation/runs/`, or `L9_ISSUE_RUN_DIR`. Paths in a governance clone and run directories in a work tree are refused. | `pack_io.py` |
| 7 | Links of trackers and bot-managed issues are not followed. An unreadable link marks its issue `UNREADABLE`, with GitHub's answer. | `issue_ingest.py` |
| 8 | `pr_landing.py` reads the pull requests and the issue over REST. `--open-prs-json` still takes offline input, inline or as a file. | `pr_landing.py` |
| 9 | Schemas and templates for the actions file and the corrective rows. `--pr` reads a row live, so no file is needed. | `converge_run.py`, `open_issues_gate.py` |
| 10 | Every GitHub call is `gh api`. | `pack_io.py`, both helpers |
| 11 | `pr_landing.py` prints the publish command for the role in `session_role.py`. An unreadable role record counts as a child. | `pr_landing.py`, `SKILL.md` |
| 12 | The plan carries the inventory's completeness fields, and the gate reads either file. An unverified issue is owed unless a pull request covers it. | `converge_run.py`, `open_issues_gate.py` |
| 13 | `FIX_PUBLISHED` is separate from `FIXED`. `post_merge.py` confirms the merged files are unchanged at the tip, then closes each issue with evidence or says why not. The gate writes the handoff, and the receipt names the audit state. | `post_merge.py`, `open_issues_gate.py`, `accept_issue_handoff.py` |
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

## Checks beyond the tests

- **Mutation.** Twenty-two rules of this change were broken one at a time. Nineteen broke a test at
  once. The other three (a hint draining an issue, an ordinary issue's handoff, a merge outside the
  default branch) got a test each, and those mutants now fail too.
- **Live, read-only.** On l9-ci-debt-resolver at `cacccb64`, `post_merge.py` confirmed #129's fix from
  #134 (`WOULD_CLOSE` without `--apply`). #110's counted finding went from `HANDOFF_OWED` to an
  ACCEPTED receipt with a work order, and then to `HANDED_OFF`. Nothing was written to GitHub.

## Tests that changed

Four existing tests pinned what these findings replace. Each keeps its assertions:

- the comment test and the merged-pull-request test now fake `gh api` instead of a bearer request
  and a GraphQL answer;
- the "still open after close" test runs the check instead of searching for its text;
- the qualification golden file is unchanged. The test compares every key it has and names the two
  the plan adds.

`test_linked_fetch_error_is_partial` is renamed, because finding 7 changes that outcome.
