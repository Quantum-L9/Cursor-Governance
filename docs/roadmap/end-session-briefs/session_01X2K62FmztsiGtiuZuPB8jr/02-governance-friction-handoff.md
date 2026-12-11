# End-session brief 2 of 2 — Governance friction handoff (PR #1888)

## Environment friction (Cursor-Governance)

```text
environment friction:
  - memory-binding-stale-primary-checkout — detail: end-session repair-write fails BINDING_FAILED: the session's primary checkout /home/user/Cursor-Governance stays at 2bb7d4a (uv.lock pins l9-graphite-memory 3.4.5) while the SSOT memory-binding pin expects 3.4.7; make memory-binding heals from the stale lock and stays 3.4.5
  - skill-invocation-host-refusal — detail: commissioned builders cannot invoke l9-coding-agent: Skill tool refuses under disable-model-invocation; create_session refuses a '/'-leading seed; a seed naming /l9-coding-agent mid-text is refused too (CNV-20 PROBE)
blockers: none
degraded bootstrap: none
workarounds:
  - memory-binding-stale-primary-checkout — workaround: none taken: the primary checkout is not reset by an agent; continuation close not written for session b79638a9
  - skill-invocation-host-refusal — workaround: none; founder-reserved: user-typed /l9-coding-agent or a disable-model-invocation change (spec docs/campaigns/12-10-26/cto-protocol/lanes/CODING-AGENT-BIND.md, PR 1888)
governance actions: none
```
