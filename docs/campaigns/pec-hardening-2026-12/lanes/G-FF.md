# Lane G-FF — a true fast-forward push is not a force-push

Campaign `pec-hardening-2026-12`. Fixes #1505. Master-approved; assigned by the CTO.
The spec section of the lane brief is committed verbatim.

## EVIDENCE
#1505. A true fast-forward update of another agent's open-PR branch (the remote ref is an
ancestor of the local commit) is refused with "Autonomy Surface Profile never waives
force-push, hard-reset, destructive clean, or admin-merge", so the auditor cannot land its own
tests (AGENTS.md Q14). The same classifier refused a `gh api` issue-filing call because the
body text contained "push".

## SPEC
Spec file: docs/campaigns/pec-hardening-2026-12/lanes/G-FF.md
- A push is forced only when it carries --force, -f, --force-with-lease or a +refspec, or when the remote ref is not an ancestor of the source commit. Ancestry is decided by `git merge-base --is-ancestor` after fetching that ref, never by the branch name or the command prose.
- A true fast-forward of any branch is not forced. Every other gate still applies, including ADR-0052 file scope and first publication.
- Undeterminable ancestry (a fetch failure or an unknown ref) fails closed as forced.
- Text inside a quoted argument or a heredoc body never triggers the check.
- Tests in both directions:
  - a fast-forward to another branch is allowed;
  - a non-fast-forward is denied;
  - --force, -f, +refspec and --force-with-lease are each denied;
  - undeterminable ancestry is denied;
  - "push" inside a quoted body does not trigger.

## Lane decisions
- The emitter is `ops/autonomy/merge_gate.py` (`FORCE_PUSH_BASH` in `_never_waive_command`), which runs on every shell command while the merge-authority switch is `disabled`. Its regex was case-insensitive over the whole command line, so `-F` in a branch name (`…/P1-F`) and the word "push" in a quoted `gh api -f body=…` both read as a force-push.
- Stacked on #1560 (CTO ANSWER, route a). #1560 owns the flag classifier (`_forces_push` / `_push_args_force` in `_never_waive_command`: `--force`, `-f` and clusters, `--force-with-lease`, `+refspec`, alias fallback). G-FF adds only what flags cannot show, as `_push_ancestry_detail`, in a separate region of `merge_gate.py` plus the two call sites in `_evaluate_authority`; no #1560 hunk is changed.
- Only executed `git push` invocations are classified: segments from `segments_with_directories` (which follows `cd` and `git -C`), each unwrapped with `unwrap_command` (`bash -c`, `env`, launchers, `eval`, substitutions). A segment that names a push and whose wrappers cannot be read is forced.
- Forced by this layer, even without a forcing flag: a deletion (`:dst`, `--delete`, `-d`), a glob refspec, every-ref pushes (`--all`, `--branches`, `--tags`, `--mirror`, `--prune`), and a non-fast-forward.
- Ancestry: the remote ref is read with `git ls-remote`, fetched with `git fetch --no-write-fetch-head`, then `git merge-base --is-ancestor <remote> <source>`. A source that does not resolve, an unreadable remote, a failed fetch, an unknown directory (a `cd` inside a wrapped string) or an undecidable merge-base is forced.
- A ref the remote does not have is created, not overwritten: not forced here. First publication is still governed by its own gate (§6.2.8).
- An executed push is any of: `git push`, `git send-pack`, the `git-push` / `git-send-pack` program run directly (`"$(git --exec-path)/git-push"`), or a git alias that expands to one of them (CTO REMEDIATE #1569, auditor findings 1-4). Aliases are read with `git config --get alias.<name>` as the command would see them: the repository config, the command's own `-c` / `--config-env` options and its `GIT_*` environment assignments (`GIT_CONFIG_COUNT`/`KEY`/`VALUE`). An alias chain is followed to a depth of 5; a shell alias (`!…`) is classified as the command line it runs. An unreadable alias, a loop or an unknown directory is forced. The same flag (`_push_args_force`, #1560's), +refspec and ancestry rules apply to every form; `send-pack --stdin` reads its refs from stdin, so it is forced like the every-ref options.
- A parameter expansion in the command position (`$g`, `${G}`, `"${a[@]}"`, a bare `$cmd`) or in git's subcommand position (`git $p`) is resolved from the line's own literal assignments (`g=git;`, `export p=push;`, `a=(git push origin);`, `cmd='git push …';`), and the result is classified like any command, so a resolved non-push stays allowed (CTO REMEDIATE #1569, CTO decision). A value holding an expansion or substitution is not resolved. An unresolved expansion is undeterminable and is denied where it could carry a push: a bare expansion, an array expansion, a command word followed by `push` / `send-pack`, or any git subcommand. An unrelated expansion with literal arguments (`$EDITOR notes.md`, `"$PYTHON" -m pytest`) is not denied. Residual, recorded: an unresolved command-word expansion whose arguments name no push subcommand (`$X origin HEAD:x`, X set outside the line) is not classified here.
- A denial from this layer names what it found, e.g. `(force-push: 'origin' refs/heads/x at … is not an ancestor of HEAD)`. Hard-reset, destructive clean and admin-merge are unchanged.
- Out of scope: pushes executed from a file or another program (a script the session wrote, python -c subprocess, make recipes). A gate that reads only the command line cannot observe them; they are owned by server-side force-push protection, escalated separately.
