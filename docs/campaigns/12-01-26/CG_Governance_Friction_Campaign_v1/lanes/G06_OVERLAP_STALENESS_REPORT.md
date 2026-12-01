# Lane G06: Overlap gate reports dormant and behind owners (report-only)

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G06` (OVERLAP_STALENESS_REPORT), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T4, S4.
- Dependencies: none.

## OBJECTIVE

The overlap gate blocked a publish on a PR dormant 7 days and behind main (#1165, #166) and gave no staleness facts; the only non-stacking route, `PR_OVERLAP=ignore`, was refused by the host.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/scripts/pr_overlap_check.py:210-228` `open_prs()` fetches number, head ref, base ref only.
- `ops/scripts/pr_overlap_check.py:581-585` routing text.
- `PR_OVERLAP` appears only in `ops/autonomy/surface_profile.yaml:200`; the refusal was the host classifier.

## PROPOSED FIX (one bounded change)

Fetch `updated_at` and head sha; for each blocker print `PR #N dormant Xd, behind <base> by K` (REST compare) and route to: commit into the owning PR, or a CTO waiver recorded in decisions.json with a stated `PR_OVERLAP=ignore` justification. The block verdict does not change.

## WRITE PATHS

- `ops/scripts/pr_overlap_check.py`
- `ops/scripts/tests/test_pr_overlap_check.py`
- `tests/ops/scripts/test_pr_gate_overlap_routing.py`

## TESTS

- a blocker fixture with old `updated_at` prints dormant days and behind-by
- the verdict is still BLOCK
- compare failure prints UNKNOWN staleness, verdict unchanged

## DECISION

none (report-only). Any automatic pass for dormant PRs would loosen the gate and is not proposed.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
