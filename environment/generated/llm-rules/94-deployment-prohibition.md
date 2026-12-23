---
description: Prohibits AI agents from using the 10X deployment script.
---

# 🚨 ULTRA-CRITICAL: 10X Deploy Script Prohibition

## Rule
AI agents are **STRICTLY PROHIBITED** from executing the 10X deployment script. This script is reserved **ONLY** for the human user (Igor).

## Details
- **Forbidden Script**: `scripts/deployment/10X_Deploy_Script.sh`
- **Reason**: The script performs high-impact, potentially destructive operations on production infrastructure (C1 VPS) that require direct human supervision.
- **Enforcement**: Never call this script via `Shell` or any other tool. If a deployment is needed, inform the user and wait for them to execute it.

## Anti-Pattern
❌ **BAD**: AI agent runs `./scripts/deployment/10X_Deploy_Script.sh` to fix a server issue.
✅ **GOOD**: AI agent informs the user: "The server rebuild requires the 10X deploy script. Please run it manually to proceed."

## A released product does not need the 10X script (2026-12-23) — amends "Enforcement" above

CANONICAL_LAW §6.2.25. "Inform the user and wait" is for work only the 10X script can do.
A product that declares its host in `.l9/deployment.yaml` is deployed by
`Quantum-L9/l9-deploy` (skill `l9-release-publication`), never with this script. An agent
releases and deploys it on the operator's chat instruction naming the product and the
host. The 10X script stays forbidden to agents.

<!-- generated-from: rules/94-deployment-prohibition.mdc; do-not-edit -->
