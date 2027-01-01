import json
import sys
import time
from pathlib import Path

import yaml

sys.path[:0] = [str(Path(__file__).parents[1] / "e5dev/skills/l9-architecture-expression/scripts"), "/home/user/quantum-l9/l9-semantic-compiler-engine/src"]
import weakened_rules as W  # noqa: E402

E = Path("/root/.l9/gov-worktrees/skill-e2__SKILL-E4/skills/l9-architecture-expression/references/contract-examples")
c = W.Compiler()
docs = {n: yaml.safe_load((E / f"{n}.yaml").read_text()) for n in ("guarded-decision", "counted-window", "signal", "outbox-record")}


def case(i, surface, request, *wants):
    return {
        "id": i, "given": {"steps": []},
        "when": {"mode": "sequence", "steps": [{"id": "s", "operation": surface, "request": request}]},
        "expect": {"assertions": [
            {"id": str(n), "target": {"kind": "step", "ref": "s", "path": p}, "predicate": "equals", "operand": v}
            for n, (p, v) in enumerate(wants)]},
    }


def loan(**k):
    return {"member": {"standing": "active"}, "days": 5, "rules": {"longest": 9}, "book": {"id": 1}, **k}


g = "guarded-decision"
cases = [
    case("ok", g, loan(), ("outcome", "allowed")),
    case("paused", g, loan(member={"standing": "paused"}), ("outcome", "not_active")),
    case("long", g, loan(days=20), ("outcome", "too_long")),
]
t = time.time()
print(json.dumps(W.asked(c, docs, cases), indent=1)[:4500])
print(time.time() - t)
more = [*cases, case("edge", g, loan(days=9), ("outcome", "allowed"), ("value.allowed", True)),
        case("none", g, loan(rules={}), ("outcome", "too_long"), ("value.allowed", False)),
        case("p2", g, loan(member={"standing": "paused"}), ("value.allowed", False)),
        case("bad", g, {}, ("outcome", "invalid"), ("value.allowed", False))]
r = W.asked(c, {g: docs[g]}, more)
print(json.dumps(r["operations"][0]), r["every_change_was_noticed"])
big = more * 200
t = time.time()
W.asked(c, {g: docs[g]}, big)
print("1400 cases", time.time() - t)
