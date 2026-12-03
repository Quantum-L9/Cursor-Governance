# ADR-0056: A projection bundle is current when its selections are current

## Status

Proposed

Draft for the owner's read: lane STALE-GRANULARITY, campaign CG-GOV-FRICTION-2026-12-01-v1.

## Date

2026-12-02

## Context

A committed projection bundle (`generated/governance/*/bundle.lock.json`, `l9.projection-bundle/v1`) pins, per
component, the sha256 of the whole Quantum-L9/.github source file it was cut from. The verifiers judged currency by
re-hashing that whole file at the authority pin, so a change anywhere in a source file, including a new record no
pinned profile selects, made every bundle projecting any part of that file STALE. At `.github` #299 head
`922214227cc7`, which adds one invariant (`L9-AUDIT-001`) and one contract, all 14 committed bundles went STALE.

The owner ruled, verbatim: "adding one new projection profile shouldn't cause other active ones to go stale - those
are pinned to their version" and "if in fact it WOULD then the code has a defect because it SHOULDN'T".

## Options Considered

1. Judge currency on the selection. Apply the lock's pinned profile selectors to the source and compare that selection at the lock revision with the same selection at the pin. A new record that no pinned profile selects does not stale the other bundles. This is the decision.
2. Keep the whole-file sha256 as the verdict. Rejected. One added invariant and one contract at `.github` #299 (`922214227cc7`) marked all 14 committed bundles STALE, including profiles that do not select the new records.

## Decision

1. Currency of a bundle component is judged on its SELECTION: the result of the lock's pinned profile selectors
   (`sources.<class>.selectors`) applied to the source. A component is current when, for every selector, the
   canonical (sorted-key) selection at the verifier's pin equals the selection at the lock's revision.
2. Two revisions are involved and both are recorded on every result:
   - the LOCK revision (`lock.authority.revision`): where the profile, and so the selectors, are read, and where
     the baseline selection is taken;
   - the PIN revision: the authority snapshot the verifier already pins (`authority_main_checkout` / the
     `PinnedTree` of `--expect-revision`), where the current selection is taken and from which the evaluator is
     loaded.
3. The evaluator is Quantum-L9/.github's `select_payload` (`l9.selector/v1`,
   `.claude/skills/l9-projection-admission/scripts/check_admission_closure.py`), loaded read-only, hash-checked, from
   the PIN revision. Cursor-Governance authors no selector semantics. If it cannot be loaded the result is BLOCKED.
   A committed parity fixture pins its behaviour over the six forms the pinned profiles use.
4. A STALE names the reason and the changed entry ids or the failing selector.
5. The whole-file digest remains as a diagnostic `file_changed` per component; it never decides the verdict. An
   unchanged file short-circuits as current (the selection cannot differ).
6. The profile-entry digest check (`PROFILE_DIGEST_NOT_CURRENT`) is unchanged.
7. Fail closed: unresolved selector (removed or renamed id), unparseable source, absent source, selector outside the
   grammar, profile absent at the lock revision, evaluator unavailable.

## Consequences

- At `922214227cc7`: 11 of 14 bundles current; the 3 stale ones are genuine selection changes (contracts-conformance
  @1, cursor-governance-operating-plane@2, architecture-intelligence@1).
- One core implementation replaces four copies of the whole-file comparison.
- Profiles that select whole catalogs (`$.contracts`, `$.invariants[?(@.scope=="global")]`) still see every
  addition, by their own declaration.

## Follow-up

Option (c) at the next re-cut: per-selector selection digests in a `l9.projection-bundle/v2` lock, written by the
Cursor-Governance driver, so the baseline is read from the lock rather than recomputed at the lock revision.
