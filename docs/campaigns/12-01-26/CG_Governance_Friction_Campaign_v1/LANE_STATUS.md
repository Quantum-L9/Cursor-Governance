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
