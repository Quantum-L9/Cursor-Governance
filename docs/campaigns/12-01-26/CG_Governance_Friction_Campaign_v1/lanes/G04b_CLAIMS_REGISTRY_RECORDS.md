# Lane G04b: Registry comment carries decisions, verdicts, hold and notices; release needs stood-down

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G04b` (CLAIMS_REGISTRY_RECORDS), priority P1-HIGH, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: approved additions 2 and 3 (remote store); F7 (reader); S43; verdict mirror.
- Dependencies: none.

## OBJECTIVE

The per-repo registry issue holds lane claims only; it is the one remote, durable store a CTO can write and the master can read, but it has no field for decisions, verdicts or hold.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/cto_claims.py:18-22,63-68,316-389` (one JSON comment per campaign, REST), `:15-16,666-718` (`notice`, `sent=False`).
- `governance/cto-mode/schemas/claims.schema.json:20-29` (lane, paths, pr, state only).

## PROPOSED FIX (one bounded change)

Extend `l9.cto-claims/v1` → `v2` with `decisions[]`, `verdicts[]`, `hold {held, since, released_by}` and an exported reader for notices, decisions, verdicts and hold; `release` requires the child's `stood-down` line; v1 records still read.

## WRITE PATHS

- `ops/autonomy/cto_claims.py`
- `governance/cto-mode/schemas/claims.schema.json`
- `tests/ops/autonomy/test_cto_claims.py`

## TESTS

- v1 record still reads
- round-trip of decisions/verdicts/hold
- unreadable registry ⇒ UNKNOWN, never empty
- release without stood-down ⇒ refused

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
