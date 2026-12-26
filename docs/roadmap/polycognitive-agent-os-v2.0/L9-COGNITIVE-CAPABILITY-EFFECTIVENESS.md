# Cognitive capability effectiveness

**Revision:** R14 · **Date:** 2026-12-26 · **Status:** SCU-aligned capability consumption pattern

## Purpose

The historical tool-wiring and feedback documents identify a recurring failure: a capability may exist and be technically accessible without being effectively consumed. R14 assigns discovery, binding, and feedback to SCU and keeps AgentOS free of a second optimizer or registry.

## Historical donors

Sources include `ns:24873483//L9 Constellation - NODES/Tool Feedback Learning system.md`, `Dynamic Tool Discovery — Integration Guide.md`, and `L9 Tool Wiring Gap Analysis.md`.

## Current capability loop

1. The consuming manifestation identifies a cognitive or capability requirement.
2. SCU discovers eligible capabilities using governed semantic matching.
3. SCU evaluates binding eligibility, scope, currentness, and expected effectiveness.
4. The manifestation invokes the capability through an authorized interface.
5. Existing observability, State, evidence, and host-hook mechanisms record the invocation and result.
6. The consuming manifestation demonstrates whether the result was used.
7. Outcome evidence informs later selection, qualification, or remediation through the existing owner lane.

## Evidence stages

| Stage | What it proves |
|---|---|
| projection delivered | information was made available |
| projection hydrated | information entered execution context |
| requirement evaluated | applicable obligation was assessed |
| capability invoked | an execution attempt occurred |
| result consumed | the result influenced the work |
| outcome verified | the intended result occurred |

## Disposition

**Adopted:** dynamic discovery, semantic matching, on-demand binding, registry consistency checks where already owned, feedback-informed selection, underutilization detection, and capability performance evidence.

**Rejected:** a new capability registry, a second learning optimizer, duplicate telemetry, and best-effort writes for mandatory governance, authority, or persistence facts.

**Superseded:** the historical learning-system implementation is replaced by SCU’s existing architectural expressions and current evidence owners.

## Qualification obligations

A future capability claim must show eligibility, authorized binding, actual invocation, result receipt, result consumption, outcome evidence, and owner-approved handling of degraded or underperforming capabilities.

## Status and packaging boundary

This document is an R14 conceptual handoff. It records historical reuse decisions and owner mappings. It does not admit a Foundation primitive, create a repository, authorize a grant, launch a runtime, or qualify live behavior.

Historical material is a donor corpus. Current L9 contracts, owner receipts, authority, and evidence obligations control any future realization.

## Evidence obligations

Any future realization must preserve the distinction between projection delivered, projection hydrated, requirement evaluated, capability invoked, result consumed, and outcome verified. A design observation is not a live qualification receipt.

## Non-implementation boundary

No historical implementation, swarm, scheduler, optimizer, duplicate registry, duplicate memory store, or autonomous authority mechanism is revived by this document. Reuse requires an owner, a current contract, an authorized lane, and independent evidence.
