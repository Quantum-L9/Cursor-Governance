# Lane matrix, noncollision and merge order

Pool: **five builders and one auditor** (owner decision POOL-CAP, 2026-12-02). Models: every pool
agent is `claude-opus-5-5` at medium effort (owner decision MODELS). Six lanes, all in
`Quantum-L9/Cursor-Governance`, one writer per lane, listed in priority order.

Depends on (ruling R13-SEQ): an explicit prerequisite is a hard edge that blocks; "sequenced with X" is soft.

| Lane | Priority | Wave | Change | Exclusive write paths | Decision | Depends on |
|---|---|---|---|---|---|---|
| GV2-01 | P1-HIGH | 1 | Auditor mode: bind `l9.projection/auditor-execution@1` (v1 G26 build) | `governance/auditor-mode/MODE.yaml`<br>`ops/autonomy/auditor_mode.py`<br>`commands/auditor.md`<br>`governance/authority-bindings/auditor-execution.yaml`<br>`generated/governance/auditor_execution/**`<br>`tools/authority/produce_projection_bundle.py`<br>`.github/workflows/l9-projection-bundle-trusted-replay.yml`<br>`tests/ops/autonomy/test_auditor_mode.py` | none (ADR-043 admitted) | #1402 (stacked on its branch while it is open) |
| GV2-02 | P1-HIGH | 1 | Publish-path refusals print commands the gate accepts | `ops/scripts/open_pr_after_gate.sh`<br>`ops/autonomy/l4_local.py`<br>`ops/scripts/main_bound_check.py`<br>`tests/ops/scripts/test_refusal_commands_runnable.py` | none (message text) | none |
| GV2-03 | P1-HIGH | 1 | Overlap gate honours base-declared `merge=l9-generated` paths | `ops/scripts/pr_overlap_check.py`<br>`ops/scripts/tests/test_pr_overlap_declared_generated.py` | none (exemption read from the base only) | none |
| GV2-05 | P1-HIGH | 1 | Registry mirror: create on first decision; owner-authenticated adoption | `ops/autonomy/cto_claims.py`<br>`ops/autonomy/cto_campaign.py`<br>`governance/cto-mode/schemas/claims.schema.json`<br>`governance/cto-mode/schemas/campaign.schema.json`<br>`tests/ops/autonomy/test_cto_registry_adopt.py` | none (owner edits stay owner-only) | none |
| GV2-04 | P2-MEDIUM | 1 | Isolation gate exempts only a marked session scratch root | `ops/autonomy/worktree_isolation_gate.py`<br>`tests/ops/autonomy/test_worktree_isolation_scope.py` | none (narrow; reset/revert/broad-add unchanged) | none |
| GV2-06 | P2-MEDIUM | 2 | `make pr` writes the post-publish handoffs; Stop hooks accept them | `ops/scripts/open_pr_after_gate.sh`<br>`environment/agents/adapters/claude-code/hooks/memory_writeback.py`<br>`environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py`<br>`environment/agents/adapters/claude-code/tests/test_publish_handoffs.py` | none | GV2-02 |

Each lane PR also carries its own spec file under `lanes/` (SPEC-IN-PR); that path is the lane's and
no other lane edits it.

## Integration branch

Decision V2-BASE. One campaign branch: `campaign/CG-GOV-FRICTION-2026-12-03-v2`. GV2-02, GV2-03,
GV2-05, GV2-04, GV2-06 and the auditor base on it and publish with
`PR_BASE=origin/campaign/CG-GOV-FRICTION-2026-12-03-v2` and an empty `PR_STACK`. GV2-01 is the
exception while #1402 is open: it stacks on that PR and does not target `main`. After #1402 merges,
GV2-01 uses the campaign branch too.

## Noncollision

- `ops/scripts/open_pr_after_gate.sh` is GV2-02's until it merges, then GV2-06's (hard edge).
- `tools/authority/produce_projection_bundle.py` and the trusted-replay workflow are GV2-01's; it stacks
  on #1402 (v1 G28), which edits the same two files, and merges after it.
- Every other path has exactly one lane.

## Merge order

GV2-02, GV2-03, GV2-05, GV2-04 in readiness order; GV2-01 when ready; GV2-06 last. Every merge goes
through `stack_safe_merge.py --run` (the Cursor-Governance merge queue is active) on required CI green
and audit PASS at the same head, once the operator authorizes merges (DECISIONS.md V2-MERGE).
