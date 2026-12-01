# Lane G14: Branch hygiene catches squash merges; self-check runs the claude-code adapter tests

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G14` (WORKFLOW_HYGIENE), priority P3-LOW, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: C1, S5 (D4 for scheduled deletion), S67.
- Dependencies: none.

## OBJECTIVE

Merged branches pile up because sessions cannot delete refs and the weekly workflow only reports, and treats a branch as merged only by ancestry; the claude-code adapter tests that cover the memory validator run in no workflow.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `.github/workflows/branch-hygiene.yml:9-10,22,40,66-73` (report by default; ancestry test).
- `gh api repos/Quantum-L9/Cursor-Governance` ⇒ `delete_branch_on_merge: true` (2026-11-30).
- `.github/workflows/governance-self-check.yml:126` runs Cursor adapter tests only; `environment/agents/adapters/claude-code/tests/test_memory_front_door.py:146`.

## PROPOSED FIX (one bounded change)

Branch hygiene also counts a branch whose PR closed as merged (REST `pulls?state=closed&head=`); the scheduled run deletes merged branches only after D4. Self-check adds the claude-code adapter test directory.

## WRITE PATHS

- `.github/workflows/branch-hygiene.yml`
- `.github/workflows/governance-self-check.yml`
- `tests/github_workflows/` (matching workflow tests, if present)

## TESTS

- workflow lint (actionlint)
- a dry-run report lists a squash-merged branch

## DECISION

D4 for scheduled deletion only; the detection change and self-check addition need none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
