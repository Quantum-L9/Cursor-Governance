# Lane TRAILER-PARSE — CG-ARC-01: the auditor trailer counts only as a real git trailer

Campaign: CG-ARC-01 (small). Repository: Quantum-L9/Cursor-Governance.
Assigned 2026-12-07 01:38 EST by CTO ASSIGN TRAILER-PARSE.
Branch: `agent/arc-l/trailer-parse` from `origin/main` @ `4dedae8`.
Governance-sensitive: this changes a validator (`ops/autonomy/session_role.py`),
so L9-ORG-007 applies. It needs explicit authorization from an authorized human
owner before merge. This lane does not merge.

## Defect

`session_role.auditor_commits` (line 294 at 4dedae8) and
`session_role._auditor_touched` (line 389) counted a commit as auditor-authored
when any line of its body equalled `L9-Session-Role: auditor`. A builder commit
that quoted the trailer on a line of its own would protect its own tests from
every later builder.

## Fix

- Both sites call one shared helper, `_carries_auditor_trailer`. It counts the
  marker only inside the message's final trailer block.
- The block is found by an in-process port of git's `find_trailer_block_start`
  (trailer.c), which is what `git interpret-trailers --parse --no-divider` does:
  - the title paragraph is never trailers;
  - the last paragraph counts when every line in it is a trailer, or when it
    holds a git-generated trailer and at least a quarter of its lines are
    trailers;
  - continuation lines join the trailer above them;
  - tokens match case-insensitively.
- The parse is in-process on purpose. A first version shelled out to
  `git interpret-trailers` once per candidate commit. That broke the authorship
  budget contract in
  `tests/ops/autonomy/test_coding_agent_binding_gate_budget.py`: one `ls-files`,
  one `log`, at most five git calls per decision. A test cross-checks the port
  against real `git interpret-trailers --parse` instead.
- Fail-closed paths are unchanged: a `git log` that cannot answer still raises
  `AuthorshipUnknown`, and callers still fail closed. The in-process parse is
  total and cannot fail.

## Acceptance criteria

1. A real final trailer makes a commit auditor-authored at both sites.
2. The trailer quoted mid-body, in prose, or in a non-final paragraph does not.
   Tested at both sites against real git history.
3. The fc51aa18 message, committed verbatim as
   `tests/ops/autonomy/fixtures/commit_message_fc51aa18.txt`, is not
   auditor-authored, and neither is that message with the trailer on a line of
   its own.
4. The parse agrees with `git interpret-trailers --parse --no-divider` on every
   message in the test corpus, and it runs no git process.
5. No existing test is edited, skipped or weakened. The session-role, binding,
   role-gate and auditor-authored suites pass.

## Finding outside this lane (reported, not changed)

`tests/ops/autonomy/test_auditor_authored_gate.py` is misclassified through the
other authorship route: `_has_marker` (session_role.py:300-311 at 4dedae8)
matches `l9-auditor-authored` as a substring anywhere in the file's first lines,
and that test's docstring names the marker at line 4. No commit touching the
file has a trailer line, so `auditor_commits` returns `[]` for it both before and
after this lane. This lane does not change the marker rule. It is reported as a
CTO-QUESTION.
