"""Feasibility for SX-11: weaken a contract, let the compiler generate it, ask the same calls."""
import copy
import sys
import time
from pathlib import Path

import yaml

C = "/home/user/quantum-l9/l9-semantic-compiler-engine"
W = Path("/root/.l9/gov-worktrees/skill-e2__SKILL-E4/skills/l9-architecture-expression")
sys.path.insert(0, C + "/src")
from l9_semantic_compiler.passes import python_behavior as pb  # noqa: E402

MOVED = {"lt": "le", "le": "lt", "gt": "ge", "ge": "gt"}


def generated(document):
    payload = pb.lower_python_behavior(
        document, function="run", product_ref="p", contract_ref="c", contract_digest="d"
    )
    space = {"__name__": "generated"}
    exec(compile(pb.render_python_behavior(payload), "generated", "exec"), space)
    return space["run"]


def weakened(document):
    for n, step in enumerate(document["steps"]):
        if "guard" not in step:
            continue
        made = copy.deepcopy(document)
        del made["steps"][n]
        yield f"step {n} dropped", made
        need = step["guard"]["require"]
        for k, part in enumerate([need, *need.get("args", [])]):
            if part.get("op") in MOVED:
                made = copy.deepcopy(document)
                at = made["steps"][n]["guard"]["require"]
                at = at if k == 0 else at["args"][k - 1]
                at["op"] = MOVED[at["op"]]
                yield f"step {n} {part['op']} to {at['op']}", made


def request(**changes):
    base = {"member": {"standing": "active"}, "days": 5, "rules": {"longest": 9}, "book": {"id": 1}}
    return {**base, **changes}


document = yaml.safe_load((W / "references/contract-examples/guarded-decision.yaml").read_text())
weak = [(request(), "allowed"), (request(member={"standing": "paused"}), "not_active"), (request(days=20), "too_long")]
full = [*weak, (request(days=9), "allowed"), (request(rules={}), "too_long")]
for name, calls in (("without the edge", weak), ("with the edge", full)):
    t = time.time()
    run = generated(document)
    assert all(run(request=r).outcome == want for r, want in calls)
    left = []
    for change, made in weakened(document):
        try:
            other = generated(made)
            noticed = any(other(request=r).outcome != want for r, want in calls)
        except Exception as exc:
            noticed = type(exc).__name__
        if not noticed:
            left.append(change)
    print(name, "not noticed:", left, f"{time.time() - t:.2f}s")
