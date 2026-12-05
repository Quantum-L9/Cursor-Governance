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

### F1 — silent acceptance: one binding's verdict is paired with another binding's views

Severity: **high**. This one mechanism is the only silent-acceptance path found. It has **two
consumers**: the mode and host layers (F1a, the first table) and Program Execution
(`environment/program-execution/scripts/campaign_authority.py`, F1b below). Both run the coding
status reader without `--binding`. The reader then judges its own hard-coded
`governance/authority-bindings/coding-agent-execution.yaml`, while the caller loads views from
the binding *it* named.

The first revision of this census claimed F1a was the only such site. The independent audit of
#1525 at `9b2b332` found F1b with the census's own R4 command. It is classified here as F1.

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

#### F1b — Program Execution's campaign binding (`campaign_authority.py`)

| Site | Hard-coded |
|---|---|
| [`environment/program-execution/scripts/campaign_authority.py:54`](../../../environment/program-execution/scripts/campaign_authority.py#L54) | `CODING_BINDING_SCHEMA = l9.cursor-governance.coding-projection-binding/v3`; any other binding schema is refused (`:310-314`) |
| [`campaign_authority.py:297`](../../../environment/program-execution/scripts/campaign_authority.py#L297), [`:303`](../../../environment/program-execution/scripts/campaign_authority.py#L303) | the declared binding comes from `ops/autonomy/surface_profile.yaml:276-278` (`campaign_execution.projection_binding`: `profile_ref …coding-agent-execution@1`, `binding governance/authority-bindings/coding-agent-execution.yaml`) |
| [`campaign_authority.py:315-321`](../../../environment/program-execution/scripts/campaign_authority.py#L315-L321) | the profile ref is compared declared-vs-binding only. Like `projection_mode`, it never compares either with what the reader verified. |
| [`campaign_authority.py:330-339`](../../../environment/program-execution/scripts/campaign_authority.py#L330-L339) | runs the binding's `status_reader` with `--workspace`, `--format json` and optionally `--authority-root`, but **no `--binding`**. The reader verifies its own hard-coded `BINDING_PATH`. |
| [`campaign_authority.py:366-391`](../../../environment/program-execution/scripts/campaign_authority.py#L366-L391) | the bundle root, lock digest (`:384`) and view digests (`:386`) are taken from the **declared** binding's `bundle.path` and recorded as the campaign's bound projection |

**Classification: F1, the same mechanism.** If `surface_profile.yaml` declares a successor
binding of schema v3 (for example `coding-agent-execution-v2.yaml`, `profile_ref …@2`), these
checks pass: the schema check, the declared-vs-binding ref check, and BOUND plus
ADMITTED_AND_CURRENT, because the verdict is for the hard-coded @1 binding. The campaign records
the **@2** lock and view digests as its verified binding.

The later `CODING_AGENT_MODE_MISMATCH` check (`surface_profile.yaml:283-284`) compares the
campaign binding with the session's coding-agent mode. That does not catch it: the mode reaches
its views through the same F1a path. If both point at the successor binding they agree, and both
carry the @1 verdict.

**Historical evidence.** Campaign bootstrap records written to date bind @1 views under an @1
verdict and stay correct. A record written under F1b would carry a `bundle_lock_digest` and
`views` that were never verified.

**Recommended change (F1a and F1b together).** Pass the binding path through: add `--binding` to
`coding_projection_status.py`, and have `projection_mode.run_verifier`, `host_binding.run_base`
and `campaign_authority.bind_coding_projection` always send it. Then make `classify` assert that
the lock's `projection_profile.ref` equals `upstream.profile_ref`, and make each caller assert
that the report's `profile_ref` equals the ref it declared. Alternatively, refuse more than one
v3 binding until then. Either option is small and local to Cursor-Governance and needs no
producer change.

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

### F9 — binding constants the first revision missed (R4; fail-closed)

The independent audit found both with the census's own R4 command at `2ff6c4a`.

| Site | Hard-coded | Successor breakage | Recommendation |
|---|---|---|---|
| [`tools/assurance/check_canonical_identity_projection.py:12`](../../../tools/assurance/check_canonical_identity_projection.py#L12) | `BINDING_PATH = governance/authority-bindings/canonical-agent-identity.yaml`, plus fixed `AGENT_REGISTRY_PATH`, `PROJECTION_PATH` and `RECEIPT_PATH` (`:13-15`). Also `l9.cursor-governance.identity-binding/v1` (`:62`) and `l9.actor-registry/global@1` / `l9.surface-registry/global@1` (`:107-109`). The profile ref is read from the binding (`upstream.projection_profile.artifact_ref`, `:95-96`) and compared with the generated projection's `profile_ref`. | **V** of `cursor-governance-identity@N`: data-driven through the binding, so it passes once binding and projection are regenerated together. A mismatch fails ("identity projection profile disagrees with binding"). **S** or a registry `@N+1`: fails the literal checks. Fail-closed in every case. | Same as F5. Keep the ref data-driven. Move the binding schema id and the registry refs into the binding, or derive them from the identity projection's receipt. |
| [`ops/autonomy/org_policy_binding.py:25`](../../../ops/autonomy/org_policy_binding.py#L25) | `BINDING_REL = governance/authority-bindings/org-invariants.yaml`. The pinned artifact is a **sha256 of `ORG_INVARIANTS.yaml`** read from the binding (`:59-70`). There is no projection profile ref, and the default path `ORG_INVARIANTS.yaml` is used when the binding names none. | No profile ref, so V, R and M do not apply. A changed org-invariants projection (**D**) changes the sha and gives STALE (`:70`). A relocated binding gives `MISSING BINDING_ABSENT`. Fail-closed and per-role (`ROLES`, `:26`), reported in every mode's `organization_policy` block. | Low priority. Accept the binding path from the mode contract's `organization_policy.binding`, which every `*-mode/MODE.yaml` already declares (e.g. `governance/coding-agent-mode/MODE.yaml:16`), instead of the module constant. |

### F10 — bundle and binding path literals the first revision missed (R2; no successor-acceptance risk)

| Site | Hard-coded | Successor breakage | Recommendation |
|---|---|---|---|
| [`skills/l9-pr-audit/scripts/self_test.py:42`](../../../skills/l9-pr-audit/scripts/self_test.py#L42) | `CANONICAL_BUNDLE_SOURCE = generated/governance/pr_audit` | **V** of `pr-audit@N` with a new output dir (F4): the self-test reads the stale @N bundle until it is edited. Its verifier still judges that bundle, so this is a stale test fixture, not acceptance. | Read `bundle.path` from `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`. |
| [`.github/workflows/l9-canonical-identity-projection.yml:20-40`](../../../.github/workflows/l9-canonical-identity-projection.yml#L20-L40) | `pull_request` / `push` path filters naming `canonical-agent-identity.yaml`, `coding-agent-execution.yaml`, `verify_coding_projection.py`, `coding_projection_status.py` and the identity generated files | A successor binding under a new file name does not trigger this workflow. That is a CI coverage gap, not acceptance. Same kind as F4's `l9-projection-bundle-verify.yml:28-29,53-54`. | Glob `governance/authority-bindings/**`, or derive the filters together with F4's manifest. |
| [`environment/agents/adapters/manus/validate_manus_adapter.py:206-211`](../../../environment/agents/adapters/manus/validate_manus_adapter.py#L206-L211) | re-points `check_canonical_identity_projection`'s `BINDING_PATH`, `AGENT_REGISTRY_PATH`, `PROJECTION_PATH` and `RECEIPT_PATH` at the caller repo by literal path | It inherits F9's identity paths, so it moves only when they do. A renamed binding gives a missing-file failure. Fail-closed. | Take the paths from the identity checker (one source), not a second literal set. |
| [`ops/memory/print_agent_assertion_env.py:198-214`](../../../ops/memory/print_agent_assertion_env.py#L198-L214) | reads `generated/governance/canonical_identity.yaml`, its `.receipt.yaml`, and `governance/authority-bindings/canonical-agent-identity.yaml` by literal path | Same as the Manus adapter: a relocated identity projection or binding gives a read error, which is fail-closed. A **V** of the identity profile is carried as data. | Same: one identity-path source. |
| [`ops/memory/run_memory_mcp.sh:174`](../../../ops/memory/run_memory_mcp.sh#L174) | `_receipt="$GOV/generated/governance/canonical_identity.receipt.yaml"` | The receipt is optional there (`-f` guard, `:175`). A relocated receipt silently drops the receipt variable and keeps the previous launch behaviour. This is degraded identity evidence for memory, not projection acceptance. | Resolve the receipt path from the identity binding, and warn when the binding names one that is absent. |

The remaining R2 hits are `*-mode/MODE.yaml` contract references (prose or mode-contract
plumbing), or `generated/governance/` outputs that are not projection bundles. They encode no
projection ref, binding or membership and are not counted.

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
| `ops/autonomy/surface_profile.yaml` | 276-278 (`campaign_execution.projection_binding`: `coding-agent-execution@1` and its binding; see F1b) |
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
status reader, either in mode or host (F1a) or in Program Execution (F1b).

`tests/governance/test_scu_p4_census_audit.py` is the independent auditor's test for #1525. It
checks this census text, not the code.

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

1. **F1 first (F1a and F1b).** Pass the binding path into every status reader and adapter
   (`--binding`). That covers `projection_mode`, `host_binding` and Program Execution's
   `campaign_authority`. Assert `lock.projection_profile.ref == binding.upstream.profile_ref`.
   Add the missing regression tests, one per consumer. This is the only silent-acceptance
   mechanism found, and it needs nothing from P2.
2. **F2 and F3.** Move profile identity, class, consumer, payload schema and the expected class
   list from module constants onto the binding. Verifiers keep equality checks, but against the
   binding.
3. **F4.** Derive the producer `BUNDLES` map and the replay matrix from the bindings selected by
   the mode and host contracts.
4. **F5, F9, F10 and prose.** Read pins and paths from bindings, with one identity-path source.
   Print the bound ref from the report.
5. **F8.** Restore or re-point the auditor-mode binding. This needs a separate lane.

Items 2 to 4 touch the producer/consumer interface (lock and receipt fields that P2 may rename).
Sequence them after P2 freezes.
