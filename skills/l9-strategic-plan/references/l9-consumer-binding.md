# L9 Strategic Plan: repository-owned skill and canonical projection handoff

## Status and authority boundary

**Admitted consumer binding: `l9.domain-consumer-binding/strategic-planner@2`.** Identity is `strategic-planner` (kept from `@1`). Skill is `l9-strategic-plan` at `skills/l9-strategic-plan/SKILL.md` with `skill_version` `1.0.0` (`SKILL.md` `metadata.version`). The operator selected `Quantum-L9/Cursor-Governance` as the authoritative source. An uploaded ChatGPT copy must be distributed from a pinned, published source revision. Admission of `@2` is not activation and is not a grant to execute or admit strategy.

Current consumer coordinates (re-resolve before a consequential claim):
- Binding: `l9.domain-consumer-binding/strategic-planner@2` in `Quantum-L9/.github` `semantics/domain_consumer_bindings.yaml` (v3.60.0, ADR-052).
- Identity: `strategic-planner`.
- Repository: `l9.repository-registry/global@1#cursor-governance`.
- Entrypoint: `skills/l9-strategic-plan/SKILL.md` at skill version `1.0.0`.
- Planner mode consumes the binding through `governance/planner-mode/MODE.yaml`.

Semantic owner: `.github` canonical `semantics/` under its admission process. Skill owner: Cursor-Governance `skills/l9-strategic-plan/`. Memory owner: `l9-graphiti-memory`; Plan owner and strategy admission remain separately resolved. Cursor-Governance `l9-plan` and `l9-plan-simple` remain execution planners, not aliases of this skill.

## Predecessor `@1` and current `@2` binding

`l9.domain-consumer-binding/strategic-planner@1` is admitted and immutable. It declares `identity: strategic-planner` and `repository_ref: unresolved`, `entrypoint: unresolved`, and `predecessor_migration_dispositions` unresolved. Do not edit `@1` or fabricate coordinates to make it pass.

`@2` is the admitted successor of that blocked `@1`. It keeps identity `strategic-planner`, resolves `repository_ref` to `l9.repository-registry/global@1#cursor-governance`, and names exact `entrypoint.path: skills/l9-strategic-plan/SKILL.md` at `skill_version` `1.0.0`.

Consumer procedure for the admitted `@2` binding:
1. Pin the actual commit and the `skills/l9-strategic-plan/SKILL.md` SHA-256; verify the skill directory and registered GitHub repository coordinate.
2. Resolve `l9.domain-consumer-binding/strategic-planner@2` as the current consumer binding: kind `skill`, identity **`strategic-planner`**, skill `l9-strategic-plan`, `skill_version` `1.0.0`, `repository_ref` resolving `l9.repository-registry/global@1#cursor-governance`, and exact `entrypoint.path: skills/l9-strategic-plan/SKILL.md`.
3. Preserve the six required domains from `@1`: `strategic-value@1`, `architecture@1`, `signals@1`, `governance@1`, `evidence-provenance@1`, `capabilities-dependencies@1`. The conditional domains load on explicit task requirements only: `contracts-conformance@2` and `identity-attribution@1` (`@2`'s declared conditional set). `contracts-conformance@1` was `@1`'s conditional domain; since `.github` v3.46.0 (ADR-043 D12) it is non-producible and is superseded by `l9.projection/contracts-conformance@2`, so never load or cite `@1`. The full IDs carry `l9.projection/` prefixes. In planner mode a conditional domain is loaded with `planner_mode.py load-conditional --ref <ref> --task-requirement <text>`, which reads it only when the mode is ACTIVE and that binding's verifier reports `ADMITTED_AND_CURRENT`.
4. Adjudicate all **14** uncovered predecessor selections against exact canonical records and decide `retain`, `equivalent`, or `separately_required`; do not silently discard either authority or game-theory content. See below. A domain-set profile is not a drop-in replacement until the migration proof exists.
5. Use the real Semantic Compiler at an admitted compatible revision to produce the actual domain source projections, composed artifacts, individual receipts and compatibility/provenance evaluation for the binding; no synthetic or ChatGPT-authored PASS receipts.
6. Verify the composed inputs at the installed skill in **both** Cursor-Governance and ChatGPT as distinct host/installation tests, with pinned skill source, artifact digests, canonical source commit, and source-class coverage. Record failures and absent capabilities as BLOCKED. Admission of `@2` is not activation: the bundle `generated/governance/domain_bindings/strategic_planner/`, its compiler artifacts/receipts and consumer replay remain separately required gates. Only after this may the distribution be described as **consumer bound**.
7. Repackage this skill **with the verified projection materials and machine-readable receipt/lock** and upload the exact versioned distribution to ChatGPT. If ChatGPT host integration requires a separate identity or source declaration, record that correspondence instead of assuming it.

The producer places the `@2` bundle at `generated/governance/domain_bindings/strategic_planner/` (`tools/authority/produce_projection_bundle.py`). No bundle or receipt is authored by this skill pack.

## Predecessor migration closure, 14 exact selections

The `.github` evidence at `docs/candidates/domain-projection-architecture-v1/evidence/migration_equivalence.json` identifies **2 authority_model** paths:
- `$.strategic_authority`
- `$.strategic_cognition_authority`

And **12 vocabulary** paths:
- `$.terms.actor_response_model`
- `$.terms.conditional_best_response`
- `$.terms.deviation_gain`
- `$.terms.equilibrium_assessment`
- `$.terms.incentive_bearing_commitment`
- `$.terms.incentive_compatibility`
- `$.terms.information_disclosure_decision`
- `$.terms.policy_exploitability`
- `$.terms.strategic_game_model`
- `$.terms.strategic_interaction`
- `$.terms.strategic_interaction_assessment`
- `$.terms.strategy_profile`

**Candidate disposition, not proof:** the two authority coordinates are carried by `l9.projection/strategic-planner-value@2` (both paths are in its `authority_model` selection and in the committed bundle `generated/governance/strategic_planner_value/`), with the applicable Plan Keeper authority context; `l9.projection/strategic-planner-value@1` is retained for historical replay only and is never current law. Retain `l9.projection/strategic-planner-interaction@1` for the twelve game-theory terms when strategic interaction analysis applies; it has no successor and no committed bundle here, so those twelve are not migrated. Reconcile source selection by task, prove equivalent or retained coverage, then declare any old selector retired. Do not force all tasks into quantified Strategic Value or GT analysis. The Plan Keeper profile `l9.projection/strategic-planning-context@2` is not automatically the Planner skill's binding.

## Canonical compatibility boundary

The binding references `l9.contract/domain-composition-compatibility@1` and `l9.contract/domain-composition-provenance@1`. Required checks include exact domain profile identities/digests, common governing revision or explicit compatibility, source identity/equivalence, required dependency closure, preserved Unknown, and source/profile/binding/contract/engine provenance. Invalid, missing, or stale inputs must not be treated as compatible. Compiler feature presence is **not presumed** from package version; execute an actual contract test. No duplicate selector engine, composer, or ad hoc profile JSON in this skill.

## Acceptance states

- `SOURCE_NOT_REGISTERED`: Cursor-Governance entrypoint has not been committed/resolved.
- `BINDING_NOT_ADMITTED`: successor is proposed, not admitted.
- `PREDECESSOR_MIGRATION_UNRESOLVED`: some of the fourteen selectors have no proven disposition.
- `PROJECTION_NOT_VERIFIED`: compilation/receipt or consumer replay is absent, failed, or stale.
- `CONSUMER_VERIFIED`: independently verified current source, projection and consumer replay with exact receipts, without asserting strategy admission.

Each blocked state is truthful and useful. Local tests of this ZIP prove **skill packaging and existing scripts only**.
