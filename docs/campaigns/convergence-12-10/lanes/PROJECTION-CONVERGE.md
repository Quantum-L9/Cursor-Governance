# Lane PROJECTION-CONVERGE — converge shared projection bindings to `.github` v3.55.0

Campaign: convergence-12-10. Brief-Kind: builder. Repository: Quantum-L9/Cursor-Governance.
Authority: master CTO relay "FOUNDATION ADMISSION COMPLETE: REACTIVATION" (operator, binding),
2026-12-10, priority 1. Architecture frozen; no PEC; `.github` read-only.

## Coordinates

| Coordinate | Value |
|---|---|
| `.github` main | `f45e1d3407ef0a21f407f4eb82ccff349b70a17a` |
| v3.55.0 admission | #349, `88f6f96c2c1d7b61d7be3ede05df603f2174110b` (ancestor of main) |
| v3.55.0 tree | `4ab86c409d815ff912b5c2d5ceb8bea290281dd2` |
| Compiler (unchanged pin) | `Quantum-L9/l9-semantic-compiler-engine@eeac5d28f9f1a44e72287190b9087d06aeb4d574`, 0.10.0 |
| Authority checkout | `$HOME/.l9/authority/.github`, non-shallow, HEAD = origin/main = `f45e1d34` |
| Mode | coding-agent ACTIVE, `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT (bundle `acbd296b`, profile `sha256:27941a49…`) |

## Decision rule

1. Produce each in-scope bundle at `f45e1d34` with its owning producer
   (`tools/authority/produce_projection_bundle.py`, compiler `eeac5d28`) into a scratch
   directory and compare it with the committed bundle.
2. A profile or composition digest that changed would need a new admission: none changed.
3. **converge** — projection or composed bytes differ at `f45e1d34` (L9-COORD-001: the
   committed result is non-current until recomputed). Re-produce in place, then run the
   consumer verifier.
4. **already-current** — projection and composed bytes are identical at `f45e1d34`
   (compatibility proven by byte identity), or the cited/pinned input is byte-identical.
   The committed revision stays; no churn.
5. **not-applicable** — the entry pins no `.github` revision, or names an admission record
   whose candidate digest is unchanged.

## Inventory

| Path | Current revision | Decision | Evidence |
|---|---|---|---|
| `generated/governance/domain_signals/` | `acbd296b` | **converge → `f45e1d34`** | `vocabulary.projection.json` and `composed.json` differ (vocabulary source `413f7ad8…` → `84a3ef85…`); profile/compose digests unchanged (`bf19a48c…`, `7e1b0642…`) |
| `generated/governance/domain_strategic_value/` | `acbd296b` | **converge → `f45e1d34`** | `vocabulary.projection.json` and `composed.json` differ; composition `d7134b03…` → `b5d1ffed…`; profile/compose digests unchanged (`1c417874…`, `56098ba2…`) |
| `generated/governance/pr_audit/` | `acbd296b` | **converge → `f45e1d34`** | `vocabulary.projection.json` and `composed.json` differ; profile/compose digests unchanged (`f38e4727…`, `b5807ebc…`) |
| `governance/planner-mode/MODE.yaml` `strategic_value_appraisal.source` | `acbd296b`, `d7134b03…` | **converge → `f45e1d34`, `b5d1ffed…`** | consumer pin of the strategic-value composed view; without it planner mode refuses `SV_APPRAISAL_SOURCE_STALE`. Outside the brief's listed write paths: raised as CTO-QUESTION |
| `generated/governance/coding_agent_execution/` | `acbd296b` | already-current | projections byte-identical at `f45e1d34`; `--check` "current"; mode reports ADMITTED_AND_CURRENT at `f45e1d34` |
| `generated/governance/domain_architecture/` | `acbd296b` | already-current | projections and composed byte-identical at `f45e1d34` |
| `generated/governance/domain_capabilities_dependencies/` | `acbd296b` | already-current | byte-identical |
| `generated/governance/domain_contracts_conformance/` (@2) | `acbd296b` | already-current | byte-identical |
| `generated/governance/domain_evidence_provenance/` | `acbd296b` | already-current | byte-identical |
| `generated/governance/domain_governance/` | `acbd296b` | already-current | byte-identical |
| `generated/governance/domain_identity_attribution/` | `7ed3ac56` | already-current | byte-identical at `f45e1d34` |
| `generated/governance/strategic_planning_context/` (@2) | `acbd296b` | already-current | byte-identical |
| `generated/governance/architecture_intelligence/` | `acbd296b` | **blocked — stays on current pin** | projections `binding_catalog`, `vocabulary` differ at `f45e1d34`, so it is non-current; but the owning producer refuses: `compose` → `AMBIGUOUS_SEMANTICS` (`gate-sdk`: `technology_capabilities:$.technologies[4]` vs `repository_registry:$.repositories[38]`). Reproduces identically at its own pin `acbd296b` and with compiler main `c45df60d`, so the committed composed view is not reproducible by the pinned producer today. Dropping composition would weaken the bundle. Upstream-owned (`.github`, frozen). Raised as CTO-QUESTION |
| `generated/governance/canonical_identity.yaml` + `.receipt.yaml` | `7ed3ac56` | already-current | `project_canonical_identity.py --check --source-revision f45e1d34`: "provenance-equivalent … governing inputs unchanged" |
| `generated/governance/org_pr_template/Quantum-L9/*.receipt.json` | `dd780b95` | already-current | `.github/pull_request_template.md` at `f45e1d34` hashes to the pinned `299efced…` |
| `generated/governance/rule-doctrine-census.yaml` | Cursor-Governance `def897ed` | not-applicable | pins this repository, not `.github` |
| `generated/governance/domain_bindings/coding_agent` | — | not-applicable | never materialized (`coding-agent-domain-binding.yaml` `materialized: false`, activation blocked) |
| `governance/authority-bindings/coding-agent-domain-binding.yaml` | `dcd9d009` | already-current | the `coding-agent@1` entry of `semantics/domain_consumer_bindings.yaml` is unchanged `dcd9d009`→`f45e1d34` (only `manus@1`, `claude-code@2` and two global rules added), so `binding_digest` holds; profile digests unchanged |
| `governance/authority-bindings/coding-agent-execution.yaml` | admission `69134217` | not-applicable | admission record; profile digest `27941a49…` unchanged |
| `governance/authority-bindings/canonical-agent-identity.yaml` | none | not-applicable | pins no revision (`source_revision_required`) |
| `governance/authority-bindings/org-invariants.yaml` | `ec3f5c67` | already-current | `policies/ORG_INVARIANTS.yaml` at `f45e1d34` hashes to the pinned payload `fdb3a6d4…` |
| `governance/projection-bindings/{architecture,capabilities-dependencies,evidence-provenance,governance,identity-attribution,signals,strategic-value}.yaml` | admission `dcd9d009` | not-applicable | admission records; every candidate digest equals the digest at `f45e1d34` |
| `governance/projection-bindings/contracts-conformance.yaml` | admission `acbd296b` | not-applicable | admission record; @2 digests unchanged |
| `governance/projection-bindings/strategic-planning-context.yaml` | admission `1f034a9e` | not-applicable | admission record; @2 digests unchanged |
| `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml` | admission `bd3a0ccd` | not-applicable | admission record; digests equal the re-produced lock |
| `ops/config/*` | none | not-applicable | no `.github` revision pin (`merge-authority.json` cites a path and policy 4.1.0, unchanged) |
| `rules/01-authority-chain.mdc:26`, `rules/09-execute-as-instructed.mdc:38`, `CLAUDE.md:13`, `AGENTS.md:2844`, `AGENTS.md:2939` | `aa103864` | already-current | `aa103864` is an ancestor of `f45e1d34`; every cited file (`ADR-001`, `ADR-035`, `policies/ORG_INVARIANTS.yaml`, `semantics/invariants.yaml`, `semantics/contracts.yaml`) is byte-identical `aa103864`→`f45e1d34`, so ids and line ranges hold. No protected-root edit |
| `governance/projection-bindings/technical-coordination.yaml`, `generated/governance/technical_coordination/`, `governance/authority-bindings/operating-plane-v2.yaml`, `generated/governance/operating_plane_v2/` | `acbd296b` | excluded | lane AUTO-REBIND-PRESTAGE |
| `governance/authority-bindings/auditor-execution.yaml`, `generated/governance/auditor_execution/` | `acbd296b` | excluded | lane AUD-SUCC-BIND |

## Changes

- Re-produced by the owning producer at `f45e1d34` / compiler `eeac5d28`:
  `generated/governance/domain_signals/`, `generated/governance/domain_strategic_value/`,
  `generated/governance/pr_audit/`. No generated file hand-edited.
- `governance/planner-mode/MODE.yaml`: `strategic_value_appraisal.source.authority_revision`
  and `composition_digest` moved to the re-produced composed view (two lines).
- `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`: three `REPINNED` entries
  added, each naming the binding whose admission still covers the unchanged digest; every
  assertion kept.

## Verification

| Check | Result |
|---|---|
| producer `--check` at `f45e1d34` — signals@1, strategic-value@1, pr-audit@1 | current |
| `verify_architecture_intelligence.py --binding …/signals.yaml --mode candidate --expect-revision f45e1d34` | exit 5, BUNDLE_VERIFIED |
| same, `strategic-value.yaml` | exit 5, BUNDLE_VERIFIED |
| `verify_canonical_authority.py --mode candidate --expect-revision f45e1d34` (pr_audit) | exit 5, BUNDLE_VERIFIED |
| `verify_canonical_authority.py` admitted mode | exit 0, ADMITTED_AND_CURRENT |
| `skills/l9-pr-audit/scripts/self_test.py` | PASS |
| Targeted pytest (planner/architect/CTO/auditor/coding-agent modes, SV appraisal and reach, G28, P4a, P6, W1, host binding, compiler pin, architecture-intelligence binding, PR-audit, extract bundle data, projection reuse, coverage, bytecode isolation, agent assertion) | 264 + 631 + 70 passed, 0 failed |
| Baseline of the first set on unmodified main `b5644737` | 264 passed |
| Trusted replay | NOT RUN locally (CI job `l9-projection-bundle-trusted-replay`) |
| Full suite | NOT RUN (gate) |

## Open questions to the CTO

1. `governance/planner-mode/MODE.yaml` is outside the listed write paths but pins the converged
   strategic-value composed view; the two-line pin move is included so planner mode is not
   STALE. Ratify, or reassign.
2. `architecture_intelligence` is non-current at `f45e1d34` and cannot be re-produced:
   `l9.compose/architecture-intelligence@1` fails `AMBIGUOUS_SEMANTICS` (`gate-sdk`) at every
   reachable revision with the pinned and current compiler. The fix is upstream in `.github`
   (frozen). It stays on `acbd296b`.
