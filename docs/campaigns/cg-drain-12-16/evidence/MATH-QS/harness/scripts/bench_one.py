"""A19 worker: one fresh interpreter per measurement. Prints one JSON line.

usage: bench_one.py import            -> cold import time of numpy + scipy.optimize
       bench_one.py solve <n> <reps>  -> setup / solve / validation latency + peak memory
"""

import time

T0 = time.perf_counter()
import json  # noqa: E402
import resource  # noqa: E402
import sys  # noqa: E402

mode = sys.argv[1]
if mode == "import":
    import numpy  # noqa: F401
    import scipy.optimize  # noqa: F401

    print(json.dumps({"cold_import_s": time.perf_counter() - T0,
                      "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
    sys.exit(0)

from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tracemalloc  # noqa: E402

from milpqs import checker, generator  # noqa: E402
from milpqs.solve import build_model, known_basis, run_milp  # noqa: E402
from milpqs.validate import validate  # noqa: E402

n, reps = int(sys.argv[2]), int(sys.argv[3])
TIME_LIMIT = 120.0
raw = generator.instance(20261221 + n, n=n, pair_density=min(0.3, 4.0 / n))
rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
rows = []
tracemalloc.start()
for _ in range(reps):
    t = time.perf_counter()
    p = validate(raw)
    b, _unk = known_basis(p)
    m = build_model(p, b)
    setup = time.perf_counter() - t
    run = run_milp(p, m, time_limit=TIME_LIMIT)
    t = time.perf_counter()
    chk = checker.check(raw, run["selection"]) if run["selection"] is not None else None
    val = time.perf_counter() - t
    rows.append({"setup_s": setup, "solve_s": run["solver"]["elapsed_s"], "validation_s": val,
                 "status": run["status"], "nodes": run["solver"]["mip_node_count"],
                 "gap": run["solver"]["mip_gap"], "objective": run["solver"]["objective_incumbent"],
                 "checker_objective": chk["objective_known"] if chk else None,
                 "checker_feasible": chk["feasible"] if chk else None})
_, py_peak = tracemalloc.get_traced_memory()
tracemalloc.stop()


def med(k):
    v = sorted(r[k] for r in rows)
    return v[len(v) // 2]


print(json.dumps({
    "n": n, "reps": reps, "pairs": len(raw["interactions"]), "variables": m.c.size,
    "rows": m.A.shape[0], "model_digest": m.digest(), "time_limit_s": TIME_LIMIT,
    "setup_s_median": med("setup_s"), "solve_s_median": med("solve_s"),
    "validation_s_median": med("validation_s"),
    "statuses": sorted({r["status"] for r in rows}),
    "nodes": rows[0]["nodes"], "gap": rows[0]["gap"], "objective": rows[0]["objective"],
    "checker_objective": rows[0]["checker_objective"], "checker_feasible": rows[0]["checker_feasible"],
    "python_heap_peak_bytes": py_peak,
    "maxrss_kib_after_imports": rss_before,
    "maxrss_kib_peak": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
}))
