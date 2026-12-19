# ADR-0059: The memory pin merges itself once its cross-repo proof passes

## Status

Accepted

Implementation is blocked upstream in `Quantum-L9/l9-ci-core`. Until that
changes, this repository keeps `policy.auto_merge: false` (see Consequences).

## Date

2026-12-17

## Context

`.l9/bindings.yaml` binding `memory` pins `ops/config/memory-binding.json`, the
release identity of `Quantum-L9/l9-graphiti-memory` (class `contract`,
producer channel `v3`). The binding has these settings:

- **Version source:** `version_source: deployed-readiness` reads `package_version`
  from `https://memory.quantumaipartners.com/readyz`.
- **Refresh:** `ops/scripts/memory_pin_refresh.py` rewrites `pyproject.toml` and
  `uv.lock`.
- **Proof:** `.github/workflows/memory-cross-repo.yml` rebuilds the wheel at
  `source.ref`, refuses any other digest, and runs
  `tests/ops/memory/test_cross_repo_lifecycle.py` against it.
- **Policy:** `auto_pr: true`, `auto_merge: false`, `requires_proof: true`.

So the engine opens a pin pull request, and a person merges it.

## Decision

Founder order, 2026-12-17 3:50 PM EST, verbatim: "Auto pin Cursor-Governance to
l9-graphiti-memory".

The memory pin is fully automatic:
- The engine proposes the pin when the deployed release moves.
- The engine merges it only after `memory-cross-repo.yml` passes at that exact
  head, with `requires_proof: true` unchanged.
- No person merges a memory pin.

## Options Considered

1. **Set `auto_merge: true` on the binding now.** This is the literal order,
   but the engine's manifest parser rejects it for a contract binding
   (`model.py:450-455`). The binding would become invalid and the engine would
   stop proposing pins at all, which leaves the pin less automatic than today.
   Rejected.
2. **Record the decision here and change the engine in l9-ci-core.** Core
   admits `auto_merge` on a contract binding only with `requires_proof` and a
   passing proof at the live head, and lifts the repository hold for this
   binding. Cursor-Governance then flips the policy in the same change that
   turns the engine on. Chosen.
3. **Re-class the binding from `contract` to `library`.** Libraries
   auto-merge by default, but a library binding names no proof, so the merge
   would no longer wait for `memory-cross-repo.yml`. That breaks
   `requires_proof`, which the order keeps. Rejected.

## Consequences

**Upstream blocks.** The engine refuses this today, on three lines at
`Quantum-L9/l9-ci-core` `b4f6dc9`:

1. `tools/l9_bindings/model.py:450-455` raises a parse failure for
   `klass == "contract" and auto_merge` ("a contract binding is never
   auto-merged: its pin carries prose invariants a field rewrite cannot
   regenerate"). Setting `auto_merge: true` here would make the binding
   manifest invalid, so this repository does not set it.
2. `tools/l9_bindings/converge.py:1183` (`_policy_refusal`) refuses every
   `contract` binding, whatever its policy says.
3. `tools/l9_bindings/model.py:58` lists `quantum-l9/cursor-governance` in
   `HELD_REPOSITORIES`, where the Founder reserved merges (MC-A545).
   `converge.py:1178` stops every engine proposal here at green.

**What the Core change needs.** For this decision to hold, Core admits
`auto_merge` for a contract binding only when `requires_proof` is set and the
proof passes at the live head. It also lifts the `HELD_REPOSITORIES` hold for
that one binding, on this ruling.

**Companion edits.** A pin that merges itself must also be correct without hand
edits. The 3.4.10 bump (#2174) was not. At the engine's head `3ed56061`, every
derived `release_evidence` field was still at 3.4.8: `artifact`, `sdist`,
`sdist_sha256`, `memory_tag_object_sha`, `publish_run` and `build`. So was
`ops/config/memory-canonical-epoch.json`. #2182 fixed them by hand. That bump
predates the derivation: `l9-ci-core` #668 (merged 2026-12-17 02:27Z) now
derives every one of those `release_evidence` fields from the release, and
`.l9/bindings.yaml` declares them under `evidence`. What remains is the epoch
file, which is not a binding field. Until it follows the binding, the proof
refuses such a bump. That refusal is the correct outcome, not a reason to
weaken the proof.
