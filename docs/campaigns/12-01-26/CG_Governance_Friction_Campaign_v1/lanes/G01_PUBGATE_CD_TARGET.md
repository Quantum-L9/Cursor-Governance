# Lane G01: First-publication gate judges the `cd` target, not the session cwd

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G01` (PUBGATE_CD_TARGET), priority P1-HIGH, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T7, X4.
- Dependencies: none.

## OBJECTIVE

`cd <other repo> && git push` is judged against the session's repository, so the first-publication gate can wrongly allow or wrongly deny a publication in another repository.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/first_publication_gate.py:384-438` `publication_forms` skips `cd` segments.
- `ops/autonomy/first_publication_gate.py:477-504` `_bind_root` honours only `-C`, `--git-dir`, `--work-tree`; `_static_dir` falls back to `Path.cwd()` at `:470`.
- `ops/autonomy/local_execution_gate.py:1056-1075,1223-1227` follow a leading `cd` only when `_same_repository(root, target)`.
- Repro (2026-11-30, this design session): `first_publication_verdict("cd …/t7/b && git push -u origin b", root=…/t7/a)` probed `t7/a`; `git -C …/t7/b push` probed `t7/b`.

- X4 (found while designing the auditor write path): `_open_pr_files` (`ops/autonomy/first_publication_gate.py:546-560`) reads PR files with `gh pr view --json files`, a GraphQL call this surface refuses (`docs/DEGRADED_MODE_CONTRACT.md:49`), and returns None; `_scope_expanding_files` then returns None (`:582-583`) and the ADR-0052 check is skipped. The same happens when neither `origin/<branch>` nor `@{u}` resolves (`:584-602`), e.g. in a single-branch clone. The File-Scope Invariant fails open on REST-only surfaces.

## PROPOSED FIX (one bounded change)

In `publication_forms`, carry a leading static `cd <dir>` (resolved with `_static_dir`) into `named_root` for the following segments. A dynamic `cd` target, `pushd`/`popd`, or any second `cd` before the push makes the repository unresolvable and fails closed (deny). X4: read PR files over REST (`gh api repos/{o}/{r}/pulls/{n}/files`, paged) and fetch the remote ref explicitly before diffing; an undeterminable file set or ref denies a push to an open PR (E6) instead of skipping the scope check.

## WRITE PATHS

- `ops/autonomy/first_publication_gate.py`
- `tests/ops/autonomy/test_publish_path_gate.py`

## TESTS

- two-repo case: `cd B && git push -u origin b` with session root A resolves repository B
- `cd "$X" && git push` (dynamic) denies as unresolvable
- existing `-C` / `--git-dir` cases unchanged

- X4: PR files unreadable over GraphQL ⇒ REST path used; unreadable over both ⇒ deny, not allow
- X4: single-branch clone with a new file outside the PR ⇒ denied as scope-expanding

## DECISION

none (tightens).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
