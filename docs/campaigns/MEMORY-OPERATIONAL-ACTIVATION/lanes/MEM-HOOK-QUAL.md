# Lane MEM-HOOK-QUAL: reconcile the Memory hook qualification plan against main

Campaign MEMORY-OPERATIONAL-ACTIVATION. Coordinator: CTO session_0144YsRzwidan5yND3hXgRHp (master assignment).
Repositories: Quantum-L9/Cursor-Governance (write) and Quantum-L9/l9-graphiti-memory (read-only).

## Brief (verbatim)

> TASK. Operator: "The direct Memory corrective PRs have substantially merged. Do not reimplement them. Complete applicable existing qualification obligations and reconcile the hook qualification plan against current main in both repositories." Also: "ZERO NEW FEATURES … Do not lower qualification standards or fabricate benefit. Report actual operational outcomes, not additional implementation milestones."
> 1. Locate the existing hook qualification plan for Memory hooks in Quantum-L9/Cursor-Governance. Search docs/campaigns, docs/plans, ops/memory, ops/config/memory-hook-envelopes.json and the MEM-* campaign docs. Also read the counterpart in Quantum-L9/l9-graphiti-memory, read-only.
> 2. Reconcile every obligation in that plan against current origin/main in BOTH repositories, treating MEM-G6 (#1791) and MEM23 (#1800, #1806) as merged. Give each obligation exactly one status, with file:line evidence at a named main SHA: SATISFIED-ON-MAIN, SUPERSEDED (name the PR), OPEN-APPLICABLE, or NOT-APPLICABLE (give the reason).
> 3. For each OPEN-APPLICABLE qualification step, run the existing qualification test, probe or receipt the plan names against current main, and record the real result: command, exit code and verdict. Write only a test that an obligation requires and is missing. No new features and no reimplementation. A failing qualification is evidence, never masked.
> 4. Joint acceptance evidence for the Memory CTO, real observed outcomes only. Fabricated benefit is a FAIL. (a) real discovery; (b) a durable write, then read-back; (c) retrieval that changes a second agent's action; (d) attributable reuse; (e) the existing reuse-value report reflecting that evidence. Use the memory CLI health/resolve/search/hydrate, and `memory.write_agent` through the sanctioned agent lane only, with arguments built by `python -m ops.memory.agent_write build`. Never use the operator CLI `write` or ingest as a bypass; a missing grant is a reported gap. Name exactly what needs the Memory CTO's side.

## Bound revisions

- Quantum-L9/Cursor-Governance `origin/main` **013fbf6671af31a7cc148aac77bbd8a0fde7898c** (merge of #1806).
- Quantum-L9/l9-graphiti-memory `main` **e86307a** (merge of #309).
- The plan: `docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md` (MEM-G11, cb7515777; MEM-G12 addendum b8d8c259b).
- No counterpart plan exists in l9-graphiti-memory. Its relevant records are ADR-109 (`docs/adr/ADR-109-hook-continuation-supersession.md`, merged as #287, 4013e932c2) and the reuse-value report (`tools/assurance/reuse_value_report.py`, MEM-I7, ADR-110).

## Reconciliation table

Line numbers are at CG 013fbf667 unless marked `mem@e86307a`.

| # | Obligation | Status | Evidence |
|---|---|---|---|
| S1 | Delivery truthfulness (allowlist settlement) | OPEN-APPLICABLE | Implementation on main: `ops/memory/hosted_hook_transport.py:80`, `:616`; `ops/memory/relay.py:81`, `:349` (#1630, MEM-G3). Qualification tests green at 013fbf667 (run Q1, this lane). The plan requires an independent audit verdict at the bound revision; the only verdict is #1630's at its PR head c44e5ed9, not at 013fbf667 (gap G5). |
| S1-scope | `distill` inside `close_session` on the hook lane | SUPERSEDED by #1791 (MEM-G6), #1800 and #1806 (MEM23) | `ops/config/memory-hook-envelopes.json:151-152`: no surface admits `distill` or `phase_lock`. #1791 AUDIT PASS @cc45dee2. |
| S2 | Retrieval truth (no absence without proof) | SATISFIED-ON-MAIN | #1622 (MEM-G1) AUDIT PASS @c6e659c5; #1629 (MEM-G2) AUDIT PASS @5fc4ecdc. Run Q2 green. |
| S3 | Namespace bounds (session-end envelopes) | SATISFIED-ON-MAIN | The plan lists #1633 as open; it merged at ff0643dd, AUDIT PASS @d8d1dbd5. `ops/memory/control_plane_client.py:1203`. Run Q3 green. |
| S4 | Supersession chain from the hook lane | SUPERSEDED by l9-graphiti-memory #287 (ADR-109) | mem@e86307a `docs/adr/ADR-109-hook-continuation-supersession.md`, "## Decision": hook-written continuations append; retiring older ones is a MAINTAIN operation (ADR-075) inside the Memory deployment. The hook lane carries no supersession obligation. Index row `docs/adr/README.md:135`. |
| S5 | Token-quota behaviour (§8.15) | OPEN-APPLICABLE | Unit qualification green (run Q4): `tests/ops/memory/test_hook_token_issuance.py`; `ops/memory/hosted_hook_transport.py:22`. The live measurement is NOT RUN: see gap G1. |
| S6 | Zero-SHA / close identity | SATISFIED-ON-MAIN | `ops/graphiti/hydration/close_session.py:641-642`, `:715`. #1641 (MEM-G4) AUDIT PASS @b2783ca7. Run Q5 green. |
| S7 | Live canary receipt per surface | OPEN-APPLICABLE | NOT RUN: see gap G1. |
| S8 | Operator authorizing record for `L9_MEMORY_SESSION_END_WRITES` | OPEN-APPLICABLE | No such record exists. Operator-only; an agent cannot produce it. The switch is off: `environment/agents/adapters/claude-code/hooks/session_end_close.py:42`, `ops/hooks/graphiti-session-end.sh:123`; unset in this container. |
| P1 | Delivery truthfulness, batched `pr-publish` | OPEN-APPLICABLE | As S1: implementation on main and runs Q1 and Q4 green (`RELAYED` is never `OK`, §8.15 item 3), but no independent audit verdict at the bound revision (gap G5). |
| P2 | Identity binding of the publication | OPEN-APPLICABLE | Qualification green (run Q6): `ops/hooks/pr_publish_memory_write.py:51`, `:147`, `:192`. #1634's AUDIT PASS @cb751577 judged the off-switch; no independent audit verdict on the identity binding itself was found. |
| P3 | Namespace bounds (`pr-publish` envelope) | SATISFIED-ON-MAIN | As S3 (#1633). `pr-publish` admits only `resolve`, `health` and `write`: `ops/config/memory-hook-envelopes.json` `surfaces.pr-publish`. |
| P4 | Supersession of a re-published PR's pickup | SUPERSEDED by l9-graphiti-memory #287 (ADR-109) | As S4: an append from the hook lane; consolidation is MAINTAIN's. |
| P5 | Token-quota behaviour (queue, one token per window) | OPEN-APPLICABLE | As S5 (run Q4 green; live measurement NOT RUN, gap G1). |
| P6 | Live canary `make pr` receipt | OPEN-APPLICABLE | NOT RUN: gap G1. |
| P7 | Operator authorizing record for `L9_MEMORY_PR_PUBLISH_WRITES` | OPEN-APPLICABLE | Operator-only. Off: `ops/hooks/pr_publish_memory_write.py:56`, `:61`. |
| G12-a | Out-of-scope writes switched (post-publish close, relay drain, governance handoff) | SATISFIED-ON-MAIN | `environment/agents/adapters/claude-code/hooks/memory_writeback.py:130`, `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py:101` (both `L9_MEMORY_PR_PUBLISH_WRITES`, default off). Turning them on needs P1-P7 for their envelopes. |
| G12-b | PE/SGD candidate ingest switched, `deferred` while off | SATISFIED-ON-MAIN | `environment/agents/generated-data/adapters/ingest_memory_candidate.py:33`. Run Q7 green. Turning it on needs P1-P7-equivalent evidence for `pe-sgd-ingest` and an operator record. |

## Qualification runs (CG 013fbf667, this lane, not the builders)

| Run | Rows | Command (from the worktree root) | Exit | Verdict |
|---|---|---|---|---|
| Q1 | S1, P1 | `.venv/bin/python -m pytest -q -p no:cacheprovider tests/ops/memory/test_hook_relay.py tests/ops/memory/test_hosted_hook_carrier.py environment/agents/adapters/claude-code/tests/test_memory_relay_gate.py` | 0 | 124 passed |
| Q2 | S2 | `… tests/ops/memory/test_control_plane_client.py tests/ops/memory/test_receipt_contract.py tests/ops/memory/test_receipts.py tests/ops/memory/test_hydration.py` | 0 | 104 passed |
| Q3 | S3, P3, MEM-G6 | `… tests/ops/memory/test_hook_envelope.py tests/ops/memory/test_cross_repo_lifecycle.py` | 0 | 129 passed |
| Q4 | S5, P5 | `… tests/ops/memory/test_hook_token_issuance.py` | 0 | 22 passed |
| Q5 | S6 | `… tests/ops/memory/test_close.py` | 0 | 71 passed |
| Q6 | P2, switches | `… tests/ops/hooks/test_pr_publish_memory_write.py environment/agents/adapters/claude-code/tests/test_session_end_close.py` | 0 | 57 passed |
| Q7 | G12-b | `… environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py environment/agents/generated-data/tests/test_ingest_memory_candidate.py` | 0 | 19 passed, 6 subtests |

No qualification failed. No test was written: no obligation lacked a test that it requires.

## Joint acceptance evidence (a)-(e)

Observed in this session (Claude Code web, actor `claude-code`, surface unknown per SessionStart).

| Item | Result | Observation |
|---|---|---|
| (a) Real discovery | GAP | `python -m ops.memory.cli health` exit 0, `status OK`. `resolve` exit 0 resolved `cursor-governance`. `search "PEC stack proof nor prohibition"` exit 0 returned `hits: []`; `hydrate` exit 0 returned `status: NO_HITS`, `record_count: 0`. The CLI is bound to the container's local store (`/root/.local/share/l9-memory/memory.sqlite3`, `records: 0`), not the shared hosted store, so these are not discovery evidence. |
| (b) Durable write + read-back | GAP | `memory.write_agent` is reachable only through the claude.ai account connector **L9-Memory** (SessionStart: "agent memory reaches the hosted MemoryService only through the claude.ai account connector L9-Memory"). No Memory connector tool is present in this session (tool search found none; SessionStart `memory_connector_tools=UNKNOWN`). No write was made. The operator CLI `write` was not used. |
| (c) Retrieval changes a second agent's action | GAP | Depends on (a) and (b); nothing was retrieved. |
| (d) Attributable reuse | GAP | No reuse event exists to attribute. |
| (e) Reuse-value report | GAP (tool runs; no evidence to reflect) | `l9-memory list --namespace cursor-governance` exit 0, `records: []` (local store). `reuse_value_report.py` (mem@e86307a) exit 0 with V-1 = 0, input sha256 `e96e6cd8…`. It fails with CG's pinned package: `ImportError: cannot import name 'REUSE_ATTRIBUTION_FIELDS' from 'l9_graphite_memory.contracts.generated_data'` (pin 3.4.5; the report is 3.4.6). It ran only with `PYTHONPATH` set to the memory repository's `src`. |

## Gaps and what needs the Memory CTO's side

- **G1. Live hosted evidence (S5/P5 measurement, S7, P6):** these need the hosted service at the bound revisions, a hook-principal credential and the switch on for the canary only. None is available to this surface. Memory CTO: run or authorize one canary per surface (Claude SessionEnd, Cursor SessionEnd, one `make pr`), and record the hosted receipt read back by id, plus the token count per window.
- **G2. Operator records (S8, P7, G12-b turn-on):** operator only.
- **G3. Agent-lane door absent:** enable the L9-Memory account connector for a session whose OAuth (subject, client) is bound to an actor on the service. Then (a)-(d) can be produced through `memory.write_agent` with `python -m ops.memory.agent_write build`.
- **G4. Package pin vs report:** CG pins l9-graphite-memory 3.4.5 (`ops/config/memory-binding.json`), which lacks `REUSE_ATTRIBUTION_FIELDS`, so the MEM-I7 report cannot run against CG's environment. A pin decision belongs to the Memory CTO; this lane changes no pin.
- **G5. Independent audit verdicts at the bound revision (S1, P1, P2):** an auditor verdict at the bound revision on delivery truthfulness (S1, P1; #1630's PASS is at its PR head c44e5ed9) and on P2's identity binding.
