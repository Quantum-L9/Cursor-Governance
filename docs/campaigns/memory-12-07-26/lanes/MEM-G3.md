# CTO ASSIGN MEM-G3 to pool slot P3 (MEM-CG-A) — truthful settlement: a hosted receipt counts as committed only by allowlist

This lane serves the master's directive "Truthful outcomes … at the operation-result contract" and campaign corpus memory-creation.md W2.3. It is a correctness fix only. It changes no activation, hook registration, envelope or grant. Operator decision MEM8 holds hook-lane writes "unchanged" in the sense of not disabling them; this lane leaves which writes happen untouched and changes only how their results are judged.

Defect, verified by the CTO at main a1c2544. Re-verify it.
- `ops/memory/hosted_hook_transport.py:79` `REFUSED_STATUSES = {"rejected","quarantined","failed"}` is a denylist.
- `:598-618` returns `VERDICT_OK` for ANY other status that carries a UUID receipt id. That includes an unknown or future status, and a status that does not fit the operation (for example `superseded` returned for a plain write).
- `drain` (`:785-800`) then calls `relay.ack`, which checks only that the receipt id is a UUID (`ops/memory/relay.py:252-258`). So an uncommitted result can be acked as delivered.
- The memory service's statuses are `WriteStatus` admitted / duplicate / quarantined / rejected / superseded (l9-graphiti-memory `src/l9_graphite_memory/contracts/enums.py:70-75`) and `OperationStatus` (`:78`). Read both at memory main.

Required change:
1. In `hosted_hook_transport.py`, replace the denylist decision with a per-operation allowlist derived from the memory contract:
   - write and ingest_candidate: `admitted` and `duplicate` are OK.
   - `superseded` is OK only where the operation requested supersession (close with a predecessor).
   - For close and distill, read the memory contract for their success statuses and cite them.
   - Any status outside the allowlist, including an unknown one, is NOT OK. It stays owed (VERDICT_UNAVAILABLE with a clear reason), unless it is in REFUSED_STATUSES, which keeps VERDICT_REFUSED.
2. In `relay.py` `ack`, record the settled status alongside the receipt id. Refuse an ack whose status is not an allowed settled status for the entry's operation. Keep backward-compatible reading of existing `acks.jsonl` rows that lack a status.
3. Tests in `tests/ops/memory/test_hosted_hook_carrier.py` and `tests/ops/memory/test_hook_relay.py`:
   - admitted and duplicate are acked;
   - quarantined is rejected (unchanged);
   - an unknown status with a UUID is not acked and stays owed;
   - superseded on a plain write is not acked;
   - superseded on a close with a predecessor is acked;
   - an ack without an allowed status is refused.
   Use fakes only; no network.
4. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-G3.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G3.md`
- `ops/memory/hosted_hook_transport.py`
- `ops/memory/relay.py`
- `tests/ops/memory/test_hosted_hook_carrier.py`
- `tests/ops/memory/test_hook_relay.py`

## NON-GOALS
- No change to envelopes, hooks, control_plane_client.py or receipts.py (another lane holds them), CANONICAL_LAW, grants or namespaces. No C1 action. Never a secret value. No new OutcomeStatus.
- Do not run the full test suite (the gate refuses it). Run the owning tests under tests/ops/memory/ and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G3.md`
- A hosted result is OK only when its status is in the operation's allowlist; tests prove each case listed above.
- An unknown status carrying a UUID receipt is never acked and stays owed, proven by a test.
- relay ack rows record the settled status, and an ack without an allowed status is refused; existing rows without a status still read, proven by tests.
- The PR diff touches only the WRITE PATHS.

## PUBLISH
When done, publish without asking anyone: scoped commit, `python3 ops/autonomy/l4_local.py begin` and `authorize-release` as separate calls, then `PR_REMEDIATE=0 make pr`. Base: main. Subscribe to the PR, repair CI at the root, resolve every thread, then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge. You still own CG#1621 until it merges.

## OPERATOR DECISIONS (binding)
The operator-decision block in your launch brief still binds. New since launch: MEM11 (the deployment-profile GRAPH-off pin is escalated to the operator, and the profile stays unchanged), and MEM12 (claims of campaign memory-last-mile-v1-cg are stale and these paths may proceed).
