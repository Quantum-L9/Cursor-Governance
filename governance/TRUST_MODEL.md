# Organization Governance Trust Model

## Core rule

Coding agents are untrusted change producers.

They may inspect, propose, implement, test, and report. They are not the final
authority for approving or bypassing the controls governing their own changes.

This applies to:

- Cursor;
- Claude Code;
- Codex;
- other coding agents;
- IDE extensions;
- local scripts;
- local hooks;
- pull-request automation.

## Change producers and enforcement boundaries

A change producer creates or modifies candidate state.

An enforcement boundary independently decides whether that candidate state may
proceed.

Examples of enforcement boundaries include:

- an organization ruleset;
- a repository ruleset;
- a required status check;
- an approved repository provisioner;
- an approved policy-release process.

An instruction file, prompt, convention, local hook, or agent self-report is not
an independent enforcement boundary.

## Human identity

A human contributor or repository administrator is also a change producer when
authoring a change.

Repository authority, not independence from the author, is what qualifies an
authorizer (L9-ORG-007, policy 4.0.0; CANONICAL_LAW §6.2.14).

For governance-sensitive changes:

- an authenticated human with admin, maintain or write authority over the
  repository must explicitly authorize the merge; that human may be the author;
- agent approval is not human approval;
- the approver must belong to the authorized owner group;
- platform-verifiable approval evidence is required.

## Authority separation

Local operating law remains `CANONICAL_LAW.md`. Organization policy is authored
at `Quantum-L9/.github` `policies/ORG_INVARIANTS.yaml` and ranks above local
operating law. `CANONICAL_LAW.md` is the `repository_governance_files` tier of
the org `authority_order` (`CANONICAL_LAW.md` `ORG_AUTHORITY_ABOVE_CG_LAW_V1`). This repository's
`ORG_INVARIANTS.yaml` is the consumer mirror of that file. Registered
assertion semantics here are the local evaluation vocabulary. An approved
release record is not claimed for the pinned candidate: its signature is
UNKNOWN.

Consumer repositories, platform bindings, and adapters may not declare
competing canonical authority.

## Mutable and immutable references

A branch such as `main` identifies a moving source location.

It does not identify an immutable policy release.

Blocking consumers should bind to:

- an immutable commit;
- or an approved signed release resolving to an immutable commit.

## Digests and authenticity

A digest can establish that two payloads are identical under a declared
canonicalization process.

A digest does not establish:

- who approved the payload;
- who published it;
- whether the source was authorized;
- whether the surrounding release process was trusted.

Authenticity requires independent identity evidence such as an approved
signature, attestation, or platform-verified release process.

## Failure and uncertainty

For critical governance decisions:

- unsupported semantics block;
- conflicting identity produces unknown;
- incomplete evidence prevents verified or blocking claims;
- incomplete inventory prevents full-coverage claims;
- stale evidence does not support current enforcement claims.

The system must distinguish:

```text
pass
fail
unknown
indeterminate
blocked
```

## Self-approval and self-bypass

An agent must not:

- approve its own policy change;
- mark its own work verified without executed evidence;
- grant itself a bypass;
- alter the rules governing its own bypass;
- resolve review findings without applying and validating the correction.

Break-glass access must be:

- human-authorized;
- time-limited;
- incident-linked;
- auditable;
- retrospectively reviewed.

## Repository boundaries

### Quantum-L9/.github

Authors organization policy meaning at `policies/ORG_INVARIANTS.yaml` and owns
GitHub-specific organization bindings, distribution, rulesets, and posture
observation.

### Cursor-Governance

Holds the consumer mirror of organization policy and local operating law in
`CANONICAL_LAW.md`. It does not author organization policy meaning.

### Assurance systems

May own evidence schemas, admission, and deterministic verdict reduction.

### CI execution systems

May own reusable executable validators and evidence production.

### Consumer repositories

Should contain only the minimum local binding and workflow caller required to
consume the approved policy.

No downstream repository may silently redefine upstream authority.
