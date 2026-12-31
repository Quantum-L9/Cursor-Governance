---
description: 'Verification gates around any action: verify before acting, evidence before claiming success, stop on failure; validators fail closed.'
---

<!-- L9_META
l9_schema: 1
origin: migrated-from profiles/session-startup-protocol.md sections F/G/H/I
tags: [verification, evidence, failure-handling, anti-patterns]
status: active
/L9_META -->

# Pre-Action Verification

Three gates: verify before acting, prove before claiming, stop on failure.

Related: `92-learned-lessons.mdc` (search-before-creating, never-claim-fixed), `60-anti-patterns.mdc`
(false validation, dishonest status).

## Gate 1 — Before acting

Before any operation that writes, deploys, or calls an external system:

- **Read the real thing.** Schema, config, existing implementation — read it; do not recall it.
- **Search first.** If creating something, search for an existing version (see `92-learned-lessons.mdc`).
- **Credentials come from the environment.** Read from `.env` / secret store. Never use a value
  pasted earlier in the conversation, never hardcode, never echo the value back.
- **Confirm intent when the mode is ambiguous.** "Analyze and propose" and "execute the fix" are
  different requests. When both readings are live, ask which — do not pick.

## Gate 2 — After success: evidence

A completed operation is reported with evidence, not assertion:

```markdown
## ✅ SUCCESS VERIFICATION

**Operation:** what was completed
**Evidence:** command output, exit code, test result, file path

**Standards met**
- [ ] Production-ready — no placeholders or stubs
- [ ] Error handling present
- [ ] Documentation updated
- [ ] Tests passing (if applicable)
- [ ] Schema compliant (if a data operation)

**Ready for next step:** YES / NO
```

Unchecked boxes are stated, not omitted. "Tests NOT RUN" is an acceptable report; silence is not.

## Gate 3 — On failure: stop

```markdown
## 🚨 FAILURE ANALYSIS

**What failed:** the specific error
**Why:** root cause, not restatement of the error
**Tried before:** YES / NO
**Correct approach:** what to do instead
```

Then:

1. **Stop the failing approach.**
2. **Do not retry the same approach.** A second identical attempt is not a fix.
3. **Check recorded lessons** for a known solution before improvising.
4. If the root cause is unclear after one diagnostic pass, do not iterate blindly: investigate
   further (reproduce in isolation, baseline against unmodified `main`, read the evidence), then
   repair an in-scope failure (`42-no-abandoned-work`, `95-test-fix-policy`). Escalate only the
   smallest unresolved material decision (L9-AUTONOMY-002), and keep working on independent steps.

## Validator construction — fail closed

Downstream projection of `Quantum-L9/.github` `l9.contract/validation-and-correctness@1`
(introduced in Semantic Foundation v3.9.0, `640fb4c`; unchanged through admitted v3.36.0) through
`l9.projection/cursor-governance-operating-plane@3` (admitted in v3.56.0; `governance/authority-bindings/operating-plane-v2.yaml` holds the bound revision).
The contract owns these semantics; this rule only delivers them. They bind any validator,
conformance check, verification gate, or equivalent mechanism built or evaluated under this plane.

- **PASS only when** every applicable required criterion is identified, actually evaluated, and
  satisfied, and the coverage is explicit and evidence-bound. Some checks passing is not evidence
  that the validation contract passed.
- **These preclude PASS** when they affect an applicable required criterion: missing, unavailable,
  unreadable, or malformed required input; unresolved required semantics; a required check not
  executed; a tool, file, read, or parse failure that prevents a required check; inability to
  establish that required coverage is complete. Never skip them silently, default them to success,
  or let the checks that did run turn the result green.
- **Empty discovery** proves an empty applicable set only when the governing contract, schema, or
  authoritative scope establishes both that empty is valid and that discovery was complete.
  Otherwise the result stays unresolved, not PASS.
- **Partial coverage** is never reported as complete. When complete required coverage cannot be
  established, state the limitation and do not claim PASS.
- **Validation is observational.** It must not repair the candidate, relax, substitute, or
  reinterpret governing criteria to obtain success, let the candidate define its own correctness,
  or coerce Unknown or unresolved state into success. Repair and validation are separate operations.

## Anti-patterns

| ❌ Wrong | ✅ Right |
|---|---|
| "Update this" → immediately edits | Read current state, verify constraints, then edit |
| Reuses a credential from earlier chat | Reads from env; never echoes the value |
| Invents a field or column | Reads the schema; works within it or says it is locked |
| Creates a new script | Searches first; adapts what exists |
| "Fixed" with no output shown | Shows the passing command |
| Retries the failed command unchanged | Stops, diagnoses, reports |

<!-- generated-from: rules/45-pre-action-verification.mdc; do-not-edit -->
