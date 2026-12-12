# Lane AUDITOR-SKILL-VERSION — addition (2) of master M-ASN-CG-140, campaign cg-consolidation-12-11

Coordinator: CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ`. Builder's copy of the assignment item;
parent lane `docs/campaigns/cg-consolidation-12-11/lanes/AUDITOR-WORKS-PROOF.md`.

Foundation's `pr-audit` domain-consumer binding candidate (`Quantum-L9/.github#363`,
`pr_audit_binding.candidate.yaml`) leaves its `entrypoint` unresolved because
`skills/l9-pr-audit/SKILL.md` declared no skill version, and BINDING-003 requires an exact path,
skill name and version (`FND-L10-specialists.md` D2). This lane declares it, and nothing else:

- `skills/l9-pr-audit/SKILL.md` gains `metadata.skill_schema: 1` and `metadata.version: "1.0.0"`,
  the convention `skills/l9-coding-agent/SKILL.md` and `domain_consumer_bindings.yaml`
  (`skill_version: 1.3.0` for coding-agent) already use.

The number is a lane-local choice; the skill's owner may raise it. The binding's `entrypoint`
then becomes `{path: skills/l9-pr-audit/SKILL.md, skill_name: l9-pr-audit, skill_version: 1.0.0}`
on the Foundation side. This declares no behaviour change and grants no authority.
