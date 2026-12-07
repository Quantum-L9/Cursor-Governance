# ADR-109 (proposal): Typed Correction Reason — false, obsolete, contested

**Date:** 2026-12-06
**Decision owner:** Quantum-L9 memory architecture
**Applies to:** correction records (`corrects:<record_id>`) in `Quantum-L9/l9-graphiti-memory`
**Pinned to:** `l9-graphiti-memory@7e6568b2c77dd0c170902a052e655804200621a3`
**Origin:** CG-ARC-01 rev 3.2 G0 census (doc sha256 `bac179ed8bc2dda9ed69469f253013df00c9200747ab486698a57f452623a7d8`),
open item OPEN-1 / MD3 / D5. The master CTO and the independent assessor decided it as Memory-domain semantics.

## Status

Proposed. This is G0 output and has not been committed to the memory repository. Implementing it waits for the next
execution authorization. Merging this record on the default branch by the decision owner accepts it.

## Context

- A correction is an ordinary write. It needs WRITE only, does not retire or supersede the record it corrects, and
  readers only rank it above that record (`superseded-pending`). Source:
  `src/l9_graphite_memory/services/corrections.py:L11-L18`.
- The lifecycle vocabulary has no false, obsolete or contested state. Source:
  `src/l9_graphite_memory/contracts/enums.py:L41-L49`.
- A corrected record stays ACTIVE, searchable and projected indefinitely, because no maintenance path consumes
  `corrects:`. The generated-data context reports it as `invalidated=false`, and graph tools ignore corrections.
  Census gaps GAP-C1, GAP-C3 and GAP-C4.
- Live counterexample CX-1. Record af1e6aa4 was corrected by 002b342f. The supersede attempt was refused because
  superseding needs MAINTAIN (ADR-007), so af1e6aa4 remains ACTIVE and projected.

## Decision

1. A correction carries a required, typed `correction_reason` with one of three values: `false`, `obsolete` or
   `contested`. A correction without a valid reason is refused at admission.
2. **false**: the corrected record asserted something untrue. **obsolete**: the record was true and has been
   overtaken. For both, the corrected record is retired through the existing supersede lifecycle, which emits the
   projection retire intent (ADR-074). The supersede is performed by the deterministic maintenance path under its
   MAINTAIN grant, never by the correcting agent.
3. **contested**: the correction disputes the record without settling it. Both records stay ACTIVE. The contested
   record carries a ranking penalty in search, hydrate, the generated-data context and graph-evidence admission.
4. Agent principals do not receive MAINTAIN (MD4, unchanged; ADR-007 as amended). Retirement remains maintenance
   work.

## Consequences

- The record that was corrected is never edited in place. Its retirement is a lifecycle transition recorded in the
  append-only status events.
- GAP-C1 closes: false, obsolete and contested become distinct.
- GAP-C3 closes for false and obsolete: maintenance consumes the typed correction and retires the record.
- GAP-C4 requires every reader (generated-data context, graph tools) to honour the reason. This is part of the
  implementation lane.
- GAP-C2, "a correction needs no evidence", is not decided here. It stays open for the implementation lane.

## Not in scope

No code, schema or maintenance change is made by this proposal.
