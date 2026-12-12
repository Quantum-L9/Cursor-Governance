# Lane OP3-TEXT-ALIGN — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Copy of the CTO ASSIGN brief.

## Spec

#1960 (merged as 348cd765) moved the operating plane to
`l9.projection/cursor-governance-operating-plane@3`. The host bindings already bind @3.
These files still name @2 in their `separate_from` fields, comments or prose:

- governance/coding-agent-mode/MODE.yaml:18,34
- governance/auditor-mode/MODE.yaml:18,38
- governance/architect-mode/MODE.yaml:18,30
- governance/planner-mode/MODE.yaml:20,30
- governance/authority-bindings/org-invariants.yaml:27
- governance/host-bindings/README.md:12
- governance/host-bindings/claude-code.yaml:34
- governance/host-bindings/manus.yaml:36

Acceptance:

- Each reference names @3, with no other semantic change.
- Leave historical admission records as they are: the candidate_ref history in
  governance/authority-bindings/operating-plane-v2.yaml stays.
- Update any test or validator that pins the @2 text; run the targeted tests and confirm
  they pass.
- On origin/main, `grep -rn "cursor-governance-operating-plane@2" governance/` shows only
  intentional history.

## Builder record

- Exactly the 14 listed lines changed, `@2` to `@3`, nothing else.
- After the change, `grep -rn "cursor-governance-operating-plane@2" governance/` shows only
  `governance/authority-bindings/operating-plane-v2.yaml:54,60`, the admission history.
- No test or validator pins the @2 text of the changed lines. The remaining @2 references in
  code are history and are left as they are: the frozen grandfathered admission records in
  `skills/l9-coding-agent/scripts/verify_canonical_binding.py` and
  `tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`, the
  negative assertion in `tests/ops/autonomy/test_architect_mode.py`, a Manus test fixture
  and the module docstring of `ops/autonomy/host_binding.py` (outside this lane's paths).
- Observation: the claude-code.yaml:34 and manus.yaml:36 lines sit inside dated `decided`
  records (2026-11-12, 2026-11-21) that state what was decided then. They are changed
  because the brief names them; the CTO may prefer to keep dated decision text at @2.
