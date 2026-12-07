# Lane COMPOSE-INTENT-2 — a newer intent's Problem does not reach sce#126 (DRAFT)

Repository: `Quantum-L9/Cursor-Governance`. Base: `origin/main` @ `f06b632`.
Authority: CTO ASSIGN (00:20 EST, 2026-12-07). Write paths:
`ops/scripts/compose_pr_body.py` and its tests, this lane spec. No merge.

## Repro (compiler CTO, sce#126 head d8ab80eb)

A fresh `.l9/pr/pr-intent.json` bound to the final HEAD, then
`authorize-release` and `PR_REMEDIATE=0 make pr`, left the earlier
intent-written Problem in the PR body.

## Findings so far (2026-12-07, before any fix)

1. Against current main (`compose_pr_body.py` after #1574, `257dc36b`), a body
   whose Problem was written by an intent carries a digest-stamped
   `PROBLEM-INTENT` region, and a newer HEAD-bound intent replaces it. That
   holds for the repro's exact shape (multi-line table, `#315 @ad53cb1`,
   ellipsis) after GitHub's CRLF storage and the trailing newline of
   `gh api --jq .body`: `ops/scripts/tests/test_compose_pr_problem_intent_repro.py`.
2. The refresh therefore misses only a body that never received the stamped
   region. Three candidates, which need the sce#126 evidence to separate:
   - (a) the Problem was written by an intent before #1574 merged, so it has
     no marker and cannot be told apart from a person's text;
   - (b) the worker's governance clone (`$HOME/.cursor-governance`, whose
     `compose_pr_body.py` `make pr` runs) predated `257dc36b`;
   - (c) `load_intent` refused the intent (a non-machine commit landed after
     the intent was written), so nothing was applied.

Status: blocked on the sce#126 evidence and a CTO decision for case (a).
