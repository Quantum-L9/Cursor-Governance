"""Exhaustive enumeration of all 2^n selections (NumPy, vectorised).

Implements the known-only semantics directly from the validated Problem,
without the MILP Basis/Model code: a candidate may be selected only if it is
known-eligible with known utility, or forced; a pair with unknown J may not
be co-selected unless both ends are forced.
"""

from __future__ import annotations

import numpy as np

from .validate import Problem, Unknown

MAX_N = 20


def enumerate_all(p: Problem, tie_rel_tol: float = 1e-9) -> dict:
    n = p.n
    if n > MAX_N:
        raise ValueError(f"exhaustive limited to n<={MAX_N}")
    m = 1 << n
    X = ((np.arange(m, dtype=np.int64)[:, None] >> np.arange(n)) & 1).astype(bool)
    forced = set(p.forced)
    u = np.array([0.0 if isinstance(v, Unknown) else v for v in p.utility])
    value = X.astype(float) @ u
    ok = np.ones(m, dtype=bool)
    for i in range(n):
        allowed = i in forced or (p.eligible[i] is True and not isinstance(p.utility[i], Unknown))
        if p.eligible[i] is False:
            allowed = False
        if not allowed:
            ok &= ~X[:, i]
    for i, j, J in p.pairs:
        both = X[:, i] & X[:, j]
        if isinstance(J, Unknown):
            if not (i in forced and j in forced):
                ok &= ~both
        else:
            value = value + J * both
    for r in range(len(p.resources)):
        use = X.astype(float) @ np.array(p.cost[r])
        ok &= use <= p.limits[r] + 1e-9 * max(1.0, abs(p.limits[r]))
    k = X.sum(axis=1)
    ok &= (k >= p.card_min) & (k <= p.card_max)
    for g in p.exclusions:
        ok &= X[:, list(g)].sum(axis=1) <= 1
    for i, j in p.prereqs:
        ok &= ~(X[:, i] & ~X[:, j])
    for i in forced:
        ok &= X[:, i]
    if not ok.any():
        return {"feasible": False, "value": None, "optima": [], "n_feasible": 0}
    vals = np.where(ok, value, -np.inf)
    best = float(vals.max())
    tol = tie_rel_tol * max(1.0, abs(best))
    rows = np.nonzero(ok & (value >= best - tol))[0]
    optima = sorted(
        (tuple(p.ids[i] for i in range(n) if X[r, i]) for r in rows),
        key=lambda s: tuple(p.index[i] for i in s),
    )
    return {"feasible": True, "value": best, "optima": optima, "n_feasible": int(ok.sum())}
