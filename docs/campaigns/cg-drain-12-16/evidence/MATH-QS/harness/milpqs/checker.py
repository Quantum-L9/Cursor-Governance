"""Independent checker.

Recomputes feasibility, resource use and objective for a selected id set from
the ORIGINAL input dict. It deliberately imports nothing from the model builder
or the solver, and builds no matrices: it walks the input records directly, so
a defect in model construction cannot hide here.
"""

from __future__ import annotations

import math


def _is_unknown(v) -> bool:
    return v is None or isinstance(v, dict)


def check(raw: dict, selected) -> dict:
    sel = set(selected)
    by_id = {c["id"]: c for c in raw["candidates"]}
    violations: list[str] = []
    unknown_terms: list[str] = []

    for s in sorted(sel, key=lambda v: (str(type(v)), v)):
        if s not in by_id:
            violations.append(f"unknown id {s!r} selected")
            continue
        el = by_id[s]["eligible"]
        if el is False:
            violations.append(f"{s!r} ineligible")
        elif el is None:
            unknown_terms.append(f"eligibility({s!r})")

    terms = []
    for s in sel:
        if s not in by_id:
            continue
        u = by_id[s]["utility"]
        if _is_unknown(u):
            unknown_terms.append(f"utility({s!r})")
        else:
            terms.append(float(u))
    for p in raw.get("interactions", []):
        if p["a"] in sel and p["b"] in sel:
            if _is_unknown(p["J"]):
                unknown_terms.append(f"J({p['a']!r},{p['b']!r})")
            else:
                terms.append(float(p["J"]))
    objective = math.fsum(terms)

    use = {}
    for r in raw.get("resources", []):
        total = math.fsum(by_id[s]["cost"][r["name"]]["value"] for s in sel if s in by_id)
        use[r["name"]] = total
        if total > r["limit"] + 1e-9 * max(1.0, abs(r["limit"])):
            violations.append(f"resource {r['name']} {total} > {r['limit']}")

    card = raw.get("cardinality", {})
    lo = card.get("min", 0)
    hi = card.get("max", len(by_id))
    if not lo <= len(sel) <= hi:
        violations.append(f"cardinality {len(sel)} not in [{lo},{hi}]")

    for g in raw.get("exclusions", []):
        if sum(1 for x in g if x in sel) > 1:
            violations.append(f"exclusion {g} violated")
    for p in raw.get("prerequisites", []):
        if p["item"] in sel and p["requires"] not in sel:
            violations.append(f"{p['item']!r} requires {p['requires']!r}")
    for f in raw.get("forced", []):
        if f not in sel:
            violations.append(f"forced {f!r} not selected")

    return {
        "feasible": not violations,
        "violations": violations,
        "objective_known": objective,
        "unknown_terms": sorted(unknown_terms),
        "resource_use": use,
        "cardinality": len(sel),
    }
