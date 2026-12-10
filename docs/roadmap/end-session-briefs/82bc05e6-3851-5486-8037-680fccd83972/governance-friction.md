# CTO-STATE+SCE — governance friction and autonomy experiment record (CONV-STATE-12-10, 2026-12-10)

## Friction
1. **Auditor commission (CG#1623):** this check cannot be satisfied by a CTO the master seeded over MCP, because no operator-typed /lcto exists. The auditor was suspended org-wide later the same day.
2. **ADR-0052 footprint gate:** it refuses adding a lane spec or new evidence files to an existing PR. Builders worked around it by placing the spec inside an existing file, or by stacking a child PR (#23).
3. **CTO binding gate:** it refuses `tee` into the scratchpad and any write outside .l9/** or docs/roadmap/end-session-briefs. Variable-built paths are refused even when they resolve inside .l9.
4. **Sub-CTO publishing:** sub-CTOs cannot dispatch workflows or publish their own briefs, so both go through the master or a builder.
5. **Sonar private-LOC cap (CNV-7):** it silently cancelled every analysis on private repositories.
6. **Builder PR subscriptions:** subscribing to PR activity failed for several builders.

## Autonomy experiment (L9-AUTONOMY-001..003)
- **Resolved without escalation:**
  - ordering, with #14 as the keystone;
  - fold proofs, and closing #8/#10/#11/#13/#25;
  - #5 triage and close;
  - conf#20 close;
  - #21 lock staying at 575ed15, set by the frozen compiler pin;
  - test-completeness acceptance (186 vs 176, explained);
  - treating the c45df60 receipt as supporting evidence only.
- **Unnecessary escalation:** SCE #167 scope. The brief already said the compiler is consumed, not changed.
- **Foundation semantics that removed ambiguity:** SU-M13 (deployed evidence only); Route 1a for G8.
- **Genuine semantic gaps:**
  - fixture-ir@1 has no idempotency_key (.github #346);
  - the frozen compiler has no provenance classification for product-owned roots (OPQ-5 G1);
  - the frozen compiler does not read harness-surface v2;
  - no runtime-evidence@1 emitter exists for a deployed node.
- **Autonomous replans that helped:**
  - folding G8 into B4;
  - reusing B1 and B6 for new lanes;
  - the release-hold PR inside 15 minutes.
- **Constraints lost in delegation:**
  - "every check green" was ambiguous when the failing check belonged to an external vendor (Sonar);
  - #19's harness-surface v2 merge silently moved State past the frozen compiler. That should have been caught at the merge bar.
- **Founder interventions truly needed:** CNV-7 (Sonar), CNV-8 (v0.1.0), CNV-16 to CNV-19.
