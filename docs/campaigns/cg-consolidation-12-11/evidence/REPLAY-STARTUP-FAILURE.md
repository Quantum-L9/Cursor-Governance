# REPLAY-STARTUP-FAILURE — evidence (2026-12-11)

Workflow: `.github/workflows/l9-projection-bundle-trusted-replay.yml` (id 391735409).
All GitHub reads are REST (`gh api`). The local replay used compiler
`Quantum-L9/l9-semantic-compiler-engine@eeac5d28` and `Quantum-L9/.github` at each bundle's
locked revision. It ran the workflow's own driver (`tools/authority/produce_projection_bundle.py --check`).

## 1. `startup_failure` on `pull_request_target`: cause is outside this repository

| Observation | Evidence |
|---|---|
| Every `pull_request_target` run since 2026-12-03 04:34Z fails at startup except one (14 of 15). The last runs that started normally were on 2026-11-20 and 11-21. | `GET actions/workflows/391735409/runs`. Startup failures: 47036265566 … 48862223107. The one run that started: 48850302556 (2026-12-11 18:42). |
| A startup failure creates 0 jobs and 0 check runs, and `run_started_at == updated_at`. | `GET actions/runs/48854606501` and `/jobs` (total 0). `GET check-suites/132073713737/check-runs` (empty). |
| Every `push` run of the same workflow starts. | Push runs 47138285871 … 48678029943 all start and run 15 replay jobs. |
| The definition does not cause it. Main's workflow is the same blob (`4697f493`) for the run that started (18:42) and for the startup failures before it (03:05–04:54) and after it (19:03–19:49). `.github/` did not change on main between those times. | `git diff 117016f07 0dfb605f9 -- .github/` and `git diff 0dfb605f9 029ed7fe0 -- .github/` are both empty. |
| The PR head's content does not cause it either. Same PR #1960, same head-side workflow blob (`1a81d3cd`), runs both ways (b65a0052 started; 622bce38 and c479e5d8 failed). The PR is mergeable. Commit signing and authorship do not correlate with the outcome. | `GET pulls/1960`; `GET commits/{sha}` verification per run. |
| `actionlint` passes on the definition. | `actionlint .github/workflows/l9-projection-bundle-trusted-replay.yml` exits 0. |
| The org repository `Quantum-L9/.github` shows the same symptom on its only other `pull_request_target` workflow, `labeler.yml`. That workflow is minimal and SHA-pinned, and it hits `startup_failure` on every PR (finding CI-1 / FND-W23, recorded 2026-12-05 with root cause UNKNOWN). | `docs/end-session-briefs/end-session-12-05-26/handoff/foundation.md:127`. |
| The Actions settings that decide startup cannot be read from this surface. | `GET actions/permissions`, `/selected-actions` and `/workflow` each return 403 "Access to this GitHub Actions path is not permitted through this proxy". |

**Conclusion.** The cause is environmental. It is a repository or organization Actions setting,
or GitHub platform behaviour, that took effect between 2026-11-21 and 2026-12-03 04:34Z. It
applies to `pull_request_target` and not to `push`, in at least two private Quantum-L9
repositories. The definition and the subject do not cause it. GitHub shows the exact reason only
in the web UI annotation on the run page
(`https://github.com/Quantum-L9/Cursor-Governance/actions/runs/48854606501`). This surface
cannot read that annotation or the settings. **Owner:** the operator / org owner of the
Quantum-L9 GitHub Actions settings. Nothing in this repository can fix it. Changing the trigger
(for example to `workflow_run`) would change the trust model of a gate, so it is a CTO decision
and was not done here. UNKNOWN: why run 48850302556 started at all.

## 2. Failing bundles on main `push` runs since 2026-12-03

Each push run (47138285871, 47141375016, 47150313422, 47407096494, 47957661697, 48678029943) has
the same two failing replay jobs. A local replay of all 15 bundles at main `97c7fb29` gives
exactly the same result: 13 PASS and 2 FAIL.

| Bundle | Cause | Owner |
|---|---|---|
| `architecture_intelligence` | The compiler refuses to compose: `BLOCKED … AMBIGUOUS_SEMANTICS`, `semantic_identity_collision` on id `gate-sdk` between `technology_capabilities:$.technologies[4]` and `repository_registry:$.repositories[38]` at `.github@acbd296b`. The collision is still present at `.github` main `8dfbd788`. | **Quantum-L9/.github**, finding F-M161. `.github#364` holds only the docs candidate (`docs/candidates/specialist-bindings/GATE_SDK.md`); no fix has landed, and the operator revoked #364's merge authority on 2026-12-11. |
| `domain_contracts_conformance` | Stale receipts: 6 `receipts/*.receipt.json`. The pinned producer emits a `"predecessor": "l9.projection/contracts-conformance@1"` lineage field, which c8458fc2a removed by hand. a916a78d then hand-recomputed the `receipt_digest` values. The committed bytes therefore no longer come from the pinned compiler. Regenerating with the pinned producer restores a byte-for-byte match: the diff is only those 6 receipts, and the lock and projections are unchanged. | **This repository.** However, check 1 of the auditor-authored `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` forbids the string `contracts-conformance@1` in any tracked file outside `docs/campaigns/`. A faithful regeneration turns that test red. Raised to the CTO; not regenerated here. |

Run 48850302556 (PR #1960) also failed `technical_coordination` and `operating_plane_v2`. Main's
matrix replays them under the old profiles (`@1` and `@2`), while #1960 rebinds them to `@2` and
`@3`. That belongs to #1960 and to the main-definition property of `pull_request_target`; it is
not a main defect.

## 3. Fixed here

- The `status` job matrix did not include `auditor_execution`, which #1419 had added to the
  `replay` matrix. Its verdict was computed and uploaded but never published as the commit status
  `l9/projection-bundle-trusted-replay/auditor_execution`. It is now in the matrix, and the guard
  test `tests/test_trusted_replay_status_matrix.py` checks that every replayed bundle is
  published exactly once.
- Because the workflow is `pull_request_target`, this PR's own replay run uses main's
  definition, not this branch's. The status-matrix fix takes effect only after merge, on the
  first push run that touches a bundle path.
