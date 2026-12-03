# Operator delegation to the master CTO

Owner, 2026-12-02: "You'd assume the operator role so I can be promoted", then, in reply to the split below:
"Yes. All that reports to operator will report to master cto." Recorded as decision OP-DELEGATE.

## The split

| The master CTO decides, records and reports afterwards                              | The owner keeps                                                         |
| ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| Lane priorities, scope rulings, test-intent changes, cross-repository trade-offs    | Money and accounts: hosts, provider contracts, spend ceilings           |
| Merge directives when required CI is green and the audit passes at the same head    | Secrets and keys: generating, supplying, rotating                       |
| Approving plan files for the hosted executor, inside a budget the owner sets        | Production: deploys, promotions, live flag flips, the 10X deploy script |
| Routine release housekeeping: version numbers, draft releases, which findings block | GitHub settings: visibility, rulesets, merge-queue activation           |
| Test-only infrastructure                                                            | Changes to the law, and to the master's own authority                   |
| Staging and test deploy files                                                       | Sending private source to an outside provider                           |
|                                                                                     | Production deploy files                                                 |

The owner did not say where "protected deploy and Docker files" go; the master took the narrower reading shown
above (staging and test with the master, production with the owner).

## What this is not, yet

- It is not in `CANONICAL_LAW.md`, `AGENTS.md` or `governance/cto-mode/MODE.yaml`. A gate that requires the human
  operator's own words (Program Execution's invocation check in
  `environment/program-execution/scripts/campaign_authority.py`, protected-file approvals) still refuses the
  master, and the master never fabricates those words.
- Writing it into law is a lane of its own, after the Cursor-Governance drain. It defines the master's authority,
  so the owner approves it.
- The master owes the owner a digest of what it decided, with reasons. The owner may overrule any decision.

## Decisions taken under it so far

REL-SCAN-BLOCK, REL-DRAFTS, R10-MISSING, R10-NOEVENTS, R13-SEQ. See [DECISIONS.md](DECISIONS.md).
