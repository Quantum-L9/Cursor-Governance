# PRAUDIT-ASM — l9-pr-audit assembler can produce a complete, converged audit

Campaign `cg-drain-12-16` (master CTO `session_0144YsS2LFjbsxeV43XGghwv`). Decisions DR1
(fix, not construction) and DR12. Source: governance brief of the Gate-fix audit session
(`session_013kCcgNNC4VkTTFBVj39tCX`), "Skill defects found in l9-pr-audit", items 1-5. They
were observed on 2026-12-16 audits of Constellation.Gate#147 and l9-deploy#138: 8-9 domains
were UNKNOWN on each, and no audit could reach CONVERGED.

## Defects on Cursor-Governance main `79e3f9d6`

1. Domain assessments are never adjudicated. The lane schema has no domain-disposition
   field, so `skills/l9-pr-audit/scripts/assemble_audit.py` leaves every domain no finding
   touches as UNKNOWN. No audit can be COMPLETE or CONVERGED, and combined READY is always
   refused.
2. `assemble_audit.py` uses `eids[:1]` for `origin_evidence_ids`, `surface_evidence`, the
   blocking-basis evidence and the regression evidence. A finding whose origin and surface
   are proven by different records fails validation.
3. A single-PR audit rejects any `cross_pr` relationship, so a cross-repository dependency
   has nowhere to go.
4. The shape of a judgment `unknowns` item is undocumented (the schema accepts any object),
   but the assembler requires `what`, a string `blocks`, `blocks_readiness` and
   `evidence_needed`. The mismatch surfaces only as a KeyError at finalize.
5. Judgment `merge_order` must be empty for a single-PR audit, and the schema does not say so.

## Specification

- **(1)** The lane schema gains an explicit per-domain disposition, PASS, FAIL,
  NOT_APPLICABLE or UNKNOWN, each with evidence. The assembler takes a lane's disposition
  when no finding touches a domain. UNKNOWN stays UNKNOWN and is never promoted to PASS. A
  test assembles a fixture where every domain is adjudicated and reaches COMPLETE/CONVERGED,
  and another test shows an unadjudicated domain still blocks convergence.
- **(2)** Every `eids[:1]` site carries the full, deduplicated, ordered evidence list. A test
  has a finding whose origin and surface are proven by different evidence records, and it
  validates.
- **(3)** A single-PR audit may record a `cross_pr` relationship naming the external PR
  (`owner/repo#n` plus head). It is reported as a dependency and an unknown, and it never adds
  a second audited subject. Tested.
- **(4)** The judgment schema declares the `unknowns` item shape: required `what`, `blocks`
  (string), `blocks_readiness` (bool), `evidence_needed`. A malformed item fails schema
  validation with a clear message instead of a KeyError. Tested.
- **(5)** The schema states that `merge_order` must be empty for a single-PR audit, and
  validation enforces it. Tested.
- SKILL.md and references change only where they describe these fields. The verdict
  authority rules do not change. UNKNOWN is never PASS.
- Targeted tests under the skill's tests pass. The full suite is reported NOT RUN (gate).

## Write paths

- `skills/l9-pr-audit/` (scripts, schemas, references, SKILL.md where it describes the
  changed fields)
- the skill's tests (`tests/skills/l9_pr_audit/`)
- `docs/campaigns/cg-drain-12-16/lanes/PRAUDIT-ASM.md`
- generated artifacts, only through their generators

## Non-goals

- No change to auditor mode, `audit_verdict` grammar or merge authority.
- No CANONICAL_LAW, AGENTS.md or Makefile edits.
- Skill defects 6 (shallow `.github`) and 7 (snapshot timing) are out of scope.

## Routing (CTO ANSWER, DR13)

Stacked on PR #2172 (`agent/claude-code/pr-audit-evidence-projection` @ `dfe5daf5`), which
already projects evidence by declared property and binds out-of-set PRs: defects 2 and 3 are
delivered there. This lane keeps defects 1, 4 and 5 on top of it.

Finding (no lane tonight): CONVERGED is still unreachable for any PR that changes code. The
changed-symbol (`OBLSYM-*`), test-discrimination (`TEST-*`) and, under an admitted binding,
canonical-invariant machine obligations have no lane adjudication field, so they stay UNKNOWN
(`U-OBL-*`). Offline fixtures also lack an admitted canonical binding (`U-CANON`).
