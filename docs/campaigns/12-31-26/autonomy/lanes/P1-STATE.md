# P1-STATE: one writer for each piece of state shared by root and Program Execution

Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-STATE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

## CONTEXT

"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal.

Two places cross that line in shared state:

1. PE writes a root file. `environment/program-execution/scripts/run_campaign.py` edits `ops/autonomy/surface_profile.yaml` in two places: it registers a campaign through `patch_surface_profile`, taken from the archived skill script `skills/_archived/l9-pe-campaign-activate/scripts/compile_activation_files.py`, and it later marks the campaign in progress. The file carries a `campaign_execution.campaigns` roster of five entries; `environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml` carries its own, larger list. Each file calls the other its companion.
2. Root reads PE's database. `ops/autonomy/operator_merge_instruction.py` (`read_decision`, `DECISION_DB`) opens `<L9_ROOT>/programs/<program>/runtime/state.sqlite` to find the revision of a decision the operator accepted by typing "accept decision <id>".

The audit behind this is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26` (do not open L9-ROLE-GRANTS-Design-Pack.zip). Do not repeat it; re-check what you use against current origin/main.

## WRITE PATHS

- `environment/program-execution/scripts/run_campaign.py`
- `environment/program-execution/scripts/campaign_authority.py`
- `environment/program-execution/scripts/validate_campaign_promotion.py`
- `environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml`
- `environment/program-execution/scripts/tests/` (tests of the files above)
- `ops/autonomy/surface_profile.yaml` (the `campaign_execution.campaigns` roster and its comments only)
- `tests/ops/autonomy/test_surface_profile.py`
- `tests/ops/autonomy/test_operator_decision_acceptance.py`
- `docs/campaigns/12-31-26/autonomy/lanes/P1-STATE.md` (this spec)
- PE manifest files and the projected rule file `environment/generated/llm-rules/zz-autonomy-surface-override.md`, only when their existing generators rewrite them because of this change

`ops/autonomy/operator_merge_instruction.py` is read-only for you until the CTO answers the question described in part 2.

## SPEC

Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-STATE.md` in the same pull request.

Part 1, the profile writer:

- First establish who reads `campaign_execution.campaigns` in the surface profile and whether membership permits anything. State the answer with file and line. If membership permits a run that would otherwise be refused, it is authority: change nothing, and write a CTO-QUESTION with the evidence.
- If it permits nothing, the roster becomes PE's own data. PE keeps it only in `CAMPAIGN_EXECUTION_POLICY.yaml`, reads it there, and stops writing the surface profile in both places. Every entry that is only in the surface profile today is carried over; none is lost.
- The rest of the `campaign_execution` block stays in root exactly as it is. It is the standing authority PE reads and refuses to run without. Its stage, invocation, publication, merge and autonomy fields do not change.
- Correct the two companion comments so that each file states what it owns.
- Do not edit the archived skill script; stop calling the function instead.

Part 2, the decision reader: analysis, and a change only after an answer.

- This code decides whether an operator's typed acceptance is recorded, so it is a permission check. Its behaviour must not change in this lane.
- Establish what happens when PE, the programs folder or the database is absent, and add tests that pin it: no error in unrelated prompt handling, no acceptance recorded, and a readable note.
- Report whether the read can go through an interface PE provides without changing what is accepted, at which revision, or by whom. Write that as a CTO-QUESTION with your recommendation. If the answer is that it cannot, the disposition is BLOCKED and the read stays.

Acceptance criteria:

- After a PE campaign registers and starts in a test fixture, `ops/autonomy/surface_profile.yaml` is byte-identical to before, and a test asserts it.
- The union of campaign ids in the two files before the change equals the ids in `CAMPAIGN_EXECUTION_POLICY.yaml` after it, and the pull request lists them.
- `campaign_authority.py` still refuses to run when the `campaign_execution` block is absent, has an unknown stage or allows merging; those existing tests pass unchanged.
- `validate_campaign_promotion.py` gives the same verdict for every existing campaign as before, or the pull request explains each difference.
- Tests pin the decision reader's behaviour with the database absent, unreadable and present.
- The pull request names the revert point and says what a running campaign will notice.

## NON-GOALS

- Changing who may start a campaign, accept a decision, publish or merge. Grant work is outside this campaign.
- `ops/autonomy/pec_fill.py`, `environment/program-execution/container/`, `ops/autonomy/cto_campaign.py` and `environment/contracts/autonomy/MANIFEST.yaml`: lane P1-FILL owns them.
- The boundary guard test and its allowlist: lane P1-GUARD owns them. If it has merged when you publish, merge main into your branch and check your change passes it.
- `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, gates, hooks, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`.

## PUBLISH

Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Own the pull request until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the pull request number and head. Never merge.

## REPORT

Your first CTO-STATUS carries the coding-agent mode JSON. Do not change code before it says ACTIVE. The mode and any blocker come first; after that report blockers, questions and completion only.
