# Decisions — CI Constellation Operational Convergence, revision 4

## Operator request (2026-12-03, summarized faithfully; constraints verbatim)

Build a closed operational loop: real CI failure → SDK evidence → diagnosis → authorized repair →
independently verified recovery → durable learning → executable prevention rule → signed defense pack →
Cursor detection → attributable effectiveness feedback. Consume the V3 pack whole, audit it recursively
against current source, and publish one execution-ready successor.

Binding constraints, verbatim from the request:

- "Do not manufacture missing projections, receipts, bindings, or authority."
- "Publication of the campaign does not authorize product implementation, remote repairs, merges,
  deployments, releases, governance mutations, or production access."
- "Do not label structural validation as semantic completeness. Do not label unexecuted product
  acceptance cases as PASS."
- "The separate Meta/TOP/Memory constellation campaign must remain protected."
- "Intelligence-generated candidates remain advisory until separately admitted for enforcement."
- "Do not guess Make targets, CLI commands, configuration keys, schemas, or paths."

## D01–D17 — carried unchanged

V3 decisions D01–D17 stay in force as written in
[`predecessor-v3/01-intent-and-decisions.md`](predecessor-v3/01-intent-and-decisions.md) (lines 19–42).
V4 re-read each against current source; none is contradicted by the 2026-12-03 discovery.

## D18 — One writer per write surface

Every repository path an order writes has exactly one owning order at a time.

- **CORE-SHADOW stacks on open Core PR #420** (`ad1f9e6d`), which already edits
  `tools/shadow_mismatch.py` and its test (NF01). It publishes with `PR_STACK=auto`; #420 merges first.
- **LSP-EMIT waits for LSP-PKG to merge** because both write `src/l9_debt_lsp/server.py`.
- **RES-KNOWLEDGE follows RES-FEEDBACK** on `resolver-feedback.yml`, and waits for a finding-bundle producer.
- **INT-LISTENER-REPIN waits for RES-FEEDBACK** to merge, so the pin names a real merged head.
- `tools/verify_campaign.py` fails on any two launchable orders sharing a path, or a path and its parent
directory, in one repository. Same-file overlap with an open PR outside the campaign is judged by
`make pr`'s merge-tree probe (rule 53), not by the verifier; a textual conflict routes to that PR's owner.

## D19 — Core must not ripple (operator constraint, memory record `33621db0`, verbatim)

> "if any changes to l9-ci-core will make downstream consumers fail ci or need a version bump or repin DO NOT DO IT"

A Core merge is fleet production (org ruleset 21895545 applies Core `main`). Every Core order (CORE-419,
CORE-SHADOW, CORE-DEEP-ADMIT) is limited to tool-internal behaviour or one admission row, and stops if
its diff would change any consumer's required check, input, facade or pin.

## D20 — Existing PRs are finished in place

SDK #154 (`agent/claude-code/sdk-pr-coverage`) and Core #419 (`ci-core-analyze-01/deep-guard`) are
completed on their existing branches in a worktree made with `worktree_add_wired.sh`, not replaced.
CORE-419 must give a D19 statement over #419's whole diff, not only its own fix. Core #418 and #420 keep
their existing owners; this campaign does not take them over.

## D21 — Shared Core admission files are reserved, not seized

`.github/nightly/deep-entrypoints.json`, `.l9/pr-classes.json`, `.l9/pr-test-scope.json` and
`.l9/promotion-canary.json` in Core are shared with the sibling Meta/TOP/Memory campaign. CORE-DEEP-ADMIT
writes one `l9-pr-repair` row only after that campaign releases or confirms the file, and only if the row
is absent.

## D22 — Fingerprints are not rules

A candidate that cannot execute through the public SDK evaluator is emitted `not_executable` and never
packed (K08). INT-EMIT waits for T-PROBE evidence and an accepted SDK-EVAL-API decision. Candidates stay
advisory (D06).

## D23 — Acceptance status

All 116 acceptance cases (104 preserved from V3, 12 new) are `NOT_RUN`. The verifier's PASS is
structural only. A case changes status only with a run id, command output or readback that a different
agent can repeat.

## D24 — What this publication does and does not authorize

It authorizes launching the READY_LOCAL / READY_STACKED orders as branches published through `make pr`,
including drafting the SDK-EVAL-API ADR with status Proposed; accepting it stays the SDK owner's decision.
It authorizes no merge, release, tag, deploy, organization or repository setting change, secret
provisioning, production access or Core change outside D19. Owner decisions and proof requests are
listed in [README.md](README.md#blocked-work-owner-decisions-and-proof-requests).
