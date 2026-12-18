"""CTO DIRECTIVE: baselines vs MILP on identical inputs, and capacity at a fixed
compute budget. Every row carries "class": "measured" (observed in this run) or
"modeled" (a count derived from the method's definition, not observed).

usage: compare.py <out_json>
"""

import json
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from milpqs import baselines, cases, generator, w6  # noqa: E402
from milpqs.checker import check  # noqa: E402
from milpqs.exhaustive import MAX_N, enumerate_all  # noqa: E402
from milpqs.solve import SUCCESS, build_model, known_basis, run_milp, solve  # noqa: E402
from milpqs.validate import validate  # noqa: E402

BUDGET_S = 1.0
TOL = 1e-6


def corpus():
    yield "w6", w6.strip_meta(w6.instance())
    for name in ("complement_precut", "negative_interaction", "prerequisite", "ties", "all_negative",
                 "pack_complement_precut", "pack_negative_interaction", "pack_prerequisite", "pack_ties",
                 "pack_all_negative"):
        yield name, getattr(cases, name)()
    for s in generator.SEEDS:
        yield f"seed{s}", generator.instance(s)


def methods(raw):
    p = validate(raw)
    k = p.card_max
    t = time.perf_counter()
    out = {"naive_top_k": baselines.naive_top_k(raw)}
    out["naive_top_k"]["s"] = time.perf_counter() - t
    t = time.perf_counter()
    out["feasible_greedy"] = baselines.feasible_greedy(raw)
    out["feasible_greedy"]["s"] = time.perf_counter() - t
    t = time.perf_counter()
    out[f"top_k_precut_milp"] = baselines.top_n_precut(raw, k, lambda r: solve(r, with_frontier=False, enumerate_ties=False))
    out["top_k_precut_milp"]["s"] = time.perf_counter() - t
    t = time.perf_counter()
    m = solve(raw, with_frontier=False, enumerate_ties=False)
    out["milp"] = {"selection": m["selection"], "check": checker_or_none(raw, m["selection"]),
                   "s": time.perf_counter() - t, "status": m["status"]}
    t = time.perf_counter()
    ex = enumerate_all(p)
    out["exhaustive"] = {"selection": list(ex["optima"][0]) if ex["feasible"] else None,
                         "check": checker_or_none(raw, list(ex["optima"][0])) if ex["feasible"] else None,
                         "s": time.perf_counter() - t}
    return ex, out


def checker_or_none(raw, sel):
    return check(raw, sel) if sel is not None else None


def before_after():
    agg = {}
    per_instance = []
    for name, raw in corpus():
        ex, out = methods(raw)
        row = {"instance": name, "optimum": ex["value"]}
        for mname, r in out.items():
            a = agg.setdefault(mname, {"instances": 0, "returned_feasible": 0, "optimal": 0,
                                       "regret": [], "seconds": []})
            a["instances"] += 1
            a["seconds"].append(r["s"])
            chk = r.get("check")
            feasible = bool(chk and chk["feasible"])
            v = chk["objective_known"] if chk else None
            if feasible:
                a["returned_feasible"] += 1
                if ex["feasible"]:
                    reg = ex["value"] - v
                    a["regret"].append(reg)
                    if reg <= TOL * max(1, abs(ex["value"])):
                        a["optimal"] += 1
            row[mname] = {"value": v, "feasible": feasible}
        per_instance.append(row)
    summary = {}
    for mname, a in agg.items():
        summary[mname] = {
            "class": "measured",
            "instances": a["instances"],
            "returned_checker_feasible": a["returned_feasible"],
            "optimal_vs_exhaustive": a["optimal"],
            "mean_regret_when_feasible": statistics.fmean(a["regret"]) if a["regret"] else None,
            "max_regret_when_feasible": max(a["regret"]) if a["regret"] else None,
            "median_seconds": statistics.median(a["seconds"]),
        }
    n_infeasible = sum(1 for r in per_instance if r["optimum"] is None)
    return {"corpus": "W6 + 5 lane adversarial + 5 pack-04 cases + 100 random seeds (identical inputs for every method)",
            "infeasible_instances": n_infeasible, "summary": summary, "per_instance": per_instance}


def ladder():
    return [10, 12, 14, 16, 18, 20, 25, 50, 100, 200, 400, 800, 1600, 3200]


def capacity():
    rows = []
    for n in ladder():
        raw = generator.instance(20261221 + n, n=n, pair_density=min(0.3, 4.0 / n))
        p = validate(raw)
        b, _ = known_basis(p)
        m = build_model(p, b)
        rows_ = m.A.shape[0]
        entry = {"n": n, "pairs": len(raw["interactions"]), "milp_variables": int(m.c.size),
                 "constraint_rows": int(rows_), "methods": {}}
        # MILP within the budget
        t = time.perf_counter()
        run = run_milp(p, m, time_limit=BUDGET_S)
        el = time.perf_counter() - t
        entry["methods"]["milp"] = {"class": "measured", "completed_optimal": run["status"] == "OPTIMAL",
                                    "status": run["status"], "seconds": el,
                                    "nodes_explored": run["solver"]["mip_node_count"],
                                    "gap": run["solver"]["mip_gap"]}
        entry["methods"]["milp_alternatives_covered"] = {
            "class": "modeled", "value": f"2^{n}", "log10": n * math.log10(2),
            "note": "implicit: branch-and-bound proves optimality over all 2^n selections without listing them"}
        # exhaustive
        if n <= MAX_N:
            t = time.perf_counter()
            enumerate_all(p)
            el = time.perf_counter() - t
            entry["methods"]["exhaustive"] = {"class": "measured", "completed_optimal": el <= BUDGET_S,
                                              "seconds": el, "alternatives_evaluated": 2 ** n}
        else:
            entry["methods"]["exhaustive"] = {"class": "modeled", "completed_optimal": False,
                                              "alternatives_required": f"2^{n}",
                                              "note": f"not run: implementation cap n<={MAX_N}; dense 2^n x n table"}
        # greedy / top-k
        t = time.perf_counter()
        g = baselines.feasible_greedy(raw)
        el_g = time.perf_counter() - t
        t = time.perf_counter()
        baselines.naive_top_k(raw)
        el_k = time.perf_counter() - t
        entry["methods"]["feasible_greedy"] = {"class": "measured", "seconds": el_g,
                                               "returned_checker_feasible": g["check"]["feasible"],
                                               "optimality": "not guaranteed"}
        entry["methods"]["feasible_greedy_evaluations"] = {"class": "modeled",
                                                           "value": f"<= n*(k+1) = {n * (p.card_max + 1)}"}
        entry["methods"]["naive_top_k"] = {"class": "measured", "seconds": el_k, "optimality": "not guaranteed",
                                           "alternatives_evaluated": n}
        rows.append(entry)
        if not entry["methods"]["milp"]["completed_optimal"] and n >= 400:
            break
    def largest(method):
        ok = [r for r in rows if r["methods"][method].get("completed_optimal")]
        return ({"n": ok[-1]["n"], "constraint_rows": ok[-1]["constraint_rows"]} if ok else None)
    return {"budget_seconds_per_instance": BUDGET_S,
            "instance_family": "generator.instance(20261221+n, n, pair_density=min(0.3, 4/n)), 2 budgets, "
                               "cardinality, exclusions, prerequisites, ineligible, optional forced",
            "largest_proved_optimal_within_budget": {"class": "measured",
                                                     "milp": largest("milp"), "exhaustive": largest("exhaustive")},
            "ladder": rows}


if __name__ == "__main__":
    out = {"before_after": before_after(), "fixed_budget_capacity": capacity()}
    Path(sys.argv[1]).write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"summary": out["before_after"]["summary"],
                      "largest": out["fixed_budget_capacity"]["largest_proved_optimal_within_budget"]}, indent=2))
    for r in out["fixed_budget_capacity"]["ladder"]:
        mm = r["methods"]
        print(r["n"], r["constraint_rows"], mm["milp"]["status"], round(mm["milp"]["seconds"], 3),
              mm["milp"]["nodes_explored"], mm["exhaustive"].get("seconds"))
