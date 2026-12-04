# Execution contracts — Quantum-L9/l9-meta-injector

Base: `origin/main` fetched at lane start (pinned plan base `540e13f7d80969551b76a0e9120658d9cd09864e`). If main has advanced, re-run the red test first; if already fixed, record the evidence and close the lane as SATISFIED. Governing authority: ADR-081/099/100 (accepted), repo `CLAUDE.md`, `docs/architecture-authority.json`, public API and package contracts. Evidence: [`../evidence/discovery/META-DISCOVERY.md`](../evidence/discovery/META-DISCOVERY.md).

---
## M2 — Verified tracked-coverage binding through the real CLI · READY_FOR_EXECUTION · wave 1
**Objective:** a packet whose interpretation coverage is retirement-grade only when it is bound to a verified, revision- and repository-exact tracked-coverage receipt, emitted by the real CLI; everything else is honestly unbound or partial.

**Confirmed evidence (EXECUTED at 540e13f):**
- `trackedCoverage` reaches the builder only through the API (`src/repository_model.ts` ~L714, ~L1083). `scripts/repository-model-cli.js` rejects `--tracked-coverage` (exit 2). TOP `compile.yml` calls that CLI unbound. Both committed 1.2.0 fixtures are unbound (`interpretation-coverage-unbound`).
- The `coverage-tree-binding` check (~L2563) validates pairing and hex format only: a forged tree `111…` with a zero receipt hash, or another repository's receipt, passes Meta validation, and TOP `1adca2d` compiles both with exit 0.
- The packet reads the working copy: untracked and modified files are included, deleted tracked files are dropped, and gitlinks are missing, while HEAD is still claimed.
- A broken workflow reports `workflow-structure: complete` with 0 assertions; a malformed package.json reports `structured: complete`; `go.mod` appears in no family. `omitPatterns` dropping 2 of 4 tracked files still yields `complete`. Oversize/non-UTF8 files are correctly `not_consulted`; tracked-but-gitignored files are correct.
- Assertions carry a caller-supplied `--revision` that is never verified, and no repository id or Git object id.

**Writable:** `src/repository_model.ts`; `scripts/repository-model-cli.js`; `src/public/repository_model.ts` (declarations only, if needed); `tests/repository_model_*.test.ts` and new adversarial tests; regenerated `dist/**` (same commit); new `docs/decisions/ADR-101-*.md` amending ADR-100 §3 (binding verification and partiality); `docs/decision_log.md`; `CHANGELOG.md`.
**Protected read-only:** ADR-081/099/100 text (amend by successor only); `src/mutation_policy.ts`; `src/metadata_index.ts` (#166 territory); tracked CLI grammar; golden fixtures (regenerate only via the intended contract change); `docs/topology-conformance.json` (re-record only after consumer re-proof); `.github/workflows/**`; `.l9/**`; `package.json` version.
**Reuse:** `scripts/tracked-metadata-cli.js` coverage compilation (in-process, exact bytes); `src/git_tree.ts` `readTrackedGitSnapshot`; `scripts/qualify-tracked-snapshot.js` independent-comparator pattern; existing skip-reason map; the existing `coverage-tree-binding` check (strengthen, do not duplicate).
**Required behaviour:**
1. A new explicit CLI option binds an `l9.metadata-coverage/v2` receipt **file**. Meta reads its bytes, recomputes sha256, and verifies `schema`, `closure=exact_set_verified`, `snapshot.tree_oid`, `object_format`, `revision` against `--revision` and `git rev-parse`, and `repository_id` against `--name`. Any mismatch refuses binding (exit non-zero) or emits unbound with an explicit diagnostic. Never silently bound.
2. When binding, observe the commit tree object (or refuse on a dirty worktree, untracked inputs, or deleted tracked files). The claimed revision never covers worktree-only bytes.
3. Reconcile packet file records against receipt entries. Gitlinks, symlinks, protected and omitted paths are accounted explicitly; a claimed tracked path that is omitted or unparsed makes the family `partial`, never `complete`.
4. Parse failures and unsupported grammars produce explicit skip reasons or limitations; a family cannot be `complete` over them.
5. Each assertion/evidence entry carries a repository identity and a binding to the verified revision (lossless; reuse existing fields where possible) to support G06 downstream.
6. Unbound mode stays legal and observation-only (no retirement authority).

**Adversarial tests (red first):** X28 forged tree digest; zero/garbage receipt digest; receipt from another repo; receipt from another revision; receipt bytes altered after digest. X29 dirty modified tracked file; untracked file; deleted tracked file; gitlink present/absent; symlink alias root. X30 `omitPatterns` dropping a claimed path; malformed workflow; malformed package.json; `go.mod`/`setup.py` unsupported; oversize; non-UTF8; empty supported scope. Positive: ignored-but-tracked stays included; a clean bound packet round-trips.
**Exit criteria:** the real CLI emits a bound packet whose binding a consumer can re-verify from the receipt bytes alone; all X28–X30 cases are refused or unbound/partial with a diagnostic; `validate` and Biome green; dist parity; ADR-101 accepted; consumer conformance re-recorded against current TOP main.
**Independent audit:** a different agent re-runs X28–X30 from a fresh scratch repo using only the CLI and compares against an independently written expected table.
**Publication ceiling:** one PR, merge-ready; no release, tag or version change.
**Rollback:** revert the PR. The option is additive; unbound behaviour is unchanged.

---
## M1 — Carrier census on an isolated sample; self-sample diagnosis · READY_FOR_EXECUTION · wave 1
**Objective:** qualify the manual carrier (`tracked-check` / `tracked-apply`) on an approved isolated sample repository with an exact head and policy; classify why `tracked-check` fails on Meta itself.
**Evidence:** current main census: 1210 leaves, 1209 indexed (839 central / 370 inventory-only), 1 protected, receipt sha256 `f50c5f88…`. On Meta itself `tracked-check` fails (index missing; four scripts trip `META_AUTHORITY_CONFLICT`, raised in `src/apply.ts:272` / `src/authority_scan.ts:245`) and `tracked-apply` then refuses. Apply on scratch repos: idempotent re-apply, protected committed index, refusal on dirty/stale/initialised submodule; rename updates only the index; v1 migration and rollback NOT RUN.
**Writable:** new dated evidence doc `docs/evidence/ws-m01-tracked-census-<date>.md` (successor; do not edit the old one); new tests under `tests/` for the sample-repo carrier flow and the self-sample classification. If the red test proves a product defect, the fix is limited to `src/authority_scan.ts`, `src/apply.ts`, `src/carrier_operation.ts` and `scripts/tracked-metadata-cli.js`, plus rebuilt `dist/`. If it needs `src/repository_model.ts`, stop and serialize after M2.
**Protected:** the same as M2, plus no writes to any repository other than scratch samples (no fleet writes).
**Required behaviour / exit:** an isolated sample repo (created in scratch; identity and head recorded) passes `tracked-check` → `tracked-apply` → `tracked-check` with one writer, exact source bytes, the carrier decision recorded, and v1 migration plus rollback executed (E02 regression preserved). Meta-self failure is classified as either *expected (authority conflict is a true finding)*, with evidence and no code change, or *defect*, red→green. A04.m1/m2 and M01–M06/M09/X01–X03 receipts.
**Independent audit:** different agent replays the sample flow from the recorded commands.
**Publication ceiling:** zero or one PR. Evidence-only completion is allowed.

---
## M3a — Candidate artifact identity · WAITING (M2, M1) · wave 2 · evidence only
**Objective:** an immutable candidate identity that cannot be confused with released v4.4.0.
**Procedure:** at the merged head: `npm ci`, full `npm run validate`, `npm run check:dist`, selfpack, packed-consumer, `npm pack`. Record commit, tree, tgz sha256, dist parity, and Node 20 plus Node ≥22.13 build results (Meta CI evidence is acceptable for Node 20). Build a candidate manifest (commit, tgz digest, package.json version) as an evidence file; it is not a version bump.
**Exit:** manifest plus digests; installed-tarball CLI and Action invocation smoke on the sample repo. No repo write.

---
## M3b — Integrated candidate conformance · WAITING (M3a, T2, T1b) · wave 4
Run Meta `topology:conformance` against the exact TOP T2 head and TOP compile against the exact M3a candidate. Feed bound (positive), unbound, and forged (negative) packets through TOP's ordinary CLI to plan, and record plan digests. Exit: M10, T08, T10, X09–X11, X18 (producer part) receipts; re-recorded `docs/topology-conformance.json` via a Meta PR if the pin changes.
