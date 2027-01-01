Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: LEDGER-CLOSE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 044e8071eb0a6297703e96438528e7487c441a9704174e18716eb07980564049

# LEDGER-CLOSE: the campaign ledgers state what is true on current main

## CONTEXT
Two ledgers and one exit report record how root governance and Program Execution depend on each other. Several rows name follow-up work that later pull requests finished. This lane compares each row with current main and records the finished state with its pull request.

## WRITE PATHS
- `docs/campaigns/12-31-26/autonomy/DISPOSITION-LEDGER.tsv`
- `docs/campaigns/12-31-26/autonomy/RUNTIME-LEDGER.tsv`
- `docs/campaigns/12-31-26/autonomy/PHASE-1-EXIT.md`
- `docs/campaigns/12-31-26/autonomy/lanes/LEDGER-CLOSE.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/LEDGER-CLOSE.md`.

1. Every row of both ledgers is compared with current main. A row whose work is finished names the pull request, the merge commit and the revert point.
2. A row keeps its disposition unless main shows another one. Rows that wait for a decision or for a file outside this campaign keep their state and name the owner.
3. The latest wide run is recorded with its commit, its counts and what it did not cover: main `18124669`, without Program Execution 18,807 passed, 186 skipped, 1 failed; with it 19,284 passed, 11 skipped, and the same 1 failed. #2560 (merge `b4e0e620`) repairs that test.
4. Columns, ids and row order stay as they are. No code and no test changes.

Acceptance criteria:
- The number of references of each class in `tests/ops/autonomy/root_pe_boundary_allowlist.json` equals the numbers in the ledgers and in the exit report.
- Every pull request, merge commit and revert point that a changed row names is found on GitHub and in the history of main.
- Each changed row has the same number of columns as the header.

## Result

`Brief-SHA256` covers the text above this section. Compared with main `b4e0e6204afb`.

- All 12 rows of the disposition ledger and all 77 rows of the runtime ledger were compared with main. 21 rows changed their text, none its disposition: CUT-03, CUT-04, CUT-05, CUT-07, CUT-08, CUT-10, DOC-CLASS, GUARD; R03, R11, R14, R15, R17, R20, R21, O04, O07, P10, P33, P34, P35.
- The three follow-ups of #2506 are finished with #2522, the three tests of an earlier wide run with #2513, and the one test of the latest wide run with #2560. Rows and exit report name each with its merge commit and revert point.
- The latest wide run stands in the exit report with its commit, its counts and what it did not cover.
- The allowlist holds 14 `required`, 430 `optional-registered`, 744 `historical-or-test`, 4 `stale` and 4 `invalid` references, as GUARD and the exit report say.
- CUT-01 (one part), CUT-04, P07, P20 and P36 stay BLOCKED and O04 stays REBIND; each row names its owner.
