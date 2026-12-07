# Lane L5-P2D — evidence hygiene: cited commits must be on origin
Brief-Kind: builder

## EVIDENCE
PEC workers cited container-local SHAs that never reach origin, and counted tests in worktrees carrying unmerged commits. Reference implementation from the compiler campaign: "Fail when a document cites a commit of this repository that origin does not carry. Every 7-40 hex token that names a commit object must be reachable from refs/remotes/origin/* (or an explicitly fetched evidence ref) unless the same line marks it "container-local". Non-commit tokens are skipped." Core: for each token where `git cat-file -t tok` == commit, require `git merge-base --is-ancestor <full> <ref>` for some origin ref.

## WRITE PATHS
- `ops/scripts/validate_cited_commits.py` (new)
- `tests/ops/scripts/test_validate_cited_commits.py` (new)
- `docs/campaigns/pec-hardening-2026-12/lanes/L5-P2D.md` (spec)
- `docs/campaigns/pec-hardening-2026-12/EVIDENCE_RULES.md` (new)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L5-P2D.md`
- `validate_cited_commits.py <files...> [--repo <path>] [--evidence-ref <ref>...] [--json]` exits non-zero and names file, line and sha for every cited commit object of the repository not reachable from any `refs/remotes/origin/*` or a named evidence ref, unless that line marks it `container-local`.
- Tokens that are not commit objects (other hex, tree/blob ids, unknown objects) are skipped and never fail the run; abbreviated SHAs are resolved to full.
- Tests build a temporary repository with a fake origin and prove: reachable passes, unreachable fails, `container-local` on the same line passes, a non-commit hex passes, an ambiguous short sha is reported, not crashed.
- `EVIDENCE_RULES.md` states the counting rule: every test count names its command, its selection rule and the exact commit it ran at, and a count from a worktree with commits not on origin is labelled as such.
- No gate or hook is wired in this lane; wiring is proposed in the PR body as a follow-up for the CTO.
