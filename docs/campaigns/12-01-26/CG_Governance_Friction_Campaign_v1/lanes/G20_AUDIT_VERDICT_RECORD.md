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

## SCOPE AMENDMENT (CTO ASSIGN, master ruling 2026-12-02 10:39Z)

This lane is **a parser and schema only**. It adds no merge-gate wiring: `stack_safe_merge.py`,
`merge_gate.py` and every merge path stay untouched, and using a verdict as a merge precondition
is D10, a separate lane. The rev2 proposal below (bundle digest, decision conformance,
`governed_by`, auditor test-file hashes, registry mirror) is out of this lane's scope and is
recorded for a later lane the CTO assigns. Flow (decisions AUDIT-FLOW, SPEC-IN-PR): this spec and
the code are in one PR; the auditor then adds failing tests to the same PR.

## PROPOSED FIX (one bounded change)

New `ops/autonomy/audit_verdict.py` and schema `governance/cto-mode/schemas/audit_verdict.schema.json`
(`l9.audit-verdict/v1`).

**Carrier.** One PR issue comment whose **first line** is

```
AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex sha>
```

The verdict word is upper-case `PASS` or `FAIL`; the sha is the full 40-hex head. The body may
carry, on lines of their own:

- `Auditor: <id>`: the declared auditor session (`session_...`) or agent id. **Required.**
- `Member: [<owner>/<repo>]#<n>@<40-hex sha>` (one or more, or comma-separated on one
  `Members:` line): a **train** verdict names each member PR and head; a member without a repo
  is in the verdict's repository.
- `Required CI at <40-hex sha>: <n>/<m> success` (CTO SPEC ADDITION, master ruling 2026-12-02
  11:14Z): the required-check result at the verdict's head. **Required on a PASS**; a FAIL may
  carry any CI state or none. At most one such line.

**Auditor identity.** It is the `Auditor:` line the auditor declares in the body, never the
comment's GitHub author: on this surface builder, auditor and CTO all post as the operator's
account (`docs/DEGRADED_MODE_CONTRACT.md`), so authorship carries no identity. Integrity limit,
stated plainly: the record proves a well-formed verdict for one exact head naming a declared
auditor; it cannot prove which session typed the comment.

**Record** (`l9.audit-verdict/v1`): `repo`, `pr`, `head_sha`, `verdict` (PASS|FAIL), `auditor`,
`comment_id`, `issued_at` (the comment's `created_at`), `members[]` (`repo`, `pr`, `head_sha`;
empty unless a train verdict), `required_ci` (`sha`, `passed`, `total`, or null when absent).

**API.** `parse_comment(comment)` turns one REST issue-comment object into a record or a refusal.
`verify(repo, pr, head_sha, client, *, require_pass=True)` returns the record of the verdict at
that head, or a refusal with a machine reason; `client` is injectable (two calls: the PR's live
head and its issue comments), so tests need no network, and the default client reads GitHub
REST through `gh api` with explicit pages. Written so `stack_safe_merge.py` can call it later.

**Refusals** (each a distinct reason):

- `VERDICT_LINE_MALFORMED`: the first line is not the verdict line above;
- `HEAD_SHA_NOT_FULL`: the sha is not 40 lower-case hex (short, upper-case, or other);
- `AUDITOR_MISSING`: no `Auditor:` line;
- `MEMBER_MALFORMED`: a member that is not `[<owner>/<repo>]#<n>@<40-hex>`;
- `ISSUE_MISMATCH`: the line's repo or PR differs from the issue the comment is on;
- `HEAD_NOT_LIVE`: the requested sha is not the PR's live head (read through the client, before
  and again after the comments are read);
- `VERDICT_MISSING`: no well-formed verdict for that head on the PR;
- `VERDICT_CONTRADICTED`: two verdicts at the same head disagree (a later contradicting verdict);
- `VERDICT_MALFORMED_AT_HEAD`: an unknown verdict at the head beside a well-formed one (unknown is
  never PASS, so it is never dropped). The rule is structural: any comment whose first line starts
  with `AUDIT` (any case) and contains the full 40-hex head being verified, and is not a
  well-formed verdict at that head, is an unknown verdict at that head. A strict verdict line for
  another repository or PR at that sha does not count;
- `REQUIRED_CI_MALFORMED`: a `Required CI` line that is not the form above, names a short sha,
  states more successes than checks, or appears twice;
- `REQUIRED_CI_MISSING`, `REQUIRED_CI_SHA_MISMATCH`, `REQUIRED_CI_NOT_GREEN`: a PASS whose required
  CI line is absent, names a sha other than the verdict's, or is not all successful
  (`passed == total`, `total > 0`). A FAIL is not checked;
- `VERDICT_FAIL`: the verdict at the head is FAIL and `require_pass` holds;
- `HEAD_UNREADABLE` / `COMMENTS_UNREADABLE`: a client failure. Unknown is never PASS.

Comments whose first line does not start with `AUDIT ` are not verdicts and are ignored.

## WRITE PATHS

- `docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/G20_AUDIT_VERDICT_RECORD.md` (this spec)
- `ops/autonomy/audit_verdict.py` (new)
- `governance/cto-mode/schemas/audit_verdict.schema.json` (new)
- `tests/ops/autonomy/test_audit_verdict.py` (new)

## TESTS

- PASS at the live head ⇒ record; head moved ⇒ `HEAD_NOT_LIVE`
- malformed line, short or upper-case sha, missing auditor ⇒ the matching refusal
- line repo or PR differs from the comment's issue ⇒ `ISSUE_MISMATCH`
- PASS then a later FAIL at the same head ⇒ `VERDICT_CONTRADICTED`; FAIL at an old head then
  PASS at the new head ⇒ record
- FAIL at the head ⇒ `VERDICT_FAIL` (or the record with `require_pass=False`)
- a train verdict ⇒ the record carries every member
- a PASS with required CI missing, at another sha, one check red or no checks ⇒ the matching
  refusal; a FAIL with any CI state ⇒ record
- a FAIL line at the head with trailing text, a doubled space, a period or a lower-case word,
  after a PASS ⇒ refusal, never the PASS
- client failure ⇒ refusal, never a record
- every record validates against the schema; fixtures are synthesised, never copied from real
  comments or logs

## DECISION

None to build. Using a verdict as a merge precondition is D10 (G02, G19), a separate lane.

## AUDITOR ACCEPTANCE (author: the auditor; the builder does not edit the auditor's tests)

- The auditor adds failing tests to this PR (decisions AUDIT-FLOW, SPEC-IN-PR).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR carrying this spec and the code;
  `CTO-STATUS: ready-to-merge <pr> <head>`.
