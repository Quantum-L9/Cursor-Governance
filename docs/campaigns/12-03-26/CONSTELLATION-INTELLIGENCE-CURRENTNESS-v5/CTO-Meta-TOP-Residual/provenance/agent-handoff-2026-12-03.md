# Handoff: l9-meta-injector and l9-constellation-topology

Date: 2026-12-03. Prepared by the master CTO session, which stops all work on these two repositories as of this handoff. Both campaigns are closed: no campaign work is unpublished, nothing is trapped in a container, and no campaign PR is open.

## 1. State of main

| Repo | main | Version in manifest | Latest tag | Tag points at |
|---|---|---|---|---|
| Quantum-L9/l9-meta-injector (Meta) | `540e13f` (merge of #181) | `package.json` 4.4.0 | v4.4.0 | `66aeecf` |
| Quantum-L9/l9-constellation-topology (TOP) | `1adca2d` (merge of #81) | `pyproject.toml` 3.0.0 | v3.0.0 | `99cc05e` |

Main has moved past both tags. Neither repo has been released since the closing merges below.

### Merged in the final close-out (2026-12-03)

- **TOP #80**: TOP accepts repository-model packets at version 1.2.0. It adds the `InterpretationCoverage` models and the paired tracked-binding JSON-schema rule.
- **TOP #81**: l9-ingress no longer fails on every push to main. Its `declare-task` job now runs only when the repository variable `L9_CONTROL_PLANE_ENABLED == 'true'`, or on `workflow_dispatch`. `scripts/validate_workflows.py` pins that exact condition, and `tests/test_workflow_contracts_v5.py` tests 4 ways of breaking it.
- **Meta #178**: hardens `validateRepositoryModelPacket`. It cross-checks the coverage family mapping, recomputes assertion counts, requires non-negative integer counts, and validates `object_format` as sha1 (40 hex) or sha256 (64 hex). Goldens are regenerated, and conformance is bound to TOP `bc468b1`.
- **Meta #179**: the release workflow reads through an authenticated origin URL. This is unproven until the next `package.json` change triggers a release.
- **Meta #180**: Biome and test hygiene.
- **Meta #181**: topology conformance checks out the private TOP consumer with the org secret `L9_GITHUB_READ_TOKEN`, the same way Core does. A preflight step fails with the secret's name when the secret is missing. Conformance passed on #181.

## 2. Open PRs: owner decisions required

None of these are campaign PRs, so the campaign merge approval does not cover them. The agent's auto-mode safety check refused to merge the Meta Dependabot PRs.

| Repo | PR | What | Status | Recommended action |
|---|---|---|---|---|
| Meta | #172 | Dependabot: cross-spawn 7.0.6 → 7.1.2 | Analyze green. Conformance red only because the branch predates #181 and Dependabot runs receive no secrets. | Merge manually, or comment `@dependabot rebase` first |
| Meta | #173 | Dependabot: minimatch, eslint, typescript-eslint | Same as #172 | Same as #172 |
| Meta | #174 | Dependabot npm minor/patch group | Same as #172 | Same as #172 |
| Meta | #162 | Governance seeder: restore CODEOWNERS and PR template | Last run was 2026-11-21, against an old main. Biome failed on import order and formatting, which main has since fixed. | Refresh from main and re-run, then merge or close |
| Meta | #166 | macOS metadata-index ancestry fix (cryptoxdog) | Stacked on #162 (`chore/governance-sync`). No checks have run. | Decide after #162 |
| TOP | #69 | Dependabot: actions/checkout 4.2.2 → 7.0.1 | Analyze green | Merge or close |
| TOP | #70 | Governance seeder: CODEOWNERS and dependabot.yml | Analyze green. Only the known direct-compile-smoke check fails. | Merge or close |
| TOP | #71 | Dependabot: setup-oras 2.0.3 → 2.0.4 | Its old run failed central Core's CI cost guard ("FULL_PYTEST pytest with no paths"). | Re-run or rebase, then decide |

## 3. Releases: blocked on the architecture freeze

Neither repo should be tagged until the owner declares the architecture freeze. Once it is declared:

- **Meta:** bump `package.json`, and the release workflow (#179) creates the tag. This also proves the authenticated read origin.
- **TOP:** bump `pyproject.toml` and tag through TOP's release process. Before cutting, run `validate_release_readiness.py`.

## 4. Secrets and configuration

| Item | Repo | Status |
|---|---|---|
| `L9_GITHUB_READ_TOKEN` | Meta | The existing org secret is used by topology conformance (#181). Done. |
| `L9_CONTROL_PLANE_ENABLED` (repo variable) | TOP | Unset on purpose, so ingress is off. Set it to `true` only after the control plane exists. |
| `L9_DISPATCH_HMAC_KEY`, `L9_CALLBACK_TOKEN`, `L9_CONTROL_API_URL`, `L9_CONTROL_API_TOKEN` | TOP | Do not exist and are not needed yet. See §5. |

## 5. The Model B control plane (TOP)

`docs/deployment.md` in TOP describes an external control API backed by a Postgres state machine. It would:

- receive signed ingress TransportPackets;
- dispatch the l9-stage-worker workflows;
- receive their signed result callbacks;
- own scheduling, leases, retries, the packet registry, the outbox, reconciliation and dead letters.

It is not built or deployed, and it has no owner. That is the open "Model B controller owner" Unknown in TOP #79.

When it ships:

1. Generate the HMAC key with `openssl rand -base64 32` and store it in Infisical.
2. Add the HMAC key, the callback token and the control API URL and token as TOP repository secrets.
3. Configure the same HMAC key on the service.
4. Set `L9_CONTROL_PLANE_ENABLED=true`.

## 6. Known non-blocking check failures

- **CodeQL workflow exits 99 (out of memory).** The required signal is the CodeQL *alerts* check, which passes.
- **TOP direct-compile-smoke fails.** It is not required.
- **SonarCloud analysis fails.** It is not required.
- **TOP Dependabot uv updates fail upstream.** Dependabot supports uv 0.13.7, and the repo pins 0.13.8.

## 7. Local verification commands

- **TOP:** `uv sync --frozen --extra dev`, then `make check`. Also run:
  - `scripts/generate_schemas`, `scripts/generate_fixture_packets` and `scripts/evaluate_hash_locality` with `--check`;
  - `validate_workflows.py`, `validate_contracts.py` and `validate_release_readiness.py`.
- **Meta:** `npm ci`, `npm run -s validate:pr` (includes `check:dist`), lint and typecheck. For conformance, run `topology:conformance -- --update` with `L9_TOPOLOGY_CHECKOUT` and `L9_PYTHON` set.
- **Golden bundles:** when the packet version changes, regenerate them through `dist` with producerVersion 4.0.0. Emit to a temporary directory and copy the result in, because emit refuses a non-empty directory.

## 8. Process frictions recorded for PEC (fixes tracked centrally)

- PEC workers cannot rebuild `dist`, so Meta's `check:dist` fails after worker source changes.
- PEC task validation misses golden-byte tests and downstream-consumer conformance.
- Workers miss Biome's organizeImports.

## 9. Publication rules for whoever continues

- Publish only via `PR_REMEDIATE=0 make pr`, after a separate `l4_local.py authorize-release` call.
- Never raw `git push` or `gh pr create`.
- No force-push, admin merge or hook bypass.
- Merge only when Analyze (central Core) is green, the CodeQL alerts check passes, and 0 review threads are unresolved.
