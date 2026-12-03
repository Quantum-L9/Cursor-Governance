# CTO swarm operations brief: Website-Bot and SEO-Bot, Campaign 9

CTO session `session_01X2K62HFQRsA8xiS9Sp3fsP`, 2026-12-01. Pool: four coding agents and one audit agent, the operator's cap. One CTO, no master CTO.

## How the swarm ran

| Agent                   | Session                            | Lanes                    |
| ----------------------- | ---------------------------------- | ------------------------ |
| Design                  | `session_01X2K62GZXaUPvwXez5pRMTJ` | DES-1                    |
| Repair                  | `session_01X2K62GbvwR41idFroEpqzG` | LIVE-F-1 to 13           |
| Cost                    | `session_01X2K62Jm5ujpn2SHyAadsEQ` | COST-1, VQA-1, VQA-2     |
| Screenshots and harness | `session_01X2K62KCxPy7WE2xwj2F29E` | VIS-1, LIVE-H, LIVE-F-14 |
| Audit 1 (archived)      | `session_01X2K62Jm6Qdy2yuQ4v2V1Th` | AUD-1, per pull request  |
| Audit 2                 | `session_01X2K62JdguwGBGkXQPwjZkn` | AUD-2, code scope        |

## What went wrong, in order of cost

1. **Run, fail, fix, run again.** For six live runs the CTO treated each failure as a single defect: assign, audit, merge, rebuild the SEO-Bot image, rerun. Each cycle took 30 to 60 minutes and found one thing. The operator stopped it twice ("your workflow is taking way too long", "I'll never have a working website"). A code-scope audit then found nineteen findings and the shared cause in twenty minutes. The CTO had the evidence for that pattern after run 4 and did not act on it.
2. **Waiting on merges to test.** The CTO held live runs until a fix merged. Replaying saved content through main plus the unmerged branches tested the same stages at once and caught a regression before merge. This should have been the default from run 3.
3. **Reading agents cost the CTO its own context.** `list_events` with a small limit returns raw tool-call JSON inline; with a kinds filter it can return an empty page. The CTO lost context to this several times and once missed a blocker for two hours by reading only agents with open pull requests.
4. **A wind-down order did not stop a busy agent.** One agent kept working its queue for forty minutes after "wind down now", and ended with an unpushed commit. A queued message is read only between tool calls and competes with earlier queued directives.
5. **Replays cost money the CTO said they would not.** A stage-version bump in the unmerged branch forced paid content generation on resume. Four replays cost about 1.70 USD against an expectation of zero.
6. **Check-in cadence.** Ten-minute check-ins, as the operator asked, each cost a full context read of the pool. With five agents most of the CTO's output went to status.

7. **Two lanes edited the same component files.** The CTO assigned template tests to the repair lane while the design lane was already fixing the same two components. Both agents report about 20 minutes lost and one question round. The CTO did not check a new lane's files against open pull requests.
8. **Questions that crossed bots went unanswered.** Four agents ended with open questions on the shared contract package or on which bot owns a rule (the D1 selector, the D2 exemption, a nav-label field, proof satisfiability, forbidden claims). The CTO answered status faster than it answered decisions. Each unanswered question became a partial pull request.
9. **Priorities changed under one agent three times** in forty minutes while the evidence it needed (the per-evaluation judge report from a live run) sat in the CTO's container and was never sent.
10. **Evidence stayed in the CTO's container.** The audit agent and two coding agents each say a committed replay output and the site-quality report from runs 7 and 8 would have settled questions they had to leave as inference.
11. **No budget horizon.** The repair agent says that knowing the session might end would have changed the order of its work so the self-contained items finished first.

## What worked

- The audit agent on the PR-audit projection, pointed at a code scope with the failure history as evidence, incremental findings, and "construct a legitimate input that trips the rule".
- Posting findings as one issue and assigning by finding id.
- An independent audit before every merge: it reversed two CTO rulings and found a defect in a fix.
- An ASSIGN that carried the failure history and a head revision per pull request; the audit agent and the harness agent both call this out.
- Republishing a branch with clean history instead of an ignore file when a secret scanner flagged a made-up test key.

## Proposed protocol amendments

1. **Second failure rule.** When two consecutive runs of the same pipeline fail in different places, the CTO stops running and commissions a code-scope failure-anticipation audit before the next run.
2. **Replay before merge.** Where a pipeline keeps resumable state, integration of an unmerged stack is tested by replaying saved state, and the CTO states the expected cost first.
3. **A read tool for the CTO.** `cto_campaign.py` should return each agent's last `CTO-` lines only. Until then the protocol should say: request the full page, never a small limit.
4. **A stop that stops.** Wind-down is interrupt, then one directive: push, report unpushed work, end. Agents treat it as pre-empting any queued assignment.
5. **Audit role in `launch-spec`.** Roles are coding-agent and cto. The audit agent was launched as a coding agent with a read-only brief. A read-only audit role bound to the audit projection would make this one flag.
6. **Check-in output budget.** A check-in reports only changes since the last one.
7. **File ownership check at assignment.** Before an ASSIGN, the CTO lists the lane's files and checks them against every open pull request; the ASSIGN names the owner of any shared file and the base branch for stacked work.
8. **Decisions before status.** An open `CTO-QUESTION` on a contract, a gate or cross-repository ownership is answered within one round trip, ahead of any status report. The ASSIGN marks which findings cross repositories so they arrive with a decision.
9. **Evidence travels with the lane.** Run artifacts an agent needs are committed or attached to the issue before the lane is assigned, not described.
10. **Code-scope audit template.** The audit agent used the PR-audit method without its bundle steps; it asks for a census template for code scope: each rule, each producer field, each repair path.
11. **State the horizon.** When a session may end early, the ASSIGN says so and orders self-contained work first.
