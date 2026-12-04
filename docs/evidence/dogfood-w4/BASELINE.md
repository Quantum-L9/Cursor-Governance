# W4-DOG baseline — projection verification reuse, one live run

Lane W4-DOG, campaign `sce-realization-fidelity-w4`. Spec: [LANE-SPEC.md](LANE-SPEC.md).
Probe: [`ops/scripts/projection_reuse_probe.py`](../../../ops/scripts/projection_reuse_probe.py)
(schema `l9.projection-reuse-probe/v1`, `grants_permission: false`). Partition:
`selection_partition` in
[`skills/l9-coding-agent/scripts/verify_canonical_binding.py`](../../../skills/l9-coding-agent/scripts/verify_canonical_binding.py).

This is evidence of one observation (L9-EVIDENCE-001). It grants nothing and admits nothing.

## Run

| Field | Value |
|---|---|
| Date | 2026-12-04 |
| Governance checkout | `campaign/sce-realization-fidelity-w4-dog`, base `main` @ `07d16018` |
| Authority checkout | managed `~/.l9/authority/.github`, non-shallow, HEAD = `origin/main` = `7ed3ac56` |
| Command | `.venv/bin/python ops/scripts/projection_reuse_probe.py` |
| Probe wall time | 53.7 s (`time`; includes the partition pass) |
| Exit / tree after | 0 / `git status` clean |

## Facts

### Per-mode verification time (`time.monotonic`)

Every verifier returned `ADMITTED_AND_CURRENT`. Modes ran in the order cto, architect, planner.

| Mode | Bundles verified | Sum of verifier time (s) | Mode wall time (s) |
|---|---:|---:|---:|
| cto | 8 | 17.89 | 20.03 |
| architect | 7 | 16.50 | 16.65 |
| planner | 7 | 16.54 | 16.97 |
| **all** | **22** | **50.94** | 53.65 |

Single verifier invocations took 1.84–2.88 s each.

### Repeated verification per `composition_digest`

22 verifications cover 10 distinct composition digests: 12 are repeats of a digest already
verified earlier in the same run. Those 12 repeats took 28.43 s of the 50.94 s.

| Projection | composition_digest (prefix) | Verified | Repeats | Modes |
|---|---|---:|---:|---|
| architecture@1 | `4075cd805a49` | 3 | 2 | cto, architect, planner |
| governance@1 | `3d34af4fce70` | 3 | 2 | cto, architect, planner |
| evidence-provenance@1 | `4e3a8cced489` | 3 | 2 | cto, architect, planner |
| capabilities-dependencies@1 | `15557ed645cd` | 3 | 2 | cto, architect, planner |
| strategic-value@1 | `d7134b03277e` | 3 | 2 | cto, architect, planner |
| contracts-conformance@2 | `70a1dbcaf67d` | 2 | 1 | cto, architect |
| signals@1 | `8de283a41813` | 2 | 1 | architect, planner |
| technical-coordination@1 | `231031f20776` | 1 | 0 | cto |
| identity-attribution@1 | `efc32353fa1a` | 1 | 0 | cto |
| strategic-planning-context@2 | `a8e33ade5a70` | 1 | 0 | planner |

### Reused/affected partition, lock revision → authority main `7ed3ac56`

All 10 selected bundles carry producer `l9-semantic-compiler` 0.10.0 @ `eeac5d28`.

| Projection | Lock revision | Components | Reused (basis) | Affected |
|---|---|---:|---|---:|
| architecture@1 | `acbd296b` | 8 | 8 (`unchanged_source`) | 0 |
| capabilities-dependencies@1 | `acbd296b` | 6 | 6 (`unchanged_source`) | 0 |
| contracts-conformance@2 | `acbd296b` | 5 | 5 (`unchanged_source`) | 0 |
| evidence-provenance@1 | `acbd296b` | 5 | 5 (`unchanged_source`) | 0 |
| governance@1 | `acbd296b` | 4 | 4 (`unchanged_source`) | 0 |
| signals@1 | `acbd296b` | 2 | 2 (`unchanged_source`) | 0 |
| strategic-planning-context@2 | `acbd296b` | 9 | 9 (`unchanged_source`) | 0 |
| strategic-value@1 | `acbd296b` | 4 | 4 (`unchanged_source`) | 0 |
| technical-coordination@1 | `acbd296b` | 5 | 5 (`unchanged_source`) | 0 |
| identity-attribution@1 | **`7ed3ac56`** | 5 | 5 (`unchanged_source`) | 0 |

`acbd296b..7ed3ac56` is 9 commits (v3.47.0 and v3.48.0 candidates). Among `semantics/**` they
touch `actor_registry.yaml`, `surface_registry.yaml`, `projection_profiles.yaml`,
`generic_compiler_manifest.yaml` and three schemas. No component source of the nine bundles
locked at `acbd296b` changed bytes, so every component is reused on `unchanged_source`. The
`selection` basis (bytes changed, selection unchanged) did not occur in this run; it is proven
on fixtures in
[`test_selection_partition.py`](../../../skills/l9-coding-agent/tests/test_selection_partition.py).

The brief says all 14 bundles are locked at `acbd296b`. Observed: identity-attribution@1 is
locked at `7ed3ac56`, so its partition compares main with itself. The other five bundles
under `generated/governance/` (`architecture_intelligence`, `auditor_execution`,
`coding_agent_execution`, `operating_plane_v2`, `pr_audit`) are not selected by these three
modes and were not probed.

## Inferences (not measured)

- About 56% of mode-verification time in a run that evaluates all three modes (28.4 / 50.9 s)
  re-checks a composition digest already checked against the same authority revision. A
  single session normally evaluates one mode, so the saving per session is smaller; the
  number applies to repeated or multi-mode evaluation.
- Per-invocation cost (about 2 s) is dominated by the subprocess and the disposable pinned
  checkout, not by the selection check; the partition pass over all ten bundles fit in the
  remaining ~3 s of the probe's wall time. Not separately timed.
- With today's authority movement, all 53 components would be reusable without regeneration;
  a regeneration triggered by "lock revision ≠ main" would redo work whose output cannot differ.

## Proposal only — what automatic reuse would need

Not implemented in this lane (NON-GOALS: no cache, no change to `projection_mode.py`).

1. A memo inside `projection_mode.evaluate` (or `run_verifier`) keyed on
   `(bundle composition_digest, lock sha256, binding file digest, authority main revision,
   verifier file digest)`. Any key change is a miss; the verdict is reused only on an exact hit.
2. Scope: process-local or per-session state under `<workspace>/.l9/`, never shared across
   sessions, so a stale entry cannot outlive the authority revision it names.
3. Only `ADMITTED_AND_CURRENT` verdicts are reusable; BLOCKED, STALE and REJECTED are
   re-evaluated every time (L9-UNKNOWN-001 forbids carrying an unresolved state forward).
4. When the key differs only in authority revision, `selection_partition` decides whether the
   bundle is reusable (`affected == []`) or which components a regeneration must touch.
5. Ownership: the change belongs to the lane that holds `ops/autonomy/projection_mode.py`
   (campaign gov-cto-01 lane A), and is a CTO decision.

## Verification of this lane

- `python -m pytest skills/l9-coding-agent/tests/test_selection_partition.py
  skills/l9-coding-agent/tests/test_selection_currency.py
  tests/ops/scripts/test_projection_reuse_probe.py` — 27 passed.
- `ruff check` / `ruff format --check` clean on changed Python files.
- Full suite NOT RUN (gate); CI owns it.
