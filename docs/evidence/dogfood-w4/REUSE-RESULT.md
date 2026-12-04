# W4-DOG-REUSE — live before/after measurement

Acceptance item 6. Design: [REUSE-PROPOSAL.md](REUSE-PROPOSAL.md). Evidence only
(L9-EVIDENCE-001); it grants nothing.

## Run

| Field | Value |
|---|---|
| Date | 2026-12-04 |
| Code | branch `campaign/sce-realization-fidelity-w4-dog-reuse` @ `552bef83` (`ops/scripts/projection_verdict_reuse.py`; `projection_mode.py` unchanged) |
| Probe | `ops/scripts/projection_reuse_probe.py` from PR #1511 @ `bf970a53`, unmodified, driven through its `probe()` API |
| Authority | managed `~/.l9/authority/.github`, `origin/main` = `7ed3ac56` |
| Verifier | the real `projection_mode.run_verifier` (a subprocess per binding) |
| Shape | one process; each phase evaluates cto, architect, planner, then all three again (2 rounds); before = no memo, after = one `VerdictMemo` for the whole phase |
| Wall time of the run | 2 min 21.7 s (`time`) |

## Facts

| Phase | Round | cto (s) | architect (s) | planner (s) | Round total (s) |
|---|---|---:|---:|---:|---:|
| before | 1 | 14.55 | 15.08 | 15.58 | 45.21 |
| before | 2 | 16.58 | 14.73 | 16.31 | 47.62 |
| after | 1 | 17.51 | 15.29 | 15.75 | 48.54 |
| after | 2 | 0.10 | 0.08 | 0.08 | 0.26 |
| **before total** | | | | | **92.83** |
| **after total** | | | | | **48.80** |

- 22 verifications per round (cto 8, architect 7, planner 7), in both phases.
- After-phase memo tally: `cold` 22, `reused` 22; no `refused_tampered`, `unkeyed` or
  `cold_not_stored`.
- Every verdict in both phases was `ADMITTED_AND_CURRENT`. The 44 selection records (status
  and reason per projection, mode and round) are byte-identical before and after.
- **Round 1 reused 0 verifications across modes.** BASELINE.md's 12 cross-mode repeats
  (28.4 s of 50.9 s) are not captured, because the key includes the mode (CTO answer 2).
- An earlier run of the same driver against the first revision (memo inside
  `projection_mode.py`, `cfa48724`) gave the same shape: 85.90 s → 46.66 s, round 2
  41.97 s → 0.30 s, round 1 0 reused.

## Inferences (not measured separately)

- In-run reuse captures **0 s of the 28.4 s** cross-mode repeat time BASELINE.md measured, and
  all of a same-mode repeat within one process (about 14–16 s → about 0.1 s per mode).
- Round 1 with the memo was 3.33 s slower here (48.54 vs 45.21 s) and 2.43 s in the earlier
  run. A plausible cost is hashing every bundle file twice per call. The two "before" rounds
  differ by 2.41 s, so this overhead is about the size of run-to-run noise and is not
  established beyond it.
- A real `projection_mode` CLI call evaluates one mode once and passes no memo, so it sees
  neither the gain nor the overhead.

## Proposal for an operator decision — cross-run reuse (not built)

Per CTO answer 3, cross-run persistence is not built. What it would take to capture the
cross-call repeats a session actually pays:

1. **Store.** One file per session under `<workspace>/.l9/<name>-mode/`, beside the
   session state `projection_mode` already owns, written atomically, removed by `off`.
2. **Key.** The same exact-input key, mode included, plus the session id; no entry outlives
   the authority revision it names.
3. **Integrity.** A sealing secret that survives the process (for example in the session
   state file), so an entry written by one CLI call can be verified by the next; a file
   readable by another process makes the seal integrity-only, not secrecy.
4. **Scope of benefit.** Only repeated evaluations of the same mode in the same session, e.g.
   `status` after `on`. Cross-mode reuse would additionally need the mode dropped from the
   key, which needs the proof named in CTO answer 2.
5. **Risk.** A new persisted artifact that gates read; it must fail closed (absent, stale,
   unsealed → verify) and is a second place a verdict lives.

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

REPO = Path(sys.argv[1])
PROBE = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
import projection_mode as pm

sys.path.insert(0, str(REPO / "ops" / "scripts"))
import projection_verdict_reuse as reuse

spec = importlib.util.spec_from_file_location("probe", PROBE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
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
            r = probe.probe(
                REPO, root, verify=verify, partition=skip, main_revision=main, modes=(m,)
            )
            modes[m] = {
                "wall_seconds": r["timing"]["modes"][m]["wall_seconds"],
                "verifications": r["modes"][m]["verifications"],
            }
            out["decisions"].append(r["modes"][m]["selection"])
        out["rounds"].append(modes)
    out["total_seconds"] = time.monotonic() - t0
    if memo:
        out["tally"] = memo.tally()
    return out


before = phase(None)
after = phase(reuse.VerdictMemo())
print(
    json.dumps(
        {
            "authority_main": main,
            "before": before,
            "after": after,
            "decisions_identical": json.dumps(before["decisions"], sort_keys=True)
            == json.dumps(after["decisions"], sort_keys=True),
        },
        indent=1,
        sort_keys=True,
    )
)
```
