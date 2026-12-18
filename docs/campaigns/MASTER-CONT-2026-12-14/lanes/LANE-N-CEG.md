# Lane N: CEG numerical intelligence activation

Campaign MASTER-CONT-2026-12-14. You report directly to Master CTO session_013kCcgM3ztiQcyRSB7YF8YD. There is no separate CEG CTO and no auditor.
Founder scope addition, 2026-12-15: "CEG Numerical Intelligence Activation". Source: L9 Mathematical Intelligence CTO Handoff, Section 9 Lane N, and research MC-A56.
The research was done at CEG bd6c2b379c5f40a0a6d0d88e0555bebfbca6d740; main is now 8eaa484784d0d9362f86d4eacf816cb9279873e9.
MC-A56 reported 8-22x Pareto rank and 6-11x weight-discovery speedups on scratch. These figures are REPORTED, not reproduced.

## SCOPE
- Exclusive write: Quantum-L9/Cognitive.Engine.Graphs.
- Read-only: any other Quantum-L9 repository.
- No mutation of Compiler, State, Foundation (.github) or any other owned repository.
- Open CEG PRs at commissioning: Dependabot #738, #767 and #768 only. Leave them alone.
- Start READ-ONLY with N0. Make no code change until N0 names a consumer and the gates below hold.

## OBJECTIVE
Activate the existing mathematical intelligence and realize demonstrable numerical efficiency gains for an actual named consumer.
If no named consumer or material operational benefit can be established, return the evidence and stand down. Do not manufacture work.

Sequence:
1. Reconcile the current CEG revision, active ownership, open PRs, governing contracts and research evidence. Report the delta between research bd6c2b37 and current main.
2. N0 consumer assessment. Investigate Quantum Match / Odoo staging as a candidate consumer; do not assume its configuration or readiness. Establish:
   - the named tenant and domain;
   - the pool and top_n distribution and the request frequency;
   - the decision_arbitration and Pareto config;
   - the actual output consumer;
   - the expected latency benefit;
   - the outcome history and its meaning (historical was_selected is not realized commercial value).
   Repository defaults are not the deployed configuration. Leak no tenant data; benchmark on synthetic or approved sanitized data.
3. Establish the actual Pareto execution paths, domain objectives, candidate-pool distributions, feature flags (engine/config/settings.py: pareto_enabled, pareto_weight_discovery_enabled, pareto_precut_enabled) and resource limits.
4. Reproduce the relevant benchmarks against the CURRENT implementation. Count only runs you actually performed.
5. N1, only if N0 names a consumer (Q1): the smallest behaviour-preserving NumPy Pareto optimization.
   - Seam: engine/scoring/pareto.py _domination_graph and _peel_fronts; non_dominated_ranks unchanged.
   - Keep _dominates, because KGE imports it.
   - Enforce the existing ceiling before any n x n allocation.
   - No new dependency, flag, consumer signature or schema.
6. N2, only if real outcome data, consumer demand and an approved n_samples / CPU / memory ceiling (Q2, Q5) justify it: advisory batched weight discovery.
   - Keep the seeded Dirichlet sequence, ordering and NDCG semantics.
   - Learned weights are never applied automatically, and request overrides are not widened.
7. N3: resolve the contract ambiguities separately from performance work. Q3 objective directions (assembler.py:219-234) and Q4 handling of +/-inf are owner decisions. Raise them as a CTO-QUESTION, and never hide a behaviour change inside a performance PR.
8. End-to-end consumer witness on an authorized disposable or staging graph. Report cold and warm p50/p95, CPU, memory, correctness and query counts.

## SPEC
Spec file: docs/campaigns/MASTER-CONT-2026-12-14/lanes/LANE-N-CEG.md

### Acceptance
- Independent reference and optimized results agree under the applicable semantics: scalar reference plus an independent definitional oracle, with property tests including random and edge cases (all non-dominated, all dominated, ties).
- Preserved: stable ordering, ties, objective directions, unknown values, current NaN/inf behaviour pending Q4, hard constraints applied before ranking, and tenant isolation.
- The default graph-native behaviour is unchanged, and nothing is activated by merging code alone.
- Actual resource consumption and end-to-end latency are measured on the same data, flags and query path.
- No numerical dependency is added beyond the existing NumPy.
- Releases and pins go through the existing release mechanism and automatic binding convergence. Pins are never hand-edited except as reported recovery.
- No operational activation claim is made without actual consumer evidence.

## BOUNDARIES
- No production deployment, feature-flag activation or automatic application of learned weights.
- No general-purpose optimizer, Strategic Value engine, Reasoning Plane implementation, KGE/HopRAG revival or belief-fusion vectorization (Q8 is blocked).
- N4 joint portfolio intelligence is design only.
- Admission, merge and production approvals stay with their owners. The master merges CEG PRs after verification.
- The MC-A56 research archive (np_pareto.py, np_weights.py, bench_w1/w2, test_w8_pareto_property.py, W1-W8 results) is held by the master. When N1 or N2 needs it, ask with a CTO-QUESTION. Never execute archive scripts uninspected.

## PUBLISH
Run `python3 ops/autonomy/l4_local.py authorize-release`, then, as a separate call, `PR_REMEDIATE=1 make pr`.
