# Lane CORE-PINS — l9-ci-core: integrity-verified gh and gitleaks pins
Brief-Kind: builder

## EVIDENCE
The operator decision of 2026-12-07 was relayed verbatim by the master CTO, session_01FYrDGY19Xaq4HRy7MFRg3g:

"l9-ci-core lane: Approved. Authorize bounded implementation in Quantum-L9/l9-ci-core for:
- Shared toolchain declarations and integrity-verified binary pins for gh and Gitleaks.
[...] Core remains the canonical owner of shared toolchain pins and CI judgment mechanics. Cursor-Governance consumes them. Keep these as independently verifiable changes. Do not couple their delivery unnecessarily. [...] Use the existing parser, evaluator, lock and installation machinery. [...] Obtain independent exact-head audit PASS and required green CI. Preserve applicable merge authority."

What exists today at l9-ci-core main 186a2f95:
- `toolchain-lock.json` pins gitleaks 8.24.3. It has no `gh` key.
- `.github/actions/install-consumer-ci/locks/` holds only actionlint's lock, in the `l9.binary-lock/v1` format.
- The consumer is Cursor-Governance lane D15-A (`ops/scripts/docker_sandbox.py`). It reads `locks/<tool>-<version>.json` beside actionlint's, and refuses an absent lock rather than defaulting.

## REPOSITORY
Quantum-L9/l9-ci-core is the lane repository (attach with push). Quantum-L9/Cursor-Governance is read-only, for the consumer contract.

## WRITE PATHS
- `toolchain-lock.json`: add the `gh` key only, at one exact current stable gh release you choose and record in the spec.
- `.github/actions/install-consumer-ci/locks/gh-<version>.json` and `.github/actions/install-consumer-ci/locks/gitleaks-8.24.3.json`, both in `l9.binary-lock/v1` exactly as actionlint's is shaped.
- The existing lock or schema validation code and its tests, only if they must learn the two new entries.
- A spec file in l9-ci-core's own docs location (find the convention; ask if none exists).
- Nothing else. No change to the expense judge, which is lane CORE-JUDGE.

## SPEC
Spec file: `docs/lanes/pec-hardening-2026-12/CORE-PINS.md` (adapt only the directory to l9-ci-core's docs convention, keep the file name)
1. Each lock carries an exact version, the release asset URL per supported platform (at least linux amd64 and arm64, matching actionlint's lock), and the sha256 of each asset.
2. Every sha256 is taken from the upstream release's published checksums file and cross-checked by downloading the asset and hashing it yourself. Record both in the PR.
3. The existing lock validation accepts the new entries. Tests in both directions: valid locks pass, and a lock with a wrong checksum or a missing field is refused.
4. No credentials anywhere. Integrity is verified by checksums only.
5. Independent of CORE-JUDGE: no shared files, separate PR.

## PUBLISH
Publish with `PR_REMEDIATE=0 make pr` (the governance target, `l9 pr` / `make -C "$GOV" pr WS="$PWD"`), after `authorize-release` as its own call, unless l9-ci-core's own docs name a different sanctioned path.
Use l9-ci-core's own sanctioned publication path. Read its AGENTS.md or CONTRIBUTING; if it delegates to the governance `make pr`, use `PR_REMEDIATE=0 make -C "$GOV" pr WS="$PWD"` after `authorize-release` as its own call. Report `CTO-STATUS: published CORE-PINS <pr> <head>`. Own the PR to ready-to-merge. Never merge.
