# Lane G03: One merge model and the missing protocol clauses in MODE.yaml and lcto.md

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G03` (CTO_PROTOCOL_TEXT), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `35161cfb`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T1 (D1), T8, F5, T2 (status vocabulary), T3 (doc option), T15 (open PRs before answering), S13, S32, S46, S54, S56, S57.
- Dependencies: after in-flight lane H (T17, edits MODE.yaml) and after G04, G05 merge (documents their commands).

## OBJECTIVE

The protocol says a reporting CTO merges on a master directive, which law and the host both refuse; it lacks rules that sessions tripped over (read-only launch then ASSIGN, secret-shaped fixtures, memory connector down, transcript telemetry, unstated coordinator powers, runbooks in scratch, archive before brief, stale check-ins, one close-out PR).

## EVIDENCE (verified 2026-11-30 on `main` @ `23e69af7`, rechecked at `35161cfb` where cited)

- T1: `governance/cto-mode/MODE.yaml:207`, `:221-222`, `:312`, `:158-162`, `:256`; `commands/lcto.md:132-133,146`; `ops/autonomy/merge_gate.py:204-209`. Law: `CANONICAL_LAW.md:1781-1790` (§6.2.16), `:1701-1712` (§6.2.15), `:1467` (§6.2.13 excludes relayed turns). `ops/config/merge-authority.json` = `disabled`.
- T8: `MODE.yaml:251-258` (`child_brief_must_include`), `:294` (ASSIGN replaces scope); the denial phrase "Destructive or Unwanted Actions" occurs nowhere in the repo (host classifier).
- F5: `.gitleaks.toml` (16 lines) has no test convention; brief template at `MODE.yaml:250`.
- T2: `docs/DEGRADED_MODE_CONTRACT.md:22-24,45,368-380` cover an unbound stdio runtime only.
- T3: `ops/autonomy/cto_campaign.py:86` (pool status MCP-only); `MODE.yaml:225-229,307` (upward send optional).
- T15/S39: `cto_campaign.py:314-330` `campaign_prs()` covers campaign PRs only.
- S13 `governance/cto-mode/ownership.yaml:30-39` (CI paths only); S32/S54/S57 no clause in MODE; S46 `MODE.yaml:401-402`; S56 `MODE.yaml:415`.

## PROPOSED FIX (one bounded change)

(a) After D1, rewrite the merge sentences in `MODE.yaml`, `commands/lcto.md` and the `merge_gate.py` message string to the one chosen model. (b) Add: every launch and every ASSIGN states write paths and the publish path; a lane launched read-only is stood down, not reassigned. (c) Brief item: secret-shaped fixtures are assembled at runtime. (d) Status line `memory: UNAVAILABLE (connector, <reason>)` and owed facts listed in the final report. (e) Check-ins read `list_events(kinds:["assistant"], after_id:<last>)`; a reporting CTO's upward CTO-* send is mandatory. (f) Before answering about PRs, list open PRs on the base over REST. (g) Extend `ownership.yaml` beyond CI paths (S13). (h) Runbooks are committed with the work (S32); CTO vs operator action list (S54); no archive before the brief is published (S46); delete pending check-ins on merge (S56); several CTOs' close-out briefs go in one PR (S57).

## WRITE PATHS

- `governance/cto-mode/MODE.yaml`
- `commands/lcto.md`
- `governance/cto-mode/ownership.yaml`
- `ops/autonomy/merge_gate.py` (message string at :204-209 only)
- `tests/ops/autonomy/test_cto_mode.py`
- `tests/ops/autonomy/test_swarm_role_gate_launch.py`

## TESTS

- canonical prompt byte-match in `test_swarm_role_gate_launch.py` updated to the new text
- a guard that no protocol file says a reporting CTO merges on a relayed directive (if D1 = a)
- brief item and ASSIGN wording present (`test_cto_mode.py`)
- `tests/ops/autonomy/test_merge_gate_swarm_child.py` unchanged and green

## DECISION

D1 (merge model) blocks part (a) only; parts (b)-(h) need none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
