# Cursor-Governance re-audit, round 2 (2026-12-01 ET)

Supplied by the operator to the master CTO on 2026-12-02 as an outside re-audit of the 35 pull requests
open at `main` `0ece061e`. Filed here unchanged so the Cursor-Governance CTO and its auditor can read it;
it is evidence, not authority, and it authorizes no merge and no activation.

| File | What it holds |
| --- | --- |
| [FINDINGS.md](FINDINGS.md) | Status and findings R01 to R13 on the six repaired heads, #1346's CI failures, unchanged scope |
| [TEST_HANDOFF.md](TEST_HANDOFF.md) | Proposed native tests F01 to F06 and the acceptance map for the remaining PRs |
| [PRIOR_OPEN_OBLIGATIONS.md](PRIOR_OPEN_OBLIGATIONS.md) | Per-PR obligations carried from round 1 |
| [PR_INVENTORY.tsv](PR_INVENTORY.tsv) | PR, head, base, file count, disposition at the audit |
| [replay_current.py](replay_current.py), [replay-results.txt](replay-results.txt) | Offline source replay (transcribed excerpts and in-process fakes) and its output: 13 of 13 desired-behaviour checks fail, 6 of 6 controls pass |

The only change made on filing: Ruff formatting, because CI's lint job formats every Python file and
every Python code block in Markdown (the round 1 pack failed on exactly that). `replay_current.py` was
line-wrapped with one auto-fix, and the Python examples inside `TEST_HANDOFF.md` and
`PRIOR_OPEN_OBLIGATIONS.md` were re-wrapped and re-quoted. No statement, check or output changed. Round 1 is in `../Cursor-Governance-partial-audit-red-tests-2026-12-01/` on pull request #1346.
