# Live probe receipt

Observed 2026-12-17 against workflow `QY3Mc3owBeNuxPGU` on `https://ibeylin.app.n8n.cloud`.

- Name: `L9 Feedback Intake v1.4`
- `active`: false
- `activeVersionId`: null
- `versionId`: `c584d032-9aba-4699-97d9-f348ac489caf`
- `versionCounter`: 18
- Executions after the probe: 0

The workflow was not activated. `public` was not changed. No node was added. The model was not swapped. No GitHub write was made.

## Synthetic files

Marker text drawn into the pixels: `L9-FG-MARKER-2026-12-16`.

| File | Bytes | SHA-256 |
| --- | --- | --- |
| PNG | 586 | `8e951fbc21bef26bf1861deaca45e2ec5f680a4005952597a370b23f3332f392` |
| JPEG | 6544 | `23eb6cb6e654b944db85aae9efb95385256364d1f4db3c436799a5f9d883cce8` |

Image bytes are not stored in this receipt.

## Verdicts

| ID | Verdict | Evidence |
| --- | --- | --- |
| P02 | FAIL | `GET` and `POST` of PNG and JPEG to `https://ibeylin.app.n8n.cloud/webhook/7b25d621-fcca-45d5-8127-ab2548a71e51/chat` returned HTTP 404. The body said the webhook is not registered and that the workflow must be active for a production URL to run. No execution was created, so no binary payload arrived. |
| P03 | BLOCKED | Not attempted. P02 failed first. |
| P01 | BLOCKED | Not attempted. The version read is only after P02 and P03 pass. The workflow-details payload has no server-version field, and none was inferred. |
| P10 | BLOCKED | Not attempted. Auth was not bound. Live readback before the probe remains `active: false`, Chat Trigger `public: false`, no `authentication` parameter, and no GitHub credential on a node. |

First failed boundary: hosted chat upload. The production webhook is not registered while the workflow is inactive.

## Code dispositions

| Item | Disposition |
| --- | --- |
| C1 | FIXED. Pre-create authorization excludes W-03. `publication_enabled` stays the post-create confirmation. |
| C2 | FIXED. Evidence dates use UTC. |
| C3 | FIXED. `evidence_ref_safe` is a witness flag. Release requires publication and an empty release-blocker list. |
| C4 | FIXED. The plans-store copy moved to `docs/plans/built/` with `status: built`. PR #1676 is merged and contains every todo, including the credential inventory. |
| C5 | BLOCKED. `ACCEPTANCE.md` and `INTAKE_PROMPT_v1.5.0.md` cite `Issue #764` with no repository. `Quantum-L9/Cursor-Governance#764` is a merged Dependabot pull request, not the attachment test. A search for `Q-01` and `Q-02` returned no issue. The sentences were left unchanged. |
