# Verbatim ledgers

The registry mirror refused every write (archived CTO sessions still own the claims), so these copies are the record a successor master restores from.

## decisions.json

```json
{
  "decisions": [
    {
      "answer": "ODOO",
      "answered_at": "2026-12-02T02:23:00Z",
      "asked_at": "2026-12-02T02:22:57Z",
      "id": "FW-OWN",
      "note": "operator 2026-12-01: \"weight / freight domain logic belongs in Odoo not Cognitive.Engine.Graphs\"; restated 2026-12-02 to the master. CEG l-viability stays HOLD and is not released as written; V4 tier values (12k/200, 20k/300, 40k/300->500) are the Odoo policy baseline, not CEG defaults. Source: Cursor-Governance PR 1346 docs/campaigns/12-01-26/LAST_MILE_MASTER_CTO/CTO_Brief_Freight_Weight_Ownership_2026-12-01.md",
      "options": [
        {
          "key": "ODOO",
          "text": "Odoo (cryptoxdog/IB-Odoo_19) owns the policy, tiers, defaults and economics; CEG stays domain-neutral and executes only generic caller-supplied distance/filter/score parameters"
        },
        {
          "key": "CEG",
          "text": "CEG owns it (l-viability as specified)"
        }
      ],
      "question": "Where does the freight/weight commercial viability policy live?",
      "recommended": "ODOO",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:23:05Z",
      "asked_at": "2026-12-02T02:23:02Z",
      "id": "MODELS",
      "note": "operator 2026-12-02: \"you are master - you are fable - they are opus 5.5 medium\"",
      "options": [
        {
          "key": "A",
          "text": "master is the only Fable session; CTOs and every swarm agent are claude-opus-5-5 at medium effort"
        },
        {
          "key": "B",
          "text": "other"
        }
      ],
      "question": "Which model runs each role?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:23:10Z",
      "asked_at": "2026-12-02T02:23:08Z",
      "id": "PRIORITY",
      "note": "operator 2026-12-02: EIE \"is the most behind one\"; \"gate needs some work\"; CEG \"is good for now until gate and EIE catch up so prioritize those\"",
      "options": [
        {
          "key": "A",
          "text": "EIE first (most behind), then Gate; CEG holds until Gate and EIE catch up; Gate_SDK only as Gate needs it"
        },
        {
          "key": "B",
          "text": "all four in parallel"
        }
      ],
      "question": "Repository priority for this sitting?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:23:25Z",
      "asked_at": "2026-12-02T02:23:22Z",
      "id": "POOL-CAP",
      "note": "operator 2026-12-02: \"cap each cto at 5 active coding sessions and 1 auditor each\"; \"auditor agent must be one of the cto agentic swarm members\"",
      "options": [
        {
          "key": "A",
          "text": "at most 5 active coding sessions and exactly 1 auditor per CTO; the auditor is a member of that CTO's swarm"
        },
        {
          "key": "B",
          "text": "four builders and one auditor"
        }
      ],
      "question": "Pool size per repo CTO?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:33:28Z",
      "asked_at": "2026-12-02T02:33:24Z",
      "id": "CG-RESUME",
      "note": "operator 2026-12-02: \"resume the Cursor-Governance campaign. Start by having new cto fix up open PRs and merging when ready so merge Que can be safely turned on for this repo and l9-graphiti-memory which has a back log. We will get to that next\". The operator also supplied re-audit round 2 (R01-R13). Queue activation itself stays an operator act. Odoo and CEG deferred by the operator this sitting.",
      "options": [
        {
          "key": "A",
          "text": "resume with a new CTO; first fix up the open PRs and merge each when ready, so the merge queue can be safely turned on for Cursor-Governance; l9-graphiti-memory (which has a backlog) comes next, not now"
        },
        {
          "key": "B",
          "text": "stay halted"
        }
      ],
      "question": "Resume the Cursor-Governance campaign (CG-GOV-FRICTION-2026-12-01-v1)?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "1",
      "answered_at": "2026-12-02T02:40:05Z",
      "asked_at": "2026-12-02T02:35:40Z",
      "id": "M4M2-CALLER",
      "note": "operator 2026-12-02: \"M4M2-CALLER: 1\". Approves exactly one new additive test-only Docker file, constellation-gate/tests/e2e/docker/compose.two-writer-callers.yml; compose.yml and compose.two-writer.yml stay byte-unchanged. No other Docker or deploy file is approved.",
      "options": [
        {
          "key": "1",
          "text": "new additive test-only Docker file constellation-gate/tests/e2e/docker/compose.two-writer-callers.yml, layered only in two-writer mode; adds an odoo-e2e caller-policy entry and its ed25519 algorithm to the gate service environment; compose.yml and compose.two-writer.yml byte-unchanged"
        },
        {
          "key": "2",
          "text": "no Docker file; P2 signs as enrichment-engine; the observed writer is proven only by the Neo4j seed and the verdict says so"
        },
        {
          "key": "3",
          "text": "edit compose.yml to rebind gate-e2e to odoo-plasticos-sync (changes the default configuration)"
        },
        {
          "key": "4",
          "text": "edit compose.two-writer.yml to map e2e-driver to observed (departs from the production writer map, loses the negative rail)"
        }
      ],
      "question": "Gate lane 4m-2 (docker two-writer rail): how does the driver's P2 sync reach CEG as the Odoo observed writer? Replaces M19 and Q4M2-P2.",
      "recommended": "1",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:36:03Z",
      "asked_at": "2026-12-02T02:36:00Z",
      "id": "MEM-DEFER",
      "note": "operator 2026-12-02: \"Defer resuming l9-graphiti-memory work until all open PRs in Cursor-Governance are merged. So that is on hold.\"",
      "options": [
        {
          "key": "A",
          "text": "on hold until every open Cursor-Governance PR is merged"
        },
        {
          "key": "B",
          "text": "next, in parallel"
        }
      ],
      "question": "When does l9-graphiti-memory work resume?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "3",
      "answered_at": "2026-12-02T02:49:23Z",
      "asked_at": "2026-12-02T02:42:21Z",
      "id": "INFRA-WIDE",
      "note": "operator 2026-12-02, verbatim: \"approve the .l9/deployment.yaml change\". Scope as narrowed by K8S-DEFER: D1 ONLY, .l9/deployment.yaml line 54 GATE_REGISTRATION_ENABLED \"true\" -> \"false\" (implements DG4a; applies to every environment that profile deploys). D2, D3 and the Helm values are deferred with the Kubernetes path. A file edit, not a deploy.",
      "options": [
        {
          "key": "1",
          "text": "approve D1+D2+D3 as written; staging-runs-as-prod and the Helm values gap become follow-ups"
        },
        {
          "key": "2",
          "text": "approve D1+D2+D3 and also set L9_ENVIRONMENT=staging in the staging overlay and close the same gap in the Helm values, in one lane"
        },
        {
          "key": "3",
          "text": "approve D1+D2 now; D3 waits for the version number"
        },
        {
          "key": "4",
          "text": "hold all of it"
        }
      ],
      "question": "EIE protected deploy files: approve the edits needed for a tagged release to start in staging and prod? (D1 .l9/deployment.yaml GATE_REGISTRATION_ENABLED true->false; D2 staging and production kustomize overlays add GATE_REGISTRATION_ENABLED=false, L9_GATE_SIGNING_KEY_IDS=<operator-supplied ids>, L9_ENFORCE_GATE_ONLY_INGRESS=true; D3 version lines in Chart.yaml and base/deployment.yaml)",
      "recommended": "2",
      "state": "superseded",
      "superseded_by": "INFRA-D1",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:46:03Z",
      "asked_at": "2026-12-02T02:46:00Z",
      "id": "OP-DELEGATE",
      "note": "operator 2026-12-02, in reply to the proposed split: \"Yes. All that reports to operator will report to master cto.\" Earlier the same day: \"You would assume the operator role so I can be promoted\". Not yet written into CANONICAL_LAW or MODE.yaml: gates that require the human operator own words still refuse; the master never fabricates them. The master reports its decisions to the owner in a digest; the owner may overrule any.",
      "options": [
        {
          "key": "A",
          "text": "yes, on the split the master proposed 2026-12-02: master decides lane priorities, scope and test-intent rulings, cross-repo trade-offs, merge directives at CI green + audit PASS, plan approvals for the hosted executor within an owner-set budget, routine release housekeeping, test-only infrastructure, and staging/test deploy files; the owner keeps money and accounts, secrets and keys, production deploys/promotions/live flag flips, GitHub settings (visibility, rulesets, merge-queue activation), changes to the law and to the master's own authority, sending private source to an outside provider, and production deploy files"
        },
        {
          "key": "B",
          "text": "no"
        }
      ],
      "question": "Does the master CTO assume the operator role?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:46:10Z",
      "asked_at": "2026-12-02T02:46:07Z",
      "id": "K8S-DEFER",
      "note": "operator 2026-12-02: \"K8 never worked it was aspirational. Defer\". Master reading: covers G7 k8s-deploy.yml, INFRA-WIDE D2 (kustomize overlays), D3 (Chart.yaml, base/deployment.yaml version lines) and the Helm values gap. INFRA-WIDE narrows to D1 (.l9/deployment.yaml, the profile l9-deploy actually uses).",
      "options": [
        {
          "key": "A",
          "text": "deferred: it never worked and was aspirational; no lane, no edits, not a release prerequisite"
        },
        {
          "key": "B",
          "text": "fix now"
        }
      ],
      "question": "EIE Kubernetes deploy path (k8s-deploy.yml, infra/k8s kustomize overlays, Helm chart)?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:46:16Z",
      "asked_at": "2026-12-02T02:46:13Z",
      "id": "REL-SCAN-BLOCK",
      "note": "decided by the master CTO under OP-DELEGATE, 2026-12-02: notes are informational and test fixtures never ship; the test-only lane still runs, it is not a release gate.",
      "options": [
        {
          "key": "A",
          "text": "no; the 11 non-test findings (lane SCAN-WF) do"
        },
        {
          "key": "B",
          "text": "yes, all block"
        }
      ],
      "question": "Do Bandit notes and test-only code-scanning findings block an EIE release?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:46:22Z",
      "asked_at": "2026-12-02T02:46:19Z",
      "id": "REL-DRAFTS",
      "note": "decided by the master CTO under OP-DELEGATE, 2026-12-02: tags are cut last (owner ruling); a seeded baseline tag would be a release tag by another name.",
      "options": [
        {
          "key": "A",
          "text": "delete the drafts in the release lane and let the first real tag become the base; no baseline tag seeded now"
        },
        {
          "key": "B",
          "text": "seed a baseline tag now"
        }
      ],
      "question": "EIE release-drafter duplicate v0.0.1 drafts?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:48:34Z",
      "asked_at": "2026-12-02T02:48:31Z",
      "id": "R10-MISSING",
      "note": "master CTO under OP-DELEGATE 2026-12-02: one parser, one verdict. The file is tracked and ships with MQ-c, so a missing file is a broken install, not a compatibility case; the refusal must be a named state that says how to restore it.",
      "options": [
        {
          "key": "A",
          "text": "publisher takes merge_gate's existing verdict through the one shared parser"
        },
        {
          "key": "B",
          "text": "publisher keeps missing = plain"
        },
        {
          "key": "C",
          "text": "both treat missing as UNKNOWN distinct from empty"
        }
      ],
      "question": "CG 1322 vs 1320: publisher reading of a missing ops/config/merge-queue.json?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:48:41Z",
      "asked_at": "2026-12-02T02:48:38Z",
      "id": "R10-NOEVENTS",
      "note": "master CTO under OP-DELEGATE 2026-12-02: unknown on a queue base only; non-queue bases never read the timeline and stay byte-identical.",
      "options": [
        {
          "key": "A",
          "text": "unknown on a queue base only, publisher refuses"
        },
        {
          "key": "B",
          "text": "not_queued, documented"
        }
      ],
      "question": "CG 1322: timeline with no events?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:48:48Z",
      "asked_at": "2026-12-02T02:48:45Z",
      "id": "R13-SEQ",
      "note": "master CTO under OP-DELEGATE 2026-12-02: soft advisory order; only explicit prerequisites are hard edges; a hard-edge cycle is still reported as a contradiction, never silently blocked.",
      "options": [
        {
          "key": "A",
          "text": "soft"
        },
        {
          "key": "B",
          "text": "hard, owner narrows text"
        },
        {
          "key": "C",
          "text": "hard, parser rejects"
        }
      ],
      "question": "CG 1341: is 'sequenced with' in LANE_MATRIX a hard prerequisite?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:51:11Z",
      "asked_at": "2026-12-02T02:51:07Z",
      "id": "INFRA-D1",
      "note": "owner 2026-12-02, verbatim: \"approve the .l9/deployment.yaml change\". Supersedes INFRA-WIDE, whose option 3 was recorded in error for this narrower approval. Implements DG4a; applies to every environment that profile deploys. A file edit, not a deploy.",
      "options": [
        {
          "key": "A",
          "text": "approved, that one line only; the Kubernetes overlays, Helm values and version lines stay deferred (K8S-DEFER)"
        },
        {
          "key": "B",
          "text": "hold"
        }
      ],
      "question": "EIE protected deploy file .l9/deployment.yaml line 54: change GATE_REGISTRATION_ENABLED from true to false?",
      "recommended": "A",
      "state": "answered",
      "supersedes": "INFRA-WIDE"
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:52:59Z",
      "asked_at": "2026-12-02T02:52:55Z",
      "id": "EIE-VERSION",
      "note": "master CTO under OP-DELEGATE 2026-12-02: breaking under docs/contracts/VERSIONING.md:17-19: Gate-only ingress 403, startup refusals, 400->404 and 403 status changes, approve body shape, degraded replacing failed, stricter ack parser, wire row changes, plus pending 473 and 455. openapi.yaml 2.5.0 was bumped on its own track against VERSIONING.md:35-38 and realigns to 3.0.0. The tag itself is cut last, on the master GATE.",
      "options": [
        {
          "key": "A",
          "text": "3.0.0"
        },
        {
          "key": "B",
          "text": "2.4.0"
        }
      ],
      "question": "EIE release version?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "1",
      "answered_at": "2026-12-02T02:53:05Z",
      "asked_at": "2026-12-02T02:53:02Z",
      "id": "L5-GUARD-C",
      "note": "master CTO under OP-DELEGATE 2026-12-02: one atomic rule covering inline and recovery claims, no production-dead parameter; the auditor edits only the setup of its own helpers, assertions unchanged; the builder test that asserted the defect is corrected as a test defect. Added conditions: dropping the oldest deferred version at the bound must release the hold (no deadlock), and held newer versions are visible in the deferred observability.",
      "options": [
        {
          "key": "1",
          "text": "store-level hold: a deferred older version blocks newer claims of the subject"
        },
        {
          "key": "2",
          "text": "split with a wait_behind_deferred keyword"
        },
        {
          "key": "3",
          "text": "send-time hold in the coordinator"
        },
        {
          "key": "4",
          "text": "accept as residual risk"
        }
      ],
      "question": "EIE 473: fix for a newer version sent ahead of an older deferred one (admitted values lost)?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "1",
      "answered_at": "2026-12-02T02:53:12Z",
      "asked_at": "2026-12-02T02:53:09Z",
      "id": "L5-C-F1",
      "note": "master CTO under OP-DELEGATE 2026-12-02: no Odoo value is lost and no row refused on the EIE/CEG step; the zombie-line risk matters only once Odoo deletes are expected to win. Goes into the order-A runbook as a gate before step 3.",
      "options": [
        {
          "key": "1",
          "text": "not for EIE merge or deploy (455 + 473); required before Odoo sync goes live"
        },
        {
          "key": "2",
          "text": "prerequisite for the 455 deploy"
        },
        {
          "key": "3",
          "text": "not a prerequisite"
        }
      ],
      "question": "Is EIE L5-C-F1 (echo admission) a deploy prerequisite of 455?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T02:53:19Z",
      "asked_at": "2026-12-02T02:53:15Z",
      "id": "EIE-HELD",
      "note": "master CTO under OP-DELEGATE 2026-12-02: H1=A hash_api_key helper, auditor chassis review as the gate, alert stays open and reported, no dismissal; H4 close as answered by D1; H5 defer past release; H6 keep accept-and-ignore, close; H7 after release; H8 before release after order 1-3; H9 defer (CEG on hold); H10 close as not this campaign; H12 confirmed OFF (owner ruling 2026-12-01); H13 spec after release, low priority. Gate G11=A runbook corrected, profile untouched; G12=A after EIE 473/455 merge, M17=A confirmed; lane 3d one tag v1.2.0, bump at the final GATE.",
      "options": [
        {
          "key": "A",
          "text": "as recommended by the repo CTOs, see note"
        },
        {
          "key": "B",
          "text": "other"
        }
      ],
      "question": "EIE held items H1,H4-H10,H12,H13 and Gate G11,G12,3d?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "1",
      "answered_at": "2026-12-02T02:59:33Z",
      "asked_at": "2026-12-02T02:55:22Z",
      "id": "EIE-DEPLOY-PROFILE",
      "note": "owner 2026-12-02, verbatim: \"1\", in reply to the master listing EIE-DEPLOY-PROFILE with options 1-3 as the open numbered question. Approves: the comment-only names edit in .l9/deployment.yaml lines 43-47; l9-release.yml building Dockerfile.prod; one clarifying line appended to EIE AGENTS.md; migrations stay expand-only while automatic rollback is on. File edits, not a deploy.",
      "options": [
        {
          "key": "1",
          "text": "the l9-deploy pre-start migration is the one sanctioned path: release builds Dockerfile.prod (no migrate-on-start), one clarifying line appended to AGENTS.md, migrations stay expand-only while automatic rollback is on; plus the comment edit"
        },
        {
          "key": "2",
          "text": "migration becomes an operator step before each rollout; profile migrations off; release Dockerfile.prod; plus the comment edit"
        },
        {
          "key": "3",
          "text": "leave as is"
        }
      ],
      "question": "EIE production deploy profile: (1) comment-only edit in .l9/deployment.yaml lines 43-47 naming every variable Infisical must hold (names only); (2) migration policy: the profile runs alembic as an l9-deploy pre-start step after a verified backup, the released image also migrates on start, and AGENTS.md:305 forbids agents running it in production.",
      "recommended": "1",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:00:35Z",
      "asked_at": "2026-12-02T03:00:31Z",
      "id": "HX-PREPILOT",
      "note": "owner 2026-12-02, verbatim: \"Yes try the pre pilot using Claude Code cli inside docker\". Earlier: \"What about deep seek? It is already configured and working in Claude Code cli on my cursor\". Master reading: the Yes answers the data question for this pre-pilot; scope is one low-risk lane, stopped at local commits, nothing published by the worker.",
      "options": [
        {
          "key": "A",
          "text": "yes, run it with the Claude Code CLI inside Docker"
        },
        {
          "key": "B",
          "text": "no"
        }
      ],
      "question": "Run the DeepSeek pre-pilot (Program Execution worker = Claude Code CLI backed by DeepSeek), and may Cursor-Governance source go to DeepSeek for it?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:13:19Z",
      "asked_at": "2026-12-02T03:13:15Z",
      "id": "CLI-BOOTSTRAP",
      "note": "owner 2026-12-02, verbatim: \"I think it is not just headless cli I think it is Claude Code cli. It never worked perfectly. It needs to use as much of the Claude Code Web bootstrap existing code. But be a coding agent by default. With projections bound for coding agent like Claude Code web coding agents\". Earlier: \"Claude Code cli bootstrap and projection binding may need repair.\" Master note: coding-agent mode is opt-in today (governance/coding-agent-mode/MODE.yaml default false, always_enabled false); making it the CLI default is a contract change the owner has now directed; it still lands by an audited PR.",
      "options": [
        {
          "key": "A",
          "text": "yes: the CLI reuses as much of the Claude Code Web bootstrap code as possible, is a coding agent by default, and has the coding-agent projections bound the way Claude Code Web coding agents do"
        },
        {
          "key": "B",
          "text": "headless-only fix"
        }
      ],
      "question": "Repair the Claude Code CLI surface (not only headless use)?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:21:41Z",
      "asked_at": "2026-12-02T03:21:37Z",
      "id": "Q-1334-RED",
      "note": "master CTO under OP-DELEGATE 2026-12-02: no gate change. The lane's first published commit is green and carries the lane spec only, no product code; the auditor then pushes its red tests onto that open PR; the builder builds after. This amends the owner-approved one-PR sentence (D-ONEPR) in MODE.yaml, so the wording goes to the owner for confirmation; 1334 does not hold its train for it.",
      "options": [
        {
          "key": "A",
          "text": "builder publishes a first green commit through make pr, auditor pushes red tests onto the open PR"
        },
        {
          "key": "B",
          "text": "a make pr mode for declared red tests"
        },
        {
          "key": "C",
          "text": "red-first lanes always stack on an existing open PR"
        }
      ],
      "question": "CG 1334: the auditor's red-test branch as the lane PR has no sanctioned publication path (make pr refuses a red tree; a raw first push is denied)?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:21:48Z",
      "asked_at": "2026-12-02T03:21:44Z",
      "id": "Q-1334-ENFORCE",
      "note": "master CTO under OP-DELEGATE 2026-12-02: procedure suffices for the drain (byte-identity proven in every posted PASS); the mechanical check is a follow-up lane after the drain.",
      "options": [
        {
          "key": "A",
          "text": "procedure now, mechanical check after the drain"
        },
        {
          "key": "B",
          "text": "mechanical now inside 1334"
        }
      ],
      "question": "CG 1334: one_pr_per_lane and byte-identity are prompt text only?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:21:55Z",
      "asked_at": "2026-12-02T03:21:51Z",
      "id": "Q-1333-NEUTRAL",
      "note": "master CTO under OP-DELEGATE 2026-12-02: fail closed with a named state; NOT RUN is never PASS. Removal trigger: the owner provisions the Dependabot GH_TOKEN secret. Dependabot PRs cannot merge until then.",
      "options": [
        {
          "key": "A",
          "text": "fail closed, named state NOT_RUN: Dependabot run lacks GH_TOKEN"
        },
        {
          "key": "B",
          "text": "workflow-written neutral check the merge tool treats as not passed"
        },
        {
          "key": "C",
          "text": "keep success-with-warning"
        }
      ],
      "question": "CG 1333: a Dependabot run without GH_TOKEN records not_run but the job succeeds and the merge tool counts it passed?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:22:25Z",
      "asked_at": "2026-12-02T03:22:21Z",
      "id": "BOOTSTRAP-SEPARATE",
      "note": "owner 2026-12-02, verbatim: \"No. Claude Code cli and Manius have separate bootstraps Because Manis works and Claude Code cli doesnt.\" Corrects the master, who had proposed one bootstrap for Web, CLI and Manus. Lane CLI-BOOTSTRAP reuses the Claude Code WEB bootstrap code only and changes nothing under environment/agents/adapters/manus/.",
      "options": [
        {
          "key": "A",
          "text": "no: Claude Code CLI and Manus keep separate bootstraps; the Manus one works and is not touched"
        },
        {
          "key": "B",
          "text": "one bootstrap for Web, CLI and Manus"
        }
      ],
      "question": "Should the Claude Code CLI bootstrap repair unify with the Manus bootstrap?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:41:54Z",
      "asked_at": "2026-12-02T03:41:50Z",
      "id": "LAW-PR-SPRAWL",
      "note": "owner 2026-12-02, verbatim: \"I am disappointed you made auditors increase pr sprawl that had to get fixed after. I hope it is fixed. Update canonical law that pr sprawl is to be avoided and prevented so merging takes less time and compute\". The master drafts the section; it lands by the protected-root append procedure in an audited PR; the owner may amend the wording.",
      "options": [
        {
          "key": "A",
          "text": "yes, append a law section: PR sprawl is avoided and prevented so that merging takes less time and compute"
        },
        {
          "key": "B",
          "text": "no"
        }
      ],
      "question": "Add to CANONICAL_LAW that pull-request sprawl is to be avoided and prevented?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:42:01Z",
      "asked_at": "2026-12-02T03:41:57Z",
      "id": "QUEUE-REF-DELETE",
      "note": "owner 2026-12-02, verbatim: \"Delete the existing Que I dunno how\", then \"L9_GIT_DESTRUCTIVE_AUTHORIZED: delete the retired merge que\". NOT DONE: git_guardrails reads that variable only from the hook process environment; an authorization typed in chat does not reach it, and both the REST DELETE and git push --delete were refused. The master did not route around it. Content check: the branch single commit f2e0ce3b is contained in PR 1140 real merge d1685f2d on main. Open: owner deletes it in the GitHub branches page, or a governed way to consume a recorded owner instruction is built.",
      "options": [
        {
          "key": "A",
          "text": "yes, delete it"
        },
        {
          "key": "B",
          "text": "keep"
        }
      ],
      "question": "Delete the retired merge-queue branch gh-readonly-queue/main/pr-1140-6106fece... on Cursor-Governance?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:46:06Z",
      "asked_at": "2026-12-02T03:44:37Z",
      "id": "D-ONEPR-2",
      "note": "owner 2026-12-02, verbatim: \"D-ONEPR-2: A\"",
      "options": [
        {
          "key": "A",
          "text": "approved as written"
        },
        {
          "key": "B",
          "text": "approved with edits"
        },
        {
          "key": "C",
          "text": "keep the old sentence"
        }
      ],
      "question": "Replace the owner-approved one-PR-per-lane sentence in the CTO protocol (MODE.yaml, PR 1334) with: \"An auditor's failing tests are committed to the lane's single pull request, not a separate one: onto the lane PR's branch once it is open; when no lane PR exists, the builder first publishes a green commit carrying only the lane's spec, with no product code, through make pr, the auditor then commits its tests onto that open PR, and the builder builds on it; a red-test branch is never a first publication; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit.\"?",
      "recommended": "A",
      "state": "superseded",
      "superseded_by": "AUDIT-FLOW",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:46:32Z",
      "asked_at": "2026-12-02T03:46:29Z",
      "id": "CICORE-RESUME",
      "note": "owner 2026-12-02, verbatim: \"Launch a l9-ci-core cto to handle the upstream work\". Same day, on CI scope: \"I still think ci is scoped too broadly. The PRs are small. The ci checks the entire code every pr. That sounds excessive to me\". Recorded in the CI-CLASS spec from 2026-12-01: \"docs prs should get minimal if any scans and never hold up another code prs merge - not all prs are created equal so they should NOT be treated equal - this would be an upstream CI change\".",
      "options": [
        {
          "key": "A",
          "text": "yes: resume ci-core-analyze-01 with a new CTO; scope CI to the change (CI-CLASS), remove duplicated runs, and the upstream items the other repos wait on"
        },
        {
          "key": "B",
          "text": "no"
        }
      ],
      "question": "Launch an l9-ci-core CTO for the upstream CI work?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:49:10Z",
      "asked_at": "2026-12-02T03:49:06Z",
      "id": "AUDIT-FLOW",
      "note": "owner 2026-12-02, verbatim: \"Do u mean the workflow becomes coding agent pushes a spec. Auditor writes tests. Coding agent writes code? That sounds incredibly inefficient. Coding agent codes to spec from cto. Auditor audits code in pr and adds tests plural to open pr instead of audit findings. Coding agent fixes pr so tests pass.\" Supersedes D-ONEPR-2 (approved minutes earlier on the master recommendation) and the master rulings Q-1334-RED and the tests-before-build directives of this sitting; those were the master error. Consistent with the owner 2026-11-30 ruling: \"Auditor findings should result in not simple patches but assertions and tests that fail -> agent fixes code so tests pass.\"",
      "options": [
        {
          "key": "A",
          "text": "the coding agent codes to the CTO's spec and publishes the lane PR; the auditor audits the code in that PR and adds tests (plural) to the open PR instead of audit findings; the coding agent fixes the PR so the tests pass"
        },
        {
          "key": "B",
          "text": "spec-only first commit, auditor writes tests, then the builder builds (tests before code)"
        }
      ],
      "question": "What is the builder / auditor workflow on a lane?",
      "recommended": "A",
      "state": "answered",
      "supersedes": "D-ONEPR-2"
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:50:26Z",
      "asked_at": "2026-12-02T03:50:22Z",
      "id": "DOCS-DEFER",
      "note": "owner 2026-12-02, verbatim: \"Defer docs prioritize code\". Master reading: no builder, auditor or CI cycle is spent on docs-only PRs, pack updates, runbooks or docs trains while a code PR can be advanced; docs already written stay on their branches and merge in one batch when code is not waiting.",
      "options": [
        {
          "key": "A",
          "text": "defer docs, prioritize code"
        },
        {
          "key": "B",
          "text": "both in parallel"
        }
      ],
      "question": "Docs work versus code work this sitting?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:51:13Z",
      "asked_at": "2026-12-02T03:51:09Z",
      "id": "SPEC-IN-PR",
      "note": "owner 2026-12-02, verbatim: \"Coding agent should include the spec with the code so auditor has both\". Amends AUDIT-FLOW step 1: the spec is not left only in the pack or the brief; it is committed in the lane PR, never as a PR of its own.",
      "options": [
        {
          "key": "A",
          "text": "the coding agent includes the CTO's spec in the lane PR with the code, so the auditor has both in one place"
        },
        {
          "key": "B",
          "text": "in the pack or brief only"
        }
      ],
      "question": "Where does the lane spec live for the audit?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:53:02Z",
      "asked_at": "2026-12-02T03:52:58Z",
      "id": "PROTOCOL-SENTENCE",
      "note": "owner 2026-12-02, verbatim: \"it goes in as written.\" Same message: \"merge train B when its ready\" (standing instruction; the master merges each train on its ready line).",
      "options": [
        {
          "key": "A",
          "text": "goes in as written"
        },
        {
          "key": "B",
          "text": "edits"
        }
      ],
      "question": "Approve the protocol sentence for PR 1334: \"The builder codes to the CTO's spec and publishes the lane's single pull request carrying both the spec and the code; the auditor audits the code against that spec in the pull request and delivers its findings as failing tests committed to that same pull request, never as a separate pull request and never as prose alone; the builder fixes the code until they pass; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit.\"?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "1",
      "answered_at": "2026-12-02T03:53:42Z",
      "asked_at": "2026-12-02T03:53:38Z",
      "id": "X-CEG-ROWREFUSE",
      "note": "master CTO under OP-DELEGATE 2026-12-02: one rule, fails closed, zero loss, keeps the M16 promise; the only cost is non-shared enrichment not reaching the graph during a window the owner controls. Found by Gate live docker rail after 473 merged; verified at CEG 1f849d2 and EIE 5277b04f by the EIE CTO. Lane L5-GUARD-2, ranked above L10-c4; 455 does not merge before it. 473 is merged but not deployed, so nothing live is affected.",
      "options": [
        {
          "key": "1",
          "text": "while the contract is unproven and any shared field would be withheld, defer the WHOLE intent and send nothing; replay in order once live"
        },
        {
          "key": "2",
          "text": "keep the identity-only row, treat this failure as a deferral (needs a CEG change)"
        },
        {
          "key": "3",
          "text": "send identity plus non-shared fields only for subjects EIE has an acknowledged intent for"
        },
        {
          "key": "4",
          "text": "no EIE change; CEG relaxes creation"
        }
      ],
      "question": "EIE guard: an identity-only row cannot create a new Facility on CEG (name is required), and the failure is retried to failed_terminal, losing the whole intent. Fix?",
      "recommended": "1",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:56:29Z",
      "asked_at": "2026-12-02T03:56:25Z",
      "id": "CICLASS-DESIGN",
      "note": "master CTO under OP-DELEGATE 2026-12-02: build as proposed. Shadow shortened from one week to: at least 48 hours AND at least 10 docs-class PRs per consumer with zero lean-versus-full mismatches. Phase 2 (scoping tests on code PRs to the changed paths, full suite once in the merge queue and nightly) comes back as its own design question; the owner's concern covers code PRs too, and this phase only relieves docs.",
      "options": [
        {
          "key": "A",
          "text": "build as proposed, opt-in and shadow first"
        },
        {
          "key": "B",
          "text": "docs class only, without the CodeQL no-change rule"
        },
        {
          "key": "C",
          "text": "hold"
        }
      ],
      "question": "l9-ci-core: build the CI-CLASS design (PR classes from the diff; only docs is lean; fail closed to the full run; no job skipped; required check and ruleset unchanged; opt-in then shadow per consumer)?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:56:36Z",
      "asked_at": "2026-12-02T03:56:33Z",
      "id": "DEDUP-OWNER",
      "note": "master CTO under OP-DELEGATE 2026-12-02: Core owns both; nothing disappears. Cursor-Governance deletes its codeql*.yml once Core's nightly sink is verified to keep uploading its alerts, and its Test Suite job stays under the same name as lint-only on pull_request and merge_group, so the ruleset needs no change and no owner action; the nightly full suite stays.",
      "options": [
        {
          "key": "A",
          "text": "Core is the single owner; Cursor-Governance stops its duplicate runs"
        },
        {
          "key": "B",
          "text": "keep both"
        }
      ],
      "question": "Cursor-Governance runs CodeQL and make test-fast twice per PR (its own workflows and Core). Single owner?",
      "recommended": null,
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T03:57:27Z",
      "asked_at": "2026-12-02T03:57:24Z",
      "id": "SDK-ERRLOG",
      "note": "owner 2026-12-02, verbatim: \"option 1 now and option 2 queued for the next SDK release.\" Same message: \"merge train C when its ready\" (standing). Master scope for option 1: the seam rail harness only, which needs no Docker file; the docker rail would need a compose change and is not included unless the owner says so.",
      "options": [
        {
          "key": "A",
          "text": "option 1 now (test rails turn on full error messages) and option 2 (the SDK logs the reason on the node) queued for the next SDK release"
        },
        {
          "key": "B",
          "text": "wait"
        }
      ],
      "question": "Node failure responses carry only the error class name and the node does not log the reason (Gate_SDK runtime). What now?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T04:00:49Z",
      "asked_at": "2026-12-02T04:00:45Z",
      "id": "PHASE2-DESIGN",
      "note": "master CTO under OP-DELEGATE 2026-12-02: without a queue a missed test lands on main and only the nightly catches it, so enforcement follows the queue; shadow costs nothing in safety. Duplicate runs measured by the l9-ci-core CTO: EIE PR 480 ran the tests 3 times, lint 3 times, CodeQL 3 times, Semgrep twice, gitleaks twice (Core as single owner saves about 40 percent); Gate PR 107 ran the tests twice and CodeQL twice (about 27 percent).",
      "options": [
        {
          "key": "A",
          "text": "build after CI-CLASS merges; enforce only on repositories with a merge queue (Cursor-Governance first), shadow everywhere else"
        },
        {
          "key": "B",
          "text": "also enforce on non-queued repositories with a 24 hour detection window"
        },
        {
          "key": "C",
          "text": "design only, hold"
        }
      ],
      "question": "l9-ci-core phase 2: code PRs run only the tests that own the changed paths (coverage-derived map from the nightly plus declared rules), fail closed to the full suite, full suite once in the merge queue and nightly?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T04:08:40Z",
      "asked_at": "2026-12-02T04:08:36Z",
      "id": "DEPENDABOT-PAUSE",
      "note": "owner 2026-12-02, verbatim: \"yes pause dependabot\" and \"set its open-PR limit to zero and leave security updates on\". Earlier: \"I dont trust dependabot yet\". Implementation fact (l9-ci-core CTO): consumers .github/dependabot.yml is a managed file rendered by Quantum-L9/.github ops/render-dependabot.js (ADR 0019); l9-ci-core has its own file pinned by a governance test.",
      "options": [
        {
          "key": "A",
          "text": "yes: set its open-PR limit to zero and leave security updates on"
        },
        {
          "key": "B",
          "text": "leave it on"
        }
      ],
      "question": "Pause Dependabot?",
      "recommended": "A",
      "state": "superseded",
      "superseded_by": "DEPENDABOT-PAUSE-OUT",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T04:08:48Z",
      "asked_at": "2026-12-02T04:08:44Z",
      "id": "CG-TOP5",
      "note": "owner 2026-12-02, verbatim: \"Prioritize these 5: The queue is blocked by three code PRs, a law text and three steps of yours. The new protocol is blocked by two PRs.\"",
      "options": [
        {
          "key": "A",
          "text": "these five first: the three queue PRs (1320, 1322, 1357) and the two protocol PRs (1334, 1324)"
        },
        {
          "key": "B",
          "text": "as before"
        }
      ],
      "question": "Cursor-Governance priority?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T04:09:37Z",
      "asked_at": "2026-12-02T04:09:31Z",
      "id": "MEMORY-HANDS-OFF",
      "note": "owner 2026-12-02, verbatim: \"Manus is working on memory. Dont touch that lane\". Master reading: no push, audit, catch-up, retarget, close or merge by any CTO swarm on the memory pull requests in Cursor-Governance (1342, 1283, 1326, 1314, 1299, 1305, 1306, 1340, 1294, 1331) or anything in l9-graphiti-memory; a ready line for one of them is merged only on the owner word.",
      "options": [
        {
          "key": "A",
          "text": "Manus is working on memory; the CTO swarms do not touch that lane"
        },
        {
          "key": "B",
          "text": "the Cursor-Governance swarm continues it"
        }
      ],
      "question": "Who works the memory lane?",
      "recommended": "A",
      "state": "answered",
      "supersedes": null
    },
    {
      "answer": "A",
      "answered_at": "2026-12-02T04:11:32Z",
      "asked_at": "2026-12-02T04:11:28Z",
      "id": "DEPENDABOT-PAUSE-OUT",
      "note": "owner 2026-12-02, verbatim: \"Dependabot pause is out of scope.\" Supersedes DEPENDABOT-PAUSE of the same morning. All pause work is cancelled; Dependabot PRs already closed stay closed; nothing is changed in any dependabot.yml.",
      "options": [
        {
          "key": "A",
          "text": "no, it is out of scope; no lane, no file change"
        },
        {
          "key": "B",
          "text": "continue it"
        }
      ],
      "question": "Is the Dependabot pause in scope?",
      "recommended": "A",
      "state": "answered",
      "supersedes": "DEPENDABOT-PAUSE"
    }
  ],
  "grants_permission": false,
  "schema": "l9.cto-decisions/v1"
}
```

## campaign.json

```json
{
  "campaign": "LAST-MILE-MATCHING-2026-11-30",
  "checkin": {
    "cadence_min": 20,
    "last_digest": "sha256:44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a",
    "last_tick_at": "2026-12-02T03:40:18Z"
  },
  "cto_session": "session_0144YsS5THiynBxq3ho8BE6b",
  "grants_permission": false,
  "pool": [
    {
      "agent": "eie-cto",
      "lane": "eie",
      "prs": [],
      "session": "session_0144YsS42BM2MRgUQBysZp71",
      "state": "unassigned"
    },
    {
      "agent": "gate-cto",
      "lane": "gate",
      "prs": [],
      "session": "session_0144YsS2FJKsj8oJapXgqiWR",
      "state": "unassigned"
    },
    {
      "agent": "cg-cto",
      "lane": "cg",
      "prs": [],
      "session": "session_0144YsS5TV8aXMMBLMDZjaUb",
      "state": "unassigned"
    },
    {
      "agent": "ci-core-cto",
      "lane": "ci-core",
      "prs": [],
      "session": "session_0144YsS2CmGh7qGaG1EYGHPg",
      "state": "unassigned"
    }
  ],
  "repos": [
    "Quantum-L9/Enrichment.Inference.Engine",
    "Quantum-L9/Constellation.Gate",
    "Quantum-L9/Gate_SDK",
    "Quantum-L9/Cognitive.Engine.Graphs"
  ],
  "schema": "l9.cto-campaign/v1",
  "train": null,
  "updated_at": "2026-12-02T03:47:46Z"
}
```
