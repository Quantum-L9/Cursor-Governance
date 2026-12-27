# ORG-ISSUE-CONVERGENCE-01 improvement ledger

One row per cycle, measured from scripts, transcripts and receipts. A value nobody
measured is `NOT RUN` or `UNKNOWN`, never an estimate.

## Cycle 0: baseline repair (2026-12-24)

No repository agent has run yet: the launch gate needs `l9-state` through Gate, which was
down. The published skill scripts were run directly on live issues, and the defects that
reproduced were repaired.

| Field | Value |
|---|---|
| Skill revision | 1.7.0 (observed) to 1.8.0 (this change) |
| Inventory | 245 open issues in 34 repositories; 4 of them in an archived repository |
| Issues readable by the ingest script | 221 in 23 repositories; the other 11 are not attached to the session |
| Issues resolved | 0 |
| Root causes eliminated | 2 (OIC-1, OIC-2) |
| LLM calls eliminated in real runs | NOT RUN |
| Human interventions | UNKNOWN until a cycle runs |

### Effect on the same 221 issues, with no verification supplied

| Measure | 1.7.0 | 1.8.0 |
|---|---|---|
| Trackers that needed a verification record before the run could complete | 45 | 0 |
| Trackers the plan would comment on | 51 | 0 |
| Trackers among the first 15 ranked clusters | 11 | 0 |
| Issues still to verify | 198 | 153 |

The 51 trackers are 29 CTO lane registries and 22 nightly findings trackers.

### Repaired

- **OIC-1.** The scripts recognised a tracker only after a verification record was bound
  to it, although its label, title or marker already decides it. An unverified tracker
  ended the run `INCOMPLETE_CONVERGE`, was planned for a comment, could rank above real
  defects because of credential wording in its comments, and blocked the handoff to
  `l9-pr-remediation`. Trackers are now marked at ingest.
- **OIC-2.** `fleet_discover.py` used only `orgs/{org}/repos`, which a cloud session is
  refused with HTTP 403. It now falls back to issue search and stays fail-closed when the
  search is partial, malformed or over GitHub's 1,000-result cap.

### Found by auditing the first version of this change

CI and 153 skill tests passed on that version (`15b0c5d3`). Probing it by hand found two
defects, both repaired before merge:

- An ordinary defect titled `Nightly findings ...`, or quoting the tracker's marker, was
  treated as a tracker, so the run reported `COMPLETE` without anyone verifying it. The
  scripts now match the exact title, or a body that begins with the marker.
- The search fallback accepted a response without a total, and repositories it could not
  read or that belong to another owner, as a complete fleet. It now refuses them.

### Observed, not repaired here

- **OIC-3.** `validate_skill_pack.py` reports an unfinished marker for Python variables
  named `todo`, so `l9-pr-audit` fails a check it should pass.
- **OIC-4.** `l9-issue-remediation` never edits `.github/workflows/**`;
  `l9-pr-remediation` may (CANONICAL_LAW 6.2.24). A workflow defect reported as an issue
  has no remediation route.
- **OIC-5.** The skill stops and waits for a letter on a human blocker, which an
  unattended run cannot answer.

Regression tests: `tests/skills/l9_issue_remediation/test_standing_and_discovery.py`.

## Between cycles: validator repair (2026-12-24)

Cycle 1 has not run. The launch gate needs `l9-state`, and State answered every read with
`invalid ed25519 transport signature`: Gate's replies do not verify against the stored
`L9_GATE_PROD_VERIFYING_KEY`. This change needs neither State nor an agent.

| Field | Value |
|---|---|
| Skill revision | `l9-issue-remediation` 1.8.0 (unchanged); `l9-skill-compiler` 3.9.0 to 3.9.1 |
| Issues resolved | 0 |
| Root causes eliminated | 1 (OIC-3) |
| LLM calls eliminated in real runs | NOT RUN |
| Human interventions | UNKNOWN until a cycle runs |

### Repaired

- **OIC-3.** `validate_skill_pack.py` matched its unfinished-marker pattern without regard
  to case at the start of any line, so `todo = [n]` in a script failed the pack. On `main`
  at `0370038` the `l9-pr-audit` pack failed on `scripts/assemble_audit.py`,
  `scripts/reproduce_findings.py` and `scripts/run_audit.py`. A marker word that the
  surrounding tokens use as a name is now code; a marker that stands alone, labels a line
  with no assignment, lies inside a string, or sits in a file that does not parse as Python
  is still reported.

### Found by auditing the first version of this change

CI was green on that version (`748ff614`). `l9-pr-audit` failed it with four findings, all
repaired before merge:

- A row was exempt whenever its first token was a name, so the marker word exempted its own
  row: `TODO: implement` and a bare `TODO` in a function were no longer reported.
- A marker on the last row of a multi-line string was missed when a keyword followed the
  closing quotes.
- An identifier after `-` or `*` on a continuation row was still reported.
- The version bump rewrote the 3.9.0 history line in `MANIFEST.md` as 3.9.1.

A second audit, of the repaired head (`f973fd85`), found three more, also repaired:

- Text that tokenizes but is not Python (`TODO(owner): implement the handler`, `TBD.`) was
  judged by its tokens and missed. A file that does not parse is now reported as before.
- A parameter or dict key on its own row inside brackets (`placeholder: str,`) was still
  reported.
- `main` had moved, and both generated skill registries conflicted with it, so GitHub ran
  no required check on that head.

### Observed, not repaired here

- **OIC-6.** With OIC-3 repaired, the `l9-pr-audit` pack still fails its validation:
  `SKILL.md exceeds 500 lines` (526 lines at `0370038`).
- **OIC-7.** The same validator reports an unfinished marker in
  `skills/l9-e2e-blocker-resolution/references/validation-checklist.md`. Line 31 is the
  sentence "TODO entry missing or does not link the brief", about the root `TODO.md`
  file, so this is a second false positive, in Markdown.

Regression tests: `tests/ops/scripts/test_skill_compiler_unfinished_markers.py`.

## Cycle 1: l9-ci-debt-resolver (2026-12-24)

The first repository run, by lane OIC-C1. The values were measured by the coordinator at the end of
the run, before the pull request merged, and are copied from the repair brief.

| Field | Value |
|---|---|
| Skill revision | 1.8.0 |
| Repository | l9-ci-debt-resolver |
| Issues | 3 |
| Dispositions | #129 fix published on PR #134; #110 and #84 standing trackers |
| Issues closed | 0 |
| Wrong dispositions | 0 |
| CTO interventions | 0 |
| Human interventions | 0 |
| Wall time | 15 min 51 s |
| Tool calls | 58 (Bash 42) |
| Skill script runs | 14 |
| Script sources read to learn input shapes | 7 |
| Decisions the skill could have computed | 7 |
| Hook denials | 2 |
| Cost | 4.50 USD |

After the measurement, #134 merged as `cacccb64` and #129 closed.

### Repaired

Fifteen findings, including OIC-4 (item 1) and OIC-5 (item 3), in `l9-issue-remediation` 1.9.0
(ledger item L-2). Evidence: [`cycle-1-debrief.md`](cycle-1-debrief.md). Reproductions and changes:
[`docs/specs/OIC-R1-skill-repair.md`](../../../specs/OIC-R1-skill-repair.md).

Regression tests: `tests/skills/l9_issue_remediation/test_cycle1_findings.py`.
