# MASTER-CONT-2026-12-14: campaign state (cross-account relaunch)

Recoverable state for the Master CTO campaign and its three sub-campaigns. This
file plus [`campaign.json`](campaign.json) and [`decisions.json`](decisions.json)
(exports of `ops/autonomy/cto_campaign.py` state) are what a successor Master
adopts. The decision ledger is also mirrored to the "L9 CTO lane registry" issue
in every campaign repository (`cto_campaign.py decide push`). Source handoff:
[`CTO-COPILOT-HYDRATION-2026-12-15.md`](CTO-COPILOT-HYDRATION-2026-12-15.md).

This is evidence and continuity, not authority. Governing law is
`CANONICAL_LAW.md`, `AGENTS.md` and `governance/cto-mode/MODE.yaml`.

## Snapshot: 2026-12-15T18:20Z (13:20 EST)

### Hierarchy (nine sessions)

| Role | Session | Exclusive write surface | Commission |
|---|---|---|---|
| Master CTO | `session_013kCcgM3ztiQcyRSB7YF8YD` | merges and branch updates only | MC-A219 |
| CI CTO | `session_013kCcgKzHcrWRi98hifBgf6` | coordinates; pool: Core agent (`l9-ci-core`), SDK agent (`l9-ci-sdk` + scans) | MC-A225 |
| Constellation Advance CTO | `session_013kCcgLoNKXHUVdc4N5vDzE` | coordinates; pool: one agent (`l9-state`, `l9-repo-template`, `Constellation.Gate`) | MC-A226 |
| Memory CTO | `session_013kCcgNL9XYYGMqHLiZe3DR` | coordinates; pool: one agent (`l9-graphiti-memory`, `l9-constellation-topology`, `l9-meta-injector`, Cursor-Governance #2128 branch, never merges) | MC-A227 |
| Deploy agent | `session_013kCcgLNB1G6PFbkdiBAsY7` | `l9-deploy` (single writer) | MC-A228, MC-A229 |

Sub-CTO coding agents are launched by their own CTO; their session ids live in
each CTO's own campaign record.

### Decisions this relaunch (verbatim quotes in `decisions.json`)

- MC-A218: bootstrap and drift report.
- MC-A219: Founder "AUTHORIZE RELAUNCH"; merge authority for qualified in-scope PRs through the governed merge mechanism; Cursor-Governance and Foundation merges reserved.
- MC-A220: Founder "No auditor". Supersedes `one_auditor_per_cto` for these campaigns. Readiness = every check green at the live head, mergeable_state neither `behind` nor `blocked`, required reviews satisfied; the AUDIT PASS leg is recorded as operator-waived.
- MC-A221: Core #588 supported, bounded to `L9.CI.TESTS`, subject to exact qualification.
- MC-A222: SDK `tests/` scan-scope narrowing NOT approved. The CI CTO must show that the scope is wrong, which obligations stay covered, and whether a narrower rule fix suffices.
- MC-A223: `.github` merge-queue settings correction (M123) deferred.
- MC-A224: the Factory `canonical_ci` repair is in scope; D3 architecture stays parked.

### Reconciliation at 2026-12-15T18:05Z (no drift from the 17:36Z packet)

| Subject | Head | State |
|---|---|---|
| CG #2135 | `2cb65ef9` | clean, green; base `l9/binding/memory/3.4.10`; Founder merges first |
| CG #2134 | `06a2c703` | blocked: Analyze and lifecycle proof red until #2135 lands |
| CG #2128 | `be34af32` | clean, 30 green; A2 fix outstanding |
| Core #619 | `ea787901` | clean, 51 green; not canary-qualified |
| Core #588 | `361b6f57` | mergeable state unknown; requalify |
| template #124 | `4ded096f` | clean, 6 green; not reviewed |
| Gate #132 | `358d56ac` | clean, 15 green; R8 end-to-end verification pending |
| Gate #133 | `ae010ccc` | clean, 13 green; blocked on the MC-A222 evidence |
| Deploy #131 | `218c8f6f` | behind main, 9 green; fix `82690b7` lost, rebuild |
| Deploy #130 | `0af408b6` | behind, red: `Analyze (central Core)`, `repository` |
| Deploy #134 | `54a9ac42` | clean, green; hold until GRANTS SAVED |
| .github #416, Conformance #25/#26, State #55/#31, l9-wip #25/#26/#27/#37/#40, pr-repair #115 | (unchanged) | HELD |

Mains: CG `6067eef5`, Core `9a0359eb`, Deploy `104b16bf`, Memory `e1cfb838`,
State `54d9eead`, Conformance `58215d23`, template `860c1d36`, Topology
`dc0b35f4`, Meta `8d8ebf94`, SCE `052e650b`, SDK `8e25ffc3`, Gate `1f96144d`.
The qualified Core revision is `56575065666b833890b1a0930e910fd9cc36ab20` (5/5 pins).
Hosted Memory reports 3.4.10 and is healthy.

Confirmed absent from GitHub, so they must be rebuilt: deploy `82690b7`, D3 `canonical_ci` `3cbaac6`,
`.github` `20429a87` (deferred, MC-A223). Held and not rebuilt: HCL `573a27c`, `4641b36`.

### Progress since the snapshot (2026-12-15T18:40Z)

- Core #619 MERGED at head `ea787901`, squash `26eefb36` (Core main). The CI CTO was told (MC-A231).
- Deploy #131 MERGED at head `1ecc2b3a`, squash `0f7f3ff6`. A push to Deploy main triggers only `validate.yml`; every deploy workflow is dispatch-only, so no production action.
- MC-A232: a Core defect went to the CI CTO as lane L6-collect-ignore. `tools/pr_test_scope.py` `Discovery.exclusion()` ignores the root `conftest.py` `collect_ignore`, and `names_file()` matches bare basenames. As a result CG #2136 `Analyze (central Core)` is red on an evicted PE test (run 49613242805). Diagnosis: CG #2136 comment 7745402331.
- MC-A233: Deploy keeps #135 as the lane's spec record. #130 is requalified on new main. #134 stays HELD for production approval.
- The Memory CTO adopted `meta-topo-mem-act`, with one builder (`session_013kCcgMZWfT582NX2i3LN4n`). Its first lane is A2 on #2128 (ADR-111 `quantum-l9` test expectation, `MEM-MTMA-A2-2 = B`).

- 18:40Z check-in: Deploy #135 MERGED at `dc601ac0` (squash `5735362b`). Deploy #130 CLOSED as superseded by #131: its tree equals main, so merging would only add an empty commit. MC-A234: keep #134 current with main and keep it HELD. #122 (Dependabot hcloud bump) diagnosed: the base is stale, and a plan/apply is Founder-reserved. Core #588 is mergeable but has no qualified ready line from the CI CTO, so it is not merged.

- 18:50Z Founder-supplied PR audit (PARTIAL; CG #2120/#2125/#2128/#2129/#2131-#2135). MC-A235: the Memory findings go to the Memory CTO as one lane, in order F-MEM-2 #2135 convergence (unattended auth, provenance-carrier check, rollback markers) → F-MEM-3 #2134 requalify; F-MEM-1 #2128 namespace/provenance routing runs in parallel. F-MEM-1 supersedes the test-only A2 ruling; the master confirmed its first half at the #2128 head (`ingest_memory_candidate.py:45-112`). Logged as session debt, no lane: #2133 cancellation antecedent (D3, parked), #2125 warm-evidence qualification, #2120 `sdk_policy` strength (held), #2131/#2132 Dependabot jobs NOT_RUN for lack of `GH_TOKEN`.

- 19:05Z: Gate #132 MERGED at `7bfa7a45` (squash `a0b9d322`; R8 exact principal binding, reviewed at source). Template #124 MERGED at `c6a65f25` (`90e4a9aa`). L7-STATE `session_013kCcgP4w1dXsqouU81sHmX` and L8-SCE `session_013kCcgKechF1v7x1WeSZDgn` are commissioned under the CA CTO.
  - Founder post-checkpoint steering went out as MC-A245 to MC-A248:
    - State: break the #31 release-enrollment circularity without lifting the hold; produce the F2 packet and the R1–R14 deployment and qualification packet; make Gate runtime deployment explicit on the critical path.
    - SCE: refocus on the capability-delta assessment.
    - W1: the corrected Core must be shown in the re-run receipt; #207 is treated as evidence; M130 is reconciled against the approved seams.
    - W2: Topology #156 into #155's branch, then requalify #155. A dedicated Meta+Topology builder is proposed but not commissioned.
    - Deploy agent: read-only collection of the State operator-side facts.
  - l9-wip node-l9-state payload refresh is not granted; it goes to the Founder. The delegation-chain follow-up (option b) is approved.
  - Publication of this folder is paused at the Founder's instruction; commits stay local.

### Checkpoint 2026-12-15T19:00Z (Founder Message 6: reconciliation and steering)

Census:

| Session | Role | Status | Next |
|---|---|---|---|
| `…KzHcrWRi98hifBgf6` | CI CTO | PRODUCTIVE | L6 Core #621, #620 requalify, witness W1 (MC-A242) |
| `…PwfyYJkr7WoRL2RCB` | A-core | PRODUCTIVE | #621 CI; #620 live head `e1e6b227` not ready; SDK PR B |
| `…MKK9WPHHvwc2MdRPQ` | B-sdk | TECHNICALLY BLOCKED (#206 stale MANIFEST.md), soon IDLE BUT AVAILABLE | republish #206, then W1 |
| `…LoNKXHUVdc4N5vDzE` | CA CTO | PRODUCTIVE | commission L7-STATE and L8-SCE (MC-A241) |
| `…LKuKxbgC4dMV2xAS9` | ca-builder-1 | PRODUCTIVE | template #124, #125 (#126 folded in), Gate #132 (R8); #133 HELD |
| `…NL9XYYGMqHLiZe3DR` | Memory CTO | PRODUCTIVE | F-MEM-2/3/1 (MC-A235), Topology toolchain fix (MC-A240) |
| `…MZWfT582NX2i3LN4n` | Memory builder | PRODUCTIVE | MEM-ACT before ADR111-HARNESS (unpublished) |
| `…LNB1G6PFbkdiBAsY7` | Deploy | IDLE BUT AVAILABLE | #134 green at `6e6ae8a`, HELD for production approval; no MC-A237 reply |

P1 Compiler→State:
- SCE v0.22.1 (`2b50c319`) is pinned by State. In State CI, `birth-closure` and the generated suite (78 cases) run green on a scratch MongoDB 9.0 replica set (run 49586523160). Contract-level capability is demonstrated.
- Next milestone: the D4-2 two-principal witness over Gate, on a deployed l9-state image, bound into `runtime-evidence@1`.
- Critical path:
  1. Gate R8 #132 (ca-builder-1).
  2. R2 `node-image/` (Founder F2).
  3. R4 release identity (#31 HELD).
  4. R3/R14 image build in CI (operator Core dispatch).
  5. R1/R5–R7/R10/R11 C1 host, MongoDB, secrets and principals (operator).
  6. The witness, then R13.
- The R12 grade chain (`.github` #416 → Conformance #26 → State #55) gates the grade only, not deploy.
- No active agent on State or SCE. MC-A241 commissions L7-STATE and L8-SCE.
- Stale pins:
  - both repos pin `.github@88f6f96c` (365 behind);
  - CG `ops/config/state-binding.json` pins `6e95a0a` vs State main `54d9eea` (CG change, Founder-reserved merge).

P2 Meta+Topology+CI:
- Meta v4.7.0 RMP → Topology works.
- Ranked Topology fixes: toolchain lock → `meta_ref` v4.7.0 → ADR-108 predicates → Meta conformance re-bind (MC-A240).
- Live today, nightly path only:
  - Core receipt → SDK `project-tests` → Assurance/Harness shadow;
  - Core nightly → Resolver → Intelligence ingress.
- The PR path has no receipt consumer.
- First witness: the CG #2136 receipt of run 49619495557 names Core as owner (`completeness.missing`, `selection: authoritative`). The Resolver does not read it (MC-A242, W1).
- Ranked next:
  1. Resolver receipt attribution.
  2. Shadow evaluation on PR receipts.
  3. One defense-pack release (none exists).
  4. Corrective-outcome event.
  5. Topology `change-impact` for the canary.
  6. Observability and Topology execution ingest (no consumer).

- 19:25Z Founder scope addition "CEG Numerical Intelligence Activation": Lane N coding agent `session_013kCcgLqZY6PSEFwDpN1nqG` reports directly to the master. It has exclusive write on Cognitive.Engine.Graphs and starts read-only at N0; there is no CEG CTO. At commissioning, CEG main was `8eaa4847` and its only open PRs were Dependabot #738/#767/#768. Spec: `lanes/LANE-N-CEG.md`. The research handoff and the MC-A56 archive are under `research/`. N1/N2 run only after N0 names a consumer; otherwise the lane stands down with its evidence.
- 19:20Z: Core #621 MERGED at `79063a6e` (squash `a96f998d`). Template #128 MERGED at `8dcc6bf6` (`ee9eea21`). The CG auditor (Founder: CG PRs are high blast radius) is blocked until the Founder types `/lcto`, because its commission check needs that record.

### Founder scope amendment: Activation and Operational Leverage (2026-12-15T19:15Z)

The Founder approved WP1–WP7 inside the existing campaigns. Each WP stays open until its outcome is demonstrated (consumed), or until it is explicitly blocked.

| WP | Campaign | Accountable | Agent | Immediate action | Dependency | Acceptance witness |
|---|---|---|---|---|---|---|
| WP1 scanner compatibility | CI-CONVERGENCE | CI CTO | A-core (+B-sdk #207 evidence) | Verify the stale rule-id diagnosis in Core `constellation-node-rules.json` | #621, #620 ahead in A-core's queue | Hosted Gate release scan passes on the corrected qualified Core |
| WP2 binding convergence | CI-CONVERGENCE | CI CTO | A-core; ca-builder-1 (binding-schedule.yml, release-schedule.yml, Gate); L7-STATE; Memory builder; Deploy (cognitive-runtime, census) | Core #620 ready; promotion-trigger check | A Core promotion that produces the qualified revision | Automatic run → engine PR → adoption → idempotent replay |
| WP3 Intelligence→LSP | CI-CONVERGENCE | CI CTO | New builder (being commissioned) | Fix publish-defense-pack (run 48408146939 failed) | Reserved signing and publication go to the Founder | Real editor diagnostic with provenance |
| WP4 PR-path evidence | CI-CONVERGENCE | CI CTO | B-sdk after W1; Core leg A-core | Wire Core receipt → SDK → Harness → Assurance on the PR path | W1 evidence; M130 seam brief (master) | Shadow PR-path verdict, revision-bound |
| WP5 #2125 evidence reuse | MASTER-CONT | Master | WP5 builder `session_013kCcgKyoMXkHhFVTLt8d56` | Fix the 3 audit findings; cold vs warm comparison | Founder CG merge | Measured warm saving; no stale or unauthorized success |
| WP6 Meta+Topology | meta-topo-mem-act | Memory CTO | Meta+Topology builder `session_013kCcgM596vsj8QXWeAwjxS` | Requalify #155 at `48eeddc3` | Core canary leg (CI CTO) | Shadow graph selection vs the static canary on real changes |
| WP7 Memory release autonomy | meta-topo-mem-act | Memory CTO | Memory builder | #366 after MEM-ACT; operator packet | Operator App, environment and ruleset | Main-bound tag and publish without a recurring manual approval |

Ledger MC-A251–MC-A257. Capacity shortage: A-core (single Core writer) is serialized across #621, #620, WP1 and WP2. Relief: cognitive-runtime enrollment and the census moved to the idle Deploy agent.

### 2026-12-15 19:40Z progress (EST 2:40 PM)

- MERGED: l9-repo-template#126 (head `58f4311d` → `d32f0bde`); Constellation.Gate#134 L5b delegation-chain binding (`f2806bc1` → `6a2a4741`); l9-ci-core#620 binding engine (`ad5dc477` → `368a3337`); l9-constellation-topology#155 TOPO-FMT with #156 folded in (`48eeddc3` → `dbfd1c3d`, true merge so #157/#158 keep ancestry). Each verified at its live head (CI, mergeable_state clean, 0 unresolved threads) before `stack_safe_merge.py --run`.
- Founder cancelled-by-instruction: Memory Publish run 47211002354 (v3.4.3) → `cancelled` (Founder: "Cancel it").
- CTO mode ACTIVE in this session (Founder typed `/lcto`, event `04e0bcfa-4a64-8abb-a23a-30ce3bf5d77b`). CG auditor commissioned: `session_013kCcgLRwDcCZkhumfhKaaH` (MC-A261), scope CG #2125, #2135→#2134→#2128, #2136 and every new campaign CG PR. Founder directive overrides MC-A220 for CG PRs only.
- Lane N (CEG) STOOD DOWN (MC-A260): the Founder corrected the scope — the Mathematical Intelligence campaign is a two-lane job (Compiler I0 + Founder-controlled Foundation candidate). `lanes/LANE-N-CEG.md` is retained as the record of the withdrawn commission; no CEG write occurred.
- MI-ACTIVATION adopted (Founder 2026-12-15). WP0 census: Foundation main `56e0bb25` unchanged since research (admitted v3.60.0, merge `a30491ef`; no LawIR schema; no LocalSATBinding registered; reasoning_plane_rule unchanged); State `54d9eead` and Conformance `58215d23` unchanged, fixture blob `ac3dd323` unchanged, no held PR touches the law/fixture/port files; Conformance accepts fixture-ir v1 only (v2 behind HELD #25). Compiler census pending. Packet and research: `research/`.
- Ledger MC-A260..MC-A266.

### Founder-reserved queue

1. ADR-111 grants: connect the L9-Memory connector on this account, derive its OAuth subject, make the two Infisical edits, then say "GRANTS SAVED". Then approve production for the single redeploy (Deploy #134).
2. Cursor-Governance merges, in order: #2135 (into its base) → #2134 (after its Analyze check is green at the new head) → #2128 (after A2 and the grants).
3. When the CI CTO's evidence arrives: the SDK `tests/` scope ruling (MC-A222), but only if the ruling changes the security policy class.
4. Deploy #122 (OpenTofu hcloud 1.70.2 → 1.71.0): refresh its base and decide on a reviewed plan before it lands.
5. Dependabot secret `GH_TOKEN` for CG #2131/#2132: minimal read-only access to the private repositories those jobs clone (l9-state, and the memory source).
6. Whether to unpark #2133 (D3 cancellation fix) and to staff #2125.
7. Single-repo GitHub App install for Memory release tags, when the Memory lane's PR is ready.
8. DONE 19:38Z: stale Memory Publish run 47211002354 cancelled on the Founder's instruction.
9. P1 deploy prerequisites for the State witness: F2 `node-image/` approval, release identity for State #31, and the C1 host, MongoDB, secrets and two principals.

### Known gaps

- This account has no L9-Memory connector, so H01–H15 and M01–M17 cannot be read back, and agent-lane writes and `MEMORY_SNAPSHOT` writes fail. Continuity rests on this folder and the registry issues.
- Auditor: CG PRs only (`session_013kCcgLRwDcCZkhumfhKaaH`); other repositories keep MC-A220 (no auditor).

### Resumption

A successor Master reads this file, runs `cto_campaign.py decide restore`
against the registry issue if `decisions.json` is stale, re-reads every PR above
over REST, and adopts the pool by `cto_campaign.py adopt`. Do not relaunch
sessions that are still live.
