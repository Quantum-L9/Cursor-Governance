# STACKPROOF-INFER — one inference for the stack-proof stage and the compile-time bind

Priority P1. It blocks CTO-PEC's SDK lanes.

## Defect

The stack-proof stage passed, then compile failed with
`stack-proof bind failed: missing tool semgrep`, raised by
`context7_stack_proof.validate_receipt`. This was witnessed on governance
`b973fb0`, lane SDK-156, target `l9-ci-sdk@342f80b`.

## Root causes

1. **Field-set divergence.** The two places inferred from different seeds:
   - The stage inferred from `campaign_input.seed_view`: title, objective,
     problem_statement, tasks and target.
   - `compile_campaign_source._bind_stack_proof` inferred from its own
     projection, which had a top-level `objective`/`problem` fallback and no
     title.

   So a tool named in only one of those fields was inferred at one time and
   not the other.
2. **Cross-field negation.** Negation (`NEGATION_RE` over a 96-character prior
   window) was judged over the fields joined into one string. A "never" at the
   end of one field negated a product named at the start of the next.
3. **Name casing.** The product name was taken from the matched text, so
   `Semgrep` and `semgrep` were different names. `validate_receipt` matches
   names exactly.

## Fix

- `context7_stack_proof.inference_seed(document)` is the one projection both
  stages use. It passes a seed through unchanged and projects a
  CAMPAIGN_SOURCE document onto the seed fields.
- `infer_tools` judges each field separately, so negation stays inside its own
  field, and it records product names in lowercase.
- `prove_stack` and `_bind_stack_proof` both call
  `infer_tools(inference_seed(...))`.
- `validate_receipt` is **unchanged**: a tool missing from the receipt still
  fails the bind.

## Fence

The fence is `context7_stack_proof.py`, `compile_campaign_source.py` (the bind
caller) and their tests. The publish and receipt files belong to PE-B and
PEC-VELOCITY and are not touched.

## Pinned on the relayed sources

CTO-PEC relayed both campaign sources, and they are committed byte-for-byte under
`environment/program-execution/scripts/tests/fixtures/stackproof/`. The sha256 of
each matches the relayed value.

- `sdk-156.CAMPAIGN_SOURCE.yaml` (`840af861…`, 14068 bytes) failed the bind.
  - It names `Semgrep` first in `metadata.title`. The stage reads the title
    first, so the receipt recorded `Semgrep`.
  - The bind read no title. Its first mention was the dotted token
    `l9_ci.rulesets.semgrep.python.l9.routing` in `program.objective`, which
    gives `semgrep`.
  - The names differ in case, so the bind reported `missing tool semgrep`.
- `sdk-157.CAMPAIGN_SOURCE.yaml` (`73c5c507…`, 14175 bytes) passed.
  - It never names Semgrep in its title, and every mention is spelled
    `Semgrep`, so both stages agreed.

On `main`, the relayed SDK-156 test fails with that exact error, and SDK-157
passes, which matches production.

## Tests

`environment/program-execution/scripts/tests/test_stack_proof_inference_parity.py`
covers:

- the SDK-156 shape, which now binds;
- inference parity between the two stages;
- semgrep named in only one field (title, objective, problem_statement or
  task);
- the SINK-RETIRE-Q1 shape, which keeps passing;
- per-field negation;
- casing;
- a missing tool, which still fails the bind.

Six of these tests fail on `main`; all of them pass with the fix.
