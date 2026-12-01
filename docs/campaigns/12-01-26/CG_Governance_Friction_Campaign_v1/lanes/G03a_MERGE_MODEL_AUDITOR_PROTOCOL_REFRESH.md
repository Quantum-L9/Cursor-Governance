# Lane G03a: MODE.yaml/lcto.md: the D1 merge model, the auditor role and loop, protocol refresh

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G03a` (MERGE_MODEL_AUDITOR_PROTOCOL_REFRESH), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T1 (D1 = a), audit agent, findings-as-tests loop, approved addition 5; operator ruling: role hierarchy (HIERARCHY.md); S13.
- Dependencies: G26 for the auditor mode name (text can land first, marked BLOCKED).

## OBJECTIVE

The protocol still says a reporting CTO merges on a master directive; there is no auditor role, prompt or loop; a running CTO cannot pick up a MODE.yaml change (sessions launched before #1199 still refuse to message the master).

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `governance/cto-mode/MODE.yaml:209-214` (`cto_integrates_never_remediates`), `:219-237` (`cto_reports_to_master`), `:238-241` (roles: cto, swarm, integration_agent), `:295-306` child prompt, `:309-315` reporting CTO prompt; `commands/lcto.md:132-133,146` (lines at `9d8be07b`).
- `ops/autonomy/projection_mode.py:322,332` (render), `:274,311,171-192` (checks), `:447-475` (`build_launch_spec`), `:748-750` (STALE on digest change), `:791-814,821-843` (only the digest is stored).
- `ops/autonomy/cto_mode.py:20-37` (thin wrapper). Pre-#1199 sessions: system prompt rendered once at launch, and their governance clone keeps the old gate (rule 55: SessionStart never fetches; `swarm_role_gate_wrap.py:16`).

## PROPOSED FIX (one bounded change)

(1) Merge model D1 (a): agents publish, CTOs prove and report `ready-to-merge`, only the master merges, with `stack_safe_merge.py --run` (via `cto_train.py run`); rewrite `:209-214`, `:219-237`, `:309-315`, `lcto.md:132-133,146`. (2) `roles.auditor`, invariant `audit_before_merge`, `auditor_system_prompt` (sentinel for G13), and the AUDIT_AGENT.md loop as protocol text; `build_launch_spec --role auditor`; render and check functions. (3) `cto_mode.py refresh`: verify the governance clone is at origin/main (else report behind and stop: `/ff` first), re-request, store the protocol text with its digest, and print the `operating_protocol` diff since the last request; the CTO then sends `CTO REBIND` stating that the refreshed transcript text supersedes the launch prompt where they conflict. (4) Write the role hierarchy of `HIERARCHY.md` into `MODE.yaml` `roles` (operator, master CTO, repo CTO, builder, auditor: may / may not / reports to / launched by) and into `governance/cto-mode/ownership.yaml` (who owns which decision); extend `ownership.yaml` beyond CI paths (S13). The master never audits; a repo CTO never codes or merges; the auditor never builds or merges.

## WRITE PATHS

- `governance/cto-mode/MODE.yaml` (merge, roles, invariants, auditor prompt sections)
- `commands/lcto.md`
- `governance/cto-mode/ownership.yaml`
- `ops/autonomy/projection_mode.py`
- `ops/autonomy/cto_mode.py`
- `tests/ops/autonomy/test_cto_mode.py`
- `tests/ops/autonomy/test_swarm_role_gate_launch.py`
- `tests/ops/autonomy/test_cto_reports_to_master.py`

## TESTS

- no protocol file says a reporting CTO merges
- auditor prompt renders and byte-matches; launch-spec `--role auditor` carries the sentinel
- `refresh` on a behind clone ⇒ stops with BEHIND; on a current clone ⇒ prints the diff
- hierarchy roles present and each names its enforcing gate or lane

## DECISION

none (D1 decided). Mechanical enforcement is G13/G19/G20 under D10.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
