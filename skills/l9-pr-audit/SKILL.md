---
name: l9-pr-audit
description: deep-audit one or more GitHub pull requests against current repository architecture, invariants, contracts, ownership, CI, reviews, change proportionality, and cross-PR interactions, using a deterministic evidence census plus recursive verification to produce a revision-bound audit and PR Remediation Contract without mutating the target repository. use when auditing PR correctness, completeness, architecture alignment, merge readiness, or downstream remediation evidence.
disable-model-invocation: true
metadata:
  skill_schema: 1
  version: "1.0.0"
---

# L9 PR Audit

## Purpose

Deep-audit the exact current heads of one or more pull requests against the target repository's actual architecture and operational law. Use a deterministic adversarial census plus bounded LLM judgment to actively falsify material positive conclusions. Produce an evidence-complete, revision-bound audit that a downstream remediation agent can act on without repeating basic discovery.

The audited repository is read-only. This skill may create local audit artifacts and the requested ZIP, and its one write to an audited PR is one review thread per finding, P-rated, at the exact failing location ([references/finding-threads.md](references/finding-threads.md)). It never edits, pushes, approves, closes, merges, or opens a PR on the audited repository, and it never writes the PR body. The one contribution it makes is the `swarm-auditor` profile's own verification contribution (lifecycle steps Realize and Publish below). It is the auditor's own test-only commit, it reaches the lane only by a route the commission's publication machinery admits, and the auditor never pushes to the audited PR's branch.

## Ownership boundary

- `l9-pr-audit` owns the read-only PR evidence census, changed-symbol census, claim-validation matrix, adversarial falsification ledger, producer/consumer closure, isolated mutation discrimination, semantic review-thread closure, orphan-artifact reachability, objective/scope reconstruction, deep correctness/completeness/architecture review, change-discipline audit, invariant/contract/CI/review/preservation/anti-bypass/cross-PR audit, obligation closure, and evidence-rich remediation handoff.
- `l9-pr-digest` is donor intelligence only. Its useful scope/expansion/proportionality detectors are harvested into this pack; runtime audit execution must not depend on `l9-pr-digest` being installed or invoked.
- `l9-pr-remediation` or another explicitly authorized coding agent owns mutation and convergence of repository code. Audit-only mutation discrimination is limited to disposable temporary copies and never grants mutation authority over the audited repository. Its deterministic signal-census and review/CI convergence patterns may be harvested, but `l9-pr-audit` does not become a second remediation engine. The audit phase remains read-only.
- Repository domain owners retain semantic authority. This skill cites their law; it does not become a competing source of truth.
- The remediation adapter changes downstream work shape only. `autoremediate=0` is the default, so bundle generation never silently launches repair. When a remediation executor is explicitly invoked, the generated PR Remediation Contract is the downstream execution contract and remains subordinate to current user authority and repository law.
- `schemas/audit-output.schema.json` owns structural audit shape. `scripts/build_audit_bundle.py` owns cross-field semantic validation and deterministic projections. Do not duplicate either contract in another validator.

## Required inputs

- Target GitHub repository, as URL or `owner/repo`.
- PR scope. If specific PRs are supplied, audit exactly those. If the user requests all open PRs, or supplies only a repository in an audit request, freeze all PRs open at audit start.
- Current repository and PR evidence sufficient to bind exact default-branch, base, and source-head revisions.
- The original prompt/task contract used to generate the PR when available. This is preferred intent evidence for objective closure, scope/non-goals, proportionality, failure-path expectations, and expected tests, but the audit must continue when it cannot be recovered.

Do not ask for inputs already recoverable from the repository or current conversation. If a material binding cannot be resolved, record `UNKNOWN` and fail the affected completeness, readiness, or convergence claim closed.

## Authority order

1. Latest explicit user scope and constraints.
2. Current repository architecture law, semantic owners, and scoped instructions.
3. Authoritative invariants, contracts, schemas, ADRs, policy, generators, mutation guards, and enforcement owners.
4. Original PR-generation prompt/task contract for historical requested objective, explicit scope, non-goals, and acceptance criteria only; it never overrides current repository law, current contracts, or newer user authority.
5. Reproducible runtime, CI, measurement, and validation evidence bound to the revision actually tested.
6. Current implementation and tests as evidence, not automatic authority.
7. PR description, commits, reviews, and review threads after reconfirmation against the current head.
8. Current documentation and historical plans.
9. Labeled inference.
10. `UNKNOWN`.

Higher authority wins. An index or pointer is navigation evidence, not a replacement for the semantic owner it cites. Never let a green check prove architecture, a PR description redefine repository law, or an inference masquerade as observed state.

## Runtime laws

1. **Target and inspection scope are explicit.** Record what was inspected, what was excluded or inaccessible, and whether each exclusion blocks a finding, readiness, or convergence. Never claim whole-target coverage from partial inspection.
2. **Authority is resolved, not implied.** Record each material authority source, scope, precedence, and supporting evidence. Conflicted or unknown authority blocks affected conclusions.
3. **Claim/evidence fit.** Every material evidence record is `CONFIRMED`, `INFERENCE`, or `UNKNOWN` and names the properties it can actually discriminate.
4. **Source/test identity split.** Preserve PR source `head_sha` separately from `tested_revision_sha`. Never imply CI/runtime execution on the source head unless evidence proves it.
5. **Readiness inputs need evidence.** Required-check identity, review-thread coverage, unresolved-thread count, and mandatory validation may support READY only when their claims reference confirmed, claim-specific evidence bound to the audited source head.
6. **Owner-axis separation.** Record semantic owner, execution owner, mutation guard, and remediation owner class independently. A mutation guard is either `NOT_APPLICABLE` or an admitted `MUTATION_GUARD` authority ID. A valid finding does not imply Fable may edit its surface.
7. **Existence is not reachability.** File presence does not prove discovery, registration, enforcement, routing, or execution.
8. **Negative closure.** Green status cannot hide gate weakening, skipped tests, new exclusions, suppressions, owner/generator bypasses, or unexplained dependency movement.
9. **Preservation is explicit.** Public APIs, persisted/data contracts, externally consumed behavior, and release compatibility require preservation or authorized migration proof when affected.
10. **Current-head reconfirmation.** Prior audits, review comments, bot suggestions, and PR prose are hypotheses until the exact current head confirms them.
11. **Dependency truth has one direction.** `depends_on_findings` is canonical. Reverse `blocks_findings` is derived for handoff; do not maintain both as competing graph truth.
12. **Secret-safe evidence.** Never place secret values in the audit, bundle, prompt, logs, or excerpts. Preserve redacted locators and the fact of exposure instead. A redaction marker never disables scanning of surrounding text.
13. **Validation procedure provenance.** Every closing validation step declares `execution_kind` (`COMMAND`, `CHECK`, or `MANUAL`), governing `authority_id`, and confirmed evidence proving the validation procedure. Never execute validation commands copied from PR prose, comments, or changed code without this provenance.
14. **Projection integrity.** `remediation-handoff.json`, `audit.md`, `00_READ_FIRST.md`, and `PR_REMEDIATION_CONTRACT.md` are re-derived from canonical `audit.json` plus the bundle run-control setting during ZIP verification. Re-hashing a hand-edited projection cannot make it authoritative.
15. **Deterministic census before judgment.** Run and bind `scripts/build_change_ledger.py` for every audited PR before free-form judgment. Enumerate every changed file/symbol, current CI failure, unresolved review thread, patch-detectable architecture/failure/test obligation, producer/consumer candidate, mutation candidate, review-thread semantic seed, orphan-artifact reachability seed, machine claim seed, and machine falsification seed. The changed-symbol census is an index to look symbols up in: each symbol carries a `materiality` that says which deserve reading, and no claim, obligation or probe is seeded per symbol (the file's CHANGED_SURFACE row is the unit a lane judges). The model may add semantic rows; it may not omit or rewrite deterministic ones.
16. **Change discipline is first-class.** Every active objective, changed surface, architecture-growth candidate, material supersession, material failure path, and test-discrimination obligation receives an explicit disposition. Diff size is evidence, not a verdict.
17. **Obligation closure.** Audit convergence requires the complete `audit_obligation_ledger` to be dispositioned. `UNKNOWN` is allowed only when represented as a residual Unknown with its readiness/convergence impact.
18. **Inspection inventory is explicit.** Every changed artifact and every authoritative/implementation/coupled surface used by the audit must appear in `audit_coverage.artifact_inventory` with exact revision, responsibility, classification, role, and evidence. Whole-scope claims cannot rest on an implicit browsing trail.
19. **Domain outcomes have one owner.** `audit_coverage.domain_assessments` is the sole audit-domain disposition store. Assess every canonical domain exactly once as `PASS`, `FAIL`, `NOT_APPLICABLE`, or `UNKNOWN`; do not maintain parallel completed/skipped domain truth.
20. **Architecture policy adapters are explicit.** Record project/domain/platform architecture adapters separately from provider adapters. Bind each applied adapter to governing authority, exact scope, rule domains, validation methods, and evidence. Never import an adapter from a neighboring project by similarity.
21. **Boundary ownership is canonical data.** Record component responsibilities plus material communication/routing/orchestration/data/config/security/policy/validation/source-of-truth boundaries in `boundary_map`. A finding's semantic owner must resolve to that map rather than exist only in prose.
22. **Blocking decisions require proof.** Distinguish whether a finding was `PR_INTRODUCED`, `PR_EXPOSED`, `PRE_EXISTING`, or `UNKNOWN`. A merge-blocking finding requires an authority-backed `merge_blocking_basis` with confirmed evidence that discriminates the blocking decision.
23. **Underbuilt controls are audited explicitly.** `change_discipline.control_adequacy` records whether required contract, boundary, security, reliability, observability, validation, ownership, and source-of-truth controls are adequate, underbuilt, not applicable, or unknown. Underbuilt controls require findings.
24. **Red-team surfaces are machine-owned.** Bind one deterministic change ledger per audited PR. `changed_symbol_ledger` (index rows, `scope_disposition` `INDEX_ONLY` until a lane judges the symbol), machine-seeded `claim_validation_matrix` rows, and machine-seeded `falsification_ledger` rows must preserve that census exactly; the model may add semantic rows but may not delete, rename, or rewrite machine seeds.
25. **Positive claims must survive attack.** Every material `SUPPORTED` claim requires claim-specific validation and all applicable falsification probes to `SURVIVE`. A `FALSIFIED` probe refutes the claim; an `INCONCLUSIVE` probe prevents positive closure. Use LLM judgment only when the probe declares why deterministic closure is insufficient.
26. **Recursive verification proves saturation.** Run at least one discovery pass and one final verification pass. A `CONVERGED` audit requires the final verification pass to re-observe every retained finding and decided row (lane evidence for surfaces, probes, requirements and domains; the census rebuilt byte-identically for the mechanical rows; an independent verdict on the exact head for every merge-blocking finding) and discover zero new material information; if verification finds something new or any applicable attack remains inconclusive, perform another bounded reconciliation/verification pass instead of stopping.
27. **Deterministic closure owns enumerable audit completeness.** Load [references/deterministic-closure.md](references/deterministic-closure.md). Public-contract deltas, SSOT candidates, bypass paths, supersession liveness, changed failure edges, config precedence, dependency causality/pairing, diff hunks, root-cause dominance, severity bounds, reverse validation coverage, CI causality, generated provenance, and architecture-economy proof must use their canonical machine/semantic closure rows. Do not substitute reviewer prose for a required disposition.
28. **Canonical global law is bound, not recalled.** The global L9 layer (invariants, contracts, admission and escalation rules, conformance and receipt semantics) enters the audit only through [integrations/CANONICAL_AUTHORITY_BINDING.yaml](integrations/CANONICAL_AUTHORITY_BINDING.yaml): run `scripts/verify_canonical_authority.py` (mode `admitted`, with a `Quantum-L9/.github` checkout) before workflow step 2 and record its `canonical_authority_binding` object verbatim in `audit.json` before any finding or authority source cites global law. It binds the six domains `l9.domain-consumer-binding/pr-audit@2` requires, all or none, as separate views that are never merged. An `authority_resolution.sources` entry of kind `CANONICAL_LAW` requires status `ADMITTED_AND_CURRENT` and a `canonical_ref` naming the bound source class and digests, whose `record_id` equals the `authority_id` and names a record that exists in that namespace of the one bound domain view its `composition_digest` names (the builder resolves it on disk; a canonical-looking id with matching digests is not bound law). `BUNDLE_VERIFIED` (mode `candidate`) is non-authoritative inspection: its citations are `INFERENCE`, never `CONFIRMED`. `UNAVAILABLE`, `REJECTED` and `STALE` leave `authority_resolution` short of `RESOLVED`, so readiness and convergence cannot close on recalled law. Repository-local law is unaffected and stays discovered per run.

## Run control

- Default `autoremediate=0`. Audit, validate, build, and return the remediation bundle only. Do not automatically invoke a remediation executor.
- `autoremediate=1` is valid only when the latest explicit user instruction enables it for that run. The audit phase itself remains read-only; execution must be handed to a separately authorized remediation executor.
- The bundle records the `autoremediate` value in `remediation-handoff.json` and `MANIFEST.json` so verification cannot silently change the run mode.
- Publication authority in the remediation contract is limited to validated fixes on the existing affected PR branches through the canonical SSOT Makefile `make pr` surface. The target repository Makefile is never the publication authority.

## Quickstart

One run directory holds every artifact; the audited repository is only read (PR head refs are
fetched into the given clone). `--clone` may be the existing checkout of the audited repository:
the only write to it is the fetched `refs/remotes/origin/pr/N` refs.

```bash
S=skills/l9-pr-audit/scripts
python $S/run_audit.py prepare --repo OWNER/NAME --clone PATH --run-dir RUN [--pr N ...] \
    [--authority-root <Quantum-L9/.github checkout>] [--profile quick|deep] [--warm] \
    [--law-file AGENTS.md --law-file docs/adr/0042.md ...]   # law_conformance seeds; cite each in judgment.json
#   -> snapshots, change ledgers, canonical binding, machine rows, lanes.plan.json (one lane
#      per PR with its merged_with partners and stack_group, the trees each probe tests, the
#      test selection); --warm runs every head's and every stack group's merged tree's test
#      command once now, at most L9_PR_AUDIT_TEST_SLOTS (default: the CPU count) at a time
# Launch every planned lane, one semantic lane each, in one batch
# (references/semantic-lane.md); run_tests.py caps the test processes, so never batch the lanes;
# each runs its tests through run_tests.py (one execution per tree and command, shared by all
# lanes), runs the five beyond-CI probes, judges the requester's requirements, and writes
# RUN/lanes/<lane>.json (schemas/lane-findings.schema.json), attaching a `reproduction` (a
# command or a source pattern a script can check) to every merge-blocking finding.
python $S/run_audit.py finalize --run-dir RUN --check --lane NAME   # each lane, alone, before handing back
#   -> checks that lane's file and reproduces its merge-blocking findings by script, from the
#      `reproduction` each one carries (scripts/reproduce_findings.py); no verifier lane
python $S/run_audit.py post-lane --run-dir RUN --lane NAME [--clone PATH] [--no-post]
#   -> re-runs that check, then posts one P-rated review thread per finding in the lane
#      (runs/threads/<lane>.plan.json, <lane>.posted.json). --no-post only plans them.
#      Exit 5: a finding cites the exact line of one another lane posted; drop it, or
#      --distinct ID. close holds it too, and exits 3, until then.
# Then write RUN/judgment.json (schemas/judgment.schema.json): authorities (one MUTATION_GUARD),
# boundary model, reconciliation.
python $S/run_audit.py close --run-dir RUN [--deliver PATH.zip] [--no-post]
#   -> the whole close after judgment.json, in one command: reproduces what is left, re-collects
#      the heads, rebuilds each census byte for byte, writes receipt.json and uncovered.json,
#      then runs finalize. `verify` and `finalize` remain as its two halves:
python $S/run_audit.py verify --run-dir RUN [--clone PATH] [--plan]
python $S/run_audit.py finalize --run-dir RUN --check   # optional: refusals grouped by lane, run untouched
python $S/run_audit.py finalize --run-dir RUN [--deliver PATH.zip] [--no-post]
#   -> assemble -> derive -> validate -> bundle -> verify; prints per-PR readiness, the
#      findings only the audit caught, and any probe / objective / verification gaps;
#      then posts any finding that still lacks an open thread (runs/threads/posted.json).
#      --deliver copies the ZIP out (operator invocations); --no-post only plans the threads.
python $S/run_audit.py status --run-dir RUN [--json]
#   -> the next step the run still owes (prepare, lanes, post-lane, judgment, close) and its
#      command; exit 0 only on DONE, when every finding has an open thread on its PR
```

An invocation of this skill ends only at `status: DONE`, or at a `close` that exits 3 with
each unposted finding named ("Run to completion" below). Do not end the turn in between.

The audit does not repeat CI. A PR's own test selection on its own head is CI's work, and so is
a merged tree equal to a head CI built (`--head-tests ci`, the default; the required checks in
the snapshot are the evidence). The audit spends compute only where CI cannot see: a merged tree
no head equals, a PR's new tests on its base, and the probes a lane writes. `--head-tests run`
restores the local head runs.

A merge-blocking finding is verified by script, not by a second lane: `reproduce_findings.py`
runs the finding's `reproduction` on the frozen head and records `REPRODUCED`, `NOT_REPRODUCED`
or `INCONCLUSIVE`. A blocking finding with no `reproduction` stays blocking and is named
unverified (`U-VERIFY-<id>`).

Profiles: `quick` (default) runs only the test files the change touches (changed tests, tests
importing a changed module, a changed skill's test directory), as the floor a lane may widen and
never narrow, and reports itself as selected tests only; `deep` (opt-in, `--profile deep`) runs
the directories of those tests. A stack or overlap group is merged once, as one tree
(`merged:<every PR of the group>`), and tested once for all its lanes; pairwise trees are planned
only for a group that does not merge cleanly (`trees[].merge_conflict`). Tests run in a git
checkout of the tree under `RUN/work/trees/`, so `git ls-files` works there. Test results live in
`RUN/runs/tests/` (`scripts/run_tests.py`, `schemas/test-run.schema.json`); the receipt pins
every record a lane cites.

Open PRs outside the audited set are frozen as `external_prs` beside it: a lane names a stack
parent or overlap partner there, never in `prs`, and an external stack edge makes `merged_tree`
applicable. Evidence is projected by the property each record declares in `proves`, not by order.

`prepare` prints a `WARNING` with the refusal reason and its repair when the canonical authority
is not `ADMITTED_AND_CURRENT` (for example a shallow `--authority-root`): repair it before the
lanes run, or the run cannot reach CONVERGED. Editing `judgment.json` or a `verify-*.json` after
`verify` makes the receipt stale, and `finalize` refuses until `verify` runs again. The receipt attests
each PR on its own: its head, its census and an independent verdict on each of its blockers. A gap
withholds READY only from the PRs it concerns; a head that moved, or a PR closed without merging,
concerns every open PR stacked on it too, and a merge at another head every open PR of its
`stack_group`. The threads this run wrote are left out of the rebuild while the audit still reports
their finding; an open thread of a withdrawn finding is a difference, and so is one anyone else
opened since the freeze, even when it carries one of this audit's finding ids. The receipt re-runs no lane
probe or validation command, so those project as `lane-reported`.

Unadjudicated machine rows and an unadmitted canonical binding become residual Unknowns, so a
first run is honestly `NOT_CONVERGED`; readiness is still projected per PR from that PR's own
findings and the ruleset gates observed on its head.

Correctness and completeness are enforced, not requested: a PR cannot project READY while any
applicable probe (`adversarial_input`, `base_discrimination`, `merged_tree`, `ci_causality`,
`ingress_reachability`, `law_conformance`) is `NOT_DONE`; `merged_tree` cannot be waived for a
stacked or overlapping PR; every law seed the census draws from the `--law-file` law is ruled
`HOLDS` or `VIOLATED` with a locator, and a `VIOLATED` one names a finding; a requirement that is not `MET` must be backed by a finding; a lane cannot ignore
a linked issue in favor of the PR body; and a merge-blocking finding blocks only after a different
lane reproduces it.

## Profiles

The skill has two profiles over the same deterministic, read-only machinery (AUD:231-244).

| | `deep-audit` | `swarm-auditor` (CTO Auditor) |
|---|---|---|
| Use | ordinary read-only PR audits and remediation handoffs | an Auditor commissioned by a CTO |
| Canonical binding | required (law 28) | required: Bind (below) |
| Registered Auditor commission | not required | required |
| Read-only assessment | yes | yes |
| Semantic lanes | existing lane + verifier topology | one auditor owns all judgment |
| Verification contribution | never | when findings require one, by a route the commission's machinery admits (step 5) |
| Output | `audit.json` + remediation contract | evidence bundle, verification contribution, verdict |

The workflow above is the `deep-audit` profile. It is preserved unchanged (AUD:231-233, AUD:481).
The `swarm-auditor` profile is the canonical CTO Auditor execution profile (AUD:152-162,
AUD:482): [references/swarm-auditor-profile.md](references/swarm-auditor-profile.md) owns its
procedure. Load that file before running any lifecycle step.

### Swarm-auditor lifecycle (AUD:183-229)

The skill owns the whole lifecycle. Each step names its owner and the evidence it leaves.

1. **Bind** (AUD:187-189). Bind the commission, exact revision, scope and canonical authority.
   - **Commission:** the session's role record and an ACTIVE `/auditor` mode. The script
     records `bind.commission: NOT_EVALUATED`, because it holds no authority to check either.
   - **Revision and scope:** the frozen snapshot (`collect_snapshot.py`) and the CTO assignment.
   - **Canonical authority:** pass `--authority-root <Quantum-L9/.github checkout>` to
     `swarm_audit.py run`. It runs `scripts/verify_canonical_authority.py`, the check law 28
     requires, and keeps the report in the bundle. `bind.canonical_authority` is `BOUND`, with the
     consumer binding and the digest of each of the six domain views, only when that report is
     `ADMITTED_AND_CURRENT`. Otherwise it is `PENDING` with the reason, and no global-law citation
     is `CONFIRMED`. A pending Bind is reported by name (`bind:F-AUD-DCB`,
     `swarm_audit.pending_bindings`) and does not by itself force `UNRESOLVED` (operator CIR-D1 A,
     2026-12-12, lane CIR-L10). Unknown and undispositioned items still block.
2. **Discover** (AUD:193-195). Run `scripts/swarm_audit.py run` on the frozen head. It produces
   the census, deterministic closure, the six beyond-CI probes and composition obligations. With
   `--head-tree` and `--law-file` (repeat per law file), `law_conformance` seeds every rule of that
   law that names the diff and owes one `law:<seed>` item per rule. The auditor then reads the
   rest of the repository-local law the change answers to. The run is read-only
   (AUD:227-229).
3. **Falsify** (AUD:199-201). The bundle lists every item its machinery could not close in
   `judgment.owed`. The auditor discharges each one in its own session: counterexamples, base
   re-runs, CI causality and ingress traces. It then records a disposition for each owed item
   (`PASS`, `FINDING` or `UNKNOWN`) and binds the record with `swarm_audit.py conclude`. Read-only
   helpers may gather evidence, but they never decide a disposition (AUD:244).
4. **Realize** (AUD:205-207). For each `FINDING` that an executable check can show, the auditor
   writes a correctness criterion as its own commit on the audited head, in its own clone. The criterion fails on the
   defective head; that failure is the negative witness (AUD:364). No skip, `xfail` or disabled
   check is allowed (AUD:314).
5. **Publish** (AUD:211-213, AUD:254-314). The criterion reaches the lane through a route the
   existing role, commission and publication machinery admits, and through no other.
   *Reconciled 2026-12-26, L9-AUDITOR-SUCCESSOR-CONVERGENCE-01, with the recorded route
   conflict (`docs/campaigns/cg-drain-12-16/AUDITOR_PATCH_TRANSFER.md`, "Law conflict"); no
   route is retired here and none is declared canonical.*
   - **Builder-applied transfer (operative).** The auditor commits the criterion on the audited
     head in its own clone, with the trailer from `session_role.py trailer`, and exports it with
     `ops/autonomy/audit_patch.py export`. The lane's builder reads that tool result, runs
     `audit_patch.py receive` and applies the original bytes with `git am`, which
     `coding_agent_binding_gate.auditor_patch_route_decision` judges. The auditor's commit lands
     on the lane's one pull request without the auditor pushing anything.
   - **Own stacked verification PR (not admitted today).** `PR_REMEDIATE=0 make pr` from the
     auditor's own branch against the producer branch. `first_publication_gate`
     `contribution_admission` admits it only with host attestation, and
     `session_role.host_attestation` returns `HOST_ATTESTATION_UNAVAILABLE` (CA-Q7, #1623).
     Until that capability exists every such publication is refused. When admitted, the PR may
     be published while red and is never merge-ready.
   - The auditor never pushes to the producer branch: the gate refuses it whatever the change.
     It never changes product code or verification enforcement, and never approves or merges.
   - Publication authority belongs to the existing role, commission and publication machinery
     (`ops/autonomy/session_role.py`, `ops/autonomy/first_publication_gate.py`,
     `ops/autonomy/coding_agent_binding_gate.py`), not to this skill. A refusal is a
     CTO-BLOCKER, never a bypass. With no admitted route the audit stays read-only: the
     finding, its criterion's location and the refusal travel in the verdict.
   - An audit with no confirmed finding publishes nothing (AUD:260).
6. **Verify** (AUD:217-219). On each new producer head, return to Discover; a bundle for an
   older head is stale. Then check three things:
   - the unchanged criteria pass on the corrected candidate (the positive witness, AUD:365);
   - the criteria are present, active and not weakened (AUD:366);
   - combined behavior holds, read from the CTO combined proof (Conflict C).
7. **Conclude** (AUD:223-225). The bundle's `conclusion` holds the audit's own outcome:
   `FINDINGS`, `UNRESOLVED` or `NO_FINDINGS`. `evidence_binding.digest` binds the subject and
   every bundle file into one evidence reference.
   - The verdict travels to the CTO through the existing `AUDIT PASS|FAIL` transport, whose
     grammar `ops/autonomy/audit_verdict.py` owns (AUD:372-386). A verdict that rests on a
     bundle **must** cite it on its `Audit evidence:` line, with that digest, and
     `audit_verdict.verify` re-verifies any bundle it cites.
   - *Amended 2026-12-12, lane CIR-L10 (operator CIR-D1 A; supersedes the CTO REMEDIATE 1920
     requirement that every PASS cite a bundle):* the bundle is evidence when provided, never a
     universal hard dependency. An independent auditor's PASS at the live head, with green CI,
     is eligible without a bundle. The ready line records it as `audit_evidence: auditor-judgment
     (bundle not provided)` and never as verified. A cited bundle that does not verify, or
     concludes `FINDINGS`, still refuses the PASS. A provided bad bundle is evidence against the
     PASS, not absent evidence. Where a separately governing contract explicitly mandates a
     bundle, that stricter requirement applies. None is declared today.
   - The skill never reports a clean outcome while a blocker remains.
   - A self-report that the skill ran is not proof that it ran (AUD:370). `swarm_audit.py
     verify` re-derives the bundle.

### Swarm-auditor conflicts with the deep workflow

- **A, delegation.** The swarm profile never spawns semantic lanes or an independent verifier.
  - Its output is labelled `topology: single-auditor` and never claims independent-verifier
    evidence.
  - `swarm_audit.py verify` rejects a bundle that does.
  - `assemble_audit.py` refuses to assemble a swarm bundle into `audit.json`.
- **B, mutation.** Discover and Falsify stay read-only: no git or GitHub command, and no write
  outside the output directory. Realize and Publish are separate lifecycle stages on the
  auditor's own branch. They are never steps inside the census engine (AUD:229).
- **C, integration.** Merged-tree claims consume the CTO combined proof (`cto_integrate.py`
  receipt) instead of rebuilding it. Such a claim is `UNKNOWN` when that evidence is absent or
  does not bind the frozen heads.
- **D, activation.** The profile runs in an auditor session started by the `/auditor` launch
  (campaign lane A1), never ad hoc.

Where the repository has admitted subjects, the profile also emits composition obligations
(a)–(f): admitted subjects still verify, owner authority, predecessor identity, candidate versus
admitted classification, native compiler/consumer resolution, and integrated-subject review from
the CTO combined proof. Each closes only on the output of an existing verifier mechanism, and is
`UNKNOWN` without it, never PASS.

## Mutation eligibility for Fable

A work unit receives `mutation_eligible: true` only when all are true:

- owner class is `CODEBASE`;
- finding confidence is `Confirmed`;
- root cause state is `CONFIRMED`;
- mutation guard is `NOT_APPLICABLE` or resolves to an admitted `MUTATION_GUARD` authority;
- dependency order is resolvable and not `UNKNOWN`;
- finding origin is neither `PRE_EXISTING` nor `UNKNOWN`;
- at least one exact implementation path has confirmed evidence that specifically discriminates `implementation_surface`.

`write_surfaces` is a strict allowlist. If Fable proves that an unlisted path is required, it must stop that unit as `SCOPE_EXTENSION_REQUIRED` and request a refreshed handoff or separate authority. It may not self-authorize scope expansion.

## Progressive load map

Load only what the current stage needs:

- Audit method: [references/audit-protocol.md](references/audit-protocol.md)
- Change discipline, proportionality, scope, failure/test obligations: [references/change-discipline.md](references/change-discipline.md)
- Evidence and finding contract: [references/evidence-contract.md](references/evidence-contract.md)
- Output ZIP contract: [references/output-bundle.md](references/output-bundle.md)
- Deterministic gates: [references/enforcement-gates.md](references/enforcement-gates.md)
- ChatGPT execution binding: [adapters/chatgpt.md](adapters/chatgpt.md)
- Fable downstream binding: [adapters/claude-code-fable.md](adapters/claude-code-fable.md)
- Canonical audit schema: [schemas/audit-output.schema.json](schemas/audit-output.schema.json)
- Derived handoff schema: [schemas/remediation-handoff.schema.json](schemas/remediation-handoff.schema.json)
- Bundle manifest schema: [schemas/bundle-manifest.schema.json](schemas/bundle-manifest.schema.json)
- Pipeline entry point: [scripts/run_audit.py](scripts/run_audit.py) (`prepare` / `verify` / `finalize`)
- Swarm-auditor profile, the canonical CTO Auditor execution profile (single auditor, one process): [references/swarm-auditor-profile.md](references/swarm-auditor-profile.md) + [scripts/swarm_audit.py](scripts/swarm_audit.py) (`run` / `conclude` / `verify`) + [schemas/swarm-audit.schema.json](schemas/swarm-audit.schema.json) (`l9.pr-audit.swarm-audit/v4`, judgment input `$defs/judgment_input`)
- Read-only PR collector: [scripts/collect_snapshot.py](scripts/collect_snapshot.py)
- Semantic lane contract: [references/semantic-lane.md](references/semantic-lane.md) + [schemas/lane-findings.schema.json](schemas/lane-findings.schema.json)
- Independent verification of merge-blocking findings: [schemas/finding-verification.schema.json](schemas/finding-verification.schema.json)
- Run judgment (repository-specific law, boundaries, reconciliation): [schemas/judgment.schema.json](schemas/judgment.schema.json)
- Projection into `audit.json`: [scripts/assemble_audit.py](scripts/assemble_audit.py)
- Deterministic change census: [scripts/build_change_ledger.py](scripts/build_change_ledger.py)
- Deterministic adversarial red-team contract: [references/adversarial-red-team.md](references/adversarial-red-team.md)
- Deterministic closure contract: [references/deterministic-closure.md](references/deterministic-closure.md)
- Canonical authority binding: [integrations/CANONICAL_AUTHORITY_BINDING.yaml](integrations/CANONICAL_AUTHORITY_BINDING.yaml) + [scripts/verify_canonical_authority.py](scripts/verify_canonical_authority.py) (shared core: `skills/l9-coding-agent/scripts/verify_canonical_binding.py`; bundles: the six domains' directories the binding names under `generated/governance/`)
- Harvest provenance: [references/harvested-invariants.md](references/harvested-invariants.md), maintenance only

`jsonschema>=4` is required by the deterministic builder and `pyyaml>=6` by the canonical-authority verifier. Missing schema validation is a blocker, never a reason to fall back to prose-only validation.

## Audit workflow

1. **Bind target and audit coverage.** `run_audit.py prepare` freezes the PR set with `collect_snapshot.py` (heads, files, checks, threads, approvals, ruleset merge gates, stack edges). Resolve exact repository/default branch/default-branch SHA, frozen PR set, inspection scope, excluded/inaccessible surfaces, applicable audit domains, and exact changed-file inventory per PR. `CHANGE_DISCIPLINE` is always applicable.
2. **Resolve authority and intent provenance.** First bind canonical global law: run `scripts/verify_canonical_authority.py --authority-root <Quantum-L9/.github checkout>` and record `canonical_authority_binding` in `audit.json` (law 28). Then discover repository-local law, semantic owners, invariants, contracts, schemas, ADRs, generators, mutation guards, and merge/validation enforcement. Recover the original PR-generation prompt/task contract when available and record its provenance; do not block solely because it is unavailable.
3. **Bind PRs.** For each PR bind exact base SHA, source head SHA, branches, commits, changed files, draft/state, mergeability, required-check resolution, review-thread discovered/classified/remaining counts, and canonical evidence IDs supporting mandatory validation.
4. **Run and bind the deterministic census.** For every audited PR, run `scripts/build_change_ledger.py` against normalized exact-head evidence. Preserve the canonical ledger hash in `deterministic_census_binding`; bundle construction requires the ledger bytes. Enumerate every changed surface, changed symbol, current CI failure, unresolved review thread, patch-detectable architecture-growth candidate, material failure-path candidate, test-discrimination obligation, machine claim seed, and machine falsification seed before semantic grading.
5. **Materialize the deterministic red team.** Run `python scripts/build_audit_bundle.py --materialize-machine-rows <machine-rows.json> --authority-id <authority_id> --change-ledger <pr-ledger.json> [...]` and merge its output into `audit.json`: `deterministic_census_binding`, the machine rows of `changed_symbol_ledger`, `claim_validation_matrix`, `falsification_ledger`, `audit_obligation_ledger` and `deterministic_closure_ledger`, and one `E-CENSUS-<pr>` evidence record per PR that grounds (never validates) its machine claims. Pass `--canonical-binding <verifier report>` so that, under an `ADMITTED_AND_CURRENT` binding, one `CANONICAL_INVARIANT` obligation per bound global invariant per PR is seeded from the bound domain views (each invariant once, whichever domains carry it) with the `E-CANON` evidence record (it attests the bound set, never compliance); under any other status nothing is seeded and no such row may exist. Every row starts unadjudicated; adjudicate rows in place, then add only evidence-backed auditor-discovered rows. Every material positive claim must be paired with explicit counterexample/falsification work before it can close as supported. Load [references/adversarial-red-team.md](references/adversarial-red-team.md).
   Materialize `deterministic_closure_ledger` from the same bound census and close every applicable row under [references/deterministic-closure.md](references/deterministic-closure.md). Treat `repository_files_complete: true` as the only machine signal that a supplied repository corpus is complete; file presence alone never upgrades a partial corpus.
6. **Materialize the inspection inventory.** Record every changed file plus each authoritative, validation, implementation, and directly coupled artifact actually inspected, with its exact revision, responsibility, classification, roles, and evidence. Do not let an unrecorded browsing path support a whole-audit conclusion.
7. **Reconstruct the objective contract.** Resolve active objectives, explicit scope, non-goals, acceptance criteria, and intended post-PR behavior from current user authority + repository law + original PR prompt when available. Keep superseded/conflicted objectives explicit.
8. **Build the audit obligation ledger.** Seed it with the deterministic census and the bound canonical invariants (one `CANONICAL_INVARIANT` row per invariant per PR; a `FINDING` on one must be governed by that invariant as a `CANONICAL_LAW` authority source), then add semantic obligations discovered from architecture, coupling, contracts, supersession, or cross-PR analysis. Every obligation must end `PASS`, `FINDING`, `NOT_APPLICABLE`, or `UNKNOWN` with evidence.
9. **Collect complete in-scope evidence.** Inspect the full diff, every changed file, every unresolved review thread, material check results, and directly coupled surfaces needed to falsify a material conclusion. The diff boundary is not automatically the audit boundary.
10. **Build the boundary/surface model.** Map calls, imports, reads, writes, produces, consumes, transforms, generates, validates, routes, authorizes, persists, publishes, registers, discovers, and enforces where material.
11. **Audit each PR.** Evaluate completeness, correctness, architecture alignment, invariant preservation, contracts/schemas, source-of-truth relationships, security/authority, reliability/observability, measured performance when material, test quality, CI, review status, preservation, anti-bypass checks, and the full change-discipline contract from [references/change-discipline.md](references/change-discipline.md).
12. **Audit proportionality and economy.** Record the structural complexity delta. For every new architecture candidate, decide whether existing ownership/capability can absorb the requirement before accepting new machinery. Never fail solely because a PR is large or adds an abstraction.
13. **Audit scope fidelity.** Every changed file must map to `REQUIRED`, `DIRECTLY_COUPLED`, `VALIDATION_REQUIRED`, `GENERATED_CONSEQUENCE`, `SCOPE_EXTENSION`, or `UNKNOWN`. `SCOPE_EXTENSION` is a finding; `UNKNOWN` blocks affected convergence/readiness until represented and resolved.
14. **Audit supersession, failure paths, and test discrimination.** When behavior/path/owner is replaced, inspect residual live references. For material changed failure behavior, require test or structural proof. For materially changed production behavior, determine whether the validating test/check actually discriminates the property.
15. **Audit the constellation.** With multiple PRs, analyze overlap, stacked bases, hidden dependencies, duplicate authority, generated collisions, supersession, combined behavior, and proven merge order. `cross_pr_evidence_pack` is `NOT_APPLICABLE` only for a single-PR audit, whose judgment `merge_order` is empty. Lanes adjudicate the domains no finding touches through `domain_dispositions` (references/semantic-lane.md); a domain a lane found nothing in and did not disposition defaults to an evidenced `PASS` (`E-DOMDEFAULT-<domain>-<pr>`), and an explicit `UNKNOWN` stays `UNKNOWN` and raises `U-DOMAIN-<domain>`.
16. **Run available read-only validation.** Prefer repository-native checks that discriminate the property under review. Record source head, exact tested revision, command/check, result, and properties discriminated. `NOT_EXECUTED` is never `PASS`.
17. **Reconcile and consolidate.** Reconfirm prior findings against current heads, remove false positives/already-fixed signals, split mixed CI failures by owner, and consolidate symptoms under evidence-backed root causes.
18. **Gate findings and repair surfaces.** Retain no correctness/architecture/scope/proportionality finding without governing authority plus direct evidence. Bind each finding to exact heads, owner axes, root-cause state, closure condition, and evidence-backed implementation/coupled surfaces.
19. **Assess preservation and bypass.** Require explicit proof when public/data/release behavior or validation surfaces move. Every selected PR must cover every anti-bypass class exactly once.
20. **Close the obligation ledger.** The audit cannot converge while any deterministic or semantic obligation lacks a disposition. Known defects may remain as `FINDING`; uncertainty remains explicit as `UNKNOWN` and must flow to `residual_unknowns`.
21. **Assess readiness and convergence separately.** Merge readiness concerns the proposed code state. Audit convergence concerns whether the audit itself has complete scope/authority/evidence/change-discipline/obligation reconciliation. A NotReady PR may still have a Converged audit. Domain assessments are audit-wide; in a multi-PR audit a FAIL domain blocks a PR's readiness only when it is unattributed or one of its findings affects that PR.
22. **Run recursive audit verification.** Record `audit_passes`. The first pass is `DISCOVERY`; the final pass is `VERIFICATION`. Recheck every retained finding against exact current evidence: `run_audit.py verify` rebuilds each PR's census at its unmoved head and requires an independent verdict on every merge-blocking finding. If verification discovers any new material finding, obligation, contradiction, or Unknown, do not declare convergence: reconcile it and run another verification pass.
23. **Write canonical audit.** `scripts/assemble_audit.py` projects the lanes and `judgment.json` into `audit.json`; it decides nothing a lane or the judgment did not state. Create `audit.json` exactly to [schemas/audit-output.schema.json](schemas/audit-output.schema.json). Do not add ad hoc fields.
24. **Derive, validate and build.** `run_audit.py finalize` runs all of the following. Run `python scripts/build_audit_bundle.py --audit <audit.json> --derive <audit.json>` to fill the fields that are pure functions of the judged audit (mirrored claim statuses, per-PR blocking IDs, complexity file counts, evidence/finding reciprocity, severity bounds, root-cause candidate pairs, validation-run coverage rows); it also records, on one probe, the refutation every mirrored REFUTED domain/readiness/convergence claim already carries; it prints each field it changed and decides nothing — new rows start `UNKNOWN`, and an out-of-bounds severity becomes `UNKNOWN`, never `CONSISTENT`. Then run `python scripts/build_audit_bundle.py --audit <audit.json> --change-ledger <pr-ledger.json> [--change-ledger <next-pr-ledger.json> ...] --validate-only`, then build the ZIP with the same bound ledgers. Derived handoff and manifest must pass their own schemas.

25. **Post the findings.** After a lane's file passes `finalize --check --lane`, `post-lane`
    plans one review thread per finding in that lane (`runs/threads/<lane>.plan.json`) and
    posts it through REST (`runs/threads/<lane>.posted.json`): the P rating first (`P0`
    merge-blocking after script reproduction, `P1` other Critical/High, `P2` Medium/Low),
    anchored at the failing line in the PR's diff, else at the file. `finalize` / `close` then
    plan the assembled audit (`runs/threads/plan.json`) and post any finding that still lacks
    an open thread, including parent findings from `judgment.json`. A finding with an open
    thread is not posted again; one whose thread was resolved but which reproduces gets a
    recurrence thread. Nothing is posted on a PR whose head moved. A finding left unposted
    exits 3. The ZIP is delivered only with `--deliver`, which an operator invocation passes
    and an automatic run does not.

## Finding doctrine

Every retained finding must answer with evidence:

- What governing rule/expected behavior applies, which `authority_id` owns it, and what enforces it?
- What does the exact audited source head do and what should it do?
- Which evidence IDs prove the mismatch, and what properties do those records discriminate?
- Is the root cause `CONFIRMED`, `INFERENCE`, or `UNKNOWN`?
- Who owns semantics, execution, mutation admissibility, and remediation class, and which admitted authority resolves the mutation guard?
- Which exact surfaces are authoritative, implementation candidates, coupled reads, or false leads?
- What behavior closes the finding, which validation discriminates closure, whether it is `COMMAND`/`CHECK`/`MANUAL`, and what authority/evidence proves that validation procedure is legitimate?

Severity is consequence-based: `Critical`, `High`, `Medium`, `Low`. Confidence is evidence-based: `Confirmed`, `Probable`, `Possible`, `Unknown`. Merge-blocking is independent from rhetorical severity.

A performance finding is not `Confirmed` or `Probable` without measurement evidence when executable measurement exists. A generated/registered surface is not proven active from file existence alone. A touched file is not proof of improvement.

## Evidence economy

Prefer exact locators over source dumps. Preserve repository, source head, tested revision, path, line range, symbol, check, command, result, properties discriminated, and concise fact proven when available. Store shared evidence once and reference it by ID.

The builder enforces bidirectional finding/evidence references for evidence used by findings. Required-check/review claims, authority records, anti-bypass checks, surface evidence, regression proof, and cross-PR relationships must reference the canonical evidence index rather than become parallel evidence stores.

Do not make remediation reopen whole CI logs, rediscover governing invariants, remap basic coupled surfaces, or rediscover whether a finding is editable.

## PR remediation handoff

When Claude Code Fable or another authorized remediation executor will remediate, load [adapters/claude-code-fable.md](adapters/claude-code-fable.md). The deterministic builder derives `remediation-handoff.json` and `PR_REMEDIATION_CONTRACT.md` from the validated canonical audit.

The remediation contract has one primary mission and two mandatory convergence addenda. **Primary:** resolve every freshness-valid mutation-eligible audit finding at its root cause. **Additionally:** resolve current codebase-owned CI failures on the affected PRs and disposition/resolve every current unresolved code-review thread regardless of author. Re-query both after publication because new CI failures or review threads may appear on the repaired head. The contract sets `MERGE=False`: converge the PRs to audit-closed, CI-resolved, review-resolved, merge-ready state and stop before merge.

The handoff must also require exact-head freshness, dependency order, strict write allowlists, preservation obligations, provenance-bound validation, and SSOT publication. After required validation passes, publication to the existing affected PR branch must use the canonical SSOT Makefile `make pr` path; if that SSOT path cannot be proven, publication is blocked. Never substitute target-repository Makefiles, raw `gh pr`, replacement PRs, merge, deployment, or scope expansion.

## Run to completion

Posting the findings on the audited PRs is this skill's deliverable. An audit whose lanes
finished but whose threads were never posted delivered nothing.

1. **The parent posts per lane, as each lane returns.** When a lane's notification arrives,
   run `run_audit.py post-lane --run-dir RUN --lane <lane>` at once, unless
   `runs/threads/<lane>.posted.json` already holds a complete receipt. Do not wait for the
   other lanes, and do not rely on the lane having posted itself: a second post is
   `ALREADY_OPEN`, a no-op.
2. **Then judgment, then close.** Once every lane has returned and posted, write
   `judgment.json` and run `run_audit.py close`. Close posts the parent findings and any
   finding still without an open thread.
3. **`status` decides the end, not the agent.** Before replying, run
   `run_audit.py status --run-dir RUN`. The invocation is finished only when it prints
   `DONE`, or when `close` exits 3 and the reply names every finding left unposted and why
   (head moved, REST error). A held duplicate is not such an end: drop it or mark it distinct,
   then close again. Context pressure, a slow lane or a long run is not a stopping
   point. If the turn must end anyway, the reply is the `status` output and the command
   that resumes the run; it never reports the audit as finished.
4. **One request, one freeze.** Never run `prepare` again to get around a close that reports a
   gap: finish the run and report the gap. A PR that merged at the audited head while the audit
   ran keeps its verdict; one that closed without merging, or merged at another head, is named in
   `U-SETTLED-<n>` and is not READY. The next action never merges a PR that has already merged or
   closed: one written in `judgment.json` that names such a PR is replaced. A PR opened after the freeze is outside this audit: name it in the
   reply. Audit either again only when the operator asks.
5. **"What is ready?" asked mid-run** is answered from the lanes that have returned, with their
   findings and open threads, and says that the close has not run yet.

## Completion

The audit is handoff-complete only when:

- target/inspection coverage and excluded surfaces are explicit;
- material authority sources and conflicts are resolved or explicitly Unknown;
- every selected PR is bound to its exact audited source head and exact changed-file inventory;
- every changed artifact plus every authoritative/implementation/coupled surface supporting a material conclusion is recorded in the exact-revision inspection inventory;
- `canonical_authority_binding` is recorded from the verifier and every `CANONICAL_LAW` authority source resolves to one bound domain bundle through `canonical_ref`;
- intent provenance is explicit, including original PR prompt availability and use when available;
- every active objective has objective-closure disposition;
- every changed surface has scope-fidelity disposition;
- every machine changed symbol is preserved from the bound deterministic ledger as an index row with its `materiality`; no claim or obligation is seeded per symbol;
- every machine-seeded material claim and falsification probe is present unchanged, and every material `SUPPORTED` claim survives all applicable attacks;
- complexity delta, architectural economy, supersession closure, failure-path coverage, and test discrimination are explicitly disposed;
- every deterministic-closure seed is preserved from the bound ledger and semantically closed: public-contract preservation, per-candidate SSOT uniqueness, graph-backed bypass paths, per-reference supersession liveness, changed failure edges, config precedence, dependency causal/pair closure, every material diff hunk, generated provenance, CI causality, root-cause dominance, severity consistency, reverse validation-to-claim coverage, and architecture-economy proof;
- the audit obligation ledger covers every bound canonical invariant per PR (exactly the invariants of the bound domain views, each once, only under `ADMITTED_AND_CURRENT`), every changed surface, active objective, detected architecture-growth candidate, material supersession/failure/test obligation, producer/consumer candidate, executable mutation candidate, every current review thread, orphan-artifact reachability candidate, in-scope CI failure, and unresolved review thread;
- the recursive pass ledger contains a discovery pass and final verification pass; final verification re-observes every retained finding, rebuilds every census identically and holds an independent verdict for every merge-blocking finding, discovering zero new material information before `CONVERGED`;
- required-check identity, mandatory validation, review-thread coverage, and unresolved-thread count carry claim-specific evidence and fail readiness closed when unresolved;
- every remediation-relevant finding has authority, evidence, owner axes, a resolved mutation guard, root-cause state, exact closure target, provenance-bound validation, and evidence-backed surfaces;
- executed validation identifies the revision actually tested and the property discriminated;
- preservation and anti-bypass obligations are explicit;
- cross-PR relationships and merge order are complete when multiple PRs are selected;
- residual Unknowns identify what they block and the evidence needed to resolve them;
- dependency ordering is acyclic/resolvable for mutation-enabled work;
- `executive_verdict` distinguishes audit status, readiness, convergence, and exactly one minimum safe next action;
- canonical `audit.json` passes schema plus semantic validation;
- derived handoff and manifest pass their schemas;
- ZIP manifest hashes bind the canonical audit, bound change-ledger set, schemas, builder bytes, and packaged bytes; deterministic projections and machine census bindings are re-derived/rechecked during verification.

If a PR head moves before completion, that PR audit is stale. Rebind and re-audit it rather than quietly carrying findings forward.

## Hard prohibitions

- Never write to an audited PR except the finding threads of `scripts/finding_threads.py` (REST review comments with the audit marker), posted by `run_audit.py post-lane` after that lane passes `--check --lane` and by `finalize` / `close` for any finding still without an open thread; never its body, labels, reviews or state.
- Never modify the audited repository or PRs during the audit phase. `autoremediate=0` is the default and stops after bundle generation.
- Never fabricate repository, CI, test, measurement, review, runtime, or mergeability evidence.
- Never claim whole-target coverage without explicit `audit_coverage` proof.
- Never treat a pointer/index as semantic authority when it names a stronger resolvable owner.
- Never collapse source head and tested revision unless evidence proves identity.
- Never retain a conclusion-only finding.
- Never mark required checks/review coverage complete without evidence.
- Never use a green check as proof for properties it did not discriminate.
- Never treat file existence as proof of discovery, registration, enforcement, or runtime reachability.
- Never hide gate weakening, skipped tests, exclusions, suppressions, or dependency drift behind a green verdict.
- Never copy secret values into audit evidence or downstream prompts.
- Never expose a Fable write path without confirmed evidence that discriminates `implementation_surface` and a resolved mutation guard.
- Never expose mutation authority for Probable/Possible/Unknown findings, inferred/unknown root causes, dependency-order blockers, or non-CODEBASE owner classes.
- Never let Fable self-expand `write_surfaces`.
- Never execute or instruct Fable to execute a closing validation command without its declared execution kind, authority ID, and confirmed `validation_procedure` evidence.
- Never omit or rewrite a machine-seeded changed symbol, claim, or falsification probe.
- Never mark a material claim `SUPPORTED` when any applicable falsification probe is `FALSIFIED` or `INCONCLUSIVE`.
- Never use LLM judgment as a substitute for available deterministic/static/executable proof; judgment-required probes must explain why semantic interpretation is necessary.
- Never prescribe one implementation when multiple valid implementations satisfy the same closure condition.
- Never depend on `l9-pr-digest` at runtime. The one admitted `l9-pr-remediation` runtime coupling is `scripts/collect_snapshot.py` importing `protocol.rest_only` (see `references/semantic-lane.md`); do not copy that selector, and do not take any other remediation behavior. Donor intelligence must otherwise be compiled into this pack.
- Never cite a canonical global invariant or contract from memory, from repository file reads, or from `references/harvested-invariants.md` when `canonical_authority_binding` is not `ADMITTED_AND_CURRENT`; the global layer is then a typed Unknown.
- Never declare audit convergence while the obligation ledger contains undisposed or unrepresented `UNKNOWN` work.
- Never use diff size, file count, or the mere presence of a new abstraction as proof of overengineering; require objective/owner evidence.
- Never claim a repository-wide uniqueness/bypass/supersession/config result from `repository_files` unless `repository_files_complete: true` is bound in the normalized census input.
- Never mark generated output `PROVEN` without generator/source/command/owner provenance plus byte-identical regeneration against the audited generated bytes.
- Never mark unpaired manifest/lock movement aligned without explicit pair disposition; intentional unpaired movement requires discriminating evidence.

## Exemplary validation

The exemplary intelligence pipeline is `parse_source -> extract_expertise -> compress_expertise -> design_skill -> run_exemplary_gate -> package`. Its artifacts are `expertise_model.yaml` and `skill_intelligence_report.yaml`.

Before packaging this skill, run:

```bash
find <skill-root> -type d -name __pycache__ -prune -exec rm -rf {} +
find <skill-root> -type f -name '*.pyc' -delete
PYTHONDONTWRITEBYTECODE=1 python scripts/self_test.py
PYTHONDONTWRITEBYTECODE=1 python <l9-skill-compiler>/scripts/validate_exemplary_skill.py <skill-root>
test -z "$(find <skill-root> \( -type d -name __pycache__ -o -type f -name '*.pyc' \) -print -quit)"
```

The pack is subject to [references/enforcement-gates.md](references/enforcement-gates.md). Do not claim exemplary when deterministic validation is unavailable or failing.

## After-use improvement

Only when the user reports a bad run or requests iteration, capture: missed trigger, false trigger, stale evidence escape, ownership misclassification, unresolved review signal, unproven readiness input, scope-expansion attempt, closure validation that failed to discriminate, or manual bundle repair. Update the smallest rule, schema, adapter, or deterministic validator that would prevent recurrence. Do not invent telemetry or grow the skill from hypothetical edge cases.

### v2.0 deterministic closures

- For every changed public contract, require complete producer/consumer census when repository coverage is complete; every discovered consumer receives an explicit compatibility/migration disposition.
- For exact Python mutation candidates, run `scripts/execute_mutation_probe.py` only against its disposable temporary copy using an authorized project test command. Default execution is argv-based with no shell; shell operators require explicit `--allow-shell` authorization. The runner is filesystem isolation, not a process sandbox. Its output must validate against `schemas/mutation-probe-result.schema.json`; exit `0` means `KILLED`, `1` means `SURVIVED`, `2` means baseline/execution failure, and `3` means audited-source integrity failure. Never edit the audited repository in place. A strong `DISCRIMINATING` test claim cannot survive an applicable surviving/unexecuted mutation.
- Enumerate every current code-review thread and require semantic closure; UI resolved state is evidence, not semantic disposition.
- Enumerate every newly added non-test executable/config/schema/workflow artifact and prove reachability, registration, or explicitly authorized future contract; otherwise emit an orphan finding.
- Treat incomplete repository corpus, failed mutation baseline, mutation execution error, unresolved semantic review disposition, or unproven artifact reachability as `UNKNOWN`; do not convert absence of evidence into closure.
