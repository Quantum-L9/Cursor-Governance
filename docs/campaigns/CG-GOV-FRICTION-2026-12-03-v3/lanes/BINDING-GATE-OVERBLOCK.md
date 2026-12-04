# Lane BINDING-GATE-OVERBLOCK — three write shapes judge only what they change

Campaign: CG-GOV-FRICTION-2026-12-03-v3 · Repository: Quantum-L9/Cursor-Governance ·
One bounded change, one PR, based on fetched `origin/main` @ 7a67ce3. Answer (b) to the
BINDING-GATE-NONPATH question: that lane is superseded by #1488 (P-G7) and stays unpublished
as a reference (`agent/claude-code/binding-gate-nonpath` @ 3b1cfdab); this lane keeps #1488's
structure and adds three narrowings only.

## Problem

On main after #1488, a write segment in `coding_agent_binding_gate.bash_auditor_decision`
judges every argument, and a directory argument as its whole contents. In a repository that
holds an auditor-authored test, these were refused although they never touch it:

| Command | Writes |
|---|---|
| `cp ops/x.py .`, `cp ops/x.py tests/ops/`, `mv ops/x.py tests/`, `cp -r ops tests/ops/`, `cp -t tests/ops ops/x.py` | `<dir>/x.py` (or `<dir>/ops`) |
| `find . -name '*.pyc' -delete`, `find . -type d -name __pycache__ -exec rm -rf {} +`, `find tests -path '*/fixtures/*' -delete` | matching files only |
| `git -C <repo> rm ops/x.py` from another directory | `<repo>/ops/x.py` (the `-C` directory was scanned) |

## Change (`ops/autonomy/coding_agent_binding_gate.py`)

`_narrowed_writes` runs in the write branch of `judge()` before `_named_test_paths`; it
returns the words to judge, the directory they are relative to, and a filter for files found
under a judged directory. Every other segment is judged exactly as before.

1. **Transfers** (`cp`, `mv`, `ln`, `install`): when the destination (last operand, `-t DIR`,
   `-tDIR`, `--target-directory[=]DIR`) is one existing directory, the written paths are
   `DIR/<source name>` per source (after variable/glob expansion); `mv` also judges its
   sources (moving a file changes it). `-T`, a missing or ambiguous destination, or a
   destination that is not a directory leave the segment judged as before.
2. **`find`** that writes (`-delete`, `-exec`/`-execdir`/`-ok`/`-okdir`): only its starting
   points (default `.`) are judged, and when the expression has `-name`/`-iname`/`-path`/
   `-wholename`/`-ipath`/`-iwholename`, an auditor file counts only if it matches: the file
   itself or any directory above it under the start (deleting a matched directory deletes
   its contents). `!`, `-not`, `-o`, `-or`, `,`, `-regex`, `-iregex` disable the filter
   (whole start judged: over-protects, never under-protects).
3. **`git -C <dir>`** (repeatable, relative steps chain): the verb's arguments resolve against
   `<dir>`; the `-C` value and other global option values are not write targets.

A program fed by `xargs` is never narrowed (its operands arrive on stdin).

Codex review on #1500 (three P1 findings, all real; each test fails on 4a56401):

- A source whose raw basename is `.` / `..` / empty (`cp -r ops/. DIR`, `cp -r . DIR`) copies
  contents into DIR itself, so DIR is judged whole; `Path(...).name` had normalised `ops/.`
  to `ops`. `--parents` (DIR/<full source path>) and `-T` are not narrowed.
- The `find` starting point is tested like an ancestor (its basename for `-name`, itself as
  the depth-0 `-path` prefix): `find tests -name tests -exec rm -rf {} +` is refused.
- Under `git -C`, only `rm`, `mv`, `restore` and `checkout ... -- <paths>` are narrowed;
  `checkout <ref>`, `switch`, `reset`, `stash`, `merge` and every other verb keep the
  repository judged, as on main.

## Tests

`tests/ops/autonomy/test_coding_agent_binding_gate_overblock.py`: the nine commands above are
allowed (all nine fail on main 7a67ce3); still refused: `rm -rf .`, a copy onto the auditor
file or of a same-named file into its directory (positional, `-t`, `--target-directory=`),
`cp -r` of a directory over the one holding it, `mv` of the auditor file, `ln -sf` onto it,
`find` selecting it by name, by an ancestor directory name, case-insensitively or by path,
`find tests -delete`, negated and `-o` expressions, `find | xargs rm`/`mv`, and
`git -C <repo> rm` of it. The existing binding-gate, P-G7 and auditor suites are unchanged
and green; no auditor-authored test was edited.
