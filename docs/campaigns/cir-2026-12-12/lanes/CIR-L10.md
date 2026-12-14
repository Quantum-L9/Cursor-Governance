# CIR-L10 — audit bundle is evidence when provided, never a universal hard dependency

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). Operator decision CIR-D1, answer A (2026-12-12),
relayed by the CTO; REBIND CIR-A34 after CIR-L12 (CG#2077).

Base: `origin/main` @ `431e3db2`. Governing projection: `l9.projection/coding-agent-execution@1`
(`.github` @ `56e0bb25`), mode ACTIVE. Contracts applied:
`l9.contract/assurance-and-verification@1` (`unknown_or_unverified_as_verified` forbidden) and
`l9.contract/evidence-and-receipt@1`.

## Operator directive (verbatim)

> Independent auditor PASS at the current PR head, supported by actual verification evidence and
> green CI, is sufficient for this campaign. [...] Remove the universal hard dependency on
> machine-verified audit bundles for ordinary audited merges. Preserve independent audit judgment,
> exact-head binding, FIX-FIRST, review resolution and applicable merge authorization. Verify
> structured audit bundles when provided, but do not block otherwise eligible merges solely because
> a bundle is unavailable. Preserve stricter evidence requirements wherever a separately governing
> contract explicitly mandates them. Do not misrepresent unavailable evidence as verified. Do not
> make F-AUD-DCB admission a universal prerequisite for engineering execution. [...] No new
> architecture, no additional approval layers, no duplicate machinery.

## Root causes (at base `431e3db2`)

1. **The pending Bind was always a blocker.** `skills/l9-pr-audit/scripts/swarm_audit.py`
   `conclusion()` prepended `bind:F-AUD-DCB` to every bundle's blockers. No bundle could conclude
   `NO_FINDINGS` while F-AUD-DCB is unadmitted in `Quantum-L9/.github`.
2. **A PASS without a bundle was refused, twice.**
   - `ops/autonomy/audit_verdict.py` `verify_skill_evidence` refused a PASS citing no
     `Audit evidence:` line (`AUDIT_EVIDENCE_MISSING`, CTO REMEDIATE 1920).
   - It also required `NO_FINDINGS` for a PASS, which (1) made unreachable.
   - `ops/autonomy/merge_policy.py` `evaluate` (l.1543-1553) repeats the missing-bundle refusal
     on its own (`SKILL_EVIDENCE_MISSING`).
   - `cto_campaign.ready_check` reads `merge_policy.evaluate`, so every campaign PASS was refused
     (CG #2055/#2056/#2063/#2066, Core #568/#569).
3. **The governing text stated the hard requirement:** `skills/l9-pr-audit/SKILL.md` lifecycle
   step 1 (Bind) and step 7 (Conclude).

## Change (existing owners only)

- **`swarm_audit.py`**
  - `conclusion()` no longer lists the pending Bind among blockers.
  - `pending_bindings()` names it from the skill's own `BIND` record, so the binding check is kept
    and reported.
  - `verify` accepts both the current conclusion and the one a pre-CIR-L10 bundle recorded
    (`legacy_bind=True`). Bundles already cited by verdicts keep verifying, and any other edit
    still fails.
- **`audit_verdict.py`**
  - A PASS citing no bundle is no longer refused.
  - A cited bundle is re-verified exactly as before.
  - A PASS over `UNRESOLVED` is accepted only when the pending Bind is its sole blocker, which
    happens only for a pre-CIR-L10 bundle.
  - New helpers `evidence_class(record)` and `pending_bindings()`. The latter reads the real
    skill module, not the test-substitutable verifier seam.
- **`cto_campaign.py`**
  - `ready_check` output gains `audit_evidence` (`audit_evidence_class`) and `pending_bindings`.
  - The `READY` line prints both.
  - No parameter of `ready_check` changed (`test_cto_fix_first` pins them).
- **`SKILL.md`:** dated in-place amendments to lifecycle steps 1 and 7.
- **`merge_policy.py`** (footprint added by CTO ANSWER CIR-A35): the duplicate
  `SKILL_EVIDENCE_MISSING` refusal in `evaluate` is deleted, and its docstring and the
  `SKILL_EVIDENCE_*` comments are amended. Every record reaching it, a carried pure-merge PASS
  included, came through `audit_verdict.verify`, which re-verifies any cited bundle.
- **`references/swarm-auditor-profile.md`** and the `conclusion.description` in
  **`schemas/swarm-audit.schema.json`** (CIR-A35): dated amendments, so the docs do not
  contradict the law. The schema's `blockers` pattern is unchanged, because legacy bundles list
  `bind:F-AUD-DCB`.

## Footprint

`docs/campaigns/cir-2026-12-12/lanes/CIR-L10.md`, `skills/l9-pr-audit/scripts/swarm_audit.py`,
`ops/autonomy/audit_verdict.py`, `ops/autonomy/cto_campaign.py`, `skills/l9-pr-audit/SKILL.md`,
`tests/skills/l9_pr_audit/test_swarm_auditor_profile.py`, `tests/ops/autonomy/test_audit_verdict.py`,
`tests/ops/autonomy/test_ready_check_revision_bound.py`; added by CTO ANSWER CIR-A35:
`ops/autonomy/merge_policy.py`, `tests/ops/autonomy/test_merge_policy.py`,
`skills/l9-pr-audit/references/swarm-auditor-profile.md`,
`skills/l9-pr-audit/schemas/swarm-audit.schema.json`.

## Acceptance criteria and evidence

| # | Criterion | Test |
|---|---|---|
| 1 | Bare PASS by a registered auditor, green CI, live head: ready; `audit_evidence: auditor-judgment (bundle not provided)` | `test_ready_check_revision_bound.py::test_a_bare_pass_at_the_live_head_is_ready_as_auditor_judgment`; `test_audit_verdict.py::test_a_pass_without_evidence_rests_on_auditor_judgment` |
| 2 | A cited bundle is still re-verified; one that fails verification or concludes FINDINGS still blocks | `test_audit_verdict.py::test_a_pass_over_a_clean_bundle_stands_with_the_bind_pending`, `::test_a_hand_edited_conclusion_is_unverified`, `::test_a_pass_over_a_findings_bundle_is_contradicted` (unchanged); `test_ready_check_revision_bound.py::test_a_pass_citing_a_bundle_that_does_not_verify_is_not_ready`, `::test_a_pass_citing_a_verified_bundle_is_classed_verified` |
| 3 | The unadmitted Bind is reported, never a blocker by itself; real Unknown or undispositioned items block | `test_swarm_auditor_profile.py::test_conclude_binds_a_complete_judgment_and_reads_the_source_only`, `::test_unknown_and_undispositioned_items_stay_blockers`, `::test_the_pending_bind_is_reported_never_assumed_bound`, `::test_a_bundle_concluded_before_cir_l10_still_verifies`, `::test_verify_rejects_an_assumed_canonical_binding` (unchanged); `test_audit_verdict.py::test_a_pass_over_an_unjudged_bundle_is_still_unresolved`, `::test_a_pass_over_a_pre_cir_l10_bind_only_bundle_stands` |
| 4 | A separately governing contract that mandates a bundle keeps it | **None exists.** A search of the repository (campaign packs, `ops/config`, `governance/`, MODE.yaml, CANONICAL_LAW, AGENTS) found no machine-readable or normative declaration that mandates a swarm-audit bundle outside the superseded CTO REMEDIATE 1920 ruling. No flag or layer is invented. `AUDIT_EVIDENCE_MISSING` stays defined for such a contract. |
| 5 | Unchanged: exact-head binding, FIX-FIRST, auditor registration, review-thread resolution, merge authorization | Added: `test_ready_check_revision_bound.py::test_a_bare_pass_at_an_earlier_head_is_void`, `::test_a_bare_pass_never_stands_over_a_red_check`, `::test_a_bare_pass_by_an_unregistered_auditor_is_not_ready`; `test_audit_verdict.py::test_a_pass_without_evidence_keeps_exact_head_and_required_ci`. Existing and untouched (not in this lane's write paths): `test_stack_safe_merge_strict_rules.py::test_unresolved_threads_under_the_thread_rule_are_refused`, `test_stack_safe_merge_mqf.py::test_unresolved_threads_refuse_on_a_queue_base`, `test_merge_authority_switch.py` |

Full suite: NOT RUN (gate). Targeted runs only.

## Superseded-rule tests rewritten (test defects: they encoded CTO REMEDIATE 1920)

`test_merge_policy.py`:
- `test_enforce_refuses_a_pass_without_verified_skill_evidence` became
  `test_enforce_accepts_a_bare_pass_and_refuses_an_unverified_bundle`.
- `test_shipped_report_mode_reports_an_evidence_less_pass_and_does_not_block` became
  `test_shipped_report_mode_has_nothing_to_report_for_an_evidence_less_pass`.
- `test_a_pass_resting_on_an_unresolved_bundle_is_not_met` now uses an unjudged bundle, so the
  blocker is real work, not the Bind. New: `test_a_pass_resting_on_a_fully_judged_bundle_is_met_with_the_bind_pending`.
- `test_a_pass_without_a_bundle_is_never_met` became
  `test_a_pass_without_a_bundle_is_met_as_auditor_judgment`.
- `test_a_pure_merge_never_carries_a_parent_pass_without_evidence` became
  `test_a_pure_merge_carries_a_parent_pass_with_or_without_a_bundle`.

`test_audit_verdict.py`: the profile assertions in
`test_the_profile_offers_no_unverified_evidence_reference` now follow the amended profile. Each
rewrite keeps its original intent: a bad or unresolved cited bundle still refuses.
