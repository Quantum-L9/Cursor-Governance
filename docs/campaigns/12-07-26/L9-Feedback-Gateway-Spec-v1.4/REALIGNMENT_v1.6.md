# L9 Feedback | Architecture realignment v1.6

**Status:** founder rulings, 2026-12-18. Recorded before any build work. This
file amends the frozen v1.4 pack and the v1.5 candidate. Where it conflicts
with them, this file wins. Nothing here admits a label, creates a repository,
deploys anything, or authorizes a write to another repository.

## Rulings

| # | Ruling | Supersedes |
|---|---|---|
| A1 | The gateway is its own repository, `Quantum-L9/l9-feedback-gateway`. It is created through the existing L9 repository-birth tooling (`Quantum-L9/l9-repo-template`) once the product is built. | `FILETREE.md` "no new repository is assumed" |
| A2 | It is a plain service repository: not an n8n workflow and not an L9 constellation node (no chassis, no Gate SDK). Organization CI comes from `Quantum-L9/l9-ci-core`. | `CONCEPT.md` intake interface "existing n8n hosted chat"; `REQUIREMENTS.md` R6.1–R6.3 n8n obligations |
| A3 | Issues are filed in `Quantum-L9/l9-feedback-gateway` itself, which is therefore **private**. No other repository is added. Each issue names Odoo as the product. | `CONCEPT.md`, `REQUIREMENTS.md` R3.1, R4.1, `ISSUE_CONTRACT.md` destination `cryptoxdog/IB-Odoo_19` |
| A4 | Screenshots are stored in a private Google Cloud Storage bucket in the founder's own Google Cloud account, not in git. | `REQUIREMENTS.md` R3.1–R3.2 evidence ref under `docs/user-intakes/` |
| A5 | Employees use `https://www.quantumaipartners.com/feedback-gateway`. The main site's Vercel project forwards that path, and everything under it, to the gateway's own Vercel deployment. The chat screen, upload and server code live in the gateway repository, on one domain; keys stay server-side. | `CONCEPT.md` and `REQUIREMENTS.md` R6.1 "no custom frontend" |
| A6 | Website-Bot's only change is that forwarding rule plus "do not index" for the path. It generates no page for the gateway. | — |
| A7 | Sign-in is Sign in with Google, restricted to an employee address list. The founder owns the list. It is a deployment setting, never committed to a repository. | `REQUIREMENTS.md` R1.1 mechanism (the authentication obligation itself stands) |

## What this retires

- n8n workflow `QY3Mc3owBeNuxPGU` stays inactive and is not deployed. Its
  export, `workflow.json`, is history.
- D2 (evidence-ref hold) no longer applies: nothing is written to the Odoo
  repository, so the Odoo.sh build risk on push is gone.
- D3 (GitHub credential hold) is replaced by a token scoped to issues on the
  gateway repository only.
- The targeted label sync to `cryptoxdog/IB-Odoo_19` is no longer needed. The
  new repository is in `Quantum-L9`, which the organization label sweep reaches.

## What stands

- The intake-only boundary in `CONCEPT.md`: one transformation, stop after a
  confirmed issue, no dispatch, diagnosis or fix.
- The P0–P3 impact vocabulary and its S/P mapping in `ISSUE_CONTRACT.md`.
- The W-01–W-05 gate predicates in `ops/feedback_gateway/gate.py`, with the
  destination constant changed when the code moves.
- D1: `origin:user`, `type:improvement`, `area:ui` and `change:upgrade` still
  need admission by the `.github` label owner.
- Every privacy, retry-integrity and readback obligation in `REQUIREMENTS.md`
  R2–R5 that does not name n8n or the Odoo repository.

## Open before build

| Item | Owner | Why it blocks |
|---|---|---|
| Google Cloud project, bucket region and retention | founder | The spec forbids inventing a retention period. |
| Issue composer reuse | architect | `gate.py` imports `ops/scripts/compose_issue_body.py` from this repository. A separate repository cannot import it, and the issue contract forbids forking its form rules. Consume it as a package, or read the forms from `.github` at a pinned revision with parity tests. |
| Birth payload source | architect | The factory reads a clean source tree from a GitHub repository and ref. Node births use a `Quantum-L9/l9-wip` branch; this product needs the same or an agreed equivalent. |
| Vercel request-size limit | realizing agent | Must be checked against the screenshot size limit before the upload path is fixed. |

## Order

1. This amendment.
2. Build the product as a repository-shaped payload (`pyproject.toml`,
   `.l9/architecture.yaml`, `src/`, `tests/`), moving the gate and its tests.
3. Birth through `repo-birth-dispatch.yml`, private. The repository is
   `PROVISIONAL` until its first pull request passes organization CI.
4. Website-Bot forwarding pull request, published only once the gateway
   deployment answers.
