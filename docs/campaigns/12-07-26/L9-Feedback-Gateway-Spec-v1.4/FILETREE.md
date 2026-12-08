# L9 Feedback | Full component filetree (frozen scope v1.4)

## Source layout

The component is one existing-account n8n workflow plus its versioned prompt and specification. The following is a proposed logical layout for the realizing CTO to place at an existing authorized workflow-source location; it is not a new repository, deployment decision, or instruction to write to a protected branch. The only new executable artifact expected by V1 is the actual n8n workflow export created by the realizing agent. The ZIP contains seven specification documents only.

```
l9-feedback/
├── workflow.json          # inactive fail-closed draft on the existing n8n account; employee release is NOT READY
├── INTAKE_PROMPT.md       # canonical approved chatbot instruction
├── CONCEPT.md             # frozen mission and boundary
├── REQUIREMENTS.md        # functional and security obligations
├── ISSUE_CONTRACT.md      # resolved-source bindings and label/impact rules
├── ACCEPTANCE.md          # required preflight and behavioral evidence
├── CTO_HANDOFF.md         # detailed Cursor build/deploy/test/debug runbook
└── FILETREE.md            # component boundaries and source layout
```

Cursor must produce the actual `workflow.json` and deploy it using the existing n8n API. Keep the file at the existing authorized workflow-source location; no new repository is assumed. The artifact returned at completion must correspond to the final active workflow readback, with credentials referenced rather than embedded. The actual filename/path of the workflow export may follow an existing authorized repository convention, provided the final export is clearly identified. Do not create an unnecessary parallel source tree, code library, config registry, prompt copy or test framework. Bind the runtime prompt to the exact approved INTAKE_PROMPT.md revision; prove equality of its production instruction. Source form and label definitions remain owned upstream and must be resolved/pinned with parity proof, not maintained as a competing local standard. Any transient runtime configuration/credentials belong to n8n's existing native configuration and secret store, not the export or this pack. Use existing acceptance/evidence surfaces for qualification results; no invented report format required. Return the active workflow ID/link and proof matrix to the founder. Temporary synthetic fixtures and restricted test workflows, if genuinely necessary, are test artifacts only, not permanent product components.

## Logical workflow (not a node list or executable design)

```
Authenticated hosted chat
└── Single n8n intake workflow
    ├── Receive text and optional images; validate input/session
    ├── Preserve only transient per-intake state
    ├── Interpret screenshots and conduct minimal interview
    ├── Normalize requirement; recommend admitted classification and P tier
    ├── Validate contract, submission intent, privacy and destination
    ├── Persist approved screenshot(s) privately and verify retrieval
    ├── Compose existing L9 issue and apply deterministic labels
    ├── Create/reconcile issue in Odoo and verify result/readback
    └── Return tracking reference and stop
```

This describes obligations, not specific n8n node names, versions, an importable workflow, an agent tool list or a required stage count. Clarification and failure paths may loop within the same intake. The actual agent must choose supported nodes after inspecting the live version. Do not add a custom frontend, web server, memory, database, repair agent or orchestration service.

## Existing external ownership surfaces (read/consume unless separately authorized)

```
Quantum-L9/.github/
├── .github/labels.yml                 # taxonomy owner
├── .github/ISSUE_TEMPLATE/            # existing form standards
├── .github/workflows/issue-triage.yml # existing S-to-P mapping
├── .github/workflows/sync-labels-all.yml
├── ops/label-taxonomy.js
├── ops/test-label-taxonomy.js
└── scripts/sync-labels.sh             # targeted sync to Odoo

Quantum-L9/Cursor-Governance/
├── ops/scripts/compose_issue_body.py # existing form renderer/validator
├── .github/ISSUE_TEMPLATE/            # applicable governed fallback
└── skills/l9-issue-remediation/       # downstream execution, not intake

cryptoxdog/IB-Odoo_19/                 # private issue and evidence owner
├── GitHub Issues                      # issue records, not Git files
└── <authorized evidence-only ref>/    # ref name/safety to be proven
    └── docs/user-intakes/
        └── YYYY-MM-DD/
            └── <intake-id>/
                ├── screenshot-01.png # example only; actual validated MIME
                └── screenshot-02.jpg # optional, only when submitted
```

The issue links to the verified stored private evidence reference; no duplicate intake document, raw transcript, or issue file is required under the evidence path. No evidence or issue writes to Cursor-Governance. No source-code modifications or protected-branch changes by the intake. Upstream taxonomy/form amendments require the existing owners' authorization. A dedicated evidence ref is a proposal requiring live deployment-trigger and write-authority verification, not a currently existing branch. The system does not provision or launch the downstream execution plane.

## Lock boundary

Freeze v1.4 at the specification level. Runtime artifacts must be traceable to this prompt and contract, and Cursor must deliver verified deployment and real-device functionality, but implementation readiness is not claimed until ACCEPTANCE.md passes. No expansion beyond the single intake transformation is authorized. If a required live proof fails, report the concrete contradiction and seek the smallest authorized correction; do not silently add infrastructure or revise the frozen requirements.

## Executable draft (2026-12-07)

`workflow.json` is the secret-free export of inactive workflow `QY3Mc3owBeNuxPGU` on `https://ibeylin.app.n8n.cloud`, version `c584d032-9aba-4699-97d9-f348ac489caf`. It is not an employee link. Chat Trigger `public` is false. No GitHub node and no agent tool is connected. The publication gate sets `publication_enabled` false. The requirements-analyst system message is the frozen `INTAKE_PROMPT.md` body plus a workflow authorization block that says publication is closed.

Employee release stays **NOT READY** until these receipts exist:

- `origin:user` and the applicable pilot labels are admitted by the `.github` owner and synced to `cryptoxdog/IB-Odoo_19`
- an evidence-only ref is proven not to build or deploy Odoo
- hosted-chat authentication is bound (`basicAuth` or `n8nUserAuth`; `none` stays forbidden)
- the n8n server version is read from the API (this account's API reported `unknown`)

The n8n validator returned valid, with warnings. The missing-tool warning is intentional. The missing-systemMessage warning does not match the readback: the frozen instruction is stored at `parameters.options.systemMessage`. Node versions this account accepts are `chatTrigger` 1.3, agent 1.7, OpenAI-compatible chat model 1.2, and window memory 1.3.

## Model slot and publisher (2026-12-07)

The Language model node is the swap slot. Its credential is `DeepSeek - L9 Feedback` (`94mCZUDR7weAjiq2`, type `openAiApi`, URL `https://api.deepseek.com/v1`). The model id is `parameters.model.value`. The default is `deepseek-flash` because `GET /models` reports image input for Flash and text-only input for `deepseek-v4-pro`. Changing that one value is the experiment. Do not paste the key into the export.

`GITHUB_TOKEN` in Infisical is login `cryptoxdog` and can administer private `cryptoxdog/IB-Odoo_19`. n8n stores that identity as `GitHub cryptoxdog - L9 Feedback` (`5kFfsCCPBwaNa8dz`). No workflow node references it. Publication stays closed.

## Component (2026-12-08)

The versioned decisions live in `ops/feedback_gateway/`. Tests live in `tests/ops/autonomy/test_feedback_gateway_gate.py`, which the existing pull-request fast lane already collects. They reuse `compose_issue_body.py` and do not call GitHub or n8n. The publication gate in `workflow.json` must contain the same blocker strings. Screenshot publication stays closed: an active `www.odoo.sh` webhook receives every push, and GitHub does not show whether an unlisted branch is built. `Staging`, `Production`, and `Development` are refused by name. The current bug form also requires `environment` and `done`; the intake does not invent those answers.

## v1.5 candidate (2026-12-08)

`INTAKE_PROMPT_v1.5.0.md` is the unfrozen successor. `INTAKE_PROMPT.md` stays the frozen v1.4 instruction. The workflow export's system message is the full v1.5 runtime text, not a paraphrase. Its code node is generated by `publication_gate_javascript()`. That function opens publication only when W-01 through W-05 pass, and this export calls it with an empty witness so the inactive draft stays closed. The earlier component note about embedding the four release blocker strings describes the prior draft. The model id remains `deepseek-flash`. `active` stays false. Import the export by hand into the existing n8n account and do not activate it. Employee release stays NOT READY. The two chat credential names are listed in `ops/secrets/infisical-cursor-governance.yaml` under `feedback_chat_credentials` and are not secret values. The private register and trial evidence are not part of this tree.
