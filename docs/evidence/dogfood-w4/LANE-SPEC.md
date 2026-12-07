# Lane W4-DOG — revision-bound projection reuse and selective invalidation, measured

Campaign: `sce-realization-fidelity-w4`. Branch: `campaign/sce-realization-fidelity-w4-dog`.
This file carries the CTO brief's SPEC and NON-GOALS verbatim.

## SPEC
- docs/evidence/dogfood-w4/LANE-SPEC.md (write this brief's SPEC and NON-GOALS into it verbatim as your first commit)
- verify_canonical_binding.py gains one function that evaluates every component of a binding with the existing selection_currency logic and returns the complete partition: reused components with their basis (unchanged_source or selection) and affected components with the changed entry ids; it never stops at the first stale component. verify_content_at and every existing return shape are unchanged, and skills/l9-coding-agent/tests/test_selection_currency.py stays green.
- ops/scripts/projection_reuse_probe.py, read-only, emits JSON schema l9.projection-reuse-probe/v1 with grants_permission false. For every bundle selected by governance/{cto,architect,planner}-mode/MODE.yaml it records lock authority.revision, composition_digest and producer revision; times each verifier invocation with time.monotonic once per mode; counts repeated verifications of the same composition_digest across modes; and reports the reused/affected partition between each bundle's lock revision and the current authority main. Output is deterministic apart from the timing fields, which are isolated under one key; it writes nothing outside a temporary directory it removes.
- Tests: skills/l9-coding-agent/tests/test_selection_partition.py proves (1) unchanged source is reused, (2) a changed selected entry is affected and names the entry id, (3) a change outside the selectors is reused with basis selection, (4) with two components where the first is stale both are reported. tests/ops/scripts/test_projection_reuse_probe.py proves schema shape, determinism of non-timing fields across two runs on fixtures, repeated-verification counting, and that no file outside a temp dir is written.
- docs/evidence/dogfood-w4/BASELINE.md reports one live run of the probe in this governance checkout: per-mode wall time, repeated-verification count per composition_digest, the reused/affected partition from acbd296b to current authority main per bundle, facts separated from inferences; and states, as a proposal only, what automatic reuse would need (cache keyed on bundle digest and authority revision inside projection_mode.evaluate).
- Targeted tests pass: python -m pytest skills/l9-coding-agent/tests/test_selection_partition.py skills/l9-coding-agent/tests/test_selection_currency.py tests/ops/scripts/test_projection_reuse_probe.py; ruff clean on changed files. Full suite is CI's (report "full suite NOT RUN (gate)").

## NON-GOALS
- Do not modify ops/autonomy/projection_mode.py (claimed by campaign gov-cto-01 lane A), any MODE.yaml, governance/projection-bindings/**, or generated/governance/**.
- No cache, daemon, new context layer, or regeneration of bundles; no write to Quantum-L9/.github or the semantic compiler.
- No memory writes (decision D3).
