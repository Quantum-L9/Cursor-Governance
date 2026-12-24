<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: generated_heal
tags: [pr, generated, merge, manifest]
owner: igor_beylin
status: active
version: 1.3.0
updated: 2026-12-19
/L9_META -->

# Generated-artifact heal

Same remediator publish path as source fixes: `publish_cycle.py` commits the heal, then `authorize-release` and the receipt's `make pr` (a stacked child PR when the heal touches a file outside the PR, ADR-0052). Not a second protocol.

Never `git merge origin/main` to "fix" a failing required check: that rule is about a failing check only. A branch that is merely behind its base is left alone unless its base requires an up-to-date head; `scripts/catch_up.py` decides and updates it (converge-laws law 22). A PR that conflicts is merged by its lane and its generated paths are healed here or through `ops/autonomy/regen_refresh.py` (which also owns the ADR index `docs/decisions/README.md`). Do not file-audit generated paths.

## Trigger (moved from `SKILL.md` at pack 6.0.0)

Not a second publish path. After any merge that touched generated paths — or whenever `.l9/pr/regen-required.txt` is non-empty — run `"$PWD/.venv/bin/python" ops/scripts/sync_generated_artifacts.py --force`, then `publish_cycle.py`, `authorize-release` and the receipt's `make pr`. Do not generate or validate a Program Execution manifest. File-by-file audit only for a non-generated unresolved path. `rules/53-pr-overlap-guardrail.mdc`.

## Classifier

After `git merge origin/main` (or GitHub `CONFLICTING`), list dirty / unresolved paths.

A path is generated when `ops/scripts/sync_generated_artifacts.py` `is_generated_path` is true.

File-by-file architecture audit is forbidden unless
the merge leaves an unresolved path that is **not** generated.

## Heal

```bash
"$PWD/.venv/bin/python" ops/scripts/sync_generated_artifacts.py --root . --force
```

Then `publish_cycle.py` (one commit) and the receipt's `make pr`, by the same scope rule. An unexpected Program Execution manifest is not a generated artifact this skill regenerates.

## Fail closed

A non-generated unresolved path is a real conflict. Diagnose that file. Publish by the same scope rule.
