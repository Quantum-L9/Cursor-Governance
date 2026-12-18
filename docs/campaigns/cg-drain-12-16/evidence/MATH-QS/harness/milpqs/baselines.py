"""Baselines on identical inputs: naive top-k, feasible greedy, top-n pre-cut + MILP.

Exhaustive enumeration lives in exhaustive.py. Every baseline result is scored
by the same independent checker as the MILP.
"""

from __future__ import annotations

import copy

from . import checker
from .validate import Problem, Unknown, validate


def _known_u(p: Problem, i: int):
    u = p.utility[i]
    return None if isinstance(u, Unknown) else u


def _order_by_score(p: Problem):
    # descending known utility, ties by canonical id order (deterministic)
    cand = [i for i in range(p.n) if _known_u(p, i) is not None]
    return sorted(cand, key=lambda i: (-_known_u(p, i), i))


def naive_top_k(raw: dict, k: int | None = None) -> dict:
    """Top-k by individual utility; ignores every constraint and interaction."""
    p = validate(raw)
    k = p.card_max if k is None else k
    sel = [p.ids[i] for i in _order_by_score(p)[:k]]
    return {"method": "naive_top_k", "selection": sel, "check": checker.check(raw, sel)}


def feasible_greedy(raw: dict) -> dict:
    """Add the feasible candidate with the best marginal gain (utility plus known
    interactions with the current set) while the gain is positive, or while the
    minimum cardinality is unmet. Prerequisites must already be selected."""
    p = validate(raw)
    J = {}
    for i, j, v in p.pairs:
        if not isinstance(v, Unknown):
            J[(i, j)] = J[(j, i)] = v
    unknown_pair = {(i, j) for i, j, v in p.pairs if isinstance(v, Unknown)}
    unknown_pair |= {(j, i) for i, j in unknown_pair}
    chosen = list(p.forced)
    use = [sum(p.cost[r][i] for i in chosen) for r in range(len(p.resources))]

    def can_add(i):
        if i in chosen or p.eligible[i] is not True or _known_u(p, i) is None:
            return False
        if len(chosen) + 1 > p.card_max:
            return False
        if any(use[r] + p.cost[r][i] > p.limits[r] + 1e-9 for r in range(len(p.resources))):
            return False
        for g in p.exclusions:
            if i in g and any(c in g for c in chosen):
                return False
        if any(a == i and b not in chosen for a, b in p.prereqs):
            return False
        if any((i, c) in unknown_pair for c in chosen):
            return False
        return True

    while True:
        best, best_gain = None, None
        for i in range(p.n):
            if not can_add(i):
                continue
            gain = _known_u(p, i) + sum(J.get((i, c), 0.0) for c in chosen)
            if best_gain is None or gain > best_gain:
                best, best_gain = i, gain
        if best is None:
            break
        if best_gain <= 0 and len(chosen) >= p.card_min:
            break
        chosen.append(best)
        for r in range(len(p.resources)):
            use[r] += p.cost[r][best]
    sel = [p.ids[i] for i in sorted(chosen)]
    return {"method": "feasible_greedy", "selection": sel, "check": checker.check(raw, sel)}


def restrict(raw: dict, keep: set) -> dict:
    """The same input with only ``keep`` candidates and references among them."""
    r = copy.deepcopy(raw)
    r["candidates"] = [c for c in r["candidates"] if c["id"] in keep]
    r["interactions"] = [q for q in r.get("interactions", []) if q["a"] in keep and q["b"] in keep]
    r["exclusions"] = [g2 for g2 in ([x for x in g if x in keep] for g in r.get("exclusions", [])) if len(g2) >= 2]
    r["prerequisites"] = [q for q in r.get("prerequisites", [])
                          if q["item"] in keep]  # a kept item whose prerequisite was cut stays dangling
    # a dropped prerequisite target means the dependent item cannot be selected
    r["candidates"] = [
        {**c, "eligible": False}
        if any(q["item"] == c["id"] and q["requires"] not in keep for q in r["prerequisites"]) else c
        for c in r["candidates"]
    ]
    r["prerequisites"] = [q for q in r["prerequisites"] if q["requires"] in keep]
    r["forced"] = [f for f in r.get("forced", []) if f in keep]
    return r


def top_n_precut(raw: dict, n_keep: int, solve_fn) -> dict:
    """Prune to the top n by individual utility, then solve the pruned MILP."""
    p = validate(raw)
    keep = {p.ids[i] for i in _order_by_score(p)[:n_keep]} | {p.ids[i] for i in p.forced}
    res = solve_fn(restrict(raw, keep))
    sel = res.get("selection")
    return {"method": f"top_{n_keep}_precut_milp", "selection": sel, "status": res["status"],
            "check": checker.check(raw, sel) if sel is not None else None}
