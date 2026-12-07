# Lane P-FMTEQ — PEC declared validation method `formatter_equivalence`

Brief-Kind: builder

## EVIDENCE
The Memory CTO reported this through the master CTO, 2026-12-07 at 00:24 EST. Validation commands cannot assert "this file equals transform(base)", because intake refuses pipes and inline code (peer_execution/validation_command.py). As a result, format-only validation is impossible. CG #1582 got an AUDIT FAIL for exactly that. The Memory CTO's verification receipt is the interim binding until this lands.

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-FMTEQ.md`
1. A declared validation method `formatter_equivalence` takes a formatter id and a list of paths. It runs the pinned formatter over each path's base bytes and byte-compares the output with the head bytes.
2. Fail closed when:
   - the formatter is unpinned;
   - the formatter is unavailable;
   - the formatter's version differs from its pin;
   - a path is outside the task's write scope.
3. The pipe and inline-code refusal in validation_command.py is not relaxed. This is a new declared method, not a command-string escape.
4. Tests run in both directions:
   - must pass: a format-only change;
   - must fail: a content change, an unpinned formatter, a missing formatter;
   - must still hold: the pipe and inline-code refusal.

## Lane decisions

Recorded by the builder; the CTO (session_01FYrDGZjJbJujMWivKHEk5R) owns any change.

- **Where the method lives.** `peer_execution/validation_methods.py`.
  `run_declared_method(entry, repo, base_sha, worktree, writable_paths)` is the
  dispatch, and `verify_formatter_equivalence` is the method. It returns a result
  (`l9.peer-execution.validation-method-result.v1`) with `status` PASS or FAIL, a
  `code`, the pinned version, the base SHA and a verdict per path. It never writes
  to the repository or the worktree: the formatter reads the base bytes on stdin
  and writes to stdout, with `cwd` set to the worktree so it uses the head's
  configuration for the real file name.
- **Declaration.** A task `validation` entry of the form
  `{method: formatter_equivalence, formatter: <id>, paths: [...]}`. The
  campaign-source schema requires `formatter` and a non-empty, duplicate-free
  `paths` for this method. The entry carries no command string.
- **Pins.** `ops/ci_parity/tools.yaml`, the repository's one pin manifest, read
  through `ops/ci_parity/manifest.py`. It pins ruff 0.16.1 and biome 2.5.8.
  - The known formatter ids are `ruff`, `biome` and `prettier`. Prettier has no
    pin, so it fails `FORMATTER_UNPINNED` until one is added.
  - The binary must be the one `Manifest.resolve` finds at the pinned version,
    and its version command must print the pinned version.
- **Failure codes.** Every one of these fails closed:
  - `FORMATTER_UNKNOWN`, `FORMATTER_UNPINNED`, `FORMATTER_UNAVAILABLE`,
    `FORMATTER_VERSION_MISMATCH`, `PATH_OUTSIDE_WRITE_SCOPE`;
  - `NO_PATHS`, `DECLARATION_INVALID`, `METHOD_UNKNOWN`;
  - per path: `BASE_ABSENT` (a new file is not format-only), `HEAD_ABSENT`
    (a deleted file is not format-only either), `FORMATTER_FAILED`,
    `NOT_FORMAT_ONLY`.
- **Bytes come from git objects (F-FMT-2).** Base bytes come from `base_sha`'s
  tree, and head bytes from a tree object written from the worktree's declared
  paths. The tree is built through a throwaway index (`GIT_INDEX_FILE` in a
  temporary directory, on top of `HEAD`), because the worker never commits.
  - Only a regular-file blob (mode 100644 or 100755) counts.
  - A symlink entry is refused at either side, and git refuses to add a path
    beyond a symbolic link. A file under a symlinked directory is therefore
    `HEAD_ABSENT`.
  - No ref, no real index and no worktree file changes. The only effect is
    unreferenced, content-addressed objects.
- **Pinned version (F-FMT-1).** The formatter's version output must name the pin
  as a whole version token. A substring such as `1.2.30` or `1.2.3-rc1` for
  `1.2.3`, or output with no version, is `FORMATTER_VERSION_MISMATCH`.
- **Write scope.** Checked with the Controller's own root-anchored matcher
  (`pec.contracts.normalize_repo_path` and `path_allowed`). A path the matcher
  cannot parse counts as outside the scope.
- **The command ceiling is unchanged.** `validation_command.py` and its vendored
  copy are not touched, and the tests re-assert the pipe and inline-code refusals.
- **Open (CTO-QUESTION).** Making the Controller run the method in
  `verify_attempt`, and letting a task declare it, means extending the closed
  method enums and the compiler's normalizer. Those files are outside this
  lane's write paths:
  - `compile_campaign_source.py`;
  - the task-cards, source-contract and task-contract schemas;
  - `controller.py`;
  - the terminal-method sets in `blueprint.py`, `contracts.py` and
    `launchability.py`.
