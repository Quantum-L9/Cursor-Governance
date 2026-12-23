<!-- L9_META
schema: 1
parent: l9-pr-audit
layer: reference
role: finding-threads
version: 1.0.0
status: active
-->

# Finding threads: how the audit reports to the PR

Operator decision, 2026-12-18. Each finding from the audit becomes one review thread on the
PR it concerns. It opens with the finding's P rating and sits on the exact failing line. This
is the audit's only write to GitHub. The skill posts no verdict comment, writes no PR body
text and opens no PR. The ZIP is delivered only when an operator invokes the skill
(`finalize --deliver PATH`).

The threads drive the merge process:
- **Merge gate:** `ops/autonomy/pr_board.py` refuses a merge while any review thread is
  unresolved.
- **Repair work item:** `l9-pr-remediation` replies to every thread and resolves it.
- **Merge policy per P level:** set in `l9-pr-remediation`, not here.

The code is `scripts/finding_threads.py`. After a lane's file passes
`run_audit.py finalize --check --lane`, `run_audit.py post-lane` calls `plan_lane` and posts
that lane's findings. It writes `runs/threads/<lane>.plan.json` and
`runs/threads/<lane>.posted.json`. `run_audit.py finalize` / `close` then call `plan` on the
assembled `audit.json` and post any finding that still lacks an open thread, writing
`runs/threads/plan.json` and `runs/threads/posted.json`. Both documents follow
`schemas/finding-threads.schema.json`.

`run_audit.py status --run-dir RUN` reads these receipts and names the next step the run
owes. It exits 0 only when `runs/threads/posted.json` is complete for an assembled
`audit.json`; a lane whose receipt is missing or holds `NOT_POSTED` / `ERROR` is owed
`post-lane` again. A plan is not a post: only `--no-post` (or `L9_PR_AUDIT_NO_POST=1`) makes
`status` accept a plan in place of a receipt.

## P rating

| P | Finding |
|---|---|
| `P0` | merge-blocking after script reproduction (and, at close, after reconcile) |
| `P1` | not blocking; severity Critical or High |
| `P2` | not blocking; severity Medium or Low |

The table is `p_rating` in `scripts/finding_threads.py`. Change it there and nowhere else.

## The comment

```
### P0 · F-2206-1 · merge-blocking
**<impact>**  (<class>, <severity>, confidence <c>)

**Expected:** …
**Observed:** …
**Evidence:** each location linked at the audited head, with the fact it proves
**Fix when:** <behavioral closure condition>
**Proves the fix:** <closing validation>

<!-- l9-pr-audit:finding id=F-2206-1 p=P0 head=<sha> audit=<audit id> [recurrence=<n>] -->
```

The hidden marker is the stable key. Remediation, and the next audit, match a thread to its
finding by the marker's `id`. Each body ends with the Claude Code footer.

`parse_finding_body` in `scripts/finding_threads.py` reads a body back into its fields, and is
the only reader: remediation's `ingest_signals.py` calls it and keeps no copy of the format.

## Where a thread goes

1. **A line in the diff.** The first evidence location of the finding whose line is inside
   the PR's diff hunks gets a line comment there (`side: RIGHT`, `commit_id` set to the
   audited head).
2. **A file in the diff.** Otherwise the comment goes on the first implementation surface,
   or evidence file, that the PR changes.
3. **No file in the diff.** Otherwise the comment goes on the PR's first changed file, and its
   body names the real location ("Location outside this diff: …").

A finding repeats on every affected PR whose diff holds its exact line. Otherwise it is posted
once, on the first such PR in the judgment's `merge_order`. A stacked child that only touches
the same file does not repeat its parent's finding.

Two lanes can report one defect. `post-lane` posts nothing and exits 5 when a finding cites the
exact `path:line` of a finding another lane already posted, and names the pair. The parent reads
both: one defect, drop the finding from this lane's file; two defects, run it again with
`--distinct <finding id>`.

- Only a finding this run put on its PR holds another. A receipt row in state `ERROR` or
  `NOT_POSTED` holds nothing, and neither does an `ALREADY_OPEN` thread the run did not write:
  it may be another audit's finding under the same id.
- A lane that has posted nothing is not read, so a lane file still being written or repaired
  stops no other lane. When the unreadable file belongs to a lane that has posted, a duplicate
  cannot be ruled out: `post-lane` names the file, posts nothing and exits 5.
- `close` holds the same findings. It posts the rest, records each held one as `NOT_POSTED` with
  the pair it belongs to, and exits 3 until the parent drops it or marks it distinct. The mark
  is kept in `runs/threads/<lane>.distinct.json`.

## Re-audits

| The PR already has… | The audit… |
|---|---|
| an unresolved thread for the finding | posts nothing (`ALREADY_OPEN`) |
| a resolved thread, and the finding reproduces | posts a new thread marked `recurrence=<n>` that links the resolved one (`RECURRENCE_POSTED`) |
| a thread for a finding this audit no longer reports | leaves it alone |

`ALREADY_OPEN` goes by the finding id alone, and ids restart in every audit, so the thread may
be another audit's. Only a comment this run wrote is the run's own: its receipt row keeps the
state it was created with (`POSTED`, `RECURRENCE_POSTED`) when the finding is posted again, and
`verify` leaves out only those comments. A post names every open thread that the run did not
write.

The run's own thread is left out only while it agrees with the audit. When a lane drops the
finding, moves it to another PR, or gives its id to another defect after posting it, its open
thread is a difference: `verify` names it and READY is withheld until someone resolves the thread
or the finding is restored. After a resolve, the next post opens a thread for the new defect.

The receipt keeps what a posted finding said as three digests: its title, expected and observed
text, without case, spacing and punctuation. The thread still stands for the finding while at
least one of the three is unchanged, so a rewording keeps it, and so does a downgrade: severity,
class, blocking and evidence are not part of the identity. When all three changed, it is another
defect. A receipt without the digests goes by the finding id alone.

The shared review routes (`ops/scripts/lib/pr_thread_routes.py`) never construct an
unresolve call, so a recurrence is a new thread rather than a reopened one.

## Safety

- Just before writing, the audit reads each PR's live head. On a PR whose head moved off the
  audited head, nothing is posted, and the receipt records `NOT_POSTED: head moved`.
- The transport is REST only through `gh api`. It reads with `GET pulls/{n}`,
  `GET pulls/{n}/comments` and `GET pulls/{n}/ccr/review_threads`, and writes only with
  `POST pulls/{n}/comments`. It makes no GraphQL call and no resolve, unresolve, approve or
  merge call.
- A failed post is recorded per finding (`ERROR`), and `post-lane` or `finalize` exits 3. The
  audit itself stays valid.
- The receipt is written before the first comment and after each one, so a post that dies keeps
  the comments it made and `status` still owes it. Each comment carries a hidden random id
  (`<!-- l9-pr-audit:attempt … -->`) that the receipt holds before the comment is sent. After a
  timeout or a failed call the threads are read again, now and at the next post, and the comment
  with that id is the run's own. No other thread is ever claimed that way.
- One process at a time posts to a receipt (`.<receipt>.lock` beside it). When the lane and the
  parent post the same lane at once, the second waits and finds the first one's threads. A
  receipt that cannot be read stops the command, which names the file and what to run.
- A comment holds no path of the auditing machine. The lane check refuses one in a lane
  finding, and the assembler refuses one in a parent finding of `judgment.json`. The
  "Independently reproduced" line gives the command with each local path cut to its file name
  (`python -m pytest …`), in a search path, a glued flag, `~/` or a `file://` URL too; a system
  file such as `/etc/passwd` stays readable. A `run_tests.py` record is named (`audit test record <tree>/<key>`),
  never linked.
- `--no-post`, or the variable `L9_PR_AUDIT_NO_POST=1` for test harnesses, writes the plan and
  posts nothing. `post-lane` honors the same flags.
