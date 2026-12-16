# Organization authority closure

Successor of `L9-ORG-AUTHORITY-CUTOVER-2026-11-18-v1`. This pack records the
closure work. It does not claim the November campaign has run to completion,
and it does not admit organization policy.

## Current facts

Execution started from a clean worktree of fetched `origin/main` at
`7831d20f70ab9d75cbdbdcf1f2ddab52433b05e9`.

- Cursor-Governance `ORG_INVARIANTS.yaml` remains `canonical: false` and pins
  candidate head `ec3f5c6734530a3a90438a80827ebd8edd876734`, payload
  `fdb3a6d45af46f237470671b57873557301f1261679d67c352cda5a81661b59c`,
  `admission: false`, `signature_status: UNKNOWN`.
- `.github` pull request 269 merged as
  `e4619ffb494723f25c72c7d878798383b9e86883` by `cryptoxdog` on 2026-11-19.
- `.github` pull request 270 merged as
  `659faa2c99b2f1806cd46fada455f616f2a7e66c` by `cryptoxdog`.
- `.github` `main` is `56e0bb2570e32f45c9df3828348212e1e48f4dcd`.
- `l9-ci-core` `main` is `afbaa1aab457683d71fa75f3dd9543b7eafaebed`.
- Candidate digest still matches `fdb3a6d4…`. The same bytes are on `.github`
  `main`.
- `ec3f5c67` is an ancestor of the #269 merge commit. The policy blob is
  `20592d67ad9d7cfbf1105b40e73f66c8a4b7b4ef` at both commits.
- `policies/admission-trust.yaml` has `keys: []`. `ADMISSION.yaml` is absent.
  `verify_release.py` exits 1: owner admission signature was not verified.
- Open `.github` pull requests that touch `policies/`: none among the current
  open set (#411, #412, #413, #414).

## Lane contracts

Lane 0 freezes evidence. Lane 1 prepares the owner admission packet and stops
for the owner signature. Lane 2 creates the immutable release only after
verification. Lane 3 rebinds the consumer after verification and prepares the
validator now. Lane 4 updates the November campaign record from evidence.
Lane 5 projects the six Core CI governance defaults. Lane 6 demotes
`surface_profile.yaml` to a local operating binding. Lane 7 inherits community
files. Lane 8 records enforcement evidence and leaves unproven live checks
`NOT_PROVEN`.

## Publication

Each repository change is a scoped commit, then `l4_local.py authorize-release`,
then `PR_REMEDIATE=0 make pr`. Do not merge. Admission, signing, and merge stay
with the owner.
