# Campaign scu-2026-12 — master campaign brief and decision ledger

Owner: master CTO `session_01FYrDGY19Xaq4HRy7MFRg3g` (`/lcto`), Quantum-L9 organization.
As of 2026-12-06 EST. Coordinates: Cursor-Governance `main@59302a88`, Quantum-L9/.github `main@aa103864`.

This file and `handoff/` are the campaign's **independent handoff record**. A successor master or lane CTO must be able to resume every lane from these files alone, with no access to the sessions that wrote them.

Related records:
- lane specifications: [`docs/campaigns/scu-2026-12/*-spec.md`](../../scu-2026-12/), plus `P4-census.md`, `P5-witness.md` and `V2-utilization-outcome.md`;
- Memory lane sources: [`lanes/`](lanes/) (`M-BRIEF.md`, `M-PEC1.md`, `M-*/CAMPAIGN_SOURCE.yaml`) and `G1-auditor-binding.md`;
- the CG-ARC-01 rev 3.2 plan pack: [`docs/campaigns/scu-2026-12/CG-ARC-01/`](../../scu-2026-12/CG-ARC-01/);
- end-session briefs of the released CTOs: `docs/roadmap/end-session-briefs/`.

Every brief cites its sources: a message timestamp, a PR and head, or a file path. Anything not established from evidence is marked `UNKNOWN`.

## 0. Campaign origin and operator intent

The campaign began on 2026-12-05 at 15:49 EST. The operator activated `/lcto` and pointed it at Quantum-L9/.github PR #308, which carries:
- the roadmap `docs/roadmap/12-05-26/01-activating-the-semantic-foundation.md`;
- the campaign doc `docs/campaigns/01-foundation-compiler-cto-campaign.md`;
- the views-and-patterns utilization docs and the master-CTO execution contract.

The operator's framing, verbatim:

> I would deliberately make this a Semantic Capital Utilization campaign, rather than a Semantic Foundation expansion campaign.
>
> Campaign objective: Make L9 increasingly capable of selecting, composing, communicating and utilizing already-established architectural meaning, while directing discretionary effort toward the greatest evidenced organizational return.

Three lanes follow from that objective, with projection resilience commissioned first wherever its evidence permits: Patterns, Projections, and Strategic Value. No new Node, authority or runtime topology is implied.

The direction on 2026-12-06 at 12:25 EST, verbatim:

> Continue the existing Foundation–Compiler–CTO campaign, aligned with Quantum-L9/.github PR #308 and the broader L9 roadmap in Cursor-Governance #1518. The objective is to maximize mechanical realization and utilization of existing admitted meaning, not expand the Foundation for its own sake.

That day the operator also set out four lifecycle principles:
- the danger is rigor at the wrong lifecycle boundary;
- candidate publication is not admission;
- merge does not imply admission, realization or operational authority;
- "An organization-specific policy can be owned by the Foundation without becoming a universal L9 semantic primitive."

Each lane handoff quotes the operator lines that govern it.

## 1. Lane index

| Lane | Brief | Repository | Lane CTO | Mode |
|---|---|---|---|---|
| CG-ARC-01 (architecture reconciliation, rev 3.2) | [lanes/cg-arc-01.md](handoff/cg-arc-01.md) + pack [`docs/campaigns/scu-2026-12/CG-ARC-01/`](../../scu-2026-12/CG-ARC-01/) | Cursor-Governance, .github, l9-graphiti-memory | master (direct) | `/lcto` |
| Foundation | [lanes/foundation.md](handoff/foundation.md) | Quantum-L9/.github | `session_01FYrDGWbkprVzGm95NW8jvC` | `/lcto`, operator-launched sessions only |
| Cursor-Governance (operating plane) | [lanes/cursor-governance.md](handoff/cursor-governance.md) | Quantum-L9/Cursor-Governance | `session_01FYrDGW2Q8cMDHfRpVvLxCH` | `/lcto` |
| Compiler | [lanes/compiler.md](handoff/compiler.md) | Quantum-L9/l9-semantic-compiler-engine (+ named consumers) | `session_01FYrDGWqhjEWLQJ6VRnx46H` | `/lcto` |
| Memory | [lanes/memory.md](handoff/memory.md) | Quantum-L9/l9-graphiti-memory | `session_01FYrDGZHGum2Z11gbqJjW8n` | `/lcto-pec` |

### Released CTOs (not directed by the master)

These five CTOs published their end-session briefs and were released by operator directive on 2026-12-06:
- EIE: `session_01FYrDGXxmuAZbwsn2XV6M1m`;
- PEC hardening: `session_01FYrDGZjJbJujMWivKHEk5R`;
- sce: `session_01FYrDGYZTUf6LSngA5vvPMv`;
- l9-conformance: `session_01FYrDGZtEMK2zjLKwa2m6y3`;
- CEG: `session_01FYrDGZ1WdUuF6P9Arng2BZ`.

Their briefs live under `docs/roadmap/end-session-briefs/` (#1518 → #1558).

## 2. Swarm operating rules (operator, standing)

1. **Reporting.** Each message names its repository at the top. The operator is told only about blockers and decisions that need them, each with a recommendation. Progress reporting belongs to an independent daily reporter.
2. **Decide downstream.** A lane CTO escalates to the master only when:
   1. the question exceeds its authority;
   2. it lacks context that only the master holds; or
   3. the operator must decide.

   It names which of the three applies. A CTO answers its own agents in the same check-in and never escalates to confirm settled architecture. It reports only merges, ready-for-merge PRs and escalations.
3. **Launch authority.** The operator launches every session that needs Quantum-L9/.github access, and the master emits the launch prompt. The master launches every other session. The operator owns no sessions.
4. **Merge bar.** A PR merges only with:
   - an `audit_verdict.py` comment `AUDIT PASS <owner>/<repo>#<n>@<sha>` at the exact head;
   - green required CI;
   - a merge through `ops/autonomy/stack_safe_merge.py --run`.

   The operator authorizes each Quantum-L9/.github merge (D4).
5. **Architecture.**
   - Quantum-L9/.github is the governance repository: organizational meaning, policy, semantics and distribution law.
   - Quantum-L9/Cursor-Governance is the operating plane: execution, hooks, gates and realization.
   - Meaning is transplanted without duplication. The two CTOs coordinate directly.
6. **Hard limits.**
   - No production or C1 changes, and no 10X deploy script.
   - Docker files only with an explicit `APPROVED`.
   - No force-push, admin-merge or hard reset.
   - Never weaken a test, and never route around a gate.
   - All automatic Memory hooks stay disabled. The c1 PostgreSQL `l9-graphiti-memory` is the exclusive memory store.
   - No sensitive data in tracked files.
7. **Reserved for the single consolidated owner packet** (operator direction 2026-12-06):
   - final global semantic admission;
   - final org-policy admission;
   - trust-root provisioning;
   - material authorization-policy changes (including D-02 R5 activation);
   - live org control changes (including D19/D20 workflow activation);
   - production Memory hook activation.

   No new merge or deployment authority exists.

## 3. Operator decision ledger (global)

The machine form is `.l9/cto-mode/decisions.json`, kept by `ops/autonomy/cto_campaign.py decide` and mirrored to each repository's registry record by `decide push`.

D9–D14 were entered into the ledger on 2026-12-06 at about 17:47 EST. Each one's note carries the operator's original words and when they were given. Model identifiers are redacted.

| ID | Asked | Answered | Question | Options | Answer | Operator note |
|---|---|---|---|---|---|---|
| D1 | 2026-12-05 15:51 EST | 2026-12-05 16:16 EST | Swarm topology for the Semantic Capital Utilization campaign | **A**: Master CTO (this session) + 3 repo-scoped reporting CTOs — Compiler (closure, pattern derivation), Governance-consumer (CTO/GAR/Planner adoption, SV boundaries), Foundation (.github candidates + independent evaluation); each pool <=10<br>**B**: Single CTO (this session), one pool of 5 (4 builders + 1 auditor), lanes phased P->A->V | A | Operator 2026-12-05: primary repositories Quantum-L9/.github, Quantum-L9/Cursor-Governance, Quantum-L9/l9-semantic-compiler-engine. Under D6 the Foundation (.github) lane is the operator-started builder+auditor pair coordinated by the master directly; reporting CTOs are launched for l9-semantic-compiler-engine and Cursor-Governance only. |
| D2 | 2026-12-05 15:51 EST | 2026-12-05 16:16 EST | Model for launched CTOs and coding agents | **A**: [model redacted] for all<br>**B**: [tier-1 model] for CTOs/auditor, [model redacted] for builders | A |  |
| D3 | 2026-12-05 15:51 EST | 2026-12-05 16:16 EST | Foundation (.github) mutation surface | **A**: Candidates only (docs/candidates/*); you admit semantics/ successors in one batched owner admission per phase gate, each presented as one evidence-bound subject closure<br>**B**: Agents open semantics/ successor PRs directly; you admit by merging | A |  |
| D4 | 2026-12-05 15:51 EST | 2026-12-05 16:16 EST | Merge authority for campaign PRs (switch currently disabled) | **A**: CTO merges compiler + Cursor-Governance lane PRs on required CI green + audit PASS at same head; every .github PR is yours<br>**B**: Every merge is yours; CTO reports ready-to-merge only | A |  |
| D5 | 2026-12-05 15:51 EST | 2026-12-05 16:16 EST | A5 comparative witnesses (State topology + Cog dependency topology) | **A**: Quantum-L9/l9-state and Quantum-L9/l9-cognitive-runtime as READ-ONLY witness subjects; no writes there this campaign<br>**B**: Witnesses also allowed to land realization PRs in those repos<br>**C**: Different subjects (name them) | A |  |
| D6 | 2026-12-05 15:53 EST | 2026-12-05 15:53 EST | Who runs Quantum-L9/.github work in this campaign | **A**: Only a session the operator starts; the CTO emits its launch prompt and adopts it after launch; the CTO never launches a .github session<br>**B**: CTO launches it | A | Operator, 2026-12-05: All work in Quantum-L9/.github must be done by a session I start; don't try to launch a coding session for it yourself. Emit the launch prompt and adopt it after I launch. |
| D7 | 2026-12-05 16:08 EST | 2026-12-05 16:08 EST | Who audits Quantum-L9/.github campaign PRs | **A**: A second operator-started session (auditor); CTO emits its prompt and relays CTO AUDIT <pr> <head><br>**B**: CTO-launched auditor routes findings through the Foundation session | A | Operator, 2026-12-05: I can launch the auditor. |
| D8 | 2026-12-05 16:57 EST | 2026-12-05 16:57 EST | Fourth parallel lane M (Memory activation and recursive intelligence utilization, Quantum-L9/l9-graphiti-memory): how is it run? | **A**: One /lcto-pec sub-CTO whose DeepSeek PEC container coding agents make progress on l9-graphiti-memory (HX3 memory-lane worker exclusion lifted for this lane by the operator); the sub-CTO repairs PEC itself as failures appear without changing lcto-pec mode; no overlap with other lanes | A | Operator, 2026-12-05: I have 4th parallel lane for you to run concurrently. It shouldn't overlap with the others. I want this one ran in cto-pec mode so launch one cto that is to utilize multiple docker containers. CTO-pec must repair pec itself as failures are identified improving pec without changing cto-pec while its coding agents make progress on https://github.com/Quantum-L9/l9-graphiti-memory |
| D9 | 2026-12-06 17:47 EST | 2026-12-06 17:47 EST | .github #314/#315 merge | **A**: merge as candidate artifacts only | A | Operator 2026-12-06 DECISIONS 1: #314@cfae3df7 and #315@ad53cb10 approved as candidates only, subject to exact-head audit PASS, CI, stack safety. Merged (#315 86f4581a). |
| D10 | 2026-12-06 17:47 EST | 2026-12-06 17:47 EST | v3.48.0 admission | **A**: confirm v3.48.0 tree 13fc1cf1 digest sha256 5cc91e42 via ADR-045 through the existing Foundation mechanism | A | Operator 2026-12-06 DECISIONS 2: ChatGPT actor, chatgpt-web surface, 2 identity-assurance schema changes only; grants no credentials/Memory/domain/execution/deployment authority. Do not return on this subject. |
| D11 | 2026-12-06 17:47 EST | 2026-12-06 17:47 EST | D-02 L9-ORG-007 exemption vs enforcement | **A**: neither - minimum realization repair of existing machinery, no exemption for a critical invariant | A | Operator 2026-12-06 DECISIONS 3: human authority authoritative; protected changes need bound human authorization; routine execution autonomous; audit+CI mandatory; no self-authorization; activation reserved for owner packet. |
| D12 | 2026-12-06 17:47 EST | 2026-12-06 17:48 EST | campaign continuation | **A**: continue autonomously - single catalog writer, Memory hooks off | A | Operator 2026-12-06 DECISIONS 4 + direction D1-D8/A-E (pack G0/operator-direction-2026-12-06.yaml sha256 07d810ab). Reserved for owner packet: semantic/org-policy admission, trust roots, authz-policy changes, live org controls, Memory hook activation. |
| D13 | 2026-12-06 17:48 EST | 2026-12-06 17:48 EST | CG-ARC-01-BIRTH workstream | **A**: launch BIRTH coding agent under .github CTO - .github is governance, CG is operating plane | A | Operator 2026-12-06: REPO_BIRTH_PROFILES normalization; operator launched session_01FYrDGVy7S4MbZyiTPUSNeu; brief .l9/cto-mode/launch/F-BIRTH-launch-prompt.md. |
| D14 | 2026-12-06 17:48 EST | 2026-12-06 17:48 EST | .github open-PR audit SF-PR-AUDIT-2026-12-06 | **A**: relay operator audit as a bounded CTO DIRECTIVE | A | Operator 2026-12-06: #318 hold+recut (subject stays v3.48); #316/#317 remediate; #314/#315 promotion blocked; D19/D20 activation dormant; #288 revise spec; #287/#282/#308 conditional. Relayed to session_01FYrDGWbkprVzGm95NW8jvC. |
| D15 | 2026-12-06 17:48 EST | — | Docker - add gh and gitleaks to the PEC worker image (Cursor-Governance) | **A**: approve<br>**B**: decline | **PENDING** |  |

### Pending for the operator

- **D15 — PEC worker image: add `gh` and `gitleaks` (Cursor-Governance, a protected Docker file).** Recommendation: **A (approve)**. The PEC workers in the Memory and PEC lanes cannot run CI triage or secret scanning inside their containers, so that work routes through Claude lanes instead. Reply exactly `APPROVED: PEC image gh+gitleaks`.

## 4. Lane-level decision ledgers

Each lane brief holds its own granular ledger, IDs prefixed `ARC-`, `FND-`, `CG-`, `COMP-` and `MEM-`. A ledger records three kinds of entry:
- each ruling the master or the lane CTO made under delegated authority;
- each merge;
- each directive.

A lane entry that rests on an operator decision cites its `Dn`.

## 5. Master runbook (how a successor resumes the campaign)

1. **Re-establish reality first.** Nothing here is assumed still current.
   - Fetch `main` of every lane repository.
   - For each open PR, read its head SHA and its `AUDIT PASS|FAIL <repo>#<n>@<sha>` comments over REST (`gh api --method GET repos/{o}/{r}/pulls/{n}`, `.../issues/{n}/comments`).
   - Compare what you find with each handoff's §4.
2. **Ledger.**
   - Read the ledger with `"$HOME/.cursor-governance/.venv/bin/python" ops/autonomy/cto_campaign.py --workspace <CG checkout> decide show`.
   - If the local ledger is missing, `decide restore` rebuilds it from the registry mirror.
   - Record each new operator answer with `decide ask` / `decide answer`, then `decide push`.
3. **Lane CTOs.** Message each lane CTO by session id (§1); `get_session` shows its state.
   - If the CTO is `failed` or archived, relaunch it from its handoff with `ops/autonomy/cto_mode.py launch-spec --cto-session <you> --lane-repo <o/r> --brief <handoff>` and pass `append_system_prompt` unchanged.
   - Quantum-L9/.github sessions are launched by the operator only. Emit the prompt; the existing launch prompts live in the master's `.l9/cto-mode/launch/`, and their content is summarized in `handoff/foundation.md`.
4. **Merges.** Merge on the exact-head audit comment plus required CI, with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo <o/r> --pr <n> --head-sha <sha> --run`. Every Quantum-L9/.github merge also needs the operator's approval of that PR at that head.
5. **Cadence.** Run one self check-in about every 30 minutes, scheduled into the master session (`cto_wakeup`). On each check-in act only on escalations, merges and operator blockers. Silence is correct when nothing needs the operator.
6. **Publication.** Publish only through `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr` as a separate call.
