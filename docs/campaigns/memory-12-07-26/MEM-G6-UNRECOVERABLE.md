# MEM-G6 original commits — UNRECOVERABLE

Campaign MEM-FR01 (memory-12-07-26). Recorded per master CTO ANSWER M-MEM-015
(2026-12-09): "Record 0f3cfd75 and c96f4156 as unrecoverable." Observed facts
only.

## What was lost

| Object | What it was |
|---|---|
| commit `0f3cfd75` | the original MEM-G6 auditor commit |
| blob `c96f4156` | `tests/ops/memory/test_hook_envelope.py` as set by `0f3cfd75` |
| branch `agent/p3-mem-cg-a/MEM-G6` | the original MEM-G6 builder branch |
| commits `3b61a45`, `3a2c6efd` | the builder commits on that branch |

## Evidence

- None of these objects was ever pushed. They were lost with their container.
- On 2026-12-09 GitHub REST returned 422 for commits `0f3cfd75` and `3a2c6efd`
  in both `Quantum-L9/Cursor-Governance` and `Quantum-L9/l9-graphiti-memory`.
- No remote ref carries them.
- The prior Memory CTO, auditor and builder sessions (`session_01X2K…`) were
  not readable from this account.

## Status

**UNRECOVERABLE.**

MEM-G6 is finished by its reconstruction:
[Cursor-Governance#1791](https://github.com/Quantum-L9/Cursor-Governance/pull/1791)
(spec RECONSTRUCTED, decision MEM-FR01-D2: A). The 6 locked tests were
re-authored by the Memory auditor and applied via `git am` as
`2b8da1f203db200b704ade0e4a6a6482f57b9a78` and
`f094ccd10a3e4c9d9cad358d0f457526fbed7fae` (`351695c7` and `7d237c38` were the
auditor's local commit ids before `git am` re-created them); the resulting `tests/ops/memory/test_hook_envelope.py` is blob
`4e0bb5117d1d60bcb8f60d9fe41ec61e2d0b8143`.
