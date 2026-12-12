# Lane AUDITOR-ORG-POLICY-ROLE — addition to AUDITOR-WORKS-PROOF, campaign cg-consolidation-12-11

Coordinator: CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ` (master M-ASN-CG-177). Builder's copy of
the assignment; parent lane `docs/campaigns/cg-consolidation-12-11/lanes/AUDITOR-WORKS-PROOF.md`.

Foundation traced `ROLE_UNKNOWN: auditor` to this repository: `ops/autonomy/org_policy_binding.py`
`ROLES` had no `auditor`, and `governance/authority-bindings/org-invariants.yaml` `roles:` had no
auditor view. `.github` org policy has no roles section, so the role is Cursor-Governance's.

Change: `auditor` joins `ROLES`; `org-invariants.yaml` gains `roles.auditor`, whose `applies` names
the projections `governance/auditor-mode/MODE.yaml` selects and whose `must_not` is its own.
Tests (`tests/ops/autonomy/test_org_policy_auditor_role.py`) show the role is known and BOUND,
the view names every selected projection, it is its own constraint, `auditor_mode` status no
longer reports `ROLE_UNKNOWN`, and every organization-policy authority claim is denied for it.
`evidence/pr_audit_equivalence.json` was dropped from AUDITOR-WORKS-PROOF: Foundation uses its own
copy on `.github` main.
