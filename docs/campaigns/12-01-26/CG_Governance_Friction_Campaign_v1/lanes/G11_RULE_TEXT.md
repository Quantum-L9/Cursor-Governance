# Lane G11: Rule lines for separate release and publish calls, full-suite NOT RUN, consumer handoff

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G11` (RULE_TEXT), priority P3-LOW, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T5/C3, T11, C9 (doc), S6; merge-inventory lines in rule 48; master-role note (approved 8).
- Dependencies: after G08 and G19.

## OBJECTIVE

The compound-command refusal and the full-suite refusal are intended but no rule states them up front, so agents learn them by being denied; rule 42 says only governance workspaces are read.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/local_execution_gate.py:365-379`, `:686-695` (compound refusal, #933).
- `ops/autonomy/local_execution_gate.py:455-486,577-585,755` (full catalog refusal); `ops/autonomy/surface_profile.yaml:479-486`.
- `ops/autonomy/git_guardrails.py:906-920,2168-2195` (stash probe); `rules/54-context-sensitive-git-guardrails.mdc:52`.
- `rules/88-l4-local-autonomy.mdc:46-49`, `rules/48-make-pr-remediation.mdc`, `rules/42-no-abandoned-work.mdc`.

## PROPOSED FIX (one bounded change)

Rule 88 and 48: "`authorize-release` and `make pr` are two tool calls; never chain them"; rule 88: "a full `make test` is refused in a chat turn; report `full suite NOT RUN (gate)` with the scoped run and CI"; rule 42: consumer workspaces are read (after G08). Regenerate the projected llm-rules. Rule 48: remove the "(or `gh pr merge`)" alternative (`rules/48-make-pr-remediation.mdc:18-22`) and the hand-runnable REST `PUT …/merge` recipe (`:111-125`), keeping only the sentence that the gate recognises every transport; `stack_safe_merge.py --run` is the one merge tool. Rules 42/99: a master CTO authors no commits; anything it must keep goes through its own `make pr` (approved addition 8).

## WRITE PATHS

- `rules/88-l4-local-autonomy.mdc`
- `rules/48-make-pr-remediation.mdc`
- `rules/42-no-abandoned-work.mdc`
- `environment/generated/llm-rules/**` (regenerated only)
- `RULES-MANIFEST.*` (regenerated only)

## TESTS

- rule standard and manifest checks run by `make pr`

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
