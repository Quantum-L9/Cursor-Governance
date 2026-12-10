# PEC-GENERATORS — declared generators a PEC worker can run, proven reproducible at verify

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Priority P0. Source finding: CTO-PEC witness
PEC-CORE-13.

## Defect (restated from the CTO brief)

In GATE-99's dispatch (run `pec-campaign_source-20261208T143341Z-f40434`,
governance `b973fb0`) the worker's `--allowedTools` were `Bash(git diff:*)`,
`Bash(git status:*)`, one exact `Bash(...)` per declared validation command,
the controller's `pec.py write-from-git` prefix, and `Edit`, `Write`, `Read`,
`Glob`, `Grep`. `make lock`, `lock_requirements.py`, `lock_semgrep.py`,
`render_sdk_pins.py` and `python -m l9_ci manifest generate` were unreachable,
so any lane whose correct output is generated failed verify.

## Where allowedTools is built (re-verified on origin/main `b973fb0`)

`environment/program-execution/adapters/claude-code/provider.py`
(`ClaudeCodeProvider.invoke`) passes `--allowedTools` from
`adapters/claude-code/permission_renderer.py` `render_permissions`. It is the
only builder (`run_campaign.py` does not build one). The renderer already
grants, per declared generator, the exact controller operation
`python3 <pec.py> run-generator <task> --workspace <ws> --generator <i>`
(lane P1-B). GATE-99's worker had no such grant because its task declared no
`generators`: the rendered contract's `mediated_writes` carried
`run-generator: none`.

## Contract

The field is the existing `generators` list (P1-B), carried campaign source →
`compile_campaign_source.py` → task card → program lock task source → Source
Contract → rendered contract, schema-owned at each stage (`campaign-source`,
`task-cards`, `source-contract`, `task-contract`). Each entry is
`{command, outputs, network?}`.

| Rule | Where it holds |
|---|---|
| A declared generator is granted to the worker as exactly one `pec run-generator … --generator <i>` command; an undeclared index, and the generator's own command line, are never granted. No generic `Bash`. | `permission_renderer.render_permissions` |
| `network` (optional) names the exact hosts that generator may reach, e.g. a package index for `lock_semgrep.py`. Every generator run — the worker's `run-generator` and the verify re-run — goes through a loopback proxy that forwards only those hosts. A request to any other host is refused, and the run is refused by name: `GENERATOR_NETWORK_UNDECLARED: generator '<command>' needs network host(s) [<host>] it does not declare`. | `pec/generator_network.py`, `pec/controller.py` |
| A generator command may not also be a validation command of the same task. | `validate_campaign_source` (check-input) and `validate_source_contract` (`pec register-contract`) |
| `pec verify` re-runs every declared generator, in declaration order, in a clean checkout of the worker's result, and requires the result to be byte-identical afterwards. | `pec/controller.py`, gates `generators_reproducible` and `generator_network` |

## Acceptance criteria (failing-first tests)

1. A declared generator is in allowedTools, and an undeclared one is not.
2. Verify fails on a non-reproducible generated file and passes on a
   reproducible one.
3. An undeclared network need is refused by name.
4. The schema layer rejects a generator declared as a validation command.
5. Schemas and the campaign-source docs (`environment/program-execution/README.md`)
   describe the field.

## Decisions (lane-local)

- **One field, not two.** The brief names a `generator_commands` list. The
  contract already owns `generators` (P1-B) at every stage, with the same
  meaning and the renderer, controller and attribution receipts built on it.
  A second list would be a competing source for the same concept
  (L9-OWNER-001). This lane extends `generators`; the rename, if wanted, is a
  CTO decision recorded on the PR.
- **The grant is the mediated operation, not the raw command.** Granting
  `Bash(make lock)` would let the worker write `requirements.lock` outside
  the effect hook. The campaign mediation gate refuses that write anyway, so
  the lane would still fail. The controller operation runs the declared
  command and attributes its in-scope outputs. That is "exactly those
  commands": one exact grant per declared generator, nothing broader.
- **Clean checkout.** A fresh git directory borrowing the task repository's
  objects (`objects/info/alternates`), checked out detached at the worktree's
  HEAD. The observed changed files are then copied in, and deleted paths are
  removed. Nothing untracked, ignored or cached from the worker's window comes
  along. The task worktree's own git metadata is never touched.
- **Byte-identity.** The verify re-run fingerprints every tracked and
  untracked, non-ignored file before and after each generator. A changed,
  created or deleted path is a `generators_reproducible` finding naming the
  path and the generator. So is a non-zero exit, or a generator that cannot
  run. A hand-edited generated file fails because the generator rewrites it.
  Writes to ignored paths are outside the comparison, as they are outside the
  candidate.
- **Gates appear only when generators are declared.** With none declared there
  is nothing to prove, and a vacuous PASS would claim coverage that does not
  exist (validation-and-correctness, fail closed).
- **Network enforcement scope.** The proxy binds the proxy environment
  variables (`HTTP(S)_PROXY`, `ALL_PROXY`, both cases, `NO_PROXY` cleared)
  that package tools, `git` and `urllib` honour. A declared host is forwarded
  through the ambient upstream proxy when one is set, otherwise directly. A
  tool that ignores the proxy environment and opens sockets itself is not
  caught here. Kernel-level egress isolation belongs to the worker container
  (`pec_container.py`, lane PEC-VELOCITY), which this lane does not touch.
- **Disjointness is checked beside the JSON Schema, not inside it.** Draft
  2020-12 cannot express "no item of A equals an item of B" across sibling
  fields. The check runs in the same validator entry points that apply each
  schema, so a source cannot pass check-input and then fail at registration.
  Commands compare after whitespace normalization.

## Coordination

- PEC-HOST-PUBLISH (PE-B) edits `run_campaign.py`. This lane does not touch
  it.
- PEC-VELOCITY owns `pec_container.py` and the receipt path. This lane does
  not touch them.

## Tests

- `environment/program-execution/core/program-execution-controller-template/scripts/tests/test_generator_reproducibility.py`
- `environment/program-execution/scripts/tests/test_pec_generators_dispatch.py`
