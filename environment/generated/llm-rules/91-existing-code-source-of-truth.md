---
description: The declared owner decides a mismatch — age and consumer count are evidence, not authority
---

# The Owner Decides A Mismatch; History Is Evidence

When two files disagree about a name, a field or a shape, change the one that does **not** own
it. Do not guess the owner from which file is newer, older, larger or easier to edit.

## Find what decides, in this order

1. **A declared owner.** The contract, schema, invariant, ADR or canonical source that defines
   the name. It wins over any older or more widely used file. Consumers adapt to it.
2. **A generator.** A generated or projected file never wins. Correct its source and
   regenerate; do not hand-edit the output and do not preserve it against its source.
3. **Neither exists: the established name.** The name with the live consumers stays, and the
   new code adapts to it. Use `git log --oneline -5 -- <file>` on both files and a search of
   all consumers as evidence of which one is established.

If the owner itself is wrong, repair it there when you may change it, or give its owner the
evidence (`00-global`, Material choices). Do not make one consumer the exception.

## Before renaming, search ALL consumers

- Python models (field definitions)
- XML views (`<field name="..."/>`) and domains (`filter_domain`, `filter_pre_domain`)
- Email templates (`{{ object.field_name }}`)
- Migration scripts (column renames)
- Server action code (inline Python in XML)
- Cron XML (model references) and security CSV (`model_id` references)

## Stop signals

With no declared owner, each of these means you are probably changing the wrong file. Stop and
check again:

- the rename cascades into 4 or more files;
- you are changing established XML automation to match a new Python model;
- the file you are changing has more consumers than the other one.

With a declared owner, a wide cascade is the cost of the repair. It is not a reason to reverse
the direction.

## The incident behind this rule

2026-03-18: an agent renamed `carrier_id`, `supplier_ready` and `appointment_requested` in an
established `workflow_automations.xml` to match new Python models. No contract owned the names,
so the established ones should have stayed and the three new Python files should have adapted.

<!-- generated-from: rules/91-existing-code-source-of-truth.mdc; do-not-edit -->
