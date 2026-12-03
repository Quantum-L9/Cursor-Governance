# Lane STALE-GRANULARITY: a bundle is stale only when what it selects changed

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `STALE-GRANULARITY`, priority top (owner ruling relayed by
  the master, 2026-12-02 14:35Z; build released 14:46Z). Option (b) now; option (c) is the follow-up at the next
  bundle re-cut.
- Write: `Quantum-L9/Cursor-Governance` only, in ONE PR from fetched `origin/main` (`73f9f15c`).
- Read-only: `Quantum-L9/.github` (the authority checkout; never pushed, never branched).
- Decision record: `docs/decisions/ADR-0056-selection-level-projection-currency.md`.
- Builder codes first; the auditor adds failing tests on this PR after.

## OWNER RULING (verbatim)

- "adding one new projection profile shouldn't cause other active ones to go stale - those are pinned to their
  version"
- "if in fact it WOULD then the code has a defect because it SHOULDN'T"
- "why does adding an audit invariant that no other projections/profiles consume make those go stale? that's what
  needs to be fixed - otherwise there's too huge of a blast radius for making the smallest change"

## DEFECT

Every committed bundle lock (`generated/governance/*/bundle.lock.json`, schema `l9.projection-bundle/v1`) records,
per component, `source_digest`: the sha256 of the WHOLE authority source file (e.g. `semantics/invariants.yaml`).
Four verifiers judge currency by re-hashing that whole file at the authority pin:

| Copy | Location on `main` @ `73f9f15c` | Reason emitted |
|---|---|---|
| core | `skills/l9-coding-agent/scripts/verify_canonical_binding.py` `verify_component` (whole-file at `:935-945`) | `SOURCE_DIGEST_NOT_CURRENT` |
| admission currency | `tools/authority/verify_coding_projection.py` `material_change` (`:206`) | `MATERIAL_CHANGE` |
| architect | `skills/l9-global-architect/scripts/verify_architecture_intelligence.py` `verify_content_at` (`:338-342`) | `SOURCE_DIGEST_NOT_CURRENT` |
| pr-audit | `skills/l9-pr-audit/scripts/verify_canonical_authority.py` `verify_content_at` (`:338-342`, identical copy) | `SOURCE_DIGEST_NOT_CURRENT` |

So appending one invariant that no pinned profile selects stales every bundle that projects any part of
`invariants.yaml`. Measured (read-only replay over the 14 locks):

| `.github` main | whole-file (today) | selection-level (this lane) |
|---|---|---|
| `d58d0042ff1e4cc2960e3d603b613ad0813b4b47` | 13/14 current (architecture-intelligence@1 stale on `repository_registry`) | 13/14, the same one |
| `922214227cc7a3cc28d93fa5b6258d81543e079f` (#299, v3.46.0) | 0/14 current, all source-class, none on `profile` | 11/14 current |

The three still stale at `92221422` are genuine: their pinned selectors select the new records.

- `l9.projection/contracts-conformance@1`: `l9.contract/independent-audit@1` added under `$.contracts` (D12: `@1`
  cannot be produced at the live catalog; `@2` succeeds it, lane G28).
- `l9.projection/cursor-governance-operating-plane@2`: `L9-AUDIT-001` added under
  `$.invariants[?(@.scope=="global")]`; `l9.contract/independent-audit@1` added under `$.contracts[*]` and
  `$.contracts[*].*`.
- `l9.projection/architecture-intelligence@1`: the same two additions under `$.invariants`, `$.invariants[*].*`,
  `$.contracts`, `$.contracts[*].*`; capabilities `$.derivation` (it records other files' hashes);
  `repository_registry` (already stale before #299).

## FIX (option b)

1. ONE core function beside `verify_component` in `verify_canonical_binding.py`. It reads the profile at the LOCK's
   pinned revision, takes that profile's `sources.<class>.selectors`, evaluates them against the source at the lock
   revision and at the verifier's pin, and compares the canonical selection (sorted keys) per selector.
2. The evaluator is Quantum-L9/.github's own `select_payload` (`l9.selector/v1`,
   `.claude/skills/l9-projection-admission/scripts/check_admission_closure.py`, an independent re-implementation of
   the compiler's `select_records`), loaded read-only from the same hash-checked authority snapshot the verifier
   already pins. Unloadable evaluator: BLOCKED, never current.
3. Every STALE names the reason and the changed entry ids or the failing selector, e.g.
   `L9-AUDIT-001 added under $.invariants[?(@.scope=="global")]`.
4. The whole-file comparison stays as a diagnostic `file_changed: true|false` per component and never affects the
   verdict.
5. `material_change` and both `verify_content_at` copies delegate to the core function; the two identical
   `verify_content_at` copies collapse into one core function. Where selection and whole file agree, behaviour is
   unchanged (an unchanged file short-circuits; no evaluator is needed for it).
6. The profile-entry digest check is kept as is.
7. Fail closed: a selected id removed or renamed (`SELECTOR_UNRESOLVED`), an unparseable source
   (`SOURCE_UNPARSEABLE`), a source absent at the pin (`SOURCE_UNREGISTERED` / absent), an unknown selector form
   (`SELECTOR_OUTSIDE_GRAMMAR`), the profile absent at the lock revision (`PROFILE_NOT_RESOLVABLE`), the evaluator
   unloadable (`SELECTOR_EVALUATOR_UNAVAILABLE`, BLOCKED).

## FOLLOW-UP (option c, at the next re-cut)

Record per-selector selection digests in the lock (`components[].selections: [{selector, digest}]`, schema
`l9.projection-bundle/v2`), computed by the Cursor-Governance driver
(`tools/authority/produce_projection_bundle.py`), so a verifier compares at the pin without re-reading the lock
revision. Needs no `.github` change; the lock format is Cursor-Governance's.

## TESTS

The adversarial cases are tests over committed sample sources (no network): selected entry edited, id renamed,
unrelated invariant appended, new profile added, reorder/whitespace only, contracts-conformance@1 at the live
catalog, profile absent, unparseable source, unknown selector form, evaluator unloadable; plus an evaluator parity
fixture over the six selector forms used by the 14 pinned profiles (`$`, `$.k`, `$.a.b`, `$.k[*]`, `$.k[*].f`,
`$.k[?(@.f=="v")]`).

## OPEN (owner / .github)

- `cursor-governance-operating-plane@2` selects whole catalogs (`scope=="global"`, `$.contracts[*]`) by declaration,
  so any new global invariant or contract stales it under any option. Whether that is intended is a `.github`
  profile question.
- A source that embeds other files' hashes in a selected key (capabilities `$.derivation`) stays a cascade carrier.
