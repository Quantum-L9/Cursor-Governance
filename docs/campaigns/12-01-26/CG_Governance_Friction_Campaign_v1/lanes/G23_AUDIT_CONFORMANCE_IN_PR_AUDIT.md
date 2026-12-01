# Lane G23: `/l9-pr-audit` gains a ledger-conformance lane and a findings-as-tests handoff

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G23` (AUDIT_CONFORMANCE_IN_PR_AUDIT), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: audit agent conformance check; findings become tests.
- Dependencies: G20.

## OBJECTIVE

`/l9-pr-audit` audits a PR against repository law and an optional task prompt, but has no input for the lane's scope contract or the operator decisions it must carry out, and its handoff is a remediation contract for a patcher, not failing tests.

Operator instructions (verbatim): "a proper audit agent under each cto that impartially audits pr using /l9-pr-audit and validates that agent completed the work against the spec / contract so agents don't leave unfinished and or incorrect work. This is to catch what ci misses or won't catch." and "Auditor findings should result in not simple patches but assertions and tests that fail -> agent fixes code so tests pass. Tests become part of the code."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `skills/l9-pr-audit/SKILL.md:24-31` inputs (repo, PRs, optional task prompt); `:77,163` requires a `Quantum-L9/.github` checkout.
- `skills/l9-pr-audit/schemas/remediation-handoff.schema.json` (always `merge_authorized=false`); `scripts/run_audit.py:200` prints `PASS: <zip>`.
- No ledger input today: `ops/autonomy/cto_campaign.py:620-728` (`decide`, `brief_block`) is not read by the skill.
- Interim practice (input to this design): an interim auditor (a non-builder pool agent running `l9-pr-audit`, findings as failing tests) is operating under the Odoo CTO; its experience feeds this lane before build.

## PROPOSED FIX (one bounded change)

(1) Inputs: the lane brief (scope contract) and the ledger decision ids linked to the lane (from the campaign lane record or the PR's `Decisions:` trailer); the auditor reads the ledger mirror from the registry comment. (2) A conformance lane: for each linked decision, quote it verbatim, state what the PR does, classify CARRIED/NARROWED/REINTERPRETED/SKIPPED with evidence; any non-CARRIED makes the verdict FAIL. (3) Handoff: each finding becomes a failing test spec (path, assertion, expected red/green), or an `untestable` entry with the reason. (4) Emit the G20 verdict record. No outside (ChatGPT) audit adapter is used in this flow.

## WRITE PATHS

- `skills/l9-pr-audit/**` (SKILL.md, references/, schemas/, scripts/)

## TESTS

- `skills/l9-pr-audit/scripts/self_test.py` extended: a fixture decision NARROWED ⇒ FAIL; all CARRIED ⇒ PASS; an untestable finding carries a reason

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
