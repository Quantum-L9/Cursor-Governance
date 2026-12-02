# Cursor-Governance adversarial PR audit: partial evidence handoff

**Date:** 2026-12-01 evening ET. **Status:** NOT_CONVERGED / readiness not certified. **Read-only audit.**

Main at inventory freeze: `0ece061e19e9f28f92a19d687e11adb527c5f62f`. PR #1337 was confirmed merged at this commit and is not in the 34-open-PR set. The audit covers 31 engineering/documentation PRs and three Dependabot PRs in inventory. It prioritizes six source-level defect groups for reproduction, with additional tests/closure criteria for the rest. This is NOT a canonical l9-pr-audit bundle or an EvidenceAssessment, and conveys no merge, deployment, mutation, or publication permission. The current repository skill requires a checkout, current admitted global authority binding, deterministic change-ledger census, independent verification lane, and merged-tree proof; container network/DNS prevented checkout. GitHub connector retrieved metadata and patch inventories. No full native test suite, merge-base census, complete CI/required-check census, complete review census, or merged-tree validation was run. The 10 red replay witnesses are transcribed source predicates with collaborators stubbed; they are NOT native full-module test receipts. The final head recheck and all merge bases could not be completed; re-resolve exact heads before execution.

## Start here

1. Read `FINDINGS.md` and `PR_INVENTORY.tsv`.
2. Read `TEST_CONTRACT.md`. Reproduce the red assertions in the existing native test files, at the exact audited heads. The auditor owns these test changes, and the builder must not alter them. Distinguish pre-existing from PR-introduced defects against the merge base; do not claim a regression from a source witness alone.
3. `replay_excerpts.py` and `replay-results.txt` provide offline mechanism witnesses only. They are not production tests or proposed production code.
4. Use the actual repository version of `skills/l9-pr-audit/SKILL.md` and its referenced prepare/finalize workflow to finish deterministic and independent verification before issuing PASS or readiness. Do not edit the audit standard to accommodate defects.

## Authority sources

- Repository local law: https://github.com/Quantum-L9/Cursor-Governance/blob/0ece061e19e9f28f92a19d687e11adb527c5f62f/CANONICAL_LAW.md (exact-head merge authority, lines 1343-1373, 1438-1527; Memory transport, lines 1807-1838).
- CTO mode: https://github.com/Quantum-L9/Cursor-Governance/blob/0ece061e19e9f28f92a19d687e11adb527c5f62f/governance/cto-mode/MODE.yaml (current-head CI/audit, combined proof; lines 204-239, 345, 465-469).
- Current skill: https://github.com/Quantum-L9/Cursor-Governance/blob/0ece061e19e9f28f92a19d687e11adb527c5f62f/skills/l9-pr-audit/SKILL.md (blob e15efd3f225f52cedec4d182eae0107d00bb5d06).
- Global canonical binding: UNKNOWN; not independently verified in the environment. Do not cite recalled L9 law as confirmed.
- Lane specifications and existing tests are objective evidence only, subordinate to local law. Original task prompts not independently recovered.

## Restart order (recommendation, not authorization)

1. Converge MQ-a exact-head/readback result and canonical queue result protocol; preserve non-queue fixtures. MQ-b and E2 should use the same producer contract. Then prove MQ-c/e with the same configuration and actual runtime paths before activating a queue.
2. Close E3/v7 launch, test custody and archive semantics; E4 graph remains advisory.
3. Choose one Memory integration candidate. Verify all component heads, including stacked #1305/#1306, and reconcile #1294/#1326/#1331/#1340. No duplicate merge of trains and their components. Validate admitted global projection before G28.
4. Treat #1333 as a proposed validation-policy exception, not a proof. Provision the legitimate read credential or obtain explicit policy approval for the exception; never equate NOT RUN with PASS.
5. Freeze exact heads again, run native tests, independent verifier, complete required CI and review evidence, combined tree proof. Publish only through the authorized SSOT `make pr` path if separately authorized. Stop before merge.
