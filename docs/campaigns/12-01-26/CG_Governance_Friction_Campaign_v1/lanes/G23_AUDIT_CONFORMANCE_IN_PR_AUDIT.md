# Lane G23: `/l9-pr-audit` is the one audit engine: auditor mode (findings as failing tests), mandatory spec and decisions, head-bound verdict

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G23` (AUDIT_CONFORMANCE_IN_PR_AUDIT), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: ONE audit engine, repository law as data (operator-adopted design input 2026-12-01); auditor-mode gaps 1-3; ledger conformance; findings become tests.
- Dependencies: G20.

## OBJECTIVE

`/l9-pr-audit` audits a PR against repository law and an optional task prompt, but has no input for the lane's scope contract or the operator decisions it must carry out, and its handoff is a remediation contract for a patcher, not failing tests.

Operator instructions (verbatim): "a proper audit agent under each cto that impartially audits pr using /l9-pr-audit and validates that agent completed the work against the spec / contract so agents don't leave unfinished and or incorrect work. This is to catch what ci misses or won't catch." and "Auditor findings should result in not simple patches but assertions and tests that fail -> agent fixes code so tests pass. Tests become part of the code."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- Law discovered per run as data: `skills/l9-pr-audit/SKILL.md:37` (authority order: invariants, contracts, schemas, ADRs, policy, generators, mutation guards, enforcement owners), `:77` ("Repository-local law is unaffected and stays discovered per run"; global law bound through `integrations/CANONICAL_AUTHORITY_BINDING.yaml`), `:163` (step 2 discovers repository-local law, owners, invariants, contracts, schemas, ADRs, generators, mutation guards, merge/validation enforcement), `:178` (repository-native proof commands).
- Gap 1, strictly read-only, ends in a remediation contract: `SKILL.md:13` ("never edits, pushes, comments on, closes, or merges"), `:19` ("does not become a second remediation engine. The audit phase remains read-only"), `:21,82,84` (PR Remediation Contract; `autoremediate` hands execution to a separate executor).
- Gap 2, task contract optional: `SKILL.md:29` ("when available … the audit must continue when it cannot be recovered"), `:38`, `:163` ("do not block solely because it is unavailable"), `:169`.
- Gap 3, no merge-gate verdict: outputs are `audit.json`, projections and a local ZIP (`SKILL.md:63`; `references/output-bundle.md:61-70`); `schemas/remediation-handoff.schema.json` always `merge_authorized=false`; nothing is read by `merge_gate.py` or `stack_safe_merge.py`.
- Odoo `plasticos-pr-review-kernel` is being retired (it guarded a deleted module and predated current invariants; CTO DIRECTIVE 2026-12-01); CEG and EIE review checklists are later candidates in their own repositories.
- Interim practice (input to this design): an interim auditor (a non-builder pool agent running `l9-pr-audit`, findings as failing tests) is operating under the Odoo CTO; its experience feeds this lane before build.

- Interim auditor, 2026-12-01T00:41Z: its failing-test commits could not be pushed onto the open lane PR (single-branch clone, first-publication and ADR-0052 refusals, no breakglass); first live result: three findings CI missed on a docs/ADR PR, each tied to a decision or invariant id. Auditor mode emits tests for the stacked `audit/<pr>-<sha>` PR (`AUDIT_AGENT.md`, write path).

## PROPOSED FIX (one bounded change)

Principle: `skills/l9-pr-audit` is the single audit engine for every repository; no per-repository review kernels; a repository supplies its law as data in the files that already own it (invariants, contracts, ADRs, hard rejects, proof commands), which the skill already discovers per run. Add an AUDITOR MODE, bound to `L9-AUDIT-001`, `l9.contract/independent-audit@1` and `l9.projection/auditor-execution@1` (release `v3.46.0`; `l9.projection/pr-audit@1` unchanged and bound alongside); the read-only mode stays for plain audits. (1) Each finding is emitted as a failing executable criterion: a test in test paths only, authored by the auditor, carrying the finding id; the skill never edits product code and does not become a remediation engine (it hands the red tests to the builder, not a patch). (2) In auditor mode the lane spec and the recorded operator decisions linked to the lane are MANDATORY inputs; a missing or unreadable spec or ledger fails the audit closed (UNKNOWN is not PASS). The conformance lane classifies each decision CARRIED/NARROWED/REINTERPRETED/SKIPPED; any non-CARRIED ⇒ FAIL. (3) Emit the G20 verdict record bound to repository + PR + exact head, which `stack_safe_merge.py` and `merge_gate.py` require, stale on any head move. No outside (ChatGPT) audit adapter is used in this flow.

## WRITE PATHS

- `skills/l9-pr-audit/**` (SKILL.md, references/, schemas/, scripts/, integrations/)

## TESTS

- `skills/l9-pr-audit/scripts/self_test.py` extended: auditor mode with no lane spec ⇒ audit FAILED (closed)
- a finding ⇒ one failing test file under a test path carrying the finding id; no product path touched
- a decision NARROWED ⇒ verdict FAIL; all CARRIED and tests green ⇒ PASS bound to the head
- read-only mode output unchanged (existing self-test cases)

## DECISION

none beyond D12 (auditor write scope) and D10 (verdict as a merge precondition).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
