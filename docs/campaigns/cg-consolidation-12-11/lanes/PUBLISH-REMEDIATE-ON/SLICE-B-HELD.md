# PUBLISH-REMEDIATE-ON slice B — HELD, do not merge

Stacked on slice A (Quantum-L9/Cursor-Governance#2032). Published as a held PR under master
M-DIR-ALL-159 ("do NOT let work sit on local commits"); split by CTO M-ANS-CG-122.

## What slice B does

`cto_mode.py judge_brief` also refuses `PR_REMEDIATE=0` in a child brief's `## PUBLISH`
(`BRIEF_PUBLISH_STEP_MISSING`), and the MODE.yaml publication amendment, `commands/lcto.md` and
rules 48, 88 and 99 say so. `test_remediation_off_is_still_admitted_until_the_held_slice` is
replaced by refusal cases for `=0`.

## Why it is held

Four auditor-owned test files still use `PR_REMEDIATE=0 make pr` brief fixtures. With the
refusal live they fail, and the builder may not edit them: the coding-agent binding gate
refused `git apply` of the fixture change with

> coding-agent binding gate: .../tests/ops/autonomy/test_lcto_pec_mode.py is auditor-authored;
> this command changes it (...). A builder never edits, moves or deletes the auditor's tests

So both changes are carried here as patch files, not as live code, and this PR's tree stays
green.

| File | sha256 | Applies |
|---|---|---|
| `slice-b.patch` | `ecb404e78f0e9c562f310d63a0efa2d98c6e70e82cc35a8407ef9778989a6caf` | slice B code, tests and amendment text (reverse of slice A's split commit `d4453ce78`) |
| `auditor-files.patch` | `f26e76a0cfa46d14ade293d33d65595a6117ebcc1203121c82e99bb740726e41` | auditor-owned fixtures `=0` → `=1`: `test_cto_mode_launch_spec_acceptance.py`, `test_lcto_pec_mode_audit.py`, `test_cto_mode_read_only_preauth.py`, `test_lcto_pec_mode.py` |

## To land it

1. The auditor applies `auditor-files.patch` as its own test-only commit (AUD-PATCH-ROUTE,
   `git format-patch`); the builder takes it with `git am`.
2. The builder applies `slice-b.patch`, deletes this directory's two patch files and this note,
   runs the targeted tests and publishes; the PR title then drops "HELD".

Both patches pass `git apply --check` on this branch. With both applied (scratch copy), the
four auditor files plus `test_cto_mode_launch_spec_placeholder_audit.py` passed against the
refusal code (130 passed, 1 skipped for missing git history).
