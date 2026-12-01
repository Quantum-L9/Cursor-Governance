# Lane G24: Skill router: word-boundary phrase matching; score only user-authored text

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G24` (ROUTER_FALSE_HINTS), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: approved addition 7.
- Dependencies: none.

## OBJECTIVE

`explicit_hint` fires on file paths and on text that is not the user's: harness notifications and subagent hand-backs. This design session saw it repeatedly (`l9-bounded-autonomy`, `l9-pr-remediation`, `l9-issue-remediation` hinted on agent reports).

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/skill_routing/route_prompt.py:83-88` `phrase_hit` is a raw substring test (`norm_phrase in prompt`); `:64-65` `normalize` keeps `/ . _ - #`; `:96-107` edit-distance ≤2 window.
- `ops/skill_routing/route_prompt.py:164-181` (+20 on a bare name/slug mention `:171-177`), `:184-193` `_hint_gate` (one hit passes when `required_any` exists), `:285-297` thresholds 8/6.
- `environment/agents/adapters/claude-code/hooks/user_prompt_skill_router.py:74,79,88-95` scores the whole payload prompt; `ops/hooks/before_submit_skill_router.py:75-80,152` the same.
- `skills/AUTONOMY_MANIFEST.yaml:248-271` (`pr_analysis`, no `required_any`), `:275-292`, `:764-783` (`/autonomy` in both required and positive), `:787-806` (`/ff` in both).
- Repro (2026-12-01): "See ops/autonomy/pr_board.py line 40" ⇒ `l9-bounded-autonomy` hint (score 8); "run the diff/ffmpeg helper" ⇒ `l9-repo-sync` (8); an agent report naming a PR, merge authority and `ops/autonomy/pr_board.py` ⇒ `l9-pr-remediation` (44). `ops/skill_routing/tests/test_route_prompt.py` passes today (2 passed, 36 subtests).

## PROPOSED FIX (one bounded change)

(1) `phrase_hit` on token boundaries; a `/`-phrase matches only at prompt start or after whitespace and not inside a path. (2) One shared `ops/skill_routing/user_text.py` that strips harness envelopes (task-notification, system-reminder, command blocks, agent hand-backs), fenced code and quoted pastes; both adapters call it and return no route when nothing remains. (3) explicit_only hint gate: a slash token cannot satisfy both `required_any` and a positive; the name/slug bonus counts only for an imperative invocation. (4) Manifest negatives for `pr_analysis` / `pr_remediation_until_green`; regenerate the registry.

## WRITE PATHS

- `ops/skill_routing/route_prompt.py`
- `ops/skill_routing/user_text.py` (new)
- `environment/agents/adapters/claude-code/hooks/user_prompt_skill_router.py`
- `ops/hooks/before_submit_skill_router.py`
- `skills/AUTONOMY_MANIFEST.yaml`
- `ops/generated/skill-registry.json` (regenerated only)
- `ops/skill_routing/tests/skill_routing_cases.json`
- `ops/skill_routing/tests/test_route_prompt.py`
- `environment/agents/adapters/claude-code/tests/test_skill_router.py`
- `environment/agents/adapters/claude-code/tests/test_cursor_skill_router.py`

## TESTS

- the four repro prompts ⇒ no route
- `/ff`, `/autonomy`, `/pr 812` ⇒ still route
- task-notification and hand-back payloads ⇒ no additionalContext
- `test_characterization.py`, `test_scale.py` green

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
