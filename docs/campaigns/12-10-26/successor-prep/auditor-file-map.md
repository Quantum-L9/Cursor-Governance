# Auditor successor — file map (read-only prep)

Scope document: [`../auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md`](../auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md) (cited as `AUD:<line>`).
Repository state: Cursor-Governance `828ee72e`; authority `Quantum-L9/.github` `55eb7aad`.
Admission coordinates (`F-*`) are defined in [README.md §2](README.md#2-foundation-admission-coordinates).

Each row gives the artifact as it exists today (path:line), the disposition the scope document asks for, and the admission coordinate the change waits on. "none" means the step does not need Foundation admission.

## 1. Mode, binding and projection consumption (Workstream A)

| Artifact (today) | What it is today | Scope disposition | Waits on |
|---|---|---|---|
| [`ops/autonomy/auditor_mode.py`](../../../../ops/autonomy/auditor_mode.py) :1-24, :134-153, :156-199 | `on\|off\|status`. Binds `auditor-execution@1` and `pr-audit@1`, and holds the verdict to its own profile (`held_to_its_profile` :121-131, the scu-2026-12 G1 false-green fix) | CHANGE: rebind to the admitted successor. Keep the G1 regression protection (AUD:97, AUD:104) | F-AUD-EXEC |
| [`governance/auditor-mode/MODE.yaml`](../../../../governance/auditor-mode/MODE.yaml) :54-71 (selection), :36 `depends_on_skill: false`, :52 `skill_presence_alone_activates: false` | Mode contract. It requires `auditor-execution@1` and `pr-audit@1` | CHANGE: bind the successor and declare the skill dependency (AUD:48, AUD:96, AUD:490) | F-AUD-EXEC, F-AUD-DCB |
| [`commands/auditor.md`](../../../../commands/auditor.md) :11, :23, :24-30 | `/auditor` entrypoint. It "invokes no skill" (:11) | CHANGE: activate the mode, then integrate the skill (AUD:47, AUD:98, AUD:489) | F-AUD-EXEC |
| [`governance/authority-bindings/auditor-execution.yaml`](../../../../governance/authority-bindings/auditor-execution.yaml) :31, :36-37, :72-75 | Binds `l9.projection/auditor-execution@1`, admitted at `acbd296` | CHANGE: rebind to the admitted successor (AUD:94, AUD:100) | F-AUD-EXEC |
| [`generated/governance/auditor_execution/`](../../../../generated/governance/auditor_execution/) (`bundle.lock.json` pins `acbd296`, `auditor-execution@1`) | Producer bundle, 3 projections | REGENERATE through the existing producer (AUD:95, AUD:488, AUD:500) | F-AUD-EXEC |
| [`skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`](../../../../skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml) :26-34, :74 | Binds the legacy `l9.projection/pr-audit@1` and `l9.compose/pr-audit@1`; delegates to the shared verifier | CHANGE: replace with the admitted PR Audit domain-consumer binding (AUD:50, AUD:114, AUD:483) | F-AUD-DCB (**absent upstream**, see README §5 G-A2) |
| [`generated/governance/pr_audit/`](../../../../generated/governance/pr_audit/) (`bundle.lock.json` pins `acbd296`) | Producer bundle, 13 projections | REGENERATE or retire, following the binding above | F-AUD-DCB |
| [`skills/l9-pr-audit/scripts/verify_canonical_authority.py`](../../../../skills/l9-pr-audit/scripts/verify_canonical_authority.py) | Thin adapter over the shared verifier | CHANGE: consume the shared domain verification. Add no new verifier (AUD:138, AUD:484) | F-AUD-DCB |
| [`skills/l9-coding-agent/scripts/verify_canonical_binding.py`](../../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py) | Shared consumer verifier and `resolve_admission` | REUSE (AUD:138, AUD:676) | none |
| [`ops/autonomy/projection_mode.py`](../../../../ops/autonomy/projection_mode.py) :134, :401-408, :714-718, :796-868 | Shared mode lifecycle, auditor prompt renderer, authority resolution | REUSE | none |

## 2. PR Audit skill (Workstreams B and D)

| Artifact (today) | What it is today | Scope disposition | Waits on |
|---|---|---|---|
| [`skills/l9-pr-audit/SKILL.md`](../../../../skills/l9-pr-audit/SKILL.md) :3, :17-19, :120-124, :174 | `deep-audit` profile (read-only) and `swarm-auditor` profile. Prohibits mutation and publication (:19) | CHANGE: give the skill the complete swarm-auditor lifecycle (Bind…Conclude, AUD:185-225). Keep deep-audit (AUD:231-244, AUD:481) | F-AUD-DCB for Bind; the rest is none |
| [`skills/l9-pr-audit/references/swarm-auditor-profile.md`](../../../../skills/l9-pr-audit/references/swarm-auditor-profile.md) | CTO auditor profile. It ends in an evidence bundle | CHANGE: make it the canonical CTO Auditor execution profile (AUD:152-162, AUD:482) | none |
| [`skills/l9-pr-audit/scripts/swarm_audit.py`](../../../../skills/l9-pr-audit/scripts/swarm_audit.py) | Read-only census. Writes only to its output directory | CHANGE: bind the evidence and complete the judgment dispositions. Keep it read-only (AUD:229, AUD:485) | none |
| [`skills/l9-pr-audit/schemas/swarm-audit.schema.json`](../../../../skills/l9-pr-audit/schemas/swarm-audit.schema.json) | Evidence schema. It does not establish readiness (AUD:343) | VERSION only "as necessary" (AUD:486) | none (see README §4, flag C5-3) |
| [`ops/autonomy/audit_verdict.py`](../../../../ops/autonomy/audit_verdict.py) :1-65, :86-88 (`l9.audit-verdict/v1`), :766 `parse_comment`, :925 `verify`, :1083-1115 `main check` | Parses and verifies `AUDIT PASS\|FAIL` comments. Writes no file and no receipt | CHANGE: consume the verified skill verdict. Keep the grammar here (AUD:384, AUD:494) | none |
| [`governance/cto-mode/schemas/audit_verdict.schema.json`](../../../../governance/cto-mode/schemas/audit_verdict.schema.json) | `l9.audit-verdict/v1` | Possibly extended for the verification-PR and evidence lines (AUD:379-382) | none (see flag C5-3) |
| [`ops/autonomy/merge_policy.py`](../../../../ops/autonomy/merge_policy.py) :13-30, :64, :283-295, :1069-1093 | Verifies live CI, auditor test hashes and the verdict at the live head | CHANGE: require verified bound-skill evidence, no Unknown obligations, no weakened criteria, no subject mismatch (AUD:390-406, AUD:495) | none |

## 3. Role, commission and publication (Workstream C, CTO-protocol §5)

| Artifact (today) | What it is today | Scope disposition | Waits on |
|---|---|---|---|
| [`ops/autonomy/session_role.py`](../../../../ops/autonomy/session_role.py) :62-82 (roles, auditor trailer), :227-231 `register_auditor`, :241-355 auditor test-path and contribution scope | Narrowing role record. Identifies auditor-authored tests by provenance and trailer | CHANGE: enforce contribution ownership across separate branches and PRs (AUD:318-334, AUD:492) | none |
| `session_role.py` :466-488 (`COMMISSION_COMMAND="/lcto"`, `_MACHINE_ORIGINS`), :498-559 launch record, :573-605 `commission_event_reason`, :642-656 `commission_reasons`, :902-909 commission step of `assignment_reasons` | **Auditor commission check.** It accepts only an operator-typed `/lcto` event in the parent session | CHANGE: verified transitive delegation chain operator → Master CTO → sub-CTO → Auditor. Add no identity registry (CTO-protocol 01:164-200, 01:477) | none |
| `session_role.py` :914-933 `host_attestation` | Always returns `HOST_ATTESTATION_UNAVAILABLE` (CA-Q7), so every contribution admission is refused today | UNADDRESSED by any scope document (README §5 G-A4) | UNKNOWN |
| [`ops/autonomy/cto_mode.py`](../../../../ops/autonomy/cto_mode.py) :78 `BRIEF_KINDS`, :380-413 verdict template and `auditor_launch_prompt`, :424-478 `_attach_launch_record`, :919-937 one auditor per CTO, :1351-1465 `launch-spec` | Auditor launch path. Checks the commission event against a regex only (:442) | CHANGE: thin launch prompt (AUD:416-432). Common specialist envelope (CTO-protocol 02:351-438) | none |
| [`governance/cto-mode/MODE.yaml`](../../../../governance/cto-mode/MODE.yaml) :265-285 (`one_pr_per_lane` auditor exception, `auditor_patch_route`), :381-386 `one_auditor_per_cto`, :460-475 `auditor_commission_event`, :671, :673-693 `auditor_system_prompt`, :687, :719-791 audit relay and liveness | Legacy auditor methodology and patch route. :471-474 names the MCP-seeded CTO gap | DELETE the superseded behavior; keep the orchestration (AUD:434-465, AUD:496) | none |
| [`commands/lcto.md`](../../../../commands/lcto.md) :79, :92 | `one_pr_per_lane` and the AUD-PATCH-ROUTE text | REMOVE in the supersession census (AUD:450) | none |
| [`ops/autonomy/coding_agent_binding_gate.py`](../../../../ops/autonomy/coding_agent_binding_gate.py) :135, :521, :2217-2257, :3421-3492, :3894 `auditor_patch_route_decision`, :6152-6170 | The AUD-PATCH-ROUTE gate (`git am`, cherry-pick) | RETIRE the route; keep the auditor-trailer protection (AUD:438-442) | none |
| [`ops/scripts/validate_cto_grants.py`](../../../../ops/scripts/validate_cto_grants.py) :2 and [`governance/cto-mode/schemas/cto-grants.schema.json`](../../../../governance/cto-mode/schemas/cto-grants.schema.json) | The grant `auditors` field (AUD-PATCH-ROUTE) | RE-EVALUATE in the census. The scope document does not name it | none |
| [`ops/autonomy/first_publication_gate.py`](../../../../ops/autonomy/first_publication_gate.py) :2003-2071 `contribution_admission` | Publication admission for an auditor contribution | CHANGE: authorize the Auditor's own stacked PR; deny producer mutation; publishable while red, never merge-ready (AUD:278-314, AUD:493) | none |
| [`ops/autonomy/swarm_role_gate.py`](../../../../ops/autonomy/swarm_role_gate.py) :244, :302, :347, :630, :667-671, :690 | Auditor launch detection, pool check, cross-session denial | REUSE. Revisit only if the launch prompt comparison changes | none |
| [`ops/autonomy/cto_campaign.py`](../../../../ops/autonomy/cto_campaign.py) :1834, :1885-1921 (`l9.cto-auditors/v1`) | Auditor registry and campaign findings | CHANGE: track verification-PR relationships (AUD:497) | none |
| [`environment/agents/adapters/claude-code/hooks/session_assignment_posttool.py`](../../../../environment/agents/adapters/claude-code/hooks/session_assignment_posttool.py) | Observes the assignment (`get_event`) | REUSE | none |

## 4. Tests

The existing suites are the regression floor (AUD:498, AUD:657). Core files and `def test_` counts in `tests/ops/autonomy/`: `test_auditor_mode.py` 23, `test_audit_verdict.py` 39, `test_auditor_launch_record.py` 33, `test_w1_commissioning.py` 23, `test_session_role.py` 24, `test_cto_mode_launch_spec_auditor_role.py` 15, `test_auditor_commission_protocol.py` 5.

AUD-PATCH-ROUTE tests that retire with the route: `test_aud_patch_route.py`, `test_aud_patch_route_forms.py`, `test_aud_mode_invariant.py`. Their dispositions must be explicit in the census, and none may be deleted silently ([rule 95](../../../../rules/95-test-fix-policy.mdc)).

Skill tests: `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py`.

## 5. Not found

- `cto_audit`, `cto-audit`, or a `cto audit` subcommand: absent. The "legacy CTO audit workflow" is the set of `cto-mode/MODE.yaml` and `coding_agent_binding_gate.py` rows above.
- A domain-consumer binding for PR Audit in `Quantum-L9/.github` [`semantics/domain_consumer_bindings.yaml`](https://github.com/Quantum-L9/.github/blob/55eb7aadb9b0e1ea39e67e8ad6a7cfc04fce20ed/semantics/domain_consumer_bindings.yaml) (ids at :76-288): absent.
