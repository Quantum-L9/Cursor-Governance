# CIA-PRIVATE-PKG-DISTRIBUTION

Campaign `ci-autonomy-12-11`, lane `CIA-PRIVATE-PKG-DISTRIBUTION` (master M-ASN-CI-208; operator:
"make State immediately useful! ... The immediate consumer blocker is private package distribution
for State and Gate SDK. Have the owning CTO resolve it using existing release, package-access and
binding infrastructure. Do not create a separate distribution system."). CTO decision: route (i),
the existing token route.

## SPEC

- Cursor-Governance's CTO State backend (PR #2041) can install the State client (`l9-state`,
  private) and the Gate SDK (`constellation-node-sdk`) through existing infrastructure, with proof
  of a green install in CG CI.
- No new registry and no new secret type.

## Findings (step 1)

- `l9-state` 0.1.0: `Quantum-L9/l9-state`, private, no tag, no `.l9/release.json`, not on PyPI.
- `constellation-node-sdk` 1.3.4: `Quantum-L9/Gate_SDK`, public, on PyPI through its own
  `release-publish.yml`.
- Core's release engine publishes python-uv packages as an exact tag plus a GitHub Release with
  the sdist, wheel, identity document and `SHA256SUMS` (l9-ci-core `tools/l9_release/publish.py`).
- Core consumer verification never gives the consumer's `make setup` a token (l9-ci-core AGENTS.md
  §27). The governance environment installs wheels only (`ensure_uv_environment.sh` `--no-build`,
  guarded by `tests/ops/memory/test_venv_ready.py` and `test_makefile_capability_graph.py`), so a
  uv git or path source for `l9-state`, which needs a source build, cannot enter it.

## What this PR does

- `ops/config/state-binding.json` binds `l9-state` at an exact commit and the Gate SDK at its
  PyPI release.
- `.github/workflows/state-client-install.yml` reads `l9-state` with the existing `GH_TOKEN`
  private-read route (as `memory-cross-repo.yml` does), builds its wheel with Core's python-uv
  recipe in an isolated job, installs both packages into a clean environment and runs
  `tests/ops/state/test_state_client_install.py` with `L9_STATE_CLIENT_REQUIRED=1`.
- The governance environment's wheels-only gate is unchanged.

## Provenance (CTO REMEDIATE M-REM-CI-229)

The first proof checked import and version only and passed while the Gate SDK came from
l9-state's floating git requirement (`Gate_SDK.git@v1` -> 5c1cfc2). The proof now installs exactly
the bound Gate SDK wheel (sha256 `a277bfda…3524`) and the State wheel built from the bound commit,
and fails unless each installed distribution carries no VCS origin and matches its bound wheel's
RECORD. It is red until l9-state depends on `constellation-node-sdk==1.3.4` from PyPI.

This PR replaces #2046: adding `tests/ops/state` to `Repo.mk` (required-check collection) is
outside #2046's original file set, which its footprint check refuses (ADR-0052).

## Not in this PR

- State's `.l9/release.json` and a `v0.1.0` release (State CTO, via the CTO). Once it exists the
  binding pins the tag's commit and verifies the Release's `SHA256SUMS` wheel digest, and
  `.l9/bindings.yaml` gains a State entry for Core's converge engine.
- `l9-state` requires `constellation-node-sdk @ git+https://github.com/Quantum-L9/Gate_SDK.git@v1`,
  which an installer prefers over the PyPI pin (it resolved to the v1.3.4 commit). Moving State to
  `constellation-node-sdk>=1.3.4,<2` from PyPI is a State-side diff.
- Visibility of `l9-state` is a founder decision, recorded separately.
