---
description: The declared owner decides a mismatch — age and consumer count are evidence, not authority
---

# The Owner Decides A Mismatch; History Is Evidence

When two files disagree about a name, a field or a shape, change the one that does **not** own
it. Decide the owner in this order:

1. **A declared owner.** The contract, schema, invariant, ADR or canonical source that defines
   the name wins over any older or more widely used file. Consumers adapt to it.
2. **A generator.** A generated file never wins. Correct its source and regenerate.
3. **Neither exists: the established name.** The name with the live consumers stays, and the
   new code adapts. `git log --oneline -5 -- <file>` on both files and a search of all
   consumers are the evidence.

If the owner itself is wrong, repair it there or give its owner the evidence (`00-global`,
Material choices). Do not make one consumer the exception.

**Before renaming, search ALL consumers:** Python models, XML views and domains, email
templates, migration scripts, server actions, cron XML (model references), security CSV.

**Stop signals when no owner is declared:** the rename cascades into 4 or more files; you are
changing established XML automation to match a new Python model; the file you are changing has
more consumers than the other. With a declared owner, a cascade is the cost of the repair.

**Lesson, 2026-03-18:** an agent renamed `carrier_id`, `supplier_ready` and
`appointment_requested` in an established `workflow_automations.xml` to match new Python
models. No contract owned the names, so the new files should have adapted.

<!-- generated-from: rules/91-existing-code-source-of-truth.mdc; do-not-edit -->
