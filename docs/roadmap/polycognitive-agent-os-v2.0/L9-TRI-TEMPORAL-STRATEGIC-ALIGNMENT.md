# Tri-temporal strategic alignment

**Revision:** R14 · **Date:** 2026-12-26 · **Status:** additive Planner and Meta-Planner enrichment

## Purpose

The historical tri-temporal design strengthens the existing Planner and paired Meta-Planner by separating strategic, tactical, and operational planning horizons and tracking drift in the assumptions behind a plan. It does not create a second planning engine.

## Historical donor

Source: `ns:24873483//L9 Constellation/L9 Constellation - Autonomous Entity (Designs & Blueprints)/Analysis and CEO Agent Proposal/Tri-Temporal Planning & Meta-Oversight System: Architectural Design.md`.

## Three horizons

| Horizon | Content | Current expression |
|---|---|---|
| strategic | mandate, direction, desired outcomes | Planner strategic plan and authorized objectives |
| tactical | milestones, capability requirements, resources | Planner decomposition and dependency views |
| operational | campaigns, work items, execution | State continuity and delegated execution |

The Meta-Planner monitors plan quality, assumption drift, consequences, and adaptation needs across all horizons. It may also evaluate whether its own monitoring remains effective. That is metacognitive oversight, not a new authority layer.

## Owner mapping

Planner owns plan formation within its domain. Meta-Planner owns advisory review and plan-quality feedback within its paired relationship. CEG and EIE perform dependency analysis, impact propagation, and scenario evaluation. State preserves campaign continuity. Memory preserves relevant plan and outcome history. The accountable manifestation and authorized owner retain decision rights.

## Disposition

**Adopted:** horizon separation, assumption tracking, drift detection, cross-horizon impact review, and oversight-of-oversight as a quality signal.

**Rejected:** a second planning engine inside AgentOS, a universal meta-governor, and autonomous plan changes outside the existing authority and persistence contracts.

**Superseded:** historical CEO planning implementation is replaced by the current Planner/Meta-Planner pairing and owner boundaries.

## Qualification obligations

Future evidence must show that assumptions are represented, drift is detected, affected plans are identified, recommendations reach the accountable owner, and any accepted change is persisted through the authorized plan and State mechanisms.

## Status and packaging boundary

This document is an R14 conceptual handoff. It records historical reuse decisions and owner mappings. It does not admit a Foundation primitive, create a repository, authorize a grant, launch a runtime, or qualify live behavior.

Historical material is a donor corpus. Current L9 contracts, owner receipts, authority, and evidence obligations control any future realization.

## Evidence obligations

Any future realization must preserve the distinction between projection delivered, projection hydrated, requirement evaluated, capability invoked, result consumed, and outcome verified. A design observation is not a live qualification receipt.

## Non-implementation boundary

No historical implementation, swarm, scheduler, optimizer, duplicate registry, duplicate memory store, or autonomous authority mechanism is revived by this document. Reuse requires an owner, a current contract, an authorized lane, and independent evidence.
