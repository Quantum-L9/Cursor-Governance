# Lane A2 — law amendment: authorized independent verification contributions

Campaign: conformance-auditor-2026-12-08. Repository: Quantum-L9/Cursor-Governance.
Brief kind: docs. Operator decision D4 approved this amendment for authoring and
publication through `make pr`; merge only on master directive.

## Objective

Append one dated section to the tail of `CANONICAL_LAW.md` and one matching
dated section to the tail of `AGENTS.md`. Together they treat an independently
authored executable correctness criterion, published by a verified and
authorized auditor, as a verification contribution rather than scope
expansion. They supersede placeholder-first and the pull-request
file-footprint restriction only for such contributions.

Marker on both: `<!-- AUTHORIZED_INDEPENDENT_VERIFICATION_CONTRIBUTIONS_V1 -->`.

## Sources read

| Source | Coordinate |
|---|---|
| L9-AUDIT-001 | `Quantum-L9/.github@aa10386` `semantics/invariants.yaml:359-376` |
| `l9.contract/independent-audit@1` | `Quantum-L9/.github@aa10386` `semantics/contracts.yaml:1454-1521` |
| §6.2.10 (2026-10-04) scope-invariant publication | `CANONICAL_LAW.md:1236` |
| §6.2.20 one PR per lane | `CANONICAL_LAW.md:2307` |
| Later sections naming them | `LAW_STRUCTURAL_CORRECTIONS_V1` C1 and C3 (citation corrections only) |
| Placeholder-first (Q14) | `AGENTS.md:2750` |
| Advisory draft (not law) | `docs/campaigns/12-07-26/conformance-auditor/auditor-publication-bug-fix.md` at `3ac557e`, §§3, 4, 6, 7, 8 |

Current state checked against origin/main `ef1eff3`: #1431 and #1521 are
closed; #1484 and #1266 are open.

## Decisions (lane-local)

1. **No section number.** Open PR #1599 claims §6.2.21, and C3 records that
   reserved numbers cause drift. The section is cited by its marker.
2. **AGENTS.md applies, it does not restate.** The AGENTS.md section points at
   the law section's items and states only the operating consequences, so the
   two cannot drift.
3. **Supersession is exact.** The law section names §6.2.10 (2026-10-04)
   items 2 and 3 and §6.2.20 item 1, using the C1 citation form, and limits
   the supersession to contributions that meet its identity and scope items.
4. **Effect is conditional.** Both sections say that the exemption takes
   effect only where the publication gate realizes the identity and scope
   checks (lane A3). Until then placeholder-first remains the operating path.
5. **Foundation untouched.** The draft's §2 holds: the needed distinction is
   already admitted in `.github`. Nothing is proposed there.

## Acceptance

- `git diff origin/main -- CANONICAL_LAW.md AGENTS.md` shows additions only,
  only at each file's tail, one section per file.
- The text covers: the identity requirement (identity, assignment,
  authorization and evidence agree; no self-declared role, session id,
  trailer or digest alone); the test-path-is-not-test-semantics table; the
  intentional-red distinction (criterion VALID, implementation REJECTED; no
  blanket skip, no green CI, no merge-gate waiver); criterion preservation;
  and lane A3 as the precondition of effect.
- The root-file-protection and docs validators that `make pr` runs pass.

## Non-goals

No code, no gate change, no hand regeneration of `RULES-MANIFEST` or generated
llm-rules beyond `make pr`'s own deterministic preparation.

## Sequencing

#1599 also appends to the tail of `CANONICAL_LAW.md`. Fetch origin/main before
publishing; the `make pr` overlap gate decides. On a textual conflict with
#1599 the lane reports CTO-BLOCKER with the gate output and does not touch
#1599.
