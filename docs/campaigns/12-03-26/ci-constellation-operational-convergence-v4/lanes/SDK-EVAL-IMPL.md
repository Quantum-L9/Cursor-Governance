<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# SDK-EVAL-IMPL — phase B, wave 2, WAITS_ORDER

- Repository: `l9-ci-sdk`
- Base: `SDK main at execution (ADR 0026 merged as 6faf06a0da43cd4aab0de36cc7495ed1a7c6eb90, or later)`
- PR ownership: merged: l9-ci-sdk#161
- Order dependencies: SDK-EVAL-API (ADR 0026 accepted under operator decision D10, merged as 6faf06a0)
- Work units (V3): SD-04
- Acceptance cases: B01, B02
- Findings: F11, F23, U06
- Authority: ADR 0026 (`docs/adr/0026-public-source-evaluator.md`), accepted as written under operator decision D10 on 2026-12-04; D24 note: the operator approved merging ADR 0026 and its implementation under existing governance.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-sdk#161: merged as `a187568607733655a24cd153ad42fb6159cee9ff` into main; PR head `7eebdad4900812f4035c171e170ff8e02ca7be22`, audited head `7eebdad4900812f4035c171e170ff8e02ca7be22`

## Frontier (amendment A2)

- Rank: 3 (with SDK-EVAL-IMPL, LSP-SDK-BIND, E2E-EDITOR-SDK)
- Objective: Implement accepted ADR 0026 and bind the editor to it (operator decision D10)
- Unlocks: B01-B03, B05-B07; INT-EMIT executability (D22); a real LSP diagnostic
- First real consumer: l9-debt-lsp AnalysisSession
- Remaining blocker: SDK #161 a1875686, LSP #96 7a3ae4c7 and LSP #98 76c3778c merged; the final editor-to-SDK E2E (B05, B07) on LSP main 76c3778c has not run (owner: E2E-EDITOR-SDK lane (agent); independent repeat (D23))

## Required behaviour

Implement ADR 0026 as written: a new public package `l9_ci.evaluation` exporting exactly `SOURCE_EVALUATION_PROTOCOL`, `SOURCE_EVALUATION_SCHEMA_VERSION`, `PackRuleset`, `SourceEvaluation`, `SourceEvaluationError` and `evaluate_source`, built on the existing `execute_and_normalize` sequence and `SemgrepProvider` over a private 0700 temporary tree that holds only `content` at `path` and is deleted in `finally`. Packaged profiles only; defense-pack rules run as a separate, add-only, digest-bound second execution. `complete=False` with no findings never means clean. Add the `.l9/public-api.yaml` row and exact-export tests, and the ADR's minor package version bump. Auditor tests may be appended under a `# --- Auditor findings` block in any test file the lane touches, as auditor-1 did on SDK #161; the builder never edits that block.

## Allowed write scope

- l9_ci/evaluation/
- l9_ci/__init__.py (only if the package must be registered there)
- .l9/public-api.yaml (one package entry)
- pyproject.toml (minor version bump only)
- tests/evaluation/test_evaluate_source.py (the builder's main test file)
- tests/architecture/test_public_api.py (exact-export assertion for the new package)
- Repo.mk (PYTEST_FAST_PATHS gains tests/evaluation only)
- .l9/architecture.yaml (version bump)
- .l9/integration-contract.yaml (version bump)
- MANIFEST.md (regenerated)
- uv.lock (version bump)
- tests/architecture/test_version_alignment.py (version bump)
- tests/commands/test_observation_cli.py (version bump)

## Read-only dependencies

- l9_ci/pipeline/runner.py
- l9_ci/providers/semgrep/
- l9_ci/rulesets/semgrep/profiles.yaml
- docs/adr/0026-public-source-evaluator.md

## Prohibited

- a second scanner or copied scanner code
- changes to the provider SPI
- arbitrary --config, registry names or consumer-local rule files in `ruleset`
- changes to any existing public package's exports
- writing outside the private temporary tree

## Witnesses

- Known-bad: a pack that redefines a packaged rule ID, uses a Semgrep-wide option, a registry name or a remote include, or fails its digest is refused before anything runs; a failing pack execution leaves the profile's findings with `complete=False`; missing Semgrep gives `complete=False` with a `not_installed` failure; a Semgrep subprocess that inherits HOME or TMPDIR writes outside the private tree
- Known-good: B01: a real-Semgrep known-bad in-memory edit for a packaged L9 rule reports that rule's canonical ID at the edited line with `complete=True` and every `evidence_ids` entry resolves; the known-good edit gives no findings and `complete=True`. B02: `l9_ci.evaluation.__all__` equals its `.l9/public-api.yaml` entry and every existing public package's exports are unchanged. Temp-tree hygiene: nothing is written outside the private tree, and the tree is gone after return or raise

## Native validation (resolve from the target's Repo.mk before running)

- ruff check .
- ruff format --check .
- mypy l9_ci
- pytest -q tests/evaluation tests/architecture/test_public_api.py
- pytest -q tests/repository/test_pr_test_coverage.py
- make test-fast

## Acceptance

Every ADR 0026 acceptance condition (B01, B02, pack add-only, temp-tree hygiene) passes at the PR head with a real Semgrep and is repeated by an independent auditor (D23).

## Stop conditions

- Any acceptance condition needs a private-API consumer, a second scanner or an SPI change: amend the ADR first
- The minor version bump conflicts with the SDK-REL-2 owner decision on the untagged 2.0.0 (NF09)
- The builder edits a `# --- Auditor findings` block

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
