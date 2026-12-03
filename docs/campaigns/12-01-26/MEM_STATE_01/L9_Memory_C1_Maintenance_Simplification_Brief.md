```yaml
repository_access:
  writable:
    - https://github.com/Quantum-L9/l9-graphiti-memory
  read_only:
    - https://github.com/Quantum-L9/l9-deploy
    - https://github.com/Quantum-L9/Cursor-Governance
    - https://github.com/Quantum-L9/.github
  unlisted_repositories: no_access
```

# Memory maintenance: simplify to the existing C1 runner

**Date:** December 1, 2026  
**Type:** Operator direction and bounded remediation brief  
**Target:** Memory v3.2.0 release path, D-MAINT only

## 1. Decision

Reuse the existing authorized C1 runner and Memory's existing nightly maintenance workflow. Run the installed maintenance logic inside the running Memory container, using its private PostgreSQL connection and existing configuration. Remove the newly introduced l9-deploy scheduled-maintenance capability as a prerequisite for Memory v3.2.0.

The operator's direction is to leverage C1 and reduce complexity. The intended revision supersedes the centralized-execution choice in campaign decision D15 for Memory, while retaining D26's safety objectives. Do not reopen unrelated architecture or deferred v3.3.0 work.

This is a scope correction, not a production deployment or permission grant. The receiving agent must resolve governing authority, verify actual access and obtain any required protected-change authorization before implementation or publication.

## 2. Evidence and current scope

| Source | Observed state at brief preparation |
|---|---|
| [Memory #218](https://github.com/Quantum-L9/l9-graphiti-memory/pull/218) | Open; head `5c53ecf8a58dd2c2b0223291c4d0d5c1f49389a3`. Introduces a deployment-profile maintenance block and upstream schema dependency. |
| [l9-deploy #96](https://github.com/Quantum-L9/l9-deploy/pull/96) | Open; head `5f7b1509d435360c35d35ce30fb119c43e2474e5`. Generalized scheduling, release-plan binding and target execution. Replaces #95. |
| [Memory #233](https://github.com/Quantum-L9/l9-graphiti-memory/pull/233) | Open; head `2ecfa8bb0137e5d2bcfc2bb33e945637aa8ad530`. v3.2.0 preparation currently depends on #218. |
| [Existing Memory nightly workflow](https://github.com/Quantum-L9/l9-graphiti-memory/blob/main/.github/workflows/nightly-maintenance.yml) | Uses `ubuntu-latest`; public runner cannot reach C1's private database. Existing schedule, time gate, concurrency and receipt upload can be reused. |
| [New l9-deploy workflow](https://github.com/Quantum-L9/l9-deploy/blob/5f7b1509d435360c35d35ce30fb119c43e2474e5/.github/workflows/maintenance.yml) | Uses a self-hosted private deployment runner. Network access is already supplied by the runner, not by the new scheduling abstraction. |

The operator confirms C1 runners exist. The upstream PR reports a successful C1 container-execution precheck. Actual runner availability, label/group eligibility for this repository, production authorization and current container identity still require verification. Do not equate the generic private-runner labels with proof that a job lands on C1.

## 3. Target design

```text
Existing Memory nightly workflow
    -> existing authorized C1 runner
    -> existing running Memory release container
    -> native Memory maintenance operation
    -> private canonical PostgreSQL
    -> existing maintenance receipts / Actions artifacts
```

Memory owns maintenance semantics. Existing runner infrastructure owns execution locality. Ordinary l9-deploy release/deployment functionality stays unchanged. No new general-purpose maintenance executor is needed for this objective.

## 4. Required change

1. Re-read the live PR stack and protected workflow/runner rules. Resolve the smallest authorized runner selection that actually reaches the C1 Memory container. Use existing infrastructure; do not provision a runner unless an independently proven access or isolation requirement makes reuse impossible.
2. Revise or supersede #218 according to current branch state. Reuse `.github/workflows/nightly-maintenance.yml`, preserving its existing schedule, daylight-saving gate and concurrency protection unless a change is strictly required. Move the database-dependent execution to the authorized C1 runner. Execute the maintenance operation from the installed release, not from a newly checked-out application build.
3. Remove #218's new deployment-profile maintenance block, schema-pin changes, and carrier tests that exist solely to consume #96. Preserve existing Memory maintenance semantics, scoped grants and receipt behavior. Keep the proposed `--all-granted` CLI addition only if necessary; the existing namespace iteration is an acceptable simpler solution.
4. Update the affected campaign records, runbook and release preparation (#233 or its successor) to record the revised D15 execution choice and eliminate #96 as a release prerequisite. Preserve D26's safety requirements, D29's single final C1 deployment, and D31's consumer compatibility precondition. Do not change unrelated release contents.
5. Route #96 to its owner for deferral if it is still unmerged and no other authorized consumer requires it. Do not mutate l9-deploy in this Memory-only scope. If it has already merged or has another dependent consumer, do not automatically revert it; simply remove Memory's dependency on the new capability and report its status.

## 5. Safety invariants (not optional)

- PostgreSQL stays private; reuse the running container's DSN. Never expose a port, duplicate the DSN into GitHub, print credentials or put secrets on a command line.
- Verify the expected running container, admitted release and target identity using existing deployment/runtime evidence. Fail closed on absence or mismatch. Never select an arbitrary container or execute untrusted checkout code with production privileges.
- Restrict production-runner access to authorized trusted workflows and protected refs. Do not make the runner available to arbitrary PR code, fork workflows or caller-supplied shell commands. If existing controls are insufficient, report the exact blocker; do not bypass them.
- Preserve the dedicated maintenance principal and concrete namespace authorization (READ and MAINTAIN only; no write, promote, or admin grants). No namespace widening or wildcard discovery. Missing configuration must fail rather than report success.
- Initial execution is dry-run only. Retain D26: review the receipts and verify a backup before the first separately authorized apply. Do not automatically turn dry-run into apply. Preserve failure reporting, per-namespace receipts and the agreed 90-day evidence retention.
- Preserve single-run exclusion; a failed or partial maintenance run must be observable and must not be marked successful. No additional daily operator approval ritual is proposed.

## 6. Non-goals

No new service, scheduler, container, database, deployment schema, release-plan artifact framework, arbitrary SSH path or generalized cross-product orchestration. No changes to Graphiti activation, model selection, identity architecture, retention policy, maintenance algorithms, unrelated CI or deferred 3.3/3.4 features. Do not weaken existing release or security gates.

## 7. Acceptance criteria

- [ ] Revised Memory change has no dependency on l9-deploy #96 or its new maintenance contract; normal deployment integration remains intact.
- [ ] Existing nightly schedule and concurrency behavior remain correct; trusted workflow execution demonstrably reaches the authorized C1 runner and expected installed Memory release.
- [ ] Dry-run uses the existing private database binding and returns real namespace receipts without modifying canonical records. Credential and privilege boundaries remain intact.
- [ ] Negative checks cover unavailable/wrong release, absent namespace grants, maintenance failure/partial failure, and prevention of untrusted workflow execution. Evidence is proportional and no test gate is weakened.
- [ ] Campaign and release documents no longer list the generalized maintenance integration as a blocker. All changed code, configuration and tests pass the applicable existing validation and publication gates.
- [ ] Report actual PR heads, checks and remaining runtime proof separately. If live proof awaits the single final deployment, record that obligation rather than claiming it passed or performing an extra deploy.

## 8. Deliverable and boundaries

Return the smallest reviewable Memory PR (or revision of #218), the corresponding release-dependency disposition, evidence for each acceptance criterion, and any genuine blockers. Preserve the organization's existing authorized publication procedure; resolve actual commands from their owners. No merge, release, protected host mutation or deployment is authorized by this document alone.

**Decision test:** If the change can be accomplished by the existing workflow, authorized runner and installed Memory CLI, do that. Generalization is deferred until an actual cross-product requirement justifies it.

**Assurance boundary:** This brief captures the operator's requested direction and observed PR metadata, not a mechanically validated GAR execution contract. Current canonical authority/projection validation and live runner permissions were not independently established. Re-resolve them before protected execution. No repository or production changes were made in preparing this brief.
