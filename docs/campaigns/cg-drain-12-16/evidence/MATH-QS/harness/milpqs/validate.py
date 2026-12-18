"""Input validation and canonicalisation. Runs before any solver call.

Input schema (a plain dict, e.g. loaded from JSON):

    {
      "utility_unit": "pts",
      "candidates": [
        {"id": "A",
         "utility": 5.0 | null | {"unknown": true, "interval": [lo|null, hi|null] | null},
         "utility_unit": "pts",            # optional; must equal top-level utility_unit
         "eligible": true | false | null,  # null = eligibility unknown
         "cost": {"<resource>": {"value": 3.0, "unit": "<resource unit>"}}}
      ],
      "interactions": [
        {"a": "A", "b": "B", "J": -4.0 | null | {"unknown": true, "interval": [...]},
         "unit": "pts"}                    # optional; must equal utility_unit
      ],
      "resources": [{"name": "budget", "unit": "usd", "limit": 10.0}],
      "cardinality": {"min": 0, "max": 3}, # optional; default 0..n
      "exclusions": [["A", "B"]],          # at most one of each group
      "prerequisites": [{"item": "C", "requires": "A"}],   # x_C <= x_A
      "forced": ["A"]                      # x_A = 1 (mandatory)
    }

Missing evidence is explicit: a ``null`` (or ``{"unknown": true}``) utility,
interaction or eligibility is UNKNOWN and is never read as zero. An absent key
is rejected (MISSING_FIELD), so "forgot to send it" cannot become "known 0".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


class InputError(ValueError):
    """Rejected input. ``code`` is a stable machine-readable reason."""

    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Unknown:
    """Missing evidence. ``lo``/``hi`` are None when that side is unbounded."""

    lo: float | None = None
    hi: float | None = None

    @property
    def bounded(self) -> bool:
        return self.lo is not None and self.hi is not None


@dataclass
class Problem:
    """Canonical problem: candidates sorted by id; every index refers to ``ids``."""

    ids: tuple
    utility: list            # float | Unknown, per candidate
    eligible: list           # True | False | None, per candidate
    resources: tuple         # sorted resource names
    resource_units: tuple
    limits: list             # float per resource
    cost: list               # cost[r][i] float
    pairs: list              # sorted list of (i, j, J: float | Unknown) with i < j
    card_min: int
    card_max: int
    exclusions: list         # sorted list of sorted index tuples
    prereqs: list            # sorted list of (i, j): x_i <= x_j
    forced: list             # sorted indices
    utility_unit: str
    index: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.ids)


def _num(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError("NOT_A_NUMBER", f"{where}: {value!r}")
    f = float(value)
    if math.isnan(f):
        raise InputError("NAN", where)
    if math.isinf(f):
        raise InputError("INFINITE", f"{where} (use null for an unbounded interval side)")
    return f


def _maybe_unknown(value: Any, where: str) -> float | Unknown:
    if value is None:
        return Unknown()
    if isinstance(value, dict):
        if value.get("unknown") is not True or set(value) - {"unknown", "interval"}:
            raise InputError("BAD_UNKNOWN", f"{where}: {value!r}")
        iv = value.get("interval")
        if iv is None:
            return Unknown()
        if not isinstance(iv, (list, tuple)) or len(iv) != 2:
            raise InputError("BAD_INTERVAL", f"{where}: {iv!r}")
        lo = None if iv[0] is None else _num(iv[0], f"{where}.interval[0]")
        hi = None if iv[1] is None else _num(iv[1], f"{where}.interval[1]")
        if lo is not None and hi is not None and lo > hi:
            raise InputError("BAD_INTERVAL", f"{where}: lo > hi")
        return Unknown(lo, hi)
    return _num(value, where)


def _check_id(value: Any, where: str):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise InputError("BAD_ID", f"{where}: {value!r}")
    return value


def _require(d: dict, key: str, where: str):
    if not isinstance(d, dict):
        raise InputError("NOT_AN_OBJECT", where)
    if key not in d:
        raise InputError("MISSING_FIELD", f"{where}.{key}")
    return d[key]


def validate(raw: dict) -> Problem:
    """Validate ``raw`` and return the canonical Problem, or raise InputError."""
    if not isinstance(raw, dict):
        raise InputError("NOT_AN_OBJECT", "input")
    unit = _require(raw, "utility_unit", "input")
    if not isinstance(unit, str) or not unit:
        raise InputError("BAD_UNIT", "utility_unit")
    cands = _require(raw, "candidates", "input")
    if not isinstance(cands, list):
        raise InputError("NOT_A_LIST", "candidates")

    # resources
    res_raw = raw.get("resources", [])
    if not isinstance(res_raw, list):
        raise InputError("NOT_A_LIST", "resources")
    res_unit: dict[str, str] = {}
    res_limit: dict[str, float] = {}
    for k, r in enumerate(res_raw):
        name = _require(r, "name", f"resources[{k}]")
        if not isinstance(name, str) or not name:
            raise InputError("BAD_ID", f"resources[{k}].name")
        if name in res_unit:
            raise InputError("DUPLICATE_RESOURCE", name)
        ru = _require(r, "unit", f"resources[{k}]")
        if not isinstance(ru, str) or not ru:
            raise InputError("BAD_UNIT", f"resources[{k}].unit")
        lim = _num(_require(r, "limit", f"resources[{k}]"), f"resources[{k}].limit")
        if lim < 0:
            raise InputError("NEGATIVE_LIMIT", name)
        res_unit[name] = ru
        res_limit[name] = lim
    rnames = tuple(sorted(res_unit))

    # candidates
    seen: dict = {}
    id_types = set()
    for k, c in enumerate(cands):
        cid = _check_id(_require(c, "id", f"candidates[{k}]"), f"candidates[{k}].id")
        id_types.add(type(cid))
        if cid in seen:
            raise InputError("DUPLICATE_ID", repr(cid))
        seen[cid] = c
    if len(id_types) > 1:
        raise InputError("MIXED_ID_TYPES", "ids must be all int or all str")
    ids = tuple(sorted(seen))
    index = {cid: i for i, cid in enumerate(ids)}

    utility, eligible = [], []
    cost = [[0.0] * len(ids) for _ in rnames]
    for i, cid in enumerate(ids):
        c = seen[cid]
        where = f"candidate {cid!r}"
        cu = c.get("utility_unit", unit)
        if cu != unit:
            raise InputError("BAD_UNIT", f"{where}: utility_unit {cu!r} != {unit!r}")
        utility.append(_maybe_unknown(_require(c, "utility", where), f"{where}.utility"))
        el = _require(c, "eligible", where)
        if el is not None and not isinstance(el, bool):
            raise InputError("BAD_ELIGIBILITY", f"{where}: {el!r}")
        eligible.append(el)
        cc = c.get("cost", {})
        if not isinstance(cc, dict):
            raise InputError("NOT_AN_OBJECT", f"{where}.cost")
        for rname in cc:
            if rname not in res_unit:
                raise InputError("DANGLING_REFERENCE", f"{where}.cost: unknown resource {rname!r}")
        for r, rname in enumerate(rnames):
            if rname not in cc:
                raise InputError("MISSING_COST", f"{where}: no cost for {rname!r}")
            entry = cc[rname]
            v = _num(_require(entry, "value", f"{where}.cost.{rname}"), f"{where}.cost.{rname}")
            u = _require(entry, "unit", f"{where}.cost.{rname}")
            if u != res_unit[rname]:
                raise InputError("BAD_UNIT", f"{where}.cost.{rname}: {u!r} != {res_unit[rname]!r}")
            if v < 0:
                raise InputError("NEGATIVE_COST", f"{where}.cost.{rname}")
            cost[r][i] = v

    def ref(value, where):
        _check_id(value, where)
        if value not in index:
            raise InputError("DANGLING_REFERENCE", f"{where}: {value!r}")
        return index[value]

    # interactions
    pairs: dict[tuple, Any] = {}
    inter = raw.get("interactions", [])
    if not isinstance(inter, list):
        raise InputError("NOT_A_LIST", "interactions")
    for k, p in enumerate(inter):
        where = f"interactions[{k}]"
        a = ref(_require(p, "a", where), f"{where}.a")
        b = ref(_require(p, "b", where), f"{where}.b")
        if a == b:
            raise InputError("SELF_PAIR", where)
        pu = p.get("unit", unit)
        if pu != unit:
            raise InputError("BAD_UNIT", f"{where}: {pu!r} != {unit!r}")
        J = _maybe_unknown(_require(p, "J", where), f"{where}.J")
        key = (min(a, b), max(a, b))
        if key in pairs:
            if pairs[key] != J:
                raise InputError("DUPLICATE_PAIR_CONTRADICTORY", f"{where}: {ids[key[0]]!r}-{ids[key[1]]!r}")
            raise InputError("DUPLICATE_PAIR", f"{where}: {ids[key[0]]!r}-{ids[key[1]]!r}")
        pairs[key] = J

    # cardinality
    card = raw.get("cardinality", {})
    if not isinstance(card, dict):
        raise InputError("NOT_AN_OBJECT", "cardinality")
    cmin = card.get("min", 0)
    cmax = card.get("max", len(ids))
    for name, v in (("min", cmin), ("max", cmax)):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise InputError("BAD_CARDINALITY", f"{name}={v!r}")
    if cmin > cmax:
        raise InputError("BAD_CARDINALITY", f"min {cmin} > max {cmax}")

    # exclusions
    excl = set()
    for k, g in enumerate(raw.get("exclusions", [])):
        if not isinstance(g, list) or len(g) < 2:
            raise InputError("BAD_EXCLUSION", f"exclusions[{k}]")
        idx = [ref(x, f"exclusions[{k}]") for x in g]
        if len(set(idx)) != len(idx):
            raise InputError("DUPLICATE_REFERENCE", f"exclusions[{k}]")
        t = tuple(sorted(idx))
        if t in excl:
            raise InputError("DUPLICATE_REFERENCE", f"exclusions[{k}] repeats a group")
        excl.add(t)

    # prerequisites
    pre = set()
    for k, p in enumerate(raw.get("prerequisites", [])):
        i = ref(_require(p, "item", f"prerequisites[{k}]"), f"prerequisites[{k}].item")
        j = ref(_require(p, "requires", f"prerequisites[{k}]"), f"prerequisites[{k}].requires")
        if i == j:
            raise InputError("SELF_PREREQUISITE", f"prerequisites[{k}]")
        if (i, j) in pre:
            raise InputError("DUPLICATE_REFERENCE", f"prerequisites[{k}]")
        pre.add((i, j))

    # forced
    forced = []
    for k, f in enumerate(raw.get("forced", [])):
        i = ref(f, f"forced[{k}]")
        if i in forced:
            raise InputError("DUPLICATE_REFERENCE", f"forced[{k}]")
        forced.append(i)

    return Problem(
        ids=ids,
        utility=utility,
        eligible=eligible,
        resources=rnames,
        resource_units=tuple(res_unit[r] for r in rnames),
        limits=[res_limit[r] for r in rnames],
        cost=cost,
        pairs=sorted((a, b, J) for (a, b), J in pairs.items()),
        card_min=cmin,
        card_max=cmax,
        exclusions=sorted(excl),
        prereqs=sorted(pre),
        forced=sorted(forced),
        utility_unit=unit,
        index=index,
    )
