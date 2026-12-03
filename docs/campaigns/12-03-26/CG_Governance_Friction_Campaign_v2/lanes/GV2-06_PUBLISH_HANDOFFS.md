# Lane GV2-06: The post-publish handoffs are written by the publish, not demanded after it

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-03-v2`, lane `GV2-06`, priority P2, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, the WRITE PATHS below. Base: `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` after GV2-02 has merged into that branch (both edit `ops/scripts/open_pr_after_gate.sh`; V2-BASE, not `origin/main`).

## OBJECTIVE

After every `make pr`, the Claude Stop hooks ask the session for `.l9/memory/handoff.json` and
`.l9/memory/governance-handoff.json` again, and reject the earlier ones by pull-request number, so a
CTO publishing several PRs answers the same demand each time. `session_debt.py handoff` already
generates both files deterministically (`rules/42-no-abandoned-work.mdc`). Generate them at the one
place that knows a PR was opened, so the Stop hook finds them current.

## EVIDENCE (origin/main `62b1a635`)

- C9 friction brief row 6: "The Stop hook required both handoff files again for the docs pull
  request, rejecting the earlier ones by pull-request number".
- Stop hooks: `environment/agents/adapters/claude-code/hooks/memory_writeback.py`,
  `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py` (`:17-18`, `:342`).
- Publish point: `ops/scripts/open_pr_after_gate.sh` (writes `.l9/pr/pr-summary.json` after open).
- Generator: `ops/autonomy/session_debt.py handoff --pr <n> --objective ... --status ...`.

## CHANGE

Diagnose first which hook rejects which file and by what key; record it in the PR body. Then, after
a PR is opened or updated, `open_pr_after_gate.sh` runs `session_debt.py handoff` for that PR with
the objective and status taken from `.l9/pr/pr-intent.json` / `pr-summary.json`, and the Stop hooks
accept a handoff whose PR number and head match the latest publish receipt. A handoff the generator
cannot write is reported and never blocks the publish.

## WRITE PATHS

- `ops/scripts/open_pr_after_gate.sh` (the post-open block only)
- `environment/agents/adapters/claude-code/hooks/memory_writeback.py`
- `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py`
- `environment/agents/adapters/claude-code/tests/test_publish_handoffs.py` (new)
- `docs/campaigns/12-03-26/CG_Governance_Friction_Campaign_v2/lanes/GV2-06_PUBLISH_HANDOFFS.md` (this spec)

## ACCEPTANCE

- After a simulated publish of PR N at head H, both handoff files exist, pass their contracts, and name PR N.
- With those files present, the Stop hooks issue no handoff demand for PR N at head H.
- A second publish (PR M) regenerates both for M; the hooks do not demand them again.
- A failing generator leaves the publish exit code unchanged and prints the failure.
- Existing tests for both hooks pass unchanged.

## NON-GOALS

- No change to what the handoff files contain (their contracts) or to the memory write path. No memory-repository change.

## PUBLISH

`PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2 PR_STACK= PR_REMEDIATE=0 make pr`; one PR against the campaign integration branch, not `main`; own it to ready-to-merge.
