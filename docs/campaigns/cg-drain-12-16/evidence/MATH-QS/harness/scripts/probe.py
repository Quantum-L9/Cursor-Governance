"""Developer probe: run each case once and print the core result fields."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from milpqs import cases, generator  # noqa: E402
from milpqs.exhaustive import enumerate_all  # noqa: E402
from milpqs.solve import solve  # noqa: E402
from milpqs.validate import validate  # noqa: E402

for name in ["complement_precut", "negative_interaction", "prerequisite", "ties", "all_negative",
             "empty_input", "optional_no_action", "mandatory_infeasible"]:
    r = solve(getattr(cases, name)())
    print(name, r["status"], r.get("selection"), r.get("objective"), r.get("optima"))
for iv in [(1.0, 4.0), (4.0, 6.0), None]:
    r = solve(cases.unknown_x(iv))
    print("unknown", iv, r["status"], r["selection"], json.dumps(r["frontier"], default=str))
bad = 0
for s in generator.SEEDS:
    raw = generator.instance(s)
    r = solve(raw)
    e = enumerate_all(validate(raw))
    if e["feasible"] != (r["status"] in ("OPTIMAL", "OPTIMAL_NO_ACTION")) or (
        e["feasible"] and abs(e["value"] - r["objective"]) > 1e-6
    ):
        bad += 1
        print("MISMATCH", s, r["status"], r.get("objective"), e["value"])
print("seed mismatches", bad)
