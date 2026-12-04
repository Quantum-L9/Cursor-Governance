# W4-DOG-REUSE — live before/after measurement

Acceptance item 6. Design: [REUSE-PROPOSAL.md](REUSE-PROPOSAL.md). One live run, one machine,
one process. Evidence only (L9-EVIDENCE-001); it grants nothing.

## Run

| Field | Value |
|---|---|
| Date | 2026-12-04 |
| Code | branch `campaign/sce-realization-fidelity-w4-dog-reuse` @ `cfa48724` (`VerdictMemo` in `projection_mode.py`) |
| Probe | `ops/scripts/projection_reuse_probe.py` from PR #1511 @ `bf970a53`, unmodified, driven through its `probe()` API |
| Authority | managed `~/.l9/authority/.github`, `origin/main` = `7ed3ac56` |
| Verifier | the real `projection_mode.run_verifier` (subprocess per binding) |
| Shape | each phase evaluates cto, architect, planner, then all three again (2 rounds) in one process; before = no memo, after = one `VerdictMemo` for the whole phase |
| Wall time of the run | 2 min 12.6 s (`time`) |

## Facts

| Phase | Round | cto (s) | architect (s) | planner (s) | Round total (s) |
|---|---|---:|---:|---:|---:|
| before | 1 | 16.32 | 13.48 | 14.13 | 43.92 |
| before | 2 | 14.56 | 13.18 | 14.22 | 41.97 |
| after | 1 | 16.41 | 14.38 | 15.56 | 46.35 |
| after | 2 | 0.12 | 0.10 | 0.08 | 0.30 |
| **before total** | | | | | **85.90** |
| **after total** | | | | | **46.66** |

- Verifications per round: cto 8, architect 7, planner 7 (22), identical in both phases.
- After-phase memo tally: `cold` 22, `reused` 22, no `refused_tampered`, no `unkeyed`,
  no `cold_not_stored`.
- Every verdict in both phases was `ADMITTED_AND_CURRENT`; the 44 selection records (status
  and reason per projection, per mode, per round) are byte-identical before and after
  (`decisions_identical: true`).
- Round 1 reused nothing across modes: the key includes the mode, as D8/D9 require.

## Inferences (not measured separately)

- Round 1 with reuse is 2.43 s slower (46.35 vs 43.92 s, about 5.5%). The likely cost is
  hashing every bundle file twice per call (before and after verification); run-to-run noise
  in round 1 of the "before" phase is of similar size (43.92 vs 41.97 s), so the overhead is
  not established beyond that noise.
- A repeated evaluation of the same mode in one process drops from about 14 s to about 0.1 s.
- A real `projection_mode` CLI call evaluates one mode once, so it sees neither the gain nor
  the overhead: `main()` passes no memo.
- Dropping `mode` from the key would have made round 1 reuse 12 of 22 verifications
  (BASELINE.md); that is not done, by directive.

## Reproduce

`git show bf970a53:ops/scripts/projection_reuse_probe.py > <dir>/ops/scripts/projection_reuse_probe.py`, then
`.venv/bin/python drive.py <governance checkout> <dir>/ops/scripts/projection_reuse_probe.py` with:

```python
"""W4-DOG-REUSE item 6: live before/after with projection_reuse_probe.probe().

The probe is #1511's file, unmodified. Its verify hook is fed run_verifier (before) or one
VerdictMemo for the whole run wrapping run_verifier per mode (after). Each phase evaluates the
three modes twice in one process (round 1 then round 2). Partition is not measured here.
"""
import importlib.util, json, sys, time
from pathlib import Path

REPO = Path(sys.argv[1]); PROBE = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
import projection_mode as pm

spec = importlib.util.spec_from_file_location("probe", PROBE)
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)
root = pm.resolve_authority(None, REPO)
main = probe.authority_main(root)
skip = lambda *_a: {"status": "NOT_MEASURED"}

def phase(memo):
    out = {"rounds": [], "decisions": []}
    t0 = time.monotonic()
    for rnd in (1, 2):
        modes = {}
        for m in probe.MODES:
            verify = memo.wrap(m, pm.run_verifier) if memo else pm.run_verifier
            r = probe.probe(REPO, root, verify=verify, partition=skip, main_revision=main, modes=(m,))
            modes[m] = {"wall_seconds": r["timing"]["modes"][m]["wall_seconds"],
                        "verifications": r["modes"][m]["verifications"]}
            out["decisions"].append(r["modes"][m]["selection"])
        out["rounds"].append(modes)
    out["total_seconds"] = time.monotonic() - t0
    if memo: out["tally"] = memo.tally()
    return out

before = phase(None)
after = phase(pm.VerdictMemo())
print(json.dumps({"authority_main": main, "before": before, "after": after,
                  "decisions_identical": json.dumps(before["decisions"], sort_keys=True) == json.dumps(after["decisions"], sort_keys=True)}, indent=1, sort_keys=True))
```
