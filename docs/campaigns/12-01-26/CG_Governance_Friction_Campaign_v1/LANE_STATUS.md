# Lane status

Append-only record kept by the CTO for the master. Each row is dated; a later row supersedes an earlier row
for the same lane. Never edit or delete a row. Auditor verdicts are the head-bound record of `AUDIT_AGENT.md`
once the auditor role is bound (G20, G23).

| as of (UTC) | lane | spec file | PR | head | auditor verdict | status |
|---|---|---|---|---|---|---|
| 2026-12-01T00:45Z | pack | `START_HERE.md` | #1209 | this PR's head | n/a — auditor role not yet bound (G20/G23 design-first) | published, design only |
| 2026-12-01T00:45Z | G01 | `lanes/G01_PUBGATE_CD_TARGET.md` | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | in progress (agent lane-a) |
| 2026-12-01T00:45Z | G06 | `lanes/G06_OVERLAP_STALENESS_REPORT.md` | #1210 | `fe185bea` | n/a — auditor role not yet bound (G20/G23 design-first) | published, CI pending |
| 2026-12-01T00:45Z | G07 | `lanes/G07_SESSION_DEPS_REPAIR.md` | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | in progress (agent lane-g07) |
| 2026-12-01T00:45Z | G08 | `lanes/G08_SESSION_DEBT_CONSUMER_HANDOFF.md` | #1211 | `23dfe552` | n/a — auditor role not yet bound (G20/G23 design-first) | published, CI pending |

## Full-schema rows (from 2026-12-01T00:50Z)

The CTO directive of 00:45Z extended the record to carry spec path, PR, full head sha, proof, auditor verdict
and status per lane, and to include lanes dispatched outside this matrix. The rows above stay as written; the
rows below supersede them for the same lane. Wave-1 specs (G01, G06, G07, G08): `git diff` shows no change to
those four files between the dispatch-time head and this branch's head.

| as of (UTC) | lane | spec file (and the commit the agent read) | PR | head (full sha) | proof | auditor verdict | status |
|---|---|---|---|---|---|---|---|
| 2026-12-01T00:50Z | pack | `START_HERE.md` (this directory) | #1209 | this PR's current head | `make pr` PASS locally at every publish; CI per head | n/a — auditor role not yet bound (G20/G23 design-first) | published, design only |
| 2026-12-01T00:50Z | G01 | `lanes/G01_PUBGATE_CD_TARGET.md` at `0e9b211ca1fad7f3cfeedeccfef887ab3a174f29` (branch head pushed before 00:23Z); unchanged since | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | in progress (agent lane-a) |
| 2026-12-01T00:50Z | G06 | `lanes/G06_OVERLAP_STALENESS_REPORT.md` at `0e9b211ca1fad7f3cfeedeccfef887ab3a174f29` (branch head pushed before 00:23Z); unchanged since | #1210 | `3c6e84010638970c793e1a56c491cd3f8aa61b73` (moved from `fe185bea`, reported at 00:45Z) | CI pending (UNKNOWN) | n/a — auditor role not yet bound (G20/G23 design-first) | published |
| 2026-12-01T00:50Z | G07 | `lanes/G07_SESSION_DEPS_REPAIR.md` at `0e9b211ca1fad7f3cfeedeccfef887ab3a174f29` (branch head pushed before 00:23Z); unchanged since | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | in progress (agent lane-g07) |
| 2026-12-01T00:50Z | G08 | `lanes/G08_SESSION_DEBT_CONSUMER_HANDOFF.md` at `0e9b211ca1fad7f3cfeedeccfef887ab3a174f29` (branch head pushed before 00:23Z); unchanged since | #1211 | `028a5f17eb84432aa75b89e16b5c8c1213ea8c88` (moved from `23dfe552`, reported at 00:45Z) | CI pending (UNKNOWN) | n/a — auditor role not yet bound (G20/G23 design-first) | published |
| 2026-12-01T00:50Z | LEDGER-01 | master's pack `docs/campaigns/last-mile-11-30-26/` (not on `main` at `a9931703`); agent session_017xwbxwigoci5kvn4JJqnFf | UNKNOWN (no matching PR found by title) | UNKNOWN | UNKNOWN | n/a | dispatched outside this matrix by the master |
| 2026-12-01T00:50Z | gov-cto-01 A1/A2 | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1199 | merge commit `5ebefc98fcb383a98fe964e545d4686cdbf18a62` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 C | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1203 | merge commit `c95e14f94227f2f3a220720b9004d6d903e9961b` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 D | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1204 | merge commit `8361f15603083eb64972a7591fe0140c834be5bf` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 E | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1152 | merge commit `87c92715045dd7b441fb1a24aa9762d45afc3b97` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 F | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1191 | merge commit `35161cfbf0bf71f3330801aa66515c294d4cb033` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 F1 | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1206 | merge commit `23e69af75ad3e3033b355dfd3ef4b14904aad1b2` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 G | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1205 | merge commit `ab2fd42577567424fbc02e693d14954f84a39d47` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 H | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1207 | merge commit `4689e2ac146a0a639e6908fc23b4e06c43faa643` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 I | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1193 | merge commit `9d8be07bc5fde95e98967372ca5552df7c350906` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T00:50Z | gov-cto-01 J | relayed CTO ASSIGN text; no pack spec (the gap G27 closes) | #1208 | merge commit `a9931703f3963f61cc7272ccc0f587e82c59bd87` | merged to `main` (sha from `git log origin/main`) | n/a | merged |
| 2026-12-01T02:05Z | G06 | `lanes/G06_OVERLAP_STALENESS_REPORT.md` | #1210 | merge commit `584114b2877dc2bb77e2219f3bad5bccaa0d1603` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T02:05Z | G07 | `lanes/G07_SESSION_DEPS_REPAIR.md` | #1212 | merge commit `cc22c203ea70a27ac57d7be5e0f11457ab965a8a` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T02:05Z | G08 | `lanes/G08_SESSION_DEBT_CONSUMER_HANDOFF.md` | #1211 | merge commit `77a6e42ef92fd781324b1ddb3eeac00ae84e658f` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T02:05Z | LEDGER-01 | `docs/campaigns/last-mile-11-30-26/` (master's pack) | #1214 | merge commit `943a7e766ab0640e9123acd9317522eceb3b8e9b` | merged to `main` | n/a | merged |
| 2026-12-01T02:05Z | LEDGER-02 | `docs/campaigns/last-mile-11-30-26/` (LEDGER AMEND 1) | #1221 | merge commit `350a7615e178d550c93d3ea8171fba081a358b54` (the 02:02Z REMEDIATE listed it open; GitHub shows it merged at 02:02:43Z) | merged to `main` | n/a | merged |
| 2026-12-01T02:05Z | G01 | `lanes/G01_PUBGATE_CD_TARGET.md` at `0e9b211ca1fad7f3cfeedeccfef887ab3a174f29` | #1213 | merge commit `b13d8007d8f04a0e9f384a57497119cfe6195e88` (the 02:02Z REMEDIATE listed it open; GitHub shows it merged at 02:02:19Z) | merged to `main`; X4 (added to the G01 brief after dispatch, at `72b34bd1`) is not covered by #1213: `_open_pr_files` still reads PR files over GraphQL at `ops/autonomy/first_publication_gate.py:691` on `350a7615`; it stays open in the G01 brief | n/a — auditor role not yet bound (G20/G23 design-first) | merged (T7); X4 open |
| 2026-12-01T02:05Z | G04a | `lanes/G04a_CAMPAIGN_TOOLING_LEDGER_HOLD.md` at `e11aaf701eccb6afd532595c0c9c1523f2af961d` (pack head when dispatched) | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | dispatched 2026-12-01T02:03Z (agent lane-c) |
| 2026-12-01T02:05Z | G05 | `lanes/G05_INTEGRATE_AND_TRAIN.md` at `e11aaf701eccb6afd532595c0c9c1523f2af961d` (pack head when dispatched) | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | dispatched 2026-12-01T02:03Z (agent lane-g07) |
| 2026-12-01T02:05Z | pack | `START_HERE.md` (this directory) | #1209 | head `e11aaf701eccb6afd532595c0c9c1523f2af961d`; merge commit `00f2d3f639e16b1a234da44d01e085422aa8b5a1` (merged 02:03:05Z) | CI green on the head; `make pr` PASS | n/a — auditor role not yet bound (G20/G23 design-first) | merged; these 02:05Z rows follow in a new PR |
| 2026-12-01T04:45Z | G05 | `lanes/G05_INTEGRATE_AND_TRAIN.md` | #1226 | merge commit `cfb9035322911517e5ac4b4cfc5e83be870227be` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G04b | `lanes/G04b_CLAIMS_REGISTRY_RECORDS.md` | #1228 | merge commit `68bf14db1eb58e0316f4fc670eaf004c6c3757be` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G12 | `lanes/G12_CI_TRIAGE_UPSTREAM_SEMGREP.md` | #1230 | merge commit `3d5e323f1ce21055329762290ff7af1e66e49239` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G14-detection | `lanes/G14_WORKFLOW_HYGIENE.md` | #1232 | merge commit `49cabaf78b43cb3c59e4b98a2a05dad75a88bcbc` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G28-spec | `lanes/G28_CONTRACTS_CONFORMANCE_V2_REBIND.md` | #1231 | merge commit `bc3f95044adb02190be8d82405b06578b01c0ea3` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | LEDGER-04 | `docs/campaigns/last-mile-11-30-26/` (LEDGER AMEND 3) | #1233 | merge commit `4e5c78a2e4f8cd31b2535d5f6f0a4dbfcb8c3268` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G04a | `lanes/G04a_CAMPAIGN_TOOLING_LEDGER_HOLD.md` | #1238 | merge commit `240d733bb60eac06c920cd044e299e6ad8988630` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G01b | `lanes/G01_PUBGATE_CD_TARGET.md` | #1240 | merge commit `8e3edb42f0982c00295090370f114b448aa598a3` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | LEDGER-05 | `docs/campaigns/last-mile-11-30-26/` (LEDGER AMEND 4, viability response) | #1239 | merge commit `f7730370604dd43dedb1868bea8d2b12176a81c8` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G11 | `lanes/G11_RULE_TEXT.md` | #1235 | merge commit `1f63212af967c5a916176393c1dd9987043d8bef` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G10 | `lanes/G10_DEGRADED_MODE_ROWS.md` | #1234 | merge commit `6c29569d629f7da96eaababf7b299acf57f5f08f` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | PACK-AMEND-02 | `lanes/G02_MERGE_TOOL_CORE.md` (amendment) | #1236 | merge commit `577620ea717006ce2fd50af15e70d1c4a813de66` | merged to `main` | n/a — auditor role not yet bound (G20/G23 design-first) | merged |
| 2026-12-01T04:45Z | G01c | G11 agent finding: `command_parse.split_segments` ignores a single `&` | #1241 | head `af9c78d2b725cd9be20e1b58ae10e5244875437e` | — | n/a — auditor role not yet bound (G20/G23 design-first) | open |
| 2026-12-01T04:45Z | G28 | `lanes/G28_CONTRACTS_CONFORMANCE_V2_REBIND.md` | — | — | proof against `.github` candidate `6c12bf7`; compiler `l9-semantic-compiler-engine@eeac5d28` attached read-only (master-approved) | n/a — auditor role not yet bound (G20/G23 design-first) | building |
| 2026-12-01T04:45Z | Notes | — | — | — | — | — | Wording collision: rule 48 (#1235) says stack_safe_merge.py 'chooses the merge method in code'; G02 amendment (#1236) requires a declared method to be honoured or the tool to stop — G02 reconciles both when released. |
| 2026-12-01T04:45Z | Notes | — | — | — | — | — | Findings parked for G03b: MODE.yaml/lcto.md do not document #1228's `release --stood-down` and `records`; approved-addition-8 lane: rule 99 'master CTO authors no commits' line (rule 42 already carries it after #1235). |
| 2026-12-01T08:30Z | G29 | `lanes/G29_ADMISSION_AUTHORITY_RESOLVES.md` (this PR) | this PR | — | red on `0bcad36fd1fc4de3ec83a58a04c130b307b9694c`: 9 failed, 47 passed | auditor lane-g authored the failing tests; verdict after the builder's PR | red-test-published (builder lane-a) |
| 2026-12-01T10:55Z | G29 | `lanes/G29_ADMISSION_AUTHORITY_RESOLVES.md` | #1260 | merge commit `2bf696fe58d8745752871134692cf942c494d056` (squash) | merged to `main`; spec #1258 merge commit `77d2dca46d23a2110cbac38cf2996d1f316b2f8f` | auditor (Lane G pool agent): FAIL (F1), then PASS at `d13a7533` | merged |
| 2026-12-01T10:55Z | Notes | — | — | — | — | — | `verify (architecture_intelligence)` STALE since 2026-11-21 = the gate-sdk id collision; `.github` G-AMB spec #288; fix = rename to gate-sdk-transport in v3.47.0, not approved; no lane. |
| 2026-12-01T11:30Z | G30 | `lanes/G30_CI_TEST_COVERAGE.md` (this PR) | this PR | — | red on `77d2dca46d23a2110cbac38cf2996d1f316b2f8f`: 1 failed, 11 passed (294 of 468 collected test files on no pull-request job) | auditor lane-g authored the failing test; verdict after the builder's PR | red-test-published (builder lane-f) |
| 2026-12-01T11:45Z | G30 | `lanes/G30_CI_TEST_COVERAGE.md` AMENDMENT 1 (this PR) | this PR | — | red on `68dea6eca798f541462359466a94027ae995bc9f` + the two new files: 1 failed (names exactly the four root files), 15 passed; 16 passed with the four in REPO_TEST_FAST_PATHS | auditor lane-g authored the failing test; verdict after the builder's PR | red-test-published (builder lane-f) |
| 2026-12-01T12:05Z | G31 | TOOLS-SHADOW (finding N-RED in `SOURCE_EVIDENCE.md`) | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | spec pending (Lane G, red-first) |
| 2026-12-01T12:05Z | G32 | IDENTITY-REGEN | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | build (Lane C); merge needs the master's review of the diff |
| 2026-12-01T12:05Z | G30 | CI-COVERAGE | — | — | — | n/a — auditor role not yet bound (G20/G23 design-first) | builder Lane F, after G31 |
| 2026-12-01T12:30Z | G31 | `lanes/G31_TOOLS_PACKAGE_SHADOW.md` (this PR) | this PR | — | red on `78af226ffe492b14354934405a1b44a16f52a4a5`: 2 failed, 1 passed; proof session 48 failed, 210 passed, 2 errors in 26.09s (all 50 `tools.authority`, ids identical to nightly job 142460956558); conftest-only prototype 314 passed, 0 errors | auditor lane-g authored the failing test; verdict after the builder's PR | red-test-published (builder lane-a) |
| 2026-12-01T12:55Z | G30 | `lanes/G30_CI_TEST_COVERAGE.md` AMENDMENT 2 (this PR) | this PR | — | red on `78af226ffe492b14354934405a1b44a16f52a4a5` + the two files: 1 failed (exactly the four root files), 20 passed; 21 passed with the four wired; Core Semgrep python rules 0 results (was 1, exec-eval-use) | auditor lane-g amended the failing test; verdict after the builder's PR | red-test-published (builder lane-f) |
| 2026-12-01T13:20Z | G33 | `lanes/G33_PRODUCT_SEMGREP_FINDINGS.md` (this PR) | this PR | — | red on `c120d64612efd61210efeec564712381d971e644`: 2 failed, 1 passed (option-shaped task id reaches argv; `../../../escaped` writes the brief outside `runtime/worker`); findings 2 and 3 classified false positive with data-flow proof; all three restructures prototyped 1 → 0 against the exact registry rule; red-test author lane-g07, verdict after the builder PR | red-test-published (builder per CTO) |
| 2026-12-01T13:15Z | G32 | IDENTITY-REGEN | #1270 | `35f4bc38e4cfcbd9d8567ee707b260e77f426147` | n/a — auditor role not yet bound (G20/G23 design-first) | HELD (master decision (b)); labelled `blocked-by:l9-graphiti-memory`; see SOURCE_EVIDENCE F-G32 |

## Rows from the resumed campaign (Governance CTO session_013kCcgMLqRNCpcxNhu45DGi, from 2026-12-01T16:30Z)

The predecessor CTO and its pool no longer exist; their session ids above are historical. Pool now: lane-a
session_013kCcgPY9rhtXNsvihTRCvi, lane-b session_013kCcgPtNYA5Z4VHZNuajnX, lane-c session_013kCcgLaywK944QupWKpoBF,
auditor lane-g session_013kCcgLvWBraFEGJDASPQg2 (operator cap: four coding agents plus one auditor per sub-CTO).

| as of (UTC) | lane | spec file | PR | head (full sha) | proof | auditor verdict | status |
|---|---|---|---|---|---|---|---|
| 2026-12-01T18:40Z | pack | `LANE_STATUS.md` G32 row (docs) | #1273 | merge commit `a02f74c7ed82e992386eec7e476615f8c2d4e63c` | CI green | exempt (docs) | merged |
| 2026-12-01T18:40Z | MEM-STATE-01 | `../MEM_STATE_01/DESIGN_PACK.md` | #1282, #1285 | merge commits `79dc40bc78b0ff83d28d93dc66cdd891ee2d25cf`, `d760fa4e192708dede1f9554e0f9e5b20f8b4c6b` | master verified bytes | exempt (docs) | merged; no slice released |
| 2026-12-01T18:40Z | G31 | `lanes/G31_TOOLS_PACKAGE_SHADOW.md` | #1271 | `fc0cb6dc2489888fed8652d14c9f4dee77dc8f7e` (main merged in three times, lane files unchanged) | G31 test 3 passed; proof 314 passed, 0 `tools.authority`; Manus suite 178 passed | lane-g PASS @`dc473e6f`, re-bound PASS @`f285f2e2`; re-bind @`fc0cb6dc` pending | ready on re-bind (merge window open) |
| 2026-12-01T18:40Z | G33 | `lanes/G33_PRODUCT_SEMGREP_FINDINGS.md` | #1274 | `80aa28bff29e2aba1f4c254f3e2f96104265d529` | red test green; registry rules 3 → 0 on the three files | lane-g FAIL @`80aa28bf`: U1 (PR body lacks the existing-test list and a whole-tree Semgrep result; not testable) | remediation prepared by lane-b; publishes after #1271 |
| 2026-12-01T18:40Z | G24 | `lanes/G24_ROUTER_FALSE_HINTS.md` | #1286 | `232ca11` (short; moving) | targeted 140 passed; regression for the bootstrap prompt routed to `l9-claude-code-deepseek` | not yet audited | building; item 4 widened to the Claude projection baseline and the generated registry mirror (CTO decision) |
| 2026-12-01T18:40Z | G32 | IDENTITY-REGEN | #1270 | `35f4bc38e4cfcbd9d8567ee707b260e77f426147` | — | n/a | FROZEN; superseded by the memory campaign's CG-PIN when it merges |
| 2026-12-01T18:40Z | G30 | `lanes/G30_CI_TEST_COVERAGE.md` (+ amendments 1, 2) | — | — | — | — | after #1271; scope addition (master 17:58Z): `tests/ops/memory` and `environment/agents/adapters/manus/tests` join `REPO_TEST_FAST_PATHS`, pinned list shrinks; auditor amends its test (AMENDMENT 3) |
| 2026-12-01T18:40Z | G34 | `lanes/G34_MERGE_TOOL_STRICT_BYPASS.md` (auditor's spec PR) | — | — | — | auditor authors spec and red test | spec pending; builder after #1271 |
| 2026-12-01T18:40Z | MQ-a, MQ-b, MQ-c, MQ-e, MQ-f | `lanes/MQ*.md` (this PR) | — | — | — | auditor tests first | released for build (master GATE, operator M10); order G34 → MQ-a → MQ-f on one file, MQ-b after MQ-a, MQ-e parallel, MQ-c narrow |
| 2026-12-01T18:40Z | MQ-d | law text for MQ3 | — | — | — | — | NOT released for publication; text drafted for the master as a CTO-QUESTION |
| 2026-12-01T18:40Z | Notes | — | — | — | — | — | Dependabot #1200/#1201/#1202: no GATE (#1201 moves the governed self-pin `codeql-reusable.yml@24f0c4db`→`@4e5c78a2`; #1202 waits for CG-PIN). `verify (architecture_intelligence)` stale: no lane. |
| 2026-12-01T21:20Z | G30 | `lanes/G30_CI_TEST_COVERAGE.md` | #1300 | `51ac9cb205982ef84f026944def351b9ce499cea` | six contexts + Core green at `439aae95` | lane-g PASS@`439aae95` | merged (builder lane-a) |
| 2026-12-01T21:20Z | G34 | `lanes/G34_MERGE_TOOL_STRICT_BYPASS.md` (+ amendment) | #1302 | — | catching up onto `51ac9cb2` | lane-g at the new head | builder lane-d |
| 2026-12-01T21:20Z | MQ-a | `lanes/MQa_QUEUE_TOOL_FIXES.md` (+ amendments) | — | — | — | fixture table approved (master 20:57Z) | build after #1302 merges (lane-d) |
| 2026-12-01T21:20Z | MQ-e | `lanes/MQe_QUEUE_AWARE_PUBLISH_AND_BOARD.md` (+ item 1, item 5 amendments) | — | — | — | auditor tests first | after G34 |
| 2026-12-01T21:20Z | G35 | `lanes/G35_GATE_WRAPPER_UNWRAP.md` (this PR) | — | — | — | auditor tests first | spec published; builder after MQ lanes |
| 2026-12-01T21:20Z | G28 | `lanes/G28_CONTRACTS_CONFORMANCE_V2_REBIND.md` (+ amendment) | — | — | — | — | prep (lane-a); ready line HOLD-FOR-ADMISSION |
| 2026-12-01T21:20Z | G26 | `lanes/G26_AUDITOR_MODE_CONSUMER.md` (+ amendment) | — | — | — | — | after G28 and its admission |
| 2026-12-01T21:20Z | G-SEMGREP | — | — | — | — | lane-h | builder lane-c; site 4 routed to l9-ci-core SDK rule case 1 |
| 2026-12-01T21:20Z | Queue activation | `facts/merge-queue-activation-runbook.md` (this PR) | — | — | — | — | for the operator via the master, with the minimum-set status |
| 2026-12-02T00:05Z | ALL | `handoff/HANDOFF.md` (this PR) | — | — | — | — | HALT 00:01Z: EIE-CLASSIC #1337 and train 3 #1339 may reach ready; every other open PR is a clean stop (b); see handoff §2 |
| 2026-12-02T00:05Z | MQ-a/MQ-c/MQ-e/MQ-b | #1332 / #1320 / #1322 / #1335 | — | — | — | audits in progress at halt | (b) clean stop; train 1 not opened; MQ-f not started; queue NOT activated |
| 2026-12-02T00:05Z | E3 / G30f / E2+E5 / E4 | #1324 / #1336 / #1338 / #1341 | — | — | — | — | (b) clean stop |
| 2026-12-02T00:05Z | G28 | #1325 (lane PR) | — | — | — | — | parked; back-to-back with .github #299 (all 14 bundles STALE between) |
| 2026-12-02T12:19Z | train A | #1332 + #1335 + #1338 + #1341 (audited heads) | #1353 | head `13938a442231889f9b45f41bf0e0721ee7da7b37`; merge commit `94e7399774c34b3ac6189ec7d508a97ac32e0bf2` | CI green at head | members audited at their heads | merged 2026-12-02T03:39:45Z |
| 2026-12-02T12:19Z | train C | #1322 + #1324 + #1354 (audited heads) | #1359 | head `3542449732a2dea2c8a7f9e3f0c3849fdcc85a42`; merge commit `978a4db1975ec245320ae0129f3773c919967846` | CI green at head | members audited at their heads | merged 2026-12-02T10:20:46Z |
| 2026-12-02T12:19Z | train D | #1360 + #1362 (audited heads) | #1363 | head `3d96bef77f67db66367f9619ae9c373f198caf08`; merge commit `586a0037012ca901c6765775add7b776c637af95` | CI green at head | members audited at their heads | merged 2026-12-02T10:36:57Z |
| 2026-12-02T12:19Z | LANE-GRAPH-FIXTURE | lane-graph tests read a frozen LANE_MATRIX fixture; one live schema guard | #1365 | head `7df298990f24b31d4fe718028c2967e79792b213`; merge commit `a242a43c9f148e1d9d3a0e63c4ea7d8c0fd20ccf` | CI green at head | — | merged 2026-12-02T11:04:52Z |
| 2026-12-02T12:19Z | LAW-1366 | CANONICAL_LAW §6.2.17 (sole merge-queue enqueue) + §6.2.20 (PR sprawl); rules/48 companion; `ops/config/merge-queue.json` lists Cursor-Governance main | #1366 | head `4e7dbd8f9c138146dd4a72ab6da31683123c2637`; merge commit `0e8ffbaf701e9d854c1663040140e26e14091c02` | CI green at head | — | merged 2026-12-02T12:17:33Z; §6.2.17 and §6.2.20 are law |
| 2026-12-02T12:19Z | G20 | `lanes/G20_AUDIT_VERDICT_RECORD.md` | #1364 | `8a8c2fafb0322d452e32056acaac6de37ce1de1b` | — | AUDIT PASS @`8a8c2faf` (2026-12-02T11:56:48Z) | open; rides train E (no train E PR open at this read) |
| 2026-12-02T12:19Z | G35 | `lanes/G35_GATE_WRAPPER_UNWRAP.md` | #1367 | `8080b7e51d79965c0ee8fca8738155259a8cefd2` | — | AUDIT PASS @`8080b7e5` (2026-12-02T12:01:34Z) | open; rides train E (no train E PR open at this read) |
| 2026-12-02T12:19Z | CLI-BOOTSTRAP | lane spec (decision CLI-BOOTSTRAP) | — | — | — | — | spec held for the owner's decision HX8 (CTO record) |
