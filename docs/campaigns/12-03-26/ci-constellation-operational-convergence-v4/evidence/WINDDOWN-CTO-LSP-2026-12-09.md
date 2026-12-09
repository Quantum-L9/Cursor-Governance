# WINDDOWN — CTO-LSP — 2026-12-09

CTO: session_013kCcgLFD3sSi5gTaHbgoqb. Master: session_013kCcgPMGXCB33EN7knn6gb. Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. Repository: Quantum-L9/l9-ci-debt-lsp (Cursor-Governance for evidence only). Observed state at 2026-12-09 ~03:42Z.

## Merged
- l9-ci-debt-lsp#102 (LSP-SYNC-KIND): head `0a26722405ec0894f53e245677fc878489e5489f`, merged as squash `8c3f5d4c3f08fc4d79532dd74a0db1abbd0a264c`. The server now honours the text-document sync kind it advertises (Incremental). Audit PASS at that head.
- l9-ci-debt-lsp#100 (LSP-MYPY-BLOCK, adopted under FW-D18): head `ecde4edb637629750f75815a632efd301d4d62df`, merged as squash `4f3f346e5a99880ba2cce19cdc2db29e7a658976`. `@mypy` is unmasked, mypy is pinned to 2.3.0 (Core lock 39b03bac), stubs are pinned, and install-types was dropped. Audit PASS at that head.
- LSP main at wind-down: `4f3f346e5a99880ba2cce19cdc2db29e7a658976`.

## Acceptance evidence
- E2E-EDITOR-SDK B05/B07: evidence PASS (D23).
  - Two independent post-fix runs on main 8c3f5d4c with SDK 3595cfa7: run 3 session_013kCcgLjnGUeJCnftJ1TVR1, run 4 session_013kCcgP6AvG1urwc9xDiUgW.
  - They cover ranged edits, bursts of ranged edits, full-text replacement, the known-good clear, and SDK-missing fail-closed.
  - The pre-fix runs 1 and 2 (main a8cd17b2) found the incremental-sync defect that #102 fixed.

## Open
- l9-ci-debt-lsp#103 (LSP-MYPY-BLOCK witness, stacked child of #100, retargeted to main): head `89656a0d6ec465201aa93d62f70bec014aa29c5e`, mergeable_state `behind`.
  - AUDIT FAIL at that head:
    - F1: a root mypy.ini `ignore_errors` mask is not caught.
    - F2: a Makefile `.IGNORE: repo-check` mask is not caught.
    - F3: the required check `Analyze (central Core)` did not run while the base was #100's branch.
  - The remediation (rem-103-0312, rem-103-0313) was relayed, but no new head was pushed before the freeze. UNFINISHED.
  - Next owner: an LSP builder. The work is: merge main 4f3f346e into #103, append the auditor's tests byte-identically (from issuecomment-7538631840), fix the witness, then re-audit.
- l9-ci-debt-lsp#105 (LSP-SEMGREP-DEP): head `221021dfbb89e7f38d755bba56007bdf5e5dda9e`, mergeable_state `clean`. It makes a missing Semgrep fail closed. Audit was requested at 03:38Z, and no verdict was observed at the time of writing: UNKNOWN. It is not READY-TO-MERGE.
- Cursor-Governance#1781 (E2E-RECEIPTS-PUBLISH): head `f229169b29565db8e9b4c8cdfeb26ebaaf201374`. It adds the RUN3 receipt (sha256 1b56e993…911c) and the RUN4 receipt (sha256 ce21fe77…9e68). Audit was requested at 03:38Z, and no verdict was observed: UNKNOWN. The merge belongs to the Cursor-Governance lane owner (FW-D22).

## Not owned (read-only, FW-D10)
- l9-ci-debt-lsp#101 (semgrep_reference consumer): head `d8cfb69291b94a0de1e934095b213d9402a5ce67`, 3 behind main. CI is 25 success / 3 skipped / 0 failed.
  - The last verdict is AUDIT FAIL at 75a4c43b. d8cfb692 has not been re-audited.
  - Its shape matches INT-EMIT at Intelligence 37ecd1cc field by field. Gap: it ignores the reference document's state, blocking, limitations and ruleset_digest.
  - Owner UNKNOWN. A takeover is an operator decision that the master raises.

## Residuals
- The D14 placeholder pack emits `l9.analysis.incomplete` on every publication.
- The Python 3.11 path, where the SDK is skipped by its marker, is NOT_RUN.
- publishDiagnostics has no top-level `version` field.
- The campaign ledger's `pool set --pr` replaces an agent's PR list instead of appending to it, and it cannot mark a lane stood-down when that lane has no published spec.

## Pool at wind-down
- session_013kCcgM71UW6sfJXrkLn4D2: builder for LSP-MYPY-BLOCK (#100 merged, #103 open FAIL).
- session_013kCcgKZ4KYMRUVb2UZZNVy: builder for LSP-SEMGREP-DEP (#105).
- session_013kCcgPdwdLrHnMjzfp9kyn: docs builder for E2E-RECEIPTS-PUBLISH (CG#1781).
- session_013kCcgKGMzJ5u2sFZD6u1ch: auditor.
- Archived: session_013kCcgKnQFGUTuySKnN5cNo (LSP-SYNC-KIND), plus E2E runs 1 to 4.
