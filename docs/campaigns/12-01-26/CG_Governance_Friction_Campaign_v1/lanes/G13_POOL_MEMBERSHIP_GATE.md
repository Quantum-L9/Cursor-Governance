# Lane G13: `swarm_role_gate` checks that a steered session is in the CTO's own pool

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G13` (POOL_MEMBERSHIP_GATE), priority P3-LOW, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `35161cfb`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T9 (D6); landing lane for D2 and D9 if approved.
- Dependencies: D6.

## OBJECTIVE

"Only your own pool" is a prompt rule: the gate does not check the target of `send_message`, `interrupt`, `archive` or session-setting calls.

## EVIDENCE (verified 2026-11-30 on `main` @ `23e69af7`, rechecked at `35161cfb` where cited)

- `ops/autonomy/swarm_role_gate.py:166-198,205-217` (child deny-all, reporting-CTO master rule, launch sentinel).
- `ops/autonomy/session_role.py:67-71,149-170` role records are per container.
- `ops/autonomy/cto_campaign.py:226-242` `pool set --session` (hand-maintained); `governance/cto-mode/schemas/campaign.schema.json:30`.

## PROPOSED FIX (one bounded change)

A PostToolUse hook on `create_session` appends the new session id to `~/.l9/cto/pools/<cto_session>.json`; `swarm_role_gate` denies steering calls to a target outside pool ∪ {master} when a pool record exists. No record ⇒ no change.

## WRITE PATHS

- `ops/autonomy/swarm_role_gate.py`
- `ops/autonomy/session_role.py`
- `environment/agents/adapters/claude-code/hooks/` (new PostToolUse hook file)
- `environment/agents/adapters/claude-code/settings.template.json` (hook registration)
- `tests/ops/autonomy/test_swarm_role_gate_pool.py` (new)
- `tests/ops/autonomy/test_session_role.py`

## TESTS

- send_message to a non-pool session with a pool record ⇒ deny
- to a pool member or the master ⇒ allow
- no pool record ⇒ unchanged behaviour

## DECISION

D6 (new restriction; operator sign-off). D2 and D9 would land here only if approved.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
