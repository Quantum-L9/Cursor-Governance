# Memory CTO (lane M) — briefs and handoff record

CTO: memory-lcto-pec, session `session_01FYrDGZHGum2Z11gbqJjW8n`, in `/lcto-pec` mode. It reported to master CTO `session_01FYrDGY19Xaq4HRy7MFRg3g`.
Target repository: `Quantum-L9/l9-graphiti-memory`.

These files are an archived record. They are not operating law and grant no authority.

## Briefs

Lane M's workers were DeepSeek PEC agents in Docker containers. A PEC worker gets no system prompt written by the CTO: its brief is the campaign source YAML it runs. Those sources were merged to `main` and stay there. They are not copied here:

| Brief | Path on `main` |
|---|---|
| Lane brief | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-BRIEF.md` |
| PEC readiness | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-PEC1.md` |
| Auditor binding | `docs/campaigns/12-05-26/scu-2026-12/lanes/G1-auditor-binding.md` |
| Activation (M0, M1) | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-activation/`, `M-lintfix-activation/` |
| Native-first (M2–M4) | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-native/`, `M-lintfix-native/`, `M-native-candidate-path/` |
| Intelligence (M5, M6) | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-intel/`, `M-lintfix-intel/` |
| Evidence correction | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-evidence-correction/` |
| Format drift / format check | `docs/campaigns/12-05-26/scu-2026-12/lanes/M-format-drift/`, `M-format-check/` |
| M8 REFTIME | `docs/campaigns/12-05-26/scu-2026-12/lanes/M8-reftime/` (merged in #1589) |

## Decisions in force for lane M

- **D8** (operator): run the lane in `/lcto-pec` mode, and repair PEC itself as failures appear. This exact text was set as `L9_PE_OPERATOR_INVOCATION` for every worker run.
- **D12** (operator): production memory hooks stay off.
- **Master standing directives:** merge only on an exact-head CTO DIRECTIVE. Every lane is audited by Auditor 2 at its head before ready-to-merge. Any stated constraint must be bound by a validation, using a pinned `git diff --exit-code` where nothing else expresses it. Superseded PRs are closed with a lineage comment.

## Handoff record (copied from the CTO's local `.l9/cto-mode/`)

| File | What it is |
|---|---|
| `M7-CONVERGENCE.md` | Measured assessment of lane M against its brief: what merged, the commission increments owned by others, and open findings |
| `d8-memory-hosted-service-admission-candidate.yaml` | `CANDIDATE_NOT_ADMITTED` draft for hosted-service admission. The operator decides it. |
| `g0-ADR-109-typed-correction-reason.PROPOSAL.md` | ADR-109 draft (typed correction reason). Implementation waits on operator authorization. |
| `g0-synthesis.yaml` | G0 memory census synthesis. The full census (`CG-ARC-01_G0_memory_census.yaml`, 139 KB) is not archived. |

## State at stand-down (2026-12-07)

- `Quantum-L9/l9-graphiti-memory#282` at `8de1f1d2edb563bab5b7eecfd29be4b88f1b0d05` (M8 REFTIME: forwards `temporal.valid_from` to Graphiti as `reference_time`). It has audit PASS and green CI. It is held for operator exact-head authorization, because it adds three entries to `tools/assurance/suite_declared_removals.json`, an L9-ORG-007 exemption list.
- Held local branches (unpublished, nothing unique to lose):
  - `memory-cto/briefs`: this archive, published through the stacked docs PR onto #1591.
  - `agent/memory-lcto-pec/pec-combined-run` @0a8cbb6b: a local test integration of PEC PRs #1539, #1540 and #1543, all merged; every merged-in parent is on `main`.
  - `fix/m8-reference-time`: identical to #282's head.
- The `memory-reference-time-dropped-at-transport` finding listed in M7-CONVERGENCE §4 is fixed by #282 once it merges.
