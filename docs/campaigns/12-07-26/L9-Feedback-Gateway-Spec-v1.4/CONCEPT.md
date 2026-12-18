# L9 Feedback | Frozen concept v1.4

**Status:** FROZEN v1.4, 2026-12-07, on founder instruction. Supersedes v1.0 through v1.3. Final founder-directed realization handoff; no further concept work is requested. Incorporates the converged universal label candidate and the approved requirements-analyst prompt with P0–P3 as its impact vocabulary. Existing product ownership, private evidence path and intake-only boundary remain unchanged. This ZIP includes no code or runtime deployment. Cursor is the designated realizing agent: design the complete `workflow.json`, deploy it through the existing n8n API access, test it with the founder, debug until the actual service works, and deliver a verified employee link. Canonical admission, live environment verification and release acceptance remain realization obligations; no new product features are authorized.

Convergence interpretation: the founder's statement that only the prompt remained is taken as concept-level acceptance of the immediately preceding universal taxonomy, including `origin:user` (description: User Request) as the single replacement for the earlier literal label. No duplicate origin alias is required. This does not constitute canonical `.github` admission or authorization to mutate another repository.

## Objective

Convert imperfect employee feedback and experience in deployed Odoo into a precise, evidence-backed software improvement requirement. An employee uses one simple chat link, describes the problem in ordinary language, optionally uploads a screenshot, answers only material clarifications, and submits. A valid, open L9 issue is the terminal product. The founder sees investigated work downstream, not raw tickets.

The immediate need is real: visual and layout defects, broken controls, usability friction and requests for missing or improved behavior in the deployed Odoo application. The first users are nontechnical internal employees, not developers. They must not learn GitHub, issue templates, n8n, severity terminology, engineering ownership, or reproduction jargon.

## The hedgehog

**One interface. One transformation. One destination. One job.**

- Intake interface: existing n8n hosted chat, using the user's existing n8n account and API access.
- Transformation: conversational requirements analysis, optional image understanding, factual normalization, deterministic validation against the resolved L9 issue contract.
- Output: an open issue in the private product repository `cryptoxdog/IB-Odoo_19` containing the observed problem, desired behavior, context, impact, evidence references and explicit unknowns. No founder review before routine issue creation.
- Screenshot evidence: the same private `cryptoxdog/IB-Odoo_19` repository, under `docs/user-intakes/YYYY-MM-DD/<intake-id>/`. The date is the UTC submission date. No separate storage service. Preserve the user's chosen path; the safe branch/write mechanism is a release preflight obligation, not authorization to write a protected or deployment branch.
- `Quantum-L9/Cursor-Governance` is the downstream execution plane, not an issue or evidence destination. The Odoo issue is the intake record; do not duplicate it in a second queue or write a separate complaint record.
- Stop after confirmed publication. Downstream Cursor-Governance agents independently consume the Odoo issue and evidence, determine ownership, investigate, prioritize, design, fix, review and deploy under their own authority. Intake does not dispatch or supervise them.

## Dream / Invariant / Wedge / Proof

| Dimension | Frozen meaning |
|---|---|
| Dream | Employees can make Odoo better by explaining their experience without the founder translating complaints into engineering work. |
| Invariant | Faithfully capture what happened, what ought to happen and why it matters; never decide implementation or infer facts as established. |
| Wedge | Odoo UI defects, incorrect behavior and software improvement requests, submitted by internal employees. |
| Proof | Realistic reports create valid, actionable, evidence-backed issues without founder intervention, and authorized downstream agents can read the evidence. |

## Employee experience

Welcome: "Tell us what's not working or what would make Odoo easier to use. You can attach a screenshot. Please hide customer details, prices, passwords and other sensitive information first."

Example: employee writes "Save doesn't work when I edit a purchase order" and attaches a cropped image. The bot asks only if necessary: "When you press Save, does nothing happen, or do you see an error?" Employee: "Nothing happens. New orders save fine." The bot summarizes the observed behavior and desired outcome, obtains simple submission confirmation if needed, then says "Reported successfully. Thank you!" only after the issue has been created. It gives a tracking reference, not a promise of a fix or a timeframe.

The employee can submit text only. A screenshot helps; it is never compulsory when the observation is already meaningful. Desktop and mobile operation are mandatory, not optional. The actual deployed HTTPS link must load and support the complete text-and-screenshot reporting journey on ordinary desktop and phone browsers, without an n8n editor or GitHub account. The acceptance matrix covers real desktop, iOS and Android representative devices; any unavailable platform remains explicitly unverified. The ordinary case should take about one minute or less, excluding unusual clarification or upload delays. This is a pilot target, not a measured result.

## Origin and classification

Every accepted employee intake carries `origin:user` (User Request) alongside exactly one supported primary issue type and evidence-backed area/environment/change labels. The trusted route, not the LLM or bot account, determines origin. Independent coding-agent findings never acquire this label merely because an agent publishes them.

Reuse the existing `.github` taxonomy. New candidate classifications are recorded in ISSUE_CONTRACT.md, with `type:improvement`, `area:ui`, and `change:upgrade` most directly relevant to this intake. The owner must admit the necessary additions and synchronize Odoo explicitly, because it is outside the Quantum-L9 org sweep. No second taxonomy.

The model expresses observed defect impact using P0–P3, not S codes. The trusted workflow maps that impact to the existing form's severity field when required and uses the existing severity-to-priority rule to produce the matching canonical pair. P classification is an impact assessment, not an instruction to fix, a strategic priority decision or a permission grant. Unknown stays unknown; feature and improvement requests are not assigned fictitious defect impact.

## Scope freeze

In scope: authenticated hosted chat; text and optional image upload; transient state for the individual intake; vision understanding; minimal clarification; bug/feature/improvement normalization; private evidence storage and authorized retrieval; validated issue creation; confirmation; safe handling of failures and retries.

Out of scope: custom frontend, new SaaS subscription, ticket database, organizational memory/Graphiti, analytics, automatic deduplication across complaints, knowledge base, ongoing employee support, live diagnostics or session replay, source-code inspection, issue remediation, scheduling/dispatch, root-cause analysis, implementation designs, PRs, merges, deployment, automatic notifications after submission, and multi-product routing. No autonomous execution skills are to be introduced into intake.

Only the temporary state necessary to finish one intake and prevent retry duplicates is allowed. The system is not a second work-management platform.

## IdeaOS convergence record

- Original center: user experience -> improvement requirement -> open GitHub issue.
- Wide discovery: Gleap and Jam offer valuable diagnostic and support features; n8n provides enough control for the present narrow problem. Preserve commercial capture tools as a future option, not a V1 dependency.
- Deep discovery: Cursor-Governance already owns deterministic issue composition. Reuse it or its authoritative contract instead of duplicating an L9 issue standard. The Odoo repository is private; use the same product repository for issues and the specified evidence path instead of adding a service.
- Employee lens: ordinary language, optional screenshots, no engineering vocabulary. Architect lens: separate fact, desired outcome and unknowns; no proposed technical fix. Skeptic lens: private issue and evidence access, data minimization, retry integrity, deployment-branch isolation. Operator lens: one workflow and one link, no routine founder intervention.
- Candidate dispositions: integrate now n8n hosted chat, structured requirements, issue validation, private screenshot reference; preserve option Gleap/Jam; discard separate ticket system, custom UI and memory/orchestration in V1. The only compounding mechanism admitted is a growing supply of better engineering requirements, not an intake-owned learning system.
- Revised center: an intake-only converter. The user explicitly supersedes IdeaOS's older downstream execution lifecycle for this handoff. This dossier ends at a CTO/architect specification, not a runtime decision packet or execution grant.

## Definition of done (founder-confirmed)

The concept is closed. The implementation is done only when the actual n8n account contains the final deployed workflow, the employee-facing link works on desktop and mobile, and ordinary users can submit useful Odoo feedback seamlessly. Cursor must independently read back the resulting open issues, labels and accepted screenshot bytes from the private Odoo repository, show that the requirement preserves the user's experience, and verify that an authorized downstream architect can start investigation without the founder translating a ticket. Merely exporting JSON, importing nodes, producing a mock, or receiving a successful API response is not done. The founder remains the architect/approver, not the intake triage clerk. No actual fix or Odoo production deployment is required to qualify this intake product.

Cursor owns realization and the iterative test/debug loop. Use the detailed `CTO_HANDOFF.md` as the Cursor runbook, and `ACCEPTANCE.md` as the required release witness matrix. Any missing access, unresolved canonical dependency or failed device/behavior proof is a specific blocker, not permission to broaden scope or claim completion.

## Reader map

`REQUIREMENTS.md` defines obligations; `INTAKE_PROMPT.md` is the chatbot instruction; `ISSUE_CONTRACT.md` binds the existing L9 forms; `ACCEPTANCE.md` defines preflight and release proof; `CTO_HANDOFF.md` provides the bounded realization mandate and evidence/source record. `FILETREE.md` describes the bounded component layout and logical workflow. All seven are normative together; prompt language cannot override requirements or deterministic authorization.

## Executable draft (2026-12-07)

Founder instruction after the freeze: make this pack executable. `workflow.json` is now an inactive fail-closed draft on the existing n8n account, id `QY3Mc3owBeNuxPGU`. It interviews under the frozen prompt and cannot publish. Employee release remains NOT READY. The frozen requirements, destination, and intake-only boundary are unchanged. `FILETREE.md` records the draft identity and the receipts that still block release.

## Model slot (2026-12-07)

The founder asked for DeepSeek Pro instead of OpenAI when it can read images, and for the model to stay swappable.

Live `GET https://api.deepseek.com/models` on the Infisical `DEEPSEEK_API_KEY` returned two models:

| Model id | Name | Input |
|---|---|---|
| `deepseek-v4-pro` | DeepSeek-V4-Pro | text |
| `deepseek-flash` | DeepSeek-V4.1-Flash | text and image |

DeepSeek Pro cannot read a screenshot. The default slot is `deepseek-flash`, which the same key accepted at `https://api.deepseek.com/v1/chat/completions`. JPEG, PNG, GIF, and WebP are the formats that API documents for Flash. A live image round-trip through n8n is still unproven.

Swap by changing one field on the Language model node: `parameters.model.value`. Leave the credential in place. `deepseek-v4-pro` is the text-only experiment. The node type stays the OpenAI-compatible chat model because this account already runs that node at typeVersion 1.2, and the native DeepSeek node only offers the older `deepseek-chat` choice. The credential `DeepSeek - L9 Feedback` (`94mCZUDR7weAjiq2`) is an `openAiApi` credential whose URL is `https://api.deepseek.com/v1`. The key is not in the export.

## Publisher (2026-12-07)

Infisical `GITHUB_TOKEN` authenticates as GitHub login `cryptoxdog` and can read the private repository `cryptoxdog/IB-Odoo_19` with admin, maintain, push, triage, and pull. That is broader than issue-and-contents. No narrower token is bound. The same identity is stored in n8n as `GitHub cryptoxdog - L9 Feedback` (`5kFfsCCPBwaNa8dz`) and is not attached to any node. The publication gate still does not call GitHub.

## v1.5 candidate (2026-12-08)

Frozen v1.4 in this file is unchanged. `INTAKE_PROMPT_v1.5.0.md` sits beside `INTAKE_PROMPT.md`. It is revised and unfrozen. It is not deployed and it is not behaviorally qualified. The runtime instruction is the text after that file's first horizontal divider. `ops/feedback_gateway/gate.py` opens publication only when W-01, W-02, W-03, W-04, and W-05 all pass. Employee release stays NOT READY. The private improvement register and the trial evidence are not in this repository. `workflow.json` stays inactive for a manual import.

## Realignment v1.6 (2026-12-18)

Founder rulings move the gateway to its own private repository, `Quantum-L9/l9-feedback-gateway`, with no n8n and no constellation node. Issues land in that repository, screenshots in a private Google Cloud bucket, and employees reach it at `https://www.quantumaipartners.com/feedback-gateway` with Sign in with Google. `REALIGNMENT_v1.6.md` records the rulings, what each supersedes, and what is still open. It wins over the frozen text above where they conflict.
