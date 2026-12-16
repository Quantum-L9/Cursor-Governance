<!-- L9_META
schema: 1
parent: l9-memory-consumer-rebind
layer: reference
role: binding-owners
status: active
-->

# Binding owners

Load this only while changing the pin.

`ops/scripts/memory_pin_refresh.py` (the `memory` binding's `refresh` in
`.l9/bindings.yaml`) converges every file row below for one release, from the
producer's release evidence, atomically or not at all. Run it instead of editing these
files by hand: `python3 ops/scripts/memory_pin_refresh.py --package l9-graphite-memory
--version <X.Y.Z> --lock uv.lock`. A second run for the same release writes nothing.

| Owner | Change |
|---|---|
| `ops/config/memory-binding.json` | Expected version, source ref, tag, tag object, wheel filename, wheel sha256, release evidence. Do not set `installed_record_digest`. Do not change contract or schema semantics that the release did not change. |
| `ops/config/memory-canonical-epoch.json` | Same release identity the binding now claims. Epoch tests compare the two. |
| `ops/config/memory-receipt-contract.json` | `source.ref`, `source.memory_sha` and the release named in `source.note`: the release its receipts are read from. Receipt field semantics change only when the release changed them. |
| `pyproject.toml` | Version pin. Remove a path override only when the registry wheel is the admitted bytes. |
| `uv.lock` | Regeneration of that one distribution. Any other package change is a separate decision in the skill entrypoint. |
| `ops/vendor/wheels/` | Delete the previous wheel when the override is removed. Do not leave two active versions. |
| `CANONICAL_LAW.md` | Append the new pin. Do not rewrite the previous pin section. |
| `AGENTS.md` | Append the pin-fact correction (`MEMORY_PIN_<n>_STRUCTURAL_CORRECTIONS_V1`). `tests/ops/scripts/test_arc_l_memory_pin_consumers_audit.py` requires it. |
| `rules/03-graphiti-memory.mdc`, `rules/98-graphiti-memory-gate.mdc` | The "This repository's package pin is X" line. Then regenerate the projections (`environment/generated/llm-rules/**`, `RULES-MANIFEST`) with `python3 ops/scripts/sync_generated_artifacts.py --force`; the refresh never writes generated files. |
| `ops/memory/README.md` | The four pin statements: live `source.ref` and tag, binding version, `[postgres]` pin, current exact package binding. |
| `ops/scripts/ensure_uv_environment.sh` | The sync-and-seal owner. Run it. Do not add a second installer. |
| `ops/memory/seal_artifact_provenance.py` | Writes the PEP 610 archive hash the binder trusts. |

A `pyproject.toml` overwrite needs `ALLOW-ROOT-DELETION: pyproject.toml` in that commit message, naming the vendor-override removal.

The sealed interpreter must report `exact` and `artifact_sha256` equal to the admitted wheel. `compatible` means the version matched and the artifact was not proved. Heal installs the locked source. It must not restore the previous pin or an adjacent checkout.
