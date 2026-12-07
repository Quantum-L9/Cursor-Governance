# Organization-Invariant Policy Model

## Authority

`ORG_INVARIANTS.yaml` in this repository is the consumer mirror of the
organization policy authored at `Quantum-L9/.github` `policies/ORG_INVARIANTS.yaml`.

This document explains the model. It does not replace the policy.

Org placement (CF-05, `CANONICAL_LAW.md` `ORG_AUTHORITY_ABOVE_CG_LAW_V1`):
`.github` global semantics (ADR-001:6-8) and org policy rank above every
Cursor-Governance rung. Cursor-Governance law is the
`repository_governance_files` tier of `policies/ORG_INVARIANTS.yaml`
`authority_order:82-89`, and it may only narrow or strengthen org law
(L9-MONOTONIC-001). Workspace conduct stays in `CANONICAL_LAW.md`
(ADR-035:58-64). Coordinates are at `Quantum-L9/.github@aa10386465ed4945be11b1ce4c37678c8219fd39`.

The authority chain is:

```text
Quantum-L9/.github global semantics and org policy (ORG_INVARIANTS.yaml mirror)
    organization authority; mandatory organization outcomes
        ↓
CANONICAL_LAW.md
    constitutional governance authority of this repository
    (the repository_governance_files tier of the org authority_order)
        ↓
governance/ASSERTION_TYPES.yaml
    deterministic meaning of policy assertions
        ↓
external implementation bindings
    mechanisms that attempt to enforce requirements
        ↓
assurance evidence
    proof of what is effective now
```

## Five distinct layers

### 1. Policy requirement

A policy requirement states what must be true.

Example:

> Governed repositories must belong to Quantum-L9.

Policy requirements remain authoritative even when implementation is incomplete.

### 2. Assertion semantics

An assertion defines how a requirement can be evaluated.

Example:

```yaml
assertion:
  type: repository_owner
  version: 1
  expected_owner: Quantum-L9
```

The type and version resolve through `ASSERTION_TYPES.yaml`.

An assertion name without registered semantics is not executable policy.

### 3. Control requirement

A control requirement describes the minimum type and strength of mechanism
needed to enforce or detect a violation.

Examples include:

- preventive control;
- detective control;
- maximum detection latency;
- fail-closed behavior;
- independent approval.

A control requirement is not proof that a control exists.

### 4. Implementation binding

An implementation binding connects an abstract control requirement to a
specific mechanism.

Examples include:

- a GitHub ruleset;
- a required status check;
- an approved repository provisioner;
- a scheduled organization audit.

Platform-specific bindings do not belong in the canonical policy unless their
identity is itself a normative requirement.

### 5. Assurance

Assurance determines what is demonstrably true now.

A control may be:

```text
absent
planned
implemented
verified
degraded
disabled
```

Its effective enforcement may independently be:

```text
unenforced
advisory
blocking
bypassed
indeterminate
```

The words implemented, verified, and blocking are evidence claims.

They must never be inferred merely from policy intent.

## Promotion rules

### Planned to implemented

Requires evidence that:

- the implementation exists;
- the documented entry point resolves;
- the implementation is reviewed;
- relevant tests exist;
- the tests were actually executed.

### Implemented to verified

Requires evidence that:

- implementation requirements are satisfied;
- positive tests pass;
- negative-path tests pass;
- execution is deterministic for equivalent inputs;
- the intended workflow invokes the implementation.

### Verified to blocking

Requires evidence that:

- the stable check or control is deployed;
- the relevant platform requires it;
- a failure prevents the governed operation;
- bypass actors and bypass behavior are known;
- the evidence is current.

A workflow file in a repository is not proof of blocking enforcement.

A successful workflow run is not proof that failed runs block merges.

## Fail-closed behavior

For critical and high-severity policy:

- unsupported assertion semantics block;
- contradictory authority blocks;
- missing identity produces unknown;
- missing enforcement evidence prevents a blocking claim;
- incomplete repository inventory must not produce a coverage pass.

Fail closed does not mean fabricating a failure result.

It means an unresolved critical decision cannot be treated as permission.

## Policy monotonicity

Downstream repositories and adapters may strengthen policy.

They may not:

- reduce severity;
- change blocking to advisory;
- change fail-closed to fail-open;
- change block to warn;
- remove an invariant;
- reinterpret an assertion without changing its version;
- broaden an exemption;
- replace independent enforcement with agent instructions.

## Unknowns

`unknown` and `indeterminate` are first-class outcomes.

They must not be silently converted to pass.

A report containing remaining unknowns can still be useful, but it cannot claim
full verification or convergence while material critical unknowns remain.

## Repository ownership boundaries

Quantum-L9/.github authors organization policy. Cursor-Governance keeps the
local operating implementation:

- the consumer mirror and its local evaluation vocabulary;
- local trust and change-process documents;
- the `make pr` ceremony.

It does not author organization policy. The pinned candidate is not an
admission, and a missing signature stays UNKNOWN.

Other repositories may own:

- GitHub organization bindings;
- evidence protocols and reduction;
- reusable CI execution;
- consumer installation.

Those systems consume the organization policy; they do not redefine it.
