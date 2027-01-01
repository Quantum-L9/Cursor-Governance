Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUTH-RELEASE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: c6491719fbf990f13dca20887d642e00ac0d03c87ae3aff756e8a48cf3a1bd6e

# AUTH-RELEASE: a single merge that starts a release runs on the recorded release authority

## CONTEXT
The operator approved this change on 2027-01-01. CANONICAL_LAW 6.2.25 item 9 says which merges start a release and what they need; 6.2.27 says where the approval of a public repository is recorded. This lane lets `stack_safe_merge.py --run` apply item 9 itself.

## WRITE PATHS
- `ops/autonomy/stack_safe_merge.py`, `ops/autonomy/merge_release_dispatch.py`, and `ops/autonomy/queue_train.py` only to share the same function
- read-only use of `ops/autonomy/operator_merge_instruction.py`; a small reader there only if none fits
- their tests under `tests/ops/autonomy/`
- `skills/l9-release-publication/SKILL.md` and `docs/L9_RELEASE.md`: one sentence each, if they describe the step
- `docs/campaigns/12-31-26/autonomy/lanes/AUTH-RELEASE.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/AUTH-RELEASE.md`, with the `Brief-SHA256:` line in its header.

1. Before the merge, `--run` asks the existing question (`merge_release_dispatch.would_release`) for the exact head. One function answers for `--run` and `--batch`.
2. Ordinary merges see no new step. A repository that declares no release, and a pull request that changes none of the things item 9 names (the version, its dated changelog section, `.l9/release.json`), is decided from the list of changed files alone: no engine, no extra question, no new way to fail. Derive these paths from the release declaration, do not guess them.
3. Where the merge would start a release, it goes through when authority that exists today covers this repository and version: the operator's instruction recorded by the host for this session, or the release approval recorded as the law says. No further question to anybody. No new grant format, file or store.
4. Where none covers it, the merge is refused before anything is changed. The message names the repository, the version, what was looked for, and how the authority is recorded.
5. If it cannot be determined whether such a merge starts a release, it is refused with the reason, unless the authority of point 3 covers it.
6. Bases with a merge queue, repositories with their own release receipt, and releases that existing automation starts keep their present behaviour. `after_merge` still starts the release, once.

Acceptance criteria:
- First, before code: a list in your transcript of every authority record that exists today (who writes it, where, how it is verified, whether it works while merge authority is `disabled`, whether it reaches a session that got its order from a CTO). If none reaches an ordinary release session, stop and tell me; do not invent one.
- Tests that fail on the main this branch starts from: release without authority is refused; with each kind of authority it merges without a question; another version or repository is not covered.
- Tests that pass before and after: an ordinary merge makes the same calls as today, counted; `--batch`, `--queue` and after_merge.
- No real release, deploy, tag or merge is started.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Result (builder, 2027-01-01)

`stack_safe_merge.py --run` now asks before the merge whether it starts a release. If it does, the merge needs the recorded approval of that repository and version; the tool looks for it and asks nobody.

The release approval recorded as the law says is the only authority. The host's record of an instruction is not one (6.2.27 item 3: no private record, no release).

## What decides

| Step | Where | What it does |
|---|---|---|
| Ordinary or not | `merge_release_dispatch.merge_starts_release` | Reads the base's `.l9/release.json`, and the head's when the base has none. With neither, the merge is ordinary. Otherwise the changed files decide: only the declaration and the two files it names, the version file and the changelog, go further |
| Starts a release | `merge_release_dispatch.release_answer` | The engine's answer. `--run` asks it, and `--batch` asks it through `would_release` |
| Approval | `merge_release_dispatch.recorded_approval` | Looks for the record of this repository and version |

The order in `--run`: authorization, branch rules, checks, precondition and queue as before, then this, then the first change (a retargeted child, then the merge).

A head that is behind its base is judged by the merge of the two, because the version can stand on one side and its changelog section on the other. The tool makes that merge itself in a temporary folder, from the head and the base as they are then. GitHub's test merge is not used: it is not renewed when the base moves. A conflict is a refusal that names the files. When such a head gets no answer, the merge is refused: which version it would bring is not known, so no record is looked for.

## The record that counts

| Place | When |
|---|---|
| The private record of 6.2.28 item 5, in `Quantum-L9/l9-state` | any repository |
| A text in the version's pull request that names 6.2.25 (item 2 there) | a repository known to be private, without a general order |

Both hold the product and its exact version, the operator's words as a quotation (quotation marks, code block or block quote), the date and the session. In a pull request these parts stand together in one comment or one section of the description, a link at the end of the text is not the session, and the latest word counts.

New private records have these rows; the tool compares the first two exactly, whatever else the text mentions:

| Row | Value |
|---|---|
| Product | `<owner>/<name>` |
| Version | the exact version |
| Approval state | `stands` while the approval stands. Whoever stops, withdraws or rolls back the release changes this row, for example to `stopped on <date>` |
| Named by | under a general order: the assignment with its date, or the session that named the release |

The row "Approval state" decides: every value but `stands`, also an empty one, refuses. Only the word HELD and a row "Condition" without "met on <date>" refuse beside it.

A record without that row is an older one, and a pull request has none as a rule: there the text outside the operator's words decides. HELD, stopped, withdrawn, rolled back or still to come refuses, and so does a condition without "met on <date>", written as a row, a heading or a sentence. When such a text is refused although the approval stands, add the row.

The tool names the record it found and what it covers. The place of the private record stands in one function, `approval_record`.

## What changes for whom

- **An ordinary merge** makes three more reads: the pull request, the declaration, and the changed files or, where the base declares no release, the head's declaration. It makes no other call. A merge into a branch that is not the default makes the first one only; a base with a merge queue and a repository with its own release receipt make none.
- **A pull request that touches the version file or the changelog** also runs the engine before the merge, as `after_merge` does afterwards.
- **A read that fails** now refuses the merge when nobody can tell whether it starts a release. The message names the reason.
- **Unchanged:** bases with a merge queue, `--queue`, `--train`, `--batch`, `after_merge`, and releases that existing automation starts.

## Tests

- New: `tests/ops/autonomy/test_merge_release_approval.py`, and the auditor's `test_merge_release_record_audit.py`.
- `test_an_ordinary_merge_makes_the_calls_it_always_made` compares every `gh` call with and without the new step.
- `test_the_merge_is_built_from_the_head_and_the_base_as_it_is_now` makes a real merge and a real conflict from a local repository.
- `conftest.py` stands in for the new reads as it already did for the engine. No other existing test file changed.
- No release, deploy, tag or merge was started. The records in the tests are made up.
- The skill `l9-release-publication` gets no sentence: it is at its length limit, and the refusal says what to do.

**Revert point:** revert the merge of the pull request.
