"""Joint selection as a binary MILP (pack 03, Q3) on scipy.optimize.milp.

Variables: binary x_i per candidate, binary y_ij per evidenced known-J pair.
Objective: maximise  sum u_i x_i + sum J_ij y_ij ; milp minimises, so c = -[u, J].
Bounds Bounds(0, 1) and integrality 1 on every variable.
Constraints (all as LinearConstraint rows):
  conjunction  y - x_i <= 0,  y - x_j <= 0,  x_i + x_j - y <= 1   (always all three,
               whatever the sign of J)
  resources    cost_r @ x <= limit_r
  cardinality  min <= sum x <= max
  exclusions   sum_{g} x <= 1
  prerequisite x_i - x_j <= 0
  forced       x_i = 1
  ineligible   x_i = 0   (also unknown eligibility / unknown utility in the known-only basis)

SciPy 1.18.1 milp contract used (docstring of scipy.optimize.milp, v1.18.1):
  milp(c, *, integrality, bounds, constraints, options) minimises c @ x;
  integrality 1 = integer within bounds; bounds = Bounds(lb, ub);
  constraints = sequence of LinearConstraint(A, lb, ub);
  options: presolve, time_limit, node_limit, mip_rel_gap (documented keys only);
  result: status 0 optimal / 1 iteration-or-time limit / 2 infeasible /
          3 unbounded / 4 other; success, message, x, fun, mip_node_count,
          mip_dual_bound (lower bound on the MINIMISED objective), mip_gap.
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import time
from dataclasses import dataclass, field

import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint
from scipy.optimize import milp as _scipy_milp

from . import checker
from .validate import InputError, Problem, Unknown, validate

# Result statuses. Only OPTIMAL and OPTIMAL_NO_ACTION are success.
OPTIMAL = "OPTIMAL"
OPTIMAL_NO_ACTION = "OPTIMAL_NO_ACTION"          # optimum is the empty portfolio, by choice
EMPTY_INPUT = "EMPTY_INPUT"                      # no candidates: no decision exists
INVALID_INPUT = "INVALID_INPUT"                  # rejected before milp
INFEASIBLE = "INFEASIBLE"
LIMIT_WITH_INCUMBENT = "LIMIT_WITH_INCUMBENT"    # time/node limit, feasible incumbent held
LIMIT_NO_INCUMBENT = "LIMIT_NO_INCUMBENT"        # time/node limit, nothing feasible found
UNBOUNDED = "UNBOUNDED"
SOLVER_ERROR = "SOLVER_ERROR"                    # milp status 4 (numerical / other)
CHECKER_REJECTED = "CHECKER_REJECTED"            # solver claimed optimal; independent check disagrees
SUCCESS = frozenset({OPTIMAL, OPTIMAL_NO_ACTION})

# HiGHS model-status markers inside milp's message (observed, SciPy 1.18.1).
HIGHS_INFEASIBLE = "HiGHS Status 8"       # model_status Infeasible
HIGHS_SOLUTION_LIMIT = "HiGHS Status 16"  # solution / node limit reached

# Optimality tolerance vs exhaustive enumeration. HiGHS' absolute MIP gap
# default is 1e-6 and milp exposes only mip_rel_gap (set to 0 here).
OBJ_ABS_TOL = 1e-6
TIE_REL_TOL = 1e-9
TIE_POLICY = (
    "enumerate all optima within TIE_REL_TOL*max(1,|V*|); order by the sorted tuple of "
    "candidate ids (canonical id order); designate the baseline selection when it is "
    "among the optima (status quo retained at a tie), else the first in that order"
)


def versions() -> dict:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
    }


@dataclass
class Basis:
    fix_zero: set = field(default_factory=set)
    force_one: set = field(default_factory=set)
    u: dict = field(default_factory=dict)          # index -> known float utility
    y_pairs: list = field(default_factory=list)    # (i, j, J float)
    forbid_pairs: list = field(default_factory=list)  # (i, j): x_i + x_j <= 1


@dataclass
class Model:
    c: np.ndarray
    integrality: np.ndarray
    lb: np.ndarray
    ub: np.ndarray
    A: sparse.csr_array
    row_lb: np.ndarray
    row_ub: np.ndarray
    n: int
    y_pairs: list

    def digest(self) -> str:
        A = self.A.tocoo()
        order = np.lexsort((A.col, A.row))
        payload = {
            "c": [float(v).hex() for v in self.c],
            "integrality": self.integrality.tolist(),
            "bounds": [[float(a).hex(), float(b).hex()] for a, b in zip(self.lb, self.ub)],
            "A": [[int(A.row[k]), int(A.col[k]), float(A.data[k]).hex()] for k in order],
            "row_bounds": [[float(a).hex(), float(b).hex()] for a, b in zip(self.row_lb, self.row_ub)],
            "shape": list(self.A.shape),
        }
        blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        return "sha256:" + hashlib.sha256(blob).hexdigest()


def known_basis(p: Problem) -> tuple[Basis, list]:
    """Known-only basis. Unknowns never enter as zero: an unknown-utility or
    unknown-eligibility candidate is fixed out, and a pair with unknown J may
    not be co-selected. Returns (basis, list of unknown descriptors)."""
    b = Basis()
    unknowns = []
    forced = set(p.forced)
    b.force_one = set(forced)
    for i in range(p.n):
        u = p.utility[i]
        el = p.eligible[i]
        if isinstance(u, Unknown):
            unknowns.append({"kind": "utility", "id": p.ids[i], "index": i, "interval": [u.lo, u.hi]})
        else:
            b.u[i] = u
        if el is None:
            unknowns.append({"kind": "eligibility", "id": p.ids[i], "index": i})
        if el is False or ((el is None or isinstance(u, Unknown)) and i not in forced):
            b.fix_zero.add(i)
    for i, j, J in p.pairs:
        if isinstance(J, Unknown):
            unknowns.append({"kind": "interaction", "ids": [p.ids[i], p.ids[j]], "pair": (i, j),
                             "interval": [J.lo, J.hi]})
            if not (i in forced and j in forced):
                b.forbid_pairs.append((i, j))
        elif i not in b.fix_zero and j not in b.fix_zero:
            b.y_pairs.append((i, j, J))
    return b, unknowns


def build_model(p: Problem, b: Basis, *, ablate_lower_conjunction: bool = False,
                extra_rows: list | None = None) -> Model:
    n = p.n
    ny = len(b.y_pairs)
    nv = n + ny
    c = np.zeros(nv)
    for i, u in b.u.items():
        c[i] = -u
    for k, (_, _, J) in enumerate(b.y_pairs):
        c[n + k] = -J
    rows, cols, vals, rlb, rub = [], [], [], [], []
    r = 0

    def row(entries, lo, hi):
        nonlocal r
        for col, v in entries:
            rows.append(r)
            cols.append(col)
            vals.append(float(v))
        rlb.append(lo)
        rub.append(hi)
        r += 1

    inf = np.inf
    for k, (i, j, _) in enumerate(b.y_pairs):
        y = n + k
        row([(y, 1), (i, -1)], -inf, 0)
        row([(y, 1), (j, -1)], -inf, 0)
        if not ablate_lower_conjunction:
            row([(i, 1), (j, 1), (y, -1)], -inf, 1)
    for ri in range(len(p.resources)):
        row([(i, p.cost[ri][i]) for i in range(n) if p.cost[ri][i] != 0], -inf, p.limits[ri])
    row([(i, 1) for i in range(n)], p.card_min, p.card_max)
    for g in p.exclusions:
        row([(i, 1) for i in g], -inf, 1)
    for i, j in p.prereqs:
        row([(i, 1), (j, -1)], -inf, 0)
    for i, j in b.forbid_pairs:
        row([(i, 1), (j, 1)], -inf, 1)
    for i in sorted(b.force_one):
        row([(i, 1)], 1, 1)
    for i in sorted(b.fix_zero):
        row([(i, 1)], 0, 0)
    for entries, lo, hi in extra_rows or []:
        row(entries, lo, hi)
    A = sparse.csr_array((vals, (rows, cols)), shape=(r, nv))
    return Model(c=c, integrality=np.ones(nv), lb=np.zeros(nv), ub=np.ones(nv), A=A,
                 row_lb=np.array(rlb, dtype=float), row_ub=np.array(rub, dtype=float),
                 n=n, y_pairs=list(b.y_pairs))


def _options(time_limit, node_limit):
    o = {"presolve": True, "mip_rel_gap": 0.0}
    if time_limit is not None:
        o["time_limit"] = float(time_limit)
    if node_limit is not None:
        o["node_limit"] = int(node_limit)
    return o


def _selection(p: Problem, x) -> tuple:
    return tuple(p.ids[i] for i in range(p.n) if x[i] > 0.5)


def run_milp(p: Problem, m: Model, *, time_limit=None, node_limit=None, milp_fn=None) -> dict:
    fn = milp_fn or _scipy_milp
    t0 = time.perf_counter()
    res = fn(c=m.c, integrality=m.integrality, bounds=Bounds(m.lb, m.ub),
             constraints=[LinearConstraint(m.A, m.row_lb, m.row_ub)] if m.A.shape[0] else None,
             options=_options(time_limit, node_limit))
    elapsed = time.perf_counter() - t0
    x = getattr(res, "x", None)
    fun = getattr(res, "fun", None)
    dual = getattr(res, "mip_dual_bound", None)
    solver = {
        "status_code": int(res.status),
        "success": bool(res.success),
        "message": str(res.message),
        "elapsed_s": elapsed,
        "mip_node_count": getattr(res, "mip_node_count", None),
        "mip_gap": getattr(res, "mip_gap", None),
        "fun_min": fun,
        "mip_dual_bound_min": dual,
        # maximisation view: incumbent = -fun; upper bound on the max = -lower bound on the min
        "objective_incumbent": None if fun is None else -float(fun),
        "objective_upper_bound": None if dual is None else -float(dual),
    }
    msg = solver["message"]
    if res.status == 0:
        status = OPTIMAL
    elif res.status == 1 or (res.status == 4 and HIGHS_SOLUTION_LIMIT in msg):
        # SciPy 1.18.1 reports node_limit as status 4 "HiGHS Status 16: Solution limit reached"
        status = LIMIT_WITH_INCUMBENT if x is not None else LIMIT_NO_INCUMBENT
    elif res.status == 2 and HIGHS_INFEASIBLE in msg:
        status = INFEASIBLE
    elif res.status == 3:
        status = UNBOUNDED
    else:
        # includes status 2 WITHOUT the infeasible model status: SciPy 1.18.1 maps
        # "HiGHS Status 2: Model error" (e.g. a 1e15 matrix coefficient) to status 2.
        status = SOLVER_ERROR
    sel = None
    if x is not None and status in (OPTIMAL, LIMIT_WITH_INCUMBENT):
        xa = np.asarray(x, dtype=float)
        if not np.all(np.isfinite(xa)) or np.any(np.abs(xa - np.round(xa)) > 1e-6):
            status = SOLVER_ERROR
            solver["message"] += " | non-integral or non-finite x"
        else:
            sel = _selection(p, xa)
    return {"status": status, "selection": sel, "solver": solver, "x": x}


def _reconcile(raw: dict, run: dict) -> dict:
    """Independent check; a solver 'optimal' the checker cannot reproduce is rejected."""
    if run["selection"] is None:
        return run
    chk = checker.check(raw, run["selection"])
    run["check"] = chk
    inc = run["solver"]["objective_incumbent"]
    agree = inc is not None and abs(chk["objective_known"] - inc) <= OBJ_ABS_TOL * max(1.0, abs(inc))
    run["reconciled"] = bool(chk["feasible"] and agree)
    if not run["reconciled"] and run["status"] == OPTIMAL:
        run["status"] = CHECKER_REJECTED
    return run


def _objective_row(m: Model, floor: float):
    entries = [(k, -m.c[k]) for k in range(len(m.c)) if m.c[k] != 0]
    return (entries, floor, np.inf)


def _nogood_row(p: Problem, sel_idx: set):
    entries = [(i, 1 if i in sel_idx else -1) for i in range(p.n)]
    return (entries, -np.inf, len(sel_idx) - 1)


def enumerate_optima(raw, p, b, m, v_star, *, max_optima=64, time_limit=None):
    """All selections within the tie tolerance of the optimum, via no-good cuts
    plus an objective floor. Each is verified by the independent checker."""
    found = {}
    v_best = v_star
    extra = []
    complete = True
    while len(found) < max_optima:
        tol = TIE_REL_TOL * max(1.0, abs(v_best))
        rows = [_objective_row(m, v_best - tol)] + extra
        mm = build_model(p, b, extra_rows=rows)
        run = run_milp(p, mm, time_limit=time_limit)
        if run["status"] == INFEASIBLE:
            break
        if run["status"] != OPTIMAL:
            complete = False
            break
        sel = run["selection"]
        chk = checker.check(raw, sel)
        if not chk["feasible"]:
            complete = False
            break
        found[sel] = chk["objective_known"]
        v_best = max(v_best, chk["objective_known"])
        extra.append(_nogood_row(p, {p.index[s] for s in sel}))
    else:
        complete = False
    tol = TIE_REL_TOL * max(1.0, abs(v_best))
    optima = sorted((s for s, v in found.items() if v >= v_best - tol),
                    key=lambda s: tuple(p.index[i] for i in s))
    return optima, v_best, complete


def _solve_basis_value(raw, p, b):
    m = build_model(p, b)
    run = _reconcile(raw, run_milp(p, m))
    if run["status"] == OPTIMAL:
        return run["check"]["objective_known"], run["selection"]
    if run["status"] == INFEASIBLE:
        return None, None
    raise RuntimeError(f"frontier sub-solve failed: {run['status']} {run['solver']['message']}")


def _classify(threshold, lo, hi):
    """Where an unknown value v sits against the flip threshold t.
    Including the candidate is optimal iff v >= t; strictly better iff v > t."""
    if threshold is None:
        return "INFEASIBLE_EITHER_WAY"
    if threshold == math.inf:
        return "NEVER_SELECTABLE"
    if threshold == -math.inf:
        return "REQUIRED_FOR_FEASIBILITY"
    if lo is None and hi is None:
        return "UNBOUNDED_THRESHOLD_ONLY"
    if hi is not None and hi < threshold:
        return "KNOWN_ONLY_ROBUST"
    if hi is not None and hi == threshold:
        return "KNOWN_ONLY_ROBUST_TIE_AT_UPPER"
    if lo is not None and lo > threshold:
        return "FLIP_ROBUST"
    if lo is not None and lo == threshold:
        return "FLIP_WEAK_TIE_AT_LOWER"
    return "STRADDLES_THRESHOLD"


def frontier(raw, p: Problem, b: Basis, unknowns: list, v0) -> list:
    """Conditional frontier, one unknown at a time, the other unknowns held at
    their known-only treatment (marginal, not joint)."""
    out = []
    for unk in unknowns:
        if unk["kind"] == "utility":
            i = unk["index"]
            if i in b.force_one:
                out.append({**_pub(unk), "classification": "FORCED_VALUE_UNKNOWN",
                            "note": "selected because forced; objective excludes its unknown utility"})
                continue
            if p.eligible[i] is False:
                out.append({**_pub(unk), "classification": "INELIGIBLE"})
                continue
            bf = _copy(b)
            bf.fix_zero.discard(i)
            bf.force_one.add(i)
            bf.y_pairs = list(b.y_pairs) + [
                (a, c, J) for a, c, J in p.pairs
                if i in (a, c) and not isinstance(J, Unknown)
                and a not in bf.fix_zero and c not in bf.fix_zero
            ]
            bf.y_pairs.sort()
            v_force, sel_force = _solve_basis_value(raw, p, bf)
            if v0 is None and v_force is None:
                t = None
            elif v_force is None:
                t = math.inf
            elif v0 is None:
                t = -math.inf
            else:
                t = v0 - v_force
            out.append({**_pub(unk), "known_only_value": v0, "value_with_forced_zero_utility": v_force,
                        "selection_if_included": list(sel_force) if sel_force else sel_force,
                        "flip_threshold": t,
                        "rule": "include iff utility > threshold; at equality both optimal, known-only retained",
                        "conditional_on_eligibility": p.eligible[i] is None,
                        "classification": _classify(t, *unk["interval"])})
        elif unk["kind"] == "interaction":
            i, j = unk["pair"]
            if i in b.fix_zero or j in b.fix_zero:
                out.append({**_pub(unk), "classification": "NOT_EVALUATED_ENDPOINT_EXCLUDED",
                            "note": "an endpoint is excluded in the known-only basis; joint unknowns not evaluated"})
                continue
            if i in b.force_one and j in b.force_one:
                out.append({**_pub(unk), "classification": "FORCED_VALUE_UNKNOWN"})
                continue
            bf = _copy(b)
            bf.forbid_pairs = [q for q in b.forbid_pairs if q != (i, j)]
            bf.force_one |= {i, j}
            v_pair, sel_pair = _solve_basis_value(raw, p, bf)
            if v0 is None and v_pair is None:
                t = None
            elif v_pair is None:
                t = math.inf
            elif v0 is None:
                t = -math.inf
            else:
                t = v0 - v_pair
            out.append({**_pub(unk), "known_only_value": v0, "value_with_pair_zero_J": v_pair,
                        "selection_if_pair": list(sel_pair) if sel_pair else sel_pair,
                        "flip_threshold": t, "classification": _classify(t, *unk["interval"])})
        elif unk["kind"] == "eligibility":
            i = unk["index"]
            if isinstance(p.utility[i], Unknown):
                continue  # handled by the utility entry, conditional on eligibility
            if i in b.force_one:
                out.append({**_pub(unk), "classification": "FORCED_ELIGIBILITY_UNKNOWN"})
                continue
            bf = _copy(b)
            bf.fix_zero.discard(i)
            bf.y_pairs = sorted(list(b.y_pairs) + [
                (a, c, J) for a, c, J in p.pairs
                if i in (a, c) and not isinstance(J, Unknown)
                and a not in bf.fix_zero and c not in bf.fix_zero
            ])
            v_el, sel_el = _solve_basis_value(raw, p, bf)
            gain = None if (v_el is None or v0 is None) else v_el - v0
            changes = sel_el is not None and p.ids[i] in sel_el and (gain is None or gain > TIE_REL_TOL * max(1.0, abs(v0 or 0)))
            out.append({**_pub(unk), "known_only_value": v0, "value_if_eligible": v_el,
                        "gain_if_eligible": gain,
                        "selection_if_eligible": list(sel_el) if sel_el else sel_el,
                        "classification": "SELECTION_CHANGES_IF_ELIGIBLE" if changes else "NO_CHANGE_IF_ELIGIBLE"})
    return out


def _pub(unk):
    return {k: v for k, v in unk.items() if k not in ("index", "pair")}


def _copy(b: Basis) -> Basis:
    return Basis(fix_zero=set(b.fix_zero), force_one=set(b.force_one), u=dict(b.u),
                 y_pairs=list(b.y_pairs), forbid_pairs=list(b.forbid_pairs))


def solve(raw: dict, *, time_limit=None, node_limit=None, enumerate_ties=True, max_optima=64,
          baseline=None, ablate_lower_conjunction=False, milp_fn=None, with_frontier=True) -> dict:
    t_setup = time.perf_counter()
    out = {"versions": versions(), "tie_policy": TIE_POLICY, "success": False, "selection": None}
    try:
        p = validate(raw)
    except InputError as e:
        out.update(status=INVALID_INPUT, error_code=e.code, error=e.detail)
        return out
    if p.n == 0:
        out.update(status=EMPTY_INPUT, knownness="KNOWN", unknowns=[], frontier=[])
        return out
    b, unknowns = known_basis(p)
    m = build_model(p, b, ablate_lower_conjunction=ablate_lower_conjunction)
    out["model_digest"] = m.digest()
    out["model_shape"] = list(m.A.shape)
    out["setup_s"] = time.perf_counter() - t_setup
    run = run_milp(p, m, time_limit=time_limit, node_limit=node_limit, milp_fn=milp_fn)
    out["solve_s"] = run["solver"]["elapsed_s"]
    t_val = time.perf_counter()
    run = _reconcile(raw, run)
    out["validation_s"] = time.perf_counter() - t_val
    out["solver"] = run["solver"]
    out["solver_selection"] = list(run["selection"]) if run["selection"] is not None else None
    out["check"] = run.get("check")
    out["reconciled"] = run.get("reconciled")
    status = run["status"]
    out["knownness"] = "CONDITIONAL" if unknowns else "KNOWN"
    out["unknowns"] = [_pub(u) for u in unknowns]
    if status == LIMIT_WITH_INCUMBENT:
        out["incumbent"] = list(run["selection"]) if run["selection"] is not None else None
    if status != OPTIMAL:
        out["status"] = status
        if with_frontier and unknowns and status == INFEASIBLE:
            out["frontier"] = frontier(raw, p, b, unknowns, None)
        return out
    v = run["check"]["objective_known"]
    optima = [run["selection"]]
    complete = None
    if enumerate_ties and not ablate_lower_conjunction and milp_fn is None:
        optima, v, complete = enumerate_optima(raw, p, b, m, v, max_optima=max_optima, time_limit=time_limit)
        if not optima:
            out["status"] = SOLVER_ERROR
            out["solver"]["message"] += " | tie enumeration lost the incumbent"
            return out
    base = tuple(sorted(baseline, key=lambda s: p.index[s])) if baseline is not None else None
    designated = base if base is not None and base in optima else optima[0]
    out["optima"] = [list(s) for s in optima]
    out["optima_complete"] = complete
    out["selection"] = list(designated)
    out["objective"] = checker.check(raw, designated)["objective_known"]
    out["status"] = OPTIMAL_NO_ACTION if len(designated) == 0 else OPTIMAL
    out["success"] = True
    if with_frontier and unknowns:
        out["frontier"] = frontier(raw, p, b, unknowns, v)
    else:
        out["frontier"] = []
    return out
