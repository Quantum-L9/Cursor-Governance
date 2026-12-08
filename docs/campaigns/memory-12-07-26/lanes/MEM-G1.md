## LANE MEM-G1 — retrieval truth: never assert absence without evidence

Defect, verified by the CTO at main a1c2544. Re-verify it.
- `ops/memory/control_plane_client.py:888-893` (hydrate) and `:1022-1027` (search) map every non-`failed` receipt without hits to `OutcomeStatus.NO_HITS`.
- A receipt whose status is partial or deferred, or whose candidate window was truncated or deadline-cut, therefore reports "no memory exists" when memory only failed to answer fully.
- `ops/memory/receipts.py` never parses the receipt fields `attributions`, `dropped_record_ids` or `deadline_ms` that the memory receipt contract carries (l9-graphiti-memory `src/l9_graphite_memory/contracts/receipts.py`, around lines 282-314).

Required change:
1. In `receipts.py`, parse `attributions`, `dropped_record_ids` and `deadline_ms` when present, with tolerant typing. An absent field means unknown, never empty-equals-complete.
2. In `control_plane_client.py` hydrate and search: a receipt that is not complete has no hits; if records were dropped, or the deadline cut the window, it maps to the EXISTING status `OutcomeStatus.PARTIAL_PROJECTION_DEGRADED`, or to `OutcomeStatus.TIMEOUT` where the receipt states the deadline was hit. Only a complete receipt with zero hits and zero dropped records is `NO_HITS`. Add no new OutcomeStatus value.
3. Tests in `tests/ops/memory/test_control_plane_client.py` and `tests/ops/memory/test_receipts.py` cover:
   - complete with zero hits → NO_HITS;
   - partial with zero hits → PARTIAL_PROJECTION_DEGRADED;
   - dropped_record_ids non-empty → not NO_HITS;
   - a deadline hit → TIMEOUT;
   - parsing of the three fields, present and absent.
   Use fake receipts only; no network.
4. Commit the lane spec (this lane section, verbatim) at `docs/campaigns/memory-12-07-26/lanes/MEM-G1.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G1.md`
- `ops/memory/control_plane_client.py`
- `ops/memory/receipts.py`
- `tests/ops/memory/test_control_plane_client.py`
- `tests/ops/memory/test_receipts.py`
- `tests/ops/memory/test_receipt_contract.py`

## NON-GOALS
- No hook, envelope, hydration-section (that is a later lane), transport or relay change. No new OutcomeStatus. No grant/namespace change. No C1 action. Never a secret value.
- Do not run the full test suite (the gate refuses it). Run the tests under tests/ops/memory/ that own your change, and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G1.md`
- A non-complete receipt with no hits never yields NO_HITS from hydrate or from search; tests prove each case listed above.
- receipts.py exposes attributions, dropped_record_ids and deadline_ms when the receipt carries them, and reports them as unknown when it does not, proven by tests.
- The OutcomeStatus enum is unchanged from main.
- The PR diff touches only the WRITE PATHS.
