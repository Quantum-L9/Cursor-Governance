# Lane GRANTS

Campaign: cg-drain-12-16. Assigned by the master CTO, session_0144YsS2LFjbsxeV43XGghwv, on 2026-12-16 (DR17 item 4). This file copies the lane brief.

DR17 item 4, verbatim: "Use the governed PR route for cto-grants.json. Master sponsors the minimum campaign paths and auditor registration required. The existing gate reads the grant from the target repo's main. Distinguish a path grant from approval of a gitleaks exception. The fixture exception still needs its own narrow justification and review."

## Objective

Land the minimum `cto-grants.json` records for campaign cg-drain-12-16 through the governed PR route, as two PRs, in this order.

### PR 1 — Quantum-L9/Cursor-Governance

`docs/campaigns/cg-drain-12-16/cto-grants.json`, schema `l9.cto-grants/v1` (`governance/cto-mode/schemas/cto-grants.schema.json`).

- `auditors`: exactly one entry, built with `ops/scripts/validate_cto_grants.py --auditor-entry`:
  - session `session_0144YsS1rKDF5qZaaU76qtjx` (AUD2);
  - cto_session `session_0144YsS2LFjbsxeV43XGghwv`;
  - author: the auditor's registered git author;
  - brief_sha256 `8903235add2a9ee6e8378a3682765b29554f277deeae1cbb2fdf493da4ccc9d1`.
- `grants`: `[]` unless a G13 write gate in this campaign provably needs one, named before it is added.
- The commit message names neither the auditor's session nor carries an auditor trailer (`_self_registered`, `ops/autonomy/coding_agent_binding_gate.py`).

### PR 2 — Quantum-L9/l9-deploy

`docs/campaigns/cg-drain-12-16/cto-grants.json` with one path grant: grantor `session_0144YsS2LFjbsxeV43XGghwv`, grantee `session_0144YsS2JHA9YgxD9iu2JjGh` (DEPLOY-REDOS), paths `[".gitleaksignore"]`, `granted_at` in UTC ISO. No auditors.

This grant only lets DEPLOY-REDOS's PR #150 touch `.gitleaksignore`. It is not approval of any gitleaks exception; the exception entries are justified and reviewed on #150.

## Acceptance

- Each `cto-grants.json` passes `validate_cto_grants.py --root <checkout> --verify-briefs`; the schema is closed.
- Both diffs are docs-only: the json, plus this spec in PR 1.
- PR bodies quote DR17 item 4 verbatim.
- `tests/ops/scripts/test_validate_cto_grants*.py` passes in Cursor-Governance; the full suite is reported NOT RUN (gate).

## Write paths

- Quantum-L9/Cursor-Governance: `docs/campaigns/cg-drain-12-16/cto-grants.json`, `docs/campaigns/cg-drain-12-16/lanes/GRANTS.md`
- Quantum-L9/l9-deploy: `docs/campaigns/cg-drain-12-16/cto-grants.json`

## Non-goals

No `.gitleaksignore` edit, no other grants, no auditor self-registration, no change to the gates or the schema.

Decisions: DR13, DR16, DR17.
