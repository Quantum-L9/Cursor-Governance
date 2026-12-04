<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-SHADOW — phase S, wave 1, READY_STACKED

- Repository: `l9-ci-core`
- Base: `stacked on PR #420 head ad1f9e6df2d94ed3e3c10f4159cef479fa81373d (PR_STACK=auto)`
- PR ownership: new branch
- Order dependencies: PR #420 (existing owner)
- Work units (V3): CO-02
- Acceptance cases: S02, S09
- Findings: F03, DX03, NF01

## Required behaviour

On top of #420's v2 snapshot, add schema `l9.shadow-mismatch-snapshot/v3` that keeps per-run records only inside the exit window and folds older runs into aggregate counts plus a run-id watermark, so dedup stays exact. Reading: v3 as is; v2 (#420) converts losslessly to v3 on first write; v1 keeps #420's behaviour (treated as absent and re-read from logs), so totals restart from the log rescan only when the last posted snapshot is v1. #420's own diff is not edited.

## Allowed write scope

- tools/shadow_mismatch.py (render/run snapshot bounding)
- tests/tools/test_shadow_mismatch.py

## Read-only dependencies

- .github/workflows/shadow-mismatch.yml

## Prohibited

- new storage service
- silent loss of counts
- editing #420's diff
- any consumer-visible change (D19)

## Witnesses

- Known-bad: 1,000 synthetic records with reasons render under ISSUE_BODY_LIMIT and totals equal the unbounded count
- Known-good: 170-record fixture output unchanged in the window; duplicate run ids never double-count

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/tools/test_shadow_mismatch.py
- make test

## Acceptance

Scheduled shadow-mismatch run on main after merge succeeds (run id); when the prior snapshot is v2, totals continue from it; the posted body stays under ISSUE_BODY_LIMIT.

## Stop conditions

- #420 closes or changes schema again: re-base on its final head
- A durable store beyond the rolling issue becomes necessary (owner decision)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
