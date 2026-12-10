# End-session brief 2 of 2 — Governance friction handoff (PR #150)

## Environment friction (Cursor-Governance)

```text
environment friction:
  - pec-fill-no-config — detail: cto_campaign.py pec-fill does not pass CONFIG to the pec-container runner; per-target scratch configs (l9-state) needed an exported CONFIG
  - pins-resolvable-vs-generators — detail: PEC verify gate pins_resolvable flags every sha256 in a declared generator output (uv hash lock), so no digest-emitting generator can pass
  - pec-no-task-resume — detail: PEC container runner has no per-task resume; host restarts about 25 min apart on 2026-12-08/09 killed long runs and forced full re-runs
  - pec-validator-grep-L — detail: grep -L exits 1 even when the pattern is absent; validators needing absence must use awk exit 1
  - cto-gate-overrefusal — detail: CTO binding gate refuses heredoc python, unresolvable vars, redirects and dir-scoped cd as undeterminable writes even inside .l9
  - grants-file-repo-ambiguity — detail: G13 auditor registry reads cto-grants.json from the repo where git am runs, not Cursor-Governance; lcto-pec does not say so
  - cross-session-msg-lost — detail: B-SCE questions sent 23:44Z never reached CTO-COMPILER (container restart); builder blocked about 75 min
blockers: none
degraded bootstrap: none
workarounds:
  - pec-fill-no-config — workaround: export CONFIG before pec-fill
  - pins-resolvable-vs-generators — workaround: none; routed to CG#1712 B-GENPINS
  - pec-no-task-resume — workaround: requeue whole run
  - pec-validator-grep-L — workaround: awk pattern exit 1 file
  - cto-gate-overrefusal — workaround: literal .l9 paths, Edit/Write tools, name files
  - grants-file-repo-ambiguity — workaround: master routed authorship to the target repo
  - cross-session-msg-lost — workaround: master relayed
governance actions: none
```
