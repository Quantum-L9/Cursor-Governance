# L9 issue contract | verified baseline and semantic mapping v1.4

## Authority and routing

Issue destination, product owner and evidence repository are founder-selected `cryptoxdog/IB-Odoo_19` (private; Issues enabled; default branch Staging at verification). `Quantum-L9/Cursor-Governance` is the downstream execution plane, not the issue destination. No duplicate issue in governance. Do not assume the Quantum-L9 default remediation fleet includes the private Odoo repo. Intake ends at publication; the architect/CTO owns downstream access and dispatch, which must be separately scoped to Odoo.

At the inspected Cursor-Governance revision `ea11dc917e8a1e8579760b6d77c078310efdd067`, `ops/scripts/compose_issue_body.py` explicitly maps `bug` to `1-bug.yml` and `feature` to `2-feature.yml`. The repository also contains a competing older-looking `bug_report.yml`; do not use it merely because it is named bug_report. The composer resolves workspace-local issue forms before organization defaults and governance fallback. It renders GitHub-style `### <label>` headings, fenced values where specified, exact form labels and `_No response_` for unanswered optional fields, and refuses missing required fields on creation. It also has a mechanical version fallback based on the current checkout; do NOT let that fallback mislabel the deployed Odoo version.

The inspected Odoo Staging tree (`9998d433e150dc2066f6375e83f157052043e647`) contains no `.github/ISSUE_TEMPLATE` entries; lookup of `cryptoxdog/.github` returned 404 (not proof of permanent absence). The baseline is therefore the existing Cursor-Governance fallback forms, not inherited Quantum-L9 organization defaults for a personal-owner repository. Re-resolve against the actual Odoo destination at build time, confirm the fallback or applicable newer local form, and verify the intended labels exist or can be authorized; do not create a parallel issue standard or presume the org triage workflow is installed. Prefer a supported invocation/reuse of the existing composer. If its CLI/workspace dependencies cannot run in n8n, a minimal adaptation driven by the exact resolved source form is acceptable only with parity tests against the existing composer; do not fork template semantics or ship another standard. Never copy the code into this specification. A native GitHub node alone does not validate an L9 issue contract.

Sources (revision-bound):
- [Composer](https://github.com/Quantum-L9/Cursor-Governance/blob/ea11dc917e8a1e8579760b6d77c078310efdd067/ops/scripts/compose_issue_body.py)
- [Bug form](https://github.com/Quantum-L9/Cursor-Governance/blob/ea11dc917e8a1e8579760b6d77c078310efdd067/.github/ISSUE_TEMPLATE/1-bug.yml)
- [Feature form](https://github.com/Quantum-L9/Cursor-Governance/blob/ea11dc917e8a1e8579760b6d77c078310efdd067/.github/ISSUE_TEMPLATE/2-feature.yml)
- [Incident form](https://github.com/Quantum-L9/Cursor-Governance/blob/ea11dc917e8a1e8579760b6d77c078310efdd067/.github/ISSUE_TEMPLATE/4-incident.yml)
- [Organization triage source](https://github.com/Quantum-L9/.github/blob/aa10386465ed4945be11b1ce4c37678c8219fd39/.github/workflows/issue-triage.yml) (source path verified; actual activation in destination must not be assumed).

## Canonical taxonomy and provenance

Operational label owner: [Quantum-L9/.github labels.yml](https://github.com/Quantum-L9/.github/blob/aa10386465ed4945be11b1ce4c37678c8219fd39/.github/labels.yml). At the inspected revision the existing canonical file defines `type:bug`, `type:feature`, `type:task`, `type:incident`, `needs:triage`, the S/P pairs, and other labels. It did not define the earlier proposed literal `User Request`, the new `origin:*` family, `type:improvement`, `area:ui` or `change:upgrade`. Odoo's observed label list contained legacy `bug` and `enhancement`, not the canonical type labels. Do not silently equate legacy labels with canonical labels.

The following is the converged **candidate** taxonomy for admission by its existing owner, not a claim that labels already exist remotely. Preserve all valid existing labels and meanings. Activate only the applicable subset for the urgent Odoo pilot; universal rollout is an independent governance concern.

| Dimension | Existing or proposed values | Rule |
|---|---|---|
| Origin (new) | `origin:user` (User Request); `origin:agent`; `origin:automation`; `origin:maintainer` | One primary source when known. Portal always uses `origin:user` deterministically. No duplicate literal alias; description conveys User Request. Independent agent findings are not user-originated. |
| Primary type | Existing `type:bug`, `type:feature`, `type:task`, `type:incident`; proposed `type:improvement` | Exactly one, based on the requirement. Improvement enhances an existing functioning capability; feature adds a capability; bug corrects behavior. Task is known work with a known solution, normally downstream. Incident follows its separate route. |
| Affected area | Existing `area:ci`, `area:ops`, `area:governance` and other registered areas; proposed `area:ui`, `area:api`, `area:data`, `area:integration`, `area:architecture`, `area:security`, `area:runtime`, `area:testing`, `area:docs` | Zero or more evidence-supported technology-independent areas; no guessed code owner. |
| Change characteristic | Proposed `change:upgrade`; existing `regression`, `breaking`, `dependencies` | Optional, evidence-supported. Upgrade is explicit, not a synonym for improvement or a primary type. |
| Environment | Existing `env:prod`; proposed `env:staging`, `env:dev` | Known observed environment only. No default production claim without evidence. |
| Impact / priority | Existing `sev:S1`–`sev:S4`, `sev:untriaged`, `priority:P0`–`priority:P3` | One consistent mapped pair for known defect impact; preserve untriaged when valid. No independently guessed priority. |
| Workflow / scope | Existing `needs:triage`, other admitted workflow labels, `scope:S`–`scope:XL` | Apply resolved form defaults; intake does not estimate engineering scope, assign work, or grant authority. |

Origin is a deterministic publication attribute based on the trusted portal route, not GitHub author identity (the publisher is a bot), content keywords, or the LLM. The model recommends classification only within the approved vocabulary. The trusted workflow validates allowlisted labels, reconciles exactly one primary type, and preserves origin through retries and later triage. A broken Odoo button can be `origin:user`, `type:bug`, `area:ui`, `needs:triage` and a consistent P/S pair. An independent coding-agent finding must not acquire `origin:user`. No historical relabeling.

Reuse the [existing taxonomy parser](https://github.com/Quantum-L9/.github/blob/aa10386465ed4945be11b1ce4c37678c8219fd39/ops/label-taxonomy.js), [closure tests](https://github.com/Quantum-L9/.github/blob/aa10386465ed4945be11b1ce4c37678c8219fd39/ops/test-label-taxonomy.js), [org sweep](https://github.com/Quantum-L9/.github/blob/aa10386465ed4945be11b1ce4c37678c8219fd39/.github/workflows/sync-labels-all.yml), and [targeted sync](https://github.com/Quantum-L9/.github/blob/aa10386465ed4945be11b1ce4c37678c8219fd39/scripts/sync-labels.sh). The sweep enumerates active Quantum-L9 repos only, so explicitly synchronize `cryptoxdog/IB-Odoo_19`. A workflow in `.github` does not automatically run in other repositories; verify actual distribution and activation. The canonical owner resolves required additions and compatibility, including stale severity/priority replacement. No duplicate taxonomy, implicit cross-owner grant, or runtime label-creation privilege.

A submission is complete only after authoritative readback of an actual open issue in the private Odoo repository confirms the issue number, URL, exact correlation ID, expected rendered fields, `origin:user`, exactly one primary type and all required resolved classification labels. Confirm every accepted evidence link refers to the verified stored bytes. Reconcile a partially successful creation in place; never publish a second issue to compensate for a missing label or unknown network outcome.

The canonical label owner, not n8n, must admit and distribute the applicable additions. Use the existing `.github` mechanism; do not make the urgent intake depend on universal fleet rollout. Explicitly verify Odoo's label names/descriptions, compatibility of the improvement binding and actual execution of the existing triage policy. If the installed triage source lacks a cross-repo callable form or consumer activation, resolve the minimal authorized existing-owner correction; prove both initial labeling and reclassification. Do not copy a second taxonomy or introduce a separate policy service. Dynamic labels are validated against the admitted vocabulary, including generated P/severity pairs. The `User Request` human meaning is represented by `origin:user`; no duplicate alias and no classification based merely on the bot's author account.

## P-first model classification and deterministic L9 mapping

The model-facing vocabulary is P0–P3. The existing form at the inspected revision requires the field `severity`, whose accepted choices are S codes, while the existing triage source derives P labels from S. Do not rename or break that contract. The trusted workflow translates the selected P impact tier into the matching existing form choice, then uses the existing canonical relation to derive/validate labels. This is one mapping used in both directions, not a new priority engine.

| Model-facing impact | Existing bug form value | Required consistent labels |
|---|---|---|
| P0: Production outage, data loss or security exposure | S1 — production down, data loss, or security exposure | `sev:S1`, `priority:P0` (urgent/private incident handling, not routine intake) |
| P1: Major function broken, no workaround | S2 — major function broken, no workaround | `sev:S2`, `priority:P1` |
| P2: Degraded functionality, workaround exists | S3 — degraded, workaround exists | `sev:S3`, `priority:P2` |
| P3: Cosmetic defect | S4 — cosmetic | `sev:S4`, `priority:P3` |
| Unknown | Contract-permitted untriaged option, if actually supported | `sev:untriaged`; no P label |

The current inspected bug form does not offer an untriaged option even though the label exists. If the current form still refuses unknown impact, ask a useful clarification; if unresolved, hold submission unless the existing owner admits a compatible untriaged form path. Never use P3 as a default or fabricate impact. Feature and improvement requests receive no defect impact labels unless an applicable admitted policy establishes them. Strategic scheduling remains downstream.

On reclassification, the existing triage owner must replace obsolete severity and priority labels, not stack them; the inspected workflow only adds labels. Verify the actual pair after publication, and verify reclassification behavior during activation. No label can grant execution authority.

## Bug field mapping

| Form field ID | Label | Required at baseline | Intake meaning |
|---|---|---|---|
| problem | Problem | Yes | Concise observed symptom, affected screen/context and intended behavior; separate facts from expectations. |
| evidence | Error output | Yes | Redacted actual error if supplied; otherwise label reporter observation and provide private screenshot reference(s) if present. Never call a screenshot a traceback. |
| reproduce | Reproduction | No | Reporter-known steps, trigger, observed contrast, conditions; no invented steps. |
| version | Version / commit | No | Exact affected Odoo release/SHA only when independently known; otherwise unknown/unanswered. Do not use governance checkout version or claim Odoo 19.0 deployment SHA from branch. |
| severity | Severity | Yes | One valid form option derived deterministically from the P-first impact assessment; see mapping above. |
| regression | Last known good version | No | Exact release/version only if known, not a guessed date. |
| context | Anything else | No | Desired outcome if not in Problem, affected product, workaround, impact detail, explicitly unknown details, evidence correlation ID. |

Title prefix: `bug: `. Labels from form: `type:bug`, `needs:triage`; mandatory origin: `origin:user`. Add applicable admitted classification labels. Baseline severity options: `S4 — cosmetic`; `S3 — degraded, workaround exists`; `S2 — major function broken, no workaround`; `S1 — production down, data loss, or security exposure`. P0/S1 and security handling follow the separate urgent policy, not unattended routine issue filing. The workflow derives the consistent existing S/P pair; intake does not create novel priority labels.

For an ordinary screenshot-only symptom, the field can truthfully say "Reporter observation: ...; visual evidence: [private reference]. No error output provided." This is factual content, not a fabricated log. If current canonical form policy treats such evidence as invalid, resolve the smallest contract-approved interpretation with the owner; do not fake a traceback or weaken validation. A text-only report records the reporter's actual observation and the absence of an attachment. No fake URL.

## Feature / improvement field mapping

| Form field ID | Label | Required at baseline | Intake meaning |
|---|---|---|---|
| problem | Problem | Yes | User pain, affected screen or work and consequence. |
| today | What you do today | No | Existing workflow, workaround and burden if known. |
| proposal | Proposed behavior | No | Desired user-visible outcome, not a design or technical solution. Include accepted private evidence reference if relevant, or use another appropriate existing field without inventing a form heading. |
| owner | Which component should own this? | Yes | Current options do not identify Odoo. Use `unsure` if applicable rather than invent a Cursor-Governance ownership assertion; explicitly identify Odoo in the problem/proposal; Odoo is the product and issue owner, even if the fallback feature form has no matching component option. |
| alternatives | Alternatives considered | No | Only actual reporter-mentioned alternatives; otherwise unanswered. |
| scope | Scope | No | Unknown unless established; downstream architect assesses engineering effort. |

Title prefix at the inspected baseline: `feat: `. Labels from form: `type:feature`, `needs:triage`; mandatory origin: `origin:user`. For an improvement, reuse the feature-form content contract wherever the canonical owner confirms compatibility; the owner must resolve the admitted improvement form/label binding so the final issue carries `type:improvement` instead of both primary types. Do not silently invent an improvement alias, change a required field or override the resolved form labels. Until that binding is admitted, hold the affected improvement route rather than misclassify it. Add applicable admitted classification labels. Preserve the intake ID and relevant evidence links in the appropriate existing text fields. Do not fabricate choices or change form option sets. If source form revisions differ, use the current resolved contract and document parity.

## Example private Odoo requirement (illustrative, not an actual issue)

**Title:** bug: Save appears unresponsive when editing existing purchase orders

**Problem:** Reporter can create and save new purchase orders, but says pressing Save while editing an existing order produces no visible result. Expected: saving a valid edit should either persist the change or give a meaningful validation message.

**Evidence:** Reporter observation; private screenshot reference supplied by workflow if uploaded. Screenshot alone does not establish server behavior. No actual traceback supplied.

**Reproduction:** Open an existing purchase order; edit a field; press Save. Reporter says the button produces no visible result. New-order saving reportedly works. Specific record and field are unknown.

**Impact classification:** Establish whether a workaround exists before selecting P2 or P1. The workflow translates the selected tier to the actual form value. This illustrative example does not claim an impact tier without evidence and is not ready for publication until clarified.

**Context:** Affected product `cryptoxdog/IB-Odoo_19`; environment and affected release unknown unless actually captured; intake ID generated by workflow. No technical diagnosis.

The example is semantic content, not a ready-to-post body. The actual composer must supply exact headings and required values. Never send sample placeholders or unresolved required values to production.

## Publication evidence

A successful submission has a trusted open issue number and canonical issue URL, verified `origin:user` and required classification labels, the resolved form identity/revision, correlation ID, and any stored screenshot references. Validate attachment links using authorized credentials before creating the issue. Issue and supporting evidence remain in the private Odoo repo; only relevant, minimized content belongs in the issue. No copy in Cursor-Governance. A stable link may point at a specific evidence commit; never include a credential in a link. No claims of fix, assignment, or deployment result belong in intake.

## v1.5 candidate binding (2026-12-08)

The unfrozen prompt still uses this contract. Unknown impact is not P3. An authorized amendment replaces superseded active criteria on the same issue and does not open a second issue when the revision conflicts. No label in this file is newly admitted by `.github`. A create response is not independent readback.
