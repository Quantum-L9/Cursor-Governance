"""Generate V5 planning data (task graph, campaign plan, acceptance matrix) and self-check it.

Usage: python -I gen_v5.py <v4_pack_root> <out_v5_dir>
Inputs are read as data only. Exits non-zero on any structural contradiction.
"""

import json
import sys
from pathlib import Path

import yaml

V4 = Path(sys.argv[1])
OUT = Path(sys.argv[2])
(OUT / "planning").mkdir(parents=True, exist_ok=True)
(OUT / "verification").mkdir(parents=True, exist_ok=True)

v4plan = yaml.safe_load((V4 / "planning/residual-campaign.yaml").read_text())
ledger = yaml.safe_load((V4 / "verification/acceptance-ledger.yaml").read_text())
cases_v4 = ledger["cases"] if isinstance(ledger, dict) and "cases" in ledger else ledger
if isinstance(cases_v4, dict):
    cases_v4 = [dict(id=k, **v) for k, v in cases_v4.items()]
v4_case_ids = [c["id"] for c in cases_v4]
v4_tasks = {t["id"]: t for t in v4plan["tasks"]}

R = "READY_FOR_EXECUTION"
W = "WAITING_PREDECESSOR"
BOD = "BLOCKED_OPERATOR_DECISION"
BEO = "BLOCKED_EXTERNAL_OWNER"
P = "PARKED_OPERATOR_DEFERRED"

# id: (title, owner, repo, scope, status, depends_on, findings, gating_decisions, v4_predecessor, wave)
T = {
    "A0": (
        "Pin authority, revisions, discovery and baselines",
        "CTO",
        "-",
        "read_only",
        "COMPLETE",
        [],
        ["G01", "G05", "G09", "G10", "G11", "G12"],
        [],
        ["A0"],
        0,
    ),
    "A1": (
        "Record operator decisions OD-01..OD-12 (bound owner decisions in DECISIONS.yaml are not re-asked)",
        "Operator",
        "-",
        "operator_decision",
        BOD,
        ["A0"],
        [],
        ["OD-01", "OD-05", "OD-06", "OD-07"],
        ["A0"],
        1,
    ),
    "T6": (
        "O10 boundary baseline (X25 before-state) and disabled-ingress verification",
        "CTO",
        "Meta+TOP",
        "read_only",
        "COMPLETE",
        ["A0"],
        ["G09", "G11"],
        [],
        ["T6"],
        0,
    ),
    "M2": (
        "Verified tracked-coverage binding through the real CLI; commit-tree observation; no false complete",
        "Meta",
        "Quantum-L9/l9-meta-injector",
        "producer_candidate",
        R,
        ["A0"],
        ["G01", "G06", "G11"],
        ["OD-01"],
        ["M2"],
        1,
    ),
    "M1": (
        "Carrier census on isolated sample repo; diagnose tracked-check failure on Meta self",
        "Meta",
        "Quantum-L9/l9-meta-injector",
        "producer_candidate",
        R,
        ["A0"],
        ["G11", "G01"],
        ["OD-01"],
        ["M1"],
        1,
    ),
    "M3a": (
        "Candidate artifact identity (commit + npm pack digest), dist parity, Node 20/22 build proof",
        "Meta",
        "Quantum-L9/l9-meta-injector",
        "evidence_only",
        W,
        ["M2", "M1"],
        ["G04", "G10"],
        [],
        ["M3a"],
        2,
    ),
    "T3": (
        "Conform plan 1.1.0 to accepted ADR-0041; reject duplicate/invalid scope evidence",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        R,
        ["A0"],
        ["G03", "G05"],
        ["OD-01", "OD-02"],
        ["T3", "T4"],
        1,
    ),
    "T5": (
        "Public blast-radius entrypoint over compiled topology; independent oracle A..E,X,U",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        R,
        ["A0"],
        ["G08"],
        ["OD-01"],
        ["T5"],
        1,
    ),
    "T1a": (
        "Pin exact meta_ref, Node >=22.13 toolchain, fail-closed token guard in native compile workflows",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        R,
        ["A0"],
        ["G04"],
        ["OD-01"],
        ["T1a"],
        1,
    ),
    "T7": (
        "Lossless per-evidence source lineage (repository id + evidence/packet id) in lowering",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        W,
        ["T3"],
        ["G06"],
        ["OD-01"],
        ["T2"],
        2,
    ),
    "T8": (
        "Plan identity semantics under published_at (replay vs rebuild)",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        BOD,
        ["T3", "A1"],
        ["G07"],
        ["OD-03"],
        ["T4"],
        2,
    ),
    "T2": (
        "Coverage domain into Topology Packet 1.2.0; consumer re-verifies binding; ordinary CLI emits scope observations",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        W,
        ["M2", "T3", "T7", "T5", "T8"],
        ["G01", "G02", "G06"],
        [],
        ["T2", "T4"],
        3,
    ),
    "T1b": (
        "Supported immutable compile proven against Meta candidate (CI per OD-04a or operator-run local per OD-04b)",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "producer_candidate",
        W,
        ["T1a", "M3a", "A1"],
        ["G04"],
        ["OD-04"],
        ["T1b"],
        3,
    ),
    "M3b": (
        "Integrated candidate conformance on exact Meta+TOP pair",
        "Meta + TOP",
        "Meta+TOP",
        "producer_candidate",
        W,
        ["M3a", "T2", "T1b"],
        ["G01", "G04", "G05", "G10"],
        [],
        ["M3b"],
        4,
    ),
    "H-MEM-AGREE": (
        "Memory owner agrees consumer semantics (ADR-0041 gates in Memory, plan hash recompute, legacy policy, selector, occurrence, fence)",
        "Memory owner (unnamed; OD-06)",
        "Quantum-L9/l9-graphiti-memory",
        "external_owner_decision",
        BEO,
        ["A0", "A1"],
        ["G05", "G07", "G03"],
        ["OD-06"],
        ["H-MEM-AGREE"],
        1,
    ),
    "H-MEM-REVIEW": (
        "Memory owner reviews the actual ADR-0041-conformant 1.1.0 plan envelope",
        "Memory owner",
        "Quantum-L9/l9-graphiti-memory",
        "external_owner_decision",
        W,
        ["H-MEM-AGREE", "T2", "T8"],
        ["G05"],
        [],
        ["H-MEM-AGREE"],
        4,
    ),
    "H-MEM": (
        "Memory implements 1.1.0 reader, retirement gates, typed selector, revision fence, restore occurrence",
        "Memory owner",
        "Quantum-L9/l9-graphiti-memory",
        "external_owner_execution",
        BEO,
        ["H-MEM-AGREE"],
        ["G03", "G05", "G07", "G08", "G10"],
        ["OD-06"],
        ["H-MEM", "T3", "T4"],
        2,
    ),
    "H-ENV": (
        "Provision isolated Neo4j/Graphiti + candidate Memory test stack from Memory fixtures for S0-S7; C1 untouched (owner P3-TARGET)",
        "CTO + Memory owner",
        "-",
        "external_owner_execution",
        W,
        ["A1"],
        ["G10"],
        [],
        [],
        2,
    ),
    "H-MEM-REL": (
        "Release compatible Memory reader; fix Release-container carrier smoke; read back deployed build identity",
        "Memory owner",
        "Quantum-L9/l9-graphiti-memory",
        "external_owner_execution",
        W,
        ["H-MEM", "H-MEM-REVIEW"],
        ["G05", "G10"],
        [],
        [],
        5,
    ),
    "Q1": (
        "Manual candidate qualification S0-S7 with independent oracle",
        "CTO + Memory owner",
        "Meta+TOP+Memory",
        "external_owner_execution",
        W,
        ["M3b", "T2", "T5", "H-MEM", "H-MEM-REVIEW", "H-ENV"],
        ["G01", "G02", "G03", "G05", "G06", "G07", "G08", "G10"],
        [],
        ["Q1"],
        5,
    ),
    "H-GRAPH": (
        "TOP-owned typed blast-radius view over Memory-served records equals the independent oracle (owner VIEW-OWNER; Memory adds only what a typed query provably needs)",
        "TOP + Memory owner (serves records)",
        "Quantum-L9/l9-constellation-topology",
        "external_owner_execution",
        W,
        ["Q1", "T5"],
        ["G08"],
        [],
        ["H-GRAPH"],
        6,
    ),
    "H-DRIFT-D": (
        "P5 drift gate decision: bounded gate scope or explicit deferral",
        "Operator",
        "-",
        "operator_decision",
        BOD,
        ["A1"],
        ["G12"],
        ["OD-07"],
        ["H-DRIFT"],
        1,
    ),
    "H-DRIFT": (
        "P5 bounded drift witness (or recorded deferral)",
        "Per OD-07 owner",
        "per OD-07",
        "external_owner_decision",
        W,
        ["H-DRIFT-D", "H-GRAPH"],
        ["G12"],
        ["OD-07"],
        ["H-DRIFT"],
        7,
    ),
    "R0": (
        "Freeze and release permission",
        "Operator + producer owners",
        "-",
        "operator_decision",
        W,
        ["M3b", "T1b", "Q1", "H-GRAPH", "H-DRIFT", "T6", "H-MEM-REL"],
        ["G05", "G08", "G10", "G12"],
        ["OD-09", "OD-10"],
        ["R0"],
        8,
    ),
    "R1": (
        "Release in order: Memory reader -> Meta -> TOP (exact meta_ref); installed replay S0-S7",
        "Release owners",
        "Meta+TOP",
        "producer_release",
        W,
        ["R0"],
        ["G04", "G05", "G08", "G10"],
        ["OD-09"],
        ["R1"],
        9,
    ),
    "R2": (
        "Terminal manual closeout and O10 non-expansion proof",
        "CTO",
        "-",
        "handoff",
        W,
        ["R1"],
        ["G10", "G11"],
        [],
        ["R2"],
        10,
    ),
    "H-GH-BIND": (
        "Resolve strategic-planner consumer binding coordinates in .github",
        ".github owner",
        "Quantum-L9/.github",
        "external_owner_execution",
        BEO,
        ["A0"],
        [],
        [],
        [],
        1,
    ),
    "H-GOV-HOOK": (
        "Fix coding-agent binding gate Bash read classifier",
        "Cursor-Governance owner",
        "Quantum-L9/Cursor-Governance",
        "external_owner_execution",
        BEO,
        ["A0"],
        [],
        [],
        [],
        1,
    ),
    "T4": (
        "SUPERSEDED: previous-accepted-vector wiring into planner contradicts accepted ADR-0041 s1",
        "TOP",
        "Quantum-L9/l9-constellation-topology",
        "superseded",
        "SUPERSEDED",
        [],
        ["G02", "G05", "G07"],
        [],
        ["T4"],
        None,
    ),
    "H-CTRL": (
        "Future-only Model B owner/control plane",
        "CTO/platform owner",
        "-",
        "future_only",
        P,
        ["A0"],
        ["G09"],
        [],
        ["H-CTRL"],
        None,
    ),
    "H-CI": (
        "Future-only central CI and fleet",
        "Core/SDK/publisher owner",
        "-",
        "future_only",
        P,
        ["R2", "T6", "H-CTRL"],
        ["G09", "G11", "G12"],
        [],
        ["H-CI"],
        None,
    ),
}

# Case routing: start from V4, then apply V5 corrections.
v4_route = {}
for c in cases_v4:
    v4_route[c["id"]] = list(c.get("route_tasks", []))
remap = {"T4": ["T2", "H-MEM"], "T3": ["T3", "H-MEM"]}
route = {}
for cid, tasks in v4_route.items():
    new = []
    for t in tasks:
        for n in remap.get(t, [t]):
            if n not in new:
                new.append(n)
    route[cid] = new
# Explicit corrections from the V5 audit.
route["A03"] = [
    "T6",
    "H-CTRL",
]  # manual subclaim: automatic ingress stays disabled; owner discovery parked
route["A04"] = ["M1", "H-CI"]  # manual subclaim: isolated sample census only; fleet parked
route["X22"] = ["T6", "H-CTRL"]
# Trace-register drift: route each case to at least one task carrying its G finding.
for cid, extra in (("X07", "T3"), ("X13", "T7"), ("M09", "H-DRIFT"), ("X14", "T2")):
    if extra not in route[cid]:
        route[cid].append(extra)
SUBCLAIMS = {
    "A03": [
        "A03.m1 automatic ingress disabled at pinned TOP head (l9-ingress.yml gate) and no new controller/secret",
        "A03.m2 manual direct compile independent of Model B",
    ],
    "A04": [
        "A04.m1 approved isolated sample repo carrier census with exact head and policy",
        "A04.m2 one metadata writer on the sample; no fleet write",
    ],
    "A05": [
        "A05.m1 ADR-0041 retained absence guard and owner boundaries (T3 conformance)",
        "A05.m2 Memory owner accepts exact consumer seam before mutation (H-MEM-AGREE)",
        "A05.m3 no duplicate lifecycle/scheduler introduced (T6/R2 diff)",
    ],
    "L17": [
        "L17.m1 interrupted manual apply resumes/replays without duplicate or stale resurrection (Q1 S6)",
        "L17.m2 lost-callback/controller recovery: parked with H-CTRL",
    ],
    "Z02": [
        "Z02.m1 exact released artifacts and versions read back",
        "Z02.m2 installed-pair S0-S7 replay against released Memory reader",
        "Z02.m3 rollback = forward patch release rehearsed; no tag move; deployment portion only as separately authorized",
    ],
    "Z03": [
        "Z03.m1 O01-O10/F01-F20/U01-U10/G01-G12 closure register with evidence or explicit blocked/parked scope",
        "Z03.m2 all 98+ cases dispositioned; no silent deferral",
    ],
    "X22": [
        "X22.m1 automatic ingress disabled; workflow_dispatch isolated (T6)",
        "X22.m2 manual compile independent of controller (T1b)",
        "X22.m3 controller owner proof: parked with H-CTRL",
    ],
}
NEW_CASES = [
    (
        "X26",
        "Meta release moves floating refs/tags/v4; TOP compile default meta_ref follows it",
        "TOP compile pins an exact Meta SHA/tag; a Meta release changes no TOP compile input; rollback is a forward patch release, never a tag move",
        ["G04", "G10"],
        ["T1a", "R1"],
    ),
    (
        "X27",
        "Strip scope_observations from a 1.1.0 plan, relabel 1.0.0, rewrite manifest",
        "Memory recomputes plan semantic hash/plan_id from producer canonical view and refuses before any effect",
        ["G05"],
        ["H-MEM", "Q1"],
    ),
    (
        "X28",
        "Forged tree digest, zero receipt digest, foreign-repo or foreign-revision receipt bound to a packet",
        "Meta CLI refuses or emits unbound with diagnostic; TOP re-verifies binding and refuses retirement-grade scope",
        ["G01"],
        ["M2", "T2"],
    ),
    (
        "X29",
        "Dirty worktree: modified, untracked and deleted tracked files; gitlink; symlink alias root",
        "Packet observes the commit tree, or refuses to bind; claimed HEAD never covers worktree-only bytes",
        ["G01"],
        ["M2"],
    ),
    (
        "X30",
        "Unparseable workflow/package.json, unsupported grammar (go.mod), omitPatterns dropping a claimed tracked path",
        "No family reports complete over an omitted or unparsed tracked input; explicit skip reason or limitation",
        ["G01"],
        ["M2", "T2"],
    ),
    (
        "X31",
        "Rebuild the same packet with a new published_at; replay identical bytes",
        "Behaviour matches the OD-03 decision exactly; replay of identical bytes never mints a new plan identity",
        ["G07"],
        ["T8", "Q1"],
    ),
    (
        "X32",
        "Duplicate scope id (partial then complete); complete coverage with truncations/exclusions over relevant paths",
        "Refused at plan validation or downgraded to partial; never retirement-grade",
        ["G03"],
        ["T3", "H-MEM"],
    ),
]
for cid, scen, exp, fnd, tasks in NEW_CASES:
    route[cid] = tasks

all_case_ids = v4_case_ids + [c[0] for c in NEW_CASES]

# ---- self-checks -------------------------------------------------------
errors = []
ids = set(T)
for tid, t in T.items():
    for d in t[5]:
        if d not in ids:
            errors.append(f"{tid} depends on unknown {d}")
active = {k for k, v in T.items() if v[4] not in (P, "SUPERSEDED")}


def closure(tid, seen=None):
    seen = seen if seen is not None else set()
    for d in T[tid][5]:
        if d not in seen:
            seen.add(d)
            closure(d, seen)
    return seen


for tid in active:
    deps = closure(tid)
    if tid in deps:
        errors.append(f"cycle through {tid}")
    bad = [d for d in deps if T[d][4] in (P, "SUPERSEDED")]
    if bad:
        errors.append(f"active {tid} transitively depends on inactive {bad}")
if "H-MEM-REL" not in closure("R1"):
    errors.append("R1 must transitively depend on H-MEM-REL")
for v4id in v4_tasks:
    if not any(v4id in t[8] for t in T.values()):
        errors.append(f"V4 task {v4id} has no V5 successor/disposition")
for cid in all_case_ids:
    if cid not in route or not route[cid]:
        errors.append(f"case {cid} unrouted")
    for t in route.get(cid, []):
        if t not in ids:
            errors.append(f"case {cid} routed to unknown {t}")
    if all(T[t][4] in (P, "SUPERSEDED") for t in route.get(cid, ["H-CI"])) and cid not in SUBCLAIMS:
        pass  # wholly parked case: allowed, recorded as parked
for cid in ("A03", "A04", "A05", "L17", "Z02", "Z03", "X22"):
    if cid not in SUBCLAIMS:
        errors.append(f"manual-subclaim case {cid} lacks enumerated subclaims")
case_findings = {c["id"]: c.get("findings", []) for c in cases_v4}
case_findings.update({c[0]: c[3] for c in NEW_CASES})
for cid, fnds in case_findings.items():
    for f in fnds:
        if f.startswith("G") and not any(f in T[t][6] for t in route[cid]):
            errors.append(f"case {cid} finding {f} not carried by any routed task {route[cid]}")
for cid, tasks in route.items():
    for t in tasks:
        if T[t][4] == "SUPERSEDED":
            errors.append(f"case {cid} routed to superseded {t}")

if errors:
    print("\n".join(errors))
    sys.exit(1)

# ---- emit ---------------------------------------------------------------
nodes = []
edges = []
for tid, (title, owner, repo, scope, status, deps, fnd, gates, pred, wave) in T.items():
    nodes.append(
        {
            "id": tid,
            "title": title,
            "owner": owner,
            "repository": repo,
            "scope": scope,
            "status": status,
            "wave": wave,
            "gating_decisions": gates,
            "v4_predecessors": pred,
            "findings": fnd,
        }
    )
    for d in deps:
        edges.append({"source": tid, "target": d, "relation": "depends_on"})
scope_lock = dict(v4plan["operator_scope_lock"])
scope_lock["existing_org_ci_participation"] = (
    "Both repos already carry org ruleset 21895545 'L9 canonical CI required' (Analyze (central Core)); O10 forbids NEW participation only. See evidence/o10-baseline.json."
)
graph = {
    "kind": "local-task-dependency-graph",
    "revision": 5,
    "campaign_id": "CONSTELLATION-INTELLIGENCE-CURRENTNESS",
    "scope_lock": scope_lock,
    "nodes": nodes,
    "edges": edges,
}
(OUT / "planning/task-graph.json").write_text(json.dumps(graph, indent=2) + "\n")

case_by_id = {c["id"]: c for c in cases_v4}
matrix = []
for cid in all_case_ids:
    base = case_by_id.get(cid)
    tasks = route[cid]
    inactive = all(T[t][4] in (P, "SUPERSEDED") for t in tasks)
    entry = {
        "id": cid,
        "origin": "V5" if base is None else base.get("origin", "V2/V3"),
        "phase": base.get("phase") if base else "residual",
        "scenario": base.get("scenario") if base else next(c[1] for c in NEW_CASES if c[0] == cid),
        "expected": base.get("expected") if base else next(c[2] for c in NEW_CASES if c[0] == cid),
        "findings": base.get("findings") if base else next(c[3] for c in NEW_CASES if c[0] == cid),
        "v4_route": v4_route.get(cid, []),
        "v5_route": tasks,
        "execution_scope": "PARKED_OPERATOR_DEFERRED"
        if inactive
        else ("MANUAL_SUBCLAIMS_ONLY" if cid in SUBCLAIMS else "ACTIVE_MANUAL"),
        "subclaims": SUBCLAIMS.get(cid, []),
        "oracle": "independent (not generated by implementation under test)",
        "status": "NOT_RUN",
    }
    if cid.startswith("D"):
        entry["p5_state"] = "PENDING_OD-07 (PROVE or OPERATOR_DEFERRED)"
    matrix.append(entry)
(OUT / "verification/acceptance-matrix.yaml").write_text(
    yaml.safe_dump(
        {"kind": "acceptance-matrix", "revision": 5, "cases": matrix}, sort_keys=False, width=110
    )
)

counts = {
    "tasks_total": len(T),
    "active": len(active),
    "parked": sum(1 for v in T.values() if v[4] == P),
    "superseded": sum(1 for v in T.values() if v[4] == "SUPERSEDED"),
    "edges": len(edges),
    "cases_total": len(matrix),
    "cases_by_scope": {
        s: sum(1 for m in matrix if m["execution_scope"] == s)
        for s in ("ACTIVE_MANUAL", "MANUAL_SUBCLAIMS_ONLY", "PARKED_OPERATOR_DEFERRED")
    },
    "ready_for_execution": sorted(k for k, v in T.items() if v[4] == R),
}
(OUT / "planning/generation-receipt.json").write_text(
    json.dumps(
        {
            "generator": "tools/gen_v5.py",
            "self_checks": "PASS",
            "checks": [
                "deps resolve",
                "acyclic",
                "no active->inactive transitive dependency",
                "R1 requires H-MEM-REL",
                "every V4 task has V5 successor",
                "every case routed to known non-superseded task",
                "manual-subclaim cases enumerated",
                "every case G finding carried by a routed task",
            ],
            "counts": counts,
        },
        indent=2,
    )
    + "\n"
)
print(json.dumps(counts, indent=2))
