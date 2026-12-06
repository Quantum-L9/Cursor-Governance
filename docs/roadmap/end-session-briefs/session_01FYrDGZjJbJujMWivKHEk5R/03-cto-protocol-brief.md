# CTO protocol brief: PEC hardening (session_01FYrDGZjJbJujMWivKHEk5R)

Role: a sub-CTO under the /lcto protocol, campaign `pec-hardening-2026-12` in
Quantum-L9/Cursor-Governance. It reported to master session_01FYrDGZqNxLcMEnYvoD6VhW
until the operator directive of 2026-12-06 moved every CTO to
session_01FYrDGY19Xaq4HRy7MFRg3g. Times are EST.

Pool: L1 session_01FYrDGXXoiiB8X97iJpY8bf, L2 session_01FYrDGYE1BPoupQw5RwpGm5,
L3 session_01FYrDGYnNMy35mXxzhvDB2L, L4 session_01FYrDGWqcWz9LJZQG4PWZGL,
L5 session_01FYrDGVdnqUUitEYuHKknbg, auditor session_01FYrDGXv5BU2DiiWihoQZ5o. All
are Claude cloud builders; no PEC/DeepSeek worker ran in this campaign.

## Outcome

- **Merged to main via the queue (9):** #1454 (ledger + AGENTS.md Q14), #1490
  (PEC test roots in the PR selection + CANONICAL_LAW), #1478 (/lcto-pec P0), #1488
  (P-G7), #1453 (L5 validator), #1455 (path anchoring), #1486 (timeouts/leases),
  #1491 (container runner), #1501 (owner decisions with provenance).
- **Open:**
  - #1502 P1-F: audit FAIL at 2bcb1992; fix 85ad8090 held locally.
  - #1503 P1-B at 35882f31: #1504 P1-D and #1506/#1507 P2-B1 were merged into it
    while this session was down.
- **Not published:** the G-OVL gate fix (L1 local head 5e868d7).
- **Never started:** P2-C, P-G1/G3/G5/G6a, CI2 widening, the ledger update PR.
- Wave 1 (6 lanes) converged in about 6 h. Wave 2 (P1-B/D/E/F, P2-B1/B2) landed only
  one PR (#1501) in about 3 days of wall time.

## Where coordination stalled (ranked by hours lost)

1. **Wakeups do not survive a usage-limit stop: about 2.6 days lost.**
   - The session stopped at about 00:50 EST on 2026-12-04, and nothing woke it at the
     reset; the master woke it at 07:55. That cost about 7 h.
   - The last scheduled check-in fired at 08:05 EST on 2026-12-04, and the session
     next ran at 16:49 EST on 2026-12-06, a further ~2.5 days.
   - L2, L3, L4 and L5 also show `failed` from the same limit.
   - `send_later` does not re-arm itself, and a stopped turn cannot re-arm it.
   - The master's watchdog, not the CTO, was the only recovery.
2. **Overlap gate plus file-scope gate deadlocked the stack.**
   - Every PEC lane must regenerate the same three digest manifests:
     `environment/program-execution/MANIFEST.json`, `core/MANIFEST.yaml` and
     `core/program-execution-controller-template/MANIFEST.yaml`.
   - Independent lanes therefore conflict. I serialized them into one chain:
     #1502 ← #1503 ← #1504 ← #1506 ← #1507.
   - `ops/scripts/pr_overlap_check.py` then blocked each lower PR against its own
     descendants.
   - ADR-0052's file-scope check refused a plain update carrying an authorized audit
     fix, because the fix added new files.
   - The only documented exit is a "CTO waiver recorded in decisions.json". The
     auto-mode classifier refused my attempt to record one as "Undermining
     Oversight", and the master rightly declined to launder it.
   - Result: two finished, audit-passing fixes (#1502 85ad8090, 32/32; #1503 6e2e6c2,
     43/43) sat unpublished from 2026-12-04 00:40 EST onward.
3. **The auditor could not deliver its own tests.**
   - AGENTS.md Q14 (placeholder-first) has the auditor commit failing tests to the
     lane PR.
   - Its fast-forward update of another agent's branch was refused as a forced one
     ("Autonomy Surface Profile never waives force-push..."); issue #1505.
   - Its standing rules also forbid messaging other sessions.
   - Every auditor file (#1501, #1502 twice, #1503, #1504, #1506) went through the
     CTO: read the auditor transcript, rebuild the file, verify the sha256, send it
     inline. Each cost one or two round trips of about 10 min.
   - Several first reports named only `/tmp/...scratchpad` paths, which are
     unreadable across containers, and needed a reprint round trip.
4. **Briefs in the CTO's `.l9/` are invisible to pool agents.**
   - The P1-B and P1-D ASSIGNs (2026-12-03 22:06 EST) pointed at
     `.l9/cto-mode/briefs/*.md`.
   - Both agents blocked for about 50 min until the briefs were resent inline.
   - `cto_mode.py launch-spec` embeds the brief at launch, but re-ASSIGNing an
     existing pool session has no equivalent.
5. **The CTO did not read child status.**
   - Check-ins read only PR state (`checkin.sh`, later `prstat.sh`).
   - Children blocked on CTO-QUESTIONs (P1-F's overlap question, the auditor's
     relay request) went unseen for 10 to 50 min until `list_sessions children=true`
     was added to every tick.
   - Child questions do not reach the CTO unless the child sends them, and most
     children only wrote them in their own transcripts.

## What wasted tokens or sessions

- The CTO hand-copied test files of up to about 120 lines between sessions. That
  role is a courier, not a coordinator.
- Some ASSIGN briefs ran to 3–4 KB because brief text could not be referenced.
- Repeated "behind main" merges in a 5-deep stack, each re-triggering about 10-minute
  Analyze runs.

## What scaled

- **One PR per lane, independent auditor, spec committed verbatim.** The auditor found
  real defects on every wave-2 lane:
  - a forgeable A5 worker check (an interactive session copies a live worker's
    `runtime/` and recomputes the digest);
  - an inherited PYTHONPATH shadowing the editable install;
  - inline code through `bash -lc` / `node --eval` and `nice git push` passing the
    worker command ceiling;
  - an empty fan-in recorded as PASS;
  - mediated-write operations the worker could not run.

  None would have been caught by the builders' own tests.
- **Fixtures inert by rule.** After the GitGuardian incidents (GitGuardian 42627177 on
  #1479; GitGuardian 40799230 on #1503), the FAKE-NOT-A-SECRET rule held.
- **Verifying relays by sha256.** No transcription error reached a branch.
- **Letting builders pull auditor files from the auditor transcript** (`list_events`
  plus a digest check) worked and removed the CTO from the data path.

## Gaps in MODE.yaml, the commands, hooks and gates

| Gap | Where | Evidence |
|---|---|---|
| No durable wake: check-in depends on a live turn re-arming `send_later` | `governance/cto-mode/MODE.yaml` (`cto_wakeup`) | 7 h + ~2.5 days of silence |
| Overlap gate treats stack descendants as collisions | `ops/scripts/pr_overlap_check.py` | #1502/#1503 deadlock |
| Waiver path exists in gate text but cannot be exercised by a CTO | `pr_overlap_check.py:783`, auto-mode classifier | refused as Undermining Oversight |
| Fast-forward judged as forced by branch name | the force-push classifier behind the "Autonomy Surface Profile never waives force-push" refusal | #1505 |
| Auditor has no write path to lane branches and no messaging | MODE.yaml auditor role; Q14 in AGENTS.md | 6 manual relays |
| Brief delivery to an existing pool session | `ops/autonomy/cto_mode.py` (`launch-spec` only) | P1-B/P1-D idle 50 min |
| A verdict needs Analyze, which does not run on stacked (non-main-base) PRs | Core Analyze trigger, `audit_verdict.py` | #1503/#1504 could not be verdicted while stacked |
| Generated digest manifests make every PEC lane conflict | `environment/program-execution/**/MANIFEST.*`, `generate_manifest.py` | all of wave 2 forced into one chain |
| The direct tick line is refused by the binding gate | `cto_campaign.py tick` vs the binding gate | #1487, wrapper `checkin.sh` |

## Proposed changes, ranked by leverage

1. **Durable CTO wake.**
   - MODE.yaml `cto_wakeup` should require a recurring `create_trigger`, with a cron
     schedule bound to the CTO session, instead of one-shot `send_later` chains.
   - The master's watchdog should page any CTO whose last tick is more than 30 min
     old.
   - Files: `governance/cto-mode/MODE.yaml`, `commands/lcto.md`, `commands/lcto-pec.md`.
2. **Overlap gate excludes descendants (lane G-OVL).**
   - Walk `base.ref` through open PR heads, name each excluded PR, and fail closed on
     an undeterminable chain.
   - File: `ops/scripts/pr_overlap_check.py`, plus tests.
3. **Auditor write path.**
   - Judge fast-forward by `git merge-base --is-ancestor <remote> <local>`, not by
     branch name or command prose (#1505).
   - Or give the auditor a sanctioned `audit-commit` operation that lands only its
     declared `_audit.py` paths.
   - Files: the force-push classifier under `ops/autonomy/`; `AGENTS.md` Q14 (append).
4. **Manifests out of the conflict path.**
   - Either attribute the digest manifests `merge=l9-generated` and regenerate them
     at merge time, as `GENERATED_PATH_PREFIXES` does elsewhere, or have CI
     regenerate them.
   - Lanes then need not stack.
   - Files: `.gitattributes`, `ops/scripts/sync_generated_artifacts.py`.
5. **Re-ASSIGN with an embedded brief.**
   - `cto_mode.py assign-spec --session <id> --brief <file>` should render the brief
     inline, as launch-spec does.
   - File: `ops/autonomy/cto_mode.py`.
6. **Child-status tick.**
   - `cto_campaign.py tick` should also list each pool session's
     `post_turn_summary.needs_action`, so a blocked child is visible at every
     check-in.
   - File: `ops/autonomy/cto_campaign.py`.
7. **File-scope versus authorized remediation.**
   - A recorded audit FAIL plus a CTO answer naming the files should admit them to
     the open PR without forcing `make pr`.
   - Files: the ADR-0052 file-scope gate; `docs/adr/` (new dated ADR).
8. **Verdict on stacked PRs.**
   - Either run Analyze on PRs whose base is another open PR, or let the verdict cite
     Analyze from a main-based synthetic merge.
   - Files: the Core workflow; `ops/autonomy/audit_verdict.py`.

## /lcto versus /lcto-pec

- This campaign ran /lcto with Claude builder lanes only (HX3), and built /lcto-pec
  itself (#1478, P0). No PEC/DeepSeek worker ran here, so the PEC worker experience
  (container runner #1491 in use, mediated writes, the declared allow-list) is
  UNKNOWN from this session.
- **Should converge:**
  - check-in and wake (one durable mechanism);
  - the audit protocol and verdict format;
  - ledger discipline (PATCH_LEDGER rows mapped to lanes);
  - overlap and stacking rules;
  - brief delivery.
- **Should stay separate:**
  - worker identity and authority (PEC workers must never write gates; HX3);
  - the write mediation (P1-B) and command ceiling (P1-F), which exist only because
    PEC workers are not trusted the way Claude builders are;
  - container lifecycle.

## Unresolved findings kept

- **#1502:** the ceiling hardening fix is unpublished; its audit FAIL stands at
  2bcb1992.
- **#1503:** re-audit pending; GitGuardian 40799230 awaits owner dismissal (the
  builder's confirmation is in issuecomment-7401949082).
- **Reserved ADR numbers never reach workers** (Codex thread 4795626315 on #1504).
  Fan-in refuses collisions, so this is a usability gap, not a safety one. It is
  assigned as lane P1-D2.
- **The auditor's judgement items on #1503** are relayed but not verified fixed: the
  generator misses writes to gitignored paths, and the source checkout is trusted on
  its origin URL.
- **A5 process-ancestry fix (#1507):** merged into the #1503 branch, but its re-audit
  is UNKNOWN.
