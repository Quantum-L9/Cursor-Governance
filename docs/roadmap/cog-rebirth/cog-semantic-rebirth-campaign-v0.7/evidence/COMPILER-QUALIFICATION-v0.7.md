# Compiler qualification, native run (2026-12-16)

**Disposition:**
- `product-lock`: exit 0.
- `product-build`: exit 2, refusing only on `workflow-spec: U04P` and `repository_structure_realized` (`missing_root: src/, tests/`).
- Deterministic on replay.

## Environment

| Item | Value |
|---|---|
| Engine | `Quantum-L9/l9-semantic-compiler-engine@2b50c3192256eceb3f5a3a8b67383f38a268e6c2`, package 0.22.1, the factory pin (`l9-repo-template` `scripts/birth-runner/semantic-compiler.pin.json`). Run from `git archive` of that commit on Python 3 with the engine's locked dependencies. |
| Cross-check engine | `l9-semantic-compiler-engine@bc26118` (main on 2026-12-16): lock, three IRs and manifest byte-identical to the pin for the v0.6 roots |
| Authority | non-shallow clone of `Quantum-L9/.github`, revision `88f6f96c2c1d7b61d7be3ede05df603f2174110b` (the engine's canonical pin, v3.55.0) |
| Factory activation | not run |

## Commands

```
l9-semantic-compiler product-lock --topology product-topology.yaml --repository-spec repository-spec.yaml \
  --workflow-spec workflow-spec.yaml --authority-root <authority> \
  --authority-revision 88f6f96c2c1d7b61d7be3ede05df603f2174110b --output semantics.lock.yaml
l9-semantic-compiler product-build --topology product-topology.yaml --repository-spec repository-spec.yaml \
  --workflow-spec workflow-spec.yaml --authority-lock semantics.lock.yaml --authority-root <authority> --output-dir <build>
```

## Results

| Roots | lock | build | Unresolved |
|---|---|---|---|
| v0.6 candidate-0.4 (`0cbba964…`, `54ac33ed…`, `9b013efd…`) | 0 | 2 | 8 material Unknowns + 2 gate checks (`native/v0.6-product-build.stdout.yaml`) |
| v0.7 candidate-0.5 (`188870d5…`, `5016e062…`, `34a24cb9…`), run 1 | 0 | 2 | `U04P` + 2 gate checks (`native/v0.7-product-build.stdout.yaml`) |
| v0.7, run 2, fresh directory | 0 | 2 | identical: `diff -r` of the build directories is empty and the lock is byte-identical |

v0.7 output sha256:

| File | sha256 |
|---|---|
| `semantics.lock.yaml` | `fa9f06a8b7677c6cff8d567f0106394d2667e1740c930c7f15c8c658c5b0a779` |
| `product-manifest.yaml` | `f87dff1e21c8e0a8268b4b70e9bf1890e86f90ddce35c3cc0379534cf9eafeb6` (`manifest_digest: sha256:442d6f4ad82ee87212478192e8bae05c9bd0e5fad63e9feb792334c8a58417f8`; stored as `native/v0.7-product-manifest.yaml`) |
| `product-topology.ir.yaml` | `3741035533a0ce1f36b0284a2bcee2c56df567ad2749cc027c1630f0449d5d23` |
| `repository-spec.ir.yaml` | `93ba82494bb5c93750a0d3e86fb4d073384d442a27c340d0437b4ca19349e5f6` |
| `workflow-spec.ir.yaml` | `9038df0be0bf9004da558cbb8f1742599457984db002fae213f894556cd3c9c1` |

`resolved_manifest_gate`: 23 of 25 true. False: `repository_structure_realized`, `unresolved_hard_semantic_gaps_empty`.

Stored stdout files have trailing whitespace stripped and scratch paths replaced by `<scratch>/`; nothing else changed.

## Downstream observations (diagnostic, engine `bc26118`, v0.6 roots with material Unknowns cleared in scratch)

`implementation-build --target-binding l9.binding/python-dependency-package@1` returned `unresolved`:
- `#composition_root`: consumer-owned lifecycle is admitted only from Semantic Foundation v3.58.0; the engine pins v3.55.0.
- `l9.cognitive-runtime.port/cognitive-demand`: optional port declares no adapter and no inbound action.

The candidate-authority path (`--pending-admission-gate`) against `.github@c4037484` (v3.58.0) and `@56e0bb25` refuses with `REVISION_MISMATCH` on `technology_capabilities.yaml`; an engine pin move is required.

No Dependency package emitter exists in the engine: code lowering is the Python Gate Node only.

## Not run

`birth-closure`, `node-build`, factory activation, conformance (no core profile exists), and `implementation-build` on the v0.7 roots (refused upstream while `U04P` is material).
