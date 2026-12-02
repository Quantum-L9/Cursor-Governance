# End-session brief and full handoff: CG-GOV-FRICTION-2026-12-01-v1

Cursor-Governance CTO session `session_013kCcgMLqRNCpcxNhu45DGi`, reporting to master CTO
`session_013kCcgLQDJ5e32dDYgTPMLB`. Written 2026-12-02 ~00:00Z under the operator's wind-down (23:37Z: "No new
assignments. Wind down the swarm and have CTO's publish their end session briefs when contingents are done. Full
among handoffs to git until memory is up which it isn't."). Memory is down: nothing here was written to memory and
nothing must be read from it. This file plus [state/](state/) is the whole record. The in-flight table is the state at
writing; read each PR's live head over REST before acting.

Since 23:31Z this CTO also owns the memory campaign's Cursor-Governance work (operator decision "Yes adopt"; handoff
from `session_013kCcgKi6YrB14pfsWUjTLj`, recorded below).

> **HALT 2026-12-02 00:01Z (operator: "Hurry and get this wrapped up before I'm out of tokens").** Only EIE-CLASSIC
> #1337 and train 3 #1339 may still reach a ready line (audit PASS within 10 minutes). EVERY other open PR in §2 is a
> clean stop (b): pushed, its description states done / not done / next step. No catch-ups, no new audits. An agent
> silent for 5 minutes after the halt is "state unknown at halt" with its session id from §6.
>
> Companion files: [MQ-d §6.2.17 approved text](MQ-d_6.2.17_approved_unpublished.md),
> [PIN-LAW §6.2.18 approved text](PIN-LAW_6.2.18_approved_unpublished.md),
> [memory campaign handoff, verbatim](memory-campaign-handoff-verbatim.md), [state/](state/).
>
> **one_pr_per_lane (operator ~23:20Z, binding):** an auditor's failing tests are committed to the lane's single pull
> request, not a separate one: onto the implementing PR's branch when it exists, or as the lane's PR that the builder
> then builds on; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit
> to them fails the audit. Separate acceptance PRs still open (#1317, #1318, #1319, #1321, #1323, #1325, #1329) close
> once their implementing PR merges carrying the tests.

## 1. Goal and outcome

Goal: remove governance friction in Cursor-Governance (merge tool, publication, CI coverage, Semgrep, mode law) and
make the merge queue safe to use on Cursor-Governance `main` only (operator: "NOT break merging without que ...
other repo's stay as they are").

Outcome: the merge queue is **not** activated. G34 (the strict-rule refusal the queue builds on) merged; the queue
implementation lanes are in flight; the law (MQ-d) is approved and unpublished.

### Landed on `main` today (merge commit)

| PR | Lane | Merge | Note |
|---|---|---|---|
| #1271 | G31 Manus tools package shadow | `92d7ed71` | |
| #1296 | docs: MQ lane specs, readiness facts | `95c1617d` | |
| #1297, #1304, #1295 | G30 amendment 3, G34 spec + amendment 1 | `0faed401`, `5ef08c93`, `1286890a` | auditor specs |
| #1300 | G30 CI coverage (every collected test file runs on a PR or sits on a shrink-only baseline) | `51ac9cb2` | |
| #1312 | docs: merge-queue activation runbook, pin inventory, G35 spec | `a60a2abd` | runbook: [../facts/merge-queue-activation-runbook.md](../facts/merge-queue-activation-runbook.md) |
| #1302 | G34 merge tool honours base rules a bypassing credential could skip | `b37d5e29` | |
| #1307 | G33-R three error-severity Semgrep findings in product code | `2eea21b6` | #1274 closed superseded |
| #1286 | G24 router false explicit hints | `dcaa5f96` | |
| #1313 | G-SEMGREP formatted SQL removed from PEC tests | `5142243f` | site 4 routed upstream (below) |

Memory campaign PRs merged today on this repo (for orientation): #1278, #1281, #1292, #1293, #1301 (`34ba5ce3`,
VALIDATOR-A4, fixes the `$TMPDIR` deletion in `environment/agents/tools/test_validators.py`), #1298, #1315
(`5130d5d6`, CTO-VELOCITY, MODE.yaml v6), #1316, #1287 (`810224ee`, CANONICAL_LAW §8.15).

## 2. Open PRs at handoff

Order of merge, highest first (master's priorities): EIE-CLASSIC → train 1 → #1334 + #1331 → train 3 → train 2 →
#1305/#1306 → #1294 last. Main at writing: `5142243f`. "Pure merge" = a head that differs from the audited head only
by merges of `main`; the verdict carries if `git diff <audited> <head> -- <lane files>` is empty.

### P0 and merge-queue train (train 1)

| PR | Lane | Owner session | Audit | Next step |
|---|---|---|---|---|
| #1337 | EIE-CLASSIC: `_classic_protection` accepts HTTP 404 "Branch protection has been disabled on this repository." as no classic protection (EIE could not merge at all) | lane-d `session_013kCcgNaRG5SAhp6BnQCY38` | lane-h (test by lane-g, #1329) | audit → ready → merge; close #1329 naming it |
| #1320 | MQ-c merge_gate denies enqueue routes other than `stack_safe_merge.py --queue`; queue source = new `ops/config/merge-queue.json` (shipped empty) | lane-a `session_013kCcgPY9rhtXNsvihTRCvi` | lane-h | audit; close #1317 when carried |
| #1322 | MQ-e publish refuses a push to a queued PR; `pr_board` named state "cannot resolve required workflow" | lane-c `session_013kCcgLaywK944QupWKpoBF` | lane-h | audit; close #1318 when carried |
| #1332 | MQ-a queue tool fixes (fixtures approved, 33 non-queue fixtures) | lane-d | lane-g `session_013kCcgLvWBraFEGJDASPQg2` | audit; close #1321, #1323 when carried; EIE fixtures move after #1337 |
| #1335 | MQ-b train queue shape + refuse `diagnosis` integration receipts as merge evidence | lane-e `session_013kCcgNH6iGkkQ5iWEmkRRg` | lane-h | (a) or (b), builder's call |
| — | MQ-f (G34 under a queue + merge-queue.json drift check) | — | — | NOT STARTED; spec [../lanes/MQf_G34_UNDER_A_QUEUE.md](../lanes/MQf_G34_UNDER_A_QUEUE.md) + amendments; drift item: refuse live-queue/file-silent, warn the reverse |
| train | `agent/lane-a/mq-train`: plain `--no-ff` merges of each member's audited head in order MQ-c, MQ-e, MQ-a, MQ-f, MQ-b; mechanical audit; leaves with the PASS members | lane-a | per-member diff | not opened at writing |

### Train 3 (inherited, all audited PASS by lm-10)

| PR | Lane | Audited head | Owner |
|---|---|---|---|
| #1339 | train: `agent/lm-12/train-3` from `5142243f`, merges below | — (mechanical check by lm-10) | lm-12 `session_013kCcgLgXZM4jk48ButDn4g` |
| #1283 | CG-CODEX-GEMINI | `e4f73ed1beb96769f3d46b1fe1520c23789fb8cb` | lm-7 `session_013kCcgP9KSLuWJSSNm1r9tB` |
| #1326 | D23 render keyless bindings | `57a56a79453b83c89dd3ebdf303b882bfa74ca86` | gm-15 `session_013kCcgMNQRRexTF9SBeH9QB` |
| #1314 | STDIO-DOOR-RETIRE | `b531718bc28810c3448690d2bb1f24e47c0b8f95` | lm-12 |
| #1299 | G6 Manus lifecycle | `c1f96e549c935c02a5ec117056c78f5cb916e092` | lm-12 |

Members are closed naming the train after it merges. Member heads are frozen: no catch-up, no push.

### Train 2 (friction) and inherited singles

| PR | Lane | Owner | Audit | Next step |
|---|---|---|---|---|
| #1324 | E3 launch-spec refuses a builder brief without an auditor acceptance list | lane-a | lane-h | audit; close #1319 when carried; then the memory side's CTO-VELOCITY-2 (`--brief` lines) — NOT STARTED |
| #1336 | G30 follow-up: wire `environment/agents/tools` in `Repo.mk` + drop 3 baseline rows | lane-i `session_013kCcgPxt9VeBwEMwxeCLjz` | lane-h | precondition verified 22:55Z (15 passed, `$TMPDIR` canary survived on `828f056e`) |
| #1338 | E2+E5 land + supersede (new `cto_land.py`, `cto_supersede.py`) | lane-j `session_013kCcgK9jdGtQzLfsi6X5zF` | none yet | (a) or (b) |
| #1341 | E4 lane graph | lane-i | none | opened after the wind-down; clean stop (b), no further work |
| #1334 | CTO-ONE-PR (MODE.yaml v7 one_pr_per_lane) | lm-13 `session_013kCcgKVKLsxMqnY5d7qRJz` | lm-10 `session_013kCcgKjpUqsZe3muPfP3qq` | audit |
| #1331 | CG-PIN memory 3.1.0 + #1270's identity files | gm-17 `session_013kCcgKwTDPAeZnoTK7P9a6` | lm-10 | D12 acceptance: "Exact-head memory lifecycle proof" green with the 3.1.0 wheel; check Dependabot #1202 vs its uv.lock; the memory master is owed its merge sha |
| #1305, #1306 | G1 runtime id; G7 Codex/Gemini lifecycle | gm-16 `session_013kCcgMTnP1Rcm11BGNmeY9`, lm-13 | PASS (lm-10) | stacked on #1283's branch: after train 3, retarget to `main`, merge `main`, re-audit |
| #1330 | MYPY-AUTH0 (11 union-attr errors in `ops/memory/auth0_native_oauth.py`) | gm-19 `session_013kCcgLKrbq8TpZ4GKgqMQh` | lm-10 | audit |
| #1333 | LIFECYCLE-PROOF-BOT (Dependabot runs lack `GH_TOKEN`; named neutral outcome with removal trigger) | gm-18 `session_013kCcgL84gko8zQUQYyAS53` | lm-10 | audit; #1270 diagnosis in its body |
| #1340 | PROVENANCE-TAGS-3.2.0 | gm-16 | none | started before the wind-down; (b) unless audited |
| #1294 | CG-DOCS (memory rows, codex groups, `streamable-http`) | gm-14 `session_013kCcgMRq3ou7WjbJx5zdqd` | not at head | LAST, after #1331 + #1326; see decisions MS-1, MS-2 |

### Parked, closed, superseded

- #1325 G28 acceptance (lane-h): becomes the G28 PR (single-PR rule); parked. See §5.
- #1311 E1 spec (lane-e): audit FAIL @`b3c647c5` (F1 secret-scan/verdict/manifest ordering contradicts itself; F2 A7
  checks `overall` that nothing publishes without an artifact). Parked; it is the Gate CTO's exit condition, keep it.
- #1270 closed 23:16Z as superseded by CG-PIN #1331 (branch `agent/lane-c/g32-identity-regen` kept).
- #1274 closed superseded by #1307. lane-b `session_013kCcgPtNYA5Z4VHZNuajnX` holds unpushed, superseded commits on
  `agent/ledger/g33-build` (G33 before G33-R); nothing to recover.
- Dependabot #1200–#1202: no GATE; red on the lifecycle proof (#1333 fixes); #1202 decided against CG-PIN's uv.lock.

## 3. Lanes not started (spec and exact next action)

| Lane | Spec | Next action |
|---|---|---|
| MQ-f | [../lanes/MQf_G34_UNDER_A_QUEUE.md](../lanes/MQf_G34_UNDER_A_QUEUE.md) | auditor tests on the lane's PR (drift check included), build stacked on MQ-a |
| MQ-d law (§6.2.17) | drafted, operator-approved | publish via the protected-root procedure only after every chain-A piece it describes has merged; re-check §6.2.17 is free |
| PIN-LAW (§6.2.18) + code lane | approved with the master's four corrections | publish after §6.2.17; code lane needs the operator's credential choice (state/cto-notes-unpublished.md) |
| S12-LAW | operator S12 + refinement (cheap local tier, <60 s budget) | lane-e's partial notes, if any, are in its transcript; restart Part 1 (inventory + draft), nothing publishes before the operator approves wording |
| E4, E2+E5 | campaign E-lane list | see #1341, #1338 |
| E6 | superseded by l9-ci-core CI-CLASS (upstream) | none here |
| G26 auditor mode binding | [../lanes/G26_AUDITOR_MODE_CONSUMER.md](../lanes/G26_AUDITOR_MODE_CONSUMER.md) + amendments | after G28 + admission; carries the G03a `launch-spec --role auditor` hook after CTO-VELOCITY |
| G35 gate wrapper unwrap | [../lanes/G35_GATE_WRAPPER_UNWRAP.md](../lanes/G35_GATE_WRAPPER_UNWRAP.md) | auditor tests first |
| CTO-VELOCITY-2 | memory side | after E3 merges: `--brief` at `commands/lcto.md:96`, `MODE.yaml:283-284,315`, plus the one-PR sentence (agreed text in §4, D-ONEPR) |
| CG-CURSOR | memory side | stacks on CG-PIN; not started |

## 4. Decisions

| Id | Question | Answer | Who | When |
|---|---|---|---|---|
| M10 / MQ1-3 | queue design | merge method MERGE; operator deletes the orphan ref; `stack_safe_merge.py --queue/--run` sole enqueue; operator activates last | operator | 12-01 |
| OC | queue scope | "NOT break merging without que ... Cursor-Governance ONLY ... other repo's stay as they are": per-repo+base detection, non-queue byte-identical, fail closed per merge | operator | 12-01 |
| MQ-d | law text §6.2.17 | approved, publishes last | operator | 12-01 |
| PIN-LAW | §6.2.18 | approved with master's corrections | operator | 12-01 |
| MQC-1 | gate queue source | committed `ops/config/merge-queue.json`, shipped empty, offline; repo-less command → local origin; activate = file PR first then ruleset rule; rollback reverse | CTO, master approved | 21:42Z |
| MQ-RULES | queue rulings | on a queue base `L9_MERGE_AUTHORIZED` does not allow a raw `ccr/auto_merge` PUT; strict reason keeps "auto-merge"; MQ-e reads the issue timeline only on a queue base | CTO | 21:40Z |
| MQA-FAKES | MQ-a blocked by test fakes | fixture defect; the auditor amends fakes only, no assertion change, byte-identity confirmed by the other auditor | CTO, master conditions | 22:10Z |
| MQA-METHOD | undeclared queue merge_method | cite GitHub's default or treat as UNKNOWN and refuse only a PR with a stacked child | master | 22:12Z |
| ONE-PR | acceptance PRs | no separate acceptance PRs: auditor commits tests onto the lane's PR (or its red branch is the lane PR); byte-identity proof at audit | operator | ~23:20Z |
| D-ONEPR | MODE.yaml sentence | "An auditor's failing tests are committed to the lane's single pull request, not a separate one: onto the implementing PR's branch when it exists, or as the lane's PR that the builder then builds on; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit." | CTO, memory master accepted | 23:18Z |
| TRAINS | merge volume | trains of audited heads with plain merges and a mechanical per-member diff audit | master | 23:22Z |
| M20 | pool | 6 coders + 2 auditors until both trains merge, then 4 + 2; no third auditor | operator | 23:26Z |
| E3-ORDER | E3 vs CTO-VELOCITY | E3 first; CTO-VELOCITY single writer of `projection_mode.py` render; G03a hook carried by G26 after CTO-VELOCITY | memory master | 21:07Z |
| SEMGREP-4 | `tests/skills/dotgithub_read_secret.py:17` | false positive; does not block Core today (baseline diff); SDK rule case 1 upstream; test untouched | l9-ci-core CTO | 20:57Z |
| S12 | §12 local pre-PR gate | amend: keep secret scan, autofix/heal, publication checks and a cheap static tier (<60 s) local; tests and long checks CI only, per repo where proven | operator | 21:08Z, 21:19Z |
| MS-1 | #1294 signing key A/B/C | none: D23 (#1326) renders keyless bindings; merge main after #1326; if still failing, option A (new key names) is the operator's | master | 23:38Z |
| MS-2 | #1294 `memory.transport` | approved: `streamable-http` in `agent_registry.yaml` + the one assertion at `tests/ops/memory/test_secret_isolation.py:182` (§8.10) | master | 23:38Z |
| MS-3 | gm-16 widening | approved for the three hook-surface-tag tests, then withdrawn as new work at wind-down unless already started | master | 23:36Z |
| #1270 | close? | closed as superseded by CG-PIN | master | 23:15Z |
| #1311 | close? | keep, parked | master | 23:15Z |
| Memory campaign | D3–D23, LOCKFILE1b, VEL1, SCOPE2 | as listed in its handoff: D10 RELEASE HOLD (no tag/publish/deploy without RELEASE GO); D12 CG-PIN atomic; D18 hosted OAuth door canonical for codex/gemini; D20 registry v2; D23 keyless render; D22 `PR_OVERLAP=ignore` waiver for CG-PIN's EOF conflict with #1287 | memory CTO `session_013kCcgKi6YrB14pfsWUjTLj` | 12-01 |

## 5. Hazards and pending operator items

- **G28 / .github #299 back-to-back.** When `.github` #299 (v3.46.0, candidate `13262400`, compiler `eeac5d28`,
  subject `sha256:5a1d6909…2e44`) merges, **all 14** `generated/governance/*/bundle.lock.json` go STALE (each pins
  `semantics/invariants.yaml`, which #299 changes; `coding_projection_status.py:185`, `verify_coding_projection.py:188-216`,
  master's reading, not run). #299 and G28 must merge in one window; during it, no child launches and no mode `on`.
  G28 must re-produce all 14 bundles, including `architecture_intelligence`. Admission record waits on the operator's
  own line in `session_013kCcgKZEFHPYF58bB9JC5X`. G28 PR = #1325's branch.
- **Merge queue not safe yet.** Remaining before activation: chain members merged (MQ-c, MQ-e, MQ-a, MQ-f, MQ-b),
  MQ-d law merged, the `ops/config/merge-queue.json` entry PR (activation order: file first, ruleset second), delete
  orphan ref `refs/heads/gh-readonly-queue/main/pr-1140-6106fece3ce5469a1c983d27faefdff0dd226482`, add the
  `merge_queue` rule to ruleset 20855699 (MERGE, build 3, merge 1–3, wait 5, timeout 45, strict off in the same
  change), then the three proofs in the runbook.
- **`test_validators.py`** is safe only in a tree containing `34ba5ce3`; older trees delete `$TMPDIR`.
- **SDK hand pin** `ops/ci_parity/tools.yaml:100,113` `4a887396` is stale against Core's `7de738e9`.
- **Composer pin cycle** .github ↔ Cursor-Governance (`MERGE_DEPENDENCY_PENDING`, see ../facts/pin-inventory.md).
- **F-GATE-WRAPPER**: `(time make test)` passes the full-suite refusal (G35).
- **F-CLASSIFIER-PUBLISH**: a builder asked to publish by a later cross-session message can be refused by its own
  classifier; every brief carries its publish step.
- Pending operator: admission line for #299; PIN-LAW trigger credential; option A of MS-1 if #1294 still fails; queue
  activation; RELEASE GO (memory D10).

## 6. Pool record

| Agent | Session | Last lane | Final state at writing |
|---|---|---|---|
| lane-a | session_013kCcgPY9rhtXNsvihTRCvi | MQ-c #1320, E3 #1324, train 1 conductor | finishing |
| lane-b | session_013kCcgPtNYA5Z4VHZNuajnX | G33 | stood down; superseded unpushed commits |
| lane-c | session_013kCcgLaywK944QupWKpoBF | MQ-e #1322 | finishing |
| lane-d | session_013kCcgNaRG5SAhp6BnQCY38 | EIE-CLASSIC #1337, MQ-a #1332 | finishing |
| lane-e | session_013kCcgNH6iGkkQ5iWEmkRRg | MQ-b #1335 (G28 parked) | finishing |
| lane-g (auditor) | session_013kCcgLvWBraFEGJDASPQg2 | MQ-a audit | finishing |
| lane-h (auditor) | session_013kCcgNyzbPb4jzM3tQpytZ | EIE-CLASSIC, MQ-c, MQ-e, E3, MQ-b, #1336 audits | finishing |
| lane-i | session_013kCcgPxt9VeBwEMwxeCLjz | #1336 (and #1341 stopped) | finishing |
| lane-j | session_013kCcgK9jdGtQzLfsi6X5zF | #1338 | finishing |
| inherited lm-7, lm-12, lm-13, gm-14..gm-19, lm-10 | see §2 | memory lanes | finishing; archived as each PR merges |

No agent was archived by this CTO; archive each once its PR merges or it reports no unpushed work.

## 7. Scheduled runs that fire after this session

Check-ins scheduled into this session (they wake this session only; harmless if it is gone): see the host's
scheduled-task list for name "CG CTO ..." entries. No scheduled task acts on GitHub.

## 8. State files

- [state/campaign.json](state/campaign.json): local `.l9/cto-mode/campaign.json` verbatim (pool as of 21:10Z; later
  pool changes are in §6).
- [state/tick-snapshot.json](state/tick-snapshot.json): last tick snapshot verbatim.
- [state/cto-notes-unpublished.md](state/cto-notes-unpublished.md): this CTO's working notes not yet in any spec
  (decisions, findings, pin credential survey). No secret values; names of secrets only.
- No `decisions.json` exists in this workspace; the memory campaign's ledger lived in its own container and its
  content is summarised in §4.
