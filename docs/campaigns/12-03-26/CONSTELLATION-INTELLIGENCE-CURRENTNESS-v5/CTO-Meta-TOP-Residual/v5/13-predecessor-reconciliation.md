# Predecessor reconciliation (V2 → V3 → V4 → V5)

V4 is preserved byte-identical at the package root, and as [`../provenance/predecessor-v4.zip`](../provenance/predecessor-v4.zip). V2 and V3 remain in `../provenance/` as V4 carried them. The V5 generator enforces two properties: every V4 task has a V5 successor, and no case routes to a superseded task.

## V4 task → V5
| V4 | V5 | Change and reason |
|---|---|---|
| A0 | A0 `COMPLETE`, A1 (new) | Discovery done this session (authority, revisions, baselines). Operator decisions split into A1. |
| M1 | M1 | Scope narrowed to the isolated sample plus Meta-self diagnosis; evidence-only completion allowed. |
| M2 | M2 | Widened: G01 is worse than V4 stated (no CLI binding path, unverified binding, worktree read, false `complete`). |
| M3a | M3a | Unchanged intent; adds a Node ≥22.13 build proof. |
| M3b | M3b | Unchanged; now depends on T1b. |
| T1a | T1a | Adds exact SHA `meta_ref` (X26), Node ≥22.13, fail-closed guard. |
| T1b | T1b | Depends on OD-04 (secret visibility or operator-run local compile). |
| T2 | T7 + T2 | Lineage split out to T7. T2 must not take a previous-vector argument (ADR-0041). |
| T3 | T3 | Rewritten: conform 1.1.0 to accepted ADR-0041, which is the reverse of V4's TOP-side retirement. |
| T4 | **SUPERSEDED** → T3, T8, H-MEM | Wiring a previous accepted vector into planning is the alternative ADR-0041 rejects. Its cases are remapped to T2/T3 and H-MEM. |
| T5 | T5 | The oracle runs over a compiled topology, not hand-built edges. |
| T6 | T6 `COMPLETE` | X25 before-state captured; ingress gate verified disabled. |
| H-MEM-AGREE | H-MEM-AGREE + H-MEM-REVIEW | Owner unnamed (OD-06). Questions made exact (11). Envelope review added. |
| H-MEM | H-MEM + H-MEM-REL | Memory refuses 1.1.0, accepts strip-and-relabel (X27), restore is broken, and the release container is failing. |
| Q1 | Q1 | Adds H-ENV (isolated stack per owner P3-TARGET). |
| H-GRAPH | H-GRAPH | TOP owns the view (owner VIEW-OWNER); Memory serves only what a typed query needs. |
| H-DRIFT | H-DRIFT-D + H-DRIFT | No evaluator exists anywhere. The decision is OD-07. |
| R0, R1, R2 | R0, R1, R2 | R1 order fixed (OD-09). R2 is terminal. |
| H-CTRL, H-CI | parked | Unchanged (O10). No automatic wake. |
| — | H-ENV, H-GH-BIND, H-GOV-HOOK | New external coordination nodes. |

## V4 claims corrected by discovery
- **G03:** the V4 premise that TOP performs retirement contradicts accepted ADR-0041. The latent TOP code is reachable only from tests.
- **G05:** Memory refuses 1.1.0 even with empty scope, and a strip-and-relabel plan is undetectable (X27).
- **G07:** `plan_id` varies with `published_at` (X31). Restore in Memory returns a DUPLICATE of the archived record.
- **G08:** the Memory graph traverses only `RELATES_TO`, and is advisory.
- **TOP v3.0.0** still emits plan 1.0.0, so 1.1.0 has no released consumer. Conforming it is non-breaking.
- **Org CI:** both repositories already carry ruleset 21895545. O10 forbids new participation only.
- **Trace register:** the drift (X07, X13, M09, X14) is now enforced by the generator check "every case's G finding is carried by a routed task".
