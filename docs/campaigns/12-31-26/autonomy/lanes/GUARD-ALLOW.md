Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: GUARD-ALLOW
Brief-Kind: builder
Brief-SHA256: 31b93ae702e9869f56c0d71c622fa4d0bf172349863c02b78ecba2458dd1cf69
Repository: Quantum-L9/Cursor-Governance

# GUARD-ALLOW: the boundary guard knows the environment names in test_capability_counts_state.py

## CONTEXT
`tests/ops/autonomy/test_root_pe_boundary.py` keeps root governance free of dependencies on Program Execution. `tests/ops/autonomy/test_capability_counts_state.py` names two environment variables of its workers, because the writer under test skips such a worker. Those lines are test data, not a dependency.

## WRITE PATHS
- `tests/ops/autonomy/root_pe_boundary_allowlist.json`
- `docs/campaigns/12-31-26/autonomy/lanes/GUARD-ALLOW.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/GUARD-ALLOW.md`.

1. The allowlist names exactly these references (`L9_PE_WORKER` twice, `L9_PROGRAM_TASK_ID` once), each with its class and its reason.
2. The guard itself does not change.

Acceptance criteria:
- `test_root_pe_boundary.py` passes on current main.
- A further reference in the same test file still fails the guard.

## Result

- One allowlist entry for `test_capability_counts_state.py` names both variables with their exact counts, class `historical-or-test`. The guard is unchanged.
- In a copy of the test file, one more use of either variable, or a use of another such variable, fails the guard.
