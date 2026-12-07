# Lane AUTH-ORDER-HOOK — CG-ARC-01: every authority-chain emitter ranks org law first

Campaign: CG-ARC-01. Repository: Quantum-L9/Cursor-Governance.
Assigned 2026-12-06 (EST) by CTO ASSIGN AUTH-ORDER-HOOK, after #1564 merged.
Branch: `agent/arc-l/auth-order-hook` from `origin/main` @ `7b73380`.

## Why

#1564 (CF-05) put rung 0, `Quantum-L9/.github` org global semantics and org
policy, above `CANONICAL_LAW.md` in `rules/01-authority-chain.mdc`, `CLAUDE.md`,
`AGENTS.md` (O4) and `CANONICAL_LAW.md` (`ORG_AUTHORITY_ABOVE_CG_LAW_V1`). The
SessionStart banner and the adapter bootstraps still printed the old chain with
`CANONICAL_LAW.md` first. This lane changes only wording. It grants no authority
and moves no rung: rung 0 already ranks first by #1564.

## Emitters (census at `origin/main` 81f76aa, rechecked at 7b73380)

| Id | Emitter | Owning source | Change |
|---|---|---|---|
| E1 | SessionStart banner | `environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh` | rung 0 added before `CANONICAL_LAW.md` |
| E2 | Committed hook mirror | `.claude/hooks/session_start_claude_governance.sh` | regenerated from E1 by `ops/scripts/reconcile_claude_settings.py --skip-user` |
| E3 | SessionStart spec | `environment/agents/adapters/claude-code/hooks/SESSION_START_SPEC.md` | item 2 names rung 0 |
| E4 | Codex block | `environment/agents/adapters/codex/agents-block.md` | rung 0 added |
| E5 | Gemini block | `environment/agents/adapters/gemini/gemini-block.md` | rung 0 added |
| E6 | Generic bootstrap template | `environment/agents/adapters/generic/bootstrap.template.md` | rung 0 added |
| E7 | Manus bootstrap | `environment/agents/adapters/manus/session_bootstrap.md` | rung 0 added; `validate_manus_adapter.py` order check still passes unchanged |
| R1 | Invariant index | `INVARIANTS.md` (managed) | rung 0 added |
| R2 | Agents handoff pack | `environment/agents/HANDOFF.md` (two sentences) | rung 0 added |
| R3 | Agents analysis note | `environment/agents/analysis_notes.md` | rung 0 added |
| E8 | Generated root docs (audit F1 at a6fd4d48) | `skills/l9-update-agent-docs/scripts/doc_root.py` `render_claude`, `render_agents` | `0.` rung-0 item before `CANONICAL_LAW.md` |
| E9 | Skill authority list (found by the widened sweep) | `skills/l9-chat-extraction/SKILL.md` "Authority Order" | `0.` rung-0 item added |
| E10 | Skill authority list (found by the widened sweep) | `skills/l9-graphiti-memory/SKILL.md` "Authority" | `0.` rung-0 item added |

Not emitters, left unchanged: `ops/scripts/check_governance_wiring.sh:194`
(symlink output), `environment/program-execution/scripts/apply_repository_alignment.py:11`
(marker), the synthetic CLAUDE.md fixtures in `skills/l9-update-agent-docs/tests/`,
and historical plans and campaign fixtures. `AGENTS.md:8` stays byte-identical
(additive_only); #1564's O4 already corrects it.

## Acceptance criteria

1. Each of E1–E7 and R1–R3 names rung 0 (`Quantum-L9/.github` org global
   semantics and org policy, wording from `rules/01`) before
   `CANONICAL_LAW.md`.
2. E2 is regenerated from E1, and `reconcile_claude_settings.py --skip-user
   --check` reports no drift.
3. `tests/ops/scripts/test_authority_order_emitters.py` fails when any listed
   emitter omits rung 0 or ranks it below `CANONICAL_LAW.md`. It also sweeps the
   emitter surfaces for unlisted restatements of the chain. Run against
   `origin/main` text, it failed all 11 listed emitters.
4. No existing test is edited, skipped or weakened. The Manus order validator
   and its tests are unchanged and pass.
5. No protected root file is rewritten: `CANONICAL_LAW.md` and `AGENTS.md` are
   untouched. No status or admission field changes.
6. Audit F1 (a6fd4d48) is fixed. The auditor's
   `tests/ops/scripts/test_auth_order_hook_audit.py` is committed unchanged
   (sha256 `6ddfaffb…edbd`) and passes.
7. The sweep reads Markdown, rules, shell and Python sources. It treats a chain
   written as a numbered list under an authority heading like a `>`/`→` chain.
   Run against `origin/main` text, it catches `doc_root.py` and both skill lists,
   and all 15 pins fail. `AGENTS.md:8` is exempt only while its additive-only
   file carries the `ORG_LAW_CONFLICT_RULINGS_V1` O4 correction; a test checks
   that condition.
