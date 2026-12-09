# Campaign packs, 2026-12-09: four deferred repositories

The master CTO (session `session_01X2K62LK1ZCrB8z9G62ncGo`) compiled these packs on 2026-12-08. The operator launches them on 2026-12-09 to catch these repositories up with the campaigns already running.

## What deferral means here

These packs being deferred blocks none of the four running campaigns. Those campaigns are:

- the conformance-auditor CTO;
- the CG CTO (ci-core-analyze-01 and the CI-LAT lanes);
- the Memory CTO (memory-12-07-26);
- the Foundation lane, made up of operator-launched `.github` sessions.

A running campaign that needs something from one of these repositories routes it through the master. The master hands it to the current owner listed below. It never waits for a pack.

| Pack | Repository | Current owner today | What the pack adds |
|---|---|---|---|
| [l9-ci-core](l9-ci-core/CAMPAIGN.md) | Quantum-L9/l9-ci-core | /lcto-pec CTO `session_01X2K62Gho9iFTjPiWxZt15v` (queued lanes) and CG CTO (in-flight lanes until merged) | Economics and verification-efficiency program (operator doc 01, tracks A and D); verification-truth items (doc 02, §3) not already laned |
| [l9-ci-sdk](l9-ci-sdk/CAMPAIGN.md) | Quantum-L9/l9-ci-sdk | /lcto-pec CTO (census and needed lanes only) | Frozen SDK 2.x release qualification and constellation contract closure (doc 01, track B1) |
| [l9-meta-injector](l9-meta-injector/CAMPAIGN.md) | Quantum-L9/l9-meta-injector | none | Release qualification of the Meta half of the Meta→Topology pair (doc 04) |
| [l9-constellation-topology](l9-constellation-topology/CAMPAIGN.md) | Quantum-L9/l9-constellation-topology | none | Release qualification of the Topology half and the read-only advisory pilot (doc 04) |

**Operator scope note (2026-12-08):**
- Meta Injector and Topology are out of scope for the running campaigns.
- The broad `l9-ci-sdk` and `l9-ci-core` programs are deferred.

These packs hold that work until the operator launches it.

## Source inputs

The operator supplied these documents in the 2026-12-08 session (not committed):
- `01-ci-constellation-next-strategic-evolution.md`
- `02-upstream-first-failure-remediation-strategy.md`
- `04-sdk-core-controlled-operational-use.md`
- `05-foundation-pr-audit-december-7-2026.md`

That session's census, using git and REST, is recorded in each pack under "Baseline". Re-verify every coordinate at launch. The baseline is evidence from 2026-12-08, not current truth.

## How to launch one pack

1. The master CTO, in /lcto mode, runs:
   ```
   "$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" launch-spec --role cto --cto-session <master session id> --lane-repo <repo> --model claude-opus-5-5
   ```
   Add `--mode lcto-pec` for DeepSeek container workers.
2. Call `create_session` with the printed fields unchanged.
3. Make the first message "Your campaign pack is `docs/campaigns/12-09-26/<repo>/CAMPAIGN.md` on Cursor-Governance main. Read it, then register and turn on mode".

A pack grants no permission. Merges, releases, secrets, admin settings, C1 and deploys stay operator-reserved.
