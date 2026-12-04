import pathlib
import sys

S = pathlib.Path(sys.argv[1]) / "stage/v5"
R = [
    (
        "00-READINESS-VERDICT.md",
        "| Replay environment and namespace for S0–S7 | Operator + Memory owner (OD-05) | Q1 |",
        "| Isolated Neo4j/Graphiti + candidate Memory stack for S0–S7 (decided: owner P3-TARGET) | CTO + Memory owner (fixture entrypoints, carrier) | Q1 |",
    ),
    (
        "00-READINESS-VERDICT.md",
        "| Typed Memory-backed blast-radius mechanism | Memory owner + operator (OD-08) | H-GRAPH |",
        "| Minimal typed read Memory serves to the TOP-owned view (decided: owner VIEW-OWNER) | Memory owner | H-GRAPH |",
    ),
    (
        "00-READINESS-VERDICT.md",
        "- **Now:** OD-01 dispatch wave 1 · OD-06 name the Memory owner and authorize a Memory-side workstream · OD-05 replay environment · OD-07 P5 gate scope or deferral.",
        "- **Now:** OD-01 dispatch wave 1 · OD-06 name the Memory owner and say whether HX3 (Memory repo changes) still stands under the current intent · OD-07 P5 gate scope or deferral.\n- **Already decided by the owner (not re-asked):** VIEW-OWNER (TOP owns the view), P3-TARGET (isolated stack now, C1 later), RELEASE-BEFORE-CI, ADR-ACCEPT.",
    ),
    (
        "00-READINESS-VERDICT.md",
        "- **Later:** OD-08 Memory view mechanism · OD-09 release order/distribution · OD-10 freeze.",
        "- **Before R0:** OD-09 release set and order · OD-10 freeze · OD-11 headerless carrier policy · OD-12 C1 upgrade.",
    ),
    (
        "03-original-plan-audit-and-disposition.md",
        "| High | OD-05, OD-09, OD-04; H-MEM-REL owns deployed-identity readback |",
        "| High | P3-TARGET (owner, isolated stack), OD-09, OD-04, OD-12; H-MEM-REL owns deployed-identity readback |",
    ),
    (
        "03-original-plan-audit-and-disposition.md",
        "| H-GRAPH | ACTIVE (mechanism OD-08) |",
        "| H-GRAPH | ACTIVE (TOP-owned per VIEW-OWNER) |",
    ),
    (
        "04-campaign-plan.md",
        "| A1 | 1 | BLOCKED_OPERATOR_DECISION | Operator | A0 | OD-01, OD-05, OD-06, OD-07 |",
        "| A1 | 1 | BLOCKED_OPERATOR_DECISION | Operator | A0 | OD-01, OD-06, OD-07 |",
    ),
    (
        "04-campaign-plan.md",
        "| H-ENV | 2 | BLOCKED_OPERATOR_DECISION | Operator + Memory owner | A1 | OD-05 |",
        "| H-ENV | 2 | WAITING_PREDECESSOR | CTO + Memory owner | A1 | decided: P3-TARGET |",
    ),
    (
        "04-campaign-plan.md",
        "| H-GRAPH | 6 | WAITING_PREDECESSOR | Memory owner + CTO | Q1, T5 | OD-08 |",
        "| H-GRAPH | 6 | WAITING_PREDECESSOR | TOP + Memory owner (serves records) | Q1, T5 | decided: VIEW-OWNER |",
    ),
    (
        "09-parallel-execution-plan.md",
        "and the operator decisions OD-05/06/07 (plus OD-02 confirmation).",
        "and the operator decisions OD-01/06/07 (plus OD-02 confirmation).",
    ),
    (
        "10-release-rollback-qualification-gates.md",
        "- H-ENV environment provisioned (OD-05).",
        "- H-ENV isolated stack provisioned (owner P3-TARGET; C1 untouched).",
    ),
    (
        "10-release-rollback-qualification-gates.md",
        "The typed blast-radius view in Memory (mechanism per OD-08) equals the TOP T5 oracle on the same compiled topology.",
        "The TOP-owned typed blast-radius view (owner VIEW-OWNER), reading Memory-served records, equals the independent oracle on the same compiled topology.",
    ),
    (
        "13-predecessor-reconciliation.md",
        "| Q1 | Q1 | Adds H-ENV (OD-05). |",
        "| Q1 | Q1 | Adds H-ENV (isolated stack per owner P3-TARGET). |",
    ),
    (
        "13-predecessor-reconciliation.md",
        "| H-GRAPH | H-GRAPH | Mechanism per OD-08 (typed canonical query recommended). |",
        "| H-GRAPH | H-GRAPH | TOP owns the view (owner VIEW-OWNER); Memory serves only what a typed query needs. |",
    ),
]
for f, a, b in R:
    p = S / f
    t = p.read_text()
    if t.count(a) != 1:
        raise SystemExit(f"{f}: {t.count(a)} x {a[:50]!r}")
    p.write_text(t.replace(a, b))
print("ok", len(R))
