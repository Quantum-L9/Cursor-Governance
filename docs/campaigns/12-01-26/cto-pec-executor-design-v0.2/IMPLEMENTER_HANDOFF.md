# Implementation planning handoff (not executable authorization)

Start in read-only architecture/discovery mode. No repository write is authorized by this design pack. Current candidate scope includes the source owner and only directly material dependencies:

```yaml
repository_access:
  writable: []
  read_only:
    - https://github.com/Quantum-L9/Cursor-Governance
    - https://github.com/Quantum-L9/.github
    - https://github.com/Quantum-L9/l9-deploy
  unlisted_repositories: no_access
```

This is a discovery access proposal, not a credential grant. For implementation, the operator must explicitly approve the exact writable repository list and paths. Candidate first implementation owner is Cursor-Governance; keep .github and l9-deploy read-only until a proven owner obligation requires separately authorized work. The host and privacy sequence are locked: dedicated Hetzner only, existing Cursor-Governance becomes private after the current deployment sprint and before any hosted deployment. The same repository owns the proposed protected workflow; do not create an ingress-only repository. The actual visibility change, host purchase/provisioning, runner registration and credential grants are not authorized by this pack. Pilot target repository must be explicitly added to the authorized list only when identified and approved. No other consumer repo changes by default.

Read `OPERATOR_INTENT.yaml`, `DECISIONS.yaml`, `ARCHITECTURE.md`, `DISPATCH_AND_RECOVERY.md`, `IMPLEMENTATION_PLAN.yaml`, `ACCEPTANCE_MATRIX.yaml` and `HOST_OPERATIONS.md`. Treat D04 and D07 as locked operator decisions; do not revisit host selection or insert a workstation pilot. Other candidate design choices and execution grants remain pending unless explicitly approved. Re-resolve main refs and owner sources. Inspect actual campaign/repair/publisher/projection/role contracts. Determine whether the selected same-repository dispatch route can be securely enforced; do not create parallel abstractions or a new repository. If the private workflow restriction is unavailable, route the blocker without changing the locked host or bypassing D07. Prove genuine operator invocation and coding-agent projection binding. Identify any canonical meaning change, then route it to its owner for admission rather than silently changing behavior.

Prepare an exact bounded implementation brief per lane from the approved design using existing delegation compiler and governance machinery, including dependency closure, source-owned validation, forbidden writes, exact branch/PR topology and independent acceptance criteria. No guessed commands, placeholder credentials or synthetic approval. The auditor contributes executable failing criteria and independently verifies the actual head; the builder cannot weaken them. Do not change preexisting local/Claude-only flows to make the new host pass. Reuse the existing governed publisher. No merge/deploy/host spend without explicit authority.

First handoff result should be the read-only P0 discovery receipt and remaining operator decision list. After the current sprint, require independently verified private conversion, then a single authorized headless Hetzner proof lane. No host installation, runner registration, hosted credential configuration or execution before the D07 gate. If existing source behavior contradicts this candidate, record the exact owner/revision and stop the affected path; do not invent a new bypass. A fresh execution contract and a real host proof are required before enabling unattended dispatch.
