"""Developer probe: find real solver settings that hit time/node limits."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from milpqs import generator  # noqa: E402
from milpqs.solve import solve  # noqa: E402

raw = generator.instance(int(sys.argv[1]), n=int(sys.argv[2]), pair_density=0.3, with_side_constraints=False)
for kw in [dict(time_limit=1e-6), dict(time_limit=1.0), dict(node_limit=1), dict(node_limit=0)]:
    r = solve(raw, enumerate_ties=False, with_frontier=False, **kw)
    s = r["solver"]
    print(kw, r["status"], s["status_code"], repr(s["message"])[:80], s["objective_incumbent"],
          s["objective_upper_bound"], s["mip_gap"], s["mip_node_count"], round(s["elapsed_s"], 3))
