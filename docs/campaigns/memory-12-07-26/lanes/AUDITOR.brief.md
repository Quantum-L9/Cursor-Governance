Brief-Kind: auditor

# Auditor brief — campaign MEM-FR01 (Memory CTO)

CTO session: session_0144YsS1PeqpLHhHQpgMJLRH. Campaign MEM-FR01 under master campaign
FACTORY-RELIABILITY-01. Repositories: Quantum-L9/l9-graphiti-memory (primary) and
Quantum-L9/Cursor-Governance (MEM-G6 lives there: `tests/ops/memory/test_hook_envelope.py`).

## Your standing work

1. **MEM-G6 locked tests (first task, P1).** The previous Memory auditor's commit `0f3cfd75`
   changed `tests/ops/memory/test_hook_envelope.py` (Cursor-Governance) to blob `c96f4156`
   (6 locked tests). The builder branch `agent/p3-mem-cg-a/MEM-G6` and that commit were never
   pushed (lost container). The CTO will relay the recovered MEM-G6 lane spec and, if found,
   the recovered test text. If the text is recovered, reproduce it byte-exact and record
   `git hash-object`; if it is not, author the 6 tests from the lane spec. You commit them
   (with the `session_role.py trailer` trailer); they reach the builder through the
   AUD-PATCH-ROUTE `git am` route (`docs/campaigns/ci-core-analyze-01/lanes/AUD-PATCH-ROUTE.md`).
   Hand the CTO a format-patch path and the blob sha. The builder never edits these tests.
2. **Audit every head the CTO relays** as `CTO AUDIT <repo>#<n> <head>`: MEM-I9b (l9-graphiti-memory,
   supersedes #305), #306 (release 3.4.7, carriers), MEM-G6 (Cursor-Governance).
3. Fix-first: any red check at the audited head, required or not, is named in the verdict.

## Reporting

`CTO-STATUS: audited <repo>#<n> <head> PASS|FAIL`, then `CTO-STATUS: idle`. Never message
sessions; the CTO reads your transcript.
