# HELD — do not merge: auditor-execution@2 rebind awaits the compiler repin and auditor qualification

Lane AUDITOR-REBIND-2 (scope addition to AUDITOR-WORKS-PROOF, master M-ASN-CG-140). This PR carries the
finished rebind as one patch, [`rebind-full.patch`](rebind-full.patch), instead of applying it. It
changes no live file, so the tree stays on `l9.projection/auditor-execution@1` until the patch is applied.

## What the patch does (17 files, applies cleanly on main with `git apply --check`)

- `governance/auditor-mode/MODE.yaml`, `commands/auditor.md`: bind `auditor-execution@2` (ADR-046, v3.55.0, already admitted).
- `governance/authority-bindings/auditor-execution.yaml`: `@2` profile ref and digest, with the `@2` decision record activated (`decided_at: 2026-12-11`).
- `generated/governance/auditor_execution/**`: the bundle regenerated through the producer (compiler `5226b027`, 0.20.0), not by hand.
- `tools/authority/produce_projection_bundle.py`, `.github/workflows/l9-projection-bundle-trusted-replay.yml`: registry and replay matrix move to `@2`.
- The two pin patches (`test_auditor_mode.py`, `test_g28_contracts_conformance_v2_rebind.py`) and `test_auditor_works_proof.py`, which now reads the profile ref from the committed binding.

Applied, the tree gives `auditor_mode.py on` ACTIVE with no blockers against the real authority checkout.

## The red check, and why this PR is HELD instead of applying the patch

Applying the patch makes exactly one required check fail:

`tests/ops/scripts/test_semantic_compiler_pin.py::test_consumer_pin_is_the_one_producer_revision_the_committed_bundles_record`
→ `PinError: bundle locks disagree on the compiler pin (5226b027546a 0.20.0: auditor_execution; eeac5d28f9f1 0.10.0: <the other 14 bundles>)`.

Cause: the repository allows one compiler for all 15 bundle locks (`ops/scripts/semantic_compiler_pin.py`
`consumer_pin()` raises on disagreement, and bootstrap `pin`/`install`/`check` and trusted replay call it,
issue #931). The `@2` bundle needs compiler `5226b027`; the other 14 record `eeac5d28`. The test is right,
and loosening it would break the installer, so it is not touched.

## To drop HELD

1. The repo-wide repin lands: all 15 bundles regenerated at one compiler through trusted replay.
2. Auditor qualification on the binding on main is reported (M-NOT-CG-184).
3. `git apply docs/campaigns/cg-consolidation-12-11/lanes/AUDITOR-REBIND-2/rebind-full.patch` on current main, `make pr`, then retitle.

Held tip, for reference: branch `agent/auditor-rebind/AUDITOR-REBIND-2` (local worktree `auditor-rebind__AUDITOR-REBIND-2`).
