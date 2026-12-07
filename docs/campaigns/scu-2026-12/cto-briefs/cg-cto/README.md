# CG CTO briefs — Quantum-L9/Cursor-Governance

CTO session `session_01FYrDGW2Q8cMDHfRpVvLxCH`, reporting to master `session_01FYrDGY19Xaq4HRy7MFRg3g`.
Campaigns: scu-2026-12 (CG lanes) and CG-ARC-01. Archived record of what each lane was asked to do; not operating law, grants no authority.

The full lane brief texts were issued inline to each worker session and are preserved in those sessions' transcripts and in the CTO session transcript. This index records each lane, its scope and its PR. Publishing the brief bodies through a PR comment was refused by the session's permission classifier, so they are not reproduced here.

| Lane | Worker | Scope (one line) | PR |
|---|---|---|---|
| CTO-PROTO / PR-P | P4-census | CTO protocol: 3rd CTO protocol brief, EST times, operator reporting contract, coordinator tooling | #1559, #1568 |
| PR-G | V0 | gates and merge/CI tools: CTO write scope, overlap/descendants, pr_board, stack_safe_merge, ci_triage | #1560 |
| AUDIT-LIVENESS | A1 | auditor never idle while a head lacks a verdict | #1572 |
| DEBT-1 | V0 | generated-allowlist validator prefix check | #1570 |
| ARC-G | ARC-G | grammar identity: release snapshot is not the release schema | #1561 |
| ARC-L | ARC-L | org-law layering, `.github` rung 0 | #1562 |
| ARC-C | ARC-L | org-law conflict rulings | #1564 |
| AUTH-ORDER-HOOK | ARC-L | every authority-chain emitter ranks `.github` above CANONICAL_LAW | #1577 |
| COMPOSE-INTENT | ARC-G | a newer pr-intent replaces intent-written PR body text | #1574 |
| COMPOSE-INTENT-2 | ARC-G | migrate pre-#1574 intent-written Problem via `supersedes_problem` | #1583 |
| D02-E (R2+R2a) | ARC-G | merge-authorization evidence: refuse app-mediated comments, write-or-higher, law reconciliation | #1578 |
| D02-S (R1) | P4-census | scoped merge-authority mode + L9-ORG-007 class map (not activated) | #1579 |
| D02-P (R4) | V0 | merge-gate parity: Cursor hooks, MCP matcher, malformed-event deny, auto-merge gate, home unification | #1580 |
| TRAILER-PARSE | ARC-L | count the auditor trailer only in the real trailer block | #1587 |
| CTO-PATHS-GRANT (+TRANSPORT) | P4-census | lane-CTO path grants only from a committed `cto-grants.json` at origin/main | #1588 |
| auditor | auditor | independent audit verdicts at exact heads; failing-test patches | (all of the above, plus PEC #1556, #1569, #1573, #1575, #1576, #1503, #1558, #1590) |

Lessons recorded for the CTO protocol:
- An enqueue to the merge queue is a merge decision: #1577 and #1578 (L9-ORG-007 class) merged from the queue without operator authorization.
- Patch transport between cloud containers needs a sanctioned channel. Retyping through the CTO is slow and error-prone. A builder that cannot push, paired with an auditor that cannot read the head, deadlocks.
- An auditor must be registered with `register-auditor`. Registered as a child, it cannot author test edits.
- A lane-local grant store is unauthenticated. Grants must travel by a reviewed, merged record.
