# Lane G04: `cto_campaign.py close`, notices in `tick`, open PRs on the base, transcript digest

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G04` (CAMPAIGN_TOOLING), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `35161cfb`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: F6, S41, F7, T15 (open PRs, close-out), S39, T3 (digest), S43, S38 (D3).
- Dependencies: none.

## OBJECTIVE

Campaigns close by hand and can leave open lane PRs without an owner; cross-CTO notices are written but never read; `tick` sees only campaign PRs; transcripts are mostly telemetry; a claims release is self-asserted.

## EVIDENCE (verified 2026-11-30 on `main` @ `23e69af7`, rechecked at `35161cfb` where cited)

- `ops/autonomy/cto_campaign.py:742-801` subcommands init, pool, lane, tick, decide; no `close`.
- `ops/autonomy/cto_claims.py:15-16,666-718` `notice` writes the registry comment, `sent=False`; `cto_campaign.py` never reads notices.
- `ops/autonomy/cto_campaign.py:314-330` `campaign_prs()`; `:86` pool status is MCP-only.
- `governance/cto-mode/schemas/campaign.schema.json` has no design setting (S38).
- S43: `cto_claims.py` release has no stood-down evidence.

## PROPOSED FIX (one bounded change)

Add `close` (refuses while a tracked PR is open unless each has `--owner <session>`; an unreadable PR leaves the result undetermined), `tick` reads notices addressed to the campaign and, with `--all-open`, lists open PRs on the base not in the campaign; `digest --events <saved list_events JSON> --since <ts>` prints only CTO-* lines per session; `cto_claims release` requires the child's `stood-down` line; `design_first` field in the schema, set by `init --design-first`, only after D3.

## WRITE PATHS

- `ops/autonomy/cto_campaign.py`
- `ops/autonomy/cto_claims.py`
- `governance/cto-mode/schemas/campaign.schema.json`
- `tests/ops/autonomy/test_cto_campaign.py`
- `tests/ops/autonomy/test_cto_claims.py`

## TESTS

- close refuses with an open unowned PR; passes when all merged/closed or owned; unreadable ⇒ undetermined
- a notice for this campaign appears once in the tick delta; unreadable registry ⇒ UNKNOWN, not empty
- `tick --all-open` lists a foreign open PR on the base
- digest prints only CTO-* lines from a fixture dump
- release without a stood-down line is refused

## DECISION

D3 for the `design_first` field only.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
