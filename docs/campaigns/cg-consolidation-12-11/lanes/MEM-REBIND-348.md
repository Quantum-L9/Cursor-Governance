# Lane MEM-REBIND-348 — campaign cg-consolidation-12-11

Coordinator: CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ`. Repository: Quantum-L9/Cursor-Governance.
This is the builder's copy of the lane spec carried in the lane brief (the CTO workspace holds the original at `.l9/cto-mode/lanes/MEM-REBIND-348.md`).

## Spec

- `ops/config/memory-binding.json`, `pyproject.toml` and `uv.lock` all pin `l9-graphite-memory` 3.4.8.
  `uv.lock` comes from `uv lock`, never a hand edit. Its wheel and sdist hashes match PyPI and the Memory CTO's
  receipt prefixes (wheel `13906916…`, sdist `47fa81f9…`, publish run `48864958752`).
- The rule sources' "This repository's package pin is 3.4.7" text (`rules/03-graphiti-memory.mdc`,
  `rules/98-graphiti-memory-gate.mdc` and any other rule source carrying the pin) reads 3.4.8. The generated
  projections (`environment/generated/llm-rules/**`, `RULES-MANIFEST`) are regenerated with the repository's
  generator, never edited by hand.
- The repository's binding verification (`make memory-binding` or its validator) and the targeted
  `tests/ops/memory` tests that pin the version pass.
- If Core has already rewritten `memory-binding.json` on main, take its value and do not fight it.

## Resolved pin facts

| Field | Value |
|---|---|
| Tag `v3.4.8` (annotated object) | `3c4f30633c81c5ef97ffa0301db180c55d7d48ac` |
| Commit the tag peels to | `493cd2903fc1567eb93fe136523cde82ffd19245` |
| Wheel sha256 (PyPI) | `139069165c0f0065f9e4a9dac74e78c1e111d576110865838ba03d6b209c5c1d` |
| Sdist sha256 (PyPI) | `47fa81f9387d3ebe41f8ee55293fe91a20ebada4a7fbf7f5bd76be8259ff9c3d` |
| Publish run | `48864958752` |
