<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-432 — phase S, wave 1, READY_LOCAL

- Repository: `l9-ci-core`
- Base: `PR #433 head 24a26d08de4aa4bc790b64f68e4d7bc9106920e3`
- PR ownership: merged: l9-ci-core#433
- Order dependencies: none
- Work units (V3): CO-04
- Acceptance cases: S13
- Findings: NF27, NF28
- Authority: CTO assignment CORE-432 (Core issue #432), run without a lane file; recorded by V4-RECONCILE (amendment A2). D19 binds it.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-core#433: merged as `bf1e962b2f9b05e8e3cba90a67a9ba7fd3d3f27f` into main; PR head `24a26d08de4aa4bc790b64f68e4d7bc9106920e3`, audited head `24a26d08de4aa4bc790b64f68e4d7bc9106920e3`

## Frontier (amendment A2)

- Rank: 4 (with CORE-432, CORE-OBS-SHADOW, CONF-G1)
- Objective: Lanes run without a lane file, recorded by amendment A2
- Unlocks: pip-audit no longer fails on immutable specimens (S13); first real Assurance observations in shadow (A07); conformance closure data files (H06)
- First real consumer: Quantum-L9/l9-semantic-compiler-engine pip-audit; Assurance shadow comparison; l9-conformance closure runs
- Remaining blocker: merged (Core #433 bf1e962b, Core #434 7d41ba9b, l9-conformance #12 42dcd69a); S13, A07 and H06 need a post-merge witness and an independent repeat (D23) (owner: independent auditor)

## Required behaviour

The org pip-audit step stops treating manifests under a Core-declared evidence root as dependency manifests. The step env PIP_AUDIT_EVIDENCE_ROOTS (`Quantum-L9/l9-semantic-compiler-engine=tests/specimens`) is read at the workflow's own revision, never from consumer metadata; the repository match is case-insensitive. A changed manifest under `<root>/` is logged 'evidence manifest, not a dependency' and does not trigger the audit (`tests/specimens-x/` is not exempt). Any other manifest change still audits, and the audit target is unchanged (root). An event without a readable range still audits. A malformed root ('', '.', absolute, '..', trailing '/', or no '=') is a hard error (outcome=not_executed). The change is identical in org-ci.yml and security.yml; nightly-sink.yml and promotion-canary.yml are re-rendered by their tools; tools/nightly_sink.py maps github.repository to matrix.repository. For every undeclared repository the list is empty and the script takes today's path (D19).

## Allowed write scope

- .github/workflows/org-ci.yml (pip-audit evidence roots)
- .github/workflows/security.yml (pip-audit evidence roots)
- .github/workflows/nightly-sink.yml (re-rendered by its tool)
- .github/workflows/promotion-canary.yml (re-rendered by its tool)
- tools/nightly_sink.py
- tests/tools/test_advance_core_action_pins.py
- tests/tools/test_nightly_sink.py
- tests/workflows/test_org_ci_security_checks.py
- tests/workflows/test_security_pip_audit_lockset.py

## Read-only dependencies

- none

## Prohibited

- reading the evidence-root list from consumer metadata
- changing the audit target or the manifest trigger for an undeclared repository
- any new input, output, check name or consumer repin (D19)

## Witnesses

- Known-bad: Quantum-L9/l9-semantic-compiler-engine#98: the immutable specimen manifest tests/specimens/l9-state-354a177/pyproject.toml triggers pip-audit, which audits the lockless root and fails 'no locked set to audit' (run 47449925002, job 145448796791, as recorded in Core #433)
- Known-good: after the change a manifest change only under the declared evidence root is logged 'evidence manifest, not a dependency' and is not audited, while any other manifest change still audits the root and a malformed root is a hard error

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/workflows/test_security_pip_audit_lockset.py
- python -m pytest tests/workflows/test_org_ci_security_checks.py
- python -m pytest tests/tools/test_nightly_sink.py
- make test (Core make-v1 facade)

## Acceptance

A post-merge pip-audit run on Quantum-L9/l9-semantic-compiler-engine with a specimen-only manifest change does not audit, while a real manifest change still audits the root, with a D19 statement over #433's whole diff; repeated by an independent auditor (D23).

## Stop conditions

- The exemption would need consumer-supplied metadata or a consumer repin
- The trigger or audit target for an undeclared repository would change

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
