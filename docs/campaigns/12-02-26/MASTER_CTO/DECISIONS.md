# Master CTO decision ledger

Session `session_0144YsS5THiynBxq3ho8BE6b`, 2026-12-02. Rendered from the master's `cto_campaign.py decide` ledger; the verbatim ledger is in [LEDGER.md](LEDGER.md). The owner's words are quoted in each note. Entries are append-only: a change is a new entry that supersedes the old one.

## Merges performed by the master (stack_safe_merge.py, read back from GitHub)

| Repository | PR | Head | Merge commit | Audit |
| --- | --- | --- | --- | --- |
| Constellation.Gate | 104 | `0424b49c` | `2b9c4ddbacbcec1fa298a2637dbe22639f636490` | exempt (docs) |
| Constellation.Gate | 103 | `9295ce16` | `c96c2d13878b317b8518d38baff2b1757dccd0a2` | exempt (docs) |
| Constellation.Gate | 107 | `2046d0ce` | `f31628ce04bcfb99867794261e7216add51c9acb` | exempt (docs) |
| Cursor-Governance | 1346 | `6a2332ba` | `3208766c9643753e8106476286cefb5b1451858f` | exempt (docs) |
| Enrichment.Inference.Engine | 480 | `60f96af0` | `7702425f2327712edd23412f7efa6a91f1ec87e5` | PASS, issuecomment-7333294780 |
| Constellation.Gate | 105 | `4eba7d07` | `354d515e018ada58a58c15bfc061d1bf52cb1dea` | PASS, issuecomment-7333619248 |

The repo CTOs' sessions are refused the merge command by their permission layer, so they send ready lines and the
master merges. A non-docs pull request is merged only on an audit verdict posted on the pull request for the exact head.

## Decisions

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

### EIE-VERSION

- **Question:** EIE release version?
- **Answer:** A: 3.0.0
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:52:59Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: breaking under docs/contracts/VERSIONING.md:17-19: Gate-only ingress 403, startup refusals, 400->404 and 403 status changes, approve body shape, degraded replacing failed, stricter ack parser, wire row changes, plus pending 473 and 455. openapi.yaml 2.5.0 was bumped on its own track against VERSIONING.md:35-38 and realigns to 3.0.0. The tag itself is cut last, on the master GATE.

### L5-GUARD-C

- **Question:** EIE 473: fix for a newer version sent ahead of an older deferred one (admitted values lost)?
- **Answer:** 1: store-level hold: a deferred older version blocks newer claims of the subject
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:53:05Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: one atomic rule covering inline and recovery claims, no production-dead parameter; the auditor edits only the setup of its own helpers, assertions unchanged; the builder test that asserted the defect is corrected as a test defect. Added conditions: dropping the oldest deferred version at the bound must release the hold (no deadlock), and held newer versions are visible in the deferred observability.

### L5-C-F1

- **Question:** Is EIE L5-C-F1 (echo admission) a deploy prerequisite of 455?
- **Answer:** 1: not for EIE merge or deploy (455 + 473); required before Odoo sync goes live
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:53:12Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: no Odoo value is lost and no row refused on the EIE/CEG step; the zombie-line risk matters only once Odoo deletes are expected to win. Goes into the order-A runbook as a gate before step 3.

### EIE-HELD

- **Question:** EIE held items H1,H4-H10,H12,H13 and Gate G11,G12,3d?
- **Answer:** A: as recommended by the repo CTOs, see note
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T02:53:19Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: H1=A hash_api_key helper, auditor chassis review as the gate, alert stays open and reported, no dismissal; H4 close as answered by D1; H5 defer past release; H6 keep accept-and-ignore, close; H7 after release; H8 before release after order 1-3; H9 defer (CEG on hold); H10 close as not this campaign; H12 confirmed OFF (owner ruling 2026-12-01); H13 spec after release, low priority. Gate G11=A runbook corrected, profile untouched; G12=A after EIE 473/455 merge, M17=A confirmed; lane 3d one tag v1.2.0, bump at the final GATE.

### EIE-DEPLOY-PROFILE

- **Question:** EIE production deploy profile: (1) comment-only edit in .l9/deployment.yaml lines 43-47 naming every variable Infisical must hold (names only); (2) migration policy: the profile runs alembic as an l9-deploy pre-start step after a verified backup, the released image also migrates on start, and AGENTS.md:305 forbids agents running it in production.
- **Answer:** 1: the l9-deploy pre-start migration is the one sanctioned path: release builds Dockerfile.prod (no migrate-on-start), one clarifying line appended to AGENTS.md, migrations stay expand-only while automatic rollback is on; plus the comment edit
- **Decided by:** owner, 2026-12-02T02:59:33Z
- **Note:** owner 2026-12-02, verbatim: "1", in reply to the master listing EIE-DEPLOY-PROFILE with options 1-3 as the open numbered question. Approves: the comment-only names edit in .l9/deployment.yaml lines 43-47; l9-release.yml building Dockerfile.prod; one clarifying line appended to EIE AGENTS.md; migrations stay expand-only while automatic rollback is on. File edits, not a deploy.

### HX-PREPILOT

- **Question:** Run the DeepSeek pre-pilot (Program Execution worker = Claude Code CLI backed by DeepSeek), and may Cursor-Governance source go to DeepSeek for it?
- **Answer:** A: yes, run it with the Claude Code CLI inside Docker
- **Decided by:** owner, 2026-12-02T03:00:35Z
- **Note:** owner 2026-12-02, verbatim: "Yes try the pre pilot using Claude Code cli inside docker". Earlier: "What about deep seek? It is already configured and working in Claude Code cli on my cursor". Master reading: the Yes answers the data question for this pre-pilot; scope is one low-risk lane, stopped at local commits, nothing published by the worker.

### CLI-BOOTSTRAP

- **Question:** Repair the Claude Code CLI surface (not only headless use)?
- **Answer:** A: yes: the CLI reuses as much of the Claude Code Web bootstrap code as possible, is a coding agent by default, and has the coding-agent projections bound the way Claude Code Web coding agents do
- **Decided by:** owner, 2026-12-02T03:13:19Z
- **Note:** owner 2026-12-02, verbatim: "I think it is not just headless cli I think it is Claude Code cli. It never worked perfectly. It needs to use as much of the Claude Code Web bootstrap existing code. But be a coding agent by default. With projections bound for coding agent like Claude Code web coding agents". Earlier: "Claude Code cli bootstrap and projection binding may need repair." Master note: coding-agent mode is opt-in today (governance/coding-agent-mode/MODE.yaml default false, always_enabled false); making it the CLI default is a contract change the owner has now directed; it still lands by an audited PR.
