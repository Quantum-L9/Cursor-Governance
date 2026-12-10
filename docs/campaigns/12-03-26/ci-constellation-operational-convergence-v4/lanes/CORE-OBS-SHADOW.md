<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-OBS-SHADOW — phase A, wave 1, READY_LOCAL

- Repository: `l9-ci-core`
- Base: `PR #434 head 18935048010d97d0e4862a757a388e39597aac0b`
- PR ownership: merged: l9-ci-core#434
- Order dependencies: none
- Work units (V3): CO-06, AS-05
- Acceptance cases: A07
- Findings: NF29
- Authority: Operator decision D28:B in the CTO decisions record (numbered apart from this pack's D28), as quoted in Core #434; run without a lane file; recorded by V4-RECONCILE (amendment A2). D19 binds it.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-core#434: merged as `7d41ba9bd3b9ba9541f759fe07fbde2ada6d8a8f` into main; PR head `18935048010d97d0e4862a757a388e39597aac0b`, audited head `18935048010d97d0e4862a757a388e39597aac0b`

## Frontier (amendment A4)

- Rank: 4 (with CORE-432, CORE-OBS-SHADOW, CONF-G1)
- Objective: Lanes run without a lane file, recorded by amendment A2
- Unlocks: pip-audit no longer fails on immutable specimens (S13); first real Assurance observations in shadow (A07); conformance closure data files (H06)
- First real consumer: Quantum-L9/l9-semantic-compiler-engine pip-audit; Assurance shadow comparison; l9-conformance closure runs
- Remaining blocker: merged (Core #433 bf1e962b, Core #434 7d41ba9b, l9-conformance #12 42dcd69a); S13, A07 and H06 need a post-merge witness and an independent repeat (D23) (owner: independent auditor)

## Required behaviour

The central scan runs three real Assurance evidence producers in SHADOW with the SDK's existing projectors: `l9-ci observation project-mandatory-findings --input <finding bundle>`, `project-sdk-validation --input <finding bundle>` and `project-repository-metadata --repository-root . --tracked-only`, all bound to the same --revision (github.sha), --run-id, --attempt and --configuration-digest, with --mode shadow. The observations leave the job only as the artifact `l9-assurance-observations-shadow-<matrix-id>-<attempt>` plus summary lines; no step reads them and nothing gates on them. Missing evidence is never a pass: an absent or empty bundle, or a bundle/validate step that did not succeed, emits no observation for that check.

## Allowed write scope

- .github/workflows/central-semgrep.yml (shadow producers)
- .github/workflows/nightly-sink.yml (re-rendered by its tool)
- .github/workflows/promotion-canary.yml (re-rendered by its tool)
- .l9/sdk-compatibility.yaml
- Repo.mk
- tests/fixtures/assurance-observations/ (new)
- tests/repo_execution/test_core_self_hosting.py
- tests/workflows/test_assurance_shadow_observations.py (new)

## Read-only dependencies

- none

## Prohibited

- reading an observation in any step, gate or required check
- emitting an observation for absent, empty or failed evidence
- any consumer repin or new required input (D19)

## Witnesses

- Known-bad: Assurance has no real evidence producers (Core issue #144): the central scan emits no Assurance observation
- Known-good: a central scan run uploads l9-assurance-observations-shadow-<matrix-id>-<attempt> projected from its own finding bundle, with every check verdict unchanged

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/workflows/test_assurance_shadow_observations.py
- python -m pytest tests/repo_execution/test_core_self_hosting.py
- make test (Core make-v1 facade)

## Acceptance

A post-merge central scan run uploads the shadow observation artifact projected from its real finding bundle, no step reads it, and no consumer verdict changes (D19); repeated by an independent auditor (D23).

## Stop conditions

- An observation would be read by a gate or required check
- Shadow production would need a consumer repin

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
