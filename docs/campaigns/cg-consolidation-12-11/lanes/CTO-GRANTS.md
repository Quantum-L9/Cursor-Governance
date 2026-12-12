# Lane CTO-GRANTS

Campaign: cg-consolidation-12-11. Assigned by the CTO, session_017xwbxvJ7QdzetnFhzKPGCJ, on 2026-12-12. This file copies the lane brief `.l9/cto-mode/lanes/brief-CTO-GRANTS.md`.

## Spec

Add the campaign's CTO grant file.

- **Why:** builders need it to publish work outside their PR's original footprint.
- **How it is read:** `ops/autonomy/first_publication_gate.py` reads it from `main`.
- **Self-grant rule:** a grantee may not add its own grant.

Create `docs/campaigns/cg-consolidation-12-11/cto-grants.json` with exactly this content:

```json
{
  "schema": "l9.cto-grants/v1",
  "campaign": "cg-consolidation-12-11",
  "grants": [
    {
      "grantor": "session_017xwbxvJ7QdzetnFhzKPGCJ",
      "grantee": "session_017xwbxy6WF4oQzZBtBMMUF7",
      "granted_at": "2026-12-12T03:25:00Z",
      "paths": [
        "ops/autonomy/cto_state_backend.py",
        "ops/autonomy/cto_campaign.py",
        "tests/ops/autonomy/test_cto_state_*.py",
        "tests/ops/autonomy/fixtures/l9_state_contract/**"
      ]
    }
  ]
}
```

## Acceptance

- The file validates as `l9.cto-grants/v1`. Check it with the targeted tests that read grant files (grep `tests/` for `cto-grants`).
- The PR touches only this file and this lane doc.

## Notes

- **Not a self-grant:** the builder that publishes this lane is not the grantee.
