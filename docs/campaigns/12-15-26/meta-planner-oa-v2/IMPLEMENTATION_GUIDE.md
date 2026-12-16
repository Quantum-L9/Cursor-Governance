# Implementation guide — Meta-Planner mode and Operator Alignment v2

For a Cursor or Claude Code coding agent executing a lane of
[`docs/roadmap/planner/02-meta-planner-and-operator-alignment-v2.md`](../../../roadmap/planner/02-meta-planner-and-operator-alignment-v2.md).
One agent builds the plan; there are no child lanes (MC-A403). Decision record:
[ADR-0058](../../../decisions/ADR-0058-meta-planner-mode-and-mode-generic-operator-view.md).

## Every lane

1. Start isolated: `bash ops/scripts/agent_worktree_start.sh --agent-id <id> --task-id <lane>`.
   A lane that consumes another open lane stacks with `--base origin/<branch>` and
   `L9_TASK_BASE_AUTHORIZED="<reason>"`.
2. Turn coding-agent mode on in that worktree before editing:
   `"$HOME/.cursor-governance/.venv/bin/python" ops/autonomy/coding_agent_mode.py on --workspace "$PWD"` → `ACTIVE`.
3. Never edit a file an open PR of another lane owns. Open PRs do not block: stack
   (`PR_STACK=auto`) on one unambiguous chain, otherwise publish against main with
   `PR_OVERLAP=ignore` and a PR-body waiver naming the conflicting PR and quoting MC-A403.
4. Run the targeted tests that own the change; report the full suite as `full suite NOT RUN (gate)`.
5. Commit with explicit pathspecs. Then, as **two tool calls**:
   `python3 ops/autonomy/l4_local.py authorize-release` and
   `PR_REMEDIATE=1 make pr` (or `PR_REMEDIATE=1 l9 pr`). Write `.l9/pr/pr-intent.json` first.
6. Own the PR to green. The master-pool auditor audits the exact head; the Founder merges.
   No agent merge, no merge queue, no auto-merge.
7. Never: self-admit; edit `.github` `semantics/`; add to `_GRANDFATHERED_ADMISSIONS` or
   `FROZEN_GRANDFATHERED`; relax a verifier; select the private Why; make a view ACTIVE.

## L2 — projection binding (done: CG #2154)

- Driver `tools/authority/produce_projection_bundle.py` `BUNDLES`; binding
  `governance/projection-bindings/strategic-metacognition.yaml` (the filename is derived by the
  verify workflow from the bundle name).
- Admission `authority_ref` must pass R1–R4 of `verify_canonical_binding.py`: exactly one
  `ADR-NNN`, the ADR's admitting session before the literal `bound for`, the binding session after.
- Produce at the contracts-conformance @2 admitted revision (test_g28 `_admitted_revision`);
  recheck the selected source blobs at that revision, the admitted head and `.github` main first.
- Both bundle workflows: path filters, matrices, the three `if:` lines of the verify workflow;
  g28 count.

## L3 — the mode (built; stacked on #2154)

- `governance/meta-planner-mode/MODE.yaml`, `ops/autonomy/meta_planner_mode.py`
  (`ProjectionMode("meta-planner")`), `commands/meta-planner.md`.
- Org role: `ops/autonomy/org_policy_binding.py` `ROLES` and
  `governance/authority-bindings/org-invariants.yaml` (distinct `must_not`).
- Consumer lists: `load_condition.when` and `purpose` of the strategic-value, governance,
  evidence-provenance and strategic-planning-context bindings.
- `operator_alignment.meta_planner_status` → `BLOCKED_VIEW_NOT_BOUND`; it must not parse any
  source (its guard test forbids it).
- Regenerate: `python3 ops/scripts/sync_generated_artifacts.py --force`.
- Live proof: `meta_planner_mode.py on --authority-root ~/.l9/authority/.github` → ACTIVE.

## L4 — formal `.github` admission candidate

Shape: the admitted precedent `docs/candidates/L9_Operator_Doctrine_Intent_Alignment_Admission_v1.0.0/`.
Path: `docs/candidates/L9_Operator_Alignment_v2_Admission_v2.0.0/`.

- `README.md` decision record: candidate, ready for the Founder's exact-subject decision; does
  not self-admit; predecessor coordinates (l9-wip #45 head, pack `SHA256SUMS`, v1
  `subject_digest`); a reserved Founder-decision block.
- `repo-overlay/strategy/`: v2 Intent, profile, `agent_views` (meta_planner `global_profiles`
  gains `strategic-planning-context@2`), `consumer_bindings` (meta_planner → `/meta-planner`,
  `Quantum-L9/Cursor-Governance:commands/meta-planner.md`, `EXISTING_CONSUMER_NEW_VIEW_NOT_BOUND`;
  `host_main_sha` resolved once L3 merges), `operator_source_contract.yaml` v2 proposal,
  `OPERATOR_RELEASE_MANIFEST.json` v2 (per-file sha256, predecessor `subject_digest`, new
  `subject_digest`), `ADMISSION.md` append-only v2 section. Doctrine unchanged.
- `support/`: evidence (pack, source-revision map, authority snapshot, successor diff), role
  previews (planner, meta_planner, cto, architect, coding_agent), acceptance scenarios v2
  (negatives become L5/L6 fixtures), `render_alignment_v2.py`, `validate_v2.py`, validation
  output, `LIMITATIONS.md`. Foundation II placement as a review annex outside the subject.
- Admission-ready = validate passes, previews re-render byte-identical, manifest digests equal
  the overlay bytes, PR green and current, auditor PASS at head.

## L5 — producer (on a Master CTO go)

`l9-semantic-compiler-engine` `src/l9_semantic_compiler/passes/operator_source.py` and
`tests/test_operator_source_projection.py`: adopted Intent, reproducible role-view selection,
source+profile+view+selection bound to the output digest; the L4 negatives as fixtures; v1
compatibility kept. No new engine, no new receipt family.

## L6 — one operator-view consumer for every mode

`ops/autonomy/operator_alignment.py`: `verify_role_view(role, view_ref, workspace)`.
`ops/autonomy/projection_mode.py`: `load_contract` validates the optional `operator_alignment`
block; `evaluate` reports `operator_view` beside `load`, never inside it. Planner, architect and
CTO MODE files declare the block; coding-agent does not. One parametrized suite over the modes.
