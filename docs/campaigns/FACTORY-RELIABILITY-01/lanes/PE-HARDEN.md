# PE-HARDEN — W1 PEC Reliability (P0): verify fail-open

Campaign: FACTORY-RELIABILITY-01 · CTO session `session_0144YsRzwidan5yND3hXgRHp`

Brief-SHA256: 38350ffeab62 (prefix; full sha in the CTO's pool record)

## Task

Program Execution's verifier returns PASSED_LOCAL with outcome "changed" while
candidate_sha == base_sha (reproduced 3 times: runs
`pec-campaign_source-20261208T210548Z-f7d013`, `-20261208T211023Z-04bc82`,
`-20261208T211213Z-0a5932`; see CG #1710
`docs/campaigns/handoffs/2026-12-08/master-cto-handoff.md` "PE defects",
branch `master-cto/handoffs-1709`). The result is NOTHING_TO_PUBLISH or a PR of
the unchanged base. Fix it in the existing verify/publish code; add no new
layer.

Required behavior: verification binds to the committed candidate revision;
publication consumes exactly the verified revision; a no-change run stays
distinguishable from a changed one (never "changed" when candidate == base); a
dirty tree never passes. Write the failing-first tests reproducing the three
runs' shape before the fix.

Downstream: UV-PIN-RANGE and MEM-I9b-R-S resume through their owners only
after this merges; never rerun them on the defective verifier.

## Acceptance

- A test fails on origin/main and passes after the fix when verify is given
  candidate_sha == base_sha with outcome "changed".
- A test proves publication refuses a revision other than the verified one.
- A test proves a dirty working tree never yields PASSED_LOCAL.
- A no-change run reports a distinct no-change outcome, covered by a test.
- Existing PE verify/publish tests stay green and unweakened.

## Scope amendment (CTO ANSWER M-FR01-003)

Scope adds two verify/publish bindings:

- **W1-2:** the empty-diff guard against an empty or duplicate publish
  (witness memory#307).
- **W1-3:** a run that converged without acceptance (witness REL20-NOTES).

`base_ref` at `campaign_input.py:646` belongs to PE-COMPILER and is not
edited here.
