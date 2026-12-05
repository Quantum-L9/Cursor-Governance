# P4 census — consumer-side projection hard-coding in Cursor-Governance

Campaign `scu-2026-12` · sub-campaign `scu-2026-12-gov` · lane `P4-census` · docs only.

**Subject:** `Quantum-L9/Cursor-Governance` at `main@2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db`.
Every `file:line` below is at that sha. Authority checkout used for context:
`Quantum-L9/.github` `origin/main@7ed3ac5`; coding-agent projection bound `@acbd296b0714`
(`l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT).

## Answer to the named question

Yes. Both files still hard-code the coding-agent binding at `2ff6c4a`. They do **not**
hard-code the profile ref itself.

| Site | Hard-coded |
|---|---|
| [`ops/scripts/coding_projection_status.py:62`](../../../ops/scripts/coding_projection_status.py#L62) | `BINDING_PATH = governance/authority-bindings/coding-agent-execution.yaml` |
| [`ops/scripts/coding_projection_status.py:63`](../../../ops/scripts/coding_projection_status.py#L63) | `BINDING_SCHEMA = l9.cursor-governance.coding-projection-binding/v3` |
| [`ops/scripts/coding_projection_status.py:159`](../../../ops/scripts/coding_projection_status.py#L159) | the binding's bundle path must equal the imported `BUNDLE_PATH` |
| [`ops/scripts/coding_projection_status.py:266-275`](../../../ops/scripts/coding_projection_status.py#L266-L275) | the CLI has no `--binding` argument, so only the file at line 62 can be read |
| [`tools/authority/verify_coding_projection.py:32`](../../../tools/authority/verify_coding_projection.py#L32) | `BUNDLE_PATH = generated/governance/coding_agent_execution` |
| [`tools/authority/verify_coding_projection.py:33`](../../../tools/authority/verify_coding_projection.py#L33) | `VERIFIER_PATH = skills/l9-coding-agent/scripts/verify_canonical_binding.py` |

The profile ref is read from the binding (`upstream.profile_ref`,
[`coding_projection_status.py:156`](../../../ops/scripts/coding_projection_status.py#L156)) and
used only for reporting. Membership is data: `upstream.source_classes` must equal the lock's
component order ([`:172`](../../../ops/scripts/coding_projection_status.py#L172)). Currency and
admission key on the **lock's** pin
([`verify_coding_projection.py:231`](../../../tools/authority/verify_coding_projection.py#L231),
[`:273`](../../../tools/authority/verify_coding_projection.py#L273)). The binding's ref is never
compared with the lock's ref. The digest compare at
[`:170`](../../../ops/scripts/coding_projection_status.py#L170) covers it, because the profile
entry digest includes its `id`.

Profile identity is enforced one level down, by constants in the delegated verifier
([`skills/l9-coding-agent/scripts/verify_canonical_binding.py:54-58`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L54-L58),
finding F2).

## Reproducing the census

```bash
# from a Cursor-Governance checkout at 2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db

# R1: profile/composition refs in code (tests, generated, docs and .venv excluded)
grep -rnE "l9\.(projection|compose)/[a-z0-9-]+@[0-9]+" \
  --include=*.py --include=*.sh --include=*.mk --include=Makefile \
  --exclude-dir=.venv --exclude-dir=tests --exclude-dir=generated --exclude-dir=docs . | grep -v '/test_'

# R2: binding-path, mode-contract and bundle-path literals in code and workflows
grep -rnE "authority-bindings/|projection-bindings/|host-bindings/|-mode/MODE\.yaml|generated/governance/" \
  --include=*.py --include=*.sh --include=*.yml \
  --exclude-dir=.venv --exclude-dir=tests --exclude-dir=generated --exclude-dir=docs .

# R3: pin sites in binding data
grep -nE "^\s*-? ?(ref|profile_ref|projection_profile_ref|composition_profile_ref|candidate_ref):\s*l9\.(projection|compose)/" \
  governance/host-bindings/*.yaml governance/*-mode/MODE.yaml \
  governance/authority-bindings/*.yaml governance/projection-bindings/*.yaml skills/*/integrations/*.yaml

# R4: profile, schema and class-list constants
grep -rnE "^(PROFILE(_REF)?|COMPOSITION|PAYLOAD_SCHEMA|EXPECTED_CLASSES|BINDING_(REL|PATH|SCHEMA)|BUNDLE_(REL|PATH)|SOURCE_(CLASS|REF)|CODING_BINDING_SCHEMA) *=" \
  --include=*.py --exclude-dir=.venv --exclude-dir=tests .

# R5: tests that pin a ref
grep -rlE "l9\.(projection|compose)/[a-z0-9-]+@[0-9]+" tests environment ops --include=test_*.py --include=conftest.py

# Auditor binding presence (F8)
git ls-files governance/authority-bindings
```

## Successor changes considered

| Id | Successor change |
|---|---|
| **V** | version bump: `@N` becomes `@N+1` under the same id, and both may coexist in the catalog |
| **R** | `@N` is retired, i.e. removed from `semantics/projection_profiles.yaml` |
| **M** | membership change: a source class is added, removed or reordered under the same ref |
| **S** | payload, lock or receipt schema id change (for example `l9.projection-bundle/v2`) |
| **D** | a new digest under the same ref (a content change with no version bump) |

The census is concerned with **silent acceptance**: an incompatible successor passes without a
deliberate consumer rebind. Fail-closed breakage (REJECTED, BLOCKED or STALE at activation) is
recorded as the cost of the rebind. It is not a defect.

## Findings, by severity

### F1 — silent acceptance: the mode and host layers pair one binding's verdict with another binding's views

Severity: **high**. These sites are the only path found where an incompatible successor could
be loaded without verification.

| Site | Hard-coded |
|---|---|
| [`ops/autonomy/projection_mode.py:139`](../../../ops/autonomy/projection_mode.py#L139) | `CODING_BINDING_SCHEMA` selects a special path for any binding of schema v3 |
| [`ops/autonomy/projection_mode.py:611-620`](../../../ops/autonomy/projection_mode.py#L611-L620) | `run_verifier` calls the binding's `status_reader` with `--format json` and **no `--binding`**. The status reader then verifies its own hard-coded `BINDING_PATH`, not the binding the mode named. |
| [`ops/autonomy/projection_mode.py:716-731`](../../../ops/autonomy/projection_mode.py#L716-L731) | the cross-check only compares the MODE entry ref with the **entry's** binding file |
| [`ops/autonomy/projection_mode.py:172-175`](../../../ops/autonomy/projection_mode.py#L172-L175), [`:795-797`](../../../ops/autonomy/projection_mode.py#L795-L797) | `binding_views` loads `*.projection.json` from the **entry's** `bundle.path` |
| [`ops/autonomy/host_binding.py:133-135`](../../../ops/autonomy/host_binding.py#L133-L135), [`:206`](../../../ops/autonomy/host_binding.py#L206) | the host default domains use the same check and the same `run_verifier` |

**Failure scenario (V, M, D).** Someone adds a successor as a second v3 binding, for example
`governance/authority-bindings/coding-agent-execution-v2.yaml` with `profile_ref …@2` and
`bundle.path generated/governance/coding_agent_execution_v2`. They point
`governance/coding-agent-mode/MODE.yaml` (or `host-bindings/{claude-code,manus}.yaml`) at it.
`BINDING_REF_MISMATCH` passes. The verdict is the **@1** binding's ADMITTED_AND_CURRENT, and the
session loads the unverified **@2** views as admitted.

This is the opposite of fail-closed. It contradicts `L9-AUTH-002` and `L9-PROMOTION-001`
(invariants class of `l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`): a
result must not acquire admitted status without explicit admission.

**Historical evidence.** Nothing is invalidated, because no successor exists yet. Mode
receipts written so far bind @1 views under an @1 verdict and stay correct.

**Recommended change.** Pass the binding path through: add `--binding` to
`coding_projection_status.py` and have `run_verifier` and `run_base` always send it. Then make
`classify` assert that the lock's `projection_profile.ref` equals `upstream.profile_ref`.
Alternatively, `projection_mode` could refuse more than one v3 binding until then. Either
option is small and local to Cursor-Governance and needs no producer change.

### F2 — the profile identity constants in the coding verifier (fail-closed)

| Site | Hard-coded |
|---|---|
| [`skills/l9-coding-agent/scripts/verify_canonical_binding.py:54-58`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L54-L58) | `PROFILE_REF …coding-agent-execution@1`, `PROFILE_CLASS runtime`, `PROFILE_CONSUMER Cursor-Governance`, `SOURCE_CLASS invariants`, `SOURCE_REF l9.source/invariants@1` |
| [`:104`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L104) | the `CODING_AGENT` `ProfileSpec` is built from those constants |
| [`:524-530`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L524-L530), [`:613`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L613), [`:628`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L628) | the artifact, receipt profile and output ref must equal `PROFILE_REF` |
| [`:1556-1558`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L1556-L1558) | `verify_bundle` requires an `invariants` component and re-selects it |

**Breaks on:**
- **V:** REJECTED `PROFILE_IDENTITY_MISMATCH`.
- **M** without invariants: REJECTED `BUNDLE_COMPONENTS_MISMATCH`.
- **S:** shape failure.
- **R:** a `profile` material change, reported as STALE.

All of these are fail-closed. Activation breaks until a code edit. That edit is a deliberate
rebind, so this is not silent.

**Historical evidence.** Still verifiable: each bundle is re-verified at its own pinned
`authority.revision`, and the constants match @1 bundles.

**Recommended change.** Move these identities onto the binding: `profile_class`,
`profile_consumer` and `reselect`, as the operating-plane binding already does under
`upstream.*`. Build `ProfileSpec` from the binding. A successor then needs a binding change and
a fresh admission, with no code fork. Keep the equality checks.

### F3 — the operating-plane adapter pins the ref, schema and the full class list (fail-closed)

| Site | Hard-coded |
|---|---|
| [`ops/scripts/operating_plane_v2_projection.py:42-57`](../../../ops/scripts/operating_plane_v2_projection.py#L42-L57) | `PROFILE_REF …cursor-governance-operating-plane@2`, `PAYLOAD_SCHEMA …/v2`, `EXPECTED_CLASSES` (8 classes, ordered), `BINDING_REL`, `BUNDLE_REL`, `BINDING_SCHEMA` |
| [`:68-77`](../../../ops/scripts/operating_plane_v2_projection.py#L68-L77) | `Rejected` on any mismatch between the binding and those constants |
| [`ops/autonomy/host_binding.py:146`](../../../ops/autonomy/host_binding.py#L146) | the base adapter is invoked without `--binding`, so `BINDING_REL` is the only binding it can read |
| [`ops/autonomy/host_binding.py:391`](../../../ops/autonomy/host_binding.py#L391) | `failed_report` names `…operating-plane@2`. This is a NOT_BOUND report, never a claim, so it is cosmetic. |

**Breaks on:** V, M, S. The binding is REJECTED and every host default degrades to NOT_BOUND.
That is fail-closed and loud.

**Historical evidence.** Unaffected.

**Recommended change.** As for F2, declare the expected classes and schema in the binding only.
The constant list duplicates the binding's own `source_classes`. A plane `@3` would otherwise
need a new adapter module named `…_v3_projection.py`.

### F4 — the producer's profile map and the replay matrix (closed lists, fail-closed)

| Site | Hard-coded |
|---|---|
| [`tools/authority/produce_projection_bundle.py:49-120`](../../../tools/authority/produce_projection_bundle.py#L49-L120) | `BUNDLES`: 15 profile refs, each mapped to a composition profile and an output dir |
| [`.github/workflows/l9-projection-bundle-trusted-replay.yml:77-105`](../../../.github/workflows/l9-projection-bundle-trusted-replay.yml#L77-L105) | the replay matrix: the same 15 refs |
| [`.github/workflows/l9-projection-bundle-verify.yml:28-29`](../../../.github/workflows/l9-projection-bundle-verify.yml#L28-L29), [`:53-54`](../../../.github/workflows/l9-projection-bundle-verify.yml#L53-L54) | path filters naming two authority-binding files |
| [`.github/workflows/l9-projection-bundle-verify.yml:171`](../../../.github/workflows/l9-projection-bundle-verify.yml#L171), [`:275`](../../../.github/workflows/l9-projection-bundle-verify.yml#L275) | `binding=governance/projection-bindings/$name.yaml`, keyed by directory-name convention |

**Breaks on:** a V successor cannot be produced or replayed until it is added. A composition
change under the same projection ref is produced against the old composition id and refused
upstream. Both are fail-closed.

**Historical evidence.** Historical bundles and replay statuses are untouched. A `@N+1` gets a
new output dir and a new replay context.

**Recommended change.** Generate both lists from one consumer manifest, for example the union
of the bindings that the mode and host contracts select. The output dir and composition then
come from each binding's `bundle.path` and `composition_profile_ref`, so the three copies cannot
drift.

### F5 — pins in skill validators and the identity projector (fail-closed)

| Site | Hard-coded |
|---|---|
| [`skills/l9-global-architect/scripts/validate_runtime_alignment.py:478-481`](../../../skills/l9-global-architect/scripts/validate_runtime_alignment.py#L478-L481) | the binding must pin `…architecture-intelligence@1` / `l9.compose/architecture-intelligence@1` |
| [`skills/l9-strategic-plan/scripts/verify_sv_binding.py:17-18`](../../../skills/l9-strategic-plan/scripts/verify_sv_binding.py#L17-L18) | `l9.projection/strategic-planner-value@1`, `l9.compose/strategic-planner-value@1`. This profile is **not** in the producer `BUNDLES` map (F4), so it has no committed bundle path. |
| [`tools/authority/project_canonical_identity.py:18-20`](../../../tools/authority/project_canonical_identity.py#L18-L20) | `l9.projection/cursor-governance-identity@1` (identity projection, rule 64) |

**Breaks on:** V. Each fails its own validator and does not silently accept.

**Recommended change.** Read the pin from the binding these validators already open, and assert
equality against the binding rather than a literal.

### F6 — the shared domain verifier is data-driven (no defect)

| Site | Behaviour |
|---|---|
| [`skills/l9-coding-agent/scripts/verify_canonical_binding.py:112-115`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L112-L115) | `_DOMAIN_REF` accepts any `l9.projection/<id>@<n>`, and `domain_spec` derives the spec from the ref |
| `skills/l9-global-architect/scripts/verify_architecture_intelligence.py:196-232` | every pin comes from the `--binding` it is given. Mismatches give `PROJECTION_PROFILE_MISMATCH` / `COMPOSITION_PROFILE_MISMATCH` / `UNEXPECTED_COMPONENT`. |

Mode entries whose bindings are in `governance/projection-bindings/*` are verified with
`--binding <entry>` ([`projection_mode.py:621-622`](../../../ops/autonomy/projection_mode.py#L621-L622)).
That path pairs the verdict with the right views. **This is the shape F1 to F5 should converge
on.**

### F7 — the grandfathered admissions list is exact-match (no defect; record only)

[`skills/l9-coding-agent/scripts/verify_canonical_binding.py:1855-1935`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py#L1855-L1935)
holds 8 `(candidate_ref, candidate_digest)` pairs, each with the binding path it serves. A V or D
successor does not match, so it gets the full G29 admission rule. That is the intended
behaviour.

Its `binding` fields hard-code paths, but no code reads them. They are documentary. The list is
shrink-only, so a successor never extends it.

### F8 — observed while censusing: the auditor-mode binding is absent

[`governance/auditor-mode/MODE.yaml:61`](../../../governance/auditor-mode/MODE.yaml#L61) selects
`governance/authority-bindings/auditor-execution.yaml`, and
[`ops/autonomy/auditor_mode.py:6`](../../../ops/autonomy/auditor_mode.py#L6) names that file too.
`git ls-files governance/authority-bindings` at `2ff6c4a` lists no such file. `projection_mode`
therefore raises `BINDING_ABSENT` ([`:723-724`](../../../ops/autonomy/projection_mode.py#L723-L724)),
which is fail-closed. Auditor mode cannot activate on this sha.

This is not caused by a successor, and fixing it is outside this lane. It is raised to the CTO
as a finding.

## Intended pin sites (data; a rebind edits these deliberately)

These are where a successor **should** be bound. They are not defects. F1 makes the four
`coding-agent-execution@1` rows in host and mode data dangerous.

| File | Lines (ref) |
|---|---|
| `governance/authority-bindings/coding-agent-execution.yaml` | 28, 71 (`coding-agent-execution@1`); `profile_digest` 32, `source_classes` 36, `bundle.path` 38 |
| `governance/authority-bindings/operating-plane-v2.yaml` | 20, 51 (`operating-plane@2`) |
| `governance/authority-bindings/canonical-agent-identity.yaml`, `environment/agents/agent_registry.yaml` | `cursor-governance-identity@1` |
| `governance/authority-bindings/coding-agent-domain-binding.yaml` | the domain-consumer binding's profile list, which is not selected (its `added_selection_review` is open: `governance/coding-agent-mode/MODE.yaml:51-53`) |
| `governance/host-bindings/claude-code.yaml` | 50 (`operating-plane@2`), 60 (`coding-agent-execution@1`) |
| `governance/host-bindings/manus.yaml` | 50, 57 (same pair) |
| `governance/host-bindings/cursor.yaml` | 46, 57, 60, 64, 68, 72, 76, 80, 84, 88 (plane plus 9 domain refs; `contracts-conformance@2` appears at 57 and 68) |
| `governance/coding-agent-mode/MODE.yaml` | 60 |
| `governance/auditor-mode/MODE.yaml` | 60, 67 |
| `governance/architect-mode/MODE.yaml` | 58, 62, 66, 70, 74, 78, 82 |
| `governance/planner-mode/MODE.yaml` | 68, 72, 76, 80, 84, 88, 92 |
| `governance/cto-mode/MODE.yaml` | 52, 56, 60, 64, 68, 72, 76, 80 |
| `governance/projection-bindings/<10 files>.yaml` | each pins `projection_profile_ref` and `composition_profile_ref` twice (pins block, then admission decision); exact lines are in the R3 output |
| `skills/l9-coding-agent/integrations/L9_RUNTIME_BINDING.yaml` | 37 |
| `skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml` | 24, 29, 113, 123 |
| `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml` | 26, 31, 100, 111 |

## Prose-only references (no behaviour, but they go stale on a successor)

- [`environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh:991`](../../../environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh#L991),
  [`:999`](../../../environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh#L999),
  [`:1022`](../../../environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh#L1022).
  Line 999 is a user-visible `say` that names `coding-agent-execution@1`. The `.claude/hooks/`
  copy carries the same lines.
- [`ops/hooks/session_start_bootstrap.sh:637`](../../../ops/hooks/session_start_bootstrap.sh#L637).
- Module docstrings: [`ops/autonomy/coding_agent_mode.py:4`](../../../ops/autonomy/coding_agent_mode.py#L4),
  [`auditor_mode.py:4-7`](../../../ops/autonomy/auditor_mode.py#L4-L7),
  [`planner_mode.py:7`](../../../ops/autonomy/planner_mode.py#L7),
  [`host_binding.py:13`](../../../ops/autonomy/host_binding.py#L13).

**Recommended change.** Print the ref from the host-binding report rather than a literal.

## Tests that pin a ref (R5)

20 files. A V successor updates them together with the binding. Their pins are the intended
contract, not weakened assertions (`95-test-fix-policy`).

- `tests/ops/autonomy/test_{architect,auditor,coding_agent,cto,planner}_mode.py`
- `test_coding_agent_binding_gate_swarm_child.py`
- `test_g28_contracts_conformance_v2_rebind.py`
- `test_host_binding.py`
- `tests/ops/memory/test_agent_assertion.py`
- `tests/ops/scripts/test_projection_reuse_probe.py`
- `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`
- `tests/skills/l9_pr_audit/test_canonical_authority_binding.py`
- `tests/test_canonical_identity_projection.py`
- `tests/test_operating_plane_v2_projection.py`
- `tests/tools/authority/test_produce_binding_bundle.py`
- `environment/program-execution/scripts/tests/test_{campaign_authority,failed_result_harvest,pe_smoke_campaign}.py`
- `environment/program-execution/tests/hardening/test_live_provider_seams.py`
- `environment/agents/adapters/manus/tests/conftest.py`, which uses a synthetic `l9.projection/x@2` at line 146

There is no regression test for F1: no test pairs a second v3 binding with the hard-coded
status reader.

## Historical artifacts and evidence

- Committed bundles under `generated/governance/*` each carry `bundle.lock.json`, which names
  the profile ref, digest and `authority.revision`. They are re-verified at their own pinned
  revision, so no successor invalidates them as records.
- **R** (retiring `@N` from the catalog) turns current consumers STALE with a `profile` change
  ([`verify_coding_projection.py:229-235`](../../../tools/authority/verify_coding_projection.py#L229-L235)).
  That is current-state staleness, not invalidation of past receipts.
- Admission decisions bind `(candidate_ref, candidate_digest, admitted_revision)`. A successor
  needs its own decision (authority model: `changed_candidate_requires_new_decision`). Prior
  decisions stay true for @N.
- Unaffected: mode session receipts (`.l9/*-mode/session.json`) and coding-agent run records,
  because they cite the bundle revision they loaded. F1 is the exception: a receipt written
  under it would cite an @N verdict for @N+1 views.

## Recommended consumer-side change set, for P4 (gated on the compiler P2 interface)

1. **F1 first.** Pass the binding path into every status reader and adapter (`--binding`), and
   assert `lock.projection_profile.ref == binding.upstream.profile_ref`. Add the missing
   regression test. This is the only silent-acceptance path found, and it needs nothing from P2.
2. **F2 and F3.** Move profile identity, class, consumer, payload schema and the expected class
   list from module constants onto the binding. Verifiers keep equality checks, but against the
   binding.
3. **F4.** Derive the producer `BUNDLES` map and the replay matrix from the bindings selected by
   the mode and host contracts.
4. **F5 and prose.** Read pins from bindings. Print the bound ref from the report.
5. **F8.** Restore or re-point the auditor-mode binding. This needs a separate lane.

Items 2 to 4 touch the producer/consumer interface (lock and receipt fields that P2 may rename).
Sequence them after P2 freezes.
