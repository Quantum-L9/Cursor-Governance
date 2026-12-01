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
