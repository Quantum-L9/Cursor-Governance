<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: issue_verify
tags: [issues, verify, recreate, phantom, diagnose-first]
owner: igor_beylin
status: active
version: 1.4.0
updated: 2026-12-24
/L9_META -->

# Issue verify (before any remediator trust)

Agents write bad issues. An OPEN GitHub row is not proof the defect exists.
**Recreate the live issue, then verify the defect.** Do this on every cluster
item before Lesson Recall or a patch. Diagnose-first is not optional.

## Recreate (live snapshot)

Do not reuse chat text, a prior ingest JSON, or the issue author's certainty.

```bash
gh issue view {n} --repo {owner}/{repo} --json number,title,state,body,closedAt,url
```

| Live state | Action |
|------------|--------|
| 404 / not found | skip — do not open a replacement issue |
| `state=CLOSED` | skip (already gone). Do not reopen to "fix" it |
| `state=OPEN` | continue to defect verify |

Re-run `issue_ingest.py` after this if the snapshot is older than this turn.

## Verify the defect

In the owning repo (current default branch, or the claimed path):

1. Search the code/tests for the claimed symbol, path, error, or missing contract.
2. Reproduce the failure if the issue names a command or test.
3. Classify with `classify_reproduction` semantics:

| Verdict | Meaning | Next |
|---------|---------|------|
| `exists` | Defect is present in source or a failing local gate | Remediate (fix-engine) |
| `already-fixed` | Code already has the fix; issue is stale | Close **in this turn** when a merged PR or default-branch commit names this issue, including `(#82)`, and `--current-code-confirmation` bound to the current default-branch tip shows the defect is gone |
| `not-reproducible` | Disproved defect: claimed failure does not happen and the missing conditions are present | Close **in this turn** with `--reason not-reproducible` and verified disproof that names the issue |
| `does-not-exist` | Disproved: the described file/API/behavior is absent and the path is accessible | Close **in this turn** with `--reason does-not-exist` and verified disproof that names the issue |
| `unresolved` | Failure cannot currently be reproduced | Keep OPEN. Record the missing condition |

Missing host context, inaccessible paths, and intermittent failures stay open.
A path that is merely absent is not enough when access failed or a required
condition was missing. Comment text is occurrence evidence, not closure proof.

Close via `scripts/close_resolved_issue.py` (`--status fixed` + evidence)
**before** writing the user-facing status and **before** starting the next
cluster, and only when the corrected evidence rules pass. Reporting
`already-fixed` while leaving the GitHub issue OPEN is a skill failure when
closure evidence is valid. Do not close because a fix is only on an open PR.
Already-fixed closure does not require `Fixes`, `Closes`, or `Resolves`.
It does require current-code confirmation whose `default_branch_sha` equals
the current default-branch tip, whose `issue` names this issue, whose
`inspected_paths` is nonempty, and whose `defect_gone` is true. A bare
confirmation flag is not confirmation. Confirmation must also include a
nonempty `observed` object of facts read from the inspected paths. If the
issue body or comments say the issue stays open until a named condition,
confirmation must include `done_criteria` with `condition`, `satisfied: true`,
and an evidence reference. A live already-fixed close reads each inspected
path at the current default-branch tip and refuses a missing path. The close
comment includes the pull request or commit, the tip SHA, the inspected
paths, and the observed facts. A linked issue outside the bound repository
may close only after its own verification in its owning repository.
Do not wait for PR merge, `/l9-pr-remediation`, or a later session when
evidence already qualifies.

Text of the issue's own repository names it as `#82` or `{repo}#82`; text of any
other repository only as `{owner}/{repo}#82` or its URL. When nothing merged names
it, add the printed `Fixes` line to this run's pull request and record the row with
`landed_pr` and `already_fixed: true`. It is `CLOSE_PUBLISHED` until
`post_merge.py --confirmation` closes it: that pull request's own files prove
nothing about an earlier fix, so the tip is read again after the merge.

Do not mass-close HUMAN/EXTERNAL: those still need
`superseded|duplicate|already-fixed|not-reproducible|does-not-exist` plus
issue-bound proof.

## Bound verification

Fill the file `converge_run.py --template verification` writes: one record per
issue to verify, and one per counted finding of a nightly tracker
(`{tracker id}/{alert id}`). Its shape is `schemas/verification.schema.json`; an
unknown or misspelled key is refused as `INVALID_VERIFICATION`. A record left at
`unverified` counts as no record.

A usable verification record names the issue, carries `tip_sha` or
`default_branch_sha` equal to the inspected default-branch tip, carries a
nonempty `observed` object of facts read from the inspected paths, and lists
`inspected_paths` that exist at that tip. Refuse a record that omits the tip,
omits observed facts, names a missing path, or names a path that does not
exist. `owning_source_class` alone does not prove CODEBASE. An unbound record
stays unverified and does not authorize patch, close, or architecture-hold
derivation. Classification reads `body_redacted` when present, then `body`,
then `body_excerpt`.

## Forbidden

- Remediate from the issue body alone
- Treat labels or an agent's title as ground truth
- Open a new issue to replace a 404
- Skip verify because ingest already listed the number
- Close `not-reproducible` or `does-not-exist` because reproduction failed or a path is absent under missing conditions
