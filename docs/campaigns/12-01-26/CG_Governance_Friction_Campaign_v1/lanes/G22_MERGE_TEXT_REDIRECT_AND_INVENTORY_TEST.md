# Lane G22: Redirect every other merge instruction to `stack_safe_merge.py`; an inventory test proves it

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G22` (MERGE_TEXT_REDIRECT_AND_INVENTORY_TEST), priority P2-MEDIUM, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: operator merge-tool ruling (text side); conformance proof.
- Dependencies: after G19, G02, G10, G11 (the scan must find nothing left in their files).

## OBJECTIVE

Live text still tells agents to merge another way, most of all the `l9-pipeline-orchestrator` skill (MCP `merge_pull_request` / `enable_pr_auto_merge`).

Operator instruction (verbatim): "Merge tool should be safe merge Py script. Same used by all. Pr remediation calls it. Wire that as the merge tool remove whatever's there now."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `skills/l9-pipeline-orchestrator/SKILL.md:56-58,61-64,70`; `README.md:53,74,80,88-96`; `automerge_gate.py:13-14`; `apply_branch_protection.py:17,209,216`; `branch_protection.example.yaml:24`.
- `ops/autonomy/surface_profile.yaml:518-527` ("(or `gh pr merge`)").
- `skills/l9-bounded-autonomy/references/doctrine-map.md:20` (`Bash(gh pr merge:*)` allow framing).
- `skills/l9-pr-remediation/references/run-contract.md:115`.
- `learning/failures/learned-lessons-corpus.md:637,656` ("✅ CORRECT `gh pr merge … --squash`"); `learning/failures/repeated-mistakes.md:116,239`; `learning/graphiti-episodes/repeated-mistakes.episodes.json:63`.
- `docs/plans/backlog/pipeline_assembly_fill_25e09ac8.plan.md:589` and its `docs/plans/pending/` copy.
- Already correct (keep): `skills/l9-pr-remediation/SKILL.md:63,180,205,210-219`; `ops/autonomy/cto_train.py:421-435`; `ops/autonomy/pr_fleet.py:807-823`; `commands/lcto.md:132-133`.
- Owned elsewhere in this campaign: rule 48 (G11), `docs/DEGRADED_MODE_CONTRACT.md:50` (G10), MODE.yaml (G03a), root files (G21). Archived (`skills/_archived/**` 2 hits, `commands/_archived/**` 2 prohibitions): left as history.

## PROPOSED FIX (one bounded change)

Rewrite each live instruction to `stack_safe_merge.py --run` (or remove it), and add `tests/ops/autonomy/test_single_merge_path_inventory.py`: a repository-wide scan for merge transports and merge instructions that fails on any hit outside an explicit allowlist (the tool, `merge_gate` recognisers, deny lists, tests, archived and historical files, ADRs, changelog), and asserts that `l9-pr-remediation` and `cto_train.py` call `stack_safe_merge.py`.

## WRITE PATHS

- `ops/autonomy/surface_profile.yaml`
- `skills/l9-pipeline-orchestrator/**`
- `skills/l9-bounded-autonomy/references/doctrine-map.md`
- `skills/l9-pr-remediation/references/run-contract.md`
- `learning/failures/learned-lessons-corpus.md`
- `learning/failures/repeated-mistakes.md`
- `learning/graphiti-episodes/repeated-mistakes.episodes.json`
- `docs/plans/backlog/pipeline_assembly_fill_25e09ac8.plan.md`
- `docs/plans/pending/pipeline_assembly_fill_25e09ac8.plan.md`
- `tests/ops/autonomy/test_single_merge_path_inventory.py` (new)

## TESTS

- inventory test fails on a planted `gh pr merge` instruction in a skill fixture and passes on the tree
- `skills/l9-pr-remediation/scripts/self_test.py` unchanged and green

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
