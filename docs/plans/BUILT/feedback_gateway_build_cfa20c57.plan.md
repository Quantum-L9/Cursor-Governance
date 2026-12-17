---
name: Feedback Gateway Build
overview: "Continue PR #1676 from the fail-closed prototype to a v1.5 intake component: one Python gate, one inactive n8n workflow, one private Odoo destination. Build completion and employee release stay separate. Live access, taxonomy admission, and the evidence ref are not required to finish the code."
status: built
todos:
  - id: prompt-realign
    content: Install the v1.5 prompt beside the frozen v1.4 file and reconcile concept, requirements, contract, acceptance, and file tree without committing the private register or trial evidence.
    status: completed
  - id: gate-w01-w05
    content: Extend gate.py so publication opens only when W-01–W-05 predicates pass, and generate the workflow code node from that module.
    status: completed
  - id: workflow-export
    content: Update workflow.json to the full v1.5 system message, keep deepseek-flash, and leave the workflow inactive with a manual import note.
    status: completed
  - id: tests-r01-r22
    content: Add synthetic regression tests for the gate and the R-01–R-22 families, using injected GitHub and n8n responses.
    status: completed
  - id: credential-inventory
    content: Isolate the hosted-hook carrier test from the live machine identity, then list the two chat credential names in the Infisical inventory.
    status: completed
  - id: biome-and-publish
    content: "Fix the Biome failure on PR #1676 if it is in this diff, then publish on the existing branch with PR_STACK=auto PR_REMEDIATE=0 make pr."
    status: completed
isProject: false
---

Shelved to `docs/plans/BUILT/` after [PR #1676](https://github.com/Quantum-L9/Cursor-Governance/pull/1676) merged on 2026-12-09. Every todo in that pull request is on `main`, including the credential-name inventory and the hosted-hook carrier isolation.
