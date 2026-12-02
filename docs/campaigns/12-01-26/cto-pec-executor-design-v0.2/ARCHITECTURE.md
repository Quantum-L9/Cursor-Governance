# Hosted CTO-PEC execution architecture

## Decision and scope

The operator has locked Hetzner as the sole execution-host platform. Cursor-Governance must become private after the current deployment sprint and before deployment to any host. This is a host placement decision, not a new L9 product, Node, scheduler, or inference engine. A persistent, pinned Cursor-Governance checkout supplies existing execution code. Claude Code CLI is the host interface; DeepSeek supplies reasoning via the Anthropic-compatible API. The entire execution path is headless; no workstation, IDE, or workstation relay participates. CTO and independent auditor remain Claude Code Web sessions. Program Controller remains the single owner of Program execution state and PEC remains the shared worker substrate.

The first deployment is one dedicated Linux host, one active campaign at a time, and existing PEC limits within that campaign. Multiple CTOs may submit authorized jobs; the transport queues them. Do not promise a larger mutating swarm until measured cross-process and cross-campaign concurrency enforcement exists. A cloud job coordinator and a model worker are different roles even if both use the Claude Code executable.

## Observed baseline

At inspected Cursor-Governance main `0ece061e19e9f28f92a19d687e11adb527c5f62f`:

- `ops/make/campaign.mk` exposes the registered campaign front door; `scripts/run_campaign.py` compiles or consumes intent, binds authority, isolates worktrees, runs tasks, and ends at publication. No alternative bootstrap or draft mode is a live execution route.
- `scripts/campaign_authority.py` requires explicit operator invocation evidence and a matching ACTIVE coding-agent projection. CTO mode does not itself establish Program Execution authority.
- `peer_execution.front_door.execute` resolves bindings, probes, dispatches and normalizes a provider claim, not a Controller verdict.
- `claude-code-direct` executes the CLI noninteractively, uses worktree-scoped execution, renders tool permissions, and obtains structured results. `backend_mode` and `model_hint` are observation hints, not evidence of model identity or a hard spend cap.
- The shared subprocess runner currently inherits the parent environment, then overlays invocation values. Remote execution must prevent credential inheritance; environment filtering and independent isolation evidence are necessary at the trusted execution boundary.
- `campaign_publish.py` publishes `campaign/<campaign_id>` with L4 and SSOT `make pr`, persists `runtime/PUBLICATION.json`, and can refresh an open PR. It clears `PR_STACK`, selects `base_ref`, and sets `PR_REMEDIATE=0`. Do not assume arbitrary existing lane PR adoption or exact-head external remediation is already implemented.
- Current `MODE.yaml` is operating protocol v6; its fixed reusable pool and host-specific launch transport do not yet express this cloud-to-host disposable worker route. Open #1334 proposes one PR per lane. Audit semantics candidate `.github` #299 and consumer G28/G26 are separately held; do not represent candidates as admitted authority.
- `EXECUTION_CONCURRENCY_POLICY.yaml` limits active dispatches to 4, mutating dispatches to 2, and mutating dispatches per target lineage to 1. Existing enforcement must be measured over actual processes; do not multiply these limits by number of CTOs or runners.
- `cto_campaign.py` owns local advisory campaign records; `cto_claims.py` owns advisory registry-comment coordination. Their absence or read failure is not clean state. Their records grant no authority.
- Cursor-Governance was public at the inspected baseline and remains public at v0.2 metadata verification. D07 locks the post-sprint conversion to private before any hosted deployment. Normal CI must never reach the privileged runner, even after conversion. Existing l9-deploy is a private deployment control plane, not a coding executor. L9-Ops-MCP is a context control plane, not a remote execution scheduler.

## Topology

```text
Operator-approved intent / scoped grant
                  |
Claude Code Web master and repository CTOs
  | design and issue immutable lane brief     ^ GitHub status / receipt pointers
  v                                           |
Cursor-Governance (private after D07)
  dedicated protected dispatch workflow; not a second controller
  | authenticated immutable reference        |
  v                                           |
Dedicated Hetzner execution boundary ---------+
  pinned Cursor-Governance checkout (trusted, immutable per job)
  Program Controller -> PEC -> claude-code-direct
                         |          |
                         |          +-- isolated CLI -> DeepSeek API
                         |              no write credentials / no merge authority
                         +-- independent local verification
  trusted publisher -> existing L4 + SSOT make pr -> target lane PR
                                                     |     |
                                           cloud auditor   CI
                                             | findings    |
                                             +---- CTO ----+
                                                  | exact-head repair
                                                  +--> same execution path
  authorized CTO integration -> existing sanctioned merge path
  Controller closeout -> durable receipt / archive or retain work
```

The same private Cursor-Governance repository owns the minimal dispatch workflow, immutable private contract references and transport metadata. Do not create a separate dispatch repository. It must not contain duplicated program truth, copied policy or arbitrary user-provided shell. No new HTTP service is needed if the GitHub dispatch route proves sufficient. No new canonical actor for a model, no new Node, no duplicate State. If a direct Node interaction is later added, use its Gate boundary; GitHub control-plane actions are not Node-to-Node traffic.

## Ownership and trust boundary

| Concern | Owner | Forbidden duplicate |
|---|---|---|
| Operator authorization, global semantics | Operator and admitted .github authority | Grant by model text, workflow result, host presence or self-admission |
| Lane intent, decision and orchestration | Cursor-Governance CTO mode | Provider schedules work or changes lane scope |
| Immutable blueprint, lock, tasks, attempts, verify, convergence | Program Controller | Dispatch transport stores competing task status or treats exit 0 as completion |
| Worker context, provider binding, permissions, execution budget, receipt normalization | PEC | Per-model scheduler, new provider merely because model changes |
| Host provisioning, secrets, firewall, recovery | Operator; l9-deploy if its actual contract applies | Reuse privileged production deployment identity for workers |
| Private dispatch workflow and run correlation | Existing Cursor-Governance repository, isolated protected workflow/ref | Separate dispatch repository, new execution domain product, or general command tunnel |
| Repo state, PR, CI and merge evidence | GitHub, observed at exact refs | Local mirror overwrites repository truth |
| Actual publication | Existing governance-owned publisher | Raw agent GitHub pushes, second publisher, direct API merge |
| Independent verdict | Independent auditor, exact subject/head | Builder self-acceptance or green CI substituted for verdict |
| Knowledge/context | Memory, if available | Operational state becomes an LLM summary |
| Revisioned shared persistence (future) | State Node when realized/admitted | Invent a temporary distributed State product now |

## Mandatory privacy cutover and deployment frontier

1. Complete the current deployment sprint; this pack neither closes that sprint nor authorizes a settings change.
2. Operator converts the existing Cursor-Governance repository to private; confirm repository ID `1071079160`, full name, and `visibility=private` independently through authenticated GitHub metadata. Public, internal, missing or unreadable visibility is a hard block. Preserve evidence with observation time and actor. Previously public history may remain copied elsewhere; review past exposure and rotate any credentials known or suspected exposed before installing new credentials.
3. Re-resolve current main, admitted authority, protected branch rules, required CI contexts, GitHub App/Claude Code Web access, cross-repository checkout/access and private-repository runner-policy support. Verify required normal CI remains functional and cannot target the dedicated execution runner. Do not weaken CI, rulesets or protected refs to make the transition work.
4. Only after steps 1-3 and actual provisioning authorization may the dedicated Hetzner host receive the governance runtime and scoped credentials. No privileged runner registration before this gate. The first Linux proof and all subsequent remote execution occur on Hetzner only.
5. Enable the same-repository dispatch workflow only after exact protected workflow/ref restrictions, credential isolation, invocation authority and real-host negative tests pass. Verify privacy and repository identity at activation and each new dispatch admission; unknown or changed visibility blocks new work. If visibility drifts during work, stop new admission/paid calls, revoke or fence affected publication and reconcile running work and receipts safely. Do not silently switch to a different host or ingress repository.

This frontier is a deployment prerequisite, not a second orchestration state machine. The approved host/privacy decisions are closed; other design choices and permissions remain candidates.

## Transport alternatives (same Hetzner host only)

A. **Same-repository private workflow dispatch (selected candidate):** GitHub native auth, dispatch IDs, run status, artifact retrieval and no publicly reachable command listener. Requires D07, verified Actions write permission for the CTO dispatch principal on private Cursor-Governance, separate read privileges for evidence, trusted workflow/ref enforcement in runner policy, exact operator authorization, and host isolation. GitHub Actions permissions are repository-scoped, so server-side admission cannot rely on the token alone. Do not infer cloud CTO has these capabilities; run an authorized capability probe first.

B. Restricted SSH to a Hetzner account: potentially less infrastructure but requires cloud-network reachability, pinned host identity, non-exportable/scoped credentials, fixed-command enforcement, durable correlation and cancellation handling. No general shell, no broad SSH key in CTO sessions. Consider only if a suitable existing approved path is proven.

C. New authenticated MCP/HTTP executor endpoint: potentially convenient native tool interface, but creates a new externally reachable auth, authorization, replay, lifecycle, observability and deployment surface. Defer unless A/B demonstrably insufficient. Do not place remote execution inside L9-Ops-MCP merely because it uses MCP.

D. Native Claude self-hosted cloud environments: vendor docs now mention organization-hosted cloud environments. Eligibility, routing/control API, third-party backend and required runtime isolation are unverified. It may simplify host placement but is not proof of DeepSeek PEC dispatch. Reuse if a live bounded test demonstrates the same trust and receipt contract.

E. Workstation or alternative hosting: excluded by D04. No local relay, intermediate workstation deployment, or automatic non-Hetzner failover. If A cannot be secured, route B/C/D for explicit approval only insofar as the same Hetzner host and repository boundary are preserved.

## Critical architecture decisions still pending

Host placement and privacy cutover are locked by D04/D07. The exact host SKU, provisioning authorization, trusted same-repository transport realization, actual grants, provider data eligibility, budget, and any changes to canonical protocol still require explicit decisions and proof. In particular, a human-written campaign invocation currently required by Program Execution cannot be manufactured by a CTO, copied from unrelated conversations, or replaced with a boolean flag. A proposed delegation binding must be verified by its authoritative owner and consumed at the existing admission seam. Do not write a second authorization engine. A single exact human approval per pilot job is sufficient if consumed through the existing gate; unattended standing delegation is not yet established.

Do not freeze this architecture while the actual GAR projection verification and owner-specific authority binding are unresolved. This document describes a bounded candidate and tests, not a new admitted contract. No canonical .github mutation is in scope by default.
