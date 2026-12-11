# Governance brief — sub-CTO CEG / EIE / Gate, conv1210 (2026-12-10)

## Experiment record (ACTIVE AUTONOMY DIRECTIVE, L9-AUTONOMY-001..003)

### Decisions resolved without escalation
- Found that the CEG release run lives in l9-repo-template, not CEG, from CEG #755's body.
- CEG-ANALYZE: the Dependabot-secret cause was already settled by l9-ci-core lane L3 and governance decision 2026-12-02, so no code change was made.
- GATE-SEAM design choices: hex password; logs on failure; a scan gated per producer step; the overlap with #116 resolved without stacking.
- The cancelled `pr / body` run on #757 was treated as superseded, because a later success ran on the same head (concurrency cancel).
- The org-seeded CODEOWNERS on Gate #46 was accepted as org policy (rung 0) and flagged; the master confirmed.
- CEG-RATCHET: chose a Core waiver over pinning against Core's `@v2` contract. That was later superseded: the waiver ledger cannot carry it, so it became an operator dismissal.
- Production evidence was closed by census (no deployed surface) rather than by opening a lane.
- Capacity: when new sessions were refused, an idle builder was reused (EIE-488 reassigned to SDK-PIN-EIE).

### Escalations and their root causes
- **CNV-2, auditor commission:** an mcp-seeded sub-CTO has no operator-typed /lcto event, so the auditor's COMMISSION CHECK cannot pass. The operator then suspended the legacy auditor. Root cause: the launch-record design assumes operator-launched CTOs.
- **CTO-CI release-runner fix:** owned by another repository. Necessary.
- **CNV-7, SonarCloud cap:** an org plan limit. Resolved by the operator turning automatic analysis off.
- **CNV-9, Dependabot secret:** an operator credential. Deferred.
- **EIE #488, H1 vs Core judge:** a recorded operator decision conflicts with a blocking Core gate. Parked without an operator ask.
- **Unnecessary escalations:** none identified. Each escalation needed operator authority or a repository outside this CTO's scope.

### Foundation semantics that removed ambiguity
- validation-and-correctness (fail closed on missing required input) settled that the CEG ledger test is correct and must not be weakened.
- FIX-FIRST settled that Sonar and dep-audit failures must be resolved, never accepted.

### Constraints lost or misread in delegation
- ONE PR PER LANE (the spec rides the lane PR) vs the ADR-0052 footprint check (no new file on an existing PR): a spec on an existing PR needs a stacked child (#587, #119).
- The `/end-session` commands use `python -c`, `PYTHONPATH=` and `$PY` forms that the swarm-child gate refuses.
- Briefs for a lane with no PR cannot be published, because `ops.reports.publish handoffs` needs a make-pr receipt.
- ARCHIVE-CHECK flags leftover scratch clones and asks for the human-only `L9_GIT_DESTRUCTIVE_AUTHORIZED`. Container discard at archive makes the deletion unnecessary.
- A CTO cannot publish its own end-session briefs: its role gate blocks `git switch -c` and writes to a separate worktree. Delegated to a builder (master-authorized).

### Friction (CTO role)
- The CTO write gate refuses scripted read loops (variables, `python3 -`, scratch `mkdir`) and parses `2>&1` as a write path, which forces literal per-call reads.
- REST: the code-scanning alerts API returned 403 to builders, and the deployments and environments API paths are blocked by the proxy.
- The host session concurrency limit refused 4 launches until other CTOs archived builders.

### Founder interventions that were necessary
- Narrowing the scope (dropping Website).
- Turning SonarCloud off org-wide.
- Suspending the legacy auditor and setting the new merge bar.
- The master dispatching the release.
