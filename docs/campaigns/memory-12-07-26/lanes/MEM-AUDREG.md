# CTO ASSIGN MEM-AUDREG to pool slot P4 (MEM-CAMPAIGN): register the campaign auditor for AUD-PATCH-ROUTE

Authority:
- The master's instruction (2026-12-08 07:46Z). AUD-PATCH-ROUTE (CG#1647) reads auditor identity from a committed `auditors` list in `docs/campaigns/<campaign>/cto-grants.json`. A missing list fails closed, and auditors never self-register.
- The schema change itself is in CG#1647: `governance/cto-mode/schemas/cto-grants.schema.json` `$defs.auditor`.

## WORK
1. Create `docs/campaigns/memory-12-07-26/cto-grants.json` with exactly this content (keys as listed, 2-space indent, trailing newline):
   ```json
   {
     "schema": "l9.cto-grants/v1",
     "campaign": "memory-12-07-26",
     "grants": [],
     "auditors": [
       {
         "session": "session_01X2K62LFid7HrJuGSVuE9FQ",
         "cto_session": "session_01X2K62JwcApdtpWG9MUL29H",
         "author": "Claude <noreply@anthropic.com>",
         "brief_sha256": "cc81ac2755012434c1b391fffc956b31753aa0d126c056718359cbc85ece809c"
       }
     ]
   }
   ```
   Where each value comes from:
   - `session`: the MEM-AUDIT session.
   - `cto_session`: this CTO.
   - `author`: the git author of the auditor's commits. Verify it against auditor commit 38a7e9a on CG#1643 with `git log -1 --format='%an <%ae>' 38a7e9a4d3bb73c1cff3d3c926befc802e6e1df9`. If it differs, use the observed value and say so in the PR.
   - `brief_sha256`: the sha256 of the auditor's launch brief, as recorded in the launch spec.
2. The `auditors` key exists only in CG#1647's schema, so this PR must not land before #1647. Stack it on #1647's branch with `PR_STACK=auto PR_REMEDIATE=0 make pr`. If the stack does not resolve to #1647 unambiguously, report a CTO-QUESTION; do not base it on main.
3. Validate the file with `ops/scripts/validate_cto_grants.py` from #1647's branch and with the schema. Show both results in the PR body.
4. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-AUDREG.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/cto-grants.json`
- `docs/campaigns/memory-12-07-26/lanes/MEM-AUDREG.md`

## NON-GOALS
- No `grants` entries.
- No change to the schema, the gate or any other file.
- No auditor self-registration: the auditor does not author this.

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-AUDREG.md`
- The file validates against the #1647 schema and `validate_cto_grants.py`.
- The one auditor entry matches the values above, with the author verified against commit 38a7e9a.
- The PR is stacked on #1647 and touches only the WRITE PATHS.

## PUBLISH
1. Make a scoped commit.
2. Run begin, then authorize-release, as separate calls.
3. Run `PR_STACK=auto PR_REMEDIATE=0 make pr`.
4. Subscribe to the PR and repair CI at the root.
5. Write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge.

## OPERATOR DECISIONS (binding)
Your launch brief's decision block still binds, plus MEM11–MEM23.
