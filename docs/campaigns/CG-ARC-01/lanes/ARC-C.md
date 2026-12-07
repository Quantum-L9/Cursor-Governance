# Lane ARC-C — CG-ARC-01: Cursor-Governance side of the org-law conflict rulings

Campaign: CG-ARC-01 r3.2. Repository: Quantum-L9/Cursor-Governance.
Assigned 2026-12-06 (EST) by CTO ASSIGN ARC-C.
Branch: `agent/arc-l/arc-c-org-law-conflicts`, stacked on #1562
(`agent/arc-l/law-defects` @ `6e11977`) because both PRs append at the end of
`CANONICAL_LAW.md` and `AGENTS.md`. Merge order is bottom-up, #1562 first.

Org law is cited by id and coordinate at
`Quantum-L9/.github@aa10386465ed4945be11b1ce4c37678c8219fd39`. Upstream text is
not restated. The Foundation CTO ruled AGREE on each item below. CF-04 was
done in #1562 and is not repeated.

| Item | CG coordinate | Org law | Realization |
|---|---|---|---|
| CF-01 | `AGENTS.md:1915-1919` (AG-A62) | L9-AUDIT-001 (`semantics/invariants.yaml:359-376`) | AGENTS amendment O1 |
| CF-02 | `AGENTS.md:300-303` (AG-004-08) | L9-UNKNOWN-001 (`:84-92`) | AGENTS amendment O2 (retirement banner) |
| CF-03 | `AGENTS.md:2590-2595` (AG-A88) | L9-CAPABILITY-001 (`:173-179`) | AGENTS amendment O3 (capability contract) |
| CF-05 | `rules/01-authority-chain.mdc:12-18`, `CLAUDE.md:7-21`, `AGENTS.md:1-9`, `CANONICAL_LAW.md` §6.1 | ADR-001:6-8, ADR-035:58-64, L9-MONOTONIC-001, `policies/ORG_INVARIANTS.yaml` `authority_order:82-89` | rules/01 and CLAUDE.md in place; AGENTS O4; CANONICAL_LAW L1 |
| CF-06 | `rules/09-execute-as-instructed.mdc:21-24` | L9-AUTONOMY-001, L9-AUTONOMY-002, L9-MONOTONIC-001 | rule 09 in place |

C8 and C9 (recorded in #1562) were rechecked at `origin/main` 59302a8. No later
dated `CANONICAL_LAW.md` section supersedes §6.2.7 (:811) or the §5.1
ff-or-swap row (:596). The master ruled them as class 1 (CG-D66, 18:07 EST)
and the CTO ANSWER assigned the realization to this lane. Item 4 of the
appended `CANONICAL_LAW.md` section supersedes both rows to match implemented
practice.

## Acceptance criteria

1. `CANONICAL_LAW.md` and `AGENTS.md` each gain exactly one new appended,
   dated section. #1562's sections are not edited, and the Root-file
   append-only gate passes.
2. CF-01 is realized in AGENTS O1 and cites L9-AUDIT-001 at
   `.github@aa10386:semantics/invariants.yaml:359-376`. Where the change
   requires an audit, an absent or stale same-head audit sets `hold_merge`.
   Otherwise the change carries an explicit no-audit-required declaration.
3. CF-02 is realized as a retirement banner in AGENTS O2. It cites
   L9-UNKNOWN-001 (`:84-92`) and points at
   `rules/53-pr-overlap-guardrail.mdc:62` and rule 96 E6.
4. CF-03 is realized in AGENTS O3 as an OPERATING-REALIZATION that narrows
   L9-CAPABILITY-001 (`:173-179`) and cites it by id. The contract lists four
   distinct states: declared, authorized-to-bind, available and invocable.
   Authorized-to-bind holds iff the capability is declared and the task needs
   it. No new global primitive is added.
5. CF-05: `rules/01` and `CLAUDE.md` place `.github` global semantics and org
   policy above CG law, and nest CG law under `repository_governance_files`.
   They cite ADR-001:6-8, ADR-035:58-64, L9-MONOTONIC-001 and
   `authority_order:82-89`. `AGENTS.md:1-9` and `CANONICAL_LAW.md` §6.1 are
   corrected through the appended sections.
6. CF-06: rule 09 keeps no-skip and no-modify of a locked plan as a monotonic
   narrowing. It contains an L9-AUTONOMY-002 blocker request and no "ask if
   unclear", and it permits L9-AUTONOMY-001 reversible realization within the
   locked scope.
7. The generated llm-rules are regenerated, and `project_llm_rules.py --check`
   passes.
8. No status or admission field changes, and no test is skipped or weakened.
9. §6.2.7 and the §5.1 row are superseded only by an appended dated section
   citing the implementing rungs; the original text is byte-identical.
10. No consumer that draws the authority chain ranks CG law above org policy.
    Audit F1 at 37582a9f covered `governance/POLICY_MODEL.md`. Also reconciled:
    `governance/TRUST_MODEL.md`, `ARCHITECTURE.md` and
    `skills/l9-update-agent-docs/SKILL.md`. The auditor's test is
    `tests/ops/scripts/test_arc_c_authority_consumers_audit.py`.
