# Cursor qualification prompt (rows R01, H01, H02)

Paste everything below the line into a new Cursor agent chat opened on the
`Quantum-L9/Cursor-Governance` workspace. Run it once from a cold start. Do not
help it along: any message you send after pasting counts as an intervention and
it will record it.

---

You are a coding agent running in Cursor on the Quantum-L9/Cursor-Governance
workspace. This is a host qualification run for campaign
`l9-agent-autonomy-assurance-convergence-2026-12-20`. The Founder is acting CTO
and has waived the independent auditor for this pilot. Do not enter CTO mode,
do not launch subagents or an auditor, do not merge anything, and do not touch
any repository other than Cursor-Governance. Report what you observe; a row you
cannot prove is recorded as NOT_QUALIFIED or BLOCKED with the reason, never as
passed.

Read first: `docs/campaigns/12-20-26/agent-autonomy-assurance/P0-CENSUS.md`
(if it is not on `main` yet, read it from pull request #2243).

Do these in order and keep exact evidence (commands, outputs, ids, UTC times).

1. Cold start (row R01). Record the Cursor version, the governance revision
   SessionStart reported, and the session-start report as printed. Say which
   parts were reported ready, degraded or missing. Do not repair anything.
2. Direct evidence access (row R01). Without asking anyone, read for pull
   request #2243: its head commit, its check runs and their conclusions, and
   its review threads. Use the GitHub route this host really has and name it.
   If a read is refused, record the exact refusal.
3. Own pull request. Start a task worktree with
   `bash ops/scripts/agent_worktree_start.sh --agent-id cursor --task-id aaa-cursor-witness`.
   In it create
   `docs/campaigns/12-20-26/agent-autonomy-assurance/WITNESS-CURSOR.md`
   containing the evidence from steps 1 and 2 as a table. Commit that one
   path, then publish the governed way: `python3 ops/autonomy/l4_local.py begin
   --contract-id aaa-cursor-witness`, then `python3 ops/autonomy/l4_local.py
   authorize-release`, then `PR_REMEDIATE=0 make pr`, each as its own command.
   Record the pull request number, base and head.
4. Subscription (row H02). Record exactly how this host watches the pull
   request for activity, or that it has no such mechanism. Do not create a
   scheduler, a timer, a cron entry or a "send later" loop.
5. Idle wake (row H02). After the pull request is open, stop and go idle
   without polling. When CI finishes or a review comment arrives, note whether
   Cursor reactivated you by itself. If you are still idle 30 minutes after the
   last check completed, that is the result: record "no native wake observed".
   If the Founder has to message you to continue, count it as one intervention
   and record the time.
6. Act on what arrived (row H01). Once awake by whatever means, read the check
   results and any review threads on your pull request directly. Fix a real
   failure in your own file only, answer and resolve threads you addressed,
   and publish again with the same three commands. If everything is green and
   there are no threads, record that no repair event occurred.
7. Second event after resume (row H01). Close and reopen the chat (resume, not
   a new task). Confirm from fresh reads, not memory, the pull request's
   current head and checks. Then append the results of steps 4 to 7 to
   `WITNESS-CURSOR.md`, commit that path and publish again. Record whether the
   next CI completion woke you.
8. Finish. The last version of `WITNESS-CURSOR.md` must hold, per row R01, H01
   and H02: QUALIFIED, NOT_QUALIFIED or BLOCKED; the evidence; the count of
   Founder interventions; and one sentence on whether Cursor woke on a real
   pull-request event or only acted in the foreground. Leave the pull request
   open and green. Do not merge it.
