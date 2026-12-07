# Lane CTO-PATHS-GRANT — a sanctioned master→lane CTO path grant

Campaign: CG-ARC-01 · Repository: Quantum-L9/Cursor-Governance · CTO session
`session_01FYrDGW2Q8cMDHfRpVvLxCH` · Builder session `session_01FYrDGZEYU1LJggCvcdpfSJ`.
One bounded change, one PR, based on fetched `origin/main`
(`f06b632ea41c6b260beb2cad651a725f1a7502c5`). Reported by the Memory CTO and routed by the
master.

**This PR falls under L9-ORG-007.** It changes a policy schema
(`governance/cto-mode/schemas/campaign.schema.json`) and a validator
(`ops/autonomy/coding_agent_binding_gate.py`), so its merge needs a human authorization.

## Defect

- `coding_agent_binding_gate.py` read `cto_paths` from `.l9/cto-mode/campaign.json`.
- `campaign.schema.json` is `additionalProperties: false` and has no `cto_paths`, so a
  schema-valid campaign could never carry a grant.
- `cto_campaign.py` offered no way for a master CTO to record a grant, and the auto-mode
  classifier refuses a grant the lane CTO records for itself.

## Change

1. **Schema.** `campaign.schema.json` gains `cto_paths`: a list of `$defs.cto_path_grant`
   entries, each with `grantor`, `grantee`, `paths` (repo-relative globs, at least one,
   unique) and `granted_at`. Grant entries are `additionalProperties: false`, and so is the
   document.
2. **Writer: `cto_campaign.py grant-paths --grantee <session> --path <glob>`.** It is run by
   the granting (master) session, which the writer stamps as `grantor` from its own session
   id: the remote `session_…` id, else the local one. There is no `--grantor` flag. A
   self-grant is refused, a path that is absolute or contains `..` is refused, and repeating
   a grant adds paths.

   **Why the subcommand and not a launch-spec field.** A launch-spec field would put the
   grant in the lane CTO's launch prompt, and the lane would write it to its own
   campaign.json. That is a self-recorded grant naming someone else as grantor, the very
   thing the defect report says the classifier refuses. The subcommand is narrower: the only
   session that can produce a grant naming the master is the master itself.

   **Known gap.** The grant lives in the grantee's workspace `campaign.json`. On a surface
   where the master cannot reach that workspace (separate Claude Code cloud containers), it
   has nowhere to write. This lane adds no transport; carrying a grant across containers is
   a CTO-QUESTION.
3. **Gate.** `coding_agent_binding_gate.py` honours a grant only when all of these hold;
   anything else (a self-grant, another grantor or grantee, a legacy bare path, a malformed
   entry, an unreadable campaign, or a CTO with no registered master) yields no paths and
   fails closed:
   - the entry has the schema shape;
   - its grantee is this session;
   - its grantor is this session's registered reports-to (`session_role.py register-cto
     --reports-to`).

   The CTO's other write scope (`.l9/**` and its own end-session briefs) is unchanged.

## Acceptance

1. A campaign.json carrying a grant validates against `campaign.schema.json`. A bare string,
   a missing field, an empty path list, an extra key or an empty grantor is invalid.
2. `grant-paths` stamps the running session as grantor and has no `--grantor` flag.
3. `grant-paths` refuses a self-grant, an unknown running session, and a path outside the
   repository.
4. A master grant opens the granted path, and only that path, to the grantee.
5. The gate denies a write under each of these:
   - a self-grant;
   - a grant from another session;
   - a grant to another CTO;
   - a CTO with no registered master;
   - a malformed or legacy entry;
   - an unreadable campaign.
6. The grant widens nothing else in the gate: `.l9/**` and the CTO's own briefs stay open,
   and other paths and other sessions' briefs stay closed.
7. No test is skipped, weakened or deleted, and no new authority is granted.
