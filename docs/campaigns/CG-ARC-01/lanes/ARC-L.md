# Lane ARC-L — CG-ARC-01 MD-08: structural defects in the root law documents

Campaign: CG-ARC-01 r3.2 (operator direction D4, D7, relayed by the master CTO).
Repository: Quantum-L9/Cursor-Governance. Base: `origin/main` @ `59302a8`.
Branch: `agent/arc-l/law-defects`. Assigned 2026-12-06 (EST).

This lane makes bounded corrections only. It adds no doctrine, transplants
nothing, and carries no merge authority. Defects come from census lanes L3 and
L4 at CG@59302a8 and were re-verified at that head before any edit.

## Method

- `CANONICAL_LAW.md` and `AGENTS.md` are `additive_only`
  (`ops/config/root-file-protection.json`). Their existing text is never
  rewritten or deleted. Each gets exactly one dated, append-only correction
  amendment. Every entry names the defect, its coordinate and the corrected
  reading.
- Where two texts contradict, the higher rung of the authority chain
  (`CLAUDE.md`, rule 01) wins. Where recording that precedence would itself
  change what an operating plane does, the text stays as written and the entry
  records escalation condition (1) with a recommendation.
- `INVARIANTS.md` and `ARCHITECTURE.md` are `managed` and are edited in place.
- Memory-owned clauses (§8) are corrected only for version-pin facts that the
  repository binding (`ops/config/memory-binding.json`, `pyproject.toml`,
  `uv.lock`) proves. Memory doctrine is untouched.
- D4: no header status or admission field is changed.

## Acceptance criteria

1. `CANONICAL_LAW.md` and `AGENTS.md` change only by appending one dated
   correction-amendment section each, and the Root-file append-only gate
   (`ops/scripts/validate_root_file_protection.py`) passes.
2. Each listed defect is either corrected with its coordinate and corrected
   reading, or recorded as escalation condition (1) with a recommendation.
3. `INVARIANTS.md` and `ARCHITECTURE.md` state the actual workflow count
   (`ls .github/workflows | wc -l`) and cite no nonexistent contract.
4. Rules 03 and 98 state the bound memory version, and the generated llm-rules
   are regenerated in the same PR (`project_llm_rules.py --check` passes).
5. No status or admission field changes, and no test is skipped or weakened.

## Defect ledger (verified at 59302a8)

| # | File | Defect | Disposition |
|---|---|---|---|
| L1 | CANONICAL_LAW.md | §6.2.10 appears twice (lines 1193, 1236) | corrected (C1) |
| L2 | CANONICAL_LAW.md | §5.1 appears twice (lines 587, 1053) | corrected (C2) |
| L3 | CANONICAL_LAW.md | §6.2.18 and §6.2.19 absent (§6.2.17 → §6.2.20) | corrected (C3) |
| L4 | CANONICAL_LAW.md | §6.2.13 item 9 (line 1561) precedes item 8 (line 1568) | corrected (C4) |
| L5 | CANONICAL_LAW.md | "Diagnose First kernel path" is three sections (649, 672, 826) | corrected (C5) |
| L6 | CANONICAL_LAW.md | `FIRST_PUBLICATION_PLANE_V1` marker sits above §8.5 (line 997), not §6.2.8 | corrected (C6) |
| L7 | CANONICAL_LAW.md | §8.17 pins memory 3.4.0; binding and lock bind 3.4.5 | corrected (C7) |
| L8 | CANONICAL_LAW.md | §6.2.7 (Cursor stops after commit) vs `surface_profile.yaml` and rules 48/88/99 | escalation (1) (C8) |
| L9 | CANONICAL_LAW.md | §5.1 (2026-08-12) says session start may ff-or-swap vs contract C3 and rule 55 | escalation (1) (C9) |
| L10 | AGENTS.md | `SESSIONSTART_SECRETS_PLANE_V1` section twice (1452–1474, 1510–1532) | corrected (A1) |
| L11 | AGENTS.md | names `ops/autonomy/kernel_gate.py`, which does not exist | corrected (A2) |
| L12 | AGENTS.md | line 958 `plan-kernel-gate.py`; file is `plan_kernel_gate.py` | corrected (A3) |
| L13 | AGENTS.md | lines 1061–1066 name "Claude Code desktop/Mobile" surfaces | corrected (A4) |
| L14 | AGENTS.md | lines 793–794 "do not invent" ARCHITECTURE.md / INVARIANTS.md, which exist | corrected (A5) |
| L15 | INVARIANTS.md | lines 28–29 cite `AGENTS.md` `TESTS_ONCE_AND_PUBLISH_V1` (it is in CANONICAL_LAW.md §6.2.5) | edited in place |
| L16 | INVARIANTS.md / ARCHITECTURE.md | workflow counts 13 / 14; actual 17 | edited in place |
| L17 | rules 03, 98 | "package pin stays 2.6.0"; bound pin is 3.4.5 | edited + regenerated |
| L18 | AGENTS.md | `MEMORY_RELEASE_300_HOSTED_V1` (2585–2586) names 2.6.0 as bound; bound pin is 3.4.5 (audit F1, PR #1562) | corrected (A6); auditor test `tests/ops/scripts/test_arc_l_memory_pin_consumers_audit.py` |
