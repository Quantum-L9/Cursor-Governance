# Lane GV2-03: The overlap gate honours a repository's declared regenerated files

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-03`, priority P1.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` (V2-BASE; not `origin/main`).

## OBJECTIVE

A consumer repository that regenerates a file on every change (Website-Bot
`config/stage-version-manifest.json`) gets a textual conflict between every pair of PRs touching it,
and the overlap gate blocks each publish. Cursor-Governance already solves this for its own generated
paths with `.gitattributes` `merge=l9-generated` and `GENERATED_PATH_PREFIXES`. Extend the exemption
to paths the repository itself declares with that attribute, read from the base, so a PR cannot
exempt itself.

## EVIDENCE (origin/main `62b1a635`)

- `ops/scripts/pr_overlap_check.py:56-62` imports `GENERATED_PATH_PREFIXES`; `:129-134`
  `is_generated_prefix_path` is the only exemption; the base probe (`base_conflicts`, `:343`) and the
  open-PR probe both use it.
- Merge driver: `ops/scripts/git_merge_driver_generated.sh`, registered by
  `ops/scripts/ensure_git_merge_drivers.sh`; rule `rules/53-pr-overlap-guardrail.mdc` "Generated artifacts".
- Friction: C9 brief row 12 ("about 40 minutes of rerouting; an agent's permission check refused
  `PR_OVERLAP=ignore`").

## CHANGE

A path is generated for the overlap gate when either it matches `GENERATED_PATH_PREFIXES` (unchanged)
or the workspace repository's `.gitattributes` at the fetched base ref assigns it `merge=l9-generated`
(`git check-attr --source=<base>` or an equivalent read of the base blob; never the working tree or
HEAD). Unreadable attributes are not an exemption (fail closed to "not generated").

## WRITE PATHS

- `ops/scripts/pr_overlap_check.py`
- `ops/scripts/tests/test_pr_overlap_declared_generated.py` (new)
- `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/GV2-03_OVERLAP_DECLARED_GENERATED.md` (this spec)

## ACCEPTANCE

- In a fixture repository whose base `.gitattributes` declares `config/manifest.json merge=l9-generated`, two branches that conflict only on that file pass both the base probe and the open-PR probe (exempt, reported as generated).
- The same fixture with the attribute added only on HEAD (not on the base) still blocks.
- A conflict on any undeclared path still blocks, exactly as before.
- When the attribute read fails, the path is treated as not generated (the gate blocks), and the output names the failure.
- Existing overlap tests (`ops/scripts/tests/test_pr_overlap_check.py`, `tests/ops/scripts/test_pr_gate_overlap_routing.py`) pass unchanged.

## NON-GOALS

- No change to `PR_OVERLAP` policy values, telemetry fail-closed behaviour or stacking. No consumer repository edit.

## PUBLISH

`PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2 PR_STACK= PR_REMEDIATE=0 make pr`; one PR against the campaign integration branch, not `main`; own it to ready-to-merge.
