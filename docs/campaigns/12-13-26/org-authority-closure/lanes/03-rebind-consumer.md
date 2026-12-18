# Lane 3 — rebind the Cursor consumer

Prepared against the current candidate. The pin is not moved, and admission is
not claimed.

`validate_org_policy.py` still requires the candidate pin while the signature
is UNKNOWN. A VERIFIED claim is accepted only when `verification_result` is
`verified` and `admission` is true. An unverified claim fails.

`governance/TRUST_MODEL.md` repository boundaries now say `.github` authors
organization policy and Cursor-Governance holds the consumer mirror.
`CANONICAL_LAW.md` stays local operating law.
