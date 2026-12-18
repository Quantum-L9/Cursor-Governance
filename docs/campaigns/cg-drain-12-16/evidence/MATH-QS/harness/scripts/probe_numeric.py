"""Developer probe: isolate the HiGHS 'Model error' trigger and compare messages."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from milpqs import cases  # noqa: E402
from milpqs.cases import make  # noqa: E402
from milpqs.solve import solve  # noqa: E402

trials = {
    "tiny_cost_1e-12": make({"A": 1.0}, costs={"A": {"b": 1e-12}}, limits={"b": 1.0}),
    "tiny_cost_1e-9": make({"A": 1.0}, costs={"A": {"b": 1e-9}}, limits={"b": 1.0}),
    "huge_cost_1e15": make({"A": 1.0}, costs={"A": {"b": 1e15}}, limits={"b": 2e15}),
    "huge_limit_1e19": make({"A": 1.0}, costs={"A": {"b": 1.0}}, limits={"b": 1e19}),
    "huge_utility_1e15": make({"A": 1e15, "B": 1.0}),
    "huge_utility_1e19": make({"A": 1e19, "B": 1.0}),
    "huge_utility_1e21": make({"A": 1e21, "B": 1.0}),
    "huge_J_1e21": make({"A": 1.0, "B": 1.0}, pairs={("A", "B"): 1e21}),
    "true_infeasible": cases.mandatory_infeasible(),
}
for name, raw in trials.items():
    r = solve(raw, enumerate_ties=False, with_frontier=False)
    s = r.get("solver", {})
    print(f"{name:20s} {r['status']:18s} code={s.get('status_code')} msg={s.get('message', '')[:70]!r}")
