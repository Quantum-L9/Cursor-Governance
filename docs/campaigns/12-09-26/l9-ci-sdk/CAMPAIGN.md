# CI-SDK-REL-01: l9-ci-sdk frozen 2.x release and contract closure

| Field | Value |
|---|---|
| Repository | Quantum-L9/l9-ci-sdk |
| Status | deferred; launch on 2026-12-09 by operator |
| Reports to | master CTO (current: `session_01X2K62LK1ZCrB8z9G62ncGo`) |
| Single-writer rule | The /lcto-pec CTO `session_01X2K62Gho9iFTjPiWxZt15v` owns SDK lanes that the running campaigns need today. Confirm the split with it on day 1. This campaign owns release qualification and constellation contract closure. |

## 1. Objective

Qualify and publish the appropriate frozen SDK successor. Close the SDK's public producer/consumer contracts with its actual consumers. Do not create consumer-private interfaces. This is release and convergence work: no new capabilities beyond what a named consumer needs.

## 2. Baseline (census 2026-12-08)

All of it is re-verified at launch.

**Version and releases**
- `main` is `342f80b` ("feat(manifest): the manifest declares its exclusions…").
- `pyproject.toml:7` declares **2.1.0**.
- The only release is **v1.0.0** (2026-07-31). Tags: v1.0.0 `f546f12`, v0.1.0 `2858555`. 2.0.0 and 2.1.0 are untagged on main.

**Release policy**
- `.l9/release-policy.yaml:43-66`: ObservationV2 `current_state: candidate`, target `shadow`. Blockers:
  - no real Core→SDK v2 canary;
  - no complete six-observation run;
  - no Assurance producer trust activation.
- `AGENTS.md:76` says 2.0.0 introduces the explicit observation boundary.
- ADR-0026 records 2.0.0→2.1.0.

**Emitted contracts**
- `l9.finding-bundle/v1`
- `l9.observation`
- `l9.gate-result/v1`
- `l9.agent-review-projection/v1`
- `l9.evidence-report/v1`

**Constellation gaps** (`README.md:106-120`)

| Consumer | State |
|---|---|
| Resolver | Expects `l9.sdk-knowledge-document/v1`, which the SDK does not emit. |
| PR Repair | Standalone; a different contract that shares a name. |
| Intelligence | Consumes `l9.finding-bundle/v1`, declared as its one active input. |
| LSP | Direct `l9.sdk-finding/v1` consumption is inactive. SDK_to_LSP is a forbidden edge (`.l9/architecture.yaml:166`). |
| Assurance | Admits `l9.mandatory-findings`. SDK_to_Assurance_runtime is forbidden (`:169`). |
| Harness | UNKNOWN. |

**Core consumption pins disagree:** `7de738e9` (`.l9/sdk-compatibility.yaml`) vs `bc678190` (`provision-sdk` default).

**PRs and issues**
- No open PRs.
- Open issues:
  - #158 broad-except rule misses forms
  - #157 coverage reports complete despite identity loss or a skipped target
  - #156 Semgrep provider_rule_id embeds the absolute config path
  - #155 lane registry

## 3. Lanes

| ID | Lane | Acceptance |
|---|---|---|
| SDK-0 | **Release-candidate freeze.** Choose the SemVer for the frozen successor from the actual compatibility delta against v1.0.0 (2.0.0 vs 2.1.0 as declared). Freeze the exact commit. | A compatibility analysis exists. Python models, JSON Schemas, invariant tests and schema tests all agree (repo CLAUDE.md rule). |
| SDK-1 | **Clear the ObservationV2 blockers** in `.l9/release-policy.yaml:43-66`: a real Core→SDK v2 canary in shadow, a complete six-observation run, and the Assurance producer trust record. | Each blocker is closed with run ids and readback. Shadow only; no Core default switch without the CTO DIRECTIVE. |
| SDK-2 | **Correctness issues** #156 (absolute path in rule id), #157 (false-complete coverage), #158 (missed except forms). | #157 must never report complete on identity loss or a skipped target, and has a negative witness. #156 output is repository-relative. |
| SDK-3 | **Resolver contract seam.** Decide, with the l9-ci-debt-resolver owner, whether the SDK emits `l9.sdk-knowledge-document/v1` or the Resolver consumes an existing SDK output. Implement only the side the decision assigns to the SDK. | No consumer-private interface. The decision is recorded as an ADR. A real Resolver run consumes it. |
| SDK-4 | **Harness entry.** Establish the SDK↔Harness relationship (differential execution, replay). Mark it absent if absent. | The README constellation table has no UNKNOWN row. |
| SDK-5 | **Publish.** After SDK-0..2, the operator cuts the release through the existing release process. Then Core advances its pin through the existing pin-advance lane pattern, reconciling the two Core pin sources. | Real install from the published artifact. Core canary green on that exact version. Rollback pin tested. |

## 4. Dependencies on running campaigns

These never block them.

- **/lcto-pec CTO.** It owns current SDK lanes and the Core pin reconciliation if it has started it. SDK-5's Core side goes through it or its successor.
- **CG CTO.** None directly.
- **Foundation.** None.
- **Memory.** None.
- **Conformance-auditor CTO.** It audits every PR.
- **Out of scope here:** the broader constellation integration program (Assurance, Harness, Intelligence, LSP, PR Repair releases). The operator has deferred it. SDK-3 and SDK-4 only close the SDK's own side.

## 5. Restrictions

- Never parse human-readable scanner output where structured output exists.
- Never convert a required provider failure into PASS.
- No fabricated fixtures, counts or manifest freshness.
- No Core caller workflow, `L9_CORE_REF`/`L9_SDK_REF` pin or `uses: Quantum-L9/l9-ci-core/...` reference (ADR-0016).
- Run `ruff check .`, `ruff format --check .`, `mypy l9_ci` and the targeted `pytest`. The full suite is CI's.
- Publication is `PR_REMEDIATE=0 make pr`. Merge only on CTO DIRECTIVE.
- Release tags are operator actions. No secret values anywhere. No Memory I/O.

## 6. Done

A frozen, independently audited SDK release is published. Core consumes it at one reconciled pin with a tested rollback. The ObservationV2 blockers are closed with evidence. The Resolver and Harness rows are resolved.
