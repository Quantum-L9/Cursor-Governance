# Lane AUDITOR-WORKS-PROOF — campaign cg-consolidation-12-11

Coordinator: CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ` (master M-DIR-CG-120). Repository:
Quantum-L9/Cursor-Governance. This is the builder's copy of the lane spec carried in the lane
brief (the CTO workspace holds the original at `.l9/cto-mode/lanes/AUDITOR-WORKS-PROOF.md`).

The operator ruled that no auditor is launched until auditor mode, with active bound
projections, works end to end. This lane proves it, test-first. It launches no auditor.

## Spec

(a) **Bundle currency.** A check compares both auditor bundles against the admitted
Quantum-L9/.github v3.56.0 (8dfbd788): `l9.projection/auditor-execution@1` (bundle acbd296b,
views `generated/governance/auditor_execution/projections/`) and `l9.projection/pr-audit@1`
(bundle f45e1d34, `generated/governance/pr_audit/composed.json`). The result is reported CURRENT
or STALE, with evidence. If STALE, regenerate through the trusted-replay path only, after lane
TRUSTED-REPLAY-TRIGGER merges; never hand-edit generated bundles.

(b) **Fresh-auditor end-to-end test.** An automated pytest builds a simulated fresh auditor
workspace and runs `session_role.py register-auditor`, then `auditor_mode.py on`. It asserts
ACTIVE, every `load[].views` file readable, and the bundle digests cited. Then it runs
`audit_verdict.py check` on a sample `l9.audit-verdict/v1` verdict, one PASS and one malformed
(refused).

(c) **Commission for adopted CTOs.** `session_role.py` launch-record verification accepts a
delegation hop whose recipient CTO was registered by `register-cto --reports-to <master>` and
bound to an operator instruction id, rooted at the master's operator-typed `/lcto` event (master
session_017xwbxwDPvH4MJLZ28guzpY, event dee78b98-f28e-46ae-ad2c-d3ae47e509d5). Today it demands
`get_session(cto).parent == master`, which an adopted CTO fails. Tests cover both cases: the
adopted hop accepted, and a forged or unbound register-cto record refused. Every existing
commission test stays green.

(d) **Classifier route.** Report what in a `role:auditor` `create_session` seed makes the Claude
Code auto-mode classifier deny it, and propose a route that needs no permission prompt. A finding
is enough; do not bypass the classifier. (The seed tried is the `create_session` payload rendered
by `cto_mode.py launch-spec --role auditor`, tags `role:auditor` and the `auditor_system_prompt`.)

Launch no auditor. Test-first.

## Deliverables in this PR

| Item | Paths |
|---|---|
| (a) | `ops/scripts/auditor_bundle_currency.py`, `tests/ops/scripts/test_auditor_bundle_currency.py` |
| (b) | `tests/ops/autonomy/test_auditor_works_proof.py` |
| (c) | `ops/autonomy/session_role.py`, `ops/autonomy/cto_mode.py`, `tests/ops/autonomy/test_auditor_adopted_cto_commission.py` |
| (d) | `docs/campaigns/cg-consolidation-12-11/AUDITOR-WORKS-PROOF-findings.md` |
