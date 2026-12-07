<!-- --- L9_META ---
l9_schema: 1
artifact_type: governance_doc
component: org_invariants_ssot
tags: [governance, org-invariant, ssot, quantum-l9]
retrieval: on_demand
status: active
--- /L9_META --- -->

# Org Invariants — Single Source of Truth

Quantum-L9 organization policy is authored in `Quantum-L9/.github` at
`policies/ORG_INVARIANTS.yaml`, candidate
`ec3f5c6734530a3a90438a80827ebd8edd876734`. That candidate is not an admission,
and its signature is UNKNOWN.

- **Consumer mirror:** [`ORG_INVARIANTS.yaml`](../../ORG_INVARIANTS.yaml) in this repository (`canonical: false`).

This repository does not author organization policy. The local file is a
consumer mirror. Enforcement remains a deterministic gate, not this document.

## The invariant

All repository routing/birth stays under `https://github.com/Quantum-L9/`.
Personal-account owners (e.g. `cryptoxdog`, `personal_accounts`) are
`forbidden_owners`; violations are `BLOCKED` (fail-closed).

## Topology

```text
Quantum-L9/.github/policies/ORG_INVARIANTS.yaml    (AUTHOR — candidate ec3f5c67, signature UNKNOWN)
        │  consumed, not authored, by this repository
        ▼
Quantum-L9/Cursor-Governance/ORG_INVARIANTS.yaml   (CONSUMER MIRROR — canonical: false)
```

## Change process

1. Organization policy is edited in `Quantum-L9/.github`, not in this repository.
2. Re-sync each consumer's mirror so its `org_invariants` block is
   **byte-identical** (in the same PR or an immediate follow-up).
3. Consumer gates (e.g. `L9-Ops-MCP/scripts/validate_org_invariants.py`) continue
   to validate their local mirror — no network dependency in CI.

## Adding a consumer

A new consumer records its pin to `Quantum-L9/.github` `policies/ORG_INVARIANTS.yaml`
and validates that pin locally.

> Enforcement stays deterministic and repo-local. This document does not choose
> the organization-policy author. That author is `Quantum-L9/.github`.

---

<!-- Appended by wave CG-ORG-POLICY-SIBLINGS-001: policy-model-aligned operator
     reference for the l9_schema: 2 canonical policy and its normative siblings. -->

# Quantum-L9 Organization Invariants

## Purpose

`ORG_INVARIANTS.yaml` in this repository is the consumer mirror of the organization policy.

It defines mandatory outcomes. It does not, by itself, prove that every outcome
is currently enforced.

## Related files

| File | Responsibility |
|---|---|
| `CANONICAL_LAW.md` | Constitutional governance authority |
| `ORG_INVARIANTS.yaml` | Mandatory organization policy |
| `governance/ASSERTION_TYPES.yaml` | Consumer-mirror assertion registry (derived from `.github` `policies/ASSERTION_TYPES.yaml`; distinct `registry_id`) |
| `schemas/org-invariants.schema.json` | Consumer-mirror policy grammar (derived from `.github` `policies/org-invariants.schema.json`; distinct `$id`) |
| `governance/POLICY_MODEL.md` | Policy, control, and assurance model |
| `governance/TRUST_MODEL.md` | Trust and authority boundaries |
| `governance/CHANGE_PROCESS.md` | Policy-change procedure |
| `releases/POLICY_RELEASE.schema.yaml` | Consumer-mirror release-record contract (snapshot of `.github` `policies/POLICY_RELEASE.schema.yaml` at the pinned revision; distinct `$id`) |
| `ops/scripts/validate_org_policy.py` | Repository-local normative validation |

The three grammar files above are derived consumer artifacts. `Quantum-L9/.github`
owns the canonical grammars; each local copy carries a consumer-mirror identity
under `https://quantum-l9.github.io/schemas/cursor-governance/consumer-mirror/`
(or `cursor-governance.consumer-mirror.*`) and a derived-artifact header naming
the upstream path, revision and SHA-256. `validate_org_policy.py` rejects a copy
that reuses the upstream identity or omits that header.

## Invariant anatomy

An invariant normally includes:

- a stable ID;
- title;
- domain;
- severity;
- lifecycle state;
- requirement;
- applicability;
- versioned assertion;
- violation behavior;
- control requirements;
- assurance state.

Released invariant IDs must not be reused for different meanings.

## Policy and enforcement

Policy answers: what must be true?

Implementation answers: what mechanism attempts to make it true?

Assurance answers: what current evidence proves the mechanism is effective?

These are separate claims. A policy can require blocking enforcement while
assurance truthfully reports that current enforcement is unverified or absent.

## Assertion vocabulary

Assertions resolve through `governance/ASSERTION_TYPES.yaml`.

Unknown critical or high-severity assertion semantics fail closed.

Changing evaluation semantics requires a new assertion version.

## Failure behavior

For critical decisions:

- unsupported semantics block;
- missing identity produces unknown;
- incomplete evidence prevents a verified claim;
- incomplete inventory prevents a complete-coverage pass;
- downstream weakening is prohibited.

`unknown` must not be silently converted to pass.

## Exemptions and bypasses

An exemption changes applicability for a scoped, approved, temporary case.

A bypass overrides an enforcement mechanism during an emergency.

They are not interchangeable. Canonical policy defines their constraints.
Platform-specific records and audit events belong in the systems that own those
deployments.

## Release process

An approved release binds the policy to:

- an immutable commit;
- policy, schema, and assertion-registry digests;
- owner merge authorization (L9-ORG-007);
- compatibility metadata;
- optional signature or attestation evidence.

Mutable branch references are insufficient for immutable blocking consumption.

## Repository ownership

Cursor-Governance consumes organization policy and owns its local operating implementation.

It does not own:

- GitHub organization ruleset deployment;
- organization repository inventory;
- generalized CI execution;
- assurance reduction;
- consumer application implementation.

Those systems consume this policy through approved releases.

## Local validation

```bash
python3 ops/scripts/validate_org_policy.py
python3 -m unittest discover -s tests/org_policy -p 'test_*.py'
```

The validator checks:

- YAML and JSON parsing;
- schema structure;
- unique invariant and control IDs;
- assertion registry resolution;
- critical invariant completeness;
- control references;
- unsupported enforcement claims;
- release-schema safety.

It does not claim that external platform enforcement is active.
