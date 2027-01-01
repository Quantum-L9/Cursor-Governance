<!-- L9_META
schema: 1
parent: l9-pr-audit
layer: reference
role: swarm-auditor-profile
version: 2.0.0
status: active
-->

# Swarm-auditor profile: the CTO Auditor execution profile

This profile is the canonical execution profile of a CTO-commissioned Auditor (AUD:152-162,
AUD:482). It owns the Auditor's audit procedure; a CTO launch prompt delegates to it and does
not restate it. Its lifecycle steps and their AUD citations are in
[SKILL.md](../SKILL.md#swarm-auditor-lifecycle-aud183-229).

`l9-pr-audit` has two profiles. They share the same deterministic machinery and differ in
topology, in what they may claim, and in whether they contribute a verification PR.

| | `deep-audit` (default) | `swarm-auditor` |
|---|---|---|
| Entry point | `scripts/run_audit.py prepare` / `finalize` | `scripts/swarm_audit.py run` / `conclude` / `verify` |
| Topology | semantic lanes + independent verifier lane | one auditor, one session, no subagents |
| Census + closure | `build_change_ledger.py` (+ `deterministic_closure.py`) | the same functions, in-process |
| Probes | lanes run all six | disposed, executed or consumed (below); the rest owed by the auditor |
| Merged tree | lanes build and test it | consumed from the CTO combined proof, else `UNKNOWN` |
| Judgment | lanes + `judgment.json` | the auditor's own judgment, bound by `conclude` |
| Output | validated `audit.json` + ZIP bundle | `swarm-audit.json` (v4; v2 and v3 bundles still verify) + ledger, verification PR, verdict |
| Activation | explicit skill run | an auditor session started by the `/auditor` launch |

The deep-audit workflow is unchanged by this profile.

## Lifecycle, as commands and evidence

| Step | What the auditor runs | Evidence left behind |
|---|---|---|
| Bind | `/auditor` mode, its role record, the frozen snapshot, and `run --authority-root <Quantum-L9/.github checkout>` | `evidence/canonical-binding.json`; `bind` in the bundle: canonical authority `BOUND`, or `PENDING` with its reason; commission `NOT_EVALUATED` |
| Discover | `swarm_audit.py run` | census, closure, probes, composition, `judgment.owed` |
| Falsify | its own checks of every owed item, then `swarm_audit.py conclude` | `evidence/auditor-judgment.json`, `judgment`, `conclusion` |
| Realize | correctness criteria as its own commit on the audited head, in its own clone | a criterion failing on the defective head (negative witness) |
| Publish | an admitted route only: `ops/autonomy/audit_patch.py export` (builder applies with `git am`), or its own stacked PR once host attestation exists | the auditor's commit on the lane's pull request; today the stacked PR is refused (`HOST_ATTESTATION_UNAVAILABLE`) |
| Verify | `run` + `conclude` again on each new producer head | positive witness; unchanged criteria |
| Conclude | the `AUDIT PASS\|FAIL` transport (`ops/autonomy/audit_verdict.py`) | a verdict; when it rests on a bundle, its `Audit evidence:` line cites `evidence_binding.digest` (CIR-L10) |

Discover and Falsify are read-only. Realize and Publish happen at the lifecycle level, in the
auditor's own clone, never inside the census engine (AUD:229). The routes and their admission
are in `SKILL.md` lifecycle step 5 (reconciled 2026-12-26); neither is retired, and the auditor
never pushes to the producer branch.

## Run

```bash
S=skills/l9-pr-audit/scripts
python $S/swarm_audit.py run --snapshot RUN/snapshots/pr-N.json --out OUT \
    [--frozen-set RUN/frozen-pr-set.json] [--combined-proof <cto_integrate receipt>] \
    [--base-tree <base checkout>] [--head-tree <head checkout>] \
    [--test-command "<authorized test command>"] [--max-mutations 20] \
    [--admitted-subjects] [--composition-evidence <existing verifier output> ...] \
    [--law-file AGENTS.md --law-file docs/adr/0042.md ...]   # read from --head-tree
python $S/swarm_audit.py conclude --bundle OUT --judgment JUDGMENT.json --out OUT2
python $S/swarm_audit.py verify --bundle OUT2
```

The snapshot is the one `collect_snapshot.py` writes. `run` and `conclude` validate their own
bundle before they return, and exit non-zero when that fails. Both print the owed items, the
outcome, the blockers, `evidence_digest` and `document_sha256`.

## What `run` and `conclude` do and never do

- Neither runs a `git` or `gh` command, opens a network connection or launches a lane.
- `run` reads `--snapshot`, `--frozen-set`, `--combined-proof`, `--base-tree` and `--head-tree`
  and writes only inside `--out`, which must be empty. Executions run in a disposable copy
  under `--out/scratch` (removed at the end) with `TMPDIR` pointed there.
- `--test-command` is parsed to argv and run without a shell unless `--allow-shell` is given,
  exactly as `execute_mutation_probe.py` does. Pass only an authorized project test command.
- `conclude` reads a bundle that `verify` accepts and that carries no judgment yet. It copies
  that bundle into a new, empty `--out` outside it and adds the judgment there. It never
  modifies the source bundle and re-executes nothing, so the owed set cannot drift between
  runs.

## Probe dispositions

| Probe | How the profile disposes it |
|---|---|
| `adversarial_input` | `NOT_APPLICABLE` when every changed file is documentation, test or workflow; otherwise `NOT_DONE`, owner `auditor`, with the public-contract, failure-edge and config-precedence seeds |
| `base_discrimination` | `NOT_APPLICABLE` by the same rule. With `--base-tree` and `--test-command`: the head's changed tests are overlaid on a copy of the base and run; `FAILS_ON_BASE` or `PASSES_ON_BASE`. A base tree that differs from the snapshot's base content is `UNKNOWN`. Without the inputs, or with no changed test: `NOT_DONE` |
| `merged_tree` | No frozen set: `UNKNOWN`. No stack or overlap edge: `NOT_APPLICABLE`. Edges: a CTO receipt (`cto_integrate.py`, schema `l9.cto-integration-receipt/v1`, validated by `cto_integrate.validate_receipt`) for the same repository, not a diagnosis, naming this PR and every related PR at its frozen head is `DONE` with outcome `PASS` or `FAIL`. Anything else is `UNKNOWN` |
| `ci_causality` | `NOT_APPLICABLE` when no check is failing; otherwise `NOT_DONE`, owner `auditor`, with the CI-causality seeds |
| `ingress_reachability` | `NOT_APPLICABLE` by the docs/test/workflow rule; otherwise `NOT_DONE`, owner `auditor`, with the orphan-artifact, producer/consumer and bypass seeds |
| `law_conformance` | No `--law-file`: `NOT_DONE`, owner `auditor` (read the law yourself). With `--law-file` (repository paths, read from `--head-tree` and copied into `inputs/law/`): the rules `scripts/law_seeds.py` seeds (normative, naming a changed path or quoting a distinctive span the diff contains) are `law_seeds`, and the probe is `NOT_DONE`, owner `auditor`. No rule names the diff: `NOT_APPLICABLE`. No named file exists at the head: `UNKNOWN`. No file class rules it out |

With `--head-tree` and `--test-command`, each `MUTATION_EXECUTION` closure seed (up to
`--max-mutations`) runs through `execute_mutation_probe.py`; its schema-valid result lands in
`probes/mutations/`.

`auditor_judgment_required` lists every probe that is `NOT_DONE` or `UNKNOWN`.

Bundles are `l9.pr-audit.swarm-audit/v4`. A v2 bundle, written before `law_conformance`, still
verifies with its five probes, and a v3 bundle, written before the canonical binding report, with
its fixed pending Bind, because a published verdict may cite one (`ops/autonomy/audit_verdict.py`
re-verifies it at its commit). A v2 bundle that carries a law probe or law input is refused, and
so is a v2 or v3 bundle that claims a Bind.

## Judgment dispositions

`judgment.owed` lists every item the deterministic machinery left open. An item marked adverse
carries deterministic evidence against the change.

| Item | Owed when | Adverse when |
|---|---|---|
| `probe:<name>` | the probe is `NOT_DONE` or `UNKNOWN`, or `DONE` with outcome `FAIL` or `PASSES_ON_BASE` | the outcome is `FAIL` or `PASSES_ON_BASE` |
| `composition:<name>` | the obligation is `UNKNOWN` or `FAIL` | it is `FAIL` |
| `mutation:<id>` | the mutation result is not `KILLED` | it `SURVIVED` |
| `mutation:unexecuted` | some mutation candidates were not executed | never |
| `law:<seed_id>` | `law_conformance` carries that seed (it replaces `probe:law_conformance`). `PASS` = the rule holds; `FINDING` = the diff violates it, with `requirement.statement` the rule and `requirement.authority` the seed's `source` | never |

Items that are not owed are closed by the deterministic machinery itself, for example a
`NOT_APPLICABLE` probe or a `PASS` composition obligation.

The auditor writes a judgment (`l9.pr-audit.swarm-judgment/v1`, schema
`schemas/swarm-audit.schema.json` `$defs/judgment_input`). It names the repository, PR and head
it judges, and holds one entry per owed item.

| Disposition | Requires |
|---|---|
| `PASS` | `rationale` and at least one `evidence` locator. Refused on an adverse item |
| `FINDING` | `rationale`, the governing `requirement` (`statement` and `authority`), and at least one `evidence` locator (AUD:362) |
| `UNKNOWN` | `rationale` and `needed`: the evidence that would resolve it |

`conclude` refuses, with exit 2 and before writing anything:
- a judgment that fails its schema;
- a judgment bound to another repository, PR or head (AUD:405);
- a repeated item;
- an entry for an item that is not owed, because a deterministic disposition is never
  overridden (L9-VALIDATION-001);
- `PASS` on an adverse item.

An owed item with no entry stays `undispositioned`. `judgment.complete` is true only when
every owed item has an entry and none of them is `UNKNOWN`.

## Conclusion

`conclusion.outcome` is the audit's own outcome. It is never merge readiness.

- `FINDINGS` when the judgment records any finding.
- Otherwise `UNRESOLVED` while any blocker remains:
  - every undispositioned item;
  - every `UNKNOWN` item.
- Otherwise `NO_FINDINGS`.

*Amended 2026-12-12, lane CIR-L10 (operator CIR-D1 A):* the pending Bind (`bind:F-AUD-DCB`) is
no longer a blocker. It is reported by name in `bind.canonical_authority` and by
`swarm_audit.pending_bindings`, and is never reported as bound. `verify` re-derives the Bind from
the verifier report the bundle keeps, so a claimed Bind without an admitted report is refused. It
shows what that verifier reported when the audit ran, not what is current later. A bundle concluded before this
amendment lists it among its blockers. `verify` still accepts that bundle, and
`audit_verdict.verify` sets that one blocker aside. An Unknown never becomes a clean outcome
(L9-UNKNOWN-001; AUD:403). How the CTO-facing verdict line carries
an `UNRESOLVED` outcome is the verdict grammar's to decide, and `ops/autonomy/audit_verdict.py`
owns that grammar (AUD:384).

## Evidence binding

`evidence_binding` records four things:
- the audited subject: repository, PR, base and head;
- the sha256 of every bundle file except `swarm-audit.json`;
- `document`, the sha256 of `swarm-audit.json` without `evidence_binding`. It covers
  observations stored only in the document, such as base discrimination, which `verify`
  cannot re-derive. Two runs that observed different outcomes therefore never share a digest,
  and an edit to such an observation fails `verify`;
- `digest`, the sha256 of the canonical JSON of the three above.

A verdict that rests on a bundle **must** cite that digest on its `Audit evidence:` line
(`<owner>/<repo>:<path>/swarm-audit.json@<commit> sha256:<digest>`). It is a compact pointer to
verified evidence, not a second store of findings (AUD:381-386). `audit_verdict.verify`
re-verifies the cited bundle, and no other reference form is accepted.

*Amended 2026-12-12, lane CIR-L10 (operator CIR-D1 A; supersedes CTO REMEDIATE 1920):* the bundle
is evidence when provided, never a universal hard dependency. A PASS citing none is accepted on
the auditor's judgment and recorded as `auditor-judgment (bundle not provided)`, never as
verified. A cited bundle that does not verify, or that concludes `FINDINGS`, still refuses the
PASS.

## Composition obligations (repositories with admitted subjects)

A PR can pass CI, pass its own delta check and emit schema-valid output while it breaks a
subject that was already approved. Quantum-L9/.github#331 is the witness: its rehearsal was
green, yet #324 had edited approved v3.48 bytes in place. A single-PR PASS does not discharge
the obligations below.

They apply in any of these cases:
- the PR is in `Quantum-L9/.github`;
- the PR changes a path under `semantics/`, `docs/semantic-foundation/` or
  `generated/governance/`;
- the auditor passes `--admitted-subjects`.

Otherwise they are `NOT_APPLICABLE`.

| Obligation | Closes on |
|---|---|
| (a) `admitted_subjects_verifiable`: every previously admitted subject still verifies | existing-mechanism evidence |
| (b) `owner_authority`: new records carry owner authority | existing-mechanism evidence |
| (c) `predecessor_identity`: predecessor identities keep their meaning | existing-mechanism evidence |
| (d) `classification_preserved`: candidate and admitted stay distinct | existing-mechanism evidence |
| (e) `native_consumer_resolution`: the native compiler or consumer resolves the change | evidence from a `native_consumer` mechanism; a registration pass alone leaves it `UNKNOWN` |
| (f) `integrated_subject_review`: the exact integrated subject is reviewed | the CTO combined proof naming this PR at its head (Conflict C) |

Evidence is the recorded output of an existing verifier, run by the auditor on the exact head
(`schemas/composition-evidence.schema.json`). It is passed with `--composition-evidence`. No new
engine is admitted. Only the mechanisms in `MECHANISMS` count, each with a role:

- `registration`: `.github` `scripts/validate-semantics.py`, `ops/admit-profiles.py`,
  `ops/registry-completeness.js` and `scripts/verify-pack.sh`;
- `native_consumer`: Cursor-Governance `tools/authority/produce_projection_bundle.py`,
  `tools/authority/verify_coding_projection.py`, `scripts/verify_canonical_authority.py` and
  `skills/l9-coding-agent/scripts/verify_canonical_binding.py`.

An obligation is evaluated as follows:

- **`FAIL`** when any of its evidence fails: a non-zero exit, a failed check, or a
  `FAIL ` line in the scanner output.
- **`PASS`** only when a mechanism allowed for it passes on the head.
- **`UNKNOWN`** in every other case:
  - no evidence was supplied;
  - the evidence fails its schema;
  - the mechanism is not on the list;
  - the evidence is bound to another revision;
  - the scanner output is absent or empty (absent output is never treated as fixed).

`composition.open` lists every obligation that is not `PASS`. A `FAIL` or `UNKNOWN` obligation
is owed to the auditor's judgment, and a `FAIL` can never be judged `PASS`.

## Conflict resolution

These are the conflicts between the deep workflow and the CTO swarm auditor role, as
resolved for this profile.

- **A, delegation.** The swarm profile never spawns semantic lanes or a verifier.
  - Its output states `topology: single-auditor`, `semantic_lanes: 0` and
    `independent_verification: NOT_PERFORMED` as schema constants.
  - `verify` rejects a bundle that carries any of these:
    - a `lanes/` directory or a `runs/verification/` receipt;
    - a `judgment.json` or an `audit.json`;
    - a `verifier_lane` or `verifications` key, or `provenance: independent-verifier`, anywhere
      in its own output, the auditor's judgment included.
  - `assemble_audit.py` refuses a directory that holds `swarm-audit.json`. So single-auditor
    evidence cannot be assembled into a deep audit.
- **B, mutation.** Discover and Falsify stay read-only, as above. Realize and Publish are
  separate lifecycle stages on the auditor's own commits:
  - publication goes only through the sanctioned path, within the commission;
  - the auditor never pushes to the producer branch and never changes product code or
    verification enforcement (AUD:280-290).
  Publication authority belongs to the role, commission and publication machinery. This profile
  claims none of it, and the census engine never performs these stages.
- **C, integration.** The CTO owns the combined proof. The profile consumes the CTO receipt
  for merged-tree claims and never rebuilds the merged tree. When the receipt is absent or does
  not bind the frozen heads, the claim is `UNKNOWN` (L9-UNKNOWN-001).
- **D, activation.** The profile is used by an auditor session started through the `/auditor`
  launch (campaign lane A1), which binds auditor mode with its required projections
  `ADMITTED_AND_CURRENT`.
  - The skill being present never activates the profile
    (`governance/auditor-mode/MODE.yaml` `skill_presence_alone_activates: false`).
  - The skill stays `disable-model-invocation: true`.
  - The script does not check mode state. It holds no activation authority to check, and it
    records the commission as `NOT_EVALUATED`.

## What the bundle proves

`verify` checks the bundle as follows:
- It re-derives the census from the bundled snapshot and compares it byte for byte with the
  bundled ledger.
- It re-derives every probe it can from the bundled inputs (all but `base_discrimination`).
- It checks the input hashes, and checks the mutation results against their schema.
- It re-derives the owed items, the judgment, the conclusion and the evidence binding.
- It rejects any added, removed or altered file.

A hand-edited disposition fails. The bundle attests to what this run and this auditor
observed and judged (L9-EVIDENCE-001). It projects no merge readiness, convergence or merge
permission (`grants_permission: false`).

## Getting the bundle to a commit

`audit_verdict.py` reads a cited bundle from a GitHub commit, and an auditor pushes nothing. So a
carrier commits the bytes and the auditor states their digest. Tool: `ops/autonomy/audit_evidence.py`.

1. **Auditor**, after `conclude`: run
   `audit_evidence.py export --bundle <judged bundle> --clone <clone with the audited commits>`
   and print nothing else in that call. The line starts `L9-AUDIT-EVIDENCE/1 1/<parts>`; with more
   than one part, repeat with `--part 2` and so on, one call each. Report each event uuid and the
   bundle's digest.
2. **Carrier**, a session that wrote no commit of the audited pull request: read each event with
   `get_event`, then run
   `audit_evidence.py receive --auditor-session <id> --event-uuid <uuid> --lane-pr <owner>/<name>#<n>`
   (repeat `--event-uuid` in part order) in a fresh worktree. It rebuilds the bundle, verifies it
   and writes `reports/audit-evidence/pr-<n>/<head>/`. Commit exactly that directory, publish it as
   its own pull request, and close that pull request without merging: GitHub keeps the commit.
3. **Auditor**: check that the committed digest is its own, then post the verdict with the
   `Audit evidence:` line naming that commit and digest.

The verdict check is unchanged: one changed byte is `AUDIT_EVIDENCE_UNVERIFIED`. The auditor must
be registered in a committed `cto-grants.json`, as for a test patch.
