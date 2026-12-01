# Lane G04a: `cto_campaign.py`: durable ledger, HOLD/GO, close, notices, open PRs, digest, lane decision ids

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G04a` (CAMPAIGN_TOOLING_LEDGER_HOLD), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: approved additions 2 and 3; F6, S41, F7 (reader side), T15, S39, T3 (digest); S38 (D3).
- Dependencies: G04b.

## OBJECTIVE

The decision ledger is a container-local file lost with the container; there is no HOLD; campaigns close by hand; `tick` ignores notices and foreign PRs; nothing links a PR to the decisions it must satisfy.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/cto_campaign.py:11-14,61,103-112,153-157` (`.l9/cto-mode/decisions.json`, atomic replace); `.gitignore:119`; `ops/autonomy/projection_mode.py:49-94` (`/.l9/` excluded).
- `governance/cto-mode/schemas/decisions.schema.json`; `decide_ask` `:620-663`, `decide_answer` `:666-696`, `brief_block` `:708-728` (all answered decisions, no subset).
- `ops/autonomy/cto_campaign.py:742-801` (no close/hold), `:314-330` (`campaign_prs()`), `:86`.
- `governance/cto-mode/schemas/campaign.schema.json` (`pool_entry.prs[]`, no decision ids, no hold).

## PROPOSED FIX (one bounded change)

(1) `decide push` mirrors the ledger into the campaign's registry comment after every ask/answer (G04b writer); `decide show --remote` reads it back; a local/remote mismatch is reported. (2) `hold` and `release --decision <id>` (release needs an answered operator decision); hold state lives in the registry record. (3) Lane record gains `decisions: [ids]`; `decide brief --ids` emits only those; the PR intent composer gets a `Decisions:` trailer. (4) `close`, `tick` notices and `--all-open`, `digest` (as rev1 G04). (5) `init --design-first` only after D3.

## WRITE PATHS

- `ops/autonomy/cto_campaign.py`
- `governance/cto-mode/schemas/campaign.schema.json`
- `governance/cto-mode/schemas/decisions.schema.json`
- `tests/ops/autonomy/test_cto_campaign.py`

## TESTS

- ledger survives deletion of the local file (restored from the registry mirror)
- `release` without an answered decision ⇒ refused
- `decide brief --ids D1,D6` ⇒ exactly those
- close / notices / all-open / digest cases from rev1

## DECISION

D3 for `design_first` only.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
