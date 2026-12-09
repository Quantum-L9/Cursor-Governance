# End-session brief 2 of 3: governance friction (ci-core-analyze-01 sub-CTO)

Session `session_01X2K62HQm161oxvQHXctmSb` · 2026-12-08 · halted under [M-163].

Each item below is friction that cost time today, with the workaround used. Nothing here was routed around a gate.

1. **Host session-start limit.** `create_session` returned "start was refused for a limit" for PE-HARDEN and CORE-IDENTITY-CHECK (21:13Z). The sessions were created but never ran. Workaround: none; they were archived at the halt. Next: launches are capacity-bound, so archive stood-down builders before launching new ones. Each launch result needs checking for this note.
2. **The CTO binding gate refuses Bash writes it cannot statically resolve.** A loop with `$n`/`$p` in the output path, or a python `-c` that writes to scratch, is refused ("a CTO does not code"). Workaround: literal commands per file; the Write tool for `.l9/**`.
3. **`launch-spec` refuses a brief whose `## SPEC` lacks a lane-spec `.md` path** (BRIEF_SPEC_ACCEPTANCE_MISSING). Its refusal JSON names only the code, so the fix had to be found in `cto_mode.py:24-37`. Next: put the expected form (`Spec file: docs/campaigns/<c>/lanes/<LANE>.md`) in the refusal text.
4. **`launch-spec` emits no `prompt`;** the CTO must paste the brief as the seed prompt by hand. That is error-prone and duplicates the brief.
5. **Ready lines go stale when a head moves** (CG#1694 moved after its READY line went out, and the line had to be voided). Ready lines should carry an explicit "void if head != X" that the master checks at merge time. stack_safe_merge `--head-sha` already enforces this.
6. **GitHub Actions job logs need `--allow-escape-sequences`** with `gh api …/jobs/<id>/logs`; without it the CLI refuses the output.
7. **Grant lookup scope (residual risk from the Memory CTO).** If a ready-check or CI tool looks up auditor grants by the PR's own campaign_id rather than the auditor's campaign, memory PRs would miss. Not observed yet.
8. **PEC host capacity:** nproc=4 hosts refuse a 6th container (HOST_RESOURCE_FLOOR) well below the 8-container ceiling. This is working as designed, but campaign planning should assume about 4-5 effective containers per host until PEC-HOST-BUDGET lands.
