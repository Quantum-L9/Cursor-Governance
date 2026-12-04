import json
import sys

m = json.load(open(sys.argv[1]))
parked = {"H-CI", "H-CTRL"}
cases, wu, t2c = m["cases"], m["wu"], m["t2c"]
flags_case = {
    "A03": "Subclaim set undefined; A0/T6 routing risks Model B owner discovery that kickoff forbids",
    "A04": 'Subclaim set undefined; "eligible fleet" census is parked per M1 - restrict to approved sample',
    "A05": "Subclaim set undefined",
    "L17": "Subclaim set undefined; lost-callback part needs controller (parked)",
    "Z02": "Expected text includes deployment; R2 has no deploy authority - define manual subclaim",
    "Z03": "Requires O/F/U closure register; closeout template has no O/F/U fields",
    "X22": "Routed to parked H-CTRL as well; manual subclaim must be enumerated",
    "X25": "Before/after evidence needs org ruleset/secret-visibility reads that may be access-blocked (UNKNOWN)",
    "R01": "Meta release advances maintained major tag v4 consumed by TOP compile default meta_ref",
    "R02": "Needs a named Memory runtime/environment for installed replay; none designated",
    "X23": "Rollback of v4 major-tag advance needs tag force-move authority",
    "X09": "Requires TOP access to org secret L9_GITHUB_READ_TOKEN - secret-visibility change needs explicit grant",
    "X14": "Trace register lists X14 under G01 but T3/T4 do not carry G01",
    "X07": "Trace lists under G03; M2/T2 do not carry G03",
    "X13": "Trace lists under G06; T3 does not carry G06",
    "M09": "Trace lists under G12; M1 does not carry G12",
}
for d in ("D01", "D02", "D03", "D04", "D05", "D06", "D07"):
    flags_case[d] = "Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout"
print("### Acceptance-case disposition (98)\n")
print(
    "| case | origin | phase | findings | V4 route tasks | active route | execution_scope | audit flag |"
)
print("|---|---|---|---|---|---|---|---|")


def origin(k):
    if k == "X25":
        return "V4"
    if k.startswith("X"):
        return "V3"
    return "V2"


order = sorted(cases, key=lambda k: (origin(k) != "V2", k))
for k in order:
    c = cases[k]
    act = [t for t in c["route_tasks"] if t not in parked]
    print(
        f"| {k} | {origin(k)} | {c['phase']} | {' '.join(c['findings'])} | {' '.join(c['route_tasks'])} | {' '.join(act) or 'NONE (parked)'} | {c['scope']} | {flags_case.get(k, '')} |"
    )
print("\n### V2 work-unit disposition (45)\n")
print(
    "| work unit | V4 status | execution_scope | residual tasks | active tasks | parked tasks | original cases | cases routed outside WU tasks | audit flag |"
)
print("|---|---|---|---|---|---|---|---|---|")
flags_wu = {
    "WS-C02": "Status PARKED but residual tasks include active M1/T6 and active cases M02/M04/M05/M06; should be MIXED_MANUAL_AND_PARKED",
    "WS-T01": "Mapped to A0/T6 only, but its cases T05/T06 are executed by T2/T3/T4",
    "WS-M03": "O03 automatic maintenance portion parked: O03 not satisfiable in V4; closeout must record DEFERRED",
    "WS-M01": "A04 routed to A0/T6 not M1",
    "WS-L01": "Consumer release needed (G05 proves necessity) but no Memory release task node exists",
}
for k, w in wu.items():
    rt = w["residual_tasks"]
    outside = [
        c for c in w["original_cases"] if c in cases and not set(cases[c]["route_tasks"]) & set(rt)
    ]
    print(
        f"| {k} | {w['status']} | {w.get('execution_scope', '')} | {' '.join(rt)} | {' '.join(t for t in rt if t not in parked)} | {' '.join(t for t in rt if t in parked)} | {' '.join(w['original_cases'])} | {' '.join(outside)} | {flags_wu.get(k, '')} |"
    )
