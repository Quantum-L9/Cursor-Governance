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
    "last_digest": null,
    "last_tick_at": null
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
  "updated_at": "2026-12-02T02:35:21Z"
}
```
