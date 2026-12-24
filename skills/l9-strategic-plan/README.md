# l9-strategic-plan

**Proposed repository source of truth:** `Quantum-L9/Cursor-Governance/skills/l9-strategic-plan/`.
This package is a successor of the installed ChatGPT `strategic-planner` baseline. It is **not** a successor to Cursor's `l9-plan` or `l9-plan-simple`, which own execution planning.

## Scope

Preserves the baseline's strategic reasoning, graph continuity and bounded plan revisions; all original validation scripts and tests remain included. Adds owner-and-host separation, canonical domain-binding handoff, and governed `l9-graphiti-memory` integration guidance. The skill owner is Cursor-Governance; global L9 semantics live in `.github`, and Plan Keeper strategy admission stays external.

## Owner handoff

Steps 1 and 2 of the original handoff are done; the rest are open and are tracked below.

1. **Done.** The pack is committed and registered at `Cursor-Governance/skills/l9-strategic-plan/` (`ops/generated/skill-registry.json`), tier `explicit_only`. It is driven by the opt-in `/planner` mode (`commands/planner.md`, `governance/planner-mode/MODE.yaml`).
2. **Done.** `l9.domain-consumer-binding/strategic-planner@2` is the admitted successor of the blocked `@1` (`Quantum-L9/.github` v3.60.0, ADR-052). `@1` stays admitted and immutable; do not edit it. See `references/l9-consumer-binding.md` for the 14 predecessor selector dispositions and the six required and two conditional domains.
3. **Produced; activation blocked upstream.** The binding-level bundle `generated/governance/domain_bindings/strategic_planner/` is committed (#2345). `tools/authority/produce_projection_bundle.py` produced it with the real Semantic Compiler; nothing in it is written by hand. Its `binding.lock.json` records `activation.status: blocked` on `cross_domain_composition: not_produced`, because the producer exposes no composition across the binding's domain set (`Quantum-L9/.github`, `docs/candidates/domain-projection-architecture-v1`). The compiler revision in the lock is `caller_asserted`, and no CI job replays this bundle; `tests/ops/autonomy/test_strategic_planner_binding_bundle.py` checks its structure only. Planner mode verifies each required domain projection on its own; that is not this bundle.
4. **Open.** Binding the installed host to the exact source revision and publishing a ChatGPT distribution with the verified projection material.
5. For memory, use `references/l9-memory.md`. Reuse Memory's existing ingestion and topology publication interfaces; never use Supabase or direct graph writes.

## Existing tests (local, structural only)

Run from the `scripts/` directory: `python -m unittest discover -s . -p 'test_*.py'`. For a working-plan ZIP with a predecessor, invoke `validate_working_plan.py` with real predecessor and caller-authored policy. For applicable quantified Strategic Value work only, `verify_sv_binding.py` demands the actual compatible compiler and the admitted projection artifacts. `strategic-planner-value@2` is the current generation (`CURRENT_GENERATION`); `@1` verifies only as `HISTORICAL_BINDING_VERIFIED`. Its lock is not proof of active consumer binding.

## Distribution status

Statuses are for the repository at the commit that carries this file. A row says `NOT_RUN` until its own evidence exists; a green unit test is not that evidence.

| Item | Status | Evidence |
|---|---|---|
| Committed and registered in Cursor-Governance | done | `ops/generated/skill-registry.json`, `skills/AUTONOMY_MANIFEST.yaml` |
| Canonical binding successor `strategic-planner@2` admitted | done | `Quantum-L9/.github` `docs/semantic-foundation/v3.60.0/admission-decision.json` |
| Required domain projections verified in planner mode | per session | `planner_mode.py on` then `consume` (`ADMITTED_AND_CURRENT` for every required binding) |
| Binding-level bundle | produced; activation `blocked` (`cross_domain_composition: not_produced`) | `generated/governance/domain_bindings/strategic_planner/binding.lock.json` |
| Consumer replay of the binding-level bundle | **NOT_RUN**: no CI job replays it |  |
| Strategic Value context `strategic-planner-value@2` | bound; loads on a task requirement | `governance/projection-bindings/strategic-planner-value.yaml`; `planner_mode.py load-conditional` returned `LOADED` on main `a94894b` (2026-12-24) |
| Memory round-trip of a Plan revision | **NOT_RUN** |  |
| Fresh-session behavioral evaluation (`references/acceptance-probes.md`) | **NOT_RUN** |  |
| ChatGPT distribution published and pinned | **NOT_RUN** |  |
