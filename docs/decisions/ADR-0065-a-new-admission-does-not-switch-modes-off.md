# ADR-0065: A new admission does not switch modes off

## Status

Accepted

In force once the operator merges the pull request that adds it. Operator directive,
2026-12-26: "This can't be breaking every time new admissions occur." Supersedes, for session
reads only, the reading of EVPROV-CURRENCY-ADMITTED that makes a bundle unreadable the moment
a newer release is admitted.

## Date

2026-12-26

## Context

The committed projection bundles are cut from an admitted `Quantum-L9/.github` release. When a
newer release changes a record a bundle selects, that bundle's verifier reports `STALE`
(`NOT_CURRENT_AT_ADMITTED_HEAD`). Every mode treated `STALE` like a forged or unadmitted
bundle and loaded nothing. Rebuilding the bundles needs a compiler run, a pull request, CI and
a merge, so every admission switched off CTO, architect, planner and meta-planner mode, and
the default operating-plane binding of every session, for hours. It happened at v3.62.0,
v3.63.0 and v3.64.0.

Being behind is not being unadmitted. The earlier release keeps its own admission, its record
is never edited once cut, and `.github` treats a newer release as *activated* only when a
consumer binds to it (admission-lifecycle).

## Options Considered

1. **Read a bundle that is only behind at the release that admitted it, and say so**
   (chosen). The verifier, the bundle and the admission are the ones already trusted. Only
   the moment they are asked about changes.
2. **Keep blocking, and rebuild the bundles faster.** Rejected. Every admission would still
   be an outage until a compiler run, a pull request, CI and a merge finish. The rebuild tool
   (`tools/authority/reconcile_projection_bundles.py`) shortens that time but cannot remove it.
3. **Make the verifiers accept the previous release.** Rejected. CI, drift detection and
   publication use the same verdict, so a bundle left behind would stop failing anywhere and
   the rebuild would never be forced.
4. **Rebuild inside the admission itself.** Rejected. `Quantum-L9/.github` cannot write to its
   consumers, and a consumer's bundles need that consumer's own review and CI.

## Decision

1. **Verifiers do not change.** `STALE` stays `STALE` for drift, publication, merge and CI.
   No workflow passes the new option.
2. **A session may read a bundle that is only behind.** When a verifier says `STALE`, the mode
   asks the same verifier again against the authority as main stood just before the newest
   admission (`tools/authority/prior_release.py`). If it admits the bundle there, the
   projection loads with status `ADMITTED_AT_PRIOR_RELEASE`. If several releases landed, it
   steps back one admission at a time.
3. **Never silently.** The mode report, each loaded item and the SessionStart lines carry
   `rebind_pending`: the release read, the newer ones, and the repair command.
4. **These still refuse:** a forged, malformed or undecided bundle; one no earlier release
   admits; a projection the newest release removed; an earlier release whose record, evidence
   or decision record was edited or removed since (so a withdrawal takes effect at once); an
   authority that cannot be read; and `L9_ADMISSION_STRICT_ACTIVATION=1`.
5. **A Strategic Plan admission still needs current projections.** It is a durable decision,
   so `strategic_plan.py` refuses with `PROJECTIONS_NOT_CURRENT` while anything is behind.

Applies to all six projection modes, the planner's conditional projections and the host
default bindings.

## Consequences

- Between an admission and the rebuild, a session works from the previous admitted release.
  It does not see what the new release added or changed, and it says so.
- A release admitted to correct a harmful rule does not switch the old rule off by itself.
  Withdraw the earlier release, or set `L9_ADMISSION_STRICT_ACTIVATION=1`.
- Rebuilding the bundles is still owed after each admission. It is no longer an outage.
