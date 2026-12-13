# Lane GATE-REFSPEC-FIX — campaign cg-consolidation-12-11

CTO session_017xwbxvJ7QdzetnFhzKPGCJ; master M-ASN-CG-296 item 6. Issues #1688, #1769, #1777,
#1784, #1820.

## Problem

The execution gate refused a fast-forward push written with a shell redirection, for example
`git push origin HEAD:<branch> 2>&1 | tail`, as a force-push: "source '2>&1' does not resolve to
a commit". Every reporter worked around it by dropping the redirection or splitting commands.

## Root cause

`ops/autonomy/command_parse.py` `_unwrap_text` adds, beside each segment, a peeled form built as
`shlex.join(shlex.split(segment))` (and the launcher peels do the same with `shlex.join`).
`shlex.join` quotes every word, so `2>&1` came back as the quoted argument `'2>&1'`. Every gate
that reads `unwrap_command` then saw an extra argument. `merge_gate._push_ancestry_detail` took it
for a refspec, could not resolve it as a commit, and denied the push as forced. Separately, the
push parsers built argv with `segment_words` (plain `shlex.split`), which also keeps redirection
tokens as words.

## Fix

- `command_parse._join_argv`: the peeled forms leave a redirection unquoted, so it stays a
  redirection (`_unwrap_text`, `_peel`).
- `command_parse.argv_words`: `segment_words` without the shell's redirections and their
  targets. It is byte-identical to `segment_words` for a segment that has none.
- The push-argument parsers use `argv_words`: `merge_gate._forces_push`,
  `merge_gate._push_ancestry_detail`, and `git_guardrails` git classification.
- `segment_words` is unchanged, so every judge that reads a redirection's own write still sees
  it; `rm` classification keeps every word.

## Acceptance criteria

- Each issue's exact push command, against a real remote where the push is a fast-forward, is
  not denied as a force-push.
- A forcing flag, a `+` refspec, a deleting refspec and a non-fast-forward are still denied with
  a redirection attached.
- `unwrap_command` never emits `'2>&1'` or `'>'` as a quoted argument; a quoted argument such as
  `-m 'a > b'` stays quoted.
- `git_guardrails.command_requires_human` judges a redirected push exactly as its plain form.

Tests: `tests/ops/autonomy/test_gate_redirect_not_refspec.py`.

## Not in this lane

Two other refusals named in the same reports have different causes and are untouched:
`: > $L` refused as an unreadable expansion and a `$PY` command word (#1777), and a multi-commit
`git cherry-pick` read as unreadable commits (#1784).
