# Lane P1-E — owner decisions recorded with provenance; no forged acceptance

Campaign `pec-hardening-2026-12`. Refs #1440. The `## SPEC` section of the CTO's lane brief,
verbatim (SPEC-IN-PR).

## OWNER DECISION (D1 = C, verbatim from decisions.json)
D1: both relayed and direct sources count, each labelled relayed or direct; agents set pending/rejected, never accepted; `set-decision --actor operator` needs hook-receipt corroboration. Owner verbatim "1C 2A" (2026-12-03 ~22:20Z), relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW.

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-E.md`
- A campaign-source decision may carry `owner_evidence: {statement, statement_sha256, said_at, source: relayed|direct, recorded_by, source_ref}`. Intake imports it as `accepted` only when every field is present and statement_sha256 matches the statement. The evidence record is kind `owner_statement`, and its ledger actor is `intake:owner_statement:<source>:<recorded_by>`, never the string "operator".
- A relayed acceptance is visible on every task it unblocks: the claim record and the rendered worker contract name the decision id, `source: relayed`, and source_ref.
- A decision without valid owner_evidence stays blocking exactly as today. check-input refuses an `accepted` decision with no owner_evidence, and still refuses a decision with no options.
- `set-decision <id> accepted --actor operator` is refused unless a host prompt-hook operator receipt for this session corroborates it. Use the same verifier as `authorize_merge.py --operator-instruction` (ops/autonomy/operator_merge_instruction.py). Any other actor may set `pending` or `rejected`, never `accepted`.
- Tests in both directions: a valid relayed import is accepted and labelled; a missing field, a digest mismatch or an agent actor setting accepted is refused; an uncorroborated --actor operator is refused; a corroborated one is accepted.

## CTO ANSWER (2026-12-04)
- Q-A: write paths widened to the decision lowering in `scripts/compile_campaign_source.py`, the optional `owner_evidence` property of the blueprint template's `schemas/decision-register.schema.json`, and the rendered decision provenance in `pec/contracts.py`; plus an end-to-end test (compiler, lock, controller) in both directions.
- Q-B: option (b). `set-decision --actor operator` stays fail-closed (`OPERATOR_RECEIPT_UNAVAILABLE`) until a host-hook receipt kind for decision acceptance exists in `ops/autonomy/operator_merge_instruction.py` (follow-up issue, filed by the CTO). The corroborated path is tested with an injected verifier only.

## Current state
Today the owner accepts a decision only through `owner_evidence` at intake, relayed or direct. `set-decision ... accepted --actor operator` is refused until the decision receipt kind exists, and no other actor can accept a decision. The rendered worker brief (`<task>.WORKER_BRIEF.md`) names each owner decision a task rests on; the rendered-contract JSON is unchanged because `task-contract.schema.json` admits no new key.
