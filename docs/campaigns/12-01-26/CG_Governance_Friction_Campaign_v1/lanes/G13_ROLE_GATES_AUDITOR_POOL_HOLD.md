# Lane G13: Role gates: auditor role, pool membership, campaign HOLD

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G13` (ROLE_GATES_AUDITOR_POOL_HOLD), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: audit agent role; T9 (D6 adopted); approved addition 2 (HOLD); hierarchy gaps (master/repo-CTO do not code; one auditor per pool).
- Dependencies: G04b (registry hold and decisions mirror).

## OBJECTIVE

Only `swarm_child` and `cto` roles exist; "only your own pool" is a prompt rule; nothing stops a launch or dispatch while the operator wants a campaign held.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/session_role.py:44-52` (two roles), `:67-71,149-171` (record), `:15-19` (self-registered, narrows only).
- `ops/autonomy/swarm_role_gate.py:52-67` (child deny-all), `:127-135` (launch sentinel), `:166-198,205-217` (reporting-CTO rules); no target-membership check.
- `ops/autonomy/coding_agent_binding_gate.py:302-305` (child file-tool gate).
- No hold/pause/GO anywhere in `cto_campaign.py`, `cto_mode.py`, `swarm_role_gate.py`, `MODE.yaml`.

## PROPOSED FIX (one bounded change)

(1) `ROLE_AUDITOR` and `register-auditor --cto-session` in `session_role.py`. (2) `swarm_role_gate`: auditor denied every cross-session tool like a child; a launch whose prompt carries the AUDITOR sentinel is allowed for a CTO. (3) `coding_agent_binding_gate`: an auditor may edit only test paths (`tests/**`, `**/tests/**`, `**/test_*.py`) and only in a worktree whose branch is `audit/<lane>/<pr>`. (4) Pool record: a PostToolUse hook on `create_session` appends the session id to `~/.l9/cto/pools/<cto_session>.json`; steering calls to a target outside pool ∪ {master} are denied when a pool record exists (D6 adopted). (5) HOLD: `create_session` and a `send_message` carrying `CTO ASSIGN` are denied while the campaign hold record (registry, G04b) says held; a hold is released only by an answered operator decision id recorded in the ledger. A hold record that cannot be read while a campaign record exists ⇒ deny. (6) Hierarchy gaps: a session registered as `cto` (master or repo CTO) may edit only `.l9/**` and the campaign's declared `cto_paths` (`coding_agent_binding_gate`); a pool may hold exactly one live auditor (pool record).

## WRITE PATHS

- `ops/autonomy/session_role.py`
- `ops/autonomy/swarm_role_gate.py`
- `ops/autonomy/coding_agent_binding_gate.py`
- `environment/agents/adapters/claude-code/hooks/` (new PostToolUse pool hook file)
- `environment/agents/adapters/claude-code/settings.template.json` (hook registration only)
- `tests/ops/autonomy/test_session_role.py`
- `tests/ops/autonomy/test_swarm_role_gate_pool.py` (new)
- `tests/ops/autonomy/test_swarm_role_gate_hold.py` (new)
- `tests/ops/autonomy/test_coding_agent_binding_gate_swarm_child.py`

## TESTS

- auditor `send_message` ⇒ deny; auditor Edit of `ops/x.py` ⇒ deny; of `tests/ops/test_x.py` on `audit/…` ⇒ allow
- steer a non-pool session with a pool record ⇒ deny; pool member or master ⇒ allow; no record ⇒ unchanged
- held campaign ⇒ `create_session` and `CTO ASSIGN` denied; after a recorded GO ⇒ allowed; unreadable hold ⇒ deny
- CTO Edit of `ops/x.py` ⇒ deny; of `.l9/cto-mode/x.json` or a declared cto path ⇒ allow
- second auditor launch in one pool ⇒ deny

## DECISION

none (D6 adopted; all narrowing). D2 and D9 would land here only if approved.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
