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
three further Founder decisions after 18:12Z (FP-3 COS-1). So the ledger-based counts above are a
floor for today, not the day's total.

### Master-reported counts (MC-A445, as of 2026-12-16 ~02:20Z)

The live `sends.json`, `decisions.json` and `list_sessions` data are in the master's container and
cannot be read from a child session. The master reported these counts instead. They are **reported,
not recomputed here**:

| Metric | Value | Source and limits |
| --- | --- | --- |
| Directives and answers sent | about 220 (send ids MC-A225…MC-A445) | Master report. The relaunch began at about 18:08Z (MC-A219), so this is about 27 per hour over about 8 hours (inferred). |
| Founder rulings recorded on 2026-12-15 | 11: FR-PROTECTED, FD11, FD6, FD12, WP2, MB1, MB1-APPLY, FD3, NOBLOCK, METATOPO, MODELB | Master report. Overlap with MC-A219–224 (snapshot) and MC-A-MI-D1/D2/D3B.2 (MC-A352): **UNKNOWN**, so the sets are not summed. |
| Non-archived sessions in the account tree | about 35 | Master report of `list_sessions`. |
| Manual relays (master relaying a child line) | **UNKNOWN** | Every MC-A send is master-originated. Which of them relay a child line is not distinguishable from the counts reported. |
| Repeated authorization requests | **UNKNOWN** for the day; 1 observed by this lane (D3-B) | No live ledger. |
| Session-recovery burden | **UNKNOWN** | No TRANSFER or adoption count reported. |
| Operational capabilities activated | **UNKNOWN** | No ledger field records it. |
| Reserved vs avoidable for the 11 rulings | **UNKNOWN** | Their questions, recommendations and answers were not relayed, so the script cannot classify them. |

Corroborating evidence: the CI CTO ledger snapshot committed in draft #2139
(`docs/campaigns/CI-CONVERGENCE-2026-12-13/cto-ledger.md` at `29c6ec3b`, 2026-12-15T21:10Z) is a
prose ledger, not `decisions.json`. It lists 10 decision precedents, of which CICV-Q4 is still open
with the Founder (lines 27-37). Under "Known gaps" it records "Campaign tool G1–G10 (MC-A333 report):
local-only ledger" (line 45), the same gap as FP-3 COS-4.

## Reading the baseline

- Today's recorded interventions are mostly reserved: 5 of 6 answered. The avoidable share is larger
  in the 11-30 campaign: 15 of 31, plus 3 re-asks.
- The bigger gap is measurement:
  - Relays and recovery are UNKNOWN wherever `sends.json` is missing.
  - Founder answers recorded only in prose are not counted at all.
- Fixing FP-3 COS-1 and COS-4 is what makes these metrics complete.

## Open

- The live ledgers are not readable from a child session (MC-A445). The day's exact totals need the
  master to run `cto_operating_metrics.py --campaign-dir <its .l9/cto-mode>` in its own container
  and commit the output. The method above is unchanged by where it runs.
- Capability activation needs a recorded field before it can be measured. Adding one is a ledger
  schema change and is not made here.
