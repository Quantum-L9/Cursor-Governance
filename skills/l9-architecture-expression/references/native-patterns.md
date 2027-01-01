# Shapes that several products needed

Each shape below was written by hand for at least two products. It is guidance for writing behavior contracts, not a grammar and not a generator: the compiler's schema decides, and a product takes only what was decided for it. The files under [contract-examples](contract-examples/) are complete contracts of an invented library. The tests run each through the compiler, and `requirements` prints them with typical mistakes.

| Decided meaning | Shape | Example |
|---|---|---|
| Something is allowed only under conditions | **Guarded decision.** One guard per condition, in the decided order, and one outcome per guard. No port: the caller supplies the facts. A digest over what was allowed lets a later step prove that it acts on exactly that | [guarded-decision.yaml](contract-examples/guarded-decision.yaml) |
| At most so many in a period | **Counted window.** Guard used plus asked against the limit. The caller stores the new total on the condition that the count it read still holds, or two calls can both fit | [counted-window.yaml](contract-examples/counted-window.yaml) |
| A record and a message about it belong together | **Outbox.** One commit writes both. Answer a repeat before the limit is checked. The commit has an identity, a condition on what was read, and an outcome for each of: written now, written before, changed meanwhile, not known | [outbox-record.yaml](contract-examples/outbox-record.yaml) |
| Something happens outside the product | **Protected effect.** Read the stored intent, guard on its approval, call once with the identity the intent holds. The operation commits nothing itself | [protected-effect.yaml](contract-examples/protected-effect.yaml) |
| The answer of such a call was lost | **Read-back.** Ask the other side what happened and settle the record with that. Nothing found leaves it undecided | [read-back.yaml](contract-examples/read-back.yaml) |
| The product tells others what it learned | **Signal.** Decide it from counted evidence, with an outcome for too little of it, and give equal evidence an equal identity. Store it as an outbox, send it as a protected effect | [signal.yaml](contract-examples/signal.yaml) |

A whole product with an outbox and a read-back, its port and its acceptance, is the worked example `dependency-with-behavior` that `requirements` names.

How they join: a decision allows, an outbox records it with its intent, a protected effect carries the intent out, and a read-back settles it. Each is an operation of its own, because one contract never holds both a commit and an outside effect.

Questions the decision must answer before one of these can be written:

- Which condition is checked first, and what is the caller told when it fails?
- What makes two calls the same call?
- What happens when the store or the other side gives no answer?
- Who settles an effect whose result is not known, and what does everybody do until then?
- What is the period of a limit, and whose clock decides it?

An answer the donor does not contain is an open question. Take no default from an example.

A signal that another product sends to this one is not listed: only one product has needed it so far.
