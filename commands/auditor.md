---
name: auditor
version: "1.3.0"
description: "Auditor mode — opt-in binding of the auditor execution projection and the PR-audit domains"
---

# /auditor — Auditor Mode

Turns on auditor mode for this session: the canonical semantics of an independent audit,
bound from the admitted `Quantum-L9/.github` projections. Run it before any audit. It is never
always on and invokes no skill. The operating plane
(`l9.projection/cursor-governance-operating-plane@3`) is not part of it: SessionStart binds
that in every session. Contract: `governance/auditor-mode/MODE.yaml`.

## Bound projections (all required)

| Projection | Why |
|---|---|
| `l9.projection/auditor-execution@2` | invariants, contracts and authority model of an independent audit, including `L9-AUDIT-001` and `l9.contract/independent-audit@1` (ADR-046, successor of the ADR-043 `@1`) |
| `l9.projection/architecture@2` | what structures and composition rules a change must respect |
| `l9.projection/contracts-conformance@3` | the contract catalog, its invariants, the terms they use and the results a check may report |
| `l9.projection/governance@2` | who holds authority over a decision and which admission process applies |
| `l9.projection/evidence-provenance@2` | what supports a claim and whether it is still current |
| `l9.projection/capabilities-dependencies@2` | which capability states exist, so file presence never proves reachability |
| `l9.projection/identity-attribution@1` | who acted, and what attribution the evidence supports |

`auditor-execution@2` is bound through `governance/authority-bindings/auditor-execution.yaml`;
the six domains through `governance/projection-bindings/`. They are the domains
`l9.domain-consumer-binding/pr-audit@2` requires, the global law a pull-request audit cites; the
audit binds the same six in `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`.
They stay separate views: name the domain and the source class of every claim.

## Execution

1. From the workspace you are auditing in (do not change directory), run:
   `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/auditor_mode.py" on --workspace "$PWD"`.
   Add `--authority-root <checkout>` (or set `L9_AUTHORITY_ROOT`; otherwise the managed `~/.l9/authority/.github` that SessionStart provisions, then a `.github` checkout inside or beside the workspace, is found on its own).
   The request is bound to this host session; a new session starts OFF.
2. Read its JSON `mode`:
   - `ACTIVE`: read every file in `load[].views` before forming any audit judgement. Cite the
     source class and bundle revision for every claim.
   - `BLOCKED`: report every `blockers[]` entry verbatim. Do not audit against the projections
     and do not reconstruct them from memory, a skill pack or repository reads.
   - `REJECTED` or `STALE`: stop and report. `STALE` means the mode contract changed after the
     request; run `on` again.
   - `OFF` with `SESSION_UNRESOLVED`: pass `--session-id`.
3. `/auditor off` runs the same command with `off` in place of `on`.

## After ACTIVE: the audit methodology

`l9-pr-audit` is the single audit methodology (contract `methodology` block). The mode names it
and never invokes it: an ACTIVE status carries `methodology`, and `mode: ACTIVE` is not evidence
that an audit ran.

| You are | Profile | Entry |
|---|---|---|
| an Auditor a CTO commissioned (role record, verified commission) | `swarm-auditor` | your commission invokes it: read `methodology.profiles[swarm-auditor].procedure`, then run its lifecycle (`swarm_audit.py run`, `verify`, `conclude`) on each relayed head |
| auditing on the operator's request | `deep-audit` | the operator's explicit `/l9-pr-audit` |

Without a commission and without the operator's `/l9-pr-audit`, this mode binds the semantics
and nothing else: do not start the skill on your own.

A verdict that rests on a bundle cites it on its `Audit evidence:` line; `audit_verdict.py`
re-verifies it and reports `skill-bundle (verified)`. A verdict that cites none is
`auditor-judgment (bundle not provided)`: eligible, never reported as verified.

The mode changes what the session reads, never what it may do. Admission, publication, merge,
push and deploy authority are unchanged.

--- End Command ---
