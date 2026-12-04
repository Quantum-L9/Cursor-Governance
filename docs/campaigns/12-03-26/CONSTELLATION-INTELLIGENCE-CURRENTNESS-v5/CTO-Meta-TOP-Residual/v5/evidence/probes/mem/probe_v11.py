"""Probe: feed a TOP@1adca2d plan 1.1.0 bundle to Memory@2b98bfa admission (read-only, no store)."""

import sys
from pathlib import Path

from l9_graphite_memory.ingestion.topology_publication import (
    _PLAN_ADAPTER,
    TopologyPlanError,
    load_publication_plan,
    load_verified_bundle,
    validate_publication_inputs,
)

gen = Path(sys.argv[1])
plan_bundle = load_verified_bundle(gen / "plan")
topo_bundle = load_verified_bundle(gen / "topology")
raw = plan_bundle.documents["publication-plan.json"]
so = raw.get("scope_observations", [])
print("plan_version", raw["plan_version"], "scope_observations", len(so))
if so:
    print(
        "scope_observation[0] keys",
        sorted(so[0]),
        "coverage",
        so[0].get("coverage"),
        "observed",
        len(so[0].get("observed", [])),
    )
print("top-level keys", sorted(raw))

# 1. Real entrypoint
try:
    load_publication_plan(plan_bundle)
    print("RESULT1 load_publication_plan: ACCEPTED")
except TopologyPlanError as exc:
    print("RESULT1 load_publication_plan: REFUSED", str(exc).splitlines()[0][:200])
    print(
        "   detail:",
        [l for l in str(exc).splitlines() if "scope_observations" in l or "Extra" in l][:3],
    )

# 2. 'False fix' simulation: version string only widened (in memory, no file write)
v = dict(raw)
v["plan_version"] = "1.0.0"
try:
    _PLAN_ADAPTER.validate_python(v)
    print("RESULT2 version-only relabel: ACCEPTED")
except Exception as exc:
    print(
        "RESULT2 version-only relabel: REFUSED", type(exc).__name__, str(exc).splitlines()[0][:160]
    )

# 3. 'False fix' simulation: drop scope_observations + relabel => does the rest validate?
d = {k: val for k, val in raw.items() if k != "scope_observations"}
d["plan_version"] = "1.0.0"
try:
    plan = _PLAN_ADAPTER.validate_python(d)
    validate_publication_inputs(plan, topo_bundle)
    print(
        "RESULT3 drop-scope+relabel: ACCEPTED by model + binding + identity + gate checks",
        "candidates",
        len(plan.candidates),
    )
except Exception as exc:
    print("RESULT3 drop-scope+relabel: REFUSED", type(exc).__name__, str(exc)[:300])
