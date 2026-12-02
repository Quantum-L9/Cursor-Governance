# Master CTO decision ledger

Session `session_0144YsS5THiynBxq3ho8BE6b`, 2026-12-02. Rendered from the master's `cto_campaign.py decide` ledger; the verbatim ledger is in [LEDGER.md](LEDGER.md). The owner's words are quoted in each note. Entries are append-only: a change is a new entry that supersedes the old one.

### FW-OWN

- **Question:** Where does the freight/weight commercial viability policy live?
- **Answer:** ODOO: Odoo (cryptoxdog/IB-Odoo_19) owns the policy, tiers, defaults and economics; CEG stays domain-neutral and executes only generic caller-supplied distance/filter/score parameters
- **Decided by:** owner, 2026-12-02T02:23:00Z
- **Note:** operator 2026-12-01: "weight / freight domain logic belongs in Odoo not Cognitive.Engine.Graphs"; restated 2026-12-02 to the master. CEG l-viability stays HOLD and is not released as written; V4 tier values (12k/200, 20k/300, 40k/300->500) are the Odoo policy baseline, not CEG defaults. Source: Cursor-Governance PR 1346 docs/campaigns/12-01-26/LAST_MILE_MASTER_CTO/CTO_Brief_Freight_Weight_Ownership_2026-12-01.md

### MODELS

- **Question:** Which model runs each role?
- **Answer:** A: master is the only Fable session; CTOs and every swarm agent are claude-opus-5-5 at medium effort
- **Decided by:** owner, 2026-12-02T02:23:05Z
- **Note:** operator 2026-12-02: "you are master - you are fable - they are opus 5.5 medium"

### PRIORITY

- **Question:** Repository priority for this sitting?
- **Answer:** A: EIE first (most behind), then Gate; CEG holds until Gate and EIE catch up; Gate_SDK only as Gate needs it
- **Decided by:** owner, 2026-12-02T02:23:10Z
- **Note:** operator 2026-12-02: EIE "is the most behind one"; "gate needs some work"; CEG "is good for now until gate and EIE catch up so prioritize those"

### POOL-CAP

- **Question:** Pool size per repo CTO?
- **Answer:** A: at most 5 active coding sessions and exactly 1 auditor per CTO; the auditor is a member of that CTO's swarm
- **Decided by:** owner, 2026-12-02T02:23:25Z
- **Note:** operator 2026-12-02: "cap each cto at 5 active coding sessions and 1 auditor each"; "auditor agent must be one of the cto agentic swarm members"

### CG-RESUME

- **Question:** Resume the Cursor-Governance campaign (CG-GOV-FRICTION-2026-12-01-v1)?
- **Answer:** A: resume with a new CTO; first fix up the open PRs and merge each when ready, so the merge queue can be safely turned on for Cursor-Governance; l9-graphiti-memory (which has a backlog) comes next, not now
- **Decided by:** owner, 2026-12-02T02:33:28Z
- **Note:** operator 2026-12-02: "resume the Cursor-Governance campaign. Start by having new cto fix up open PRs and merging when ready so merge Que can be safely turned on for this repo and l9-graphiti-memory which has a back log. We will get to that next". The operator also supplied re-audit round 2 (R01-R13). Queue activation itself stays an operator act. Odoo and CEG deferred by the operator this sitting.

### M4M2-CALLER

- **Question:** Gate lane 4m-2 (docker two-writer rail): how does the driver's P2 sync reach CEG as the Odoo observed writer? Replaces M19 and Q4M2-P2.
- **Answer:** 1: new additive test-only Docker file constellation-gate/tests/e2e/docker/compose.two-writer-callers.yml, layered only in two-writer mode; adds an odoo-e2e caller-policy entry and its ed25519 algorithm to the gate service environment; compose.yml and compose.two-writer.yml byte-unchanged
- **Decided by:** owner, 2026-12-02T02:40:05Z
- **Note:** operator 2026-12-02: "M4M2-CALLER: 1". Approves exactly one new additive test-only Docker file, constellation-gate/tests/e2e/docker/compose.two-writer-callers.yml; compose.yml and compose.two-writer.yml stay byte-unchanged. No other Docker or deploy file is approved.

### MEM-DEFER

- **Question:** When does l9-graphiti-memory work resume?
- **Answer:** A: on hold until every open Cursor-Governance PR is merged
- **Decided by:** owner, 2026-12-02T02:36:03Z
- **Note:** operator 2026-12-02: "Defer resuming l9-graphiti-memory work until all open PRs in Cursor-Governance are merged. So that is on hold."

### INFRA-WIDE (SUPERSEDED; see the entry that names it)

- **Question:** EIE protected deploy files: approve the edits needed for a tagged release to start in staging and prod? (D1 .l9/deployment.yaml GATE_REGISTRATION_ENABLED true->false; D2 staging and production kustomize overlays add GATE_REGISTRATION_ENABLED=false, L9_GATE_SIGNING_KEY_IDS=<operator-supplied ids>, L9_ENFORCE_GATE_ONLY_INGRESS=true; D3 version lines in Chart.yaml and base/deployment.yaml)
- **Answer:** 3: approve D1+D2 now; D3 waits for the version number
- **Decided by:** owner, 2026-12-02T02:49:23Z
- **Note:** operator 2026-12-02, verbatim: "approve the .l9/deployment.yaml change". Scope as narrowed by K8S-DEFER: D1 ONLY, .l9/deployment.yaml line 54 GATE_REGISTRATION_ENABLED "true" -> "false" (implements DG4a; applies to every environment that profile deploys). D2, D3 and the Helm values are deferred with the Kubernetes path. A file edit, not a deploy.

### OP-DELEGATE

- **Question:** Does the master CTO assume the operator role?
- **Answer:** A: yes, on the split the master proposed 2026-12-02: master decides lane priorities, scope and test-intent rulings, cross-repo trade-offs, merge directives at CI green + audit PASS, plan approvals for the hosted executor within an owner-set budget, routine release housekeeping, test-only infrastructure, and staging/test deploy files; the owner keeps money and accounts, secrets and keys, production deploys/promotions/live flag flips, GitHub settings (visibility, rulesets, merge-queue activation), changes to the law and to the master's own authority, sending private source to an outside provider, and production deploy files
- **Decided by:** owner, 2026-12-02T02:46:03Z
- **Note:** operator 2026-12-02, in reply to the proposed split: "Yes. All that reports to operator will report to master cto." Earlier the same day: "You would assume the operator role so I can be promoted". Not yet written into CANONICAL_LAW or MODE.yaml: gates that require the human operator own words still refuse; the master never fabricates them. The master reports its decisions to the owner in a digest; the owner may overrule any.

### K8S-DEFER

- **Question:** EIE Kubernetes deploy path (k8s-deploy.yml, infra/k8s kustomize overlays, Helm chart)?
- **Answer:** A: deferred: it never worked and was aspirational; no lane, no edits, not a release prerequisite
- **Decided by:** owner, 2026-12-02T02:46:10Z
- **Note:** operator 2026-12-02: "K8 never worked it was aspirational. Defer". Master reading: covers G7 k8s-deploy.yml, INFRA-WIDE D2 (kustomize overlays), D3 (Chart.yaml, base/deployment.yaml version lines) and the Helm values gap. INFRA-WIDE narrows to D1 (.l9/deployment.yaml, the profile l9-deploy actually uses).

### REL-SCAN-BLOCK

- **Question:** Do Bandit notes and test-only code-scanning findings block an EIE release?
- **Answer:** A: no; the 11 non-test findings (lane SCAN-WF) do
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:46:16Z
- **Note:** decided by the master CTO under OP-DELEGATE, 2026-12-02: notes are informational and test fixtures never ship; the test-only lane still runs, it is not a release gate.

### REL-DRAFTS

- **Question:** EIE release-drafter duplicate v0.0.1 drafts?
- **Answer:** A: delete the drafts in the release lane and let the first real tag become the base; no baseline tag seeded now
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:46:22Z
- **Note:** decided by the master CTO under OP-DELEGATE, 2026-12-02: tags are cut last (owner ruling); a seeded baseline tag would be a release tag by another name.

### R10-MISSING

- **Question:** CG 1322 vs 1320: publisher reading of a missing ops/config/merge-queue.json?
- **Answer:** A: publisher takes merge_gate's existing verdict through the one shared parser
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:48:34Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: one parser, one verdict. The file is tracked and ships with MQ-c, so a missing file is a broken install, not a compatibility case; the refusal must be a named state that says how to restore it.

### R10-NOEVENTS

- **Question:** CG 1322: timeline with no events?
- **Answer:** A: unknown on a queue base only, publisher refuses
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:48:41Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: unknown on a queue base only; non-queue bases never read the timeline and stay byte-identical.

### R13-SEQ

- **Question:** CG 1341: is 'sequenced with' in LANE_MATRIX a hard prerequisite?
- **Answer:** A: soft
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:48:48Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: soft advisory order; only explicit prerequisites are hard edges; a hard-edge cycle is still reported as a contradiction, never silently blocked.

### INFRA-D1

- **Question:** EIE protected deploy file .l9/deployment.yaml line 54: change GATE_REGISTRATION_ENABLED from true to false?
- **Answer:** A: approved, that one line only; the Kubernetes overlays, Helm values and version lines stay deferred (K8S-DEFER)
- **Decided by:** owner, 2026-12-02T02:51:11Z
- **Note:** owner 2026-12-02, verbatim: "approve the .l9/deployment.yaml change". Supersedes INFRA-WIDE, whose option 3 was recorded in error for this narrower approval. Implements DG4a; applies to every environment that profile deploys. A file edit, not a deploy.
