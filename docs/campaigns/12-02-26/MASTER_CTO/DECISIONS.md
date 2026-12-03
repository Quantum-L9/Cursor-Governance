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
| Constellation.Gate | 108 | `607915b8` | `85705f7b1d1f380a0e79da30dd741e050c9d9bb2` | PASS, issuecomment-7333619631 |
| Constellation.Gate | 109 | `a3774368` | `c22d8f5a515191de16177c01a52705e4185ba0e1` | exempt (docs) |
| Constellation.Gate | 110 | `07d630b5` | `f11391443e9b198ef3e1084ed72f44445a6c2a2c` | exempt (docs) |
| Cursor-Governance | 1353 (train A: 1332, 1335, 1338, 1341) | `13938a44` | `94e7399774c34b3ac6189ec7d508a97ac32e0bf2` | PASS, issuecomment-7334037648 |
| Enrichment.Inference.Engine | 473 | `bed1fa9b` | `5277b04f7b605a94f2c246d238f6ba1dba95b26b` | PASS, issuecomment-7333867403 |
| Cursor-Governance | 1356 (train B: 1336, 1330, 1333) | `1e521899` | `74eba4cb4c314d5129998ed809cbaf4a6a1465dd` | PASS, issuecomment-7334314086 |
| Enrichment.Inference.Engine | 483 | `7aa7a1e5` | `8185c455434019765f88f974d3a6304714a673a8` | PASS, issuecomment-7334173252 |
| Enrichment.Inference.Engine | 482 | `0537b59b` | `db983bdae650931d9c0a2af9ccf78e70049aac17` | PASS, issuecomment-7334172945 |
| l9-ci-core | 408 | `79b813d7` | `c1f964d9265fbd3ed4cdab4cce82a31c073eeb4c` | PASS, issuecomment-7334528815 |

The repo CTOs' sessions are refused the merge command by their permission layer, so they send ready lines and the
master merges. A non-docs pull request is merged only on an audit verdict posted on the pull request for the exact head.

Dependabot pull requests closed on the owner's instruction, by the master where a CTO session was refused the close:
Cognitive.Engine.Graphs 589 and 590, l9-ci-core 386, Gate_SDK 95. The EIE CTO closed 429, 430 and 431.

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

### Q-1334-RED

- **Question:** CG 1334: the auditor's red-test branch as the lane PR has no sanctioned publication path (make pr refuses a red tree; a raw first push is denied)?
- **Answer:** A: builder publishes a first green commit through make pr, auditor pushes red tests onto the open PR
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T03:21:41Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: no gate change. The lane's first published commit is green and carries the lane spec only, no product code; the auditor then pushes its red tests onto that open PR; the builder builds after. This amends the owner-approved one-PR sentence (D-ONEPR) in MODE.yaml, so the wording goes to the owner for confirmation; 1334 does not hold its train for it.

### Q-1334-ENFORCE

- **Question:** CG 1334: one_pr_per_lane and byte-identity are prompt text only?
- **Answer:** A: procedure now, mechanical check after the drain
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T03:21:48Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: procedure suffices for the drain (byte-identity proven in every posted PASS); the mechanical check is a follow-up lane after the drain.

### Q-1333-NEUTRAL

- **Question:** CG 1333: a Dependabot run without GH_TOKEN records not_run but the job succeeds and the merge tool counts it passed?
- **Answer:** A: fail closed, named state NOT_RUN: Dependabot run lacks GH_TOKEN
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T03:21:55Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: fail closed with a named state; NOT RUN is never PASS. Removal trigger: the owner provisions the Dependabot GH_TOKEN secret. Dependabot PRs cannot merge until then.

### BOOTSTRAP-SEPARATE

- **Question:** Should the Claude Code CLI bootstrap repair unify with the Manus bootstrap?
- **Answer:** A: no: Claude Code CLI and Manus keep separate bootstraps; the Manus one works and is not touched
- **Decided by:** owner, 2026-12-02T03:22:25Z
- **Note:** owner 2026-12-02, verbatim: "No. Claude Code cli and Manius have separate bootstraps Because Manis works and Claude Code cli doesnt." Corrects the master, who had proposed one bootstrap for Web, CLI and Manus. Lane CLI-BOOTSTRAP reuses the Claude Code WEB bootstrap code only and changes nothing under environment/agents/adapters/manus/.

### LAW-PR-SPRAWL

- **Question:** Add to CANONICAL_LAW that pull-request sprawl is to be avoided and prevented?
- **Answer:** A: yes, append a law section: PR sprawl is avoided and prevented so that merging takes less time and compute
- **Decided by:** owner, 2026-12-02T03:41:54Z
- **Note:** owner 2026-12-02, verbatim: "I am disappointed you made auditors increase pr sprawl that had to get fixed after. I hope it is fixed. Update canonical law that pr sprawl is to be avoided and prevented so merging takes less time and compute". The master drafts the section; it lands by the protected-root append procedure in an audited PR; the owner may amend the wording.

### QUEUE-REF-DELETE

- **Question:** Delete the retired merge-queue branch gh-readonly-queue/main/pr-1140-6106fece... on Cursor-Governance?
- **Answer:** A: yes, delete it
- **Decided by:** owner, 2026-12-02T03:42:01Z
- **Note:** owner 2026-12-02, verbatim: "Delete the existing Que I dunno how", then "L9_GIT_DESTRUCTIVE_AUTHORIZED: delete the retired merge que". NOT DONE: git_guardrails reads that variable only from the hook process environment; an authorization typed in chat does not reach it, and both the REST DELETE and git push --delete were refused. The master did not route around it. Content check: the branch single commit f2e0ce3b is contained in PR 1140 real merge d1685f2d on main. Open: owner deletes it in the GitHub branches page, or a governed way to consume a recorded owner instruction is built.

### D-ONEPR-2 (SUPERSEDED; see the entry that names it)

- **Question:** Replace the owner-approved one-PR-per-lane sentence in the CTO protocol (MODE.yaml, PR 1334) with: "An auditor's failing tests are committed to the lane's single pull request, not a separate one: onto the lane PR's branch once it is open; when no lane PR exists, the builder first publishes a green commit carrying only the lane's spec, with no product code, through make pr, the auditor then commits its tests onto that open PR, and the builder builds on it; a red-test branch is never a first publication; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit."?
- **Answer:** A: approved as written
- **Decided by:** owner, 2026-12-02T03:46:06Z
- **Note:** owner 2026-12-02, verbatim: "D-ONEPR-2: A"

### CICORE-RESUME

- **Question:** Launch an l9-ci-core CTO for the upstream CI work?
- **Answer:** A: yes: resume ci-core-analyze-01 with a new CTO; scope CI to the change (CI-CLASS), remove duplicated runs, and the upstream items the other repos wait on
- **Decided by:** owner, 2026-12-02T03:46:32Z
- **Note:** owner 2026-12-02, verbatim: "Launch a l9-ci-core cto to handle the upstream work". Same day, on CI scope: "I still think ci is scoped too broadly. The PRs are small. The ci checks the entire code every pr. That sounds excessive to me". Recorded in the CI-CLASS spec from 2026-12-01: "docs prs should get minimal if any scans and never hold up another code prs merge - not all prs are created equal so they should NOT be treated equal - this would be an upstream CI change".

### AUDIT-FLOW

- **Question:** What is the builder / auditor workflow on a lane?
- **Answer:** A: the coding agent codes to the CTO's spec and publishes the lane PR; the auditor audits the code in that PR and adds tests (plural) to the open PR instead of audit findings; the coding agent fixes the PR so the tests pass
- **Decided by:** owner, 2026-12-02T03:49:10Z
- **Note:** owner 2026-12-02, verbatim: "Do u mean the workflow becomes coding agent pushes a spec. Auditor writes tests. Coding agent writes code? That sounds incredibly inefficient. Coding agent codes to spec from cto. Auditor audits code in pr and adds tests plural to open pr instead of audit findings. Coding agent fixes pr so tests pass." Supersedes D-ONEPR-2 (approved minutes earlier on the master recommendation) and the master rulings Q-1334-RED and the tests-before-build directives of this sitting; those were the master error. Consistent with the owner 2026-11-30 ruling: "Auditor findings should result in not simple patches but assertions and tests that fail -> agent fixes code so tests pass."

### DOCS-DEFER

- **Question:** Docs work versus code work this sitting?
- **Answer:** A: defer docs, prioritize code
- **Decided by:** owner, 2026-12-02T03:50:26Z
- **Note:** owner 2026-12-02, verbatim: "Defer docs prioritize code". Master reading: no builder, auditor or CI cycle is spent on docs-only PRs, pack updates, runbooks or docs trains while a code PR can be advanced; docs already written stay on their branches and merge in one batch when code is not waiting.

### SPEC-IN-PR

- **Question:** Where does the lane spec live for the audit?
- **Answer:** A: the coding agent includes the CTO's spec in the lane PR with the code, so the auditor has both in one place
- **Decided by:** owner, 2026-12-02T03:51:13Z
- **Note:** owner 2026-12-02, verbatim: "Coding agent should include the spec with the code so auditor has both". Amends AUDIT-FLOW step 1: the spec is not left only in the pack or the brief; it is committed in the lane PR, never as a PR of its own.

### PROTOCOL-SENTENCE

- **Question:** Approve the protocol sentence for PR 1334: "The builder codes to the CTO's spec and publishes the lane's single pull request carrying both the spec and the code; the auditor audits the code against that spec in the pull request and delivers its findings as failing tests committed to that same pull request, never as a separate pull request and never as prose alone; the builder fixes the code until they pass; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit."?
- **Answer:** A: goes in as written
- **Decided by:** owner, 2026-12-02T03:53:02Z
- **Note:** owner 2026-12-02, verbatim: "it goes in as written." Same message: "merge train B when its ready" (standing instruction; the master merges each train on its ready line).

### X-CEG-ROWREFUSE

- **Question:** EIE guard: an identity-only row cannot create a new Facility on CEG (name is required), and the failure is retried to failed_terminal, losing the whole intent. Fix?
- **Answer:** 1: while the contract is unproven and any shared field would be withheld, defer the WHOLE intent and send nothing; replay in order once live
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T03:53:42Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: one rule, fails closed, zero loss, keeps the M16 promise; the only cost is non-shared enrichment not reaching the graph during a window the owner controls. Found by Gate live docker rail after 473 merged; verified at CEG 1f849d2 and EIE 5277b04f by the EIE CTO. Lane L5-GUARD-2, ranked above L10-c4; 455 does not merge before it. 473 is merged but not deployed, so nothing live is affected.

### CICLASS-DESIGN

- **Question:** l9-ci-core: build the CI-CLASS design (PR classes from the diff; only docs is lean; fail closed to the full run; no job skipped; required check and ruleset unchanged; opt-in then shadow per consumer)?
- **Answer:** A: build as proposed, opt-in and shadow first
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T03:56:29Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: build as proposed. Shadow shortened from one week to: at least 48 hours AND at least 10 docs-class PRs per consumer with zero lean-versus-full mismatches. Phase 2 (scoping tests on code PRs to the changed paths, full suite once in the merge queue and nightly) comes back as its own design question; the owner's concern covers code PRs too, and this phase only relieves docs.

### DEDUP-OWNER

- **Question:** Cursor-Governance runs CodeQL and make test-fast twice per PR (its own workflows and Core). Single owner?
- **Answer:** A: Core is the single owner; Cursor-Governance stops its duplicate runs
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T03:56:36Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: Core owns both; nothing disappears. Cursor-Governance deletes its codeql*.yml once Core's nightly sink is verified to keep uploading its alerts, and its Test Suite job stays under the same name as lint-only on pull_request and merge_group, so the ruleset needs no change and no owner action; the nightly full suite stays.

### SDK-ERRLOG

- **Question:** Node failure responses carry only the error class name and the node does not log the reason (Gate_SDK runtime). What now?
- **Answer:** A: option 1 now (test rails turn on full error messages) and option 2 (the SDK logs the reason on the node) queued for the next SDK release
- **Decided by:** owner, 2026-12-02T03:57:27Z
- **Note:** owner 2026-12-02, verbatim: "option 1 now and option 2 queued for the next SDK release." Same message: "merge train C when its ready" (standing). Master scope for option 1: the seam rail harness only, which needs no Docker file; the docker rail would need a compose change and is not included unless the owner says so.

### PHASE2-DESIGN

- **Question:** l9-ci-core phase 2: code PRs run only the tests that own the changed paths (coverage-derived map from the nightly plus declared rules), fail closed to the full suite, full suite once in the merge queue and nightly?
- **Answer:** A: build after CI-CLASS merges; enforce only on repositories with a merge queue (Cursor-Governance first), shadow everywhere else
- **Decided by:** master CTO under OP-DELEGATE, 2026-12-02T04:00:49Z
- **Note:** master CTO under OP-DELEGATE 2026-12-02: without a queue a missed test lands on main and only the nightly catches it, so enforcement follows the queue; shadow costs nothing in safety. Duplicate runs measured by the l9-ci-core CTO: EIE PR 480 ran the tests 3 times, lint 3 times, CodeQL 3 times, Semgrep twice, gitleaks twice (Core as single owner saves about 40 percent); Gate PR 107 ran the tests twice and CodeQL twice (about 27 percent).

### DEPENDABOT-PAUSE (SUPERSEDED; see the entry that names it)

- **Question:** Pause Dependabot?
- **Answer:** A: yes: set its open-PR limit to zero and leave security updates on
- **Decided by:** owner, 2026-12-02T04:08:40Z
- **Note:** owner 2026-12-02, verbatim: "yes pause dependabot" and "set its open-PR limit to zero and leave security updates on". Earlier: "I dont trust dependabot yet". Implementation fact (l9-ci-core CTO): consumers .github/dependabot.yml is a managed file rendered by Quantum-L9/.github ops/render-dependabot.js (ADR 0019); l9-ci-core has its own file pinned by a governance test.

### CG-TOP5

- **Question:** Cursor-Governance priority?
- **Answer:** A: these five first: the three queue PRs (1320, 1322, 1357) and the two protocol PRs (1334, 1324)
- **Decided by:** owner, 2026-12-02T04:08:48Z
- **Note:** owner 2026-12-02, verbatim: "Prioritize these 5: The queue is blocked by three code PRs, a law text and three steps of yours. The new protocol is blocked by two PRs."

### MEMORY-HANDS-OFF

- **Question:** Who works the memory lane?
- **Answer:** A: Manus is working on memory; the CTO swarms do not touch that lane
- **Decided by:** owner, 2026-12-02T04:09:37Z
- **Note:** owner 2026-12-02, verbatim: "Manus is working on memory. Dont touch that lane". Master reading: no push, audit, catch-up, retarget, close or merge by any CTO swarm on the memory pull requests in Cursor-Governance (1342, 1283, 1326, 1314, 1299, 1305, 1306, 1340, 1294, 1331) or anything in l9-graphiti-memory; a ready line for one of them is merged only on the owner word.

### DEPENDABOT-PAUSE-OUT

- **Question:** Is the Dependabot pause in scope?
- **Answer:** A: no, it is out of scope; no lane, no file change
- **Decided by:** owner, 2026-12-02T04:11:32Z
- **Note:** owner 2026-12-02, verbatim: "Dependabot pause is out of scope." Supersedes DEPENDABOT-PAUSE of the same morning. All pause work is cancelled; Dependabot PRs already closed stay closed; nothing is changed in any dependabot.yml.

### HX2

- **Question:** May Cursor-Governance and the engines' source go to DeepSeek's API for standing hosted execution (not only the pre-pilot)?
- **Answer:** yes
- **Decided by:** owner, 2026-12-03
- **Note:** owner 2026-12-03, verbatim: "HX2 yes, HX3 as proposed, HX5: 8 workers, why flash over pro for pec?". Recorded by hand by the master CTO of session `session_01FYrDGZqNxLcMEnYvoD6VhW`, not rendered from `cto_campaign.py decide`. Bounded by HX3's exclusions.

### HX3

- **Question:** Fence hosted workers from the code that governs them, as proposed in v0.3 DESIGN C6?
- **Answer:** as proposed
- **Decided by:** owner, 2026-12-03
- **Note:** owner 2026-12-03, verbatim, in the same message as HX2: "HX3 as proposed". Off-limits to hosted workers: ops/autonomy gates, CANONICAL_LAW.md, AGENTS.md, governance/*/MODE.yaml, environment/program-execution, the Manus adapter, the Cursor-Governance memory lane.

### HX5

- **Question:** CTO container size, worker model and spend ceilings?
- **Answer:** 8 workers; pro; no ceiling for now; flash only for read-only recon sub-agents
- **Decided by:** owner, 2026-12-03
- **Note:** owner 2026-12-03, verbatim: "HX5: 8 workers" (in the HX2 message) and "pro, no ceiling for now - coding agent can use flash for it's recon sub-agents and sub-agents that are read only etc... where reasoning isn't needed - otherwise coding agent should be PRO". Still open (HX5-REST): machine size, API rate ceiling, region, provider retention, access identity.

