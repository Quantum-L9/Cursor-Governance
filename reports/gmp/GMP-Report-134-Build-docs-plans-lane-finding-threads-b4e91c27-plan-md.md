# GMP-134

**Task:** Build docs/plans/lane_finding_threads_b4e91c27.plan.md
**Tier:** RUNTIME

## TODOs

- T0:  REPLACE Create an isolated worktree from origin/main. Leave the dirty primary checkout and its unrelated files untouched. Carry the plan artifacts onto the worktree branch. Open PRs 2214, 2245, 2246, and 2248 are unrelated chains, so this independent skill change starts from origin/main.
- T1:  REPLACE Add finding_threads.plan_lane that maps one lane-findings document plus frozen snapshots into the existing thread plan shape. Reuse p_rating, render, anchor_for, and post. Do not require audit.json or judgment.json.
- T2:  REPLACE Add run_audit.py post-lane. Require lanes/<LANE>.json, run the existing lane check and blocker reproduction, then plan and post that lane's threads. Honor --no-post and L9_PR_AUDIT_NO_POST. Write runs/threads/<lane>.plan.json and <lane>.posted.json. Keep close/finalize posting idempotent through ALREADY_OPEN.
- T3:  REPLACE Update the skill contract: SKILL.md, finding-threads.md, semantic-lane.md, and finding-threads.schema.json. A lane remains otherwise read-only. After CHECK PASS it posts through post-lane before finishing. P0 at lane time means merge-blocking after script reproduction. Close still assembles the audit ZIP.
- T4:  REPLACE Extend test_finding_threads.py for lane-document planning, P ratings from lane merge_blocking and severity, --no-post, and close-time ALREADY_OPEN. Keep existing audit.json plan tests. Keep test_audit_pipeline.py fixture runs on L9_PR_AUDIT_NO_POST.
- T5:  REPLACE Run the named pytest file, skill self_test.py, and the governed pre-commit catalog on the worktree. Record pass or fail. Do not post to live audited PRs from this change.
