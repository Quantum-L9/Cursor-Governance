"""Fold the recorded owner decisions (Cursor-Governance docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml @ e8c1bdc) into V5."""

import pathlib
import sys

S = pathlib.Path(sys.argv[1])  # scratchpad root


def sub(path, old, new, count=1):
    p = S / path
    t = p.read_text()
    if t.count(old) != count:
        raise SystemExit(f"{path}: expected {count} of {old[:60]!r}, found {t.count(old)}")
    p.write_text(t.replace(old, new))


g = "tools/gen_v5.py"
sub(
    g,
    '"H-ENV": ("Designate and provision isolated replay environment and namespace for S0-S7", "Operator + Memory owner", "-", "external_owner_execution", BOD, ["A1"], ["G10"], ["OD-05"], [], 2),',
    '"H-ENV": ("Provision isolated Neo4j/Graphiti + candidate Memory test stack from Memory fixtures for S0-S7; C1 untouched (owner P3-TARGET)", "CTO + Memory owner", "-", "external_owner_execution", W, ["A1"], ["G10"], [], [], 2),',
)
sub(
    g,
    '"H-GRAPH": ("Memory-backed typed blast-radius view equals TOP oracle (mechanism per OD-08)", "Memory owner + CTO", "Quantum-L9/l9-graphiti-memory", "external_owner_execution", W, ["Q1", "T5"], ["G08"], ["OD-08"], ["H-GRAPH"], 6),',
    '"H-GRAPH": ("TOP-owned typed blast-radius view over Memory-served records equals the independent oracle (owner VIEW-OWNER; Memory adds only what a typed query provably needs)", "TOP + Memory owner (serves records)", "Quantum-L9/l9-constellation-topology", "external_owner_execution", W, ["Q1", "T5"], ["G08"], [], ["H-GRAPH"], 6),',
)
sub(
    g,
    '"A1": ("Record operator decisions OD-01..OD-09"',
    '"A1": ("Record operator decisions OD-01..OD-12 (bound owner decisions in DECISIONS.yaml are not re-asked)"',
)

C1_OLD = "deployed build UNKNOWN"
C1_NEW = "C1 serves package 3.0.0 / schema 2.2.0 with projection disabled (public `/healthz` 2026-12-03T23:59Z; DECISIONS.yaml U02-C1-SERVED); its exact commit is UNKNOWN. Memory main is now `7e6568b` (3.4.5, readiness probes moved off the event loop, the likely cause of the smoke failure; unverified)"
sub("stage/v5/00-READINESS-VERDICT.md", C1_OLD, C1_NEW)
sub(
    "stage/v5/02-authority-revision-census.md",
    "Served build ≠ repo main; deployed C1 build UNKNOWN",
    "Served build ≠ repo main. Public C1 `/healthz` 2026-12-03T23:59Z: 3.0.0 / 2.2.0, projection none; commit UNKNOWN. Memory main moved `2b98bfa`→`7e6568b` (3.4.5: `runtime.py` readiness only; `ingestion/`, `services/`, `graph/`, `contracts/` unchanged, so every Memory finding stands)",
)
sub(
    "stage/v5/07-external-owner-handoffs.md",
    "Deployed C1 build is UNKNOWN.",
    "C1 serves 3.0.0 / schema 2.2.0, projection disabled (public `/healthz`, 2026-12-03T23:59Z); its exact commit is UNKNOWN. Main `7e6568b` (3.4.5) moves readiness probes off the event loop. That may fix the smoke failure; unverified.",
)
sub(
    "stage/v5/07-external-owner-handoffs.md",
    "**Pinned:** main `2b98bfa` (3.4.4).",
    "**Pinned:** discovery at main `2b98bfa` (3.4.4); re-checked against main `7e6568b` (3.4.5), whose delta touches only runtime readiness.",
)
sub(
    "stage/v5/07-external-owner-handoffs.md",
    "10. Typed blast radius (OD-08): a typed canonical-record query over admitted topology facts (recommended), or a typed projection?",
    "10. Typed blast radius: the owner decided TOP owns the view (VIEW-OWNER) and Memory adds only what a typed query provably needs. Which minimal read (for example returning the relation predicate, or a typed canonical-record query over admitted topology facts) will Memory serve?",
)
sub(
    "stage/v5/07-external-owner-handoffs.md",
    "11. Which test backend (sqlite / postgres carrier), isolated namespace, tenant and grant for S0–S7 (OD-05); which C1/staging identity for readback, and how will the deployed build be read back?",
    "11. The owner decided P3/P4 run on an isolated Neo4j 5.26.31 / Graphiti stack from Memory's own fixtures, with C1 untouched (P3-TARGET). Which carrier (sqlite or postgres), namespace, tenant and grant for S0–S7? How will the deployed build be read back after the separately approved C1 upgrade (C1-UPGRADE)?",
)
sub(
    "stage/v5/07-external-owner-handoffs.md",
    "## 2. Replay environment — H-ENV (Operator + Memory owner, OD-05)\nAsk: one isolated non-production Memory runtime (the candidate Memory commit, postgres carrier, dedicated tenant/namespace, its own graph backend) for Q1, and an owner-run readback route for R1 production-scope claims.",
    "## 2. Replay environment — H-ENV (CTO + Memory owner; decided by owner P3-TARGET)\nThe owner's decision \"2 now, 1 later\" fixes it: an isolated Neo4j/Graphiti stack started from Memory's own test fixtures, plus the candidate Memory commit, for Q1, with C1 untouched. Upgrading C1 to 3.4 with the graph on is a later, separately approved production change (open item C1-UPGRADE). Ask the owner only for fixture entrypoints and the carrier.",
)
sub(
    "stage/v5/07-external-owner-handoffs.md",
    "**Owner:** not named in the repository (no CODEOWNERS; metadata owner tag `memory-control-plane`). **OD-06:** the operator names the accountable owner and authorizes a Memory-side workstream.",
    '**Owner:** not named in the repository (no CODEOWNERS; metadata owner tag `memory-control-plane`). **OD-06:** the operator names the accountable owner and authorizes a Memory-side workstream. Prior owner answer HX3-MEMORY-REPO ("Yes": workers may change l9-graphiti-memory on a demonstrated gap against an isolated target) predates the current locked intent, which makes Memory an external-owner dependency. OD-06 asks which governs.',
)
print("ok")
