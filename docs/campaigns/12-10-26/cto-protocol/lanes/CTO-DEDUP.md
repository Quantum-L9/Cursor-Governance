# CTO-DEDUP — delete duplicated specialist methodology from the CTO protocol surfaces

Authority: Convergence Day §5 (`docs/campaigns/convergence-qualification-activation/01-december-10-convergence-day.md`),
row "CTO Protocol: Delete duplicated specialist methodology"; target "Thin CTO: commission ·
coordinate · consume evidence · integrate". Architecture frozen: no new feature, primitive,
telemetry or receipt family. Governing law: L9-OWNER-001 (one authoritative owner per concept;
a mirror is not a second source) and L9-MONOTONIC-001, from `l9.source/authority-model@1`,
`l9.projection/coding-agent-execution@1`, bundle @acbd296b0714 (`.github` @55eb7aad).

## Rule applied

A passage is removed only when (a) it says how a specialist implements, tests, remediates or
audits, (b) another artifact states the same rule, and (c) removing it takes away no authority
boundary (merge, deploy, secrets, `.github`, admission, C1, reporting, NESTING, pool cap) and
leaves no rule without a statement. A passage pinned on every surface by an operator
persistence directive (PROTO-PERSIST, 2026-12-08: "i want all changes to cto protocol and
cto-pec protocol made Persitent") is kept, because that directive makes the copy the
requirement.

## Inventory

| # | Passage | Owner | Kind | Decision |
|---|---|---|---|---|
| 1 | `governance/cto-mode/MODE.yaml` `invariants.audit_runs_alongside_ci`: pure-merge definition ("whose tree equals the tree of git merge-tree --write-tree B A") | `ops/autonomy/merge_policy.py` PR-P B2 (module doc, `MergeFacts`), plus `cto_mode.py` `AUDIT_VERDICT_INSTRUCTION` ("A pure merge of the base onto a head you passed gets a verdict at the new head, carried from the audited one") | contradiction (tree equality vs merge_policy's per-path test) | **replaced** by a reference |
| 2 | same invariant: "The auditor verifies every cross-engine wire claim … never against the CTO's relay or a brief's paraphrase" | `cto_mode.py` `AUDIT_VERDICT_INSTRUCTION` ("Verify every cross-engine wire claim against the peer's code at its pinned SHA, never against the CTO's relay or a brief's paraphrase") | verbatim | **replaced** by a reference |
| 3 | `MODE.yaml` `child_brief_must_include` "OWN THE PR: subscribe at publication; fix CI and real review findings and resolve every thread" | `MODE.yaml` `child_system_prompt` OWN YOUR PR, rendered verbatim into every child launch prompt | paraphrase | **replaced** by a reference; the ready/idle/ASSIGN commissioning tail kept |
| 4 | `commands/lcto.md` "Cross-engine claims. The auditor verifies each cross-engine wire claim against the peer's code at its pinned SHA." | `AUDIT_VERDICT_INSTRUCTION` (as #2) | paraphrase | **replaced** by a reference |
| 5 | `commands/lcto.md` check-in "a pure merge of the base onto an audited head needs no re-audit" | — | CTO coordination (which heads the CTO relays), verbatim with `MODE.yaml check_in` | kept: not methodology |
| 6 | `commands/lcto.md` "the publishing agent owns its PR until it is ready to merge" | `MODE.yaml invariants.publisher_owns_its_pr` | protocol summary | kept: CTO-level summary of the invariant the CTO enforces |
| 7 | `commands/lcto.md` `one_pr_per_lane` (auditor delivers failing tests on the lane PR) | `MODE.yaml invariants.one_pr_per_lane` | paraphrase | kept: pinned (`test_cto_mode.py` one_pr_per_lane tests); binding lane rule the CTO commissions |
| 8 | `commands/lcto.md` AUD-PATCH-ROUTE | `MODE.yaml invariants.auditor_patch_route`; `coding_agent_binding_gate.py` | paraphrase | kept: carries the `cto-grants.json` admission anchor (authority boundary); pinned (`test_aud_mode_invariant.py`) |
| 9 | AUDIT HELPERS in `commands/lcto.md`, `commands/lcto-pec.md`, `governance/lcto-pec-mode/MODE.yaml` | `MODE.yaml invariants.audit_helpers` | verbatim | kept: PROTO-PERSIST pins it on every surface (`test_cto_proto_persist.py`); `LCTO_PEC_PROMPT_REQUIRED` (`cto_mode.py`) fails the contract load without it |
| 10 | IDLE STAND-DOWN steps in the same three files | `MODE.yaml invariants.idle_stand_down_then_fresh_relaunch` | verbatim | kept: PROTO-PERSIST pin on every surface; `LCTO_PEC_PROMPT_REQUIRED` |
| 11 | `MODE.yaml child_system_prompt` THEN /coding-agent MODE: authority-checkout resolution order | `ops/scripts/coding_projection_status.py` (code) | paraphrase citing its owner | kept: `governance/coding-agent-mode/MODE.yaml` does not state it, so the child prompt is the child's only instruction; PR #1854 also edits that prompt |
| 12 | `MODE.yaml invariants.audit_runs_alongside_ci` "never launches a review subagent", "one at a time" | auditor_system_prompt AUDIT | verbatim | kept: `invariants.audit_helpers` supersedes it by quoting it; the legacy auditor workflow is suspended, not retired |

The governance/coding-agent-mode, governance/auditor-mode and their `*_mode.py` controls only
bind projections, so they own none of these rules. The skills (`l9-pr-remediation`,
`l9-pr-audit`, `l9-coding-agent`) restate none of them verbatim.

## Changes (before → after)

1. `MODE.yaml invariants.audit_runs_alongside_ci`
   - before: "A head H that is a merge commit whose parents are an audited head A and the base tip B, and whose tree equals the tree of git merge-tree --write-tree B A, is a pure merge of the base: the auditor posts a verdict for H carried from A without re-auditing. Any other new head is audited again. The auditor verifies every cross-engine wire claim (a field, key, payload or interface another engine produces or consumes) against that peer's code at its pinned SHA, never against the CTO's relay or a brief's paraphrase (item 2; witness: the EIE N17 key defect)."
   - after: "A pure merge of the base onto an audited head carries that head's verdict without re-auditing; ops/autonomy/merge_policy.py (PR-P B2) owns what proves a pure merge. Any other new head is audited again. How the auditor carries a verdict and verifies cross-engine wire claims is owned by its launch prompt (ops/autonomy/cto_mode.py AUDIT_VERDICT_INSTRUCTION; item 2, witness: the EIE N17 key defect)."
2. `MODE.yaml child_brief_must_include`
   - before: "OWN THE PR: subscribe at publication; fix CI and real review findings and resolve every thread until ready to merge; then CTO-STATUS: ready-to-merge and idle; new work only by CTO ASSIGN."
   - after: "OWN THE PR: owned by child_system_prompt OWN YOUR PR (how the PR is repaired until ready to merge); then CTO-STATUS: ready-to-merge and idle; new work only by CTO ASSIGN."
3. `commands/lcto.md` Cross-engine claims
   - before: "The auditor verifies each cross-engine wire claim against the peer's code at its pinned SHA."
   - after: "Owned by the auditor's launch prompt (`cto_mode.py` `AUDIT_VERDICT_INSTRUCTION`); the CTO relays no paraphrase of a peer's wire."

No authority boundary is touched. Each removed rule is still stated by its owner, in the text
quoted above.

## Pins

`tests/ops/autonomy/test_cto_mode.py`:
- `test_audit_runs_alongside_ci_and_ready_is_reported_on_arrival`: the `git merge-tree --write-tree B A` pin now pins the merge_policy.py reference, the `AUDIT_VERDICT_INSTRUCTION` reference, and the owner's own text.
- `test_publisher_owns_its_pr_and_the_cto_never_remediates`: now also pins the OWN YOUR PR reference in the brief and the subscription sentence in the rendered child prompt.

## Overlap

These hunks are outside PR #1681's (`MODE.yaml` audit_helpers tail, prompts, transport;
`commands/lcto.md` §PROTO-PERSIST tail), outside PR #1854's (child prompt REPOSITORIES),
outside `read_only_repository_access`, and outside the projection and BOUNDED_REPLANNING
references. They were probed with `git merge-tree --write-tree` against #1681's head and
origin/main.
