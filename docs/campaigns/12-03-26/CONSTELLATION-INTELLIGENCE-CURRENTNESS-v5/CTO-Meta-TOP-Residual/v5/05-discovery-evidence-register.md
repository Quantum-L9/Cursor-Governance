# Discovery evidence register

Each lane report is reproduced verbatim under [`evidence/discovery/`](evidence/discovery/), with commands, exit codes and file:line citations at the pinned SHAs. Probe scripts are under [`evidence/probes/`](evidence/probes/). All runs used exported copies or scratch git repositories; no clone was written and no repository, secret, ruleset or service was changed.

## Executed discriminating runs
| ID | What | Revision | Result | Class |
|---|---|---|---|---|
| EV-01 | `planner_mode.py on` / `status` | CG `e8c1bdc`, `.github` `95015fc` | ACTIVE; 7/7 ADMITTED_AND_CURRENT | EXECUTED |
| EV-02 | Memory connector health/capabilities/search | served 3.0.0 | healthy; projection disabled; no Strategic Plan record; `dot-github` refused | EXECUTED |
| EV-03 | V4 integrity + counts (`integrity.py`, `analyze.py`) | V4 zip `94081c83` | all hashes match; counts confirmed | EXECUTED |
| EV-04 | `validate_working_plan.py` on V4 | skill @ `e8c1bdc` | PASS_POLICY_ASSERTIONS_AND_STRUCTURE (49) | EXECUTED |
| EV-05 | Meta `npm ci`, build, lint, `validate:pr` | `540e13f` | exit 0; 3048 passed / 3 skipped; dist parity 363 files | EXECUTED |
| EV-06 | Meta real CLI packet with and without binding; adversarial repos (forged tree, foreign receipt, dirty worktree, untracked, deleted, gitlink, omitPatterns, malformed workflow/package.json, `go.mod`, oversize, non-UTF8, ignored-but-tracked) | `540e13f` | CLI rejects `--tracked-coverage` (exit 2); forged/foreign bindings pass validation; worktree bytes observed; unparsed → `complete` | EXECUTED |
| EV-07 | TOP compile of forged-binding Meta packets | `1adca2d` | exit 0 (accepted) | EXECUTED |
| EV-08 | Meta census of current tree; `tracked-check` on Meta itself | `540e13f` | 1210 leaves / 1209 indexed / 1 protected; tracked-check fails (`META_AUTHORITY_CONFLICT` ×4, index missing) | EXECUTED |
| EV-09 | TOP targeted modules (scope, occurrence, publication, blast radius, impact, input vector) | `1adca2d` | 255 passed, 1 skipped | EXECUTED |
| EV-10 | TOP full suite in a git checkout | `1adca2d` | 989 passed, 2 skipped (archive export: 9 env failures from missing `.git`) | EXECUTED |
| EV-11 | `probe_g03.py` against `reconcile_scope` | `1adca2d` | wrong-scope, one-of-two-support, complete-with-truncation and duplicate-scope cases all retire | EXECUTED |
| EV-12 | Meta 1.2.0 fixture → TOP compile/validate/plan | `1adca2d` | exit 0; `scope_observations: []`; no coverage in bundle | EXECUTED |
| EV-13 | `plan_id` vs `published_at` probe | `1adca2d` | plan_id changes when observations non-empty; effect keys stable | EXECUTED |
| EV-14 | TOP 1.1.0 plan → Memory `load_publication_plan` | TOP `1adca2d`, Memory `2b98bfa` | refused `extra_forbidden` (even empty scope); stripped+relabelled 1.0.0 accepted (61 candidates) | EXECUTED |
| EV-15 | Memory topology unit + e2e tests | `2b98bfa` | 98 passed (1.0.0 fixtures only) | EXECUTED |
| EV-16 | Memory C1/ops and release-container run logs | runs 47155182318…47174054413, rc-344 | image fixed on branch heads; release container `/readyz` failure v3.4.2–v3.4.4 | EXECUTED (log read) |
| EV-17 | TOP CI job logs 144146652609 and later `l9-pr-validate` | — | private Meta checkout git 128 on every run since 12-03 | EXECUTED (log read) |
| EV-18 | O10 baseline capture (`x25_baseline.py`) | pins | ruleset 21895545 active on both; workflows and `.l9/*` hashes recorded; Actions variables/secrets 403 | EXECUTED |
| EV-19 | Generator self-checks + negative controls (`gen_v5.py`, `neg_controls.py`) | this package | PASS; 6/6 mutations caught | EXECUTED |
| EV-20 | `validate_working_plan.py` on V5 (predecessor V4) | this package | see [`15-validation-receipt.json`](15-validation-receipt.json) | EXECUTED |
| EV-21 | Public C1 `GET /healthz` (no credential) | 2026-12-03T23:59Z | package 3.0.0, schema 2.2.0, store postgres healthy, projection none/disabled; agrees with DECISIONS.yaml U02-C1-SERVED (03:31Z) | EXECUTED (read-only) |
| EV-22 | Head re-pin via REST before packaging (`tools/head_census.py`, `tools/compare.py`) | 2026-12-04 | Meta `540e13f` and TOP `1adca2d` unchanged. Memory `2b98bfa`→`7e6568b`, 3 commits (3.4.5, `runtime.py` readiness only); no cited seam changed | EXECUTED |
| EV-23 | Recorded owner decisions for this campaign | CG `e8c1bdc` `docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml` | VIEW-OWNER, P3-TARGET, RELEASE-BEFORE-CI, ADR-ACCEPT, HX3 bound (see `11`); waves 1–2 merged (Meta #165–#181, TOP #72–#81); no campaign PR open | EXECUTED (read) |

## Not run (with reason)
- Meta full `npm run validate` and Biome `ci` — time-boxed; `validate:pr` ran. Required in M2/M3a lanes.
- TOP `make check` and generated-artifact `--check` — NOT RUN; required in TOP lanes.
- TOP local `uv sync`: host uv 0.11.32 vs pinned 0.13.8 (environment); plain venv used.
- Node 20 Meta build locally: install refused by session permission classifier; Meta CI evidence used instead.
- Non-empty-scope plan against Memory: fixture packets carry no coverage records (G02).
- Any credentialed C1, production or deployed-runtime probe is out of authorized scope (only the public unauthenticated `/healthz` was read, EV-21).

## Residual Unknowns
U-V5-01 exact commit of the C1 Memory build (version 3.0.0 is known, EV-21) · U-V5-02 whether TOP holds `L9_GITHUB_READ_TOKEN` / value of `L9_CONTROL_PLANE_ENABLED` · U-V5-03 l9-ci-core contents and central Analyze implementation (403) · U-V5-04 npm `devEngines` enforcement on Node 20 in TOP's workflow · U-V5-05 accountable Memory owner · U-V5-06 whether TOP consumes the admitted architecture projection anywhere (no evidence found).
