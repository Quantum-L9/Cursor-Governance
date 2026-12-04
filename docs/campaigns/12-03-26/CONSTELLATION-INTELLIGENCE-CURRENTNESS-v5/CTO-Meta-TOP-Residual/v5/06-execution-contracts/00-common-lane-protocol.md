# Common lane protocol (applies to every Meta/TOP lane)

Verified against Cursor-Governance `e8c1bdc` (see [`../evidence/discovery/GOV-DISCOVERY.md`](../evidence/discovery/GOV-DISCOVERY.md)). Re-verify paths at lane start; do not copy historical commands.

## Session and isolation
1. Activate `/lcto` (CTO mode), then once: `cto_campaign.py init --campaign CONSTELLATION-INTELLIGENCE-CURRENTNESS --repo Quantum-L9/l9-meta-injector --repo Quantum-L9/l9-constellation-topology` (repeatable `--repo`).
2. One lane = one mutating agent = one dedicated worktree on a branch from freshly fetched `origin/main` of the target repo; register write paths with `cto_claims.py check/register` before the first edit. Children are launched via `cto_mode.py launch-spec`. A master CTO authors no commits.
3. Writable surfaces are exactly those listed in the lane contract. Everything else is read-only. A needed file outside the list stops the lane and returns a scope request; it is never silently added.

## Red → green
1. First commit adds the adversarial test(s) and shows them failing at the pinned base (record command, exit code and failing assertion).
2. Then the smallest fix at the owning seam. No weakened assertions, no skips, no mocks around the behaviour under test (rule 95).
3. Re-run the targeted tests, the nearest group, and the repository's native gate (the PR gate does **not** run consumer tests: `run_pr_gate.sh:813-825`).

## Native gates
- **Meta:** `npm ci && npm run lint && npm run validate && npx --yes @biomejs/biome@2.5.8 ci . && git status --porcelain --untracked-files=all` (last must be empty). `dist/` is rebuilt in the same commit as `src/`. ADR under `docs/decisions/` for any contract change, with `docs/decision_log.md` aligned. No version bump.
- **TOP:** `uv==0.13.8`; `uv sync --frozen --no-build --extra dev --no-install-project && uv pip install --no-deps -e .`; targeted pytest; full `pytest -o addopts="" -q tests` **in a git checkout** (baseline 989 passed / 2 skipped at `1adca2d`); `make check`; generated-artifact `--check`. Golden effect-key vectors (`tests/fixtures/publication_identity/golden-vectors.json`) stay byte-identical. No `pyproject` version bump; do not trigger `.l9/release.json`.
- Full-suite runs inside a chat turn may be refused by the local execution gate. Then report `full suite NOT RUN (gate)` with the scoped run and the CI result.

## Publication (one PR per lane)
1. Scoped commit with explicit pathspecs.
2. `python3 ops/autonomy/l4_local.py begin --contract-id <lane-id>` (if not begun), then **as a separate call** `python3 ops/autonomy/l4_local.py authorize-release`.
3. Optional `.l9/pr/pr-intent.json` naming the lane, problem and reviewer focus, bound to HEAD.
4. **Separate call:** `PR_REMEDIATE=0 l9 pr` (equivalently `make -C "$GOV" pr WS="$PWD"`). `publish_authority.py` routes both repos through governance (`route=governance`). No raw `git push`, `gh pr create` or MCP PR tools.
5. Report the PR from `.l9/pr/pr-summary.json`: files grouped by intent, what the gate caught, anything still failing.
6. Required remote evidence: the repository's own workflows plus the existing required check `Analyze (central Core)` green on the lane head. A non-required failing check that removes product proof (e.g. TOP direct compile) is still a product blocker.
7. Any repair that changes the tree spends the L4 receipt: authorize again.

## Merge
Merge-authority switch is `enforcement: disabled` (`ops/config/merge-authority.json`): merge only on the operator's explicit request or a typed `/l9-pr-remediation`, with `stack_safe_merge.py --repo <o/n> --pr <n> --head-sha <live> --run`. Never `--admin`, force-push or hard reset. Stacking is opt-in (`PR_STACK=auto`); use it only for the serialized TOP plan-contract chain if lanes overlap.

## Evidence receipts per lane
Lane receipt (stored in the lane PR body and the campaign closeout ledger): base SHA, head SHA, red-test output, green output, native gate results, CI run IDs, files changed, residual Unknowns, independent auditor verdict (a different agent; see each contract).

## Failure, rollback, recovery
Validation failure stops publication; fix outside the validator, then re-authorize. Lane rollback = a corrective revert PR through the same path. No tag, release or version change is part of any wave 1–4 lane.
