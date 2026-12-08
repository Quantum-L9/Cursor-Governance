# CTO ASSIGN MEM-G5 to pool slot P3 (MEM-CG-A) — the hook envelope's namespace bound applies to candidate ingest

Defect, verified by the CTO at Cursor-Governance main e9e18bd. Re-verify it.
- `ops/memory/control_plane_client.py` `ingest_candidate` (around lines 1176-1200) calls `self._guard("ingest_candidate", memory_class=…, records=1, byte_size=…, provenance=…)` WITHOUT `namespace=`. Only after the guard does it read `candidate["source"]["namespace"]` (around line 1191).
- `ops/memory/hook_envelope.py` (around lines 100-108) refuses a call naming a namespace outside the surface's declared `namespaces`, but only when `namespace is not None`. So a surface bound to one namespace (for example governance friction → cursor-governance) can ingest a candidate into any namespace.
- The memory server still enforces grants. This is the client-side hook-lane bound (ADR-0033 B7) being bypassed for one operation.

Required change:
1. Read the candidate's `source.namespace` before the guard and pass it as `namespace=` to `_guard`. An absent or empty namespace stays `None`, which preserves today's behaviour for unnamed candidates. Change nothing else in the operation.
2. Tests in `tests/ops/memory/test_hook_envelope.py`:
   - a surface whose envelope declares namespaces {A} refuses `ingest_candidate` with `source.namespace = B` as `REJECTED:envelope` before any spawn or relay;
   - it admits `source.namespace = A` to the next stage;
   - a candidate with no namespace behaves exactly as on main.
   Use fakes only; no network.
3. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-G5.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G5.md`
- `ops/memory/control_plane_client.py`
- `tests/ops/memory/test_hook_envelope.py`

## NON-GOALS
- No change to `memory-hook-envelopes.json`, `hook_envelope.py`, hooks, transport, relay, grants or namespaces. Hook-lane writes stay enabled (MEM8). No C1 action. Never a secret value.
- Do not run the full test suite (the gate refuses it). Run the owning tests and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G5.md`
- ingest_candidate passes the candidate's source.namespace to the envelope guard, and a namespace outside the surface's declared set is refused as REJECTED:envelope before any spawn or relay, proven by a test.
- A candidate in a declared namespace still reaches the next stage, and a candidate with no namespace behaves as on main, both proven by tests.
- The PR diff touches only the three WRITE PATHS.

## PUBLISH
When done, publish without asking anyone: scoped commit, `python3 ops/autonomy/l4_local.py begin` and `authorize-release` as separate calls, then `PR_REMEDIATE=0 make pr`. Base: main (fetch fresh). Subscribe to the PR, repair CI at the root, resolve every thread, then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge.

## OPERATOR DECISIONS (binding)
Your launch brief's decision block still binds, plus MEM11–MEM15 since then. The overlapping claims on these paths are the stale memory-last-mile-v1-cg ones (MEM12).
