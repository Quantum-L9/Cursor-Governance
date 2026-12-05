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

## D25 — Amendment A1: operational acceleration and flywheel commissioning (operator request 2026-12-04)

The operator asked, on 2026-12-04, to continue this campaign rather than replace it, with sharper
priorities: (1) trustworthy Intelligence deep-suite results and durable listener readback; (2) the
SDK finding-bundle producer and failed-run correlation, investigating Core's existing nightly-sink,
central-semgrep and artifact-handoff before proposing a producer; (3) T-PROBE on the public SDK path
and an evidence-backed source-detectable failure class; (4) RES-VALIDATE with genuine
fail-before/pass-after and independent validation; (5) SDK-EVAL-API through the owner decision
boundary; (6) feedback, packaging, outcome attribution and stabilization lanes without false
dependencies. The three Blue Sky analyses in Core PR #426 (`c532d5a6`) are the strategic destination,
not an authority (they claim none).

- `campaign.json` `frontier` is the ordered execution frontier; `FRONTIER.md` and the lane files are
  rendered from it. Equal ranks run in parallel; an order's own dependencies still bind.
- Reconciliation (`evidence/RECONCILE-2026-12-04.md` R1): every pinned head is unchanged and no order
  was dispatched, so no order is restarted, re-based or replaced.
- Report for every completed capability: evidence and revision, downstream capability unlocked, first
  real consumer, measured benefit where available, remaining blocker and its owner. Structural
  verification, merged code, a green fixture or publication is never operational acceptance (D23).

## D26 — Advisory intelligence before the loop closes

Useful advisory output starts now from capabilities that already run: the nightly-sink
`l9.finding-bundle/v1` artifacts for the promotion-canary repositories (order ADV-DIGEST). Every
advisory item names its run id, artifact, bundle revision and canonical rule id; it is advisory only
(D06), never a gate, an issue or PR in a consumer repository, or an effectiveness claim. A rule id seen
in two or more repositories is a *candidate* shared upstream cause until Meta/TOP read-only
intelligence (NF22) or Intelligence evidence confirms it.

## D27 — Dogfooding, Memory and future CEG consumption

- Qualified decisions, verified lessons and campaign handoffs are written to operational Memory with
  `memory.write_agent`, one atomic fact per record, only in namespaces the agent is granted. Until
  NF15/NF20 are fixed that is `cursor-governance` and `l9-ci-core`; a refused namespace is reported as
  a gap, never rerouted.
- The Intelligence corpus stays the owner of native engineering evidence and its learning lifecycle;
  Memory records point at corpus or run identities and never copy corpus records. CI must never depend
  on Memory being up (Blue Sky 02:346).
- Evidence identities and provenance (run id, head SHA, bundle revision, canonical rule id, event id)
  are kept stable and recorded in receipts so a future CEG L9-domain consumer can bind them. No CEG
  integration, new repository, new service or corpus migration is required for current success.

## D28 — Blue Sky proposals that touch Core

Topology-driven verification selection and downstream revalidation inside Core (Blue Sky 02:71,
02:89–119; NF21) are not orders in this campaign. If adopted later, they ship disabled by default
behind a Core-held admission list, tool-internal, after a joint reservation of the D21 admission files
with the sibling campaign, and only if they satisfy D19.

## Operator decisions recorded during A1 (CTO decisions record)

The CTO session keeps the operator's answers in its own `decisions.json`, numbered D1, D2, … apart
from this pack's D01–D28. Its D10 and D13 are **not** this pack's carried V3 D10 (Intelligence
deployment reuse) or D13 (teachability), which stay in force unchanged. They are cited below as
"operator decision D10", "operator decision D13" and "operator decision D14".

### Operator decision D10 — ADR 0026 accepted, with D24 (2026-12-04)

The operator's answer in the CTO session, verbatim:

> Approve ADR-0026 and D24.
>
> Accept the public stateless SDK evaluator boundary, LSP-owned session state, cancellation and diagnostic projection, and the proposed packaged ruleset restrictions.
>
> Reuse the existing SDK analysis pipeline. No duplicated analysis engines, private SDK imports, or SDK-owned editor sessions.
>
> Complete required CI and merge under existing governance, then immediately proceed with the bounded SDK implementation and downstream LSP integration. Prove actual editor-to-SDK analysis end to end.

- Subject: SDK ADR 0026, "A public, stateless source evaluator over the existing Semgrep provider"
  (`Quantum-L9/l9-ci-sdk` `docs/adr/0026-public-source-evaluator.md`, PR #159 merged as
  `6faf06a0da43cd4aab0de36cc7495ed1a7c6eb90`). The ADR's status block records the acceptance as
  campaign decision D10.
- Consequence in this pack: SDK-EVAL-IMPL implements the ADR, LSP-SDK-BIND binds the LSP to it, and
  E2E-EDITOR-SDK proves editor-to-SDK analysis end to end. The ADR's acceptance conditions are their
  witnesses, and each stays NOT_RUN until an independent agent repeats it (D23).

### Operator decision D13 — bounded Core CodeQL out-of-memory repair

The CTO asked the operator to approve a bounded Core CodeQL out-of-memory repair: keep all query
suites, CodeQL stays required, no breaking change or repin, `paths-ignore` only for committed
generated output, witness on meta-injector. The operator answered:

> yes

- Consequence in this pack: order CORE-CODEQL-OOM (Core #431, which supersedes #430), finding NF26.

### Operator decision D14 — ADR 0026 pack identity (pending)

Pending: asked 2026-12-05, not yet answered. The question and its options, verbatim as written in the
CTO decisions record:

> SDK owner: ADR 0026 pack identity. Intelligence pack_id is 'pack_'+64 hex (content hash, 69 chars) and its rule canonical ids are l9.debt.<hex>; SDK #161 implements pack_id as ^[a-z0-9][a-z0-9_-]{0,63}$ with rule ids <pack_id>.<name> and canonical PACK-<PACK_ID>-<NAME>, so no Intelligence pack can run through evaluate_source, and a content-hash pack_id cannot be embedded in its own rule ids. How should pack identity work?
>
> A: Amend ADR 0026: PackRuleset gains a stable 'namespace' (e.g. l9-debt) used for rule ids and canonical ids (l9-debt.<slug>, PACK-L9-DEBT-<SLUG>); pack_id/pack_version stay the content identity from PackContext and must accept the Intelligence format. Implement in a follow-up SDK PR after #161.
>
> B: Keep ADR as written; Intelligence changes its pack_id to a short stable slug and versions content via pack_version.
>
> C: Defer: INT-EMIT ships Path A only (reference the packaged L9-PYTHON-BROAD-EXCEPT, no pack rules); decide pack identity when the first pack-side rule is needed.

CTO recommendation: C.

- Consequence in this pack: INT-EMIT's authority names this pending decision; its pack identity is
  not settled until the operator answers.

### D24 note — merging ADR 0026 and its implementation

Under operator decision D10 above ("Approve ADR-0026 and D24 … Complete required CI and merge under
existing governance"), ADR 0026 and its implementation are merged under existing governance. D24's
other limits are unchanged: no release, tag, deploy, setting change, secret or production access, and
no Core change outside D19.

## Lanes added during A1

Six orders were added after publication by CTO or operator ruling. Each records its authority in
`campaign.json` and its rendered lane file: SDK-R1-COVERAGE (T-PROBE residual R1, SDK #160),
CORE-CODEQL-OOM (operator decision D13, Core #431), LSP-CONSENT-REMEDIATION (auditor-1's FAIL of LSP
#93 requirement 4 and LSP #94; LSP #95 merged as `7bac1ac5`), SDK-EVAL-IMPL (operator decision D10),
LSP-SDK-BIND and E2E-EDITOR-SDK (ADR 0026's follow-through). New acceptance cases T05, S12 and B07
are NOT_RUN; new findings NF25 and NF26 are dispositioned to their orders.

## Operator decisions reported during A2 (CTO decisions record, 2026-12-05)

The CTO's reconciliation of 2026-12-05 reports the operator decisions below. They are numbered in the CTO
decisions record, apart from this pack's D01–D28. Their verbatim text was not supplied to the
V4-RECONCILE lane, so it is UNKNOWN here. Each entry records only what the CTO reported and where the
pack applies it ([`evidence/RECONCILE-2026-12-05.md`](evidence/RECONCILE-2026-12-05.md)).

### Operator decision D14 — answer reported by the CTO (2026-12-05)

The CTO reports option C (defer: INT-EMIT ships Path A only, and pack identity is decided when the first
pack-side rule is needed). The pending entry above is kept unchanged as the record of the question and
its options. INT-EMIT's lane state names Path A.

### Operator decisions D12, D27 and D28 (as reported)

- **Operator decision D12 = B.** NF24 (the rule gap) is deferred, so K01, K02 and K08 stay BLOCKED.
- **Operator decision D27 = B.** It is applied to CORE-ATTEST, which stays BLOCKED on the Org admin.
- **Operator decision D28:B.** It is quoted in Core #434 and is the authority of the CORE-OBS-SHADOW
  lane record.

## Lanes recorded during A2

Three lanes ran without a lane file. Each now has an order in `campaign.json` and a rendered lane file:
- CORE-432 (Core #433, merged as `bf1e962b`);
- CORE-OBS-SHADOW (Core #434, `7d41ba9b`);
- CONF-G1 (l9-conformance #12, `42dcd69a`).

Their new acceptance cases S13, A07 and H06 are NOT_RUN. New findings NF27–NF31 are dispositioned; NF28 is
open and routed to the CTO. D23 is unchanged: a merge never sets PASS. The A2 status vocabulary is admitted
only with revision-bound receipts (`tools/verify_campaign.py`).
