# Lane GEN-CLASS — the blueprint-template manifest is classified as generated

Campaign: pec-hardening-2026-12. Brief-Kind: builder. Base: `origin/main` @
`e261947d740c3bb22a705e60a0436f7e3b051c73`. L9-ORG-007 class: GATE CONFIGURATION
(operator authorization at the exact head; never merged by the builder).

## Evidence (CTO ASSIGN GEN-CLASS, 2026-12-07)

- `core/program-execution-blueprint-template/MANIFEST.yaml` is written by
  `core/scripts/generate_manifest.py`.
- `.gitattributes` gives it no `merge=l9-generated`, although it gives one to
  `core/MANIFEST.yaml` and to the controller-template manifest.
- The overlap gate therefore treats it as hand-written, which blocks
  P-FMTEQ-WIRE (L2): its only conflict with #1503 is this regenerated file.

## Write paths

`.gitattributes` (the one missing line), `ops/scripts/sync_generated_artifacts.py`
(the `GENERATED_PATH_PREFIXES` entry only, or proof it is present), one new test,
and this spec. Nothing else.

## 1. Determinism, proved first

On clean `origin/main` @ `e261947d`, `generate_manifest.py` was run twice on
`environment/program-execution/core/program-execution-blueprint-template`:

| | sha256 |
|---|---|
| main's committed copy | `1d106d84141db617a39645af03f55ac37d176c05d38707f599d5cf680cdefe53` |
| run 1 | `1d106d84141db617a39645af03f55ac37d176c05d38707f599d5cf680cdefe53` |
| run 2 | `1d106d84141db617a39645af03f55ac37d176c05d38707f599d5cf680cdefe53` |

Run 1 and run 2 are byte-identical, and both equal the committed copy, so the
file is reproducible and may be classed generated.

## 2. Classification

- **`.gitattributes`:** added
  `environment/program-execution/core/program-execution-blueprint-template/MANIFEST.yaml merge=l9-generated`
  beside the core and controller-template lines. This is the classification the
  overlap gate reads: `pr_overlap_check.declared_generated_paths` reads
  `merge=l9-generated` from the base tree (lane GV2-03), so the exemption takes
  effect once this lands on `main`.
- **`GENERATED_PATH_PREFIXES`: not added, deliberately.** No Program Execution
  manifest is in that list, by design: Program Execution owns their regeneration
  (#696), and `tests/ops/scripts/test_generated_self_check_scope.py` asserts that no
  `program-execution` prefix is in it. The three manifests PR-G classified are
  likewise classed by `.gitattributes` alone (`tests/ops/scripts/test_pr_g_pe_manifests_generated.py`).
  Adding an entry would break that pinned invariant and change `git_guardrails`,
  which keeps a copy of the list, so it is outside this lane. The brief's "both
  places" requirement is raised with the CTO rather than met.

## 3. Test

`tests/ops/scripts/test_gen_class_pe_template_manifests.py` enumerates every
`MANIFEST.yaml` the core generator writes (the core and each template root, read
from the tree, so a template added later is held to the same rule) and asserts:

- each carries `merge: l9-generated` (`git check-attr`);
- the overlap gate's own `declared_generated_paths` exempts each, read from a
  committed base tree as the gate reads it;
- none is in `GENERATED_PATH_PREFIXES` (the design above).

On `main` without the fix: 2 failed, 4 passed; both failures name the
blueprint-template manifest. With the fix: all pass, as do PR-G's pins, the
self-check scope test, the overlap and merge-driver tests, and every test that
reads `.gitattributes` (109 passed).

## Out of scope, recorded

- `campaigns/pe-v3-hardening/blueprint/MANIFEST.yaml` is also reproducible by the
  generator, but it is a compiled campaign artifact (#198), frozen since, and PR-G
  pins it to a text merge. It is not classed here.
- The `.gitattributes` comment's regeneration order lists the controller-template,
  core and adapter generators but not the blueprint template, which must be
  regenerated before `core` after a keep-ours merge. A stale manifest fails the
  integrity validators in CI, so it cannot land silently; amending the comment is
  outside "the one missing line" and is reported to the CTO.
