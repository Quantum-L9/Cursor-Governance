# CG-AUTONOMY-COLLISION

Campaign MASTER-CONT-2026-12-14. Assigned by the Master CTO
(session_013kCcgM3ztiQcyRSB7YF8YD, MC-A274 CTO ASSIGN). Fix-first lane on
Quantum-L9/Cursor-Governance. The spec below is the ASSIGN's text, recorded
verbatim so the lane's single pull request carries it with the code.

## SPEC

Defect: required `Analyze (central Core)` is red on CG PRs. Example: run
49619495557, job 152810579550, on #2136. `make test-fast` collects
autonomy/tests before
environment/program-execution/peer_execution/autonomy/tests/test_cli.py. Two
packages are named `autonomy`, so the second module resolves `autonomy.cli` to
the repo-root autonomy/cli.py and fails with ImportError: cannot import name
'command_init'. Reproduce at main 6067eef5:
`PYTHONPATH=$PWD python -m pytest autonomy/tests environment/program-execution/peer_execution/autonomy/tests/test_cli.py`
gives 1 collection error; either path alone passes.

### Acceptance

- That reproduction command collects and passes. `make test-fast` collects with
  no errors.
- Fix the root cause: give the peer package a unique import identity, or
  otherwise make module resolution deterministic. Do not skip, deselect or
  reorder tests to hide the collision, and do not change any test's assertions.
- Every importer of the renamed or relocated module is updated, with grep
  evidence that none remain. Targeted suites for both packages pass.
- The lane spec file is committed with the code, in one PR.

## PUBLISH

`python3 ops/autonomy/l4_local.py authorize-release`, then as a separate call
`PR_REMEDIATE=1 make pr`. Own the PR until it is green, then write
`CTO-STATUS: ready-for-audit <pr> <head>`. The CG auditor audits it. CG merges
are Founder-reserved.
