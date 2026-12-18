<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: generated_heal
tags: [pr, generated, merge, manifest]
owner: igor_beylin
status: active
version: 1.1.0
updated: 2026-12-18
/L9_META -->

# Generated-artifact heal

Same remediator publish path as source fixes: `make precommit-repo`, commit, and publish via `git push` when every touched file is already in the PR diff, or via `PR_STACK=auto PR_REMEDIATE=0 make pr` when the heal touches a file outside it (ADR-0052). Not a second protocol.

Never `git merge origin/main` to "fix" a failing required check. After the oldest ready PR merges, remaining heads may catch up only to heal generated companions, then regen. Do not file-audit generated paths.

## Trigger (moved from `SKILL.md` at pack 6.0.0)

Not a second publish path. After any merge that touched generated paths — or whenever `.l9/pr/regen-required.txt` is non-empty — run `"$PWD/.venv/bin/python" ops/scripts/sync_generated_artifacts.py --force`, then `make precommit-repo`, commit, and `git push` (or `PR_STACK=auto make pr` if new files touched). Do not generate or validate a Program Execution manifest. File-by-file audit only for a non-generated unresolved path. `rules/53-pr-overlap-guardrail.mdc`.

## Classifier

After `git merge origin/main` (or GitHub `CONFLICTING`), list dirty / unresolved paths.

A path is generated when `ops/scripts/sync_generated_artifacts.py` `is_generated_path` is true.

File-by-file architecture audit is forbidden unless
`git diff --name-only --diff-filter=U` lists a path that is **not** generated.

## Heal

```bash
"$PWD/.venv/bin/python" ops/scripts/sync_generated_artifacts.py --root . --force
```

Then `PR_BASE=origin/main make precommit-repo`, one commit, and publish by the same scope rule. An unexpected Program Execution manifest is not a generated artifact this skill regenerates.

## Fail closed

A non-generated unresolved path is a real conflict. Diagnose that file. Publish by the same scope rule.
