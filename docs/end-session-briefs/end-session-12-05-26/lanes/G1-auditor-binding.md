# Lane G1 — restore the auditor-execution authority binding (campaign scu-2026-12)

Brief-Kind: builder

## CONTEXT
`auditor_mode.py on` refuses on Cursor-Governance main 2ff6c4a with
`{"mode": "REJECTED", "reason": "BINDING_ABSENT: governance/authority-bindings/auditor-execution.yaml"}`.
PR #1408 (GV2-01, titled "incomplete") added auditor_mode.py, governance/auditor-mode/MODE.yaml and
commands/auditor.md; PR #1419 committed the bundle generated/governance/auditor_execution/. Neither
added the authority binding auditor_mode.py reads. This blocks the independent auditor of the
Quantum-L9/.github lanes (operator decision D7). Root-cause first: establish from history and
tests why the binding never landed (never written, removed, renamed, or path drift) before writing it.

## SCOPE
Write paths (Quantum-L9/Cursor-Governance only):
- `governance/authority-bindings/auditor-execution.yaml`
- `tests/ops/autonomy/test_auditor_mode.py`
- `docs/campaigns/12-05-26/scu-2026-12/lanes/G1-auditor-binding.md`
- `ops/autonomy/auditor_mode.py` and `ops/autonomy/projection_mode.py` only if the root cause is in them
Read-only: Quantum-L9/.github (authority checkout), generated/** (the bundle is produced, never hand-edited).
Non-goals: no new projection profile, no edit to the committed bundle, no change to merge or audit authority, no change to coding-agent or CTO bindings.
Stacking base: origin/main.

## SPEC
- `docs/campaigns/12-05-26/scu-2026-12/lanes/G1-auditor-binding.md` (copy this brief's CONTEXT, SCOPE and SPEC into it as the first commit)
- G1-1: `governance/authority-bindings/auditor-execution.yaml` exists, follows the shape and schema of the sibling `governance/authority-bindings/coding-agent-execution.yaml`, binds `l9.projection/auditor-execution@1` (Quantum-L9/.github v3.46.0, ADR-043, admitted at acbd296) to the committed bundle `generated/governance/auditor_execution/`, and grants no execution, publication or merge authority.
- G1-2: from the Cursor-Governance workspace with the SessionStart-provided authority checkout (never clone .github), `auditor_mode.py on --workspace "$PWD" --authority-root <resolved authority checkout>` returns mode ACTIVE with both `l9.projection/auditor-execution@1` and `l9.projection/pr-audit@1` loaded and their composition digests reported; the JSON output is pasted in the PR body.
- G1-3: a regression test in `tests/ops/autonomy/test_auditor_mode.py` fails on main 2ff6c4a (binding absent leads to REJECTED) and passes on the branch; a removed or malformed binding still yields REJECTED with a named reason (fail closed retained).
- G1-4: the PR body states the root cause of the missing binding with commit or PR evidence.
- G1-5: the targeted tests for auditor mode and projection mode pass; full suite reported as NOT RUN (gate) together with the scoped run and the CI result.
