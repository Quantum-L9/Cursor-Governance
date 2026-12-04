import collections
import json
import os
import sys

import yaml

pack, arch = sys.argv[1], sys.argv[2]
v2 = os.path.join(arch, "v2/cto-constellation-campaign")
v3 = os.path.join(arch, "v3/CTO-Meta-TOP-Residual")
L = lambda p: yaml.safe_load(open(p))

camp = L(os.path.join(pack, "planning/residual-campaign.yaml"))
graph = json.load(open(os.path.join(pack, "planning/task-graph.json")))
disp = L(os.path.join(pack, "planning/predecessor-disposition.yaml"))
trace = L(os.path.join(pack, "planning/trace-register.yaml"))
ledger = L(os.path.join(pack, "verification/acceptance-ledger.yaml"))
closeout = L(os.path.join(pack, "planning/closeout-template.yaml"))
camp3 = L(os.path.join(v3, "planning/residual-campaign.yaml"))
ledger3 = L(os.path.join(v3, "verification/acceptance-ledger.yaml"))
disp3 = L(os.path.join(v3, "planning/predecessor-disposition.yaml"))
graph3 = json.load(open(os.path.join(v3, "planning/task-graph.json")))
v2m = L(os.path.join(v2, "verification/acceptance-matrix.yaml"))
v2x = L(os.path.join(v2, "planning/04-task-acceptance-crosswalk.yaml"))
v2c = L(os.path.join(v2, "planning/campaign.yaml"))

tasks = {t["id"]: t for t in camp["tasks"]}
print("== TASKS", len(tasks), "ids", list(tasks))
st = collections.Counter(t["status"] for t in tasks.values())
print("status counts", dict(st))
parked = {k for k, t in tasks.items() if t["status"] == "PARKED_OPERATOR_DEFERRED"}
active = set(tasks) - parked
print("active", len(active), "parked", sorted(parked))

# graph consistency
gnodes = {n["id"]: n for n in graph["nodes"]}
print("graph nodes == yaml tasks:", set(gnodes) == set(tasks))
for k in tasks:
    if k in gnodes:
        for f in ("owner", "scope", "status"):
            if gnodes[k][f] != tasks[k][f]:
                print("  NODE FIELD MISMATCH", k, f, gnodes[k][f], tasks[k][f])
gedges = {(e["source"], e["target"]) for e in graph["edges"]}
yedges = {(k, d) for k, t in tasks.items() for d in t["depends_on"]}
print(
    "edges graph",
    len(gedges),
    "yaml",
    len(yedges),
    "equal",
    gedges == yedges,
    "only_graph",
    gedges - yedges,
    "only_yaml",
    yedges - gedges,
)
print("nodes index 17/21:", graph["nodes"][17]["id"], graph["nodes"][21]["id"])
print(
    "scope_lock equal across graph/campaign/closeout:",
    graph["scope_lock"] == camp["operator_scope_lock"] == closeout["scope_lock"],
)
# dangling deps
for k, d in yedges:
    if d not in tasks:
        print("  DANGLING DEP", k, d)
# acyclic
indeg = {k: 0 for k in tasks}
adj = collections.defaultdict(list)
for s, t in yedges:
    indeg[s] += 1
    adj[t].append(s)
q = [k for k in tasks if indeg[k] == 0]
order = []
while q:
    n = q.pop(0)
    order.append(n)
    for m in adj[n]:
        indeg[m] -= 1
        if indeg[m] == 0:
            q.append(m)
print("acyclic", len(order) == len(tasks), "topo", order)


# active->parked (direct and transitive)
def closure(k):
    seen = set()
    st_ = list(tasks[k]["depends_on"])
    while st_:
        x = st_.pop()
        if x in seen:
            continue
        seen.add(x)
        st_ += tasks[x]["depends_on"]
    return seen


for k in sorted(active):
    bad = closure(k) & parked
    if bad:
        print("  ACTIVE->PARKED", k, bad)
print("active->parked check done")
# redundant (transitively implied) edges
for k, t in tasks.items():
    for d in t["depends_on"]:
        others = [o for o in t["depends_on"] if o != d]
        if any(d in closure(o) or d == o for o in others):
            print("  REDUNDANT EDGE", k, "->", d)
# downstream of each task
rev = collections.defaultdict(set)
for s, t in yedges:
    rev[t].add(s)


def down(k):
    seen = set()
    st_ = list(rev[k])
    while st_:
        x = st_.pop()
        if x in seen:
            continue
        seen.add(x)
        st_ += list(rev[x])
    return seen


for k in ("T6", "H-DRIFT", "T3", "T1a", "M1", "H-MEM-AGREE"):
    print("  downstream of", k, sorted(down(k)))
print("  closure of R0", sorted(closure("R0")))

# ledger
cases = {c["id"]: c for c in ledger["cases"]}
print("== LEDGER cases", len(ledger["cases"]), "unique", len(cases))
print("status counts", dict(collections.Counter(c["status"] for c in cases.values())))
print(
    "execution_scope counts",
    dict(collections.Counter(c.get("execution_scope") for c in cases.values())),
)
print("phase counts", dict(sorted(collections.Counter(c["phase"] for c in cases.values()).items())))
fully_parked = sorted(
    k
    for k, c in cases.items()
    if c.get("execution_scope") not in ("ACTIVE_MANUAL", "MANUAL_SUBCLAIMS_ONLY")
)
print("non-active scope cases", fully_parked)
# route tasks only parked?
for k, c in sorted(cases.items()):
    rts = set(c.get("route_tasks", []))
    if not rts:
        print("  NO ROUTE", k)
    for r in rts:
        if r not in tasks:
            print("  UNKNOWN ROUTE", k, r)
    if (
        rts
        and rts <= parked
        and c.get("execution_scope") in ("ACTIVE_MANUAL", "MANUAL_SUBCLAIMS_ONLY")
    ):
        print("  ACTIVE-SCOPE CASE ROUTED ONLY TO PARKED", k, rts, c.get("execution_scope"))
    if rts & active and c.get("execution_scope") not in ("ACTIVE_MANUAL", "MANUAL_SUBCLAIMS_ONLY"):
        print(
            "  PARKED-SCOPE CASE WITH ACTIVE ROUTE",
            k,
            sorted(rts & active),
            c.get("execution_scope"),
        )
# bidirectional
t2c = {k: set(t.get("acceptance_cases", [])) for k, t in tasks.items()}
c2t = {k: set(c.get("route_tasks", [])) for k, c in cases.items()}
mis = 0
for t, cs in t2c.items():
    for c in cs:
        if c not in cases:
            print("  TASK->MISSING CASE", t, c)
            mis += 1
        elif t not in c2t[c]:
            print("  TASK lists case but case does not route back", t, c)
            mis += 1
for c, ts in c2t.items():
    for t in ts:
        if t in t2c and c not in t2c[t]:
            print("  CASE routes to task that does not list it", c, t)
            mis += 1
print("bidirectional mismatches", mis)
uncovered = [c for c in cases if not any(c in cs for cs in t2c.values())]
print("cases not in any task acceptance list", uncovered)
only_parked_tasks = [c for c in cases if {t for t, cs in t2c.items() if c in cs} <= parked]
print("cases listed only by parked tasks", sorted(only_parked_tasks))

# V2 vs V4 case content
v2cases = {c["id"]: c for c in v2m["cases"]}
print("== V2 cases", len(v2cases))
print("V2 ids missing in V4", sorted(set(v2cases) - set(cases)))
for k, c in v2cases.items():
    if k in cases:
        for f in ("phase", "scenario", "expected", "findings"):
            if c.get(f) != cases[k].get(f):
                print("  V2->V4 CHANGED", k, f)
v3cases = {c["id"]: c for c in ledger3["cases"]}
print(
    "V3 cases",
    len(v3cases),
    "missing in V4",
    sorted(set(v3cases) - set(cases)),
    "new in V4",
    sorted(set(cases) - set(v3cases)),
)
for k, c in v3cases.items():
    if k in cases:
        for f in ("phase", "scenario", "expected", "findings", "status"):
            if c.get(f) != cases[k].get(f):
                print("  V3->V4 CHANGED", k, f)
        if set(c.get("route_tasks", [])) != set(cases[k].get("route_tasks", [])):
            print(
                "  V3->V4 ROUTE CHANGED", k, c.get("route_tasks"), "->", cases[k].get("route_tasks")
            )
v2phase = {p["id"]: set(p["acceptance_cases"]) for p in v2c["phases"]}
for p, cs in v2phase.items():
    for c in cs:
        if c in cases and cases[c]["phase"] != p:
            print("  phase drift", c)

# work units
wu = disp["work_units"]
print(
    "== WORK UNITS V4",
    len(wu),
    "V2 crosswalk",
    len(v2x["work_units"]),
    "V3",
    len(disp3["work_units"]),
)
print("missing vs V2", set(v2x["work_units"]) - set(wu), "extra", set(wu) - set(v2x["work_units"]))
for k, cs in v2x["work_units"].items():
    if k in wu and list(cs) != list(wu[k]["original_cases"]):
        print("  WU CASE LIST CHANGED", k, cs, wu[k]["original_cases"])
for k, w in wu.items():
    for r in w["residual_tasks"]:
        if r not in tasks:
            print("  WU unknown task", k, r)
    if set(w["residual_tasks"]) <= parked and w["status"] != "PARKED_OPERATOR_DEFERRED":
        print("  WU only parked tasks but status", k, w["status"])
    if w["status"] == "PARKED_OPERATOR_DEFERRED" and set(w["residual_tasks"]) & active:
        print(
            "  PARKED WU with active residual tasks", k, sorted(set(w["residual_tasks"]) & active)
        )
    if (
        set(w["residual_tasks"]) & parked
        and w["status"] != "PARKED_OPERATOR_DEFERRED"
        and "execution_scope" not in w
    ):
        print("  WU routes to parked task without MIXED marking", k, w["residual_tasks"])
    # case-task alignment: each original case routed to at least one of WU's residual tasks?
    for c in w["original_cases"]:
        if c in cases and not (set(cases[c]["route_tasks"]) & set(w["residual_tasks"])):
            print(
                "  WU case not routed to any WU residual task",
                k,
                c,
                "case routes",
                cases[c]["route_tasks"],
                "wu tasks",
                w["residual_tasks"],
            )
for k in wu:
    if k in disp3["work_units"]:
        a, b = disp3["work_units"][k], wu[k]
        if a["status"] != b["status"] or a["residual_tasks"] != b["residual_tasks"]:
            print(
                "  V3->V4 WU change",
                k,
                a["status"],
                a["residual_tasks"],
                "->",
                b["status"],
                b["residual_tasks"],
            )
print("WU status counts", dict(collections.Counter(w["status"] for w in wu.values())))
# every V2 case covered by some WU?
allwu = set(c for w in wu.values() for c in w["original_cases"])
print("V2 cases not in any WU", sorted(set(v2cases) - allwu))

# V3 tasks vs V4
t3 = {t["id"]: t for t in camp3["tasks"]}
print("== V3 tasks", len(t3), "missing in V4", set(t3) - set(tasks), "new", set(tasks) - set(t3))
for k in t3:
    if k in tasks:
        a, b = t3[k], tasks[k]
        for f in ("depends_on", "acceptance_cases", "findings", "status", "scope"):
            if a.get(f) != b.get(f):
                print("  V3->V4 TASK", k, f, a.get(f), "->", b.get(f))

# trace register
print("== TRACE")
print("O keys", sorted(trace["operator_intent"]))
for o, ts in trace["operator_intent"].items():
    act = [t for t in ts if t in active]
    print(" ", o, "tasks", ts, "active", act)
    for t in ts:
        if t not in tasks:
            print("   UNKNOWN", t)
print(
    "F keys",
    len(trace["original_findings"]),
    "U keys",
    len(trace["unknowns"]),
    "G keys",
    len(trace["residual_findings"]),
)
for grp in ("original_findings", "unknowns", "residual_findings"):
    for k, v in trace[grp].items():
        ts = v["route_tasks"]
        if not set(ts) & active:
            print("  ", grp, k, "ONLY PARKED ROUTES", ts)
        pr = set(v.get("parked_routes", []))
        if pr != set(ts) & parked:
            print("  ", grp, k, "parked_routes mismatch", pr, set(ts) & parked)
# G finding vs task findings
for g, v in trace["residual_findings"].items():
    rt = set(v["route_tasks"])
    tf = {k for k, t in tasks.items() if g in t.get("findings", [])}
    if rt != tf:
        print("  G route vs task.findings mismatch", g, "trace", sorted(rt), "tasks", sorted(tf))
    for c in v["acceptance_cases"]:
        if c not in cases:
            print("  G case missing", g, c)
        else:
            if not set(cases[c]["route_tasks"]) & rt:
                print("  G case not routed to any G task", g, c, cases[c]["route_tasks"])
# F findings: cases with F in findings vs trace
for f, v in trace["original_findings"].items():
    fc = {k for k, c in cases.items() if f in c.get("findings", [])}
    rt = {t for c in fc for t in cases[c]["route_tasks"]}
    missing = rt - set(v["route_tasks"])
    if missing:
        print("  F", f, "cases route to tasks not in trace route:", sorted(missing))
# X cases findings
for k, c in sorted(cases.items()):
    if k.startswith("X"):
        print("  X", k, c["findings"], c["route_tasks"], c.get("execution_scope"))
# closeout coverage
print(
    "closeout tasks == tasks",
    set(closeout["task_outcomes"]) == set(tasks),
    "closeout G == trace G",
    set(closeout["finding_outcomes"]) == set(trace["residual_findings"]),
)
json.dump(
    {
        "cases": {
            k: {
                "phase": c["phase"],
                "route_tasks": c["route_tasks"],
                "scope": c.get("execution_scope"),
                "findings": c["findings"],
                "scenario": c["scenario"],
            }
            for k, c in cases.items()
        },
        "wu": wu,
        "t2c": {k: sorted(v) for k, v in t2c.items()},
    },
    open(os.path.join(arch, "model.json"), "w"),
    indent=1,
)
