# Lane CG-RELEASE-READINESS — campaign cg-consolidation-12-11

CTO session_017xwbxvJ7QdzetnFhzKPGCJ; master M-ASN-CG-295. Brief-Kind: builder.
Copy of the lane brief (`.l9/cto-mode/lanes/brief-CG-RELEASE-READINESS.md`, delivered by CTO ASSIGN).
Deliverable: [`../CG-RELEASE-READINESS.md`](../CG-RELEASE-READINESS.md).

## Spec

Operator, verbatim: "See what PR's can be merged and what issues are stale and can be closed I
wanna Cut a release for Cursor-Governance — it's on a box and Manus uses it — not immediately,
after some cleanup, but it's on the agenda".

This is pre-release cleanup. Nothing new is built and NO release is cut.

**(A) Open PRs.** Classify every open PR by the ownership test: a PR is ours if any of its commits
carries the trailer `Claude-Session: …session_017xwbxvJ7QdzetnFhzKPGCJ` or one from the master
session_017xwbxwDPvH4MJLZ28guzpY.
- Ours: give each one's state: merge-now, held (and on what), or close-as-superseded (with evidence).
- Not ours (the reliability CTO, session_01FYrDGXgUsiwoTgubfRH1DL; #2066?, #2063, #2056, #2055 and
  others): LIST ONLY. Never comment, merge, update or close.
- #1877 (roadmap docs, no trailer): identify its author and history, and recommend merge or close.
  Do not act on it.

**(B) Issues.** 172 are open; 11 have not been updated since before 2026-11-28. Triage every one:
- RESOLVED: provably fixed by a merged PR. Close it with ONE comment linking the PR number and merge
  SHA as evidence, ending with the Claude Code footer.
- SUPERSEDED or OBSOLETE: it references retired paths or tools (cite the removal PR or commit). Close
  it with the same kind of evidence comment and footer.
- STALE-NEEDS-DECISION: list it for the operator; do not close it.
- LIVE: keep it.

Close ONLY RESOLVED and SUPERSEDED issues, with evidence in every comment. Never touch an issue the
reliability CTO opened or is active on. REST only (`PATCH …/issues/<n>` state closed with
state_reason, `POST …/issues/<n>/comments`). If a close or comment is refused or prompts, stop that
item and list it.

**(C) Release-prep proposal, with NO cut.** The last release is v3.0.0. Propose the next version
(major or minor, judged by consumer-facing breaking changes); a changelog since v3.0.0 grouped by
intent; the release machinery to use (existing only); the blockers before the cut (held PRs, red
main checks, open LIVE issues tagged release-blocking); and a consumer note for the deployed box and
Manus (memory namespace and provenance, PR_REMEDIATE, the State switch, settings) with upgrade steps.

Deliverable: `docs/campaigns/cg-consolidation-12-11/CG-RELEASE-READINESS.md`, holding the PR table,
the issue triage table (number, title, class, evidence, action taken) and the release proposal.

## Lane decisions

- **Ownership by trailer.** The reliability CTO's lane PRs carry `session_01FYrDGVa1sSX6LpkrdxbRQw`,
  not the brief's `session_01FYrDGXgUsiwoTgubfRH1DL`; both were treated as not ours.
- **Close bar.** A RESOLVED close needs a merged PR whose change removes the reported cause AND
  merged after the issue's last report. One candidate failed that bar and stays open (#1700).
- **Evidence helpers.** Six read-only helper agents gathered evidence per issue batch; every
  verdict and every close is the lane builder's own, re-verified against the PR's merge record.
- **Changelog base.** The changelog counts from `v3.1.1`, the newest tag (v3.1.0 and v3.1.1 are tags
  without GitHub Releases), not from v3.0.0.
