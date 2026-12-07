# CG-ARC-01 revision 3.1 (master CTO), accepted by the operator subject to revision 3.2

Revision 3.1 reconciled the operator's revision 3 against exact coordinates: CG 59302a88, .github 62055483.
It adopted revision 3 verbatim and added the deltas below. The A01–A12 review findings were all confirmed;
A10 was only partially verifiable, because the Memory sources are not readable from this session.

| Delta | Content | Witness |
|---|---|---|
| D1 | The protected-change procedure starts with an issue: a GitHub issue, then `ALLOW-ROOT-DELETION: <path> — <proof>` in a commit message in the PR range, then the `<!-- L9_PROTECTED_ROOT_PR -->` stamp. CODEOWNERS review is dormant (`solo_ruleset`), so the human approval comes from the applicable exact-head merge authorization. | `ops/config/root-file-protection.json`; rule 00-global |
| D2 | `ORG_INVARIANTS.yaml protected_paths` is consumed as the dormant ownership map, so that mapping has to be re-homed before retirement. | `root-file-protection.json` description |
| D3 | The CG duplicate grammar is four files: `schemas/org-invariants.schema.json` (same `$id` as upstream, `canonical: const false`), `governance/policy/contracts/org-invariants.compiled.v1.schema.json`, `governance/ASSERTION_TYPES.yaml` and `releases/POLICY_RELEASE.schema.yaml`. | CG tree |
| D4 | The predecessor campaign `docs/campaigns/11-18-26/L9_Governance_Authority_Migration_Campaign_v1/` is a G0 input. Disposition it; do not repeat it. | CG tree |
| D5 | The upstream validator falls back from `policy_state` to `status`: two field names for one state. | .github `policies/validate_org_policy.py` ~323 |
| D6 | `admission-trust.yaml keys: []`. Production admission depends on a separate operator decision. | .github |
| D7 | The Memory and Conformance sources are not readable from this session, so they route to their owners. | session scope |
| D8 | ADR-0057 is the highest on main, so 0058 and 0059 are free at 59302a8. Re-check them at allocation. | `docs/decisions/` |
| D9 | Revision 3 had not been machine-validated. | — |

Withdrawn from my earlier Part A: the rule 91 exception, the append-only pointer as the default, `status: candidate`,
reading registry membership as admission, and the blanket stop conditions. Part B was separated out.
