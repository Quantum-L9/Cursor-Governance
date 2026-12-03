# G35: the execution gate sees through command wrappers (F-GATE-WRAPPER)

Repository: Quantum-L9/Cursor-Governance. Kind: code, protected gate. One PR.

## Process (amended by the master's ruling of 2026-12-02 10:39Z)

The builder codes to this spec and opens the PR. The auditor then adds failing tests to this same PR; the builder makes
them green and never edits them. Builder-authored tests cover the helper and every call site below.

## Defect

`ops/autonomy/local_execution_gate.py` refuses a full-suite run in a chat turn (`command_runs_unscoped_pytest`). It
inspects each segment from `ops/autonomy/command_parse.split_segments`, which splits on `&&`, `||`, `;`, `|`, `&` and
newline but does not unwrap a subshell `( … )`, `time`, `env [VAR=…]`, `nice`, or `bash -c '…'`. Verified on main
`a242a43c`: bare `make test` is refused, while `(time make test)`, `time make test`, `env FOO=1 make test` and
`bash -c "make test"` return no hit. The same blind spot applies to every other check in the gate that reads the
leading word of a segment.

## Change

One unwrapping helper in `ops/autonomy/command_parse.py`, `unwrap_command(command)`, applied by every leading-word check
in `local_execution_gate.py`. For each executed segment it yields the segment and every command it wraps, peeling
recursively with a bounded depth:

- `( … )` subshells and `{ …; }` groups, and the shell keywords that precede a command (`!`, `if`, `then`, `elif`,
  `else`, `while`, `until`, `do`);
- `time [-p]`; `env [-i] [-u NAME] [NAME=val …]` (also `-S`/`--split-string`, whose string is split again);
  `nice [-n N]`; `nohup`; `command` (`-v`/`-V` run nothing); `exec [-a NAME]`; and the other common launchers
  `sudo`, `doas`, `timeout`, `stdbuf`, `ionice`, `setsid`, `flock`, `chronic`, `unbuffer`, `caffeinate`, `watch`;
- `bash|sh|zsh|dash|ksh [-flags] -c <string>` (also `-c` bundled into other short flags, such as `-lc`), with the
  string split again; `eval <words>`; `xargs [options] <cmd…>`;
- leading `NAME=val` assignments, which stay attached to the peeled command (so `env OPEN_PR=0 make pr` keeps its
  `OPEN_PR=0`);
- `$( … )` and backtick command substitutions outside single quotes;
- chained forms inside any of these (the carried string is split with `split_segments` again).

A list of wrapper names cannot be complete, so the helper also closes the classes the audit of `6aa085db` found
(`tests/ops/autonomy/test_gate_wrapper_unlisted_audit.py`):

- **Every launcher lists every option it takes**; an unlisted option is unparseable, because an option that takes a
  value would otherwise swallow the command word (`sudo --chroot / git push`, review 4768911322). Short options are
  read one letter at a time (`-En`, `-oL`, `-n5`).
- **An unknown head** (neither a launcher, a shell nor a data-only command such as `grep`, `echo`, `git`, `pip` or an
  interpreter) has every later word read as a possible command start, and a word after a `-c`-style option as a
  command string: `taskset -c 0 make test`, `su -c '…'`, `script -qc '…'`, `coproc …`, `f(){ make test; }`, `case`
  arms. `find` runs only the words after `-exec`/`-execdir`/`-ok`; `uv|poetry|pdm|hatch|pipenv run` and `uvx` run
  theirs, while their other subcommands are data (`uv pip install pytest`).
- **A shell without `-c`** runs a script file (nothing carried) or reads stdin: a here-string or heredoc body is read
  as its script, and stdin from a pipe or the terminal is unparseable (`echo '…' | bash`, `curl … | sh`). `fish`,
  `tcsh`, `csh`, `mksh`, `ash`, `yash` and `posh` are shells too.
- **Each segment is also read in its word-split form**, so a quoted or escaped command word (`'make' test`,
  `\make test`) is the bare word the shell runs.
- `_shell_cwd` reads the command word past `NAME=val` prefixes (`X=1 cd /x`, review 4768911337).

Residual, out of scope (recorded by the audit): interpreters running a shell (`python -c "os.system(…)"`), `ssh`
(another host), and command words built at run time (`$(echo make) test`).

**Fail closed.** An unparseable or unknown-shaped wrapper is treated as possibly wrapping the denied command, never as
clean: an unterminated quote in a wrapper segment or a carried string, the depth bound exceeded, `-c` (or `flock -c`,
`env -S`) without an argument, or an option a known wrapper does not take. `unwrap_command` reports these, and the gate
refuses the command with a named reason (`GATE_WRAPPER_UNPARSEABLE`); each check that asks also treats it as a hit.

**One parser.** The existing `wrapper_subcommands` (`command_parse.py:199`) is not duplicated: it and the new helper
share one carried-string reader (`_carried_strings`). `wrapper_subcommands` keeps its exact output, because modules
outside this lane (`git_execution_exemption`, `memory_lane_exemption`, `merge_gate`, `first_publication_gate`,
`git_guardrails`, `verification_bypass_gate`, `worktree_isolation_gate`) use it, two of them to grant an exemption,
which a wider descent would widen.

## Call sites (line numbers at base `a242a43c`)

`ops/autonomy/local_execution_gate.py`:

| Site | Today | Change |
|---|---|---|
| `command_make_workspace` :211-225 (`wrapper_subcommands` :216) | segment, then `bash -c`/`sudo`/`xargs` bodies | every unwrapped command |
| `command_make_directory` :256-283 (`wrapper_subcommands` :267) | same | every unwrapped command |
| `command_bypasses_publish_path` :393-422 (`wrapper_subcommands` :404, `segment_head` :408) | same | every unwrapped command; an unparseable wrapper is reported as a bypass |
| `command_has_make_remote` :425-437 (`wrapper_subcommands` :430) | same | every unwrapped command; unparseable counts as remote |
| `command_runs_unscoped_pytest` :551-574 | segment only | every unwrapped command; unparseable is a hit (the defect) |
| `command_runs_reader_wave` :605-614 | segment only | every unwrapped command; unparseable is a hit |
| `remediator_env_active` :592-602 | leading `NAME=val` of the whole command | also the leading assignments of every unwrapped command (`env L9_REMEDIATOR=1 make pr`) |
| `command_is_remote_mutation` :625-656 (`wrapper_subcommands` :641, `segment_head` :643) | segment, then wrapper bodies | every unwrapped command; unparseable counts as remote |
| `_shell_cwd` :1123-1139 (segment heads :1132) | leading `cd`/`pushd`/`popd` per segment, `({` stripped | also a directory change inside any wrapped command makes `$PWD` unknown (fail closed) |
| `unresolved_publish_workspace` :1160-1176 (`wrapper_subcommands` :1169) | segment, then wrapper bodies | every unwrapped command |
| `_evaluate` :698-786 | no wrapper verdict | refuses `GATE_WRAPPER_UNPARSEABLE` before the publish, catalog and L4 checks |
| `make_goals` :151, `_make_directory_raw` :228, `_make_runs_no_recipes` :295, `_make_gate_only` :330, `is_make_pr` :339, `_pytest_argv` :500 | per-text token scans | no change: they are now handed unwrapped texts by the sites above. `_pytest_argv` keeps its `uv run`-style runners, which are pytest-specific |
| `_cd_target` :1056 (`_LEADING_CD`) | a literal leading `cd` only | no change: anything else is already "not followed" (fail closed) |
| `_compound_stage_note` :365 | text of the whole command | no change: it only words a refusal |
| `first_publication_verdict`, `command_requires_human`, `command_bypasses_verification`, `command_violates_worktree_isolation`, `event_is_git_or_gh` | imported checks, not in this file | no change in this lane: they live outside its paths and keep `wrapper_subcommands` |

`ops/autonomy/command_parse.py`: `extract_named_roots` :263 (used only by this gate, :767) scans every unwrapped
command, so `bash -c 'git -C /x push'` names `/x`. `segments_with_directories` :361 is unchanged (used by
`worktree_isolation_gate` and `git_guardrails`, outside this lane).

## Paths

`ops/autonomy/command_parse.py`, `ops/autonomy/local_execution_gate.py`, this spec, and new test files
(`tests/ops/autonomy/test_command_unwrap.py`, `tests/ops/autonomy/test_gate_wrapper_call_sites.py`). The auditor's
failing tests are added to this PR. `tests/ops/autonomy/test_gate_full_pytest.py` and
`tests/ops/autonomy/test_command_parse.py` stay green and unedited. Disjoint from G20.

## runtime-impact

Every Claude PreToolUse and Cursor beforeShellExecution call goes through this parser: a wrapped command that was
silently allowed becomes refused, and an unparseable wrapper is refused outright. Override unchanged
(`L9_FULL_PYTEST_AUTHORIZED`, human/ops only, for the catalog check).

## Residual (2026-12-02)

Assigned by the master's ruling of 2026-12-02 14:17Z, after #1367 merged in train E (#1369). One PR from `origin/main`
`3b01d0c9`; the builder codes first and the auditor then adds failing tests for further class-B members.

**Defect.** `parallel ::: 'make test'` is allowed. `parallel` runs its `:::` arguments as commands: a class-B member
the #1367 verdict recorded as residual. The command line is one argument word, so the unknown-head scan (which reads
each later word as a command *start*) never sees `make`.

**Rule (class B, structural).** For an unknown head, every argument word that contains whitespace is also read as a
command string and split again. Any launcher whose arguments become commands is covered this way, whatever its name
or option syntax (`parallel ::: '…'`, `parallel '…' ::: x`, `foo --run '…'`). Data-only heads are not scanned, so
`grep -rn "make test" docs` and `git commit -m "run make test later"` stay allowed.

**Rule (run-time command words, fail closed).** A command word assembled at run time cannot be read by this gate, so
it fails closed for the denied-command checks: when the word in command position (after launchers, groups and
assignments are peeled) has a final path component containing `$(`, a backtick or `${` (`$(echo make) test`,
`` `echo make` test ``, `${CMD} test`), the command is unparseable (`GATE_WRAPPER_UNPARSEABLE`). This replaces the
residual "command words built at run time" recorded above.

False positives stay honest:

- a substitution in an argument position (`echo $(date)`, `git log --since=$(date +%F)`) is allowed; its body is
  still read as a command;
- a command word whose final path component is static is allowed, because that component names the command
  (`"${HOME}/.venv/bin/python" x.py`, `"$(git rev-parse --show-toplevel)/ops/scripts/x.sh"`);
- a plain `$NAME` word is outside the ruled set and unchanged (`"$GOV_PY" script.py`);
- the speculative candidates of the unknown-head scan are argument positions, so they are not judged as command words.

Still residual: an *argument* assembled at run time is outside the ruling, which names command words only, so
`make $(echo test)` and `parallel 'make {}' ::: test` (the goal is filled in at run time) are not refused. Closing them
would refuse every run-time argument to a denied command's head and is a separate ruling.

Files: `ops/autonomy/command_parse.py`, `ops/autonomy/local_execution_gate.py` (if a call site needs it), this spec,
and new test files.
