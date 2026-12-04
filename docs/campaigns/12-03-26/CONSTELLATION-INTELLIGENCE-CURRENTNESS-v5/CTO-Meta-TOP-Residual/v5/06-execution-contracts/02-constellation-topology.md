# Execution contracts — Quantum-L9/l9-constellation-topology

Base: freshly fetched `origin/main` (plan base `1adca2d47572b4876c02a0d1c4efe5c7fce7848c`). Governing authority: accepted ADR-0041 (§1 currentness classified in Memory; TOP emits facts and scope observations only), ADR-0021 (planning is a pure function), ADR-0025 (identity), ADR-0029 (bounded direct compile), ADR-0031 (manual carrier), ADR-0035/0036/0038. TOP never writes to Memory and holds no Memory client. Evidence: [`../evidence/discovery/TOP-DISCOVERY.md`](../evidence/discovery/TOP-DISCOVERY.md).

**Shared-surface rule:** T3 → T7 → T8 → T2 all touch the publication contract and the publication goldens, so they are serialized: each starts from the previous lane's merged head, or stacks with `PR_STACK=auto`. T5 (blast radius + one new CLI subcommand) and T1a (workflows) are disjoint and run in parallel. T2 also touches `cli.py` and starts after T5 merges.

**Always protected:** `identity.py` effect-key inputs and `tests/fixtures/publication_identity/golden-vectors.json` (byte-identical); `.l9/publication-policy.yaml` version; `.l9/ci.json`, `.l9/repo-workflow.json`, `.l9/release.json`; the `l9-ingress.yml` `if:` gate (#81); `worker/**`; `l9-manual-replay.yml`; Makefile facade; ADR texts (supersede, do not edit); `pyproject.toml` version.

---
## T3 — Conform plan 1.1.0 to accepted ADR-0041; validate scope evidence · READY_FOR_EXECUTION · wave 1 (OD-02 default)
**Objective:** the unreleased 1.1.0 plan contract carries exactly what ADR-0041 §1 assigns to TOP: candidate facts plus one scope observation per coverage record (scope, coverage `complete|partial` under a named policy, exclusions, truncations, bound tree, observed `(candidate_id, idempotency_key)` set). No TOP-computed currentness disposition, and no previous-accepted-vector input.
**Evidence:** `reconcile_scope(PreviousAcceptedVector)` (`reconciliation/scope.py:182-277`) and `ScopeObservedFact.disposition` (`publication/contracts.py:288-293`) implement the alternative ADR-0041 rejects (L76-89, L259-261). They are reachable only from tests (`build_scope_observations`, `publication/scope_observation.py:51-106`). `probe_g03.py` shows wrong-scope removal, one-of-two-support removal, complete-with-truncation and duplicate-scope cases all retire. `ScopeDisposition` lacks `restored` and adds `held`. TOP v3.0.0 still emits plan 1.0.0, so 1.1.0 has no released consumer.
**Writable:** `publication/contracts.py` (scope-observation models), `publication/scope_observation.py`, `reconciliation/scope.py` (retain as a non-plan oracle helper, or move under tests; no plan coupling), `publication/plan.py` (validation only), `schemas/topology-publication-plan.schema.json`, `tests/**`, publication goldens regenerated via `make generated-update`, a new `docs/adr/00NN-*` only if the owner wants a recorded conformance note.
**Required behaviour:** (1) remove `disposition` / previous-vector from the plan contract; (2) refuse at plan validation a duplicate scope id, a `complete` observation carrying truncations or exclusions over relevant paths (or downgrade it to `partial`), a scope without a bound tree, and an observation whose observed set references a candidate absent from the plan; (3) keep the effect keys and `candidate_id` byte-identical.
**Adversarial tests (red first):** X32; probe cases a1/a2/b1/b3/c1/c2/d1 restated as "plan carries no retirement authority" plus the validation refusals; T05–T07, X12–X17 producer subclaims.
**Exit:** contract conforms to ADR-0041; golden effect keys unchanged; full suite ≥ the 989-test baseline with no regression; `make check` green.
**Independent audit:** a different agent diffs the plan schema against ADR-0041 §1 bullet by bullet.
**If OD-02 = amend ADR instead:** stop; the owner authors an ADR-0041 successor first.

## T7 — Lossless per-evidence source lineage · WAITING (T3) · wave 2
**Evidence:** locators carry only revision and path (`publication/lowering.py:352-431`); every candidate lists every packet id (`lowering.py:407`). `evidence_id` and `source_ref.packet_id` already exist.
**Writable:** `publication/lowering.py` (locators only), the plan schema locator definition, tests, and regenerated goldens.
**Behaviour:** each locator carries repository identity plus the evidence/packet id that supports it. Truncated or ambiguous lineage is marked, never treated as complete.
**Tests:** X13, G06 cases: the same path and revision in two repos yield distinguishable locators; a truncated list is never complete lineage. **Exit:** effect keys unchanged.

## T8 — Plan identity under `published_at` · BLOCKED_OPERATOR_DECISION (OD-03) · wave 2
**Evidence:** with non-empty observations, `plan_id` changes with `published_at` (`identity.py:260-298` observation key in the plan semantic view), contradicting `contracts.py:393-396` and ADR-0041 §1 ("plan_id a function of topology truth"). The CLI stamps `utc_now()`.
**Writable:** `publication/identity.py` (observation key only), `publication/plan.py` (semantic view), tests, goldens.
**Behaviour per OD-03(a), recommended:** exclude `published_at`-derived observation keys from the plan semantic view, so the same topology yields the same `plan_id`. Exact-byte replay keeps the same observation key, and a later rebuild is a distinct observation event that Memory orders per scope. Per OD-03(b): keep the behaviour, amend the docstring, and accept that replay identity is exact bytes. **Test:** X31.

## T2 — Coverage domain and ordinary-CLI scope observations · WAITING (M2, T3, T7, T5, T8) · wave 3
**Evidence:** coverage stops at `packets/adapters/repository_model_v1.py:68`; the Topology Packet is 1.1.0 with no coverage domain; `plan-publication` (`cli.py:609`) has no coverage input; a Meta 1.2.0 fixture compiles to `scope_observations: []`.
**Writable:** `packets/adapters/repository_model_v1.py`, `packets/topology_packet.py`, `packets/loader.py`, `packets/payloads.py`, `compiler.py` (coverage domain only), `publication/plan.py`, `cli.py` (`plan-publication` reads coverage from the compiled packet state; no previous-vector argument), `contracts/topology-packet.schema.json` (minor 1.1.0→1.2.0 per ADR-0041 contract table), `schemas/**`, tests, fixtures.
**Behaviour:** (1) TOP re-verifies each Meta binding from the receipt bytes it receives and does not trust the packet's claim; an unverifiable or unbound binding gives `partial`. (2) Only verified complete coverage yields a `complete` observation; a pre-1.2 packet loads with an empty domain; a repository without an assertion yields `partial`. (3) The ordinary `compile` → `plan-publication` path emits observations, with no caller-invented authority.
**Tests:** T01–T05, T07, T10, X04, X05, X07, X08, X12, X14, X28 (consumer), X30 (consumer); a real Meta bound bundle (from merged M2) through the CLI; the current unbound `expected-bundle` yields `partial`; a substituted digest is refused or partial.
**Exit:** positive and negative real-CLI runs recorded with plan digests; hash locality (unrelated facts keep their keys); full suite green.

## T5 — Blast-radius public entrypoint and independent oracle · READY_FOR_EXECUTION · wave 1
**Evidence:** `topology/blast_radius_view.py` has no CLI or public entrypoint; "denied" is a name-prefix test (L338); "coverage complete" covers only the supplied edges; tests use hand-built edges. An `impact` subcommand already exists (`cli.py:689`).
**Writable:** `topology/blast_radius_view.py`, `cli.py` (one new subcommand beside `impact`, reusing `assess_impact`), tests, and a fixture topology compiled from the manual-qualification graph.
**Behaviour:** directional typed paths over a **compiled** topology; denial from authorization data, not from a name prefix; known-complete vs partial vs denied vs unknown, with depth and path caps; cycle termination; same-name and cross-repo decoys excluded.
**Oracle:** an independently authored A (provider), B/D direct, C transitive, E name decoy, X upstream, U unresolved graph, plus the alternate C→D path and the A→C cycle (from [`../../verification/manual-qualification.md`](../../verification/manual-qualification.md)). Expected results are written before running and never derived from the implementation.
**Tests:** T09, V04, V05, X19–X21. **Exit:** oracle equality on the compiled topology; the exported view input contract is documented for H-GRAPH. TOP writes nothing to Memory.

## T1a — Exact Meta ref, toolchain, fail-closed token guard · READY_FOR_EXECUTION · wave 1
**Evidence:** every `l9-pr-validate` direct compile since 12-03 fails the private Meta checkout (git 128, default token). `compile.yml:28-29` defaults `meta_ref` to the mutable `v4`, which Meta `release.yml:162` moves on release (X26). The smoke pin `c53ef3aa` comment (`l9-pr-validate.yml:153-157`) is accurate for its date but stale relative to v4.4.0. The workflow uses Node 20 (`compile.yml:109`) while Meta `devEngines` requires ≥22.13 with `onFail: error`.
**Writable:** `.github/workflows/compile.yml`, `.github/workflows/l9-pr-validate.yml` (native TOP workflows only), tests or contract checks for workflow inputs, and an ADR note if the reusable interface default changes.
**Behaviour:** `meta_ref` must be an exact 40-hex SHA (or the default becomes an exact SHA); no mutable tag. Node ≥22.13 for the Meta build. A guard step fails closed with a clear message when the read credential is absent, never a raw git 128. The secret reference itself is added **only** under OD-04(a). Flag for owner review, without changing it: the PR-triggered path runs with `publish: true` / `packages: write` in the publish job.
**O10 check:** no new workflow, job, trigger, org registration or enable variable. Existing required checks unchanged.
**Tests:** X26; an input-validation test rejecting a non-SHA ref. **Exit:** workflow lint plus a run on the lane PR that shows the guard message (or success under OD-04(a)).

## T1b — Supported immutable compile against the Meta candidate · WAITING (T1a, M3a, OD-04) · wave 3
OD-04(a): one authorized CI run of `compile.yml` with `meta_ref` = M3a commit and `publish: false`, then the ADR-0018 OCI acceptance drill only if publication is separately authorized. OD-04(b): an operator-run local compile from an immutable Meta checkout at the M3a commit with recorded digests, accepted as the supported manual path with the CI limitation recorded for R2. Exit: compiled bundle digest; tamper and substitution negatives (T08, X11).
