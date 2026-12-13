# Lane PINNED-SIBLING-LOADER — campaign cg-consolidation-12-11

Coordinator: CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ` (master M-DIR-CG-320; blocks Foundation plan
M-DIR-FND-315). URGENT, exempt from the wind-down. Builder's copy of the lane spec.

## Spec

Defect: `coding_agent_mode.py on` against `.github` returns `BLOCKED ADMISSION_RESOLVER_UNAVAILABLE`
(ref `l9.projection/coding-agent-execution@1`). This has been the case since `.github` #373 (main
`0450b532` / `7245104`). It is the same defect the MEM-REBIND lane hit.

Cause, verified at CG main `477fede`:

- In `skills/l9-coding-agent/scripts/verify_canonical_binding.py`, `_admission_resolver` (about lines
  2043-2086) and the selector evaluator (`SELECTOR_EVALUATOR_PATH`, about line 896) load
  `.claude/skills/l9-projection-admission/scripts/check_admission_closure.py` from the pinned commit
  through `PinnedTree` + `_PinnedSourceLoader` (about line 912) as ONE file.
- That file now imports sibling modules (`check_admission_closure.py:77-91`): `admission_runtime`,
  `admission_errors`, `legacy.selector_mirror`, `legacy.status_grammar`.
- The load therefore fails with `ModuleNotFoundError: 'admission_runtime'`.

Fix, per the Foundation CTO's ruling, at that one owner:

1. `_PinnedSourceLoader` resolves the skill's sibling modules, including subpackages such as
   `legacy.*`, from the SAME pinned commit, through an import hook (a meta-path finder) over `PinnedTree`
   rooted at that skill's `scripts/` directory. Every byte stays hash-verified by `PinnedTree`. The
   finder is scoped to that module load and does not leak into `sys.meta_path`/`sys.modules` beyond it.
   Use unique module names per revision, as the existing `l9_admission_resolver_{revision}` does.
2. Keep the hash pin. No flattening on the `.github` side. No working-copy fallback, ever.
3. Both call sites (the admission resolver and the selector evaluator) use the same loader.

Tests:

- a pinned multi-module skill (main file + sibling + `legacy/` subpackage) loads and exposes the API;
- a sibling missing from the pinned tree fails closed with a typed reason:
  `ADMISSION_RESOLVER_UNAVAILABLE` carrying the missing module;
- a sibling present only in the working copy, not in the pinned commit, is never used;
- the existing selector-evaluator and admission-resolver tests still pass.

Acceptance: a real run of `coding_agent_mode.py on` against `/home/user/.github` at its current main
returns ACTIVE, not BLOCKED. Report its output line.

If the builder's own coding-agent mode is BLOCKED by this same defect and the binding gate refuses its
writes, stop at once and send `CTO-BLOCKER PINNED-SIBLING-LOADER` with the exact gate text. Do not
bypass it.

## Operator authorization (this lane only)

The builder's own mode was BLOCKED by this defect and the gate refused its writes (the deadlock). The
operator, typed in the builder's session, authorized `L9_CODING_BINDING_AUTHORIZED` for this lane's
commits only: "operator: PINNED-SIBLING-LOADER deadlock, loader fix for M-DIR-CG-320". The variable
prefixes only the commands that write this lane's files; it is never exported.
