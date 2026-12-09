<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CONF-G1 — phase H, wave 1, READY_LOCAL

- Repository: `l9-conformance`
- Base: `PR #12 head 232bb77d0404d9aab27d22feb31ff8ab69973437`
- PR ownership: merged: l9-conformance#12
- Order dependencies: none
- Work units (V3): HA-02
- Acceptance cases: H06
- Findings: NF30
- Authority: CTO lane CONF-G1 (l9-conformance issue #10), run without a lane file; recorded by V4-RECONCILE (amendment A2). Phase H and HA-02 are the nearest V3 placement, recorded for traceability; they claim no V3 acceptance.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-conformance#12: merged as `42dcd69a109ad1d5ad44605fb225cff70a13f74c` into main; PR head `232bb77d0404d9aab27d22feb31ff8ab69973437`, audited head `232bb77d0404d9aab27d22feb31ff8ab69973437`

## Frontier (amendment A3)

- Rank: 4 (with CORE-432, CORE-OBS-SHADOW, CONF-G1)
- Objective: Lanes run without a lane file, recorded by amendment A2
- Unlocks: pip-audit no longer fails on immutable specimens (S13); first real Assurance observations in shadow (A07); conformance closure data files (H06)
- First real consumer: Quantum-L9/l9-semantic-compiler-engine pip-audit; Assurance shadow comparison; l9-conformance closure runs
- Remaining blocker: merged (Core #433 bf1e962b, Core #434 7d41ba9b, l9-conformance #12 42dcd69a); S13, A07 and H06 need a post-merge witness and an independent repeat (D23) (owner: independent auditor)

## Required behaviour

A closure may declare driver_factory.data_files: [{path, sha256}], product-relative, contained, outside harness_root, sorted and unique, with sha256 over raw bytes. closure.py parses it and passes the paths into the existing HarnessRequest.data_files (harness.py's _bind_data_files and lay_out unchanged); check_driver refuses any bound file whose digest differs from the closure's, and harness_request refuses a data file behind a symlinked parent directory. A closure without the field binds no data file, exactly as before.

## Allowed write scope

- l9_conformance/closure.py
- tests/test_closure_data_files.py (new)
- Repo.mk

## Read-only dependencies

- none

## Prohibited

- changing harness.py's binding or layout
- binding a data file outside the product or inside harness_root

## Witnesses

- Known-bad: the closure route cannot bind driver_factory data files (l9-conformance issue #10); auditor-2 on #12: a data file behind a symlinked directory bound a non-product file
- Known-good: declared data files bind with their digests checked; a digest mismatch, a symlinked parent or an escaping path is refused; a closure without the field binds none

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/test_closure_data_files.py
- make test

## Acceptance

A post-merge conformance run binds a declared data file on the closure route and refuses each negative control above; repeated by an independent auditor (D23).

## Stop conditions

- The fix needs a change to harness.py's binding or layout

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
