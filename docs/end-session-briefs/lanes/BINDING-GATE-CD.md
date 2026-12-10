# Lane BINDING-GATE-CD — the Bash auditor decision fits its hook budget

Campaign: CG-GOV-FRICTION-2026-12-03-v3 · Repository: Quantum-L9/Cursor-Governance ·
One bounded change, one PR, based on fetched `origin/main`. Supersedes lane
SWARM-GATE-BUDGET (abandoned, unpublished: its hypothesis was not the observed cause).

## Problem (confirmed root cause, master CTO, 2026-12-03)

Claude Code printed "A hook didn't answer in time, so it didn't check this action." three
times in the Memory CTO session (`hook_no_verdict {hook_event: PreToolUse, timed_out: true}`
for toolu_01JDo3idBGjca9t9aLDACF5d, toolu_01UXcX9hQ5Vp9i6XN4Kxcitf,
toolu_01LNCjEBqaxKqyH84FSqmePL). Each notice came exactly 12 s after the call: the timeout
of `coding_agent_binding_gate_wrap.py`. Each command began
`cd /home/user/l9-graphiti-memory && git fetch ... && git merge --ff-only ...`. On a host
timeout the action runs unchecked, so the gate failed open.

Mechanism (cProfile), in `ops/autonomy/coding_agent_binding_gate.py`:

1. `bash_auditor_decision` called `_named_test_paths` for every segment before its
   read/skip check.
2. `_named_test_paths` expanded any word that is a directory (the `cd` target) with
   `rglob("*")` over the whole tree, `.git` and `.venv` included, and ran
   `session_role.scope_path` (a git subprocess) per file: 23.5 s for 13,056 paths.
3. `cd` was not a read, so `session_role.auditor_authored` then ran a `git log` per test
   file: 970 calls in Cursor-Governance.
4. This ran for every role except auditor.

## Required change

a. A segment that cannot write never pays for naming. Segments are classified first.
b. Directory expansion only for a write segment that names a directory, resolved once per
   repository with one `git ls-files` and one batched authorship `git log`.
c. The whole decision runs within an explicit budget below the 12 s hook timeout; on
   overrun the command is refused with a reason naming the budget and the directory.
d. Auditor-protection semantics unchanged: a builder writing, moving or deleting an
   auditor-authored test is refused by direct path, by directory and by patch.

## Decisions (builder, lane-local)

- **D1 — which git subcommands write.** `git fetch`, `ls-remote`, `merge-base` and
  `rev-list` change refs or objects but never a working-tree file; they join the existing
  reads (`diff`, `log`, `show`, `status`, `blame`, `ls-files`, `cat-file`, `rev-parse`).
  `merge`, `pull`, `checkout`, `switch`, `reset`, `restore`, `rebase`, `stash`, `am`,
  `apply` and `cherry-pick` *can* rewrite tracked files and stay write segments: they are
  judged, as before, on every path, directory and patch they name (`git checkout HEAD~2 --
  tests` stays refused). No diff of what a ref-moving `merge`/`pull` would touch is added:
  that would be new protection beyond (d), and it would refuse the base merge the
  protocol requires on a conflict. Both new classes run no tree walk.
- **D2 — navigation.** `cd`, `pushd`, `popd` write nothing and are judged like reads.
- **D3 — a read segment writes only its redirections.** For a read or navigation segment
  only redirection targets (`>`, `>>`, `2>`, `&>`; never `>&N`) are judged, as direct
  paths, never expanded. Before, any `>` in a read segment (`cd x 2>/dev/null`) made every
  word judged, including the directory walk. `cat src/x.py > tests/a.py` over an
  auditor file stays refused. Redirections are found with shell punctuation split out
  of words (`shlex` with `punctuation_chars`), so `cat /dev/null>tests/x.py` with no
  whitespace before `>` is judged too (Codex review on #1435); a quoted `">"` reads as
  an operator, which over-protects and never under-protects.
- **D4 — a directory word is a directory.** A word that is an existing directory is
  expanded even when it is test-shaped. Before, `tests/` matched the test-path rule, was
  judged as one path, relativised to `tests`, and was not a test path, so `rm -r tests/`
  was allowed over an auditor file. This lane's acceptance test exposed it; it is fixed
  here because (d) requires the refusal.
- **D5 — the batched scan** (`session_role.auditor_authored_under`). Inside a repository:
  one `git ls-files -z --cached --others --exclude-standard` (tracked plus untracked not
  ignored; never `.git`, never an ignored `.venv`; files absent from disk dropped, as
  `rglob` saw only files on disk), the header marker read from each test path, and one
  `git log -m --name-only` over `HEAD -- <dir>` keeping files touched by commits with the
  `L9-Session-Role: auditor` trailer. `-m` makes the set a superset of the per-file
  `auditor_commits` answer, never a subset. A nested or untracked repository is scanned as
  its own repository. Outside any repository the directory is walked with `.git` and
  `.venv` pruned and only the marker counts, exactly as `auditor_authored` judged such a
  path. A git-quoted name in an auditor commit cannot be matched and fails closed.
- **D6 — directly named paths** (`session_role.auditor_authored_paths`): judged as
  `auditor_authored` judges each one, with one repository lookup per parent directory and
  one `git log` per repository, every git call bounded by the remaining budget.
- **D7 — budget.** `BASH_DECISION_BUDGET_S = 4.0` for the whole Bash decision, under the
  hook's 12 s. Every git call's timeout is what is left of it. Overrun raises
  `AuthorshipBudgetExceeded` (a subclass of `AuthorshipUnknown`, so any caller that knew
  only the parent still fails closed) and the gate refuses with
  "did not finish within the 4s decision budget" naming the directory or paths.
- **D8 — residual, not widened.** The patch path (`git apply`, `git am`, `patch`) still
  judges each diff section with the per-file `auditor_authored` (bounded by git's 20 s
  per call, not the budget); patches name few files. The gate still judges every segment
  against the event's `cwd`, not the directory a preceding `cd` entered. Both predate
  this lane; changing either is outside (a)–(d) and is reported to the CTO.

## Acceptance

- Read and `cd` segments do no tree walk and no per-file git.
- Write-segment directory naming uses one `ls-files` plus one batched authorship query,
  within an explicit budget, and refuses with a named reason on overrun.
- Auditor-protection semantics unchanged (existing G13 suites green, plus `rm -r tests/`).
- Tests: `tests/ops/autonomy/test_coding_agent_binding_gate_budget.py`.

## Timings (gate wall time, session with no role, this container)

| Command | Before | After |
|---|---|---|
| `git log --oneline -1` | 0.01 s | 0.01 s |
| `cd <repo with 1,000 test files> && git log --oneline -1` | 9.97 s | 0.00 s |
| `cd <Cursor-Governance checkout> && git log --oneline -1` | 18.95 s (and wrongly **denied**) | 0.00 s |
| `cd /tmp && ls` | 10.45 s | 0.00 s |
| `cd <repo> && git fetch && git merge --ff-only` | 10.36 s | 0.00 s |
| `rm -rf tests` in Cursor-Governance (refused) | — | 0.07 s |
| `rm -rf <Cursor-Governance checkout>` (refused) | — | 0.17 s |

`/home/user/l9-ci-core-scope` is not present in this container; the 1,000-test generated
repository stands in for it.
