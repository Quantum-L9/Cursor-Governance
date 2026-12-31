# GRANTS-CG-2 — record the second auditor in Cursor-Governance

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, CTO ASSIGN `SCEF-M28`. Documents only.
Brief-SHA256: 2fdaaca37af6ad490c635b13895cbfccb6b99620ab114ca8ec4679e27ead8230

Base: `origin/main` @ `db9d5a2f`. No merge authority.

## Why

A builder can receive an auditor's test commit only when that auditor is in the campaign's
`cto-grants.json` on the `main` of the lane's own repository. `db9d5a2f` allows two auditors per
CTO, and only the first is recorded here.

## Change

One entry is appended to `auditors` in `../cto-grants.json`, for session
`session_01X2K62HHTDVyCx2cNyECU5m`. The first entry and the empty `grants` are unchanged.

## Acceptance

- **AC-1:** the file holds both auditors and passes `ops/scripts/validate_cto_grants.py`.
- **AC-2:** the pull request changes that file and adds this one.
- **AC-3:** lane GRANTS-ENGINE-2 gives the compiler repository the same bytes. Compare with:
  - git blob `c2b97f4657b8932ce3bd384ff9c409ee680b25b0`
  - sha256 `b145492bd3f08a9a275b3391c2a017afe1c84a607fb7e9e1e6aa8a45cfa8932c`
