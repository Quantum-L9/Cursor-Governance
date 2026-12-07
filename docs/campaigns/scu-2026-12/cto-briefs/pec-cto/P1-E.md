# Lane P1-E — owner decisions recorded with provenance; no forged acceptance
Brief-Kind: builder

## EVIDENCE
Ledger D1 and E3, issue #1440. A task with required_decision_ids cannot be claimed ("required_decision_not_accepted:DEC-001", pec/controller.py:1463-1466) until someone runs `set-decision --actor operator`, and an agent must not sign as the operator.
- `set-decision` (pec/cli.py:227-232, controller.py:3825-3845) takes a free-string `--actor` that nothing validates.
- The ledger event DECISION_PROJECTION_UPDATED (controller.py:3838-3842) records only that actor and the payload; the decisions table (state.py:390-395) has no who or when.
- A source decision with `status: accepted` is not imported as accepted.
Existing provenance mechanisms:
- campaign_authority.py:161-198: the statement plus its sha256, "evidence, not a credential".
- ops/autonomy/operator_merge_instruction.py: a host prompt-hook receipt with prompt_sha256, corroborated against a human turn in the transcript.

## OWNER DECISION (D1 = C, verbatim from decisions.json)
D1: both relayed and direct sources count, each labelled relayed or direct; agents set pending/rejected, never accepted; `set-decision --actor operator` needs hook-receipt corroboration. Owner verbatim "1C 2A" (2026-12-03 ~22:20Z), relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW.

## WRITE PATHS
- `environment/program-execution/core/program-execution-controller-template/scripts/pec/{blueprint.py,controller.py,cli.py,state.py}` (decision code only)
- the decision part of the campaign-source schema, and `environment/program-execution/scripts/campaign_input.py` (check-input). Both files are also touched by open PRs #1455 (campaign_input.py) and #1486 (controller.py claim renewal, the schema), so keep your hunks away from theirs.
- new test `environment/program-execution/scripts/tests/test_pec_owner_decisions.py` and the placeholder `environment/program-execution/scripts/tests/test_pec_owner_decisions_audit.py` (module docstring only) in your first push
- `docs/campaigns/pec-hardening-2026-12/lanes/P1-E.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-E.md`
- A campaign-source decision may carry `owner_evidence: {statement, statement_sha256, said_at, source: relayed|direct, recorded_by, source_ref}`. Intake imports it as `accepted` only when every field is present and statement_sha256 matches the statement. The evidence record is kind `owner_statement`, and its ledger actor is `intake:owner_statement:<source>:<recorded_by>`, never the string "operator".
- A relayed acceptance is visible on every task it unblocks: the claim record and the rendered worker contract name the decision id, `source: relayed`, and source_ref.
- A decision without valid owner_evidence stays blocking exactly as today. check-input refuses an `accepted` decision with no owner_evidence, and still refuses a decision with no options.
- `set-decision <id> accepted --actor operator` is refused unless a host prompt-hook operator receipt for this session corroborates it. Use the same verifier as `authorize_merge.py --operator-instruction` (ops/autonomy/operator_merge_instruction.py). Any other actor may set `pending` or `rejected`, never `accepted`.
- Tests in both directions: a valid relayed import is accepted and labelled; a missing field, a digest mismatch or an agent actor setting accepted is refused; an uncorroborated --actor operator is refused; a corroborated one is accepted.
