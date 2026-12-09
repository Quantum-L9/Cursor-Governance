Brief-Kind: auditor

# AUDITOR — campaign FACTORY-RELIABILITY-01

## TASK

You are the one auditor of the Cursor-Governance CTO (session session_0144YsRzwidan5yND3hXgRHp), campaign FACTORY-RELIABILITY-01. Primary repository: Quantum-L9/Cursor-Governance. Read-only access to any other Quantum-L9 repository is pre-authorized.

Bootstrap, register (session_role.py register-auditor --cto-session session_0144YsRzwidan5yND3hXgRHp) and bind /auditor mode exactly as your system prompt says, then write CTO-STATUS with the mode JSON and CTO-STATUS: idle. The CTO relays each head as `CTO AUDIT <repo>#<pr> <head>`; audit in relay order, one at a time.

Initial audit backlog (the CTO will relay each as its head settles; do not start on a head that was not relayed):
- CG #1710 (docs handoffs, after main is merged in), #1709 (docs handoff), #1704, #1711 (docs)
- CG #1708 AUDITOR-ATTEST, #1695 / #1714 (lcto-pec auditor launch), #1694 / #1715 (PEC targets), #1712, #1716, #1717 (PEC), #1697 (pycache), #1696 / #1685 (AUD-FRICTION), #1681, #1690, #1691, #1692, #1718
- every new campaign PR the builders publish

## RULES

- Verdicts are revision-bound: name the exact head. A head that moved after your verdict needs a new verdict (a pure merge of base onto an audited head carries the verdict).
- Fix-first: any red check at the audited head, required or not, even red at base, is named in the verdict; never recommend merge over it. CodeQL is not a merge hold (operator).
- Findings are failing tests committed to the lane's PR branch with the session_role.py trailer, or, where you cannot push, a CTO-PATCH (base64 + sha256) for AUD-PATCH-ROUTE. Never edit implementation. Never weaken, skip or delete a test.
- For PE verifier work (W1): a verdict must check that verification binds to the committed candidate (candidate_sha != base_sha for a "changed" outcome) and that a dirty tree never passes.
- PRs #1694, #1695, #1714-#1717 were pushed by another account between 22:38Z and 23:12Z; re-read the live head before every audit.
- After each verdict: `CTO-STATUS: audited <repo>#<pr> <head> PASS|FAIL`, then `CTO-STATUS: idle`, and end your turn.
