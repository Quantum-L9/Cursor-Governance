# Semantic Expression and Compiler Remediation — CTO execution pack

Prepared 2026-12-30, updated 2026-12-31 (operator local date). This is a launch handoff, not a dispatched campaign or completed implementation.

## What changed on 2026-12-31

The frozen Engagement-Bot artifacts were taken through every stage the existing tools have, **without correcting anything** ([l9-wip #87](https://github.com/Quantum-L9/l9-wip/pull/87), head `bf2ea50119992dc3e096facd34c539b005f35b9e`, stacked on #86). It answers part of what this pack left open and adds ten findings, RC-1 to RC-10 ([FINDING-REGISTER.md](FINDING-REGISTER.md)).

1. **The repository factory leaves the compiled package out (RC-1).** It admits core and service with PASS, then assembles a repository with template modules and none of the generated decisions. **Birth no core or service before this is corrected.** Its owner is `l9-repo-template`, outside both lanes; it needs an owner at launch.
2. **The stages of one product do not build on each other (RC-10).** This is the measured answer to the C7 census: `implementation-build`, `package-build` and `birth-closure` read the source and nothing an earlier stage wrote. Only another product's package is consumed.
3. **Proven depth is three generated layers:** package of the core, closure of the service, conformance receipt.
4. **One refused contract stops everything (RC-2).** Two refused operations keep 19 sound ones and seven stages from giving any output. What lies behind them in the revised service has never been seen.
5. **Repetition is exact.** Core attempt 3 and service attempt 5 compile byte for byte as before. They are the regression control for every correction.

Order of work that follows from it: **C4 (one rule frees the revised service) and C1 first**, then C3 and C7, with the factory's owner started at once in parallel.

## Mandate

Make the next L9 product materially cheaper and safer to express, compose, compile and qualify. Extend the existing SCE-FULL-PRODUCT-REALIZATION-01 workstream; adopt active lanes and State checkpoints rather than create a competing campaign. Exactly two engineering lanes:

1. **Semantic expression skill** — high priority, a prerequisite for trustworthy compositional qualification. Owner: Quantum-L9/Cursor-Governance, skills/l9-architecture-expression.
2. **Semantic Compiler** — owner: Quantum-L9/l9-semantic-compiler-engine. Correct semantic defects, acceptance/refusal integrity and shared realization gaps.

No product repair lane, no manual patches to compiled artifacts, no WIP admission or production deployment. Advertising-Bot is a prior regression witness, not a third lane. Engagement-Bot #86 is the primary recursive recompilation witness; l9-communication #85 is the independent qualification witness. Publish the next Engagement-Bot attempt, made with corrected tools, to a separate WIP branch/PR; freeze #86 and #87.

## Architecture advancement — recursive composition

Continue the existing compiled-packages-as-inputs architecture, not a new compiler or workflow. Advertising-Bot is the prior core-to-service witness. Recompile Engagement-Bot recursively using its actual declared layers and eligible verified artifacts; prove deeper native chains and shared dependencies where expressible, then prove upstream change invalidates exactly the affected descendants. Do not invent a third Engagement-Bot layer just to satisfy a depth target. Lane 1 extends E3 to authoritative package reuse and semantic deltas; lane 2 C7 explicitly requires native IR/lowering stage-to-stage consumption, resumable compilation and recursive product composition. A stage output must be an actual verified input to its successor, not merely an emitted report. This is a qualification objective; the first run found that it does not hold today for the stages of one product (RC-10). See RECURSIVE-COMPOSITION.md.

## Start here

- CTO-LAUNCH.yaml — launch prompt for a fresh Claude Code CTO.
- LANES.md — exact remediation and dependencies.
- FINDING-REGISTER.md — deduplicated dispositions covering all source findings.
- QUALIFICATION.md — frozen baselines, negative controls, proof and stop conditions.
- SOURCES.md — immutable evidence coordinates.
- RECURSIVE-COMPOSITION.md — next architectural increment, native mechanisms, proof matrix and bounded implementation mandate.
- MEASUREMENTS.md — the numbers of 2026-12-31: every stage, what each one read, and what the later campaign has to compare with.
- sources/ — the compiler's two reports, and pinned links with digests for the reports from the private `l9-wip` ([why](sources/README.md)).

The CTO must re-census current owner state at launch. A historical open blocker is not authority to reopen already satisfied work. Use current admitted Foundation and compatible compiler where possible; pin exact versions and fail closed otherwise. Preserve separation between historical donor, candidate source, generated artifact, independent proof, admission and runtime operation.

## Baseline result

Engagement-Bot #86: 9/9 core generated; 19/19 service operations in attempt 5, 37/47 functioning port operations; revised service attempt 8 refused (19/21 accepted; 37/49 declared port operations working from previous realization). 3,731 core checks and 30 service witnesses passed on earlier builds. Skill REPAIR_REQUIRED and service birth_passable false. Source freeze: 815bc75ec119c06de7112189e48bb51580505017. Recursive run #87: the same three results again; core and attempt 5 admitted by the factory, installed, started and tested; the revised service refused at every stage after its lock.

Communication #85: 15/24 canonical contract schemas; no canonical node; inspect generated only in a diagnostic build; 24 inspect scenarios checked, three invalid request shapes accepted; 73 diagnostic stand-in cases executed, zero passed. Skill REPAIR_REQUIRED (13 open questions, 75 qualifier faults reported). Source freeze: 7e62e945a96b2e9285a0103823690db1dbf921ec.

Advertising-Bot prior witness: #83, head 11dcff382eb6c211e8d61fdcad25e380f0e91243, provides composed core/service, generated PostgreSQL and sign-in, and known residual boundaries. Do not infer product admission or live spend from these results.

## Principle

Fix the factory, regenerate from source, prove the difference with frozen witnesses. Never improve the apparent metrics by suppressing unresolved intent or manually editing a generated artifact.
