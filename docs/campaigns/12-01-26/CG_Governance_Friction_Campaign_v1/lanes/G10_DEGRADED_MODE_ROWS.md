# Lane G10: Dated degraded-mode rows for host and environment friction

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G10` (DEGRADED_MODE_ROWS), priority P3-LOW, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: B1, B2, B6, C5, T2, T10, T12, S16, S25, S34, S36, S59; merge-inventory line `docs/DEGRADED_MODE_CONTRACT.md:50`.
- Dependencies: after G07 (names its command) and G19 (single merge path).

## OBJECTIVE

Sessions hit host and environment conditions that have no documented response, so each one improvises.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `docs/DEGRADED_MODE_CONTRACT.md:49,127-128,236-243,258-266` (GraphQL rows exist); `:469,496` (GitHub proxy 403 rows only); `:534` (classifier refusing `add_repo`).
- No row for: venv missing after restart, services down, Mac folder not offered, memory connector CONNECT_TIMEOUT, codeload/archive 403, Actions outage, worker restart dropping calls, green CI not waking a session, clock drift, read-only baseline worktree.
- `/root/.ccr/README.md:54-59` (proxy 403: report, do not route around).

## PROPOSED FIX (one bounded change)

Append one dated row per condition: symptom, how to confirm, the sanctioned action (G07's repair command; consumer `make services-up`; `list_computer_folders` reasons; `memory: UNAVAILABLE` line; report the blocked host, or a pinned-commit `git fetch` recorded as source-equivalent; re-issue idempotent calls; `send_later` check-in; `date -u` before reporting times; `worktree_add_wired.sh` for baselines). Also redirect the stale merge sentence at `:50` ("`gh pr merge` is GraphQL … merge needs the scoped receipt") to `stack_safe_merge.py --run` (REST-first), per the merge inventory.

## WRITE PATHS

- `docs/DEGRADED_MODE_CONTRACT.md`

## TESTS

- existing doc/contract validators that read this file (find with `grep -rl DEGRADED_MODE_CONTRACT tests`)

## DECISION

none for the rows. Allowing `codeload.github.com` in the environment is D5 (operator).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
