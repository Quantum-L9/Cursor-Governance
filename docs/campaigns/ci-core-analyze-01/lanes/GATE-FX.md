# GATE-FX — the CTO no-code rule is judged by effect (P0)

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Issue #1610. Coordinator: CTO session `session_01X2K62HQm161oxvQHXctmSb`.

## Defect (verified against `origin/main` @ `a1c2544`)

`ops/autonomy/coding_agent_binding_gate.py` held a registered CTO to its write scope
(`.l9/**`, its own end-session briefs, paths granted in the committed
`docs/campaigns/<campaign>/cto-grants.json`) only for `Write`/`Edit`/`MultiEdit`/
`NotebookEdit`. Its Bash branch checked only the grant file and auditor-authored tests,
so heredoc redirects, `sed -i`, `tee`, `python -c` and repository render tools wrote
code from CTO sessions on 2026-12-08 (#1610).

## Spec (CTO brief, binding)

1. On PreToolUse Bash, the gate derives the write targets of a CTO command:
   redirections (`>`, `>>`, a heredoc into a file), `tee`, `sed -i` / `perl -i`,
   `cp` / `mv` / `install` destinations, `python -c` / `python - <<` programs that open
   files for writing, `git apply` / `git am` / `git commit`, and known repository render
   or write tools. An inline interpreter that can write is refused unless every target
   is provably allowed. An undeterminable target fails closed.
2. An end-of-turn backstop compares the worktree's git diff and untracked set against
   the allowed paths and reports or blocks out-of-scope writes, on the existing hook
   surface.
3. One exported seam predicate, `is_allowed_write(session_role, path) -> bool`, for the
   sibling campaign's shared auditor-authored predicate. The sibling's part is not built
   here.
4. A repo-wide invariant, declared with the existing mechanism (INVARIANTS.md plus a
   validator), appended only.
5. Out of scope: `ops/autonomy/cto_mode.py`, `first_publication_gate.py`,
   `session_role.py`.

## Acceptance tests

| Criterion | Test (`tests/ops/autonomy/test_gate_fx_cto_write_effect.py`) |
|---|---|
| CTO heredoc write to a non-allowed path denied | `test_a_cto_bash_write_outside_its_scope_is_refused[heredoc]`, `[heredoc_append]` |
| `sed -i`, `tee`, `python -c`, repo render script each denied | same test: `[sed_in_place]`, `[tee]`, `[python_c]`, `[python_heredoc]`, `[render_*]` |
| the same commands writing only `.l9/**` allowed | `test_a_cto_bash_write_under_l9_is_allowed[*]` |
| undeterminable target denied | `test_an_undeterminable_cto_write_is_refused[*]` |
| non-CTO sessions unaffected | `test_non_cto_sessions_are_unaffected[*]`, `test_the_cto_classifier_gives_no_ruling_for_other_roles` |
| backstop flags an out-of-scope tracked change | `test_the_backstop_flags_an_out_of_scope_tracked_change`, `..._untracked_code_file_and_an_unpushed_commit` |
| invariant declared, validator passes | `INVARIANTS.md` `CTO_NO_CODE_BY_EFFECT_V1`; `ops/scripts/validate_cto_write_effect.py`; `tests/ops/scripts/test_validate_cto_write_effect.py` |

## Lane decisions

- **D1 — one predicate.** `is_allowed_write` applies `role_scope_decision`, the rule
  the file tools already used, after normalising the path (so `.l9/../ops/x.py` is
  `ops/x.py`). Device paths (`/dev/null`, `/dev/fd/N`, ...) are not files.
- **D2 — Python programs are read as an AST.** A write is judged by its literal path
  (`open('p', 'w')`, `Path('p').write_text`, `os.*`, `shutil.*`); a `subprocess` call
  with a literal argv is judged as the shell command it runs, so a read-only status
  program (`git log`) still passes. A computed path, mode, argv or cwd, and
  `exec`/`eval`/`getattr`/`importlib`, are undeterminable. Other runtimes (`node -e`,
  `perl -e`) are undeterminable as soon as their text can write.
- **D3 — repository render/write tools** are named
  (`advance_core_action_pins.py`, `nightly_sink.py render`, `promotion_canary.py render`,
  `sync_generated_artifacts.py`, `project_llm_rules.py`, `reconcile_*`), and any script
  run with `render`, `--write`, `--fix`, `--in-place`, `--apply`, `--regen(erate)` is
  undeterminable, as are formatters that rewrite files.
- **D4 — git.** `commit` is judged on the staged set (plus tracked changes with `-a`,
  plus pathspecs); `apply`/`am` on the paths their patch names; `rm`/`mv`/`restore`/
  `checkout -- <paths>` on their paths; `worktree add|move|remove` on its path. Any
  other work-tree rewrite (`checkout <branch>`, `reset`, `merge`, `pull`, `stash`) is
  undeterminable for a CTO.
- **D5 — backstop.** `stop_backstop_decision` reads `git diff HEAD`, the untracked set
  and `@{upstream}...HEAD`, blocks the stop once for each new out-of-scope path (ledger
  `.l9/cto-mode/scope-backstop.json`; never when `stop_hook_active`), then reports with a
  `systemMessage`. A worktree it cannot read is reported as unverified, never as clean.
  The Stop adapter is `environment/agents/adapters/claude-code/hooks/coding_agent_scope_backstop_wrap.py`
  (observer: it never blocks a stop on its own fault).

- **D6 — where the invariant sits.** One added row at the end of the `INVARIANTS.md`
  `## Invariant list` table, carrying the `CTO_NO_CODE_BY_EFFECT_V1` marker. It is
  additive: no existing line changes. A section at the end of the file collided
  textually with open PR #1615 (lane OPS-1499), which also appends there.

- **D7 — CTO assignment store (scope addition, CTO ANSWER GATE-FX 2026-12-08, approved
  by the master as conformance-auditor CA-Q3).** `assignment_store_decision(path,
  tool_name, role)` refuses, for every role, a write, move, delete or link into
  `$HOME/.l9/cto/assignments/**` or the directory `$L9_SESSION_ASSIGNMENT_DIR` names,
  judged both as written and as resolved (a symlink into the store is refused; a path
  that names the store but cannot be resolved is refused). It runs before every other
  ruling on the file tools (`Write`, `Edit`, `MultiEdit`, `NotebookEdit`), and
  `assignment_store_bash_decision` applies it to every Bash write effect this lane
  classifies, plus `ln` sources in the store. A Bash command that names the store and
  whose targets cannot be determined is refused. Reads are never refused, and
  `~/.l9/cto/roles/` behaves as before. The conformance campaign's A3 lane owns the
  store's observer and reader. Tests: `tests/ops/autonomy/test_gate_fx_assignment_store.py`.
- **D8 — auditor criteria at `735620f` (audit of `798adb1`).** An interpreter reading its
  program on stdin is judged on the program wherever it comes from: a heredoc, a `<<<`
  here-string, or the visible output of the segment piped into it (`echo`, `printf`,
  `cat` of a heredoc). An interpreter reading stdin that the command text does not show
  is undeterminable. The interpreter's argv ends at its first redirection word, so
  `<<<`/`<<PY` are never read as script arguments. `awk` is judged on its `print >`
  redirections (literal paths only; a computed target, `print | cmd`, `system()` or
  `cmd | getline` is undeterminable) and on its files under `-i inplace`. A formatter run
  behind a runner (`python3 -m ruff format`, `python3 -m black`, `uv run black`) is a
  formatter.
  Round 2 (auditor at `5d63adc`): a shell (`bash`, `sh`, `zsh`, `dash`, `ksh`, ...) that
  reads its program from a pipe (no script, or `-s`) is judged on the visible piped
  program as a shell command; a pipe it cannot see (`curl … | sh`) is undeterminable.
  Perl/ruby open modes (`open(F, ">x")`, `'>>'`, `"| cmd"`, `qx`, `sysopen`) count as
  writes in a foreign program.
- **D9 — one general rule for a program fed a program (CTO REMEDIATE 1620 round 2).**
  Which segments a pipe feeds comes from the shared parser's separators
  (`command_parse._scan_records`); an unscannable command treats every segment as fed.
  A program judged by name (a script run, an interpreter, a shell, awk, an argument
  writer, an in-place editor, git, find, dd, xargs, sed) is judged as above. A program in
  the data-consumer set (`_DATA_CONSUMERS`: readers, filters, printers, `jq`, `gh`, shell
  builtins and keywords) never runs what it is fed. Any other program fed a program (a
  pipe, a heredoc, a here-string, or a program option: `-c`, `-e`, `-E`, `--eval`,
  `--command`, `--exec`, or a short cluster ending in one, `ex -sc`) is judged on what
  that program can write: its file arguments plus any file an editor-style write command
  (`w`, `wq`, `x`, `write`, `saveas`, `update`) in the visible program names. It is
  undeterminable when the program is not visible (an unseen pipe, `< file`), contains a
  shell escape (`!`), or names no file to write. So ed, ex, vim, dc and the next
  interpreter are judged without being named, and a scripted editor on an `.l9` file
  stays allowed (auditor round 3 at `1406403`). Data consumers' own writes are judged too:
  `sed` `w`/`W`/`e` commands and `-f` scripts, `sort -o`, and `uniq`'s output argument.
  Tests: `tests/ops/autonomy/test_gate_fx_program_feed.py`.
- **D10 — round 4 (auditor at `b855ad7`): programs in arguments and tools behind runners.**
  A program text is also any positional argument that reads as one (whitespace or `;`
  in it: `sqlite3 db "select 1;"`). With a visible write (an editor write command, a
  writing dot-command `.output`/`.once`/`.save`/`.backup`, or a mutation word: `insert`,
  `update`, `delete`, `create`, `write`, `save`, ...) its file arguments and the files it
  names are its targets; `.shell`/`.system`/`.import` and `!` are undeterminable; a read
  (`select 1`) writes nothing. printf/`$'…'` escapes are decoded before judging. A
  non-Python interpreter program is a write when it names a file-writing API by name
  (`file_put_contents`, `write*`, `fwrite`, `save*`, ...); `deno eval '<program>'` reads
  the program after its `eval` subcommand. A tool behind a runner (`uvx`, `pipx run`,
  `npx`, `bunx`, `pnpx`, `poetry`/`pdm`/`hatch`/`pipenv run`, `pnpm`/`yarn`/`npm`
  `exec|dlx`) is judged as if run directly, so `pipx run black` is a formatter.
  Correction (auditor round 5 at `4214126`, a regression of `f16b1cb`): the
  visible-write test applies only to positional argument programs. A program that is
  *fed* (stdin, a pipe, a here-string, a program option) stays fail-closed: it may write
  its file arguments and the files an editor or dot write names; any other write signal
  (a mutation word, a file-writing API, `open`) is undeterminable, and a fed program with
  no file to write is undeterminable. So `echo 'set f [open ops/x.py w]…' | tclsh` is
  refused again, and `printf ',s/a/b/\nw\nq\n' | ed -s .l9/notes.md` stays allowed.
- **D11 — read-only git is allowed for every role (lane GATE-FX-R, conformance-auditor
  finding via master, 2026-12-08).** A child session's `git worktree list` was refused:
  `worktree` is a work-tree-writing verb, so the builder check (`_writes_arguments`)
  judged every word of `git -C <repo> worktree list` as a write target, and the `-C`
  directory held an auditor-authored test. One predicate, `_git_read_only`, names the
  read-only forms: the `_GIT_READS` verbs (`status`, `log`, `diff`, `show`, `rev-parse`,
  `ls-files`, `cat-file`, `blame`), `worktree list`, `branch` listing (`--list`, `-l`,
  `--show-current`, or no operand), `remote` (bare, `-v`, `show`, `get-url`) and
  `config --get`/`--get-all`/`--get-regexp`/`--list`. `_segment_reads`,
  `_writes_arguments` and `_git_targets` all consult it, so a read-only form is never a
  write for any role, with or without `-C`. A form that also carries a write option
  (`branch -l -D x`, `config --get --unset k`) is not read-only. Every write-capable form
  (`commit`, `apply`, `am`, `checkout`, `reset`, `worktree add|remove`, `branch -d|-D|-m`,
  `config` without `--get`) keeps its classification. Tests: the GATE-FX-R section of
  `tests/ops/autonomy/test_gate_fx_program_feed.py` (the auditor-owned file is untouched).
  Round 6 (auditor at `d424df6`): a read verb can still write. `_git_side_effects` judges
  git's own output: `--output[=]<f>` and `--output-directory[=]<d>` (any verb),
  `-o <f>`/`-o<f>` (`archive`, `format-patch`) are write targets, relative to the `-C`
  directory; `format-patch` with neither `-o` nor `--stdout` is undeterminable (it writes
  into the current directory). A program git runs that the command does not show is
  undeterminable: an environment assignment before `git` (`GIT_PAGER`, `PAGER`,
  `GIT_EXTERNAL_DIFF`, editors, ssh, askpass, `GIT_CONFIG_*`, `GIT_EXEC_PATH`, `LESSOPEN`),
  a `-c`/`--config-env` key naming a pager, external diff, textconv, editor, command,
  helper, alias, filter or driver, `--exec-path=`, `--ext-diff` (unless a later
  `--no-ext-diff`) and `grep -O`. Such a form is never read-only. A harmless `-c`
  (`color.ui=never`) and an output under `.l9/**` stay allowed for a CTO; other roles are
  not bound by this rule.
- **Path fence (CTO ANSWER GATE-FX).** This lane edits nothing under `ops/memory/**`,
  `tests/ops/memory/**`, `ops/config/memory-hook-envelopes.json`,
  `ops/graphiti/hydration/**`, `ops/hooks/plan_memory_prefetch.py`,
  `ops/hooks/lifecycle-subagent-start.sh`, `ops/hooks/graphiti_common.sh` or
  `ops/hooks/hooks.json.template`.

## Open item (CTO-QUESTION)

Registering the Stop adapter changes the hook inventory that
`ops/scripts/tests/test_user_scope_settings.py` pins (24 commands, 18 observers, 22
names, the Stop list). That test is auditor-authored, so this builder may not edit it.
Until the CTO rules, the backstop ships with its function and adapter and is **not
registered** in `settings.template.json`. The PreToolUse classifier is fully wired.

## Limits

A guard rail, not a proof: a script file run by path that writes files it is not given
(and is not a named tool) is not seen at PreToolUse; the backstop and the CTO's audit
are the defence for it.
