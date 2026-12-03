# Decisions: CG-GOV-FRICTION-2026-12-03-v2

The operator delegated the campaign without questions ("Don't ask me for anything ... just get it
done", 2026-12-03). Owner decisions already on record that bind this campaign are cited, not
re-asked. No authority-reserved question was opened.

| Id | Decision | By | Basis |
|---|---|---|---|
| V2-SCOPE | Six lanes (GV2-01..06), all in Cursor-Governance; selection in README.md | CTO | operator instruction 2026-12-03 |
| V2-POOL | Five builders + one auditor; no launch after the bootstrap sitting except one replacement | CTO | owner POOL-CAP 2026-12-02; MODE.yaml child_launch_rules |
| V2-MODELS | Pool agents `claude-opus-5-5`, medium effort | CTO | owner MODELS 2026-12-02 |
| V2-AUDIT | AUDIT-FLOW / SPEC-IN-PR / one_pr_per_lane: the builder publishes the lane PR with this spec; the auditor audits that head and commits failing tests onto the same PR; byte-identity proven at audit | CTO | owner AUDIT-FLOW, SPEC-IN-PR, PROTOCOL-SENTENCE, Q-1334-RED |
| V2-MERGE | Lane PRs end at ready-to-merge (required CI green + audit PASS at the same head). The CTO's `stack_safe_merge.py --run` for #1402 was refused by the session's permission classifier on 2026-12-03 (the instruction named no merge), so every merge waits for the operator's explicit word; the CTO then merges through `stack_safe_merge.py --run` | CTO | operator instruction 2026-12-03; CANONICAL_LAW §6.2.16 |
| V2-DEFER-ARCHINTEL | `architecture_intelligence` re-production waits for an admitted `.github` fix of the `gate-sdk` collision (.github #288) | CTO | semantics are `.github`'s; Cursor-Governance authors none |
| V2-DEFER-CODINGPIN | `coding-agent-domain-binding.yaml` stays on `contracts-conformance@1` until `.github` publishes successor consumer bindings | CTO | upstream `coding-agent@1`/`gar@1` still require `@1` at `acbd296` |
| V2-HANDS-OFF | No memory-repository lane; no law, ruleset, merge-queue setting, secret or deploy change | CTO | owner MEM-DEFER, MEMORY-HANDS-OFF, OP-DELEGATE reserved list |
| V2-BASE | Lane PRs target `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2`. The CTO creates and pushes that branch from fetched `origin/main` after #1402 merges, before any non-GV2-01 launch. GV2-01 may launch while #1402 is open, stacked on that PR (`PR_STACK=auto`); after #1402 merges, GV2-01 uses the same campaign branch. No lane PR opens against `main`. | CTO | AGENTS.md one integration branch per campaign; #1403 review |
