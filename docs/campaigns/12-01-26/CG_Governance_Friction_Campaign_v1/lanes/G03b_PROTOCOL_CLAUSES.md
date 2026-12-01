# Lane G03b: MODE.yaml clauses: scope in ASSIGN, fixtures, memory status, check-ins, open PRs, ownership, master role

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G03b` (PROTOCOL_CLAUSES), priority P2-MEDIUM, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T8, F5, T2, T3 (doc), T15 (open PRs), S13, S32, S46, S54, S56, S57, approved addition 8.
- Dependencies: after G03a (same file); after G04a (documents its commands).

## OBJECTIVE

Rules that sessions tripped over are missing from the protocol.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- T8: `MODE.yaml:251-258` (`child_brief_must_include`), `:294` (ASSIGN replaces scope); the denial phrase "Destructive or Unwanted Actions" occurs nowhere in the repo (host classifier).
- F5: `.gitleaks.toml` (16 lines) has no test convention; brief template at `MODE.yaml:250`.
- T2: `docs/DEGRADED_MODE_CONTRACT.md:22-24,45,368-380` cover an unbound stdio runtime only.
- T3: `ops/autonomy/cto_campaign.py:86` (pool status MCP-only); `MODE.yaml:225-229,307` (upward send optional).
- T15/S39: `cto_campaign.py:314-330` `campaign_prs()` covers campaign PRs only.
- S13 `governance/cto-mode/ownership.yaml:30-39` (CI paths only); S32/S54/S57 no clause in MODE; S46 `MODE.yaml:401-402`; S56 `MODE.yaml:415`.
- Approved 8: MODE.yaml has no "does not code, does not push" sentence; nearest are `:212-213`, `:234-236`; the push-demanding Stop hook is the host's `/root/.claude/stop-hook-git-check.sh` (outside the repo); the repo's Stop hooks only observe (`memory_writeback.py:400,489`).

## PROPOSED FIX (one bounded change)

(b)-(h) of rev1 G03, plus: "the master authors no commits; campaign state lives under `.l9/` and in the registry; anything the master must keep goes through its own `make pr`" (approved 8). Same file as G03a: sequenced after it, different sections.

## WRITE PATHS

- `governance/cto-mode/MODE.yaml` (child brief, ASSIGN, check-in, handoff, campaign_tooling sections)
- `governance/cto-mode/ownership.yaml`
- `tests/ops/autonomy/test_cto_mode.py` (new cases only)

## TESTS

- brief item, ASSIGN scope wording, memory status line and master-role clause present

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
