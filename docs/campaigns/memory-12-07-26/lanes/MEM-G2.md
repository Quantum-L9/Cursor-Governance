# CTO ASSIGN MEM-G2 to pool slot P4 (MEM-CG-B) — hydration sections carry their own record ids (no index zip)

Defect, verified by the CTO at Cursor-Governance main after #1622 merged (0e5c4bec1). Re-verify it.
- `ops/memory/hydration.py:482-487` builds `sections` as `(memory_class, content)` per receipt section and `record_ids` as the receipt's flat `record_ids`.
- `:555-570` reorders both on the assumption "record_ids is index-aligned with context_sections downstream (the packet zips the two)".
- `ops/graphiti/hydration/compile_session_packet.py:228-232` zips them (`strict=False`) into `fact_previews`.
- In the memory receipt contract a hydration section carries its own tuple of record ids (l9-graphiti-memory `src/l9_graphite_memory/contracts/receipts.py`, around lines 282-294, `ContextSection.record_ids`). A section can hold several records, so the flat list is not index-aligned: previews attach the wrong record id to a section's text, and silently truncate.
- Check whether `ops/memory/receipts.py` `HydrationSection` parses the per-section record ids. If it does not, parse them, with tolerant typing; an absent field means unknown.

Required change:
1. `HydrationSection` in `receipts.py` exposes the section's own record ids.
2. `hydration.py` carries per-section record ids together with each section: `(memory_class, content, record_ids)`, or an equivalent typed structure. The 24h agent-lane extra sections carry their single record id each. Remove the alignment assumption and its comment. `HydrationResult.record_ids` keeps its current meaning: the flat list, used for counts and legacy keys.
3. `compile_session_packet.py` builds `fact_previews` from each section's own record ids, never from a zip of two independent sequences. A section with no record ids yields a preview whose `uuid` is explicitly empty or absent, never a borrowed id.
4. Tests (offline, fake receipts) in `tests/ops/memory/test_hydration.py` and `tests/ops/memory/test_receipts.py`. `tests/ops/graphiti/test_compile_session_packet.py` does NOT exist, so put the packet tests in test_hydration.py. The tests cover:
   - a section with 3 records next to a section with 1 maps each preview to its own ids;
   - the agent-lane reserve reordering keeps ids attached to their sections;
   - an absent per-section ids field never borrows an id.
5. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-G2.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G2.md`
- `ops/memory/receipts.py`
- `ops/memory/hydration.py`
- `ops/graphiti/hydration/compile_session_packet.py`
- `tests/ops/memory/test_hydration.py`
- `tests/ops/memory/test_receipts.py`

## NON-GOALS
- No hook, envelope, prefetch-default, transport, relay or control_plane_client change. No new OutcomeStatus. No grant or namespace change. No C1 action. Never a secret value.
- Do not run the full test suite (the gate refuses it). Run the owning tests and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G2.md`
- No code path pairs record ids with sections by index: compile_session_packet.py contains no zip of record_ids with context_sections, proven by the tests listed above.
- A multi-record section's preview carries its own record ids, and agent-lane reordering keeps ids attached to their sections, both proven by tests.
- A section whose receipt omits record ids never receives another section's id, proven by a test.
- HydrationResult.record_ids keeps its flat meaning for counts, and the PR diff touches only the WRITE PATHS.

## PUBLISH
When done, publish without asking anyone: scoped commit, `python3 ops/autonomy/l4_local.py begin` and `authorize-release` as separate calls, then `PR_REMEDIATE=0 make pr`. Base: main (fetch it fresh; #1622 has merged). Subscribe to the PR, repair CI at the root, resolve every thread, then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge.

## OPERATOR DECISIONS (binding)
The operator-decision block in your launch brief still binds. New since launch: MEM11 (deployment profile unchanged pending operator), MEM12 (stale claims of memory-last-mile-v1-cg; these paths may proceed), MEM13 and MEM14 (own auditor).
