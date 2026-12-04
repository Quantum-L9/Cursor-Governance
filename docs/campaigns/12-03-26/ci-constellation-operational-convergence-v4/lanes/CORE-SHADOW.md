<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-SHADOW — phase S, wave 1, READY_STACKED

- Repository: `l9-ci-core`
- Base: `stacked on PR #420 head ad1f9e6df2d94ed3e3c10f4159cef479fa81373d (PR_STACK=auto)`
- PR ownership: new branch
- Order dependencies: PR #420 (existing owner)
- Work units (V3): CO-02
- Acceptance cases: S02, S09
- Findings: F03, DX03, NF01

## Frontier (amendment A1)

- Rank: 4 (with CORE-419, CORE-SHADOW, SDK-154, S-MYPY)
- Objective: Core/SDK stabilization, no consumer ripple (D19)
- Unlocks: S03-S05, S09, S10
- First real consumer: fleet PR checks
- Remaining blocker: CORE-SHADOW stacks on #420 (existing owner) (owner: Core #420 owner)

## Required behaviour

On top of #420's v2 snapshot add `l9.shadow-mismatch-snapshot/v3`. Keep per-run records for the newest runs inside a named retention constant (`RETAIN_DAYS`; distinct from `EXIT_HOURS`, which stays the minimum duration of the exit criterion). Fold older runs into an aggregate that keeps everything `tally()` needs: the set of PR keys (or a digest per key), per-verdict counts, `first`/`last` timestamps, and the set of folded `(run_id, attempt)` pairs or a watermark over both. `tally()` over aggregate plus window must equal `tally()` over the full history. Reading: v3 as is; v2 converts losslessly on first write; v1 keeps #420's behaviour (treated as absent, re-read from logs). #420's own diff is not edited.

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

- Known-bad: at #420's head, 1,000 synthetic records raise `CounterError` (snapshot no longer fits); a PR whose runs straddle the fold and a re-run attempt of a folded run each change the tally if the fold drops PR keys or attempts
- Known-good: after the change: 1,000 records render under ISSUE_BODY_LIMIT; tally over aggregate + window equals tally over the full history for the straddling-PR and re-run fixtures; the 170-record fixture is unchanged

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/tools/test_shadow_mismatch.py
- make test

## Acceptance

Lane tests prove the equality above at the stacked head. The scheduled-run proof on main follows a merge, which this campaign does not authorize (D24); it is recorded as follow-up evidence for S09.

## Stop conditions

- #420 closes or changes schema again: re-base on its final head
- A durable store beyond the rolling issue becomes necessary (owner decision)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
