# Shared intelligence index (FP-4)

The morning Executive Intelligence Brief is one reusable input for the Master, the Planner and
every CTO. This page states where it lands, how it is indexed and who reads it. Index:
[`intelligence-index.json`](intelligence-index.json). Builder and reader:
[`ops/scripts/intelligence_index.py`](../../../ops/scripts/intelligence_index.py).

## Where briefs landed before this contract (observed at `6067eef5`)

The task prompt ([`12-06-26/03-morning-executive-intelligence-task-prompt.md`](../../progress-reports/12-06-26/03-morning-executive-intelligence-task-prompt.md),
674 lines before the appended contract) names no output path. The briefs in the repository are
pasted copies of an external scheduled task, committed by hand in two bulk commits: `51cfe5fe`
(2026-12-10, merge of #1916) and `c678d1fe` (2026-12-12). They sit in three folder styles, and
nothing produced or read them. Two later ones were added to the list on 2027-01-01.

| Covers | Kind | Path | Finding ids |
| --- | --- | --- | --- |
| 2026-12-07 | brief | `docs/progress-reports/12-06-26/04-daily-executive-intelligence-brief-2026-12-07.md` | none in source |
| 2026-12-07 | delta | `docs/progress-reports/12-06-26/Quantum-L9_Master-CTO_Daily-Intelligence-Delta_2026-12-07.yaml` | `signals[].id` |
| 2026-12-09 | brief | `docs/progress-reports/12-09-26/01-first-light-ii-executive-report.md` | none in source |
| 2026-12-09 | delta | `docs/progress-reports/12-09-26/Quantum-L9_Master-CTO_Daily-Intelligence-Delta_2026-12-09.yaml` | `signals[].id` |
| 2026-12-10 | brief | `docs/campaigns/convergence-qualification-activation/02-executive-intelligence-brief.md` | none in source |
| 2026-12-12 | brief | `docs/12-12-26/02-daily-executive-intelligence-brief.md` | none in source |
| 2026-12-12 | brief | `docs/12-12-26/05-executive-intelligence-brief-autonomous-engineering-factory.md` | none in source |
| 2026-12-11 (weekly) | brief | `docs/progress-reports/12-18-20/amorning brief - December 17, 2026 - 1.md` | none in source |
| 2026-12-17 | brief | `docs/progress-reports/12-18-20/amorning brief - December 17, 2026 - 2.md` | none in source |

These stay where they are; the index lists them (`LEGACY_SOURCES` in the script).

## The contract

The paths were already proposed in
[`03-autonomous-engineering-cycle-and-intelligence-delivery.md`](03-autonomous-engineering-cycle-and-intelligence-delivery.md)
(lines 146 and 166) and are adopted here unchanged:

- brief: `docs/progress-reports/YYYY-MM-DD/executive-brief.md`
- delta: `docs/progress-reports/YYYY-MM-DD/cto-delta.yaml`

**Who delivers.** The session that receives the daily brief writes the delta as its last step, and
a builder opens the pull request. The full brief is not committed. The reader still accepts a
committed brief.

Every observed fact names its public source. A finding without one says so in its
`observed_facts`. The repository is public, so a delta carries no private name, client, session
id or quotation of a person.

Stable finding ids come from the delta's existing `signals[].id` field (e.g.
`cursor-governance:scu-2026-12:consolidated-cto-handoff`), which the 2026-12-07 and 2026-12-09
deltas already use. No new id scheme is introduced. A prose brief without a delta is indexed with
its sections and `finding_ids: none_in_source`; the index never invents ids.

Each index entry (`l9.intelligence-index/v1`) records `date`, `kind`, `path`, `blob_sha` (the git
object id, so `path@blob_sha` names exact bytes), `sections`, `finding_ids` and `findings`
(`id`, `classification`, first observed fact).

## Readers

| Reader | Step |
| --- | --- |
| Every CTO, the Master included | The check-in line (`cto_campaign.py tick --checkin-text`, `checkin_text()`) now begins: read the shared intelligence with `intelligence_index.py latest`, then run the tick. |
| Planner | [`commands/planner.md`](../../../commands/planner.md) "Default screen" reads it first. |

## Commands

```bash
python3 ops/scripts/intelligence_index.py build    # rewrite the index after adding a brief
python3 ops/scripts/intelligence_index.py check    # exit 1 when the committed index is stale
python3 ops/scripts/intelligence_index.py latest   # the newest date's entries and finding ids
```

`check` is the freshness gate for the committed index. `tests/ops/scripts/test_intelligence_index.py`
covers the builder and reader on fixtures, and the entries of 2026-12-11, 2026-12-17 and 2027-01-01
in the committed index. It does not compare the index with its sources: run `check` for that.

## Not done here

- The external scheduled task is not reconfigured from this repository; its owner adds the
  delivery step from the appended contract in the prompt.
- The index is evidence, not authority. It grants no permission and admits nothing.
