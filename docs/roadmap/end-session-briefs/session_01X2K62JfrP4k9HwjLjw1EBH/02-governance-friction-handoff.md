# End-session brief 2 of 2 — Governance friction handoff (PR #1684)

## Environment friction (Cursor-Governance)

```text
environment friction:
  - footprint-vs-one-pr-per-lane — detail: ADR-0052 footprint refuses any remediation that touches a file outside the PR's original scope, while the CTO invariant one_pr_per_lane forbids a second PR; an auditor finding whose fix needs one more file (an inventory list, a gate) deadlocks the lane
  - g13-binds-whole-test-file — detail: once an auditor commit touches a test module, G13 treats the whole file as auditor-authored, so the builder cannot fix its own tests outside the AUDITOR-SECTION ([M-158] refusal on test_swarm_role_gate_timeout.py)
  - provenance-keys-on-local-branch-name — detail: GATE-FX-2 auditor_verdict_provenance finds the lane PR by the local branch name, so a local branch named differently from the PR head (or a stacked child) cannot merge its parent's auditor commits
blockers: none
degraded bootstrap: none
workarounds:
  - footprint-vs-one-pr-per-lane — workaround: CTO ruling [M-131]: stacked child PR via PR_STACK=auto (#1692, l9-ci-core#468)
  - g13-binds-whole-test-file — workaround: auditor-2 patch via AUD-PATCH-ROUTE
  - provenance-keys-on-local-branch-name — workaround: rename the local branch to the PR head name
governance actions: none
```
