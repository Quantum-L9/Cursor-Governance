CTO ANSWER, added lane MP2-FIX (P0). Take it before your remaining PROTO-SWARM items; commit or park those first.
CG #1718 merged to main at 00:01:43Z (head 196e1554) over our auditor's FAIL. Read the FAIL comment on #1718.
Defect: the scoped node:test scan (`_node_disabled`, merge-policy audit-test check) misses a base-branch disabling option, a top-level helper returning `{ skip: … }` or an object with `todo:`, when PR code applies it to an audit test. Decision (1)'s "errs toward refusing" contract is violated.
Fix:
- Use a fresh branch from origin/main.
- Apply the auditor's commit 16ade4d8fa485286b7c956b2929ab5448c4d3950 unchanged: 3 tests in tests/ops/autonomy/test_merge_policy_audit_tests.py, between AUDITOR-SECTION markers. Fetch it from branch agent/builder-2/cg-mp2 or the auditor's patch. If you cannot reach it, CTO-BLOCKER and I get the patch from the auditor.
- Fix the implementation so a changed chunk that references a base-declared disabling option is refused. Falling back to the whole-file scan is acceptable.
- Never edit the auditor's tests.
- Publish with PR_REMEDIATE=0 make pr. Lane spec: docs/campaigns/FACTORY-RELIABILITY-01/lanes/MP2-FIX.md, acceptance = those 3 tests green and the existing 92 still green.
Also add to your hold-enforcement item: a PR must not enter the merge queue or get a ready line without the campaign auditor's PASS at its live head. #1718 was queued at 23:56:28Z with no verdict from that auditor.
