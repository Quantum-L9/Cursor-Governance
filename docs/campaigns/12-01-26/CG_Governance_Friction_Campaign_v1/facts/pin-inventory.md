# Pin inventory: Cursor-Governance rows (PIN-INV)

Rows read only, at `main` @ `8a5ac6f8`, by the l9-ci-core CTO's builder C (session_013kCcgKZEVHrFQB29xBzmre, 20:16:54Z),
relayed to the Cursor-Governance CTO on 2026-12-01 at 20:57Z. **Reported, not re-verified here**, except the rows
marked "checked". The full multi-repository table is in that builder's transcript.

| Pin | Where | Guard | How it advances | Note |
|---|---|---|---|---|
| l9-graphite-memory 3.0.1 / `96ed99eb` + wheel sha256 `4822b889…` | `ops/config/memory-binding.json:7,36,68-73`; mirrored in `pyproject.toml:32,36`, `uv.lock`, the epoch file, `memory-receipt-contract.json:8-9` | `test_runtime_binding.py`; `test_canonical_epoch.py` (no sha/digest compare); receipt contract untested | by hand, one atomic rebind PR, gated by `memory-cross-repo.yml` | law §8.14/§8.4/§8.7. `AGENTS.md:2586` still says 2.6.0 (memory campaign CG-PIN owns it) |
| .github governance workflows `02ea092a` | `.github/workflows/governance.yml:39,46` | only `validate_workflow_action_pins.py` (40-hex form) | by hand | header :5-9 names `ops/governance-v1-pin.txt`, `ops/test-distribution-triggers.js`: absent here, so the three-way check never runs; managed file, owner .github (checked) |
| Core run-sonar `4185d917` | `sonarcloud.yml:247` | `test_sonarcloud_workflow.py:30` | by hand | |
| SDK `4a887396` | `ops/ci_parity/tools.yaml:100,113` | `test_manifest_install.py::test_l9_ci_tracks_core_sdk_compatibility_default_revision` | `install.py` reads Core main live, falls back to this pin with a warning; `validate_manifest.py --remote` warns only | **stale**: Core's default is `7de738e9` since L9b (merged 20:41Z, `01a053cf`). Follows Core, never leads (`AGENTS.md:2655`) |
| Semgrep 1.186.0, pip-audit 2.9.0 | `tools.yaml:78,151` | semgrep only | by hand, after Core | |
| Core release engine `499268ce` | `ops/config/release-core.json:5` | none | by hand | |
| Core runtime contract + make facade `20261b6e` + sha256 | `core-org-runtime-contract.source.json:5`, `test_makefile_capability_graph.py:42` `FACADE_CORE_REF` | `test_core_contract.py` | by hand | the two sha copies are not cross-checked |
| 14 projection bundle locks | `generated/governance/*/bundle.lock.json` | `l9-projection-bundle-trusted-replay.yml` | `tools/authority/produce_projection_bundle.py` | pin .github `f8e44d15` / `f585547c` / `dd780b95` / `08b2d072`, compiler `eeac5d28` v0.10.0 |
| Admitted profiles .github `69134217` / `3dcdeaae` / `dcd9d009` | `operating-plane-v2.yaml:29,54` | none across :29 / :54 | | |
| Canonical identity .github `9b27869d` | `canonical_identity.receipt.yaml:7` | a workflow marks it STALE vs .github main | opens no PR | |
| ORG_INVARIANTS .github `ec3f5c67` | `ORG_INVARIANTS.yaml:63` | `validate_org_policy.py:41` refuses a non-SHA ref | | copies in `org-invariants.yaml:13`, `ASSERTION_TYPES.yaml:13`, `CANONICAL_LAW.md:34` not cross-checked |
| Org PR template .github `dd780b95` + sha | | | `sync_org_pr_template.py` | |

Floating references: ci-parity reads Core main (hand-pin fallback); `~/.l9/authority/.github` is fast-forwarded at
SessionStart; .github `secret-drift.yml:78-79` checks out Cursor-Governance `main` unpinned.

## Composer pin cycle

.github pins Cursor-Governance's composer at `5039c379` (`governance-pr.yml:90,119` and four more workflows, tested by
.github `ops/test-distribution-triggers.js:341-399` and `ops/test-fetch-composer.js`); Cursor-Governance's vendored
fixture names `1a57fe7b`; Cursor-Governance pins .github at `02ea092a`. Convergence is recorded as
`MERGE_DEPENDENCY_PENDING` in `ops/scripts/tests/fixtures/org_pr_gates/manifest.json:9`. Each side's advance waits on
the other's merge: a cycle that only a coordinated pair of PRs (or PIN-LAW automation) breaks.

## PIN-LAW code lane inputs (credential)

Listing secrets is refused by the proxy (`repos/.../actions/secrets`, `orgs/.../actions/secrets`: 403). Workflows on
`main` reference only `secrets.GH_TOKEN` (`l9-canonical-identity-projection.yml:161`,
`l9-projection-bundle-trusted-replay.yml:185,194`, `memory-cross-repo.yml:142`), `secrets.L9_GITHUB_READ_TOKEN`
(`l9-canonical-identity-projection.yml:84`, `l9-projection-bundle-verify.yml:142,250`) and `secrets.SONAR_TOKEN`
(checked). Default for the pin trigger: the built-in `GITHUB_TOKEN` with `contents: write, pull-requests: write`, no
new secret, not a ruleset bypass actor (G34 holds). Open before build: a `GITHUB_TOKEN` merge triggers no further
workflow runs, so the default-branch push workflows would not run on an automated pin merge. Options for the operator:
(a) accept, relying on the upstream canary and the next PR's run; (b) a `workflow_run` or schedule follow-up; (c) an
operator-named App token. `GH_TOKEN`'s scope is UNKNOWN; it is not reused without the operator naming its scope.
