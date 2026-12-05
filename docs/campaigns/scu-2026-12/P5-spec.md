# P5 — CTO effective view carries bounded replanning; witness

Campaign `scu-2026-12-governance` (parent `scu-2026-12`). Lane P5, builder spec.

## Authority (read-only, cited)

| What | Where |
|---|---|
| `L9-AUTONOMY-002` | `Quantum-L9/.github` `semantics/invariants.yaml` lines 337–348, last changed at `f3bd1848a7a79b397ac0039ad11d9e153ffdc6e3`. That commit is an ancestor of the bundle revision `acbd296b0714d83000e4262c737e4aa34ace32d3`, and the file is unchanged from there to authority `origin/main` `7ed3ac561c24`. |
| Bound bundle | [`generated/governance/technical_coordination/`](../../../generated/governance/technical_coordination/bundle.lock.json): `l9.projection/technical-coordination@1`, component `#l9.source/invariants@1` (projection digest `sha256:e99d03a2…c977`), composition digest `sha256:231031f2…411c`. CTO mode already loads it as a required projection. |
| Coding-agent projection | `l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`, ADMITTED_AND_CURRENT. Applies L9-OWNER-001 and L9-DERIVED-001: the law has one owner, and no second copy is made. |

## Contract

`ops/autonomy/cto_mode.py` `CtoMode.evaluate` (`on` and `status`):

- **ACTIVE:** the report gains `projected_operating_protocol.bounded_replanning`. Every
  field is read from the loaded technical-coordination composed view and its lock:
  - `invariant` (`L9-AUTONOMY-002`), plus the projected `statement`, `scope` and `owner`
    verbatim;
  - `source` {repository, path `semantics/invariants.yaml`, revision = lock
    `authority.revision`};
  - `projection_ref`, `projection_digest`, `composition_digest`, `composed_view`;
  - `grants_permission: false`.
- **The projection loads without the invariant:** the mode is `BLOCKED` with blocker
  `BOUNDED_REPLANNING_INVARIANT_ABSENT` (ref `l9.projection/technical-coordination@1`),
  and `load` is empty. It is never ACTIVE with the entry silently omitted.
- **The projection is optional and did not load:** the entry is
  `{invariant, status: UNAVAILABLE, reason}`, and the contract's optionality holds.
- **OFF, BLOCKED, STALE, REJECTED:** no projected entry.
- `operating_protocol` stays exactly the contract's.
- `launch-spec` and `child-prompt` output is unchanged.
- No law text is written in `cto_mode.py` or `MODE.yaml`; only the id, projection ref,
  source class and source path are named.

## Lane decision (open CTO-QUESTION)

The brief asks for an `operating_protocol` entry. Two contracts outside this lane's write
paths pin that:

- `tests/ops/autonomy/test_cto_mode.py:362` asserts `report["operating_protocol"] ==
  load_contract()["operating_protocol"]`.
- `tests/ops/autonomy/test_lcto_pec_mode.py::test_lcto_output_is_byte_identical_to_origin_main`
  pins `governance/cto-mode/MODE.yaml` byte-identical.

The entry is therefore emitted beside `operating_protocol`, as
`projected_operating_protocol`, and the reference is declared in `cto_mode.py`. Moving it
inside `operating_protocol` waits on the CTO's answer. `MODE.yaml` is not edited.

## Witness

[`P5-witness.md`](P5-witness.md) records each item with a REST record id, its timestamp
and a `gh api` command:
- the blocker: G1 #1523 AUDIT FAIL at `e3183167`;
- the unaffected lanes that continued: A1 #1524, V0 #1526 and P4a #1527;
- P4-census #1525, which has no record inside the window.

No public record of a host-refused merge of #1524 was found, and the witness says so
(UNKNOWN).

## Acceptance

- [`tests/ops/autonomy/test_cto_mode_bounded_replanning.py`](../../../tests/ops/autonomy/test_cto_mode_bounded_replanning.py)
  has 8 tests. 4 fail on `origin/main` `b8aff95`: the ACTIVE entry, the named blocker, the
  reader and the UNAVAILABLE case. The other 4 are guards that pass on both and hold
  unchanged behaviour. All 8 pass on the branch.
- The cto-mode, lcto-pec, launch-spec acceptance, projection-mode reuse, architect,
  planner, coding-agent and host-binding suites stay green (365 passed).
- `cto_mode.py on` against authority `7ed3ac5` reports ACTIVE with the entry.

## Non-goals

No new invariant, no telemetry platform, no change to `projection_mode.py`, `MODE.yaml`
or any bundle.
