# D3-SONAR — retire SonarCloud from Cursor-Governance

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Decision CL4 = A: retire SonarCloud org-wide,
with no upgrade. This lane is the Cursor-Governance side.

## Inventory (main @ f77678d, 2026-12-08)

| Obligation | Where | State before this lane |
|---|---|---|
| Deep entrypoint workflow | `.github/workflows/sonarcloud.yml` | Dispatch-only. l9-ci-core's nightly planner dispatches it (`deep_contract=cursor-governance-deep/v1`). It calls Core `run-sonar@4185d917…` (l9-ci-core #301) with `quality-gate: blocking` on `coverage.xml`. All 18 runs since 2026-11-21 failed at "Tests with coverage", so the SonarCloud Scan step was skipped. The last successful run was 2026-11-20. |
| CI scanner config | `sonar-project.properties` | Project `Quantum-L9_Cursor-Governance`, org `quantum-l9`; exclusions plus four `pythonsecurity` ignores on PE core. |
| Automatic Analysis config | `.sonarcloud.properties` | Same keys, kept in lockstep. |
| Workflow contract test | `ops/scripts/tests/test_sonarcloud_workflow.py` | Pins the removed workflow. It was also the docs-only "critical witness" in `ops/scripts/run_python_test_suites.py`. |
| Sanctioned Core edge | `ops/scripts/tests/test_l9_analysis_governance.py` | Allowed exactly one Core edge: `sonarcloud.yml` → `run-sonar`. |
| Root-file registry | `ops/config/root-file-protection.json` | Registered both properties files (managed tier). |
| PR-coverage baseline | `ops/config/pr-test-coverage-baseline.json` | Pinned the workflow test. |
| Scanner-config list | `tests/ops/scripts/test_makefile_capability_graph.py` | Listed both properties files. |
| Architecture doc | `ARCHITECTURE.md` | Listed `sonarcloud.yml`. |
| Required checks | ruleset on `main` | No Sonar context. The required checks are Analyze (central Core), Lint and Type Check, Test Suite, Root-file append-only gate, governance-self-check and repo-hygiene. Nothing to remove at ruleset level for this repository. |
| Secret | `SONAR_TOKEN` (Actions secret; Infisical capability `sonar.read_issues` in `ops/secrets/`) | Read by the workflow and by the readers below. |

**Readers left in place.** They are not workflow or config, and each stands down
when `sonar-project.properties` is absent:

- `ops/ci_parity/sonar_status.py` and the post-push refresh in
  `environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py`.
- `skills/l9-pr-remediation/scripts/sonar_fetch.py` and the skill's Sonar
  census, which is "Always when `sonar-project.properties` exists".
- The `sonar` capability in `ops/secrets/capabilities.yaml`.
- The bootstrap Sonar identity in `ops/scripts/bootstrap_agent_environment.sh`,
  which reports "workspace declares no sonar-project.properties".
- Docs that describe the token plane: `AGENTS.md`, `INVARIANTS.md` and
  `docs/DEGRADED_MODE_CONTRACT.md`.

Retiring these is a separate decision, not taken here.

Historical campaign records, plans and briefs under `docs/campaigns/`,
`docs/plans/` and `docs/handoffs/` are dated records and stay unchanged. The
`S8541/S8544` comments in `l9-lint-test.yml` and `validate-org-policy.yml`
remain as rationale for the frozen, binary-only installs they explain.

## Change

1. Removed `.github/workflows/sonarcloud.yml`, `sonar-project.properties`,
   `.sonarcloud.properties` and `ops/scripts/tests/test_sonarcloud_workflow.py`.
2. `test_l9_analysis_governance.py`: no Core edge is sanctioned any more. Any
   workflow reaching into `Quantum-L9/l9-ci-core/`, including the old
   `run-sonar` shape, is a repo-local caller. A new test asserts that the
   workflow and both config files are absent.
3. The docs-only critical witness is now `test_l9_analysis_governance.py`,
   which is also a workflow-governance contract and runs as a script.
4. Registry, baseline, scanner list and `ARCHITECTURE.md` entries are dropped.

## Coverage map (what Sonar provided here → what covers it now)

Sonar here was a nightly deep scan that had not completed since 2026-11-20. The
map names the closest existing control and says where it is not equivalent.

| Sonar control | Covered now by | Equivalence |
|---|---|---|
| Python bug and code-smell rules | Ruff check and format (Lint and Type Check, required, every PR); mypy (advisory) | Partial. Different rule sets: Ruff does not do Sonar's cognitive-complexity or some bug-pattern rules. |
| `pythonsecurity` taint rules (S2083 path injection, S8707, S6350, S6096 — the classes ignored on PE core) | CodeQL default suite on every PR (`codeql / Analyze (python)`); CodeQL `security-extended` nightly (`codeql-nightly.yml`); bandit (severity ≥ high) and Semgrep (`p/secrets`, `.semgrep/l9-pr.yml`) in the `make pr` security gate | Analogous, not rule-for-rule. CodeQL's path-injection and command-injection queries are the counterparts. |
| Secrets rules | gitleaks, GitGuardian, Semgrep `p/secrets` | Covered by dedicated scanners. |
| GitHub Actions rules (S8541/S8544, unpinned or source installs) | `sha-pins` and `actionlint` checks; the existing `--frozen --no-build` and `--only-binary` convention | Partial. Action SHA pinning is enforced; install pinning is a convention with no automated check. |
| Nightly full suite with coverage (the entrypoint's test step) | `l9-lint-test.yml` "pytest full suite with coverage (nightly and on demand)", 06:37 UTC; "Analyze (central Core)" runs the full suite on every PR | Covered: the same `run_python_test_suites.py --profile ci`. |
| Coverage quality gate (`quality-gate: blocking`) | None | Gap. Coverage is measured nightly but not gated, and no `--cov-fail-under` exists. The Sonar gate was last evaluated 2026-11-20. |
| Duplication detection | None | Gap, accepted under CL4 = A (no upgrade). |

## Operator-only (listed, not attempted)

- Revoke `SONAR_TOKEN`: the Actions secret on this repository, and the
  Infisical entry if the readers above are retired.
- Ruleset level: no Sonar required check exists on this repository's `main`.
  Other repositories' rulesets are not inspected here.
- Delete or archive the SonarCloud project `Quantum-L9_Cursor-Governance` in org
  `quantum-l9`.

## Sonar setup in other repositories (found, left untouched)

From an org-wide code search on 2026-12-08:

- **Core dispatch** — l9-ci-core `.github/nightly/deep-entrypoints.json` still
  lists `cursor-governance-deep/v1`, so its nightly dispatch will fail once this
  workflow is gone. Retire the entry there, alongside
  `docs/nightly-deep-consumer-contract.md`, `.github/actions/run-sonar/` and
  `.github/workflows/self-sonar.yml`.
- **`sonar-project.properties`** — Cognitive.Engine.Graphs, DeckhouseOdoo,
  Enrichment.Inference.Engine, L9_Original_Repo, l9-ci-core and l9-pr-repair.
- **`.sonarcloud.properties`** — SEO-Bot, Website-Bot, l9-conformance and
  l9-constellation-topology.
- **Sonar workflows or steps** — Cognitive.Engine.Graphs `sonar.yml` and
  `supply-chain.yml`; Enrichment.Inference.Engine `sonarcloud.yml` and
  `ci.yml`; l9-ci-core `self-sonar.yml` and `self-ci.yml`; l9-pr-repair
  `pr-checks.yml`; L9_Original_Repo `enhance-ci-pipeline.md`.

## Acceptance

- `git grep` finds no Sonar workflow or config in this repository; the evidence
  is in the PR body.
- Every Sonar control is mapped above.
- Required CI is green without Sonar; no required check named Sonar.
- `test_l9_analysis_governance.py` pins the retirement and passes.
