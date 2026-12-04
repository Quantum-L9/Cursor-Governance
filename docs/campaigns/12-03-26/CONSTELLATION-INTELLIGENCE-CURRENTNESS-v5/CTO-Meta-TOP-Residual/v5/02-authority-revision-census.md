# Authority and revision census (pinned 2026-12-03 ~23:30Z)

Each pin is an evidence locator, not a permission. Evidence class: EXECUTED (REST `gh api GET` or local `git rev-parse` after `git fetch`).

## Authority chain applied
| Rung | Source | Revision | Use in this plan |
|---|---|---|---|
| Canonical semantics | `Quantum-L9/.github` | main `95015fcb19fa5125073d38b1f706088676853598`; projection bundles built at `acbd296b0714d83000e4262c737e4aa34ace32d3` | 7 planning projections ADMITTED_AND_CURRENT ([receipt](01-planner-bootstrap-receipt.json)); revision-candidate and plan-graph schemas `semantics/strategic_plan_revision_candidate.schema.yaml`, `semantics/strategic_plan_graph.schema.yaml` |
| Organization policy | `.github` `policies/ORG_INVARIANTS.yaml` v4.1.0 @ `ec3f5c67`; release BLOCKED, signature UNKNOWN | Bound by planner mode for scope/protected paths; not authored here |
| Operating law | Cursor-Governance `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/surface_profile.yaml` | main `e8c1bdcdfce333682e3a0b7db44d62fc462c495d` | Publication (`make pr`/`l9 pr`), L4 local autonomy, merge-authority switch `enforcement: disabled` (`ops/config/merge-authority.json`) |
| Repository decisions | Meta ADR-081/099/100; TOP ADR-0016/0021/0025/0027/0029/0031/0035/0036/0038/0041 | at pinned heads below | Existing accepted decisions; not reopened except where a contradiction is demonstrated (ADR-0041 vs code: see [audit](03-original-plan-audit-and-disposition.md) §2) |
| Operator intent | O01–O10 (V4 `01-intent-and-scope.md`), this assignment | 2026-12-03 | O10 locked; R2 terminal; H-CTRL/H-CI parked |
| Recorded owner decisions | CG `docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml` | `e8c1bdc` | VIEW-OWNER, P3-TARGET, RELEASE-BEFORE-CI, ADR-ACCEPT, HX3 bind V5 ([register](11-operator-decision-register.md)); open: C1-UPGRADE, CARRIER-POLICY, RELEASE-SET → OD-12, OD-11, OD-09 |

## Repository coordinates
| Repository | Role | Pinned | V4 pin | Change since V4 | Releases / tags |
|---|---|---|---|---|---|
| Quantum-L9/l9-meta-injector | Implementation target | `540e13f7d80969551b76a0e9120658d9cd09864e` (tree `0b3892ab`) | same | none | `v4.4.0` = `v4` = `66aeecf` (45 unreleased commits); package.json 4.4.0; npm publication `blocked_pending_history_check` |
| Quantum-L9/l9-constellation-topology | Implementation target | `1adca2d47572b4876c02a0d1c4efe5c7fce7848c` | same | none | `v3.0.0` annotated tag object `99cc05e` → commit `b444ec6` = V2 baseline (**all TOP campaign work #69–#81 unreleased**); `v2.0.0` `6b83cc6`; pyproject 3.0.0 |
| Quantum-L9/l9-graphiti-memory | External dependency (read-only) | discovery at `2b98bfa1790a543fe3b110f5fd0416576436d84d` (3.4.4); re-pinned main `7e6568b2c77d` (3.4.5) before packaging | `4f3c7622` | 30 commits; **no change** under `ingestion/`, `services/memory_service.py`, `graph/`, `contracts/`, `adapters/graphiti_projection.py` | v3.4.1 `87480b1`; v3.4.2 tag `5261444`; v3.4.3 `98536f3` (tag, no Release); v3.4.4 `a22418a`; open #266 (3.4.5), #262 |
| Quantum-L9/.github | Authority (read-only) | `95015fcb` | `4bb69ca1` | advanced | — |
| Quantum-L9/Cursor-Governance | Operating plane (read-only for this campaign) | `e8c1bdcd` | `462d648c` | advanced | — |
| Quantum-L9/l9-ci-core, SDK | O10 protected | UNKNOWN (REST 403 for this session) | `f0b5539f` (Core) | UNKNOWN | — |
| Memory connector (served) | Strategic Plan store | package 3.0.0, schema 2.2.0, contract `memory-control-plane/v1`, projection disabled | — | — | Served build ≠ repo main. Public C1 `/healthz` 2026-12-03T23:59Z: 3.0.0 / 2.2.0, projection none; commit UNKNOWN. Memory main moved `2b98bfa`→`7e6568b` (3.4.5: `runtime.py` readiness only; `ingestion/`, `services/`, `graph/`, `contracts/` unchanged, so every Memory finding stands) |

## Open PRs at pin (independent; not touched by this plan unless a seam is proven)
- Meta: #162 (governance files, blocked), #166 (stacked on #162; `metadata_index` symlink ancestry — reproduced API-only, refuses safely, CLI unaffected), Dependabot #172/#173/#174.
- TOP: #69, #71 (Dependabot), #70 (governance sync).
- Memory: #266 (3.4.5 readiness probes), #262 (corpus automation).

## CI state at pin
- Meta main `540e13f`: all workflows green including `topology-conformance` run 47135458662 (against TOP `bc468b1f`, 4 commits behind TOP main).
- TOP: every `l9-pr-validate` direct-compile since 12-03 fails private Meta checkout (git 128); last green 11-15; `compile.yml` never run standalone; `l9-ingress` skipped at `1adca2d` (gated).
- Org ruleset 21895545 "L9 canonical CI required" **active on both repos** (required workflow `org-ci.yml@main`, check `Analyze (central Core)`, org-admin bypass); no classic branch protection. Baseline: [`evidence/o10-baseline.json`](evidence/o10-baseline.json). Actions variables/secrets: not readable through this proxy (UNKNOWN).

## Invalidated V4 evidence (selective)
| V4 item | Status now | Reason |
|---|---|---|
| E04 census (1205 leaves @ `65419de`) | STALE | Current main: 1210 leaves, 1209 indexed (839 central / 370 inventory-only), 1 protected; receipt sha256 `f50c5f88…` |
| E13 C1 provisioning log | SUPERSEDED (provider image) | Runs 47158020516 / 47158564355 / 47159527922 / 47174054413 fixed and verified the Graphiti image from branch heads; release-container publish failed v3.4.2–v3.4.4 |
| G04 "Node 20 source build unproven" | PARTIALLY SUPERSEDED | Meta's own CI builds under Node v20.20.2; TOP still requires a Node ≥22.13 decision because Meta `devEngines` says `onFail: error` |
| G05 locator `contracts.py L24` | CORRECTED | constant at `contracts.py:28` |
| Memory pin `4f3c7622`, #261 in flight | STALE | #261 merged 19:16Z; main 2b98bfa |
| "TOP v3.0.0 includes campaign work" (implicit) | FALSE | v3.0.0 → V2 baseline commit |
