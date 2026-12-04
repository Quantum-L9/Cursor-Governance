<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# Execution frontier — revision 4, amendment A1

Ordered by the operator's 2026-12-04 priorities (D25). Equal ranks run in parallel; an order's own dependencies still bind. Evidence: [`evidence/RECONCILE-2026-12-04.md`](evidence/RECONCILE-2026-12-04.md).

| Rank | Orders | Objective | Unlocks | First real consumer | Remaining blocker | Blocker owner |
|---|---|---|---|---|---|---|
| 1 | INT-DEEP | Trustworthy Intelligence deep-suite verdict (red x10 since 2026-11-24 on one test defect) | every Intelligence order's deep certificate; removes the V3 false-positive nightly certificate | Intelligence nightly (Deep nightly workflow) and INT-OUTCOME / INT-EMIT reviewers | none; acceptance needs a deep-apply dispatch on the fixed head | Intelligence lane (agent) |
| 1 | I-READBACK | Durable listener readback (201 is admission, not storage) | T03 real corpus support, INT-EMIT stop condition, every corpus claim | INT-EMIT (corpus-supported class) | host owner and storage root UNKNOWN | Ingress host owner (operator) |
| 2 | RES-FEEDBACK, RES-KNOWLEDGE | Real SDK evidence in failed-run feedback (producer found, NF17) | E09/E10 on a real failed run; knowledge documents with real findings for Intelligence | Intelligence corpus via resolver-feedback-listener | feedback-event schema field for absence (Intelligence owner); a bundle with >=1 finding | Intelligence owner |
| 2 | T-PROBE | Evaluator-control receipt and evidence-backed failure-class selection (A1 receipt R7: 49/49 canonical, 0 on held-out and decoy; class L9-PYTHON-BROAD-EXCEPT) | INT-EMIT input; T03 once I-READBACK lands | INT-EMIT; CEG (run 47301120016 ratchet co-cause) | independent repeat by a different agent (D23); owner acceptance of the class; NF23 SDK coverage, NF24 rule gap | SDK owner |
| 2 | ADV-DIGEST | Advisory intelligence before the loop closes (D26) | first dogfooding signal into CEG, EIE, Governance and SDK/Core campaigns | CEG campaign (nightly run 47301120016: 38 L9-PYTHON-BROAD-EXCEPT, +4 from #659/#664/#665) and EIE (3 occurrences) | Meta/TOP attribution UNKNOWN (NF22); CEG/EIE REST access refused in this session | sibling campaign / session repository grants |
| 3 | RES-VALIDATE | Independent, non-self-confirming repair validation (fail-before/pass-after) | V01-V05; R gate's independent validation | R phase recovery proof | none | Resolver lane (agent) |
| 3 | SDK-EVAL-API | Proposed ADR for the public evaluator API; acceptance at the owner boundary | B01/B02, INT-EMIT, real LSP binding | INT-EMIT and LSP-EMIT | ADR acceptance | SDK owner |
| 4 | INT-OUTCOME, LSP-PKG, INT-LISTENER-REPIN, LSP-EMIT | Outcome attribution and packaging (independent of 1-3) | M01-M06, L11, LSP-EMIT | LSP installed wheel outside checkout | LSP-EMIT waits LSP-PKG merge; repin waits RES-FEEDBACK merge | merge authority (operator) |
| 4 | CORE-419, CORE-SHADOW, SDK-154, S-MYPY | Core/SDK stabilization, no consumer ripple (D19) | S03-S05, S09, S10 | fleet PR checks | CORE-SHADOW stacks on #420 (existing owner) | Core #420 owner |
| 4 | PR-ACTIVATE, CORE-DEEP-ADMIT | Standalone PR Repair CI (bounded proof) | PR01, PR05, S08; NF18 pr-repair L9 Analysis | pr-repair nightly | D21 sibling reservation; U11 owner decision | PR Repair owner / sibling campaign |
| 5 | INT-EMIT | Executable, evidence-selected prevention candidates (never fingerprints, D22) | K01/K02/K08 -> signed pack -> LSP detection | LSP-EMIT | T-PROBE class acceptance + NF24 rule-gap decision + SDK-EVAL-API accepted + I-READBACK | SDK owner / host owner |
| 6 | CORE-ATTEST, SDK-REL-2 | Owner decisions on control-plane attestation and SDK 2.0.0 release | G and A phases | Assurance seam test | owner decisions | Org admin; SDK + Assurance owners |

Launchable now, in frontier order: INT-DEEP, RES-FEEDBACK, T-PROBE, ADV-DIGEST, RES-VALIDATE, SDK-EVAL-API, INT-OUTCOME, LSP-PKG, CORE-419, CORE-SHADOW, SDK-154, S-MYPY, PR-ACTIVATE.
