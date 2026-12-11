<!-- Lane spec MEM-REBIND-347 (campaign mem-conv-12-10). The brief below is copied verbatim. -->
Brief-SHA256: 542e230c4e98f56c1eda15cd0ec120f89fa65ad872da0e68d36fe39226111eb8
Gate: CTO GATE MCV-G1 (readyz package_version 3.4.7, l9-deploy run 48622463207, publish run 48491482546).

---

Brief-Kind: builder

# Lane MEM-REBIND-347 — rebind Cursor-Governance to l9-graphite-memory 3.4.7

Campaign: mem-conv-12-10 (Convergence Day 2026-12-10, sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8).
Repository: Quantum-L9/Cursor-Governance (write). Quantum-L9/l9-graphiti-memory (read, for release evidence).

Operator mandate (binding): ARCHITECTURE FROZEN. NO NEW FEATURES. This lane is a version rebind only:
configuration before construction. It removes acceptance blocker "CG still pins 3.4.5 while C1 runs 3.4.7"
(Convergence Day MEMORY sequence step 3), and also MEM-HOOK-QUAL gap G4 (`REUSE_ATTRIBUTION_FIELDS`
absent at 3.4.5).

Start gate: do NOT start until the CTO sends `GATE` confirming `https://memory.quantumaipartners.com/readyz`
reports `package_version` 3.4.7 (the precedent moves the pin only once the hosted service and the PyPI
wheel are that release).

## SPEC

Lane spec file the PR carries: `docs/campaigns/mem-conv-12-10/lanes/MEM-REBIND-347.md` (copy this brief
into it verbatim, with a `Brief-SHA256: <sha256 of this brief>` line).

Follow the precedent commit 07e4212903becc5d40d003ad20b01004616df125 ("Pin the memory consumer to published
l9-graphite-memory 3.4.5") file for file, changing values only:

- `ops/config/memory-binding.json`: `expected_package_version` 3.4.7; `description`; `source.ref`
  f7e3df4fdf0b1b02b550d07cfec3fa0eac9b0347; `source.ref_note` (tag object
  158415b42f8737a9691b76e677228dc0ebe786fa, publish run 48491482546); `release_evidence` (memory_sha,
  memory_tag v3.4.7, memory_tag_object_sha, wheel/sdist sha256 from
  l9-graphiti-memory `docs/receipts/l9-memory-release-3.4.7.md`, publish_run, build, proved_at).
- `ops/config/memory-canonical-epoch.json`, `ops/config/memory-receipt-contract.json`: the same fields
  the precedent changed.
- `pyproject.toml`, `uv.lock`: pin `l9-graphite-memory==3.4.7` (regenerate the lock with the repo's
  pinned uv; change nothing else in the lock).
- `ops/memory/README.md`: version references only.
- `tests/ops/memory/test_runtime_binding.py`, `tests/ops/memory/test_agent_assertion.py`: version
  literals only.
- `CANONICAL_LAW.md`: append (never rewrite) a dated section recording the 3.4.7 pin, in the form of the
  §8.18 section the precedent appended.
- Generated rule projections that state "package pin is 3.4.5" (rules/03-graphiti-memory.mdc,
  rules/98-graphiti-memory-gate.mdc and their generated outputs) — update through the generator, never by
  hand-editing `environment/generated/**`.

Acceptance criteria:
- `make memory-binding` passes in the lane worktree; its output names 3.4.7.
- The `memory-cross-repo` check rebuilds the wheel at f7e3df4 and its digest equals the receipt's wheel
  sha256 (CI green on the PR's live head).
- `grep -rn "3\.4\.5"` over the changed files finds no remaining live pin reference (historical dated
  CANONICAL_LAW sections excepted).
- The targeted tests `tests/ops/memory/test_runtime_binding.py tests/ops/memory/test_agent_assertion.py
  tests/ops/memory/test_cross_repo_lifecycle.py` pass; full suite reported as NOT RUN (gate) with CI result.
- No file outside WRITE PATHS changes; no new schema, adapter, field or behavior.

## WRITE PATHS

- `ops/config/memory-binding.json`
- `ops/config/memory-canonical-epoch.json`
- `ops/config/memory-receipt-contract.json`
- `pyproject.toml`
- `uv.lock`
- `ops/memory/README.md`
- `tests/ops/memory/test_runtime_binding.py`
- `tests/ops/memory/test_agent_assertion.py`
- `CANONICAL_LAW.md` (append only)
- `rules/03-graphiti-memory.mdc`, `rules/98-graphiti-memory-gate.mdc` and their generated projections
- `docs/campaigns/mem-conv-12-10/lanes/MEM-REBIND-347.md`

## PUBLISH

Scoped commits, then `l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr` (two separate tool
calls). Subscribe to the PR, drive it green, and report `CTO-STATUS: ready-to-merge
Quantum-L9/Cursor-Governance#<n> <head>`. The CTO's auditor audits it; never merge.
