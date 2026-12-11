# MEM-HEAL-NARROW — lane spec

The CTO brief below is verbatim as received from session_01X2K62JGXC5EbPGMKJzDqH8 on 2026-12-11T03:36:54Z (its `&lt;`/`&gt;` relay entities are decoded to `<`/`>`).

Brief-SHA256: 26f2c927e993302e00aa33380af9af30bf384d87d364f3d0c24e7d4888d4abab

```text
CTO ASSIGN MEM-HEAL-NARROW

Brief-Kind: builder

# Lane MEM-HEAL-NARROW — stop the SessionStart heal from running on a checkout whose lock pins another memory version (CG#1948 regression)

Campaign: mem-conv-12-10 (sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8). Bounded remediation of a defect you
classified in CG#1957 (evidence `docs/campaigns/mem-conv-12-10/evidence/MEM-LIFECYCLE-QUAL.md`, "F0 resumed — second
container"). The CTO holds a master grant for `ops/memory/**` and `tests/ops/memory/**` (CG#1956). Your write paths below are
a subset of it.

Defect: `_venv_governance_root` (`ops/memory/runtime_binding.py:516-533`, added by CG#1948) returns a root for any
governance checkout's `.venv`. That makes a pinned interpreter in a checkout whose `uv.lock` pins a different
`l9-graphite-memory` version healable (`:651`). The heal (`:749`, `ops/memory/environment_heal.py`) then resyncs that
venv to its own lock, reports `healed`, and the version still mismatches. Observed: `health=UNBOUND (... 3.4.5 does not match
expected 3.4.7 ...; environment heal ...: healed; after heal: 3.4.5 ...)` on SSOT main@b181066 with a workspace checkout
detached at e40d943c.

## SPEC

Spec file: docs/campaigns/mem-conv-12-10/lanes/MEM-HEAL-NARROW.md (this brief verbatim plus `Brief-SHA256: <hex>`).

Smallest correction (architecture frozen; no new features):
- A candidate is healable only when the checkout's own lock pins the manifest's expected version, so a heal can converge.
  Implement this inside the existing healability decision, either in `_venv_governance_root` or at its caller near `:651`,
  whichever is narrower. When the lock pins another version, or cannot be read, leave the candidate unhealable. The
  fail-closed UNBOUND verdict is unchanged, and its reason should name the lock/expected mismatch so the operator sees why.
- Keep everything CG#1948 intended: the SSOT root and an up-to-date workspace checkout still heal; probe ordering is unchanged.
- No change to `environment_heal.py` semantics beyond what the above needs.

Acceptance criteria:
- Regression witnesses in `tests/ops/memory/`:
  (a) a checkout whose lock pins a different version is NOT healed, and the UNBOUND reason names the mismatch;
  (b) a checkout whose lock pins the expected version IS still healed (CG#1948 behaviour kept);
  (c) the SSOT root path is unchanged.
- Each witness fails on main before the fix (show the red run) and passes after.
- Targeted tests and the nearest group pass; full suite NOT RUN (gate) is reported as such.
- All checks green at the live head; no file outside WRITE PATHS changes.

## WRITE PATHS

- `docs/campaigns/mem-conv-12-10/lanes/MEM-HEAL-NARROW.md`
- `ops/memory/runtime_binding.py`
- `tests/ops/memory/**` (new or existing test files for the witnesses)

## PUBLISH

Fresh worktree off origin/main (`agent_worktree_start.sh`). Scoped commits, then
`l4_local.py begin --contract-id MEM-HEAL-NARROW`, then `authorize-release`. Then, as a separate call,
`PR_REMEDIATE=0 make pr`. Subscribe and drive green. Report
`CTO-STATUS: ready-to-merge Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.
```

## Implementation record (builder, 2026-12-11)

Authority: coding-agent mode ACTIVE (`l9.projection/coding-agent-execution@1`, authority checkout `.github@8dfbd788`); write
paths are a subset of the CTO's master grant for `ops/memory/**` and `tests/ops/memory/**` (CG#1956).

### Change (`ops/memory/runtime_binding.py`)

- The healability decision moved from one line in `_probe_interpreter` (formerly `:651`) into `_heal_converges` (`:687`). It is
  called only when the probe already failed (`:655`), so a bound interpreter takes the same path as before.
- `_heal_converges` keeps CG#1948's precondition (a governance root and `MODE_PINNED`) and adds exactly one: the checkout's own
  `uv.lock` must pin the manifest's `expected_package_version` (`_lock_pinned_version`, `:669`, via stdlib `tomllib`, with names
  compared after PEP 503 normalization). When the lock pins another version, or cannot be read, the candidate is not healable.
  The returned note is appended to the UNBOUND reasons:
  `environment heal not attempted: <root>/uv.lock pins l9-graphite-memory 3.4.5, not expected 3.4.7; a locked sync there cannot converge`.
- Unchanged: `_venv_governance_root`, candidate order, the `venv_ready` install wait, `environment_heal.py`, the verdict (still
  `UNBOUND`, `environment_fault` true), and `environment_heal` on the binding (`None` when no heal ran, as before for any
  non-healable candidate).
- Why at the caller, not in `_venv_governance_root`: the root also drives the install-lock wait (CG#1948's fix for the
  SessionStart race). Withholding the root from a stale checkout would drop that wait as well. The healability decision is the
  narrower place.

### Fixture update (test defect under the new contract, not a weakened assertion)

`tests/ops/memory/test_runtime_binding.py` `_governance_checkout` now writes a minimal `uv.lock` pinning the expected version by
default (`lock_version=None` omits it). A real governance checkout always carries the lock its `.venv` is synced to. Without it,
five existing heal tests failed under the brief's "cannot be read → not healable" rule. No assertion in them changed.

### Witnesses

| Witness | Test | On main (`7d98f4d8`) | With fix |
|---|---|---|---|
| (a) lock pins another version → not healed, reason names the mismatch | `test_a_checkout_whose_lock_pins_another_version_is_not_healed[other-pin]` | **FAIL** (heal was called) | PASS |
| (a′) lock unreadable → not healed | `test_a_checkout_whose_lock_pins_another_version_is_not_healed[no-lock]` | **FAIL** (heal was called) | PASS |
| (b) lock pins expected → still healed, binds | `test_a_checkout_whose_lock_pins_the_expected_version_is_still_healed` | PASS | PASS |
| (c) SSOT root (discovered `_REPO_ROOT`) still heals | `test_the_governance_root_itself_still_heals_on_discovery` | PASS | PASS |

(b) and (c) are preservation witnesses. They assert behaviour main already has and that this change must keep, so by construction
they cannot fail on main. They fail against an over-narrowed fix (for example, refusing every pinned heal). This deviation from
"each witness fails on main" is recorded here rather than manufacturing a red run.

### Runs

- `tests/ops/memory/test_runtime_binding.py`: 79 passed. Red run of the witnesses against main's module: 2 failed (a, a′), 2 passed (b, c).
- `tests/ops/memory/` (nearest group): 2140 passed, 22 subtests passed.
- `tests/ops/scripts/test_bind_memory_interpreter.py` and `environment/agents/adapters/claude-code/tests/test_memory_front_door.py`:
  33 passed.
- `tests/ops/scripts/test_emit_claude_readiness.py`: 87 passed, 3 failed with `ModuleNotFoundError: No module named 'ops'`
  (`:281`, `:293`, `:303`). The same 3 fail identically in a worktree whose code equals main (`45f3e356`). Classification:
  environment defect of this local invocation. The swarm-child gate refuses setting `PYTHONPATH`, and the tests import `ops` in
  process. They are not caused by this change; CI's Test Suite runs them.
- Full suite **NOT RUN** (gate); CI owns it.
