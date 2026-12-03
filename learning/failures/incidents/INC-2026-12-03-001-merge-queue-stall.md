# Incident Report: Merge queue left idle

## Incident ID: INC-2026-12-03-001

## Summary

A Cursor agent spent about an hour on Quantum-L9/Cursor-Governance `/l9-pr-remediation` and landed three pull requests (#1414, #1408, #1415). The merge queue then sat empty while the agent chased red #1325 and opened side PR #1419. The operator halted the agent, recorded a demerit, and rejected a postmortem filed under `WIP/`.

---

## Incident Details

| Field | Value |
|-------|-------|
| **Date** | 2026-12-03 15:16–16:23 UTC |
| **Severity** | 🟠 HIGH |
| **Category** | Failed fleet drain / wrong artifact location |
| **Surface** | Cursor (agent), workspace `/Users/ib-mac/Cursor-Governance` |
| **Detected by** | User, in the same session |
| **Status** | Acknowledged. Stand-down holds. |

### What happened

1. Mission was an empty open-PR board: enqueue greens, remediate the rest, enqueue those.
2. #1414 merged at 15:25 UTC, #1408 at 15:40, #1415 at 15:42. The queue was then empty.
3. The agent stayed on #1325 after its Analyze run had already failed, then opened #1419 for a missing auditor bundle instead of publishing #1325's two-file fix.
4. Two enqueue attempts for #1419 failed. The current-checkout merge tool cannot read queue membership and wrote an unbound-queue block. A later SSOT enqueue did put #1419 on the queue. #1419 merged at 16:25 UTC (`92edc932`).
5. Local #1325 commit `2361d1ca` was never pushed. Remote head remains `602a2ad8`.
6. At 16:23 UTC the operator ordered stand-down and a demerit.
7. The report was written to `WIP/12-3-26/incident-merge-queue-stall/POSTMORTEM.md`. That is not the incident corpus.

### Board when the operator halted

| PR | mergeStateStatus | Queue |
|----|------------------|-------|
| #1419 | CLEAN | position 1, AWAITING_CHECKS (later merged) |
| #1409 | CLEAN | no; open parent #1405 |
| #1413 | BLOCKED | unresolved review threads |
| #1404–#1407 | DIRTY | no |
| #1325 | BEHIND | Analyze failed on `602a2ad8` |

## Root cause

The remediation loop optimized one red pull request and a side PR, and did not keep the merge queue occupied. The written report then went to `WIP/` because the incident skill's postmortem template names no path. This repository's incident corpus is `learning/failures/incidents/INC-<date>-<n>-<slug>.md`.

## Rules violated

| Rule | Clause |
|------|--------|
| `learning/failures/repeated-mistakes.md` lesson 1 | On violation: write the incident report in the corpus |
| `skills/l9-pr-remediation` | Enqueue `merge_now`. Do not spend the queue's rebuild window on a side PR |
| Operator instruction 16:23 UTC | Stand-down. No further enqueue or push |

## Required action

Leave #1325's unpushed `2361d1ca` unpushed until the operator resumes. Do not enqueue anything else under this session.

## Prevention

File the next incident as `learning/failures/incidents/INC-YYYY-MM-DD-NNN-<slug>.md`, using the same sections as INC-2026-10-04-001. Do not file it under `WIP/`.
