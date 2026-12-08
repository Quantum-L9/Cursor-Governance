# PE-D — Program Execution hardening: container build tools, cited-commit replies, evidence gaps

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
CTO: session_01X2K62HQm161oxvQHXctmSb. Operator decisions of 2026-12-08 (CL3-CL13 in
the campaign ledger) are binding.

## Task

| Issue | Defect (re-verified against origin/main `a1c2544`) | Fix |
|---|---|---|
| #1401 | The `default` PEC container target's toolchain venv has no `build`, `setuptools` or `wheel`, so a task that builds a wheel fails in validation; a worker cannot pip install. | `environment/program-execution/container/pec-container.yaml` `targets.default.python_packages` pins `build==1.5.0`, `setuptools==84.2.1`, `wheel==0.48.0`. `environment/program-execution/MANIFEST.json` regenerated for the new digest. |
| #1473 | `skills/l9-pr-remediation/scripts/reply_threads.py` posts a review reply citing a commit origin does not carry. | Before any GitHub write, every reply body and batch summary is judged by `ops/scripts/validate_cited_commits.py` (new in-process `scan_texts`). An unpublished citation is refused; a check that cannot run is refused (fail closed). The validator gains `--body-file` and `--stdin`. Documented in `skills/l9-pr-remediation/references/review-replies.md`. |
| #1448 | A campaign could not declare an evidence ref (e.g. `pull/62/head`); program worktrees had no named local ref for it. | Campaign-source field `evidence_refs: [{name, ref}]`. The runner fetches each from origin into `refs/l9/evidence/<name>` in the program worktree at checkout, on the rendered-plan path and on resume; task worktrees share the refs. Unservable ref: `EVIDENCE_REF_UNAVAILABLE`. Intake refuses a repeated name. |
| #1470 | Evidence specimens a campaign cited were stale against the revision it ran on; nothing recorded or checked a specimen's revision. | Campaign-source field `specimens: [{id, target_id, path, revision, blob}]`. `preflight_campaign_source_document` (shared by `campaign-check-input` and `run_campaign`) reads the target checkout: the blob must be the file at `revision`, and still be there at the target's `expected_revision` (HEAD when unpinned). Otherwise the source is refused as stale. No checkout: a warning, never a pass. |

## Acceptance criteria

1. The default target installs build, setuptools and wheel at pinned versions;
   `tests/environment/program-execution/test_pec_default_target_build_tools.py` fails on main.
2. `reply_threads` refuses an off-origin commit citation and fails closed when it cannot
   check: `tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py`,
   `tests/ops/scripts/test_validate_cited_commits_sources.py`.
3. #1448: `environment/program-execution/scripts/tests/test_pec_evidence_refs.py` fails on main.
4. #1470: `environment/program-execution/scripts/tests/test_pec_specimen_currency.py` fails on main.
5. PE digest manifests (`MANIFEST.json`, `core/MANIFEST.yaml`) regenerated and validated.

## Out of scope

Closing issues (the CTO closes them after verification). The full suite is CI's.
