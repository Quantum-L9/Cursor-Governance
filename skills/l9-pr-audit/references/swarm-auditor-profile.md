<!-- L9_META
schema: 1
parent: l9-pr-audit
layer: reference
role: swarm-auditor-profile
version: 1.0.0
status: active
-->

# Swarm-auditor profile

`l9-pr-audit` has two profiles. They share the same deterministic machinery and differ in
topology and in what they may claim.

| | `deep-audit` (default) | `swarm-auditor` |
|---|---|---|
| Entry point | `scripts/run_audit.py prepare` / `finalize` | `scripts/swarm_audit.py run` / `verify` |
| Topology | semantic lanes + independent verifier lane | one auditor, one session, no subagents |
| Census + closure | `build_change_ledger.py` (+ `deterministic_closure.py`) | the same functions, in-process |
| Probes | lanes run all five | disposed, executed or consumed (below); the rest owed by the auditor |
| Merged tree | lanes build and test it | consumed from the CTO combined proof, else `UNKNOWN` |
| Output | validated `audit.json` + ZIP bundle | `swarm-audit.json` + ledger (evidence, not a verdict) |
| Activation | explicit skill run | an auditor session started by the `/auditor` launch |

The deep-audit workflow is unchanged by this profile.

## Run

```bash
S=skills/l9-pr-audit/scripts
python $S/swarm_audit.py run --snapshot RUN/snapshots/pr-N.json --out OUT \
    [--frozen-set RUN/frozen-pr-set.json] [--combined-proof <cto_integrate receipt>] \
    [--base-tree <base checkout>] [--head-tree <head checkout>] \
    [--test-command "<authorized test command>"] [--max-mutations 20]
python $S/swarm_audit.py verify --bundle OUT
```

The snapshot is the one `collect_snapshot.py` writes. `run` validates its own bundle before it
returns, and exits non-zero when that fails.

## What `run` does and never does

- It runs no `git` and no `gh` command, opens no network connection and launches no lane.
- It reads `--snapshot`, `--frozen-set`, `--combined-proof`, `--base-tree` and `--head-tree`
  and writes only inside `--out`, which must be empty. Executions run in a disposable copy
  under `--out/scratch` (removed at the end) with `TMPDIR` pointed there.
- `--test-command` is parsed to argv and run without a shell unless `--allow-shell` is given,
  exactly as `execute_mutation_probe.py` does. Pass only an authorized project test command.

## Probe dispositions

| Probe | How the profile disposes it |
|---|---|
| `adversarial_input` | `NOT_APPLICABLE` when every changed file is documentation, test or workflow; otherwise `NOT_DONE`, owner `auditor`, with the public-contract, failure-edge and config-precedence seeds |
| `base_discrimination` | `NOT_APPLICABLE` by the same rule. With `--base-tree` and `--test-command`: the head's changed tests are overlaid on a copy of the base and run; `FAILS_ON_BASE` or `PASSES_ON_BASE`. A base tree that differs from the snapshot's base content is `UNKNOWN`. Without the inputs, or with no changed test: `NOT_DONE` |
| `merged_tree` | No frozen set: `UNKNOWN`. No stack or overlap edge: `NOT_APPLICABLE`. Edges: a CTO receipt (`cto_integrate.py`, schema `l9.cto-integration-receipt/v1`, validated by `cto_integrate.validate_receipt`) for the same repository, not a diagnosis, naming this PR and every related PR at its frozen head is `DONE` with outcome `PASS` or `FAIL`. Anything else is `UNKNOWN` |
| `ci_causality` | `NOT_APPLICABLE` when no check is failing; otherwise `NOT_DONE`, owner `auditor`, with the CI-causality seeds |
| `ingress_reachability` | `NOT_APPLICABLE` by the docs/test/workflow rule; otherwise `NOT_DONE`, owner `auditor`, with the orphan-artifact, producer/consumer and bypass seeds |

With `--head-tree` and `--test-command`, each `MUTATION_EXECUTION` closure seed (up to
`--max-mutations`) runs through `execute_mutation_probe.py`; its schema-valid result lands in
`probes/mutations/`.

`auditor_judgment_required` lists every probe that is `NOT_DONE` or `UNKNOWN`. The auditor
discharges those in its own session, in its own verdict. The bundle never stands in for them.

## Conflict resolution

These are the conflicts between the deep workflow and the CTO swarm auditor role, as
resolved for this profile.

- **A, delegation.** The swarm profile never spawns semantic lanes or a verifier. Its output
  states `topology: single-auditor`, `semantic_lanes: 0` and
  `independent_verification: NOT_PERFORMED` as schema constants. `verify` rejects a bundle that
  carries a `lanes/` directory, a `runs/verification/` receipt, a `judgment.json` or
  `audit.json`, a `verifier_lane` or `verifications` key, or `provenance: independent-verifier`
  anywhere in its own output. `assemble_audit.py` refuses a directory that holds
  `swarm-audit.json`, so single-auditor evidence cannot be assembled into a deep audit.
- **B, mutation.** The audit phase stays read-only, as above. Writing failing tests to the
  lane's PR is the auditor role's separate realization phase, governed by the CTO protocol and
  the auditor-authored test gate. This profile never performs it.
- **C, integration.** The CTO owns the combined proof. The profile consumes the CTO receipt
  for merged-tree claims and never rebuilds the merged tree. When the receipt is absent or does
  not bind the frozen heads, the claim is `UNKNOWN` (L9-UNKNOWN-001).
- **D, activation.** The profile is used by an auditor session started through the `/auditor`
  launch (campaign lane A1), which binds auditor mode with its required projections
  `ADMITTED_AND_CURRENT`. The skill being present never activates it
  (`governance/auditor-mode/MODE.yaml` `skill_presence_alone_activates: false`), and the skill
  stays `disable-model-invocation: true`. The script does not check mode state: it holds no
  activation authority to check.

## What the bundle proves

`verify` re-derives the census from the bundled snapshot, compares it byte-for-byte with the
bundled ledger, re-derives every probe it can from the bundled inputs (all but
`base_discrimination`), and checks input hashes and mutation results against their schema.
A hand-edited disposition fails. The bundle attests to what this run observed
(L9-EVIDENCE-001). It projects no readiness, convergence or merge permission
(`grants_permission: false`).
