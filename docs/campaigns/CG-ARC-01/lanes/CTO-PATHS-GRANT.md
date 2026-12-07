# Lane CTO-PATHS-GRANT — a master→lane CTO path grant, read only from origin/main

Campaign: CG-ARC-01 · Repository: Quantum-L9/Cursor-Governance · CTO session
`session_01FYrDGW2Q8cMDHfRpVvLxCH` · Builder session `session_01FYrDGZEYU1LJggCvcdpfSJ`.
One bounded change, one PR (#1588), based on fetched `origin/main`
(`f06b632ea41c6b260beb2cad651a725f1a7502c5`). Reported by the Memory CTO and routed by the
master. Widened at 02:40 EST, on the master's approval, to fold in CTO-PATHS-TRANSPORT.

**This PR falls under L9-ORG-007.** It adds an authorization configuration schema
(`governance/cto-mode/schemas/cto-grants.schema.json`) and changes a validator
(`ops/autonomy/coding_agent_binding_gate.py`), so its merge needs a human authorization.

## Defect

- `coding_agent_binding_gate.py` read `cto_paths` from `.l9/cto-mode/campaign.json`.
- `campaign.schema.json` is `additionalProperties: false` and had no `cto_paths`, so a
  schema-valid campaign could never carry a grant, and nothing could write one.
- The first fix wrote the grant into `campaign.json` from a `grant-paths` writer. The audit at
  `ed83e00d` showed that grant was unauthenticated, in two ways:
  - **F1, gate:** a registered CTO may write `.l9/**`, so the grantee could write its own
    grant naming its master as grantor.
  - **F1, writer:** the writer stamped the grantor from `CLAUDE_CODE_REMOTE_SESSION_ID`, which
    the grantee can set.

## Change

1. **Grant source.** A grant lives only in `docs/campaigns/<campaign>/cto-grants.json`,
   authored by the master by pull request.
   - **Where the gate reads it:** only as committed at the fetched `origin/main`
     (`git show origin/main:<path>`), never from the working tree and never from an
     environment variable.
   - **Shape:** the file is closed, `governance/cto-mode/schemas/cto-grants.schema.json`
     (`l9.cto-grants/v1`): `{schema, campaign, grants}`. Each grant is
     `{grantor, grantee, paths, granted_at}`.
   - **Campaign id:** the id comes from the CTO's local `.l9/cto-mode/campaign.json`
     (`campaign`), and the file's own `campaign` must equal it.
2. **Old paths removed.** The `cto_paths` property of `campaign.schema.json` and the
   `grant-paths` writer, with its identity stamping, are gone; both files are back to
   `origin/main`. No helper stamps an identity.
3. **When a grant counts.** The gate honours a grant only when its grantee is this session
   and its grantor is this session's registered reports-to (`session_role.py register-cto
   --reports-to`). It yields no grant (fail closed) for any of:
   - a self-grant;
   - a grant from another grantor or to another grantee;
   - a CTO with no registered master;
   - a campaign id that cannot be resolved;
   - an unreadable or absent `origin/main`;
   - a missing file, or one that is not the closed shape for this campaign;
   - a git call past its budget. The `git show` runs through `session_role._git_bounded`,
     with a 3 s budget (`GRANT_READ_BUDGET_S`).
4. **Defence in depth.** A registered CTO may not write `.l9/cto-mode/campaign.json`:
   - not by Write or Edit, checked ahead of the `.l9/**` allowance;
   - not by Bash: a redirection into it, or naming it in anything but a pure reader or
     `cto_campaign.py`, is refused.

   `cto_campaign.py` writes the file from its own process and is unaffected. Reading it
   stays allowed.
5. **No grant file is created here.** The master authors the first `cto-grants.json` in a
   separate PR. This closes the CTO-PATHS-TRANSPORT gap: a grant travels by `origin/main`,
   which every container reads.

## Acceptance

1. A `cto-grants.json` of the closed shape validates against `cto-grants.schema.json`. Each
   of these is invalid:
   - a bare string;
   - a grant with a missing field, an empty path list, an extra key or an empty grantor;
   - a document with an extra key, another schema version, or a bad campaign id.
2. `campaign.schema.json` has no `cto_paths`, and `cto_campaign.py` has no `grant-paths` and
   no identity-stamping helper.
3. A grant committed to `origin/main` opens the granted path, and only that path, to the
   grantee.
4. The gate denies the write under each of these:
   - an unreadable or absent `origin/main`;
   - a grant file missing from `origin/main`;
   - a malformed committed file (not JSON, another schema, another campaign, an extra key, a
     bare path entry, non-list paths, no header);
   - a self-grant, a wrong grantor, another grantee, or no registered master;
   - an unresolved campaign;
   - a git read past its budget.
5. A grant edited only in the working tree opens nothing. A grantee-written grant in
   `campaign.json` and an environment-spoofed grantor open nothing.
6. A CTO's Write, Edit or Bash write to `.l9/cto-mode/campaign.json` is denied (redirect,
   append, relative path after `cd`, `tee`, `cp`, `sed -i`, Python heredoc). Reads stay
   allowed, and the rule binds only a CTO.
7. The grant widens nothing else: `.l9/**` and the CTO's own briefs stay open, and other
   paths and other sessions' briefs stay closed.
8. No `cto-grants.json` is added by this PR. No test is skipped, weakened or deleted, and no
   new authority is granted.
