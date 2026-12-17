# MATH-QS lane spec

Two sources, both reproduced verbatim: the lane brief as the builder received
it, and the pack 04 adversarial text the CTO relayed later. A CTO note says the
pack text is authoritative.

## 1. Lane brief (verbatim, as received)

Brief-Kind: builder

## LANE
MATH-QS is the isolated synthetic qualification of a SciPy MILP joint-selection method for MC-A56 W6, under the CEG NumPy/SciPy CTO Dev Pack (Dec 16, 2026). Campaign cg-drain-12-16; your CTO is MATH-CTO, session_0144YsS2roWXhmsZfoXx43Eu.

### Environment and isolation
- Offline only. Work in a fresh venv in your scratchpad, never in a repository.
- Never add SciPy to CEG's lock or pyproject.
- Read CEG (Quantum-L9/Cognitive.Engine.Graphs, anonymous git clone) only for two facts:
  - the Python constraint, >=3.12,<3.13;
  - the locked NumPy version, 2.5.5 at 59db96ec. Re-read uv.lock live.
- Before writing code, fetch the scipy.optimize.milp docs for the selected SciPy version (Context7 or docs.scipy.org). Cite the bounds, integrality, constraints and result fields you use.

### Model (pack 03, Q3)
- Variables: binary x_i, and binary y_ij for each evidenced pair.
- Objective: maximize sum u_i x_i + sum J_ij y_ij, passing the negative to milp.
- Bounds [0,1] and integrality 1.
- Constraints:
  - all three conjunction inequalities, even for negative J: y <= x_i, y <= x_j, y >= x_i + x_j - 1;
  - resource limits A x <= b;
  - minimum and maximum cardinality;
  - exclusions;
  - prerequisites x_i <= x_j;
  - ineligible x_i = 0.

### Input validation, before solving
- Reject NaN or infinity, bad units, duplicate IDs, contradictory duplicate pairs and dangling references.
- Keep missing evidence distinct from a known zero. An unknown utility gives a known-only solve plus a conditional frontier. Never silently assign zero.

### Independent checker and status
- Recompute feasibility, resource use and objective from the original inputs, outside the solver. Handle the minimization sign when reporting bounds.
- Record status, message, elapsed time, nodes, gap, bound and versions.
- Never coerce a failure to an empty successful portfolio.

### Baselines
On identical inputs: naive top-k, feasible greedy and exhaustive enumeration.

### W6 fixture
The CTO is relaying a W6 fixture and the original replay scripts (portfolio.py and the others); they arrive as a CTO ANSWER. When they do, add:
- A03: 77 known, 34 unresolved, IDs 0/2/10, value 21.70744929334598, top-three 5.834718092596049.
- A05: candidate 9 flips at 4.64120445108119 = V - B. Check below, at (tie retained) and above.

Do not wait for them: do everything else first.

### Limits
Do not touch the #773/#774 NumPy stack or any repository.

## SPEC
Spec file: docs/campaigns/cg-drain-12-16/lanes/MATH-CTO.md. This lane covers gates A02, A04, A06-A14 and A19, plus A03 and A05 once the fixture arrives.
- A02: python, numpy, scipy, platform, wheel sha256 digests and thread count recorded. Use the CEG-locked numpy version, or document why it cannot be used.
- A04: a random generator over seeds 20261221-20261320. For every seed, MILP agrees with exhaustive enumeration on the optimal value within the stated tolerance. Each of the five hand-checkable adversarial cases from pack 04 gives the stated answer:
  - complement lost by pre-cut: B+C=25;
  - negative interaction: A+C=16;
  - prerequisite: C wins, and forcing A is infeasible;
  - ties: A=B=5, both preserved under reversed order; all-negative values give the empty set;
  - unknown X in [1,4], in [4,6], and unbounded.
- A06: empty input, optional no-action and mandatory infeasibility return three distinct statuses.
- A07: NaN, infinity, bad units, dangling references and duplicate references are each rejected before milp is called, with tests.
- A08: ineligibility, exclusivity, prerequisites and two simultaneous budgets verified by the independent checker.
- A09: a test showing that removing the lower conjunction inequality lets the solver evade a negative interaction, and that the full model does not.
- A10: a test showing that top-n pruning by individual score loses the dominated complement.
- A11: unknown utility, unknown interaction and unknown eligibility each produce a result distinguishable from a known zero.
- A12: multiple optima enumerated, or reported under a declared deterministic tie policy, invariant to input permutation.
- A13: time limit with incumbent, time limit without incumbent, infeasible and numerical error each map to a distinct non-success status.
- A14: input permutation invariance, a model digest and an independently reconciled objective.
- A19: setup, solve and validation latency, cold import time and peak memory, each measured separately at n=12, 50 and 200.
- A receipt.yaml in pack format per run, plus a script that reproduces every number from a clean venv.

## PUBLISH
No repository mutation without an implementation grant relayed by the CTO. In your final report:
- deliver the harness, tests, receipts and outputs, with sha256 digests;
- inline the full harness source, so the CTO and the auditor can review it.

If a grant arrives, publish only through authorize-release, then PR_REMEDIATE=1 make pr.

## MEMORY
At start, try memory_hydrate with namespaces quantum-l9 and cursor-governance and task "cg-drain-12-16 MATH-CTO SciPy MILP qualification". If the connector is absent or errors, write memory UNKNOWN and proceed.

## 2. Pack 04 adversarial text (verbatim, relayed in a CTO ANSWER)

- Complement lost by pre-cut. At most two, equal costs, A=10, B=9, C=6, J(B,C)=10, other pair terms known zero. B+C=25 beats A+B=19. Cutting to two by individual score destroys the optimum.
- Negative interaction. Same utilities, J(A,B)=−12 only. A+C=16 beats B+C=15 and A+B=7. If the lower conjunction inequality is missing, the solver can evade the penalty.
- Prerequisite. A=10 requires B=1, capacity one, C=7. C wins. Forcing A makes the model infeasible.
- Ties and empty set. At most one, A=B=5: both are valid maximizers; test reversed input order. With all values negative and no minimum, the empty set wins.
- Unknown value. Unknown X competes with known A=5 for one slot. X in [1,4] cannot displace A. X in [4,6] leaves the decision conditional. A missing upper bound precludes an unconditional winner.

CTO clarifications that came with it: in the prerequisite case, read B=1 as
utility 1, with A requiring B selected; under capacity one, A plus B cannot fit.
In the unknown-value case, X=4 is the tie boundary. The builder recorded a
divergence from that last note: with known A=5 the computed flip threshold is
5 (V − B = 5 − 0), and 4 is only the endpoint the two intervals share. See
README.md.
