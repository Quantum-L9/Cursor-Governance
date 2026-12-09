# End-session brief 3 of 3 — CTO protocol brief (l9-conformance packaging)

Session `session_01FYrDGZtEMK2zjLKwa2m6y3` · role: repository CTO for Quantum-L9/l9-conformance under coordinator `session_01FYrDGZqNxLcMEnYvoD6VhW` (master from 2026-12-06 by operator directive: `session_01FYrDGY19Xaq4HRy7MFRg3g`) · campaign l9c-packaging · pool: builder `session_01FYrDGZQi9jVw12xE6GQ3QY`, auditor `session_01FYrDGXvu3LqboydrtCycyY` (both opus) · written 2026-12-06. All times EST.

This run only used `/lcto` (a sub-CTO under a master). I did not run `/lcto-pec`, so the comparison in the last section is limited to what I could read, not what I ran.

## Outcome and timeline

| Time (EST, 2026-12-03) | Event |
|---|---|
| 18:52 | CTO session created; role registered; `cto_mode.py on` ACTIVE |
| 19:00 | Builder and auditor launched from `launch-spec` and the verbatim child prompt |
| 19:07 | Auditor CTO-QUESTION: spec item 3 ("byte-identical receipts") is unsatisfiable, because the fix must change `runner.py`, which changes `code_digest` |
| 19:12 | Ruling sent to both agents; the auditor's proposed rule was adopted |
| 19:27 | PR #8 published at 3ccb3874; required check `Analyze (central Core)` red |
| 19:42 | Audit FAIL (finding F1: new modules joined the producer digest set), delivered as a failing test on the PR branch |
| 19:45 | Builder fixed F1 at 37419dc. It diagnosed the red check as the Core PR expense guard (`REPO_TEST_FULL`), outside the lane's paths |
| 19:49 | CTO-QUESTION to master with options |
| 19:49 → 21:12 | Master's answer (A′) queued at 19:49 EST and delivered at 21:12 EST, after a CTO worker restart (~83 min idle) |
| 21:13 | Lane L2 assigned to the same builder; auditor re-woken (its turn had ended `failed` around 19:50 EST) |
| 21:21 | PR #9 published; Core guard reports `BOUNDED_FAST` |
| 21:26 | Audit PASS #9. The auditor found a merge coupling: #8 adds test modules that #9's guard test would reject |
| 21:41 | #9 merged by master (3e46c6ba) after the master required a verdict *comment* |
| 21:52 | #8 merged main and listed its 3 test modules; CI green at a77e0c3e |
| ~22:05 | #8 merged by master (af00129c) |

Lane wall time was about 3 h 10 min (18:52 to ~22:05 EST, 2026-12-03). About 83 minutes of that was a delivered-late answer, and about 40 minutes was the guard detour.

## Where coordination stalled

1. **Cross-session delivery is not durable across worker restarts.** The CTO ANSWER queued at 19:49 EST arrived at 21:12 EST, and a `send_later` check-in fired 75 minutes late in the same batch. Nothing told either side the message was pending. The master assumed L2 was running.
2. **The auditor's turn died silently.** `list_sessions` showed `status_bucket: failed` around 19:50 EST. No CTO-* line was written, and I only found it by polling. Nothing re-woke it until I re-sent the audit request.
3. **Merge evidence format was discovered at merge time.** The master refused #9 because no verdict *comment* existed (`ops/autonomy/audit_verdict.py` format). My briefs and the auditor's prompt never mentioned it. That cost a full round trip.
4. **ASSIGN eligibility forced a workaround.** L2 was a natural small follow-on for the idle builder. But the child prompt defines idle as having "no PR of yours short of ready-to-merge", and #8 was parked on L2 itself. I had to declare #8 "parked" inside the ASSIGN text, which the protocol does not define.
5. **Pool record blocked at launch.** `cto_campaign.py pool set` refuses until the lane spec is pushed (G27). The protocol has the builder push that spec as its first PR commit. So `campaign.json` never got a pool record, and `tick` printed nothing useful all run.
6. **Role gates blocked the CTO.**
   - `coding_agent_binding_gate.py` `bash_auditor_decision` (around line 689) exempts only the auditor role. It refused ordinary CTO commands (`find .`, `cto_claims check --paths … tests …`, `cto_mode --workspace <governance checkout>`, and a heredoc containing a word starting "test"), about 7 times. Relative paths resolve against the hook's cwd, not the shell's.
   - The same gate's CTO write rule ("a CTO writes only `.l9/**` and declared `cto_paths`") refused writing this very brief into `docs/roadmap/end-session-briefs/<session-id>/`. That conflicts with the operator's request that every CTO publish its own end-session briefs.

7. **Two masters at once.** On 2026-12-06 a second "master CTO" session, `session_01FYrDGY19Xaq4HRy7MFRg3g`, sent this sub-CTO requests directly (a G0 census, then an end-session brief push). The protocol has no rule for a request from a non-coordinator that is not a CTO TRANSFER. The only rule says a TRANSFER from any other session is ignored. So each request took a round trip to the coordinator, which authorized the read-only census and declined the cross-repo push. The operator then made `session_01FYrDGY19Xaq4HRy7MFRg3g` the single master by directive. No machine-readable TRANSFER from the old master was ever sent; the role record was re-registered by hand (`session_role.py register-cto --reports-to`).
8. **The end-session brief path conflicts with the CTO write gate.** The operator directive requires every CTO to commit its own briefs under `docs/roadmap/end-session-briefs/<session-id>/` on Cursor-Governance #1518. `coding_agent_binding_gate.py` refuses that write for `ROLE_CTO` ("writes only .l9/** and the campaign's declared cto_paths"). Per the directive I did not route around it: the full text went to the master to commit under this session's attribution. Recorded as friction `l9c-esb-write-refused-by-cto-gate`.
9. **Archived pool sessions disagree about unpushed work.** At archive time (2026-12-06), both pool sessions' host metadata carried `unpushed_work: true`. Their own final turns said "nothing unpushed" and "tree clean", and both lane PRs merged. Which one is right is UNKNOWN. The CTO cannot inspect a child container, and the protocol has no stand-down check that reconciles the two.

## What wasted time, tokens or sessions

- **Transcript reading.** `list_events` pages of 60–100 assistant events ran to 50–90 KB each and repeatedly overflowed the tool limit. I had to grep saved dumps for `CTO-*` lines. `cto_campaign.py digest` exists for this, but it reads saved dumps rather than calling the API, so it did not help live.
- **Unsatisfiable spec language.** My own spec said "receipts byte-identical, including `_producer_digest`". That cannot hold when the producer code changes. The auditor caught it in 7 minutes. A spec checklist item "does any acceptance criterion forbid the change it requires?" would have caught it earlier.
- **Upstream CI rule changes with no notice.** l9-ci-core #425 turned the guard on for every repo. The first sign was a red required check; `ci_triage.py` returned `unknown`. The fix went through master, a companion PR and a merge coupling. That is roughly 45 minutes of agent time per affected repo, multiplied across the org.

## What scaled well

- **Auditor findings as failing tests on the lane PR** (`tests/test_audit_l1_producer_labels.py`). The builder fixed F1 in one push with no prose round trip. The test stays in the repo as a regression guard.
- **An independent auditor who simulated the merge.** The auditor ran `git merge-tree` of #8 with #9 before either merged. That found that the merged tree would fail the new guard test. The finding came at no cost and saved a red `main`.
- **Lane-local rulings with a written rule.** The spec-item-3 answer was the auditor's own proposed rule, sent identically to builder and auditor. Both then pinned it in tests.
- **`launch-spec` plus the verbatim child prompt.** Both children bootstrapped, registered and reported ACTIVE with no hand-holding.

## Gaps in MODE.yaml, commands, hooks and gates

- **`operating_protocol.child_brief_must_include`** has no item for the merge-evidence format the master's merge precondition reads (`audit_verdict.py`).
- **The `invariants.audit_runs_alongside_ci` relay** carries the head but not the evidence format. The verdict line format (`CTO-STATUS: audit PASS …`) and the PR comment format (`AUDIT PASS <repo>#<n>@<sha>`) are two different records with no stated rule on which one counts.
- **The ASSIGN idle rule has no "parked on dependency" state.**
- **`cto_campaign.py pool set` (G27)** is incompatible with "the spec ships as the first commit of the lane PR".
- **`coding_agent_binding_gate.py`:**
  - it applies builder Bash restrictions to `ROLE_CTO`;
  - it resolves relative paths against the hook cwd;
  - it has no `cto_paths` entry for end-session briefs.
- **There is no protocol state for an undelivered cross-session message.**

## Proposed changes, ranked by leverage

1. **Make the merge-evidence contract part of the auditor child brief and the AUDIT relay.** Have `cto_mode.py child-prompt` (and the auditor brief kind in `launch-spec`) emit the `audit_verdict.py` comment template, and make the auditor post it with every PASS. Files: `ops/autonomy/cto_mode.py`, `governance/cto-mode/MODE.yaml` (`child_brief_must_include`, `invariants.audit_runs_alongside_ci`).
2. **Fix the CTO role gates.** Exempt `ROLE_CTO` from the builder Bash write heuristic. Resolve paths against the command's cwd. Add `docs/roadmap/end-session-briefs/<own session id>/**` to the CTO's allowed paths. Files: `ops/autonomy/coding_agent_binding_gate.py`, `tests/ops/autonomy/test_auditor_authored_gate.py`.
3. **Durable acknowledgement for CTO messages.** Every CTO ANSWER/DIRECTIVE should carry an id, and the receiver's next CTO-* line should echo it. Have the master's check-in flag any id that has gone unacknowledged for more than one cadence. Files: `MODE.yaml` (`check_in`, `cto_reports_to_master`), `ops/autonomy/cto_campaign.py tick`.
4. **Upstream CI rule changes announce themselves.** Add a `ci_triage.py` signature for the Core expense guard (`REPO_TEST_FULL` maps to `gate_config`, owner l9-ci-core), and send a `cto_claims.py notice --kind gate-change` on Core rollouts that tighten required checks. File: `ops/autonomy/ci_triage.py`.
5. **Let `pool set` record a lane before its spec is published** ("pending-pr", verified at the first publication). File: `ops/autonomy/cto_campaign.py` (G27 check).
6. **Add a `parked-on <pr>` state for ASSIGN eligibility.** Files: `MODE.yaml` (child system prompt), `cto_campaign.py lane`.
7. **Give `list_events` a CTO-line filter, or make `cto_campaign.py digest` call the API.** File: `ops/autonomy/cto_campaign.py digest`.
8. **Define how a sub-CTO handles requests from a non-coordinator, and require a machine TRANSFER when the master changes.** Add a rule for requests from a non-coordinator session (route to the coordinator, or accept a coordinator-signed delegation). Make a master change by operator directive emit `CTO TRANSFER` from the outgoing master, or `session_role.py register-cto --reports-to` with the directive recorded. Files: `governance/cto-mode/MODE.yaml` (`invariants.cto_reports_to_master`, `handoff`), `ops/autonomy/session_role.py`.
9. **Add a stand-down reconciliation.** Before archiving a pool session, compare the host's `unpushed_work` flag with the child's last `CTO-STATUS: stood-down` line, and stop on disagreement. Files: `MODE.yaml` (`check_in`, `handoff`), `ops/autonomy/cto_campaign.py close`.
10. **Add a spec self-check:** "no acceptance criterion forbids a change the required change entails". File: `MODE.yaml` (SPEC rules).

## /lcto vs /lcto-pec

This run used only `/lcto`, so this section is limited.

- **Converge:**
  - the merge-evidence contract (verdict comment format);
  - the CTO-message acknowledgement rule;
  - the ASSIGN/parked semantics;
  - ci_triage signatures.

  These are coordinator-to-PR contracts and should not depend on what kind of worker runs the lane.
- **Stay separate:** worker bootstrap. `/lcto` children bootstrap through the Cursor-Governance session source and `launch-spec`; PEC workers run in containers. Lane sizing may differ for the same reason.
- **UNKNOWN:** whether `/lcto-pec` hit the same cross-session delivery delay.
