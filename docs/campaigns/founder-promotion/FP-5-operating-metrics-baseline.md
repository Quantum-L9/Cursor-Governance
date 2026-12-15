# FP-5 — Founder-load operating metrics, and today's baseline (2026-12-15)

MC-A332. Five metrics computed from the CTO ledgers by
[`ops/scripts/cto_operating_metrics.py`](../../../ops/scripts/cto_operating_metrics.py) (read-only,
`l9.cto-operating-metrics/v1`; tests in `tests/ops/scripts/test_cto_operating_metrics.py`):

```bash
python3 ops/scripts/cto_operating_metrics.py --campaign-dir <dir holding decisions.json [sends.json campaign.json]>
```

| Metric | Computed from | Notes |
| --- | --- | --- |
| Founder interventions per campaign | `decisions.json`: answered, pending and superseded counts | Counts asked questions. A Founder intervention nobody asked for is not in the ledger. |
| Repeated authorization requests | `supersedes` links, plus decisions with the same normalized question text | — |
| Manual relays | Decisions whose `note` or `question` records a relay | Text rule: the ledger has no structured relay field. |
| Session-recovery burden | TRANSFER sends in `sends.json`, plus `campaign.json` `adopted_from` | UNKNOWN when `sends.json` is absent, never zero. |
| Operational capabilities activated | — | No ledger field records it: always UNKNOWN. |

**Reserved vs avoidable.** Each answered decision is classified against
`governance/cto-mode/MODE.yaml` `decision_classification_contract`. The first rule that fires wins:

1. A re-ask of an earlier decision is **avoidable**.
2. A decision naming a reserved subject is **authority_reserved**. Reserved subjects: merge, deploy, admission, secrets, scope or authority grants, publication, breakglass, Docker or infrastructure.
3. An answer that differs from the recommendation is **owner_judgment**.
4. Otherwise the decision is **avoidable**: the Founder confirmed the recommendation on a subject no reservation names.

These are keyword rules, so every classification is labelled `inferred` and names the rule that fired.

## Baseline

### Ledger evidence (computed by the script)

| Campaign (source) | Answered | Reserved | Owner judgment | Avoidable | Pending | Superseded | Repeated asks | Manual relays | Recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MASTER-CONT-2026-12-14, today (`02ed832a`, 2026-12-15 19:38Z, PR #2140 branch) | 6 | 5 | 0 | 1 (MC-A221) | 0 | 0 | 0 | 0 | UNKNOWN (no `sends.json`) |
| LAST-MILE-MATCHING-2026-11-30 (`docs/campaigns/12-01-26/LAST_MILE_MASTER_CTO/handoff`) | 31 | 15 | 1 (R4) | 15 | 2 | 3 | 3 (R1–R3 supersede S1–S3) | 1 | UNKNOWN |
| SCU pec-cto (`docs/campaigns/scu-2026-12/cto-briefs/pec-cto`) | 4 | 2 | 0 | 2 | 0 | 0 | 0 | 4 | UNKNOWN |

Operational capabilities activated: UNKNOWN for every campaign.

Avoidable decisions in LAST-MILE: M2, S4–S8, R1–R3 (re-asks), M7, M8, M12, MQ-d, M14, S12.
S4–S6 were answered together as "Use recommended for S1-S6": the Founder confirmed a batch of
recommendations that no reservation named. Each such decision is one the CTO could have resolved
itself, recorded and reported. S7 and S8 matched the recommendation, but their notes carry the
operator's own substantive direction, so the keyword rule overstates them as avoidable. Read the
avoidable count as an upper bound.

### Today, beyond the durable ledger (observed in this lane's transcript; not in any ledger)

| Item | Count | Detail |
| --- | --- | --- |
| Founder answers relayed to this lane | 3 in one relay | MC-A352: MC-A-MI-D1, -D2, -D3B.2, "typed by the Founder in the master session". |
| Repeated authorization cycle | 1 | D3-B: MC-A311 inferred the grant from a general amendment, MC-A320 withdrew it ("Unanswered FD items remain pending, not implicitly approved"), and MC-A352 relayed the real answer. Cost: two directives, a pushed PR placed on hold, and a re-title and draft conversion. |
| Unprompted Founder correction | 1 | The ruling quoted in MC-A320. |
| Builder time lost to an unclear rule | about 73 minutes | MC-A332 at 21:08Z to MC-A352 at 22:21Z (see FP-3 COS-3). |

The master's ledger at `02ed832a` holds 6 decisions. STATE.md in the same commit records at least
three further Founder decisions after 18:12Z (FP-3 COS-1). Directive numbering reached MC-A352 today.
So the ledger-based counts above are a floor for today, not the day's total.

## Reading the baseline

- Today's recorded interventions are mostly reserved: 5 of 6 answered. The avoidable share is larger
  in the 11-30 campaign: 15 of 31, plus 3 re-asks.
- The bigger gap is measurement:
  - Relays and recovery are UNKNOWN wherever `sends.json` is missing.
  - Founder answers recorded only in prose are not counted at all.
- Fixing FP-3 COS-1 and COS-4 is what makes these metrics complete.

## Open

- **CTO-QUESTION (asked):** the master's live `.l9/cto-mode/sends.json` and `decisions.json`, and
  `list_sessions` data, to replace the floor with the day's real count. The script runs on them
  unchanged.
- Capability activation needs a recorded field before it can be measured. Adding one is a ledger
  schema change and is not made here.
