# MATH-QS evidence: SciPy MILP joint selection (MC-A56 W6)

> **Un-audited.** This is builder evidence for campaign cg-drain-12-16. No
> independent auditor has reviewed it, and it is not an acceptance verdict.

## What this is

A synthetic qualification of a binary MILP joint-selection method, built on
`scipy.optimize.milp`, for MC-A56 W6. The spec is in [LANE-SPEC.md](LANE-SPEC.md).

## Isolation

- **Offline and isolated.** The harness ran in a fresh scratch venv, outside
  every repository. [harness/reproduce.sh](harness/reproduce.sh) uses the
  network only to fetch wheels whose hashes are locked in
  [harness/requirements.lock](harness/requirements.lock). The install and every
  measurement after that run with `--offline --no-index`.
- **SciPy is imported only inside this harness.** It is not a dependency of
  Cursor-Governance or of CEG (Quantum-L9/Cognitive.Engine.Graphs), and this
  change edits no `pyproject.toml`, `uv.lock` or `Makefile`.
- **Not collected by this repository.** The Python here sits under `docs/`,
  which this repository already excludes: pytest `norecursedirs` lists `docs`,
  ruff `exclude` lists `docs/**` with `force-exclude = true`, and mypy excludes
  `^docs/`. No ignore rule was added or changed.
- The W6 replay pack is not committed. It is referenced by its tarball sha256
  `46b9e4ce4a59149f2b82ab563c9f97aa1618f5f45f5650d224cba2b7d5c46bc1`, and its
  `replay/portfolio.py` output on this run is in [run4/replay.log](run4/replay.log).

## Environment (A02)

| Item | Value |
|---|---|
| CEG constraint | Quantum-L9/Cognitive.Engine.Graphs @ `59db96ec`: Python `>=3.12,<3.13`, NumPy `2.5.5` |
| Run | CPython 3.12.13, NumPy 2.5.5, SciPy 1.18.1, x86_64, 4 CPUs, OpenBLAS 0.3.34 with 4 threads |
| NumPy wheel | sha256 `704d8192…b8507`, the same as CEG uv.lock's cp312 manylinux x86_64 entry |

Every wheel digest is in [run4/wheelhouse.sha256](run4/wheelhouse.sha256).

## Result of run4

All 403 tests passed. Gates A02 to A14, A19 and the baselines gate are PASS.
Details are in [run4/receipt.yaml](run4/receipt.yaml).

| File | sha256 |
|---|---|
| run4/receipt.yaml | `f685773a79e031f71cb6d7b0ad062bb39623b518056223b9ecc158c382d82f13` |
| run4/compare.json | `e7cc388c8ea6748eb75541e8eea2a0308dc4a776e5ba8eb606b7627e5c097b71` |
| run4/bench.json | `423e16068cf590c7ea047be64022fc63d4d7a8bae68e3b8c6363c8886231645e` |
| run4/junit.xml | `58e7115686ed442e89f54ad9bb26a399e5198e8a8e6160879e8b94570c715ac6` (committed; see note) |
| run4/replay.log | `9de6739e92cc922f331cbae963855ef9ab5471c4eef824ae260b5425dfed1035` |

Note on `junit.xml`: the run wrote it without a trailing newline, and this
repository's `end-of-file-fixer` hook added one. The receipt records the
digest of the file as the run wrote it, `01c5464bc207f9d602cd66bc5829421194dfc9f76c28767de1f953bc586bf2c3`.
Removing the final byte of the committed file reproduces that digest exactly:
`head -c -1 run4/junit.xml | sha256sum`.

[run4/SHA256SUMS](run4/SHA256SUMS) lists the output digests as committed, and
[harness.SHA256SUMS](harness.SHA256SUMS) lists a digest for every harness file.
The receipt's `harness_sha256` section records the same values.

## Findings

These are observations about SciPy 1.18.1 and HiGHS, pinned by tests in this harness.

1. `milp` returns **status 2**, the documented code for "infeasible", for
   `(HiGHS Status 2: Model error)`, for example with a 1e15 matrix coefficient.
   True infeasibility carries `HiGHS Status 8`. The harness maps status 2 to
   INFEASIBLE only when that marker is present, and to SOLVER_ERROR otherwise.
2. `node_limit` returns **status 4** ("HiGHS Status 16: Solution limit
   reached"), not the documented status 1. The harness maps it to a limit status.
3. `milp` exposes only `mip_rel_gap`, which is set to 0. HiGHS keeps its
   default absolute gap, so the stated tolerance against exhaustive
   enumeration is |ΔV| ≤ 1e-6·max(1,|V|).

Divergences recorded and not reconciled:
- The pack's W6 bench builds its top-k from the order with ineligible and
  unknown candidates removed. The replay uses the raw `order[:3]`. Both give
  5.83 at seed 20261221.
- The flip value 4.6412 is reported only by the replay.
- The CTO note says X=4 is the tie boundary. The computed threshold is 5.

## Reproduce

```
bash harness/reproduce.sh <out_dir>
```

Set `W6_REPLAY_DIR=<unpacked pack>` to re-run the replay as well. Measured and
modeled values are labelled separately in `compare.json` and `bench.json`.
