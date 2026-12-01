# Lane G20: Audit verdict record: bound to repo+PR+head, read by the merge path

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G20` (AUDIT_VERDICT_RECORD), priority P1-HIGH, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: audit agent (D1 + operator audit ruling).
- Dependencies: none.

## OBJECTIVE

Nothing records an impartial audit result in a form the master or a gate can read before merging, and authorship cannot carry trust on this surface: builder, auditor and master all post as the operator's GitHub account (`docs/DEGRADED_MODE_CONTRACT.md` 2026-09-04 row).

Operator instruction (verbatim): "a proper audit agent under each cto that impartially audits pr using /l9-pr-audit and validates that agent completed the work against the spec / contract so agents don't leave unfinished and or incorrect work. This is to catch what ci misses or won't catch."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `skills/l9-pr-audit/SKILL.md:13,19,82` (read-only), `:53` (head vs tested revision), `schemas/audit-output.schema.json:556,1593` (verdicts); bundle and MANIFEST bind heads (`references/output-bundle.md:61-70`). Nothing leaves the auditor's container.
- Existing head-bound line precedent: `authorize merge <o>/<r>#<n>@<sha>` (`ops/autonomy/github_merge_authorization.py:8-11,32,128-228`); REST issue comments work here (`ops/autonomy/cto_claims.py:381-389`).
- Check-run writes are not a usable carrier on this surface (only GET recorded, `docs/DEGRADED_MODE_CONTRACT.md:132`).
- Interim practice (input to this design): an interim auditor (a non-builder pool agent running `l9-pr-audit`, findings as failing tests) is operating under the Odoo CTO; its experience feeds this lane before build.

## PROPOSED FIX (one bounded change)

New `ops/autonomy/audit_verdict.py` + schema `governance/cto-mode/schemas/audit_verdict.schema.json` (`l9.audit-verdict/v1`). Record fields: repo, pr, head_sha (40-hex), verdict PASS|FAIL, audit bundle sha256, auditor_session, builder_session (from the campaign lane record), cto_session, ledger decision ids and per-id conformance (CARRIED|NARROWED|REINTERPRETED|SKIPPED), audit-tests PR and head, untestable_findings[] with reasons, issued_at, and `findings[]` where every finding carries a REQUIRED `governed_by` id: an operator decision id from the ledger or an invariant id (repository or canonical); a finding without one fails schema validation. Carrier: one PR issue comment whose first line is `l9-audit-verdict <o>/<r>#<n>@<sha> <PASS|FAIL> bundle=<sha256> auditor=<session>` followed by the JSON record; mirrored into the campaign registry comment `verdicts[]` (G04b). `verify(repo, pr, head)` returns VALID only for a PASS whose sha equals the live head, whose auditor differs from the builder and CTO in the campaign record, whose every linked decision is CARRIED, and whose audit-tests PR is merged into or contained in that head; anything else (missing, stale, FAIL, unreadable) is INVALID. Integrity limit, stated plainly: the check proves a well-formed verdict for this exact head naming an auditor other than the builder; it cannot prove which session typed the comment. The record lists every auditor test file with its sha256; `verify` returns INVALID if any listed file is missing or changed at the merge head, so a builder cannot weaken an auditor test after it reaches the lane branch.

- First live result (interim Odoo auditor, 2026-12-01): on a docs/ADR PR it produced three findings CI did not (an index/number collision and two unrefused unsafe states), each tied to an operator decision or invariant id; hence `governed_by` is required.

## WRITE PATHS

- `ops/autonomy/audit_verdict.py` (new)
- `governance/cto-mode/schemas/audit_verdict.schema.json` (new)
- `tests/ops/autonomy/test_audit_verdict.py` (new)

## TESTS

- PASS at live head ⇒ VALID; head moved ⇒ INVALID (stale)
- auditor == builder ⇒ INVALID
- one decision NARROWED ⇒ INVALID (partial carry-out fails)
- malformed line or JSON / API failure ⇒ INVALID, never VALID
- an auditor test edited on the lane branch after PASS ⇒ INVALID

- a finding without `governed_by` ⇒ schema validation fails

## DECISION

none to build; using it as a merge precondition is D10 (G02, G19).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
