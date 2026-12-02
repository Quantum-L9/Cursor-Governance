# CTO Directive: Freight & Weight Policy Ownership

**Date:** December 1, 2026  
**Campaign:** LAST-MILE-MATCHING-2026-11-30  
**Audience:** Master CTO, CEG CTO, Odoo CTO; EIE and Gate CTOs for interface alignment  
**Status:** Operator-intent clarification; not an implementation, merge, or deployment authorization

## Bottom Line

The freight-versus-weight commercial viability policy belongs in Odoo (`cryptoxdog/IB-Odoo_19`), not Cognitive.Engine.Graphs. CEG remains a domain-neutral graph and scoring engine that can execute generic distance, filtering and scoring primitives without owning the plastics-specific business rules that select their parameters.

## 1. Operator intent and decision

The operator's December 1 instruction was: "weight / freight domain logic belongs in Odoo not https://github.com/Quantum-L9/Cognitive.Engine.Graphs". The commercial objective remains unchanged: identify geographically and economically viable buyers for a given load. The correction is to **ownership and placement**, not abandonment of the objective.

Do not interpret a later approval of the tier values as approval to implement freight economics or plastic-load policy inside CEG. Keep the existing CEG `l-viability` lane on HOLD while its scope is reconciled. Do not release its existing specification as written.

This clarification supersedes the assumption that the plastic freight/weight policy is a CEG-owned responsibility. It does not silently amend an already-frozen wire contract, approve unresolved V-decisions, reopen completed work, or lift the operator's campaign halt.

## 2. Responsibility boundary

| Responsibility | Owner and required boundary |
|---|---|
| Actual load weight, units, load quantity, commercial context, product and freight data | Odoo owns the business records, interpretation and authoritative observed inputs. |
| Weight-to-distance tier policy, interpolation, limits, missing-weight treatment, defaults, clamping, admin tuning and policy version | Odoo owns the policy and its decisions. CEG must not invent or independently maintain PlasticOS defaults. |
| Freight rates, estimates, freight cost per pound, buyer price, net-back, margins and commercial viability thresholds | Odoo owns the economic interpretation and commercial decisions. EIE may supply evidence-backed estimates through existing admitted contracts; estimates must not replace authoritative observations. |
| Geographic distance, generic distance filtering, generic decay/plateau/cutoff and scoring operations | CEG owns reusable domain-neutral execution where required and admitted. No plastics-specific branching, policy tables, economic formulas or default commercial policy. |
| Enrichment and inference | EIE acquires and qualifies evidence; it does not own the freight policy. |
| Authentication, authorization and transport | Gate conveys admitted requests and responses without interpreting the commercial policy. |

CEG may preserve and query properly declared data such as weight or distance through its normal graph capabilities. The restriction is on business-policy ownership and execution of plastics-specific economics, not on representing ordinary numerical facts or applying generic caller-supplied constraints.

## 3. Preserve the commercial intent already recorded

The held CEG design note records V4 as settled by the operator. Preserve these tier values as the business-policy baseline, not as CEG-owned defaults:

| Load weight | Full distance score through | Maximum distance |
|---:|---:|---:|
| 12,000 lb | 200 mi | 200 mi |
| 20,000 lb | 300 mi | 300 mi |
| 40,000 lb | 300 mi | 500 mi |

The previous design proposes linear interpolation between tiers and endpoint behavior outside the tier range. Its examples are 16,000 lb -> 250 mi full/maximum; 30,000 lb -> 300 mi full, 400 mi maximum. Preserve these as existing design evidence, subject to the recorded decision state. The policy may evolve only through the Odoo owner and appropriate operator approval. Do not promote the remaining open V-decisions to approved defaults.

## 4. Recommended realization seam (proposal, not a new frozen API)

1. Odoo resolves the applicable load, authorized policy, units, and input validity. It determines the commercial limits and, when required, freight/net-back economics.
2. Odoo passes only the necessary resolved generic distance/filter/score parameters or derived values through an existing admitted interface. CEG applies graph traversal, distance computation, filtering and scoring; it does not need to know why a particular distance limit was selected.
3. Odoo retains policy provenance and the commercial explanation of the result. CEG provides its normal execution evidence; Gate preserves authenticated transport.

Prefer existing CEG primitives and the existing Odoo matching/configuration owners. If the current interface cannot express the needed operation, demonstrate the exact gap before proposing a minimal generic extension. A generic primitive is justified by reusable semantics, not merely by renaming a PlasticOS rule. Do not add a new service, framework, parameter language or scoring type by default. Resolve and preserve any existing locked contract; route a required shape change through a separately authorized architecture revision.

## 5. CTO reconciliation requested

- **Master CTO:** record this operator ownership correction through the existing campaign/decision authority. Retain the history of M8 and V1-V12 and mark affected prior placement assumptions superseded; preserve V4's settled values. Reconcile the active lane, design note, decision ledger and end-session handoff. Respect the current halt and existing approval boundaries.
- **CEG CTO:** leave `l-viability` held as written. Identify what, if anything, remains a genuinely necessary domain-neutral CEG capability after Odoo resolves the policy. Reuse existing primitives first; propose only proven generic gaps. Do not dispatch the original CEG implementation paths simply because the lane was previously specified.
- **Odoo CTO:** inspect the current Odoo matching and logistics/configuration owners in `cryptoxdog/IB-Odoo_19`. Return the smallest suitable Odoo-owned plan for the freight/weight policy, settings, economics and integration seam; do not invent a module or duplicate existing rules. Identify open commercial decisions and migration needs separately.
- **EIE and Gate CTOs:** review only affected admitted data/transport interfaces if a material dependency is found. No policy ownership transfer to either engine and no unrelated changes.

Do not alter L5/L10, the two-writer guards, the existing deployment acceptance matrix or other closed lanes as part of this clarification. Do not introduce a new release prerequisite unless a verified dependency requires it.

## 6. Acceptance criteria for the revised plan

- Every freight/weight commercial rule and default has one identified Odoo owner. No duplicate policy in CEG code, CEG-owned PlasticOS pack defaults, or other engine configuration.
- A change to an authorized Odoo distance tier or freight assumption changes commercial behavior without a CEG code change or release, provided the admitted generic interface already supports the parameters.
- CEG remains usable by an unrelated domain with no plastic weight tiers, freight rates or net-back concepts. Any retained engine primitive passes domain-neutrality and backward-compatibility checks.
- Missing, invalid and out-of-bounds business inputs are handled under explicit Odoo policy; CEG does not silently substitute a plastics-specific fallback. The existing frozen response vocabulary is reconciled explicitly rather than edited by implication.
- Revised plans identify exact existing owners, affected contracts, open decisions, minimal tests (including boundary, missing-weight and policy-change cases), and any actual dependency on CEG capabilities. No implementation-readiness claim until the relevant authority, source and interface evidence are verified.

**Return to the operator:** a concise ownership reconciliation, disposition of the held CEG lane, proposed Odoo-owned scope, any indispensable generic CEG delta, and the genuinely unresolved decisions. This brief requests clarification and planning only. No code, repository, publication or deployment action is granted by it.

## 7. Evidence and limits

Read-only GitHub evidence, pinned to the merge of CEG PR #641 (`1f849d233f244419ac1b7599f812bb89a232f6d9`):

- [CEG end-session handoff, PR #641](https://github.com/Quantum-L9/Cognitive.Engine.Graphs/pull/641): records `l-viability` as HOLD pending operator decisions.
- [Held lane specification](https://github.com/Quantum-L9/Cognitive.Engine.Graphs/blob/1f849d233f244419ac1b7599f812bb89a232f6d9/docs/campaigns/last-mile-11-30-26/lanes/l-viability.md): proposes CEG engine changes and records the frozen `parameter_groups.viability` response vocabulary.
- [Freight-versus-weight design note](https://github.com/Quantum-L9/Cognitive.Engine.Graphs/blob/1f849d233f244419ac1b7599f812bb89a232f6d9/docs/campaigns/last-mile-11-30-26/viability-rule-2026-11-30.md): records `plasticos.viability/v2`, tiers, proposed interpolation/validation, V4 settled, other open decisions and a future net-back proposal.
- [Odoo repository](https://github.com/cryptoxdog/IB-Odoo_19): designated business-policy owner by operator direction.

The source lane is a held design, not evidence of implemented freight functionality. This brief records explicit operator intent and proposes a bounded way to reconcile it. Current Odoo implementation/module placement, canonical L9 authority/projection validation, and exact interface sufficiency have not been independently established. No canonical record or repository was changed in preparing this document.

**Next highest-leverage move:** record the placement decision in the existing campaign authority and replace the held CEG scope with an Odoo-owned policy plan plus only indispensable generic engine obligations, if any. Keep implementation held until the appropriate operator gate.
