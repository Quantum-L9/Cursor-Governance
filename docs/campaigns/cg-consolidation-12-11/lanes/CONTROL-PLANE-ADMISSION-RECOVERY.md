# Lane CONTROL-PLANE-ADMISSION-RECOVERY — campaign cg-consolidation-12-11

Agent 4 (control-plane integration), operator commission "Control Plane Projection Recovery and
Activation" and the master directive of 2026-12-13. One combined candidate, because each part blocks
the verification of the others.

## Why one candidate

With the admission loader broken, every admitted-mode verification was `BLOCKED
ADMISSION_RESOLVER_UNAVAILABLE`. Repairing the loader moves the admitted head from a v3.56.0 fallback
to the true head (v3.60.0, `a30491ef`). At that head, every projection a mode binds must be current
and admitted at the same time:

- architecture_intelligence (relock, #2112);
- evidence-provenance (relock, here);
- technical-coordination@3 and autonomy@1 (#2044).

In addition, the trusted replay must accept the regenerated receipts (#2030, #2011). No subset passes
`test_strategic_value_reach` against a real authority checkout. That is why this branch carries all of
them.

## Contents

| Part | Origin | What |
|---|---|---|
| Pinned sibling loader | #2077 (merged `1f2225a1`) | sibling modules from the same pinned commit |
| PINNED-SIBLING-MATERIALIZE | this lane | pinned modules get a real `__file__` over the hash-verified bytes, so `admission_runtime`'s legacy-reader subprocess runs; the admitted head resolves to v3.60.0 instead of falling back to v3.56.0 |
| Packet-era admission acceptance | this lane | see below |
| evidence-provenance@1 relock | this lane | STALE at v3.60.0; re-produced at `a30491ef`, profile and compose digests unchanged |
| ARCH-INTEL-RELOCK | #2112 (supersedes #2052) | architecture_intelligence at the v3.57.1 admission `3d8e88c6` |
| TRUSTED-REPLAY-TRIGGER + DCC-RECEIPT-REGEN | #2030 + #2011 | replay trigger and the regenerated contracts-conformance receipts |
| AUTONOMY-PROJECTION-REBIND | #2044 | technical-coordination@3 and autonomy@1 at the v3.59.0 admission `bf6016cb`; stale xfails removed |

## Packet-era admission acceptance

Above its cutover (v3.56.0), Quantum-L9/.github admits a release through its AdmissionDecisionPacket
and the owner's `ADMIT-SUBJECT` record. `admission_runtime` states "successor acceptance reads no
prose", and ADR-049 through ADR-052 stay "Proposed … Not accepted". The consumer's R3 rule read only
the ADR status line, so nothing admitted after v3.56.0 could bind.

`_packet_admission` accepts such a decision only when every one of these holds:

- exactly one `ADMIT-SUBJECT v<X> <tree> sha256:<digest> verify=PASS`;
- the ADR is for the same v<X>;
- the authority's own resolver classifies v<X> as `ADMITTED` at the independently resolved main tip;
- the release packet on main carries the same digest and `decision: admit`;
- the admission commit's `semantics/` tree is the approved tree;
- `admitted_revision` descends from the admission commit.

The prose path is unchanged.

Tests: `tests/skills/l9_coding_agent/test_packet_admission.py`. 8 of its 9 tests fail on the pre-fix
verifier.

Real-authority controls (`.github` main `56e0bb2`):

- the genuine ADR-051 record is admitted;
- a tampered digest, the wrong release, a missing subject, a revision before the admission and a
  tampered tree are each refused with their own reason.

## Evidence (`.github` main `56e0bb2`, managed non-shallow authority checkout)

- Admitted-mode verify: all 12 projection bindings are `ADMITTED_AND_CURRENT`.
- `test_strategic_value_reach::test_effective_view_reach_through_the_real_mode_tool`:
  - result: architect, cto and planner all `ACTIVE`;
  - runtime: 3 passed in 1241 s;
  - on main, all three fail with `ADMISSION_RESOLVER_UNAVAILABLE`.
- `coding_agent_mode.py on`: `ACTIVE`; on main it is `BLOCKED ADMISSION_RESOLVER_UNAVAILABLE`.
- The bundle producer `--check` is current for:
  - architecture_intelligence @ `3d8e88c6`;
  - technical-coordination@3 and autonomy@1 @ `bf6016cb`;
  - evidence-provenance @ `a30491ef`;
  - contracts-conformance @ `acbd296b`.

## Operational note

The first admitted-head resolution in a process costs about 60 s, because the authority runtime
derives each successor's subject. Later calls in that process are cached (0.1 s).

A full mode activation therefore takes several minutes. This does not change correctness. It is
recorded for the factory restart decision.
