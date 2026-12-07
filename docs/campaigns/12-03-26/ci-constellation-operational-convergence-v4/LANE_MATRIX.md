# Lane matrix — revision 4, amendment A1

Execution order: [`FRONTIER.md`](FRONTIER.md) (rendered). This matrix gives write ownership.

**Amendment A2 (2026-12-05).** The wave tables below are the A1 dispatch plan, kept as written. The live
state of each order is in its `lane_state` (rendered into [`lanes/`](lanes/) and the lane-state column of
[`FRONTIER.md`](FRONTIER.md)); evidence is in
[`evidence/RECONCILE-2026-12-05.md`](evidence/RECONCILE-2026-12-05.md). Only S-MYPY and ADV-DIGEST are still
launchable. A merged lane holds no write claim.

Lanes recorded by A2, all merged:

| Order | Repository | PR | Write paths | Cases |
|---|---|---|---|---|
| CORE-432 | l9-ci-core | #433 `bf1e962b` | `org-ci.yml` and `security.yml` pip-audit evidence roots, re-rendered `nightly-sink.yml` / `promotion-canary.yml`, `tools/nightly_sink.py`, four test files | S13 |
| CORE-OBS-SHADOW | l9-ci-core | #434 `7d41ba9b` | `central-semgrep.yml` shadow producers, re-rendered `nightly-sink.yml` / `promotion-canary.yml`, `.l9/sdk-compatibility.yaml`, `Repo.mk`, `tests/fixtures/assurance-observations/`, two test files | A07 |
| CONF-G1 | l9-conformance | #12 `42dcd69a` | `l9_conformance/closure.py`, `tests/test_closure_data_files.py`, `Repo.mk` | H06 |

Source of truth: [`campaign.json`](campaign.json) `orders`. Lane specs: [`lanes/`](lanes/); launch briefs
for launchable orders: [`briefs/`](briefs/). Both are rendered by `tools/render_lanes.py`.

## Wave 1 — launchable now (independent writers)

| Order | Repository | Base / PR | Exclusive write paths | Cases |
|---|---|---|---|---|
| INT-DEEP | l9-ci-debt-intelligence | `3838b5a6`, new | `tests/architecture/test_publication_boundary.py` | S07, S11 |
| SDK-154 | l9-ci-sdk | existing #154 | `tests/repository/test_pr_test_coverage.py` (82–104, `_collected_files`) | S03, S04, S05 |
| CORE-419 | l9-ci-core | existing #419 | `tools/pr_expense_guard.py` (selection presentation) | S03, S05 |
| CORE-SHADOW | l9-ci-core | stacked on #420 `ad1f9e6d` | `tools/shadow_mismatch.py`, `tests/tools/test_shadow_mismatch.py` | S02, S09 |
| RES-FEEDBACK | l9-ci-debt-resolver | `4da3302d`, new | `.github/workflows/resolver-feedback.yml`, `tests/feedback/test_feedback_workflow_bundles.py` | E01, E02 |
| RES-VALIDATE | l9-ci-debt-resolver | `4da3302d`, new | `validation/{json_gateway,service,models,protocol}.py`, new `validation/graph.py`, `runtime/remediation_service.py`, `tests/validation/` | V01–V05 |
| LSP-PKG | l9-ci-debt-lsp | `2f912a7d`, new | `server.py` `SCHEMA_ROOT`, `cli.py` `schema_root()`, `pyproject.toml` force-include, `tests/publication/test_installed_wheel.py` | L11 |
| INT-OUTCOME | l9-ci-debt-intelligence | `3838b5a6`, new | new `effectiveness/outcomes.py`, one `cli.py` subcommand, new `tests/effectiveness/test_outcomes.py` | M01–M04, M06 |
| PR-ACTIVATE | l9-pr-repair | `921b2fc4`, new | stamp output (`--inherit all`; delete `requirements-ci.txt` and `.pre-commit-config.yaml` first), new `Repo.mk` and `deep-plan.yml`, delete `l9-nightly.yml`, `.gitignore` line, #58's `l9-analysis.yml` hunks, `l9-lint-test.yml` pytest step, `pr-checks.yml` line 70, lint-only fixes in `src/pr_repair/` | PR01, PR05, S08 |
| T-PROBE | l9-ci-sdk (read-only) | `e9407b71` | none (receipt only) | T01, T02 |
| S-MYPY | resolver, lsp, intelligence | heads above | none (measurement receipt) | S10 |
| ADV-DIGEST (A1) | l9-ci-core (read-only) | `e59d14cb` | none (receipt only) | T04 |
| SDK-EVAL-API | l9-ci-sdk | `e9407b71`, new | one new Proposed ADR in `docs/adr/`, a row in `docs/adr/README.md`, regenerated `MANIFEST.md` | B01, B02 (on acceptance) |

PR-ACTIVATE shares files with open PRs it does not own: #102 (operator) and #96 (dependabot) on
`pr-checks.yml`, #97–#100 (dependabot) on `l9-analysis.yml`. `make pr`'s merge-tree probe decides; a
textual conflict routes to that PR's owner (D18).

Same-repository pairs in wave 1 (INT-DEEP/INT-OUTCOME; RES-FEEDBACK/RES-VALIDATE; CORE-419/CORE-SHADOW)
have disjoint paths; the verifier proves it.

## Wave 2 — waits on a named order

| Order | Waits for | Write paths |
|---|---|---|
| INT-LISTENER-REPIN | RES-FEEDBACK merged | listener reusable-workflow pin only |
| RES-KNOWLEDGE | RES-FEEDBACK merged (producer proof resolved by NF17, A1); also needs an `l9.intelligence-feedback-event/v1` schema change in Intelligence | `resolver-feedback.yml`, `cli.py`, `tests/feedback/` |
| LSP-EMIT | LSP-PKG merged (shares `server.py`) | activation, `server.py` publish path, `capabilities.py`, `tests/telemetry/` |
| CORE-DEEP-ADMIT | PR-ACTIVATE merged + sibling reservation (D21) | one row in `.github/nightly/deep-entrypoints.json`, one section in `docs/nightly-deep-consumer-contract.md` |

## Wave 3

| Order | Waits for |
|---|---|
| INT-EMIT | T-PROBE receipt + SDK-EVAL-API accepted |

## Owner decisions and proof requests (no agent writes)

CORE-ATTEST, SDK-REL-2 and the acceptance of the SDK-EVAL-API ADR (OWNER_DECISION); I-READBACK and
RES-KNOWLEDGE (PROOF_REQUEST). See README.

## Merge order

Within Core: #420 → CORE-SHADOW; CORE-419 independent. Within LSP: LSP-PKG → LSP-EMIT. Within Resolver
and Intelligence: any order (disjoint), then INT-LISTENER-REPIN and RES-KNOWLEDGE after RES-FEEDBACK. PR Repair:
PR-ACTIVATE → CORE-DEEP-ADMIT. Merging is not authorized by this campaign (D24).
