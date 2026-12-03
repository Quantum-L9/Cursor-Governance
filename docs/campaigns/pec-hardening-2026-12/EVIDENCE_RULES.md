# Evidence rules — campaign `pec-hardening-2026-12`

Lane L5-P2D. These rules bind every status line, PR body, audit verdict and
campaign document that cites a commit or a test count.

## Why

Program Execution workers cited container-local SHAs that never reached
origin, and counted tests in worktrees carrying unmerged commits. A reader
could not check the first and could not reproduce the second.

## Rule 1 — a cited commit is on origin, or says it is not

Every commit of this repository named in evidence (7-40 hex characters) must
be reachable from a `refs/remotes/origin/*` ref, or from an evidence ref that
the document names and the reader can fetch.

A commit that is deliberately unpublished is allowed only when the same line
says `container-local`. Such a commit is evidence of nothing outside that
container; never cite it as the commit a claim rests on.

Check a document with:

```bash
python3 ops/scripts/validate_cited_commits.py <files...> [--evidence-ref <ref>...]
```

Exit 0 means every cited commit present in the clone is reachable. Exit 1 names
file, line and SHA for each unreachable or ambiguous citation. Exit 2 means the
run could not be evaluated (unreadable file, no origin ref, unresolvable
evidence ref) and is not a pass. In a shallow clone the validator says so:
commits outside the fetched history are unknown there and are not verified.

## Rule 2 — every test count names how it was produced

A test count is valid evidence only when it states all three:

| Field | Example |
|---|---|
| Command | `.venv/bin/python -m pytest -q tests/ops/scripts/test_validate_cited_commits.py` |
| Selection rule | "the file that owns the change" / "`-k reachab`" / "full suite (CI job `test`)" |
| Exact commit | the full SHA the tree was at when the command ran |

A count without its command, selection rule or commit is a number, not
evidence.

## Rule 3 — a count from unpublished commits is labelled

If the worktree that produced a count carried any commit not on origin
(`git log origin/<base>..HEAD` non-empty and not pushed), the count is
labelled `container-local` and names that HEAD. It does not stand for the
published PR head until it is re-run, or CI runs, at a commit origin carries.
Rule 1 then applies to the SHA it cites.

## Not in scope

No gate or hook enforces these rules yet. Wiring the validator into a gate is
a follow-up proposed to the CTO.
