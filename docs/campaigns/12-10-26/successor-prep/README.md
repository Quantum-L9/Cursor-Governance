# Successor prep — Auditor and Planner (read-only inventory, 2026-12-10)

**Status:** preparation only. This lane implements nothing.

Foundation admission gates both successor implementations (operator constraint, 2026-12-10). This inventory exists so that implementation can start as soon as Foundation admits. It is a derived, non-authoritative document (L9-DERIVED-001): it records what exists and what the scope documents ask for, and it decides nothing.

| File | Content |
|---|---|
| [auditor-file-map.md](auditor-file-map.md) | Every Auditor artifact: path:line, disposition, admission dependency |
| [planner-file-map.md](planner-file-map.md) | The same for the Planner, Plan Keeper and planner bindings |
| this file | Admission coordinates, sequencing, Convergence §5 flags, gaps |

## 1. Inputs and coordinates

Repository and authority:
- Cursor-Governance is `828ee72ea58914cfb30fdc2a9d23b61f1957b2da`.
- The authority is `Quantum-L9/.github` at `55eb7aadb9b0e1ea39e67e8ad6a7cfc04fce20ed`, a deep checkout equal to its `origin/main`.
- This lane was governed by projection `l9.projection/coding-agent-execution@1`, admitted and current at bundle `acbd296b0714`. Its source classes are `l9.source/invariants@1`, `l9.source/contracts@1` and `l9.source/authority-model@1`.

Scope documents read:
- Auditor: [`../auditor-skill/01-…`](../auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md) (`AUD:`).
- Planner: [`../../12-10-25/planner-agent/01…05`](../../12-10-25/planner-agent/) (`P01:`…`P05:`).
- CTO protocol: [`../cto-protocol/01-…`](../cto-protocol/01-cto-protocol-vnext-technical-control-plane.md) (`CTO1:`) and [`../cto-protocol/02-…`](../cto-protocol/02-cto-protocol-specialist-integration.md) (`CTO2:`), including CTO2 §9 (:351-438) and §13 (:611-683).
- Convergence: [`../../convergence-qualification-activation/01-december-10-convergence-day.md`](../../convergence-qualification-activation/01-december-10-convergence-day.md) §5 (`CNV:213-266`).

## 2. Foundation admission coordinates

Every implementation step in the file maps names one of these coordinates, or "none". **Waits on** states the technical dependency only. The operator constraint still holds back all successor implementation until Foundation admits.

| Id | Coordinate | State in `.github` @`55eb7aa` |
|---|---|---|
| F-SUBJ | `ADMIT-SUBJECT v3.55.0 4ab86c409d815ff912b5c2d5ceb8bea290281dd2 sha256:d9de38a8f78cb4237fcdcbc0d8f750dfd39c4f93e971cb26d81c28e3f83b59e0`: the cumulative v3.49.0–v3.55.0 subject, recorded by ADR-046 once admitted | **Pending.** The owner-review packet is at `docs/candidates/v3.55.0-cumulative-admission/README.md:7-9`. `ADR-046` exists only as `ADR-046.proposed.md`. The last admitted release is v3.48.0 (`docs/semantic-foundation/v3.48.0/README.md:2`, ADR-045) |
| F-AUD-EXEC | `l9.projection/auditor-execution@2` (`successor_of` @1) | Pending inside F-SUBJ (`semantics/projection_profiles.yaml:3606`; `subject.json` lists it). Cursor-Governance binds @1 today |
| F-AUD-DCB | A PR Audit domain-consumer binding (AUD:114, CTO2:623) | **Absent.** `semantics/domain_consumer_bindings.yaml` has no pr-audit or auditor entry (ids :76-288), and F-SUBJ does not carry one |
| F-PLN-SV2 | `l9.projection/strategic-planner-value@2` + `l9.compose/strategic-planner-value@2` | Pending inside F-SUBJ (`projection_profiles.yaml:3658`; `composition_profiles.yaml:480`) |
| F-PLN-DCB | `l9.domain-consumer-binding/strategic-planner@2` (P04:297), plus `…/chatgpt@1` if required (P04:1176-1180, P05:210) | **Absent**, and not in F-SUBJ. `strategic-planner@1` exists but is blocked (`domain_consumer_bindings.yaml:133-166`: `repository_ref` and `entrypoint` unresolved, `blocks: binding_activation`) |

Already admitted and reusable without waiting: `auditor-execution@1` (v3.46.0, ADR-043), `strategic-planning-context@2` (v3.35.0, ADR-032), and the six domain profiles planner mode loads.

## 3. Sequencing

Steps are in dependency order. **Start** means the step can begin once its coordinate is admitted, or needs only the earlier steps listed.

### 3.1 Auditor

| # | Step (scope source) | Files (see map) | Waits on | Needs |
|---|---|---|---|---|
| A1 | Transitive commission chain operator → Master CTO → sub-CTO → Auditor. Extends the launch record and `commission_event_reason`; adds no registry (CTO1:164-200, CTO1:477) | `session_role.py`, `cto_mode.py`, `cto-mode/MODE.yaml:460-475` | none | — |
| A2 | Rebind auditor execution to the successor; keep the G1 protection (AUD:90-104) | `auditor_mode.py`, `auditor-mode/MODE.yaml`, `authority-bindings/auditor-execution.yaml`, `generated/governance/auditor_execution/`, `commands/auditor.md` | F-SUBJ → F-AUD-EXEC | — |
| A3 | Migrate pr-audit to the domain-consumer binding (AUD:112-148) | `CANONICAL_AUTHORITY_BINDING.yaml`, `verify_canonical_authority.py`, `generated/governance/pr_audit/` | F-AUD-DCB (**no coordinate exists**) | A2 |
| A4 | Complete the swarm-auditor lifecycle Bind…Conclude; keep deep-audit and the read-only census (AUD:150-244) | `SKILL.md`, `swarm-auditor-profile.md`, `swarm_audit.py` | none for Discover…Conclude; Bind needs A2/A3 | A2 |
| A5 | Auditor-owned stacked verification PR; publishable while red, never merge-ready (AUD:246-314) | `first_publication_gate.py:2003-2071`, `session_role.py` | none | A1 |
| A6 | Criterion protection across branches and PRs (AUD:316-334) | `session_role.py:241-355`, `coding_agent_binding_gate.py` (auditor trailer) | none | A5 |
| A7 | Verified verdict and merge policy (AUD:336-408) | `audit_verdict.py`, `merge_policy.py`, `audit_verdict.schema.json` | none | A4, A5 |
| A8 | Slim the CTO and retire the legacy route: launch prompt, `one_pr_per_lane` exception, AUD-PATCH-ROUTE, patch-route tests, `lcto.md`; `/lcto` and `/lcto-pec` share it (AUD:410-473) | `cto-mode/MODE.yaml`, `cto_mode.py:380-413`, `coding_agent_binding_gate.py`, `validate_cto_grants.py`, `commands/lcto.md` | none | A2–A7 (AUD:412: last stage) |
| A9 | End-to-end CTO campaign and negative controls (AUD:502-585) | fixture repository | F-AUD-EXEC, F-AUD-DCB | A1–A8, and G-A4 closed |

### 3.2 Planner

These are P05's stages (P05:2145-2163). P05:2163 says they are logical stages of one cutover, not separate PRs.

| # | Step | Files (see map) | Waits on | Needs |
|---|---|---|---|---|
| P1 | Resolve and preserve the existing Planner source (`l9-strategic-plan`) | skill tree | none | — |
| P2 | Consume the admitted upstream successor | `planner-mode/MODE.yaml`, `commands/planner.md` | F-PLN-DCB (+ F-SUBJ for F-PLN-SV2) | P1 |
| P3 | Reuse the common producer and verifier: `BINDINGS` entry, `domain_bindings/strategic_planner/`, replay coverage | `produce_projection_bundle.py:130`, workflows | F-PLN-DCB | P2 |
| P4 | Skill binding and mode convergence | `SKILL.md`, integration declaration, `l9-consumer-binding.md`, `planner_mode.py` | F-PLN-DCB | P3 |
| P5 | Migrate historical SV consumption; retire the V1 fallback | `verify_sv_binding.py`, `strategic-value-admission-lock.json`, `strategic-value-admitted-binding.md` | F-PLN-SV2 | P4 |
| P6 | Package and verify distributions, including ChatGPT if required | existing packaging | `…/chatgpt@1` if required | P4 |
| P7 | Rehydrate the existing Plan | Plan Keeper (absent, G-P10) | UNKNOWN | P4 |
| P8 | Qualify inherited Memory | `references/l9-memory.md` | none (common Memory campaign) | P4 |
| P9 | Existing native communication | — | none | P6 |
| P10 | Integrated behavioural and operational acceptance | — | all of the above | P2–P9 |
| P11 | Retire superseded active paths (`strategic-planner@1` current use, V1 SV, blocker language) | — | none | P10 (P05:1708-1716) |

## 4. Steps that may add a primitive, telemetry or receipt family (against Convergence §5)

Convergence §5 (CNV:220-231) restricts new projection successors to correcting "a demonstrated consumption defect", defers new telemetry and receipt families, and prohibits new orchestration mechanisms. The steps below are flagged so the CTO can rule on each before implementation.

| Flag | Scope step | What is new | Against §5 |
|---|---|---|---|
| C5-1 | AUD D1 verdict evidence (AUD:353-370). The evidence transport itself needs validation (AUD:759) | Possibly a durable evidence record for "skill ran". AUD:368 says to reuse existing receipt semantics | Risk of a new receipt family (deferred). Must reuse existing receipts |
| C5-2 | AUD C3 publication ≠ readiness (AUD:296-314) | A "verification contribution" PR class that is publishable while red | In scope per the CNV:226 Auditor row. Must be a correction at the canonical owner, not a new gate |
| C5-3 | AUD:486 `swarm-audit.schema.json` "version as necessary", and `audit_verdict` lines for the verification PR and evidence (AUD:379-382) | Schema version bumps | Not a new family, but a new version. Needs proof of necessity |
| C5-4 | CTO1 §5 transitive commission chain (CTO1:180-200) | Chain verification across CTO levels | "New orchestration mechanisms: prohibited". Must extend the launch record and `session_role` only (CTO1:198 says the same) |
| C5-5 | CTO2 §9 common specialist launch envelope (CTO2:373-405) | `commission`/`specialist`/`assignment` envelope; proposed profile names | CTO2:377 calls it "not a new parallel assignment schema". It must be fields on the existing `launch-spec`, or it is prohibited |
| C5-6 | P04 `strategic-planner@2` and `chatgpt@1` (P04:297, P04:1176) | A new binding successor and a new host binding | A successor needs a demonstrated consumption defect. The candidate defect is `@1`'s unresolved `repository_ref`/`entrypoint`, which is not yet stated as such. `chatgpt@1` has no stated defect |
| C5-7 | P05:434-441 integration declaration; P05:375-397 `binding.lock.json` composition-blocker removal | New declaration file; a producer contract change | The declaration is optional per P05:2491. The lock change touches the shared producer |
| C5-8 | P05:1343-1367 ChatGPT distribution artifact | New distribution | "Existing packaging, no new format" (P05:1343). Flag only |
| C5-9 | P02 `working_plan_stewardship` mode (P02:33), `PLAN_GRAPH_PLACEMENT_INDEX.json` (P02:139), `authority_epoch` record (P02:187), status tokens (P02:101, :116, :187, :201), pack-closure validator (P02:66) | New mode, index, runtime record, token vocabulary, validator | **Conflicts** with §5 and with P04:2005-2033 / P05:2167-2201. P02 also targets `l9-planner-agent`, which P01/P05 demote |
| C5-10 | P03 schema `l9.planner-skill-proposed-regression-cases/v1` (P03:2-3) | New schema id | Status `PROPOSED_NOT_RUN`. Flag only |

Consistent with §5 and not flagged: AUD:729 (defers telemetry and receipt families), AUD:674-681 (no new skill, bootstrap or verifier), P05:2167-2201 and P05:516 (no new verifier, store or taxonomy).

## 5. Gaps and unknowns

### Shared

- **G-0 (F-SUBJ is not clean).** The packet's own gate verifier reports `status fail` with 4 gaps, all on the invariants closure of `auditor-execution@2` and `strategic-planner-value@2`. The packet attributes them to the verifier's missing `reference_closure` evaluator (`v3.55.0-cumulative-admission/README.md:259-262`). Whether admission waits for that fix is UNKNOWN.

### Auditor

- **G-A1 (target version).** AUD:100 asks to bind "the officially admitted successor of `l9.projection/auditor-execution@2`". The repository binds @1 (`auditor-execution.yaml:31`), and @2 is the pending successor. Whether the target is @2 or a not-yet-proposed @3 is UNKNOWN.
- **G-A2 (missing PR Audit domain binding).** No PR Audit domain-consumer binding exists upstream, and F-SUBJ carries none, so step A3 has no admission coordinate. The status of the current `pr-audit@1` is also inconsistent:
  - In `.github` it reads as a candidate: `v3.25.0/README.md:3` says CANDIDATE and ADR-022 says Candidate.
  - Cursor-Governance records an owner "Admit" for it (`CANONICAL_AUTHORITY_BINDING.yaml:100-111`).
- **G-A3 (MCP-seeded CTO, CNV-2).** `cto_mode.py:442` accepts any well-formed event uuid, so an MCP-seeded CTO's launch-spec succeeds. The failure only appears in the auditor: `session_role.py:588-590` returns "not typed by the operator", or `:646` returns "no get_event". `cto-mode/MODE.yaml:471-474` acknowledges this. CTO1 §5 asks for chain verification but does not say what the chain terminates in for an MCP-seeded root, beyond "actual operator authorization" (CTO1:193). The design is UNKNOWN.
- **G-A4 (no host attestation).** `session_role.py:914-933` `host_attestation` always returns `HOST_ATTESTATION_UNAVAILABLE` (CA-Q7). Every auditor contribution admission is therefore refused (`first_publication_gate.py:2066-2069`). No scope document addresses this, so A5 and A9 cannot pass end to end until it closes.
- **G-A5 (grant registry not named).** The `auditors` field in `validate_cto_grants.py` and `cto-grants.schema.json` belongs to AUD-PATCH-ROUTE, but AUD §8 does not name it. Its disposition in the census is UNKNOWN.

### Planner

- **G-P0 (brief path).** The brief named `docs/campaigns/planner-agent/`, which does not exist. The documents are in `docs/campaigns/12-10-25/planner-agent/`.
- **G-P1 (skill owner).** P02:33 and P02:154 say extend `l9-planner-agent` with no second Planner skill. P01:121-123 and P05:1698-1699 make `l9-strategic-plan` the sole owner. P02's reference filenames (P02:60-63) differ from P05:766-776.
- **G-P2 (consumer identity).** `@2` is to take the identity `l9-strategic-plan` (P01:167, P04:350), but RC-034 requires the predecessor identity `strategic-planner` (P04:303). That forces a validator change despite the freeze.
- **G-P3 (ChatGPT shape).** P01:174 treats ChatGPT as a field of the Planner binding; P04:1178 makes a separate `chatgpt@1`; P05:210 says only "if required".
- **G-P4 (conditional domains).** The `chatgpt@1` draft makes `contracts-conformance@2` and `identity-attribution@1` required (P04:1194-1199, :1243). P05:347 says not to make both universally mandatory.
- **G-P5 (technical-coordination).** P01:216 and :616 list it as a conditional projection. P04:63-70 and :369-374 exclude it from the binding.
- **G-P6 (authority pin).** P02:187 and P03:175 bind live `.github` main. P04:1876 and P05:205 require the exact admitted subject. This inventory follows P04/P05.
- **G-P7 (plan cadence).** P02:12 and :146 update the working ZIP every turn. P05:1126 says no Plan revision per conversation. The documents never reconcile the two.
- **G-P8 (readiness ladder).** The labels differ between P02:189 and P05:1005-1027, and P04:614 calls the ladder non-canonical.
- **G-P9 (integration declaration).** P05:1754 lists an "existing" declaration, P05:434 asks to create one, and P05:2491 calls it optional. It is absent today.
- **G-P10 (Plan Keeper).** There is no Plan Keeper implementation, CLI, store or test anywhere in the repository, only the consumer id `plan_keeper` and role text. P7 ("Rehydrate the existing Plan") and planner `plan_access` (MODE.yaml:104-120) depend on it. No scope document implements it.
- **G-P11 (admission beyond F-SUBJ).** `strategic-planner@2` and `chatgpt@1` are not in F-SUBJ. The planner cutover therefore needs a further `.github` admission after v3.55.0, and its release and ADR numbers must not be preassigned (P04:1869).
- **G-P12 (CTO commissioning).** The CTO protocol documents mention the Planner zero times. CTO2 §9 commissions only GAR, Coding Agent and Auditor (CTO2:361-367), so how a CTO commissions a Planner is undefined.
- **G-P13 (Convergence §5).** Convergence §5 names no Planner row. Whether the Planner cutover belongs to the convergence phase or waits is UNKNOWN, and is a CTO decision.

## 6. Evidence provenance

AUDIT HELPERS (operator decision 2026-12-08): four read-only helper subagents gathered evidence. I read the auditor scope document, CTO1 §5 and §13, CTO2 §9 and §13, and Convergence §5 and §11 myself. I also checked these coordinates directly:
- `session_role.py:466-488`, `:573-606`, `:642-656`, `:914-933`
- `cto_mode.py:420-462`
- `cto-mode/MODE.yaml:460-475`
- `produce_projection_bundle.py:130`
- the auditor and pr-audit bindings
- the F-SUBJ packet `:1-20`, `:255-265` and `subject.json`
- `domain_consumer_bindings.yaml` ids
- P05:200, :288, :434-436, :2145-2163; P02:33; P01:121-123

The following came from helpers and was spot-checked, not re-derived line by line:
- the remaining line ranges in the two file maps for `audit_verdict.py`, `merge_policy.py`, `coding_agent_binding_gate.py`, `first_publication_gate.py`, `swarm_role_gate.py`, `cto_campaign.py`, the planner mode files and the test counts;
- the P01–P05 citations not listed above;
- the authority-side admission states for profiles other than F-SUBJ.
