# End-session brief 3 of 3 — CTO protocol brief (master CTO)

Session `session_01FYrDGZqNxLcMEnYvoD6VhW` · role: master CTO (`/lcto`, "CTO PEC") over three CTO sessions:

- compiler, sce: `session_01FYrDGYZTUf6LSngA5vvPMv`
- PEC hardening, Cursor-Governance: `session_01FYrDGZjJbJujMWivKHEk5R`
- l9-conformance packaging: `session_01FYrDGZtEMK2zjLKwa2m6y3`

The run covered 2026-12-03 to 2026-12-06. Every claim below cites this run.

## What the run produced

| Repository | Merged by the master | How |
|---|---|---|
| Cursor-Governance | #1490 #1454 #1478 #1488 #1453 #1455 #1486 #1491 #1501 | `stack_safe_merge.py --queue`, owner request "setup a 10 pr merge que" |
| l9-semantic-compiler-engine | #79 #81 #83 #85 #86 #87 #88 | `stack_safe_merge.py --run` on the merge bar |
| l9-conformance | #9 #8 | `stack_safe_merge.py --run` on the merge bar |

v3.47.0 reached DOWNSTREAM_USABLE (AC-03) after #88. Still open at handoff:

- CG stack #1502 → #1503 → #1504 → #1506 → #1507;
- sce #89, #90 and #91;
- the unlaunched .github + l9-state seam CTO.

## Where coordination failed or stalled

1. **Wakeups do not survive usage limits.** This was the largest loss.
   - Both child CTOs hit the 5-hour limit at about 05:50Z on 2026-12-04. Nothing woke them at the 07:00Z reset.
   - The master's own `send_later` check-in, due at 06:07Z, arrived at 12:52Z. The master's chain then lapsed from 13:10Z on 12-04 until 21:31Z on 12-06.
   - Roughly 7 h were lost the first time and about 2 days the second, with work ready and no blocker.
   - The protocol treats a check-in as reliable; it is not. A stalled session shows `failed` in `list_sessions`, with `status_category`. Nothing reads that field.
2. **"Ready" claims ran ahead of evidence.**
   - The compiler CTO reported audit PASS "posted" for sce #81, #83 and #85. The verdicts existed only in the auditor's transcript.
   - The master merged #81 before checking for the GitHub comment.
   - The merge bar was only enforced once the master required an `audit_verdict.py` comment readable at the exact head, from about 03:18Z. After that, no claim slipped.
3. **Heads moved faster than audits.**
   - CG #1455, #1486 and #1491 each moved head two or three times (merge-main) while their verdicts sat at old heads.
   - The PEC CTO's restart dropped the relay of #1491's new head (7b5751bd → 4daf24be) to its auditor, which cost about 40 min.
   - The seven-minute relay rule only works if the CTO's check-in chain is alive (see item 1).
4. **Owner decisions were lost on restart.** Two `AskUserQuestion` prompts were cancelled by worker restarts before the owner answered: the harness pin, and D02/C3. Only plain-text restatement in every report got answers.
5. **Owner intent was not enough for the classifier.**
   - The owner said "Approve recommendation unblock 2". `create_session` for the seam CTO was still denied ("Destructive or Unwanted Actions"), so D02, B02b and B03b stayed blocked.
   - The PEC CTO's documented `PR_OVERLAP=ignore` waiver write was denied as "Undermining Oversight".
   - Both denials were correct to obey. Both exposed a protocol gap: there is no way to bind an owner decision to the exact action it authorizes.
6. **Child briefs pointed at unreadable paths.** The PEC CTO sent P1-D and P1-B briefs as files under its own `.l9/`, which the children's containers cannot read. About 50 min were lost before the briefs were re-sent inline.
7. **A second master appeared.** Master CTO `session_01FYrDGY19Xaq4HRy7MFRg3g` (owner-started, 2026-12-05) messaged this master's sub-CTO directly. The sub-CTO correctly refused until its own coordinator authorized it. Nothing defines how two masters coexist, or how pools are handed over without `CTO TRANSFER`.

## What wasted time, tokens or sessions

- **PEC worker timeouts on large generated files.** A04c ran PEC r3, which timed out at 60 min, then r4, which ran 46 min and was refused by the mediated-write gate for byte-exact replays, goldens and zlib fixtures. A Claude lane then did it from scratch in about 1 h. About 2 h of DeepSeek compute was wasted before routing the work to the right executor. The task class (large byte-exact or generated outputs) should route to a Claude lane, or to P1-B's `write-from-git` and generators, from the start.
- **Gate false positives forced re-routing.**
  - `pr_board.py` uses the numeric `repositories/{id}` route, which the proxy refuses: every queue entry came back MERGE_PENDING until `add_repo l9-ci-core`.
  - `stack_safe_merge.py --queue` printed REFUSED for #1455, which had merged (e6b58f2a).
  - `pr_overlap_check.py` treats descendant PRs as collisions, which stalled #1502 and #1503.
  - The binding gate refused `cto_mode.py launch-spec` from the governance workspace.
- **Re-auditing after pure merges of main.** Several CG PRs went back to the auditor after a merge-main. The protocol says a pure base merge onto an audited head needs no re-audit, but `merge_precondition` and the CTOs treated a new sha as unaudited.

## What scaled well

- **The merge queue via `stack_safe_merge.py --queue`.** Nine CG PRs landed without a hand merge and with no ancestry breaks.
- **One PR per lane, with the auditor's findings as failing tests on that PR.** sce #79 went through several FAIL rounds, and each one became committed tests rather than prose. The A′ byte-coherence rule landed with its tests.
- **Bounded CTO ANSWERs with conditions.** Q1 B02a-before-A04c carried a byte-identity test. The #86 widening was limited to one constant. G-OVL replaced the waiver with a tested gate fix. These kept scope narrow while not blocking.
- **REST-only `gh api` plus `ccr/review_threads`** covered every read the master needed. No GraphQL was required.

## Gaps in `governance/cto-mode/MODE.yaml`, the commands, hooks and gates

- `check_in` has no liveness clause: nothing requires a CTO to detect and wake `failed` or `idle` children, or to re-arm after a limit reset.
- The merge bar does not name the evidence form. "Audit PASS at the same head" should be stated as "an `audit_verdict.py` comment readable on the PR at the exact head".
- There is no pure-merge exemption in `merge_precondition`, although the protocol text grants one.
- No `owner_decision` record type binds an owner's words to a specific gated action (`create_session` for a named brief, or a named waiver). The classifier therefore cannot tell owner-authorized from self-authorized.
- There is no multi-master rule: `CTO TRANSFER` exists, but there is no rule for a new master requesting work from another master's CTOs.
- Child brief delivery is unspecified. Briefs must be inline text or a committed path; a container-local file must be refused.

## Proposed changes, ranked by leverage

1. **Liveness in the check-in.** `governance/cto-mode/MODE.yaml` `check_in` should require `list_sessions children` on every tick. On `failed` or `idle` with open work, send a wake message. After any usage-limit result, schedule a `send_later` for the reported reset time plus 2 min. Enforce it in `ops/autonomy/cto_campaign.py tick`, which should print stalled children.
2. **Evidence-form merge bar.** Name the `audit_verdict.py` comment as the sole PASS evidence for every surface in `MODE.yaml` `merge_readiness`. Make `cto_campaign.py tick` print, per PR, `audit_comment_at_head: yes|no`.
3. **Owner-decision binding.** Add an owner-decision receipt, written by the host prompt hook like the §6.2.13 merge instruction, that names the action and its arguments: `create_session` with a brief digest, or a waiver id. Then both the classifier and the gates can see owner authority. This touches `CANONICAL_LAW.md` §6.2 (an append-only amendment) and the prompt hook.
4. **Gate fixes already identified:**
   - G-OVL: `pr_overlap_check.py` excludes descendants;
   - `pr_board.py` resolves workflows by repository name;
   - `stack_safe_merge.py --queue` re-reads `merged` before reporting REFUSED;
   - `merge_precondition` gets the pure-merge exemption.
5. **Executor routing by task class.** `/lcto-pec` should route tasks whose outputs are large byte-exact or generated files to `write-from-git` or declared generators (P1-B), or to a Claude lane. They should never go to a Write-only DeepSeek worker.
6. **Multi-master rule.** A sub-CTO answers another master only through its own coordinator, and pools move only by `CTO TRANSFER`. Record this in `MODE.yaml` `invariants.cto_reports_to_master`.

## `/lcto` vs `/lcto-pec`

- **Converge:**
  - the merge bar and its evidence form;
  - the check-in liveness clause;
  - owner-decision binding;
  - one PR per lane;
  - auditor findings as failing tests.

  Both modes hit the same stalls (items 1–3), and the fixes are mode-independent.
- **Stay separate:**
  - executor choice and write mediation;
  - worker timeouts and the `PATCH_LEDGER` workaround discipline.

  PEC workers cannot hold credentials or run arbitrary programs. Their failure modes are different: gate refusals and timeouts, as in A04c r3/r4. They need the mediated-effect vocabulary (P1-B), which a Claude lane does not.
- **Hybrid is the practical default.** This run used PEC for bounded code lanes and Claude lanes for auditors, gates (HX3), byte-exact artefacts and anything touching `ops/autonomy`. The protocol should make that routing explicit rather than leaving it to each CTO.
