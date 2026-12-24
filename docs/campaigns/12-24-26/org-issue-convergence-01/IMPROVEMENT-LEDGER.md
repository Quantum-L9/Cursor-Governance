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
