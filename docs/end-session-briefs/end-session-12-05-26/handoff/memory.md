# Memory lane (M, lcto-pec) — campaign scu-2026-12 lane brief

Repository(ies): Quantum-L9/l9-graphiti-memory (worker target); Quantum-L9/Cursor-Governance (PEC self-repair) | Lane CTO: session_01FYrDGZHGum2Z11gbqJjW8n (memory-lcto-pec) | Master: session_01FYrDGY19Xaq4HRy7MFRg3g | As of: 2026-12-06 17:55 EST | Coordinates: Quantum-L9/l9-graphiti-memory@7e6568b2c77dd0c170902a052e655804200621a3, Quantum-L9/Cursor-Governance@59302a88929285aaaa496f909586c86a03f89061 (both main heads, live REST read 2026-12-06 17:53 EST)

Sources:
- Message extract between the master and the Memory CTO (`msgs-memory.txt`), from 2026-12-05 17:03 EST to 2026-12-06 17:40 EST, plus two later entries the master relayed: 17:47 EST and about 17:55 EST.
- Operator messages (`operator-input.txt`, verbatim).
- `decisions.json` D1–D15.
- The CG-ARC-01 G0 pack (`../../../scu-2026-12/CG-ARC-01/`): `G0/census-memory.receipt.yaml` and `G0/assessment.yaml`.
- The lane files under `../lanes/`.
- The roadmap at Quantum-L9/.github PR #308 @271e7d84.
- Live `gh api --method GET` reads.

All times are EST (UTC-5). Anything not established is `UNKNOWN`.

## 1. Mission and scope

Two jobs run at once, under operator decision D8 (2026-12-05 16:57 EST; [M-BRIEF](../lanes/M-BRIEF.md)):

1. **Memory work.** PEC container workers advance Quantum-L9/l9-graphiti-memory through work packages M0–M7:
   - **Activation:** M0 live baseline and capability classification; M1 learning-loop capture and retrieve-before-work.
   - **Native-first:** M2 canonical-to-graph lifecycle fidelity; M3 native census and `reference_time`; M4 facts-v9 successor analysis.
   - **Intelligence:** M5 advisory graph discovery; M6 reuse-status mapping and signal linkage.
   - **M7:** operational convergence.
2. **PEC self-repair.** When a PEC run fails, classify the failure with the rule-95 classes and repair PEC itself in Cursor-Governance. lcto-pec mode itself is never changed.

Later additions:
- **G0 Memory census** for CG-ARC-01 rev 3.2, read-only (directive 2026-12-06 16:28 EST). Delivered at 16:46 EST.
- **Operator direction D8_memory_service** (relayed 2026-12-06 17:40 EST): verify the existing deployment admission of the c1 Memory service and, where evidence is missing, prepare an admission candidate.

First milestone, from the M brief: one agent discovers something useful in the Foundation or Compiler lane, and another eligible agent benefits from it through deployed Memory, without a manual relay by the operator.

This is an activation, composition and simplification campaign. It is not a Memory redesign, and Graphiti does not replace canonical Memory.

Standing constraints, binding on every action in this lane:
- **All automatic Memory hooks stay disabled.** Operator, 2026-12-06 17:29 EST (D12); operator direction D8_memory_service at 17:39 EST.
- **The existing PostgreSQL-backed l9-graphiti-memory service on c1 is the exclusive agent-memory store.** No alternate agent memory stores: no SQLite fallback, no container-local store, no memory-bank, no direct Graphiti provider access.
- **No C1 changes and no C1 SSH or SQL.** C1 may be observed only through existing authorized read paths. No deploy and no 10X deploy script.
- **Production Memory hook activation is reserved for the operator owner packet.** D12, plus `reserved_for_applicable_authority` in `G0/operator-direction-2026-12-06.yaml`.

## 2. Authority boundary

**The lane CTO may do alone** (master standing directive, 2026-12-06 17:19 EST, "decide downstream"):
- Resolve every question within its authority, and answer its own agents' questions.
- Send the master only merges, ready-to-merge reports, and escalations of class:
  1. exceeds authority (crosses repos or campaigns, freezes a contract or interface, a gate, widens scope, touches a protected path);
  2. needs context only the master holds;
  3. needs an operator decision (merge or admission, Docker or protected files, credentials, security-alert dismissal, production).
- Author PEC repairs inside its granted `cto_paths`, one PR per repair, through `PR_REMEDIATE=0 make pr`.
- Launch PEC containers.
- Write Memory records through `memory.write_agent`.

**Write set in Cursor-Governance.** `cto_paths` were granted by master directive under D8 at 2026-12-05 17:06 EST:
- `docs/campaigns/12-05-26/scu-2026-12/lanes/M*`
- `environment/program-execution/**`
- `ops/make/program-execution.mk`
- `tests/environment/program-execution/**`

**Write set in l9-graphiti-memory.** PEC workers only, and only the paths each task declares. The CTO does not code there: the binding gate refuses it (2026-12-06 12:36 EST).

**Forbidden paths:**
- lcto-pec mode files: `governance/lcto-pec-mode/**`, `commands/lcto-pec.md`, the lcto-pec branches of `ops/autonomy/cto_mode.py` and `swarm_role_gate.py`, and the sub_cto_system_prompt.
- Every file of open PRs #1502 and #1503.
- Any path a live owner claims.
- Governance CTO surfaces: `ops/scripts/**` (that is why UVS-1, PEC-5 and PEC-7 were routed), `ops/hooks/**`, `hooks/**`, `ops/memory/**`, and `ops/config/memory-hook-envelopes.json`.
- Quantum-L9/.github (read-only, D6).
- Quantum-L9/l9-semantic-compiler-engine.
- In the memory repo: `Dockerfile`, `deployment/**`, `.github/workflows/**`, `config/projections/facts-v9.yaml`, `src/l9_graphite_memory/authz/**` ([M-BRIEF](../lanes/M-BRIEF.md)).
- Docker files anywhere. Rule 93: explicit operator approval only.

**Goes to the master:**
- Merges of Cursor-Governance and memory-repo PRs. The master merges from the master session (2026-12-05 17:17 EST; D4).
- Audit requests.
- Routing into other lanes' files.
- Any widening of `cto_paths`. Self-grants were refused twice by the permission classifier, and are not to be retried.

**Reserved for the operator owner packet:** see §8.

## 3. Pool roster

| Session | Role | Brief / lane | Status |
|---|---|---|---|
| session_01FYrDGZHGum2Z11gbqJjW8n | Memory lane CTO (/lcto-pec) | [M-BRIEF](../lanes/M-BRIEF.md), D8 | active (last message 2026-12-06 17:47 EST) |
| session_01FYrDGWCWaiRS3FWd9BCdyg | AUDITOR 2, "Memory lane — AUDITOR 2"; posts as `claude-code-session:a5e1cdd5…` | launched by the master 2026-12-06 17:15 EST and registered to the Memory CTO. Queue: CG#1554 → mem#274 → CG#1553 → CG#1552 | active; all four verdicts posted 17:18–17:25 EST |
| session_01FYrDGZkHcvjgANpYL5TGsc | Governance auditor; audits lane M PRs; independent G0 assessor | shared with the Governance lane | active (assessment 2026-12-06 17:06 EST) |
| session_01FYrDGW2Q8cMDHfRpVvLxCH | Governance CTO | took the lanes routed from M: UVS-1, PEC-5, PEC-7, PEC-8 (stood down), CWD-1, hook-timing flake | active (cross-lane) |
| PEC containers (not sessions) | coding workers, 4 per container by policy | M-activation, M-native, M-intel; three M-lintfix runs | none running at the 2026-12-06 17:15 EST sweep |
| four G0 recon sub-agents | read-only census recon | G0 items 1+3, 4+6, 5, 7 | completed (17:15 EST sweep) |
| session_01FYrDGZjJbJujMWivKHEk5R | pec-hardening-2026-12 CTO (from last week) | its claims were ruled stale | failed and idle since 2026-12-04 (per the master) |
| session_013kCcgMLqRNCpcxNhu45DGi | owner of CG-GOV-FRICTION G33 (`pe_worker.py`) | its claim was treated as stale | not-found (get_session, 2026-12-05 17:06 EST) |

## 4. Work items

Heads and states are from a live REST read at 2026-12-06 17:53 EST. "Merged" gives the merge commit.

**PEC repairs and lane sources in Cursor-Governance, authored by the lane CTO**

| Item | Description | PR | Head | State | Evidence | Next step |
|---|---|---|---|---|---|---|
| M-PEC1 | PEC container target for l9-graphiti-memory, with a per-target `pythonpath` | CG#1528 | 3788534f | merged 1fee7f8e (12-05 18:03) | audit PASS @3788534; 17 pins equal uv.lock | done |
| M-SPEC | three campaign-source.v2 files plus `lanes/M-BRIEF.md` | CG#1529 | 74eeead2 | merged 5efb7e4c (12-05 17:42) | CI green; audit (master report) | done |
| PEC-2 | unique run name per launch (same-second collision) | CG#1539 | 46b4aaf8 | merged ba5211f0 (12-06 11:25) | audit PASS; distinct names proven live | done |
| PEC-3 | drop the phantom `zip` from required commands | CG#1540 | 058e50bc | merged 43c9a677 (11:36) | audit PASS | done |
| PEC-4 | PEC-side `L9_UV_ENV_STATE_DIR` wiring | CG#1543 | fa471462 | merged 885db50d (11:50) | audit PASS; run 20261206T151106Z passed bootstrap | done |
| PEC-6 | front door refuses a source whose lowest task id ≠ TASK-001 | CG#1545 | a47f1f48 | merged 75783b55 (12:33) | FAIL @72171bf, then PASS @a47f1f4 | done |
| M-SPEC2 | renumber Native and Intel tasks from TASK-001 | CG#1546 | 85f5bd87 | merged 2f9f2871 (11:57) | audit PASS | done |
| M-PEC9 | receipt and docs name the program-worktree path | CG#1548 | 9a82a4e3 | merged 1200e496 (12:07) | audit PASS; 87 tests | done |
| M-PEC10 | ruff pinned in the memory target; lint required at intake | CG#1550 | 1fcd4b1a | merged 97fb7d6d (14:42) | FAIL @59db72b, then PASS @1fcd4b1a | done |
| PEC-9 | `campaign/<id>` starts at the declared `expected_revision`, fail-closed | CG#1551 | 47a35131 | merged 59302a88 (14:53) | FAIL @b1521a1, then PASS @47a35131 | done |
| PEC-11 | stop the container when the runner is signalled or interrupted | CG#1552 | 0caa840a | **open; AUDIT FAIL** | FAIL @1a32efc (13:06); FAIL @0caa840 (13:45, unbounded teardown); AUDITOR 2 FAIL @0caa840 (17:25, concurs; PASS withdrawn); CI 6/6 | bound `docker stop` (`-t N`, subprocess timeout, `teardown_timeout`, fake hung-docker test); apply `test_pec_container_teardown_bounded_audit.py` (sha256 e784e76f…34fb) byte-for-byte; re-audit |
| M-lintfix sources | three one-task lint-fix campaign sources | CG#1553 | 16621b77 | **open; AUDIT FAIL** | FAIL (13:16); AUDITOR 2 FAIL (17:24, concurs; PASS withdrawn) | add explicit per-task directives: intel C408 only; activation parentheses only, arity 3; forbid `noqa` and other alternatives. Apply `test_scu_lane_m_lintfix_sources_audit.py` (sha256 7ba5f202…85f6) byte-for-byte; re-audit |
| PEC-12 | fetch the donor workspace HEAD into the target clone | CG#1554 | 67e21967 | **open; ready to merge** | AUDITOR 2 PASS @67e21967 (17:18); required CI 6/6; 22 success, 1 skipped | master merges; then rerun the Activation and Native lint-fixes |

**PEC repairs routed to the Governance CTO**

| Item | Description | PR | Head | State | Evidence | Next step |
|---|---|---|---|---|---|---|
| UVS-1 | `ensure_uv_environment.sh` takes `L9_UV_ENV_STATE_DIR` | CG#1542 | d43c903a | merged da968510 (10:09) | [UVS-1-spec](../../../scu-2026-12/UVS-1-spec.md) | done |
| PEC-5 | isolate from a writable clone; authority reads stay read-only | CG#1544 | b6e7b04c | merged c8acc466 (10:57) | [PEC-5-spec](../../../scu-2026-12/PEC-5-spec.md) | done |
| PEC-7 | worker env applies `pec.exec_env` | CG#1547 | e0e25b9e | merged 08147af4 (12:19) | FAIL (env leak), then PASS @e0e25b9; [PEC-7-spec](../../../scu-2026-12/PEC-7-spec.md) | done |
| CWD-1 | cwd-dependent `test_run_campaign` failure | CG#1549 | d37d9b45 | merged 334c6ca5 (12:46) | [CWD-1-spec](../../../scu-2026-12/CWD-1-spec.md) | done |
| PEC-8 | suspected stranded sibling commit | — | — | **stood down** (11:23) | retracted: commit cb730ed was integrated | none |
| hook-timing flake | `l9_hook_exec.sh:187` redirect order, about 1 failure in 64 | UNKNOWN | — | assigned to the Governance CTO (12-05 17:56) | session_debt `hook-timing-rotate-stderr-flake` | UNKNOWN |

**Memory-repo work and other lane items**

| Item | Description | PR | Head | State | Evidence | Next step |
|---|---|---|---|---|---|---|
| Intel M5/M6 | advisory graph-discovery recipes; `MemoryReuseStatus.QUARANTINED` | mem#274 | ad3c75e5 | **open; ready to merge** | AUDITOR 2 PASS @ad3c75e (17:23); CI 1/1 required, 20 checks success or skipped; mergeable clean | master merges |
| Activation M0/M1 | worker commits 37f1ff1, 80bc684, 99c675f (7 files, +927/-9) | not opened | 99c675f | **held** | 7× ISC004 classified as intended, none a missing comma; rerun refused by PEC-12 | after #1554 merges: lint-fix rerun, then `make pr` and audit |
| Native M2–M4 | b6ffc04, a672c50, ee70ed7, bc30a14 (7 files, +1584/-2) | not opened | bc30a14 | **held** | 1× RUF059 (must assert `tool == "add_memory"`); rerun refused by PEC-12 | the same as Activation. The PR body must state TASK-003 is case (b) |
| M7 | operational convergence | — | — | not started | — | after the packages qualify |
| G0 census | CG-ARC-01 G0 Memory census | — (message) | doc sha256 bac179ed…a7d8 | delivered 16:46; assessed 17:06 | `G0/census-memory.receipt.yaml`; `G0/assessment.yaml` | none; MD7 and the unknowns remain |
| ADR-109 | Typed correction reason (false / obsolete / contested) | not landed | — | **held in the workspace** (`.l9/cto-mode/g0/ADR-109-typed-correction-reason.PROPOSAL.md`) | accepted as G0 output (17:17) | waits for the next execution authorization |
| OD-D8 admission | verify hosted-service admission of memory 3.4.5 | — (evidence-correction PRs pending) | — | **candidate prepared, CANDIDATE_NOT_ADMITTED** | candidate sha256 7e05a330…13ee (17:56); PEC lane `scu-2026-12-m-evidence-correction` running | owner packet (§8); publish and audit the correction PRs |
| hooks retrieve-before-work | issue for the hooks owner | CG issue #1541 | — | open | G0 assessment D-04: automatic hook **rejected** (hooks stay dormant) | do not implement; follow the G0 disposition |
| scratch branch | `agent/memory-lcto-pec/pec-combined-run` (0a8cbb6b), no unique content | — | — | left for a human to prune | 15:03 EST | human prune |

## 5. Decision ledger

The global decisions are D1–D15 (`decisions.json`). MEM-Dnn are this lane's own decisions.

`OD-D8` is operator direction D8_memory_service of 2026-12-06. It is a different decision from global D8.

`cD1–cD12` are the census minimum deltas. They are not the global D-ids.

Escalation classes 1, 2 and 3 are those of the master's 17:19 EST directive.

| id | when (EST) | question | decision | decided by | authority basis | source | status | downstream impact |
|---|---|---|---|---|---|---|---|---|
| MEM-D01 | 12-05 16:56 | Fourth parallel lane? | "I have 4th parallel lane… ran in cto-pec mode… CTO-pec must repair pec itself… without changing cto-pec while its coding agents make progress on … l9-graphiti-memory" | operator | D8 (recorded 16:57) | operator-input 2026-12-05T21:56:20Z; decisions.json D8 | active | Creates lane M. Lifts the HX3 memory-lane worker exclusion for this lane only |
| MEM-D02 | 12-05 17:03 | Inference route file refused by the classifier | Escalated to the operator. Do not retry it or write it by another route; work without containers meanwhile | master | class 3 (credentials-adjacent) | 2026-12-05T22:03:32Z | superseded by MEM-D18 | Containers blocked until 12-06 |
| MEM-D03 | 12-05 17:03 | May `L9_PE_OPERATOR_INVOCATION` be set to D8? | Yes, D8 verbatim | master | D8 | 22:03:32Z | active | PE operator invocation bound |
| MEM-D04 | 12-05 17:03 | PEC repair overlaps the pec-hardening claims, #1502/#1503 and G33 | pec-hardening claims are stale and the lane owns PEC repair. #1502/#1503 are hands-off. G33 needs an owner liveness check | master | D8; settled claims practice | 22:03:32Z | active | Defines the repair write boundary |
| MEM-D05 | 12-05 17:05 | CTO cannot write lane artifacts (no `cto_paths`) | `cto_paths` granted: `lanes/M*`, `environment/program-execution/**`, `ops/make/program-execution.mk`, `tests/environment/program-execution/**`. Exclusions named exactly. If refused again: CTO-BLOCKER, no other route | master | D8 | 22:05:25Z | active | Lane write set (§2) |
| MEM-D06 | 12-05 17:05 | Where does the M0 baseline go? | Commit it through a worker lane once containers run; keep it in the transcript until then | master | lane brief | 22:05:25Z | closed (M0 TASK-001 verified) | — |
| MEM-D07 | 12-05 17:06 | G33 owner alive? | Owner session_013kCcgMLqRNCpcxNhu45DGi not-found, so its claim is treated as stale | lane CTO | MEM-D04 rule | 22:06:04Z | active | Free to touch `pe_worker.py` paths |
| MEM-D08 | 12-05 17:17 | Who audits and merges lane PRs? | Audits queue with the Governance auditor. Ready-to-merge goes to the master at CI green plus PASS at the same head, and the master merges. Lane brief text goes in PR bodies | master | D4 | 22:17:06Z | active | Every lane PR |
| MEM-D09 | 12-05 17:42 | Merge #1529 | Merged 5efb7e4c | master | D4 | CG#1529; 22:44:34Z | closed | Campaign sources on main |
| MEM-D10 | 12-05 17:55–17:56 | #1528 dequeued by the `test_hook_timing_ledger` flake | Diagnosis accepted as a product defect plus nondeterminism. Fix routed to the Governance CTO as a standalone PR (session_debt `hook-timing-rotate-stderr-flake`). #1528 re-enqueued at 3788534. Its audit PASSED | master | class 1 (hooks are not lane scope) | 22:55:55Z, 22:56:00Z | active (fix status UNKNOWN) | — |
| MEM-D11 | 12-05 18:03 | Merge #1528 | Merged 1fee7f8e. Run /ff; prepare packets and dry runs until the route file is allowed | master | D4 | CG#1528; 23:03:44Z | closed | PEC memory target exists |
| MEM-D12 | 12-06 09:25 | Route file | "Memory route file write approved" | operator | class 3 | operator-input 2026-12-06T14:25:02Z; relayed 14:25:13Z | active | Containers launched 09:27 |
| MEM-D13 | 12-06 09:32 | PEC-4: allow a writable `.l9` governance mount? | **Declined**: it would let a worker forge release and gate state. Alternative: `L9_UV_ENV_STATE_DIR` in `ensure_uv_environment.sh`; the unset default is byte-identical; C6 unchanged | master | class 1 (privilege widening) | 14:32:10Z | active | Mount precedent refused |
| MEM-D14 | 12-06 09:33–09:35 | Who edits `ensure_uv_environment.sh`? | Governance CTO, lane UVS-1, with the CTO's diff verbatim. The lane keeps its wiring local until UVS-1 merges, so CI does not see a red test | master | class 1 | 14:33:44Z, 14:35:12Z | closed (UVS-1 #1542 merged) | PEC-4 sequencing |
| MEM-D15 | 12-06 09:36 | Benefit-elsewhere: add a retrieve-before-work step | Sent to the Compiler CTO for all compiler and GDR lanes, and to the next .github launch prompt. The hook requirement is filed as an issue; do not edit hooks | master | class 1 | 14:36:26Z | active; partly superseded by MEM-D58 for the hook route | Compiler CTO reported "no PEC use" (msgs-compiler L383), so benefit-elsewhere is UNKNOWN |
| MEM-D16 | 12-06 09:36 | Hook wiring requirement | Filed as CG issue #1541: advisory, degrades silently; `record_reuse` stays agent-lane per ADR-108 | lane CTO | MEM-D15 | 14:36:50Z | superseded by MEM-D58 | — |
| MEM-D17 | 12-06 09:43 | #1539/#1540 audit | Queued. Do not push until the verdicts | master | MEM-D08 | 14:43:28Z | closed | — |
| MEM-D18 | 12-06 10:09 | UVS-1 merged | Merge main into the PEC-4 branch, show the test green, run a live run past bootstrap, `make pr` | master | MEM-D14 | 15:09:48Z | closed (#1543) | — |
| MEM-D19 | 12-06 10:18 | PEC-5: isolate fails on the read-only clone; options A, B or C | **Option B approved** and routed to the Governance CTO as PEC-5. Option A rejected: a writable authority copy defeats C6. Record it to memory | master | class 1 (`run_campaign.py` is outside scope) | 15:18:28Z | closed (#1544 merged) | Memory record 937a984f |
| MEM-D20 | 12-06 10:58 | PEC-5 merged | Re-run step 8. #1539/#1540/#1543 may be used via `CONFIG=` | master | — | 15:58:20Z | closed | Containers executing 11:10 |
| MEM-D21 | 12-06 11:10 | cwd-dependent test failure | Routed to the Governance CTO as CWD-1. Debt marked routed. Worker output to the memory repo goes through `make pr` and independent audit before the master merges | master | class 1 | 16:10:41Z | closed (#1549 merged) | Memory-repo merge path |
| MEM-D22 | 12-06 11:16 | PEC-7: worker env lacks `exec_env` | Routed to the Governance CTO with the CTO's fix. The container-wide PATH workaround is rejected. Record it to memory | master | class 1 (#1503 file) | 16:16:47Z | closed (#1547 merged) | Re-runs wait on PEC-7 |
| MEM-D23 | 12-06 11:21 | PEC-8: keep all-or-nothing batch commit? | Keep it (peer revisions are atomic) | master | PE campaign law | 16:21:06Z | superseded by MEM-D24 | — |
| MEM-D24 | 12-06 11:21 | PEC-8 reversal | The Governance CTO found that sibling commits are intended, so this is a defect and lane PEC-8 opens | master | evidence | 16:21:58Z | superseded by MEM-D25 | — |
| MEM-D25 | 12-06 11:23 | PEC-8 retraction | Stood down: cb730ed was integrated in the run's program worktree. Doc and receipt-path fix approved as an in-scope lane. Cherry-pick only if byte-identical. The no-agent-supersede gap is a real M1 finding: put it on the operator's list; do not widen grants | master | lane scope; ADR-007 | 16:23:11Z, 16:23:17Z | active | M-PEC9 #1548. Gap later decided by MEM-D57 |
| MEM-D26 | 12-06 11:36 | Push to #1543 while its state is "unknown"? | No. The queue handles a PR that is behind. Merge main only on a real conflict, then re-audit | master | stack-safe merge practice | 16:36:16Z | closed | — |
| MEM-D27 | 12-06 11:44 | #1546/#1548 PASS; #1545 FAIL; #1547 FAIL | Merge #1546 and #1548. For #1545: apply the auditor patch byte-for-byte; the predicate becomes "smallest task id == FIRST_TASK_ID" | master | D4; L9-AUDIT-001 | 16:44:50Z | closed | — |
| MEM-D28 | 12-06 12:10 | #1547 and #1545 PASS | Both enter the queue. After #1547 merges, re-run all three; search memory before any debugging | master | D4 | 17:10:44Z | closed | — |
| MEM-D29 | 12-06 12:11 | `memory.record_reuse` refused by the host classifier | Not retried and not routed around. Added to the operator list as an M1/M6 measurement gap | lane CTO | rule: never route around the classifier | 17:11:37Z | open (owner packet, §8) | The benefit-elsewhere loop cannot be measured on this surface |
| MEM-D30 | 12-06 12:30 | "Elaborate on what's blocking memory work or what needs a decision there" | Operator request for blockers | operator | — | operator-input 2026-12-06T17:30:52Z | closed | — |
| MEM-D31 | 12-06 12:35 | #274 audit focus | Queued: external consumers of `QUARANTINED`, M6 red/green proof, M5 advisory-only, PG-DSN skip baseline | master | MEM-D21 | 17:35:45Z | closed (PASS 17:23) | — |
| MEM-D32 | 12-06 12:36 | #274 C408 lint fix: who fixes it? | **Option (3)**: a pool agent under the lane, not the CTO. Exact checks set. (a) approved: ruff in the target, ruff on changed paths, regression check | master | binding gate | 17:36:33Z | active | Lint-fix containers |
| MEM-D33 | 12-06 12:40 | Worker lint defects in general | **Standing ruling**: a pool agent fixes them, with no wait for #1550. ISC004 must be classified per site (missing comma vs intended). Run `ruff format`, then check, then `make pr`, then audit | master | — | 17:40:13Z | active | All later lint defects |
| MEM-D34 | 12-06 12:40 | Does #1550 make lint run by default? | It must be the target default before audit | master | — | 17:40:13Z, 17:42:40Z | closed (registry `TARGET_VALIDATION_DEFAULTS.yaml`) | — |
| MEM-D35 | 12-06 12:42 | Using PEC containers as "pool coding agents" | Accepted. The worker must report a per-site ISC004 table, and the CTO reviews it | master | lcto-pec mode | 17:42:40Z | active | — |
| MEM-D36 | 12-06 12:44 | NATIVE TASK-003: (a) or (b)? RUF059? | State it in the PR body. If (b), record an open finding and do not call the task closed. Confirm RUF059 hides no assertion | master | rule 95 | 17:44:52Z | active | — |
| MEM-D37 | 12-06 12:49 | ISC004 classification | All 7 sites are intended concatenation; the fix is parentheses only | lane CTO | MEM-D33 | 17:49:33Z | active | — |
| MEM-D38 | 12-06 12:56 | Runner-kill orphan container | Record it with session_debt now (owner lane M, evidence bem530g8t); fix it in a follow-up lane. Holding workers is correct | master | rule 42 | 17:56:00Z | active | `pec-runner-kill-orphans-container`, fixed by #1552 (open) |
| MEM-D39 | 12-06 12:59 | TASK-003 classification; RUF059 | (b): `add_memory` declares no `reference_time`. Open finding `memory-reference-time-dropped-at-transport` (owner lane M). RUF059 fix is `assert tool == "add_memory"` | lane CTO | MEM-D36 | 17:59:11Z | open | Native PR body |
| MEM-D40 | 12-06 13:10 | #1551 branch-name fallback | Must fail closed with a CampaignError for anything that is not hex and not a sentinel | master | anti-silent-fallback | 18:10:56Z | closed (#1551 b1521a11, then 47a35131) | — |
| MEM-D41 | 12-06 13:21 | Three AUDIT FAILs (#1550, #1551, #1552) | Apply patches byte-for-byte. #1550: decide on what a scope can match. #1551: refuse before side effects. #1552: hold signals in teardown. **SIGINT ruling**: Ctrl-C also stops the container, records "interrupted", re-raises KeyboardInterrupt. Order #1550 → #1551 → #1553 → #1552 | master | L9-AUDIT-001 | 18:21:05Z | active (#1552 still open) | — |
| MEM-D42 | 12-06 13:29 | #1550 `format --check` only on exact paths (13 files on memory main drift) | Accepted, on condition that the drift is recorded as session_debt (memory repo, lane M) and fixed later with a pure `ruff format` PR plus a CI step | master | — | 18:29:05Z | active | `memory-main-format-drift` open |
| MEM-D43 | 12-06 14:00 | Memory architecture direction | Hosted c1 Memory is the exclusive agent-memory destination. "No consumer may establish an alternative agent-memory store." "Memory hooks remain dormant." "There must be one Memory destination, not a preferred destination with fallback authorities." | operator | CG-ARC-01 rev 3.2 | operator-input 2026-12-06T19:00:52Z | active | Census RM-3, F1, F2, F6, F8 |
| MEM-D44 | 12-06 14:28 | #1550/#1551 PASS; #1552 FAIL (unbounded teardown); #1553 FAIL (missing directives) | Merge #1550 and #1551. #1552: bounded `docker stop` plus a hung-docker test. #1553: explicit per-task directives that name the forbidden alternatives | master | D4 | 19:28:47Z | partly closed; #1552/#1553 open | Lint reruns gated on #1553 |
| MEM-D45 | 12-06 14:42 / 14:53 | Merge #1550 and #1551 | Merged 97fb7d6d and 59302a88 | master | D4 | CG#1550, CG#1551 | closed | Main 59302a88 is the current Cursor-Governance coordinate |
| MEM-D46 | 12-06 15:03 | Relaunch the lint-fixes | Relaunched from main 59302a8 before #1553 merged. Intel succeeded (ad3c75e, pushed to #274). Activation and Native were refused at arm, which exposed PEC-12 (#1554). Admission evidence still binds the target HEAD: flagged as cosmetic, not changed | lane CTO | MEM-D32/D33 | 20:03:24Z | active | Deviates from MEM-D44's "as soon as #1553 passes". Not ruled on: UNKNOWN |
| MEM-D47 | 12-06 15:03 | Scratch branch pec-combined-run | Leave it for a human to prune; do not delete it | lane CTO | rule 54 | 20:03:24Z | open | — |
| MEM-D48 | 12-06 16:28 | G0 census directive | Read-only, G0 only. No memory writes beyond PEC, no hooks, no c1 SSH or SQL. Fixed point: the c1 PostgreSQL service is exclusive; hooks dormant | master (operator-approved) | CG-ARC-01 rev 3.2 | 21:28:51Z | closed (delivered) | Census sha256 bac179ed…a7d8 |
| MEM-D49 | 12-06 16:42 | Census routing | Send all chunks to assessor session_01FYrDGZkHcvjgANpYL5TGsc as well | master | independent assessment | 21:42:37Z | closed | — |
| MEM-D50 | 12-06 16:46 | Census corrections | ADR-108 is the hook-principal ADR, status Proposed; no ADR owns `record_reuse`. Witness labels reversed: af1e6aa4 is the original, 002b342f the correction | lane CTO | evidence | 21:46:49Z; receipt `author_premise_corrections` | active | MD1, MD2 |
| MEM-D51 | 12-06 16:56 | Operator report preferences | "i want the time ONLY reported in EST"; "i do NOT want to be updated on what the auditor is doing… more updates that tell me what was merged and what blocks merges" | operator | — | operator-input 2026-12-06T21:56:32Z | active | Applied in MEM-D56 |
| MEM-D52 | 12-06 17:06 | G0 Memory decisions | Settled: MD1, MD5, MD6, cD3, cD7–cD12. Evidence-determined: MD2/cD1, cD2, cD4, cD6. MD4 needs authorization (the assessor recommends no). OPEN-1 = MD3/cD5 vocabulary | assessor | R07 | `G0/assessment.yaml` | active | MEM-D55, MEM-D57 |
| MEM-D53 | 12-06 17:09 | Operator wants a second auditor | Routed to the master: the lane CTO's mode forbids launching auditors | lane CTO | lcto-pec mode | 22:09:48Z | superseded by MEM-D54 | — |
| MEM-D54 | 12-06 17:15 | Second auditor | **AUDITOR 2 launched** (session_01FYrDGWCWaiRS3FWd9BCdyg). Queue: #1554 → #274 → #1553 → #1552. The assessor keeps the census. Sweep the pool | master | operator request | 22:15:14Z | active | Verdicts at 17:18–17:25 |
| MEM-D55 | 12-06 17:16 | OPEN-1 correction vocabulary | **Memory-domain semantics, not an operator decision.** Typed reason false, obsolete or contested. false and obsolete retire via supersede and maintenance; contested keeps both records with a ranking penalty. Record it as a Memory ADR proposal, read-only | master | settled architecture; assessment | 22:16:33Z | active | ADR-109 proposal |
| MEM-D56 | 12-06 17:19 | Standing "decide downstream" | Resolve within authority. Escalate only class 1, 2 or 3, and name the class. Report only merges, ready-to-merge and escalations | master | operator requirement (MEM-D51) | 22:19:07Z | active | All lane reporting |
| MEM-D57 | 12-06 17:16 | MD4: do agent principals get MAINTAIN? | **No change**, per the ADR-007 amendment. No authorization needed | master | assessment | 22:16:33Z; assessment `master_disposition` | active | Closes the operator-list item from MEM-D25 |
| MEM-D58 | 12-06 ~17:06 | #1541 retrieve-before-work automatic hook | **Rejected** (hooks stay dormant) | assessor / master (G0 settled D-04) | D12 | `G0/assessment.yaml` D-04 | active | #1541 is still open live |
| MEM-D59 | 12-06 17:17 | ADR-109 proposal | **Accepted as G0 output; keep it in the workspace; do not land it.** Implementing it waits for the next execution authorization. GAP-C2 stays open and goes into the transplant register | master | MEM-D55 | 22:17:10Z, 22:17:18Z | active | Not in the memory repo |
| MEM-D60 | 12-06 17:18 | #1554 audit | AUDIT PASS @67e21967 (AUDITOR 2) | auditor | L9-AUDIT-001 | CG#1554 comment | active | Ready to merge |
| MEM-D61 | 12-06 17:23 | #274 audit | AUDIT PASS @ad3c75e (AUDITOR 2) | auditor | L9-AUDIT-001 | mem#274 comment | active | Ready to merge |
| MEM-D62 | 12-06 17:24 / 17:25 | #1553 and #1552 at AUDITOR 2 | First posted PASS, **withdrawn to FAIL**, concurring with the first auditor | auditor | L9-AUDIT-001 | CG#1553, CG#1552 comments | active | Fixes owed (§4) |
| MEM-D63 | 12-06 17:29 | Campaign continuation | "All automatic Memory hooks remain disabled. The existing PostgreSQL-backed l9-graphiti-memory service on c1 remains the exclusive agent-memory destination." | operator | D12 | operator-input 2026-12-06T22:29:02Z | active | Standing constraints |
| MEM-D64 | 12-06 17:39 / 17:40 | Memory admission (OD-D8) | "Verify existing deployment admission; prepare any missing evidence. Do not fabricate or automatically grant admission. Hooks remain disabled." Relay: no c1 SSH; never infer admission from deployment; proceed autonomously on evidence, candidates, tests and reviewed PRs; final admission as one owner packet | operator, then master relay | OD-D8 | operator-input 2026-12-06T22:39:19Z; 22:40:19Z | active | MEM-D65 |
| MEM-D65 | 12-06 17:47 | Hosted `service_admitted` | CTO-QUESTION: `service_admitted` is MISSING for memory-hosted-service@1. CI evidence says c1 runs 3.4.5 (source e2784039, image digest fa2124e4…, l9-deploy receipt 310997ab PASS 2026-12-03 19:09 EST). Ladder below. Candidate prepared as CANDIDATE_NOT_ADMITTED | lane CTO | OD-D8; class 3 | master relay (late entry) | open | MEM-D66 |
| MEM-D66 | 12-06 ~17:55 | Who admits; how are proofs collected? | **(a)** The grantor is the target-class authority (.github `semantics/product_kinds.yaml` hosted_service_admission; `authority_model.yaml` product_admission_authority). None is delegated, so it is the operator. The record is `admission_rules.global_requirements`. **(b)** Deployed proofs need production access, so they go in the owner packet. **(c)** Hold 3.4.5 as DEPLOYED-BUT-UNADMITTED; recommend admission once the proofs bind the exact tuple. Fix the stale "hosted still runs 3.0.0" and REMAINING_PRODUCTION_PROOF L28 lines through a normal PR | master | class 3; D12 owner-packet reservation | master relay (late entry) | active | §8, §9 |
| MEM-D68 | 12-06 17:56 | Admission candidate and stale-line fix | CTO-STATUS. Candidate `.l9/cto-mode/d8/memory-hosted-service-admission-candidate.yaml` (sha256 7e05a33067007cb1193098a1625f5621d12208311c019cd65978d7a6fbea13ee, schema draft/v2): CANDIDATE_NOT_ADMITTED, holds DEPLOYED_BUT_UNADMITTED; authority = operator; decision record ABSENT; degraded_or_current UNKNOWN. PEC lane `scu-2026-12-m-evidence-correction` running: it appends a CI-evidence correction to the 3.4.5 receipt and fixes the REMAINING_PRODUCTION_PROOF Scope sentence. Validation: test_release_admission, test_release_receipt_check, test_remaining_proof_classification. Audit follows once both PRs are up | lane CTO | MEM-D66; OD-D8 | master relay (late entry) | active | owner packet (§8); §9 item 5 |
| MEM-D67 | 12-06 17:48 | Docker: add gh and gitleaks to the PEC worker image | **PENDING** (D15, recommended A). The Governance CTO was told to leave the Dockerfile alone with no workaround (master 17:15) | operator (pending) | rule 93; class 3 | decisions.json D15; msgs-cursor-governance 22:15:17Z | open | PEC workers cannot run CI triage or secret scanning in-container |

The MEM-D65 state ladder:

| State | Status |
|---|---|
| deployed | evidenced |
| release_identity_bound | evidenced |
| runtime_identity_bound | UNKNOWN |
| authentication_enforced | UNKNOWN |
| health_ready | PARTIAL |
| service_admitted | MISSING |

How the global decisions apply here:
- **D2** (configured model for all), **D4** (merge authority), **D6** (.github read-only), **D8** (lane creation) and **D12** (hooks off; owner-packet reservations) apply directly.
- **D11** (no self-authorization) and **D15** (Docker, pending) apply too.
- **D9, D10, D13 and D14** do not concern this lane.

## 6. Cross-lane dependencies

**Governance CTO (session_01FYrDGW2Q8cMDHfRpVvLxCH):**
- Owns `ops/scripts`, hooks, `ops/memory` and the envelopes.
- Delivered UVS-1, PEC-5, PEC-7 and CWD-1.
- Owns the hook-timing flake (status UNKNOWN).
- Owns the PEC executor-gaps PR-X; the toolchain-image part is gated on D15.
- The `venv_ready.py` in-container reader requirement (12-06 09:33) went to UVS-1. Whether it was covered: UNKNOWN.

**Compiler CTO:**
- Got the retrieve-before-work step (MEM-D15).
- Reported no PEC use in compiler or GDR lanes. Benefit-elsewhere evidence from that lane: UNKNOWN.

**Foundation (.github, operator-started):**
- The retrieve step was to go into the next .github launch prompt. Whether it did: UNKNOWN.
- The admission authority for memory-hosted-service@1 sits in .github semantics (MEM-D66).

**Hooks owner:** CG issue #1541, rejected under G0 D-04.

**G0 / CG-ARC-01 (master plus assessor):**
- Census items in the transplant register: G2M-01…12 and M2G-01…06.
- Contradictions handed to governance: continuation supersession (CANONICAL_LAW §8.12 item 6 vs memory ADR-007), and phase-lock repository gating (memory `memory_guard` vs §8.1). Census deltas cD9 and cD11; MD6 is settled.

**Open PRs #1502/#1503 (stale campaign):** hands-off. merge-tree decides any overlap.

**l9-deploy (external):** live deployment evidence (MD7, OD-D8). Production proofs go in the owner packet.

## 7. Open blockers, risks and UNKNOWNs

**Blockers:**
- **CG#1554 (PEC-12):** PASS, awaiting the master's merge. It gates the Activation and Native lint-fix reruns.
- **mem#274:** PASS, awaiting the master's merge.
- **CG#1553:** AUDIT FAIL. Per-task directives are missing and `noqa` is not forbidden.
- **CG#1552:** AUDIT FAIL. Teardown is unbounded while signals are held at SIG_IGN.
- **D15 (pending operator):** PEC worker image lacks gh and gitleaks.
- **`memory.record_reuse` refused by the host classifier (MEM-D29):** the benefit-elsewhere measurement loop is broken on this surface.
- **Hosted admission:** `service_admitted` is MISSING for memory 3.4.5. It is held DEPLOYED-BUT-UNADMITTED (MEM-D65/D66), and the deployed proofs need production access (owner packet).

**Risks:**
- MEM-D46: lint-fix reruns were launched before #1553 passed audit. The Intel output (ad3c75e) was nevertheless audited PASS in #274.
- `memory-reference-time-dropped-at-transport`: asserted event time is lost at the Graphiti transport.
- `memory-main-format-drift`: 13 files on memory main fail `ruff format --check`.
- Admission evidence binds the target checkout HEAD, not the declared revision (MEM-D46).
- Two operator-list M1 gaps: no agent-lane supersede (decided "no change", MEM-D57), and `record_reuse` refusal (open).

**Census findings (proposed, not executed):**
- F1: the memory-repo session-end hook writes `memory-bank` on canonical failure.
- F2 and F8: the package defaults are SQLite, bearer auth and a local principal.
- F5: runtime source revision and digest are not reported.
- F6: `/readyz` returns 200 on SQLite.
- RM-1…RM-5.
- GAP-R1…R9 and GAP-C1…C6. GAP-C2 (correction evidence) stays open.

**UNKNOWNs:**
- Runtime identity and authentication enforcement on the live service (MEM-D65 ladder).
- Live grant maps.
- Whether the live service runs the guarded image entrypoint.
- MD7.
- U-01…U-06.
- Whether ADR-108 has been accepted.
- AUDITOR 2's current activity after 17:25 EST.
- Whether the Graphiti projection still materializes in under about 43 minutes (one observation, 12-06 10:19).

## 8. Reserved for the operator owner packet

- **Production Memory hook activation:** D12; operator direction `reserved_for_applicable_authority`.
- **Hosted-service admission of memory 3.4.5 for memory-hosted-service@1:**
  - The grantor is the operator (MEM-D66a).
  - The packet carries the candidate `.l9/cto-mode/d8/memory-hosted-service-admission-candidate.yaml` (sha256 7e05a330…13ee, schema draft/v2, CANDIDATE_NOT_ADMITTED, held DEPLOYED_BUT_UNADMITTED; decision record ABSENT; degraded_or_current UNKNOWN) and the state ladder (MEM-D65, MEM-D68).
  - Deployed proofs to collect with production access: readyz, a 401 and an authenticated write, PostgreSQL persistence, backup and restore, and the wheel digest.
  - The master recommends admission once the proofs bind the exact tuple: 3.4.5, source e2784039, digest fa2124e4….
- **D15:** "APPROVED: PEC image gh+gitleaks", or decline.
- **`record_reuse` on this surface:** whether the operator allows `memory.record_reuse` here, or reuse is recorded another way (MEM-D29).
- **Material authorization-policy changes:** none are proposed. MD4 stays as it is (MEM-D57).
- **MD7 live evidence:** admitted release tuple, entrypoint in use, store binding, grant maps (operator / l9-deploy).
- **MD5:** whether "exclusive PostgreSQL" becomes a package property or stays carrier-only. The census names the owner "operator + memory". The assessment lists it as settled; the exact settled text is UNKNOWN.

## 9. Next actions (owner, trigger)

1. **Master:** merge CG#1554 @67e21967 and mem#274 @ad3c75e with `stack_safe_merge.py` at the exact head. Trigger: now (PASS plus CI).
2. **Lane CTO:** remediate CG#1553 per MEM-D44 and the auditor patch, then request re-audit (AUDITOR 2). Trigger: now.
3. **Lane CTO:** remediate CG#1552 with bounded teardown and the auditor patch e784e76f…, then request re-audit. Trigger: now.
4. **Lane CTO:** rerun the Activation (99c675f) and Native (bc30a14) lint-fix containers. Verify each run binds its declared revision. Re-run ruff and the fast suite. Publish two memory PRs through `make pr`; the Native body states TASK-003 (b). Request audit. Trigger: #1554 on main; #1553 PASS.
5. **Lane CTO:** finish PEC lane `scu-2026-12-m-evidence-correction` (MEM-D68): the 3.4.5 receipt CI-evidence correction and the REMAINING_PRODUCTION_PROOF Scope sentence. It replaces the stale "hosted still runs 3.0.0" line (MEM-D66). Publish both PRs through `make pr`, then request audit. Trigger: the run verifies.
6. **Lane CTO:** close session_debt `pec-runner-kill-orphans-container` with merge evidence. Trigger: #1552 merged.
7. **Lane CTO:** a small lane for `memory-main-format-drift`: a pure `ruff format` PR plus a CI format check. Trigger: after the package PRs.
8. **Master / operator:** assemble the owner packet (§8). Trigger: OD-D8 evidence complete.
9. **Lane CTO:** M7 convergence and the measured assessment. Trigger: the Activation, Native and Intel PRs merged.
10. **Lane CTO:** ADR-109 implementation. Trigger: the next execution authorization only.

## 10. Roadmap alignment

The roadmap is Quantum-L9/.github PR #308 @271e7d84, `docs/roadmap/12-05-26/01-activating-the-semantic-foundation.md`. Memory appears there as "Preserve (qualified) transferable experience" (§5, §15.2), and in §9 / §9.1, "The over-the-air learning loop is already governed upstream": retention, later consumption, behavioural consequence, strategic assessment. Its example is "an agent discovers a recurring CI mistake… delivered to another already-running agent… subsequent behavior changed… That is materially more valuable evidence than a successful Memory write." The Foundation/compiler campaign doc lists "Memory consumption evidence — establish later use of institutional experience".

| Roadmap / lane id | Intended | Actual (evidence) | Gap | Next |
|---|---|---|---|---|
| §9 learning loop / M1 learn-once | lessons retained and qualified | 8 lane records in `cursor-governance` (tag pec-container): 46c26afe, dffe48c6, 5d51c17d, 937a984f, af1e6aa4, 002b342f and others. Retrieved from canonical storage without waiting on the graph | qualification and correction lifecycle (GAP-C1…C4) | ADR-109 after authorization |
| §9 later consumption / M1 benefit-elsewhere (first milestone) | another agent benefits with no relay | the CTO's own pre-rerun search changed behaviour twice (receipt b7d4bd34). No cross-lane consumer is evidenced; the Compiler lane reports no PEC use | not met; `record_reuse` refused | owner-packet item (MEM-D29) |
| §12 / M6 Strategic Value linkage | receipts linked to signal and SV semantics | M6 found `RECORDED` hid `QUARANTINED`; fixed in mem#274 (PASS) | five-claim split (GAP-R5, cD1) | memory ADR per cD1 |
| M0 live baseline | revision-bound classification | verified (37f1ff1; 643-line classification) | held unpublished | item 4 in §9 |
| M2–M4 native-first | fidelity, census, successor | worker output bc30a14 etc. Materialization observed in under about 43 minutes | `reference_time` dropped at transport | upstream or native add_episode path |
| M5 graph discovery | advisory recipes | in mem#274 | — | merge |
| M7 convergence | commission increments | not started | all of it | after the packages |
| PEC self-repair (D8) | PEC improved while workers progress | 12 repair lanes; 10 merged, 2 failing audit (§4) | #1552, #1553, D15 | §9 |
| OD-D8 Memory admission | verify existing admission | `service_admitted` MISSING; candidate prepared | production proofs | owner packet |

## 11. How to resume (successor CTO runbook)

1. **Re-verify first, because the state moves.** Use `gh api --method GET` (REST) for the heads and states of CG#1552, #1553, #1554 and mem#274, for main of both repos, and for every audit comment at the current head. Read `cto_campaign.py tick` and `decisions.json`; D15 may have been answered.
2. **Message the lane CTO** session_01FYrDGZHGum2Z11gbqJjW8n with `send_message`.
   - If it is dead, relaunch a /lcto-pec sub-CTO with `cto_mode.py launch-spec` (`Brief-Kind` = the lcto-pec sub-CTO brief) using this file and [M-BRIEF](../lanes/M-BRIEF.md).
   - Re-grant `cto_paths` (§2) in its `.l9/cto-mode/campaign.json` under D8. The classifier refuses self-grants.
3. **Auditors:** AUDITOR 2 is session_01FYrDGWCWaiRS3FWd9BCdyg, and the Governance auditor is session_01FYrDGZkHcvjgANpYL5TGsc. A verdict is valid only in the form `AUDIT PASS <owner>/<repo>#<n>@<sha>` (or FAIL) from `audit_verdict.py`, at the exact head. An auditor's failing test arrives as a format-patch. Apply it with `git am`, unchanged, and verify its sha256.
4. **Merge** only CI green plus PASS at the same head, with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo <o/r> --pr <n> --head-sha <sha> --run`.
5. **Publish** with `PR_REMEDIATE=0 make pr`, one PR per repair. Watch PRs with `subscribe_pr_activity`.
6. **Record decisions** with `cto_campaign.py decide`.
7. **PEC runs:**
   - `make -f ops/make/program-execution.mk pec-container CAMPAIGN=<source> WS=<memory worktree>`. 4 workers per container (`max_active_dispatches: 4`).
   - Search memory first: namespace `cursor-governance`, tag `pec-container`.
   - Commits land on `campaign/<id>` in the run's program worktree, never in WS.
8. **Check-in cadence:** 7 minutes (`campaign.json` `checkin.cadence_min`). Report to the master only merges, ready-to-merge reports, and class 1, 2 or 3 escalations (MEM-D56).
9. **Never:**
   - edit lcto-pec mode, hooks, `ops/memory`, `ops/scripts`, Docker files or #1502/#1503 files;
   - touch C1;
   - activate a hook;
   - land ADR-109 without authorization;
   - infer admission from deployment.

## 12. Operator intent (verbatim extracts)

- 2026-12-05 16:56 EST: "CTO-pec must repair pec itself as failures are identified improving pec without changing cto-pec while its coding agents make progress on https://github.com/Quantum-L9/l9-graphiti-memory"
- 2026-12-06 09:25 EST: "Memory route file write approved"
- 2026-12-06 14:00 EST: "There must be one Memory destination, not a preferred destination with fallback authorities." / "Memory hooks remain dormant."
- 2026-12-06 16:56 EST: "i want the time ONLY reported in EST" / "more updates that tell me what was merged and what blocks merges"
- 2026-12-06 17:29 EST: "All automatic Memory hooks remain disabled. The existing PostgreSQL-backed l9-graphiti-memory service on c1 remains the exclusive agent-memory destination." / "Apply existing bounded decision autonomy and resolve implementation choices without repeatedly escalating them to me."
- 2026-12-06 17:39 EST: "D8 — Memory admission: Verify existing deployment admission; prepare any missing evidence. Do not fabricate or automatically grant admission. Hooks remain disabled."
- 2026-12-06 17:51 EST: "you will not own these indefinitely — the briefs you publish must be able to stand as independent campaign handoffs" (as relayed in the master's amendment)

## 13. Glossary

- **PEC:** Program Execution in containers. Container workers run campaign-source.v2 tasks.
- **/lcto-pec:** the sub-CTO mode whose workers are PEC containers. It launches no auditor.
- **M0–M7:** lane M work packages (§1).
- **M-activation / M-native / M-intel:** the three PEC campaign sources.
- **PEC-2…PEC-12:** numbered PEC failures and their repair lanes. PEC-8 was retracted.
- **M-PEC1, M-PEC9, M-PEC10, M-SPEC, M-SPEC2:** lane M repair and spec PRs.
- **UVS-1, PEC-5, PEC-7, CWD-1:** repairs routed to the Governance CTO.
- **C6:** PEC invariant: the run's governance clone and authority are read-only to the worker.
- **HX3:** worker exclusions. D8 lifts only the memory-lane exclusion, and only for this lane.
- **G0:** the CG-ARC-01 rev 3.2 census and assessment gate.
- **MD1–MD7:** census minimum remaining decisions.
- **OPEN-1:** the MD3/cD5 correction vocabulary, decided by MEM-D55.
- **cD1–cD12:** census minimum deltas, all proposed.
- **GAP-R / GAP-C:** reuse and correction gaps.
- **F1–F9:** failure-semantics findings.
- **RM:** residual meaning.
- **CX:** counterexamples.
- **G2M / M2G:** the transplant registers (Governance to Memory, and Memory to Governance).
- **OD-D8:** operator direction D8_memory_service (2026-12-06). It is not global D8.
- **ADR-007:** MAINTAIN is required to supersede.
- **ADR-108:** envelope-bound hook principal (Proposed).
- **ADR-109:** the typed-correction-reason proposal (held).
- **record_reuse:** the agent-lane reuse-observation operation. Hooks may not call it.
- **DEPLOYED-BUT-UNADMITTED:** the held state of memory 3.4.5 on c1 (MEM-D66).
