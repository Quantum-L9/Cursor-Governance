# MEM-AUTOPIN: make the memory pin fully automatic (P0)

Campaign: `cg-drain-12-16`. Repository: `Quantum-L9/Cursor-Governance`.
Founder order, 2026-12-17 3:50 PM EST: "Auto pin Cursor-Governance to l9-graphiti-memory".

## Brief (CTO ASSIGN)

1. Diagnose #2174's failures: reproduce them, then classify each under rule 95.
   - A Cursor-Governance defect is fixed in a PR targeting #2174's branch, or
     main if the fix is general.
   - A genuine upstream 3.4.10 defect is reported with evidence, and the proof
     is never weakened.
   - #2174 ends green.
2. Make the pin fully automatic by setting `policy.auto_merge: true` on the
   `memory` binding, keeping `requires_proof: true`. If the Core engine refuses
   auto-merge for the contract class, report the exact code line and propose the
   minimal Core change. Don't fake it.
3. Docs: update the "the pin follows the C1-deployed release automatically;
   never hand-pin" rule text only if behaviour changes. Add an ADR line recording
   the Founder's order.

No force-push. No hand edits to the pin values.

## Findings

### #2174 failures

Both red runs are at the engine's head `3ed56061`, and both are Cursor-Governance
fixture defects in the engine's bump.

- **Exact-head memory lifecycle proof** (run 49935214327): the proof failed with
  "expected artifact l9_graphite_memory-3.4.8-py3-none-any.whl was not built; got:
  l9_graphite_memory-3.4.10-py3-none-any.whl". The engine rewrote the version
  fields but left every derived `release_evidence` field at 3.4.8:
  - `artifact`, `sdist`, `sdist_sha256`
  - `memory_tag_object_sha`, `publish_run`, `build`

  That engine head predates `l9-ci-core` #668 (merged 2026-12-17 02:27Z), which
  derives these fields from the release; `.l9/bindings.yaml` declares them under
  `evidence`. Only the canonical-epoch file below still needs a companion edit.
- **Analyze (central Core)** (run 49935214234): `make test` failed three tests:
  - `test_canonical_epoch.py::test_epoch_matches_the_binding_manifest`, because
    `ops/config/memory-canonical-epoch.json` is not a binding field;
  - two `test_agent_assertion.py` tests, which hard-coded 3.4.8.

#2182 fixed all of these by hand and merged into the branch at `c4568e10`
(2026-12-17 19:35Z). But #2174 never re-synced: it still reports head
`3ed56061` with `commits=1`, and `c4568e10` has no check runs.

Merging main into `c4568e10` (`b0635b4b`) has no conflicts. On the targeted memory
tests it passes 320 and errors on 9 in this container. Those 9 lifecycle tests
bind the SSOT venv at `/root/.cursor-governance` (3.4.8) ahead of the checkout's
own `.venv` (3.4.10). Rerun with `L9_MEMORY_INTERPRETER` set to the checkout's
venv, all 23 lifecycle tests pass against the real 3.4.10 runtime.

None of this is a 3.4.10 defect.

### Auto-merge

The Core engine refuses auto-merge for this binding at `Quantum-L9/l9-ci-core`
`b4f6dc9`:

- `tools/l9_bindings/model.py:450-455` raises a parse failure for a contract
  binding with `auto_merge: true`.
- `tools/l9_bindings/converge.py:1183` refuses every contract binding.
- `tools/l9_bindings/model.py:58` holds `quantum-l9/cursor-governance` under
  MC-A545.

So this lane does not set `auto_merge: true`: doing so would make the manifest
invalid. The decision and the blocker are recorded in
`docs/decisions/ADR-0059-memory-pin-auto-merges-on-proof.md`.

Behaviour does not change, so the rule text stays as written.
