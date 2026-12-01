# Lane G08: `session_debt.py handoff` reads the named consumer workspace

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G08` (SESSION_DEBT_CONSUMER_HANDOFF), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: C9.
- Dependencies: none.

## OBJECTIVE

For a consumer repository the handoff carries objective, status and next only; unpushed branches and open findings are dropped, so briefs are written by hand.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/session_debt.py:297-306` `is_governance_workspace`; `:348` filters roots to governance.
- `ops/autonomy/session_debt.py:507-535` `cmd_handoff` writes into the consumer `--workspace`.
- `ops/memory/session_handoff.py:278-289` the Stop hook points agents at this command.

## PROPOSED FIX (one bounded change)

In `build_handoffs`, read publish debt and findings for the named `--workspace` whatever its origin; friction keeps going to the governance root (`:310-317`); update the `:340-345` docstring.

## WRITE PATHS

- `ops/autonomy/session_debt.py`
- `tests/ops/autonomy/test_session_debt.py`

## TESTS

- a consumer-origin workspace with an unpushed branch and an open finding appears in `handoff.json`
- friction still lands in the governance ledger

## DECISION

none (widens a report, not a permission).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
