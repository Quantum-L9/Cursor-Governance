# Archived skills

Retired skill packs live here — **not** under the live `skills/` discovery root.

## Law

Deprecated skills **must not** remain as top-level `skills/<name>/` directories.
They must be:

1. Moved here via `git mv skills/<name> skills/_archived/<name>`
2. Removed from `AUTONOMY_MANIFEST.yaml` tiers (never auto- or explicit-invoke)
3. Dropped from adapter reconcile / skill-registry generation
4. Referenced only as historical comparison under `skills/_archived/`

Live discovery surfaces (`skills/*/SKILL.md`, Cursor plugin skills root, Claude
adapter symlinks) must never see archived packs.

**Operating skill:** `l9-wire-into-repo` owns unwire/deprecate/deregister
(`references/validation-unwire.md`). Do not invent a parallel retirement path.
Skill archival is one specialization of unwire — other artifact classes retire
under their own lifecycle contract.

## Contents

| Pack | Why it is still here |
|---|---|
| `l9-pe-campaign-activate/` | Program Execution's compile library, read by path from `environment/program-execution/scripts/run_campaign.py`. Not a skill. |
| `l9-pe-nuggets/` | Program Execution nugget extraction, read by path from `run_campaign.py`. Not a skill. |

Every directory under `skills/_archived/` must appear in this table.

Thirteen retired packs were deleted on 2026-12-22 (CG-ARCHIVE-RETIREMENT-01).
Their names, successors and recovery revision are in
`reports/archive-retirement/retirement-receipt.json`. A newly retired pack may
still be moved here first; delete it once nothing reads it.
