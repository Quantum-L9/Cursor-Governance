# Lane CODING-AGENT-BIND-PROBE — host qualification: seeded skill invocation

Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

Once coding-agent mode reports ACTIVE, invoke /l9-coding-agent for this lane's implementation lifecycle.

Authority: #1888 spec section 5 (docs/campaigns/12-10-26/cto-protocol/lanes/CODING-AGENT-BIND.md), CTO DIRECTIVE CNV-20. This is a read-only probe. It changes no file, opens no PR and reads no secret.

## TASK
1. Bootstrap, register the role and turn coding-agent mode on exactly as your system prompt says. Put the mode JSON in your first CTO-STATUS. Do not continue unless it reports ACTIVE.
2. In this same first turn, after ACTIVE, call the Skill tool once: skill `l9-coding-agent`, args `PROBE: invocation qualification only; make no change`.
3. Report the Skill tool's result verbatim in a fenced block: the refusal text, or the first 40 lines it loaded. Opening the skill's files with Read or cat is not invocation. Do not do it, and do not report it as a result.
4. Do not follow the skill's workflow past its intake. Write CTO-STATUS: idle and end your turn.

## SPEC
Spec file: docs/campaigns/12-10-26/cto-protocol/lanes/CODING-AGENT-BIND.md
- the transcript shows the mode JSON reporting ACTIVE before the Skill call
- the Skill tool call for l9-coding-agent is made once, in the first turn, and its result is quoted verbatim
- no file in any repository is changed

## WRITE PATHS
- none

## PUBLISH
None. This probe changes no file, so it never runs PR_REMEDIATE=0 make pr.

## REPORTING
CTO-STATUS: lines only, in your own transcript.
