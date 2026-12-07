# Lane M — M7 operational convergence and measured assessment

Campaign `scu-2026-12`, lane M (memory-lcto-pec). Brief:
`docs/campaigns/12-05-26/scu-2026-12/lanes/M-BRIEF.md`. Written 2026-12-07 after
the trigger in `handoff/memory.md` §9 item 9: the Activation, Native and
Intelligence packages merged.

This record measures what landed against what the brief asked for. It
commissions nothing on its own. The lane's authorization ceiling is local commit
(M-BRIEF), so every release, admission, deploy or activation step below is an
owner decision, not lane work.

## 1. What merged

### Memory (`Quantum-L9/l9-graphiti-memory`, main `80cf0327`)

| PR | Package | Items | Merge |
| --- | --- | --- | --- |
| #274 | Intelligence | M5 advisory graph-discovery recipes; M6 `record_reuse` no longer reports a quarantined write as recorded | `01489045` |
| #278 | Activation | M0 live baseline and capability classification; M1 learning-loop capture and consumer requirements | `551c88b0` |
| #279 | Native-first | M2 lifecycle fidelity; M3 native census and `reference_time`; M4 projection-successor candidate (`facts-v10`, a proposal outside `config/projections/`) | `80cf0327` |
| #276 | Evidence correction | 3.4.5 receipt and REMAINING_PRODUCTION_PROOF record CI evidence that 3.4.5 is deployed, not service-admitted | `7d706010` |
| #280 | Format drift | the 13 files main left unformatted, formatting only (byte-equal to `ruff format` of base) | `d1c92c4f` |

All five passed an independent audit (Auditor 2) at their merged heads.

### PEC repairs (`Quantum-L9/Cursor-Governance`)

Operator direction D8 asked the lane to repair PEC as failures appeared.

| PR | Repair | Failure it fixed |
| --- | --- | --- |
| #1550 | lint targets for glob scopes; required vs exact-path validations | worker code passed PEC and failed repo lint (#274) |
| #1551 | PEC-9: integration branch starts at the declared `expected_revision` | fix campaigns started on the wrong tree |
| #1552 | PEC-11: runner teardown stops its container on every signal, bounded | killed runners orphaned containers |
| #1554 | PEC-12: linked-worktree donor fetch | unpublished worker commits never reached the target clone |
| #1565 | PEC-13: the invoking workspace donates, and only an exact origin match | PEC-12 fetched from the governance worktree |
| #1576 | PEC-14: a declared-revision campaign aligns its checkout before reconcile | first claim refused when main had moved on |
| #1553, #1566 | lint-fix and evidence-correction campaign sources | — |

Open at writing: #1582 and #1584 (format-drift and candidate-path sources), in
re-audit.

## 2. Measured against the brief

| Item | Asked | Measured | Status |
| --- | --- | --- | --- |
| M0 | revision-bound live baseline | classification at `37f1ff1` (in #278) | done |
| M1 | learning-loop capture, retrieval before work | capture tests and consumer requirements merged (#278); cross-lane benefit not evidenced | partial |
| M2 | lifecycle fidelity | doc and tests merged (#279) | done |
| M3 | native census, `reference_time` | census merged; `reference_time` is dropped at the transport (case b): pinned by tests, not fixed | partial |
| M4 | projection successor | `facts-v10` candidate merged as a proposal; facts-v9 unchanged | done (proposal) |
| M5 | advisory graph discovery | recipes merged (#274) | done |
| M6 | reuse status, signal linkage | quarantine no longer reported as recorded (#274); the five-claim split stays open | partial |

## 3. Commission increments (owner decisions)

None of these is lane work. Each names its owner.

1. **Release.** Main carries runtime changes since 3.4.5 (`e2784039`). #274
   changed `services/generated_data.py`. Commissioning needs a release (next
   patch), its admission receipt on the default branch, and the protected
   `release` environment. Owner: memory release authority.
2. **Hosted-service admission of what runs on C1.** 3.4.5 is deployed but not
   service-admitted. The candidate is
   `.l9/cto-mode/d8/memory-hosted-service-admission-candidate.yaml`
   (CANDIDATE_NOT_ADMITTED). The production proofs are still to be collected.
   Owner: operator (target-class authority).
3. **Deploy of a new release.** Through `release-dispatch.yml` and l9-deploy's
   `production` approval, after item 1. Owner: deploy owner.
4. **Hook activation.** Production memory hooks stay off (D12). Owner: operator.

## 4. Open findings carried forward

| Finding | Owner | Next |
| --- | --- | --- |
| `memory-reference-time-dropped-at-transport` | memory (contract change) | upstream Graphiti `add_memory` support, or a native `add_episode` path |
| ADR-109 typed correction reason and GAP-C2 evidence | operator decision pending (put by the master) | implementation only after authorization |
| PEC lease shorter than the worker cap (PEC-15) | PEC lane | lower-only cap plus FAIL classification, approved |
| PEC workers cannot delete or rename files | PEC lane | capability backlog; #279 used a one-time CTO `git rm` |
| PEC validations cannot express "equals transform(base)" | PEC lane | `formatter_equivalence` primitive in backlog; sources bind to a pinned commit meanwhile |
| memory CI suite-base fails when a PR's base falls behind main | memory CI owner | today's remedy is merging main into the head |
| memory `repo-check` does not run `ruff format --check` | lane M | campaign `scu-2026-12-m-format-check`, running |

## 5. What the lane learned about PEC

- Every PEC defect found in this lane surfaced as a refused or failed run, and
  each was fixed in PEC itself, not around it (D8).
- A validation must bind every constraint the objective states. Three audits
  failed on the same class of gap: a stated replacement, a stated
  formatting-only change and a stated move content.
- DeepSeek workers needed 15–30 minutes for small edits. Budgets must be
  declared per source until the defaults agree.
