<!-- L9_META
schema: 1
parent: l9-pr-audit
layer: reference
role: semantic-lane
version: 1.2.0
status: active
-->

# Semantic lane contract

A lane is one subagent that judges one PR from `lanes.plan.json` (or the pooled
stand-alone dependency-bot PRs). It stays read-only until its file passes
`finalize --check --lane`; then `run_audit.py post-lane` posts that lane's P-rated finding
threads through `scripts/finding_threads.py`. The lane never comments by hand. A stacked or overlapping PR's lane names its partners in
`merged_with` and owes the merged tree of its `stack_group` (every PR connected to it); the
group's lanes run in parallel and test that one tree once between them (see "Running tests"
below). The parent agent launches every planned lane in one batch, with no lane batching
(`run_tests.py` caps how many test commands execute at once), has each blocking finding reproduced by script (Cross-verification), and reconciles
them in `judgment.json`. Lanes never write `audit.json`.

The audit exists to catch what CI and bot review miss. CI proves the tests that exist pass; bot
review reads the diff. Neither feeds hostile input, tests the PR against its base, tests related
PRs merged together, reads why a check failed, or traces the real request path. Those five
probes, and judging the PR against what the requester asked for, are the lane's job.

## Brief to hand each lane (fill the brackets)

> You are the `[lane]` semantic lane of an `l9-pr-audit` run over `[owner/repo]`, PRs `[N, ...]`.
> Run directory: `[RUN]`. Read `references/semantic-lane.md` and `schemas/lane-findings.schema.json`
> in the skill, then write exactly one file, `[RUN]/lanes/[lane].json`, valid against that schema.
>
> Inputs: `[RUN]/snapshots/pr-<n>.json` (diff, base/head content, checks, threads, approvals, body),
> `[RUN]/ledgers/pr-<n>-ledger.json` (machine obligations and falsification seeds: your checklist),
> `[RUN]/frozen-pr-set.json` (heads, stacks, overlaps, linked issues). PR heads are fetched at
> `refs/remotes/origin/pr/<n>` in `[CLONE]`.
>
> Repository law: discover it (AGENTS.md, CLAUDE.md, ARCHITECTURE/INVARIANTS docs, ADRs, CODEOWNERS,
> contracts, enforcing tests) and cite the file. Use the authority ids `[ids from judgment draft]`.
>
> Merge gates: the snapshot's `merge_rules.required_workflows` gate readiness exactly like
> `merge_rules.required_status_checks`. Every required workflow needs a `success` conclusion on the
> head, and every required check a passing run, or the PR is not READY.

## Hard rules

- **Read-only until CHECK PASS.** Never edit, commit, push, comment, review, label, close or
  merge by hand. Never write in the audited clone. To execute, copy the head:
  `git -C CLONE archive origin/pr/N | tar -x -C SCRATCH/pr-N`.
  That includes its object store: run any git command that writes objects (`merge-tree --write-tree`,
  `hash-object -w`, `commit-tree`) in a `--shared --no-checkout` scratch clone, never in `CLONE`.
  After `finalize --check --lane` PASS, run `run_audit.py post-lane --run-dir RUN --lane <lane>`
  before handing back. That command is the only GitHub write.
- **Transport follows `protocol.rest_only`.** Review threads come from the GraphQL `reviewThreads`
  query unless `rest_only` is true, then `pulls/N/ccr/review_threads`; if the selected transport
  fails, the collector tries the other once and exits non-zero when both fail. A GraphQL HTTP 200
  whose envelope has `errors`, a null `repository` / `pullRequest` / `reviewThreads`, or a
  malformed `nodes` / `pageInfo` is a failure, not an empty thread list. Comment ids stored from
  GraphQL are `databaseId` (the numeric REST id). Bodies travel with that node and are fetched
  again via `pulls/comments/ID` using that id, never the GraphQL node id. Job logs via
  `actions/jobs/ID/logs`. Classic branch protection is recorded only on evidence: `ABSENT`
  requires the exact 404 body `Branch not protected`; a 200 merges its required checks; every
  other result is `UNKNOWN` and withholds complete READY.
- **Admitted remediation coupling.** `scripts/collect_snapshot.py` imports `rest_only` from
  `skills/l9-pr-remediation/scripts/protocol.py`. The selector is not copied into this pack.
  That import is the one runtime dependency on `l9-pr-remediation`: transport selection only.
  It does not grant remediation, mutation, convergence, or merge. A standalone audit pack that
  is not shipped beside `l9-pr-remediation` cannot select the review-thread transport.
- **No secret values** in any field; give the locator only.
- **Nothing of this machine in public text.** A finding's title, `expected`, `observed`,
  `closure_condition`, closing procedure and evidence become a PR comment. Name repository files,
  commands and test records there, never a scratch script, the run directory or a sibling
  checkout; `finalize --check --lane` refuses a path that exists only here, and the assembler
  refuses one in a parent finding. Describe what a
  scratch harness did instead of where it is, and name another repository as `owner/repo@sha path`.
- **Shell forms the safety hooks refuse.** They read a command before it runs and refuse one they
  cannot read, so a refused probe costs a retry. Write commands and paths out: no command, flag or
  argument list held in a variable or array, no `$(cat file)` or `$(echo ...)` in a command, no
  `rm` of a variable or wildcard path. Put a long probe in a script file under your scratch folder
  and run the file.
- **Exact heads.** Judge the `head_sha` in the snapshot. If the head moved, stop: the parent re-collects.

## What every PR record must contain

| Field | Rule |
|---|---|
| `scope_fidelity` | **Every** changed file, one disposition each. `SCOPE_EXTENSION` must be named by a finding's `implementation_surfaces`. The assembler refuses a missing file. |
| `ci` | Every failing check with causality from its job log. Set `finding_id` when a finding explains it; only linked failures enter `failed_check_evidence`. |
| `review_threads` | Every thread, resolved or not, with a semantic disposition proven on the head. UI state is evidence, not closure. |
| `validation_runs` | Exact `tested_revision` (40-hex) or `UPSTREAM` for out-of-repo checks. A merged tree has no commit: cite its record's `tree_sha`. `UPSTREAM` is valid here only; an evidence record about something outside the repository has `revision: null`. Run the command with `scripts/run_tests.py` and cite the record it prints in `test_run`, with `command` equal to the record's `command` and `result` its `result`; the assembler refuses a mismatch and, once the receipt pins the record, projects it as executed evidence. An entry without `test_run` is lane-reported: a claimed `PASS` stays prose until the complete verification-run receipt binds the head, and is recorded `NOT_EXECUTED` without it. |
| `objective_source` | Where the requester's ask came from: `ISSUE` (linked by "Closes #N"; required when the snapshot lists linked issues, unless an `ORIGINAL_PROMPT` or `USER` ask outranks it), `ORIGINAL_PROMPT`, `USER`, or `PR_BODY` when only the author's own description exists (recorded as a gap). |
| `requirements` | The requester's ask broken into checkable requirements, each `MET`, `PARTIAL`, `NOT_MET` or `UNKNOWN` with evidence on the head. `PARTIAL`/`NOT_MET` must name a `COMPLETENESS` or `SCOPE` finding. This is the completeness verdict; there is no separate one. See "Linking a requirement gap to its root cause" below. |
| `probes` | The six probes below, each `DONE` (with the command, input or locator and what it showed), `NOT_APPLICABLE` (with why), or `NOT_DONE` (with why). Omit a probe `[RUN]/derived-probes.json` lists for the PR: the census already rules it out and the assembler records it `NOT_APPLICABLE` with that fact. Any other omitted probe is recorded `NOT_DONE`. A `NOT_DONE` probe withholds READY and is recorded as a gap. A `DONE` sentence is prose: it projects PASS only once the verification-run receipt is complete, and then as `lane-reported` — the receipt does not re-run it. |
| `readiness` | `READY` only when you found nothing blocking and judged the head mergeable. The assembler still checks the ruleset gates, classic branch protection resolution and the verification-run receipt on the head before projecting READY. The ruleset gates are `merge_rules.required_status_checks` and `merge_rules.required_workflows`. A required workflow whose conclusion on the head is not `success` withholds READY exactly as a failing required status check does. |

## Linking a requirement gap to its root cause

Every `PARTIAL` or `NOT_MET` requirement must name a `COMPLETENESS` or `SCOPE` finding in its
`finding_ids`. That holds even when the root cause is a `CORRECTNESS`, `CONTRACT` or `CROSS_PR`
finding. The assembler counts only `COMPLETENESS` and `SCOPE` findings toward this rule, and
refuses a gap that names none (`requirement ... names no COMPLETENESS/SCOPE finding`). This rule is
deliberate. Record both findings:

1. The root-cause finding, in its own class (for example `CORRECTNESS`), with its evidence.
2. A `COMPLETENESS` (the ask is not delivered) or `SCOPE` (the ask is exceeded or misplaced)
   finding for the requirement. Its `observed` names the root-cause finding's id, and its
   `evidence` cites the same locator. Its `implementation_surfaces` are the same paths.
3. In the requirement, list both ids in `finding_ids`: the gap finding satisfies the
   completeness rule, and the root-cause finding stays the one that explains the defect.

A finding has no separate "caused by" field; the id in `observed` and the shared evidence are the
link.

## Running tests

Every test command a probe or validation run needs goes through `scripts/run_tests.py`:

```bash
python $S/run_tests.py --run-dir RUN --clone CLONE --ref <pr/N | base:N | merged:A+B[+C...]> -- <argv...>
```

It resolves the ref to a git tree, checks it out once under `RUN/work/trees/` as a git checkout
(so a test that runs `git ls-files` works as it does in CI; the record says `git_checkout: true`),
runs the command there and caches the result by (tree, command) in `RUN/runs/tests/`. A second caller of the same
pair, another lane or the reproduction script, reads the record and runs nothing. Use the `argv` that
`lanes.plan.json` `trees` lists for the ref so lanes asking for the same tree share one run;
`prepare --warm` may already have run them. Cite the printed path in `validation_runs[].test_run`.
`--fresh` re-runs a pair you suspect is flaky and keeps both records. At most
`L9_PR_AUDIT_TEST_SLOTS` commands (default: the CPU count) execute at once across every lane of
the run; a caller waits for a free slot and a cached record takes none. The slots hold only what goes
through run_tests.py, so run any script of yours that takes more than a few seconds through it
too, whatever it is. Never run the suite on a `git archive` copy of your own when run_tests.py can
run it: that is the repeated work this removes. It refuses the planned run of a tree CI already
tested (`ci_owned`) unless you pass `--fresh`.

Under the `quick` profile (`lanes.plan.json` `profile`), `test_selection.<pr>.files` is the
floor: the head's recorded runs must cover every selected path (naming it or a directory above
it), or `finalize --check --lane` refuses the lane. Widen it when the change reaches further,
and say why in `properties_discriminated`; never narrow it. `quick` is the default; the `deep` profile (`prepare --profile deep`) is
opt-in and runs the selection's directories.

## The six probes

| Probe | Do this | `NOT_APPLICABLE` only when (derived automatically when) |
|---|---|---|
| `adversarial_input` | For every value the PR newly reads from outside the process (request payload, provider/LLM output, file, env, queue message), feed wrong types, empty, oversized, traversal (`../`), and injection-shaped values through the real entry point on a disposable copy. Record inputs and outcomes. | the PR adds no new external-input path (every changed file is documentation, test or a dependency manifest) |
| `base_discrimination` | Run the PR's new or changed tests against the base revision (copy the tests onto a base checkout; the base tree itself is `run_tests.py --ref base:N`). They must fail there for the behavior they claim to cover. | the PR changes no production behavior (every changed file is documentation, test or workflow) |
| `merged_tree` | Merge the PR with every PR it stacks on, is stacked under, or overlaps (`frozen-pr-set.json`), then run the coupled tests and the probes that touch shared code. Use `git merge-tree --write-tree` for conflicts, but only in a scratch clone: it writes the merged tree into the object store of the repository it runs in. Make one with `git clone --quiet --no-checkout --shared CLONE SCRATCH/mt`, bring over the PR heads (a clone copies only branches and tags) with `git -C SCRATCH/mt fetch --quiet origin '+refs/remotes/origin/pr/*:refs/remotes/origin/pr/*'`, and run `git -C SCRATCH/mt merge-tree --write-tree origin/pr/A origin/pr/B`; then test the merged tree with `run_tests.py --ref <the merged ref lanes.plan.json trees lists>`, which builds it the same way in `RUN/work/mt` and runs it once for every lane of the stack. The stack-group tree (`merged:<every PR of stack_group>`) satisfies this probe. A pairwise `merged:A+B` is needed only when the plan records `merge_conflict` on the group tree (report the conflict as a finding; a pair that carries `merge_conflict` cannot be tested), or to establish a fact about one specific pair. | the collector records no stack or overlap edge, external ones included (derived; a NOT_APPLICABLE against an edge is refused) |
| `ci_causality` | For every failing check, read the job log and classify it `PR_INTRODUCED`, `PR_EXPOSED`, `PRE_EXISTING` (red on the base too: re-run the check's command on the base tree, do not trust an old green) or `ENVIRONMENT`. | no check is failing on the head and the census seeded no CI-causality row (derived; a NOT_APPLICABLE against either is refused) |
| `ingress_reachability` | Trace the changed behavior from the real ingress (route, SDK action, CLI, job) to the new code and back to the response or persisted state. File existence and unit tests with mocks are not reachability. | the PR changes no runtime path (every changed file is documentation, test, workflow or a dependency manifest) |
| `law_conformance` | Read every seed `[RUN]/law-seeds.json` lists for the PR: a normative line (MUST, NEVER, "No …", "is never") from a law file the parent named at `prepare --law-file`, kept because it names a changed path or quotes something a changed line contains. Rule each one in `law_rulings` (below). Then read the law files for rules the grep could not match, such as a design the diff contradicts or a generated file edited by hand, and report those as findings too. | the run has a law manifest and the census seeded nothing for the PR (derived). No file class rules it out: workflow and docs PRs change policy and need it most. With no manifest it is the lane's own probe, and an omitted one is `NOT_DONE` |

The file classes derive `adversarial_input`, `base_discrimination` and `ingress_reachability`
`NOT_APPLICABLE` for you, but they never refute yours: a source file can be dead code and a
script can read no input, so only the lane can rule such a probe out on a PR that changes
code. When you do, the evidence must name why it cannot apply (nothing imports the file, no
external value is read), not restate the file list. It is carried as your judgment.

## law_conformance rulings

Every seed in `[RUN]/law-seeds.json` for a PR gets one `law_rulings` entry on that PR's record:

| Field | Value |
|---|---|
| `seed_id` | the seed's id, exactly as the census wrote it |
| `ruling` | `HOLDS` (the diff keeps the rule) or `VIOLATED` (the diff breaks it) |
| `locator` | the diff line and rule line the ruling rests on, e.g. `.github/workflows/ci.yml:41 against AGENTS.md:2402` |
| `finding_ids` | required for `VIOLATED`: at least one finding of this PR |

`finalize --check --lane` refuses a lane that leaves a seed unruled, rules an unknown seed or a
seed twice, gives a blank locator, or rules `VIOLATED` without a finding of the PR. A seed that
does not apply to the diff (a false match) is `HOLDS`, with the locator saying why. A seed list
marked `truncated` means more lines matched than the cap: read the law for the rest. The parent's
`judgment.json` must cite every `--law-file` as an authority `source`, or the assembler refuses
the run.

## What every finding must contain

- `reproduction`, on every merge-blocking finding: the scripted check under Cross-verification.
- `authority`: a declared authority id; `merge_blocking_basis` must name the rule that gates merge.
- `evidence[]`: exact locators. `proves` lists only what that record discriminates. At least one
  CONFIRMED record proves `finding_origin`; blocking findings need `merge_blocking_basis`; a
  mutation-eligible fix needs `implementation_surface`. TEST/CI/RUNTIME records carry `revision`
  and `result` or their outcome is recorded UNKNOWN.
- `implementation_surfaces`: repository paths only. Prose goes in `fact`. Each surface needs a
  CONFIRMED record whose `path` is that surface and whose `proves` names `implementation_surface`.
- Projection follows `proves`, never record order: the assembler takes `finding_origin`,
  `implementation_surface` (per path), `merge_blocking_basis` and
  `pre_existing_blocking_relevance` from whichever records declare them. A property no record
  declares stays unproven, and the builder refuses it.
- A blocking `PRE_EXISTING` finding needs a CONFIRMED record proving
  `pre_existing_blocking_relevance`: evidence that this PR makes the old defect merge-relevant
  (it claims to close it, relies on it, or widens its reach). Without it the lane is refused.
- `external_prs`: an open PR outside the audit set (a stack parent, a stacked child, an overlap
  partner) is named here, never in `prs`. The collector freezes every open PR's head in
  `frozen-pr-set.json` `external_prs`; naming an unbound one is refused. A PR stacked on or under
  an external PR still owes the `merged_tree` probe against it.
- `detection`: whether CI and bot review already caught it on this head (`CAUGHT` / `MISSED` /
  `NOT_APPLICABLE`) with evidence. This is how the audit measures its own value.
- No finding from diff size alone; no conclusion without evidence; severity by consequence.

## Lane-level fields

| Field | Rule |
|---|---|
| `domain_dispositions` | Your adjudication of each audit domain over all of your PRs: `PASS`, `FAIL`, `NOT_APPLICABLE` or `UNKNOWN`, with a `basis` and evidence (required unless `UNKNOWN`; a `PASS` needs a CONFIRMED record). A domain no finding touches takes its status from these. A PR no disposition covers defaults to `PASS` for that domain on the lane's reading of its diff: the assembler records `E-DOMDEFAULT-<domain>-<pr>` saying the domain was not separately dispositioned. Any explicit `UNKNOWN` keeps the domain `UNKNOWN`, is never promoted, and raises `U-DOMAIN-<domain>`, which blocks convergence. A finding in a domain always makes it `FAIL`; a `FAIL` disposition without one is refused. Disposition a domain only to say more than "I read the diff and found nothing": a `PASS` with evidence, `NOT_APPLICABLE`, or `UNKNOWN`. |
| `cross_pr` with `external_pr` | A dependency of your PR(s) on a PR in any repository that is neither audited nor bound in `frozen-pr-set.json` `external_prs`: `external_pr` (`repository`, `number`, `head_sha`) plus a stated `blocks_readiness`. It is reported as a dependency and a residual Unknown (`U-XPR-EXT-*`); it never becomes an audited subject or a `cross_pr_evidence_pack` relationship, and with `blocks_readiness: true` it withholds READY. A same-repository PR the collector bound goes in `external_prs` instead; an item may not carry both. |
| `unknowns` | `what`, `blocks` (the conclusion it leaves open), `evidence_needed`, optional `prs`, `external_prs` and `blocks_readiness`. |

The parent's `judgment.json` `unknowns` items have the same shape, with `blocks_readiness`
required; a malformed item fails `judgment.schema.json` before assembly. Its `merge_order` is
empty for a single-PR audit, and the assembler refuses a non-empty one.

### What the validator checks per finding

The assembler cites each property from the evidence records whose `proves` names it, not from
`evidence[0]`; order your records however you like. Before you hand back, check your own file
with `run_audit.py finalize --run-dir RUN --check --lane <your lane>`. It needs no other lane
and no copy of the run, writes nothing, and lists every refusal at once: heads, probes, scope
dispositions, requirements, implementation-surface evidence, external PRs, domain dispositions,
and (once `judgment.json` exists) authority ids. After CHECK PASS, run
`run_audit.py post-lane --run-dir RUN --lane <your lane>` so this PR's P-rated threads are
posted before the other lanes finish. The parent runs the whole-run
`run_audit.py finalize --run-dir RUN --check`, whose refusals come back grouped by lane and finding.

| Property | Needs a record that proves | Also |
|---|---|---|
| origin | `finding_origin` | CONFIRMED |
| merge-blocking basis | `merge_blocking_basis`; a PRE_EXISTING blocker also needs `pre_existing_blocking_relevance` | blocking findings only |
| implementation surface | `implementation_surface` | the record's `path` names the surface |
| regression | `behavior_mismatch` | |
| Probable PERFORMANCE | an `evidence_type: MEASUREMENT` record | `revision` and `result`, like TEST/CI/RUNTIME |

A finding whose fix extends scope is `SCOPE_EXTENSION`, and a PARTIAL requirement needs a
COMPLETENESS finding (see the PR record and root-cause sections above); the validator refuses
either omission.

## Close-out

Before writing, re-verify every retained finding against the exact head and drop what does not
reproduce. After CHECK PASS, post this lane's finding threads with `run_audit.py post-lane`.
The parent also runs `post-lane` for this lane as soon as it hands back, so a lane that stops
before posting still gets its threads; whichever posts second gets `ALREADY_OPEN`.
Reply to the parent in at most 15 lines: readiness per PR, blocking findings, unknowns, and
whether posting completed.

## Verification-run receipt

`SURVIVED`, `validation_result PASS`, the `VERIFICATION` audit pass and `CONVERGED` are never
projected from a READY lane or from a prose `DONE`. They require the run-directory receipt
`[RUN]/runs/verification/receipt.json`, which `run_audit.py verify` writes; never write it by
hand. Verification re-checks only what can change a merge decision:

1. `verify --plan` writes `runs/verification/assignments.json`: every finding that blocks a merge
   after `judgment.reconcile`, the exact heads of its PRs, its author, and the lanes that judged
   each PR (`ineligible`: a lane never verifies a PR it judged).
2. `reproduce_findings.py` (run by `verify`) reproduces each listed finding that carries a
   `reproduction` and writes its verdict to `lanes/verify-machine.json`; a hand-written verifier
   file is `lanes/verify-<verifier>.json`. Set `observed_head_sha` when the evidence came from hosted CI,
   or name the job `actions/jobs/<id>` in `evidence`; verify checks the head that job ran on.
   The file name names the verifier: `verifier_lane` must equal `<verifier>`, or `verify` rejects
   every verdict in the file and the assembler refuses the run. Beyond that binding, verifier
   identity is self-declared: the plan assigns no verifier (`verifier_lane` is null there), and the
   receipt's digests are plain sha256, checked by `finalize` and by the assembler against later
   edits, not keyed to whoever wrote them. The exclusion holds for an honest verifier.
3. `verify` re-collects the heads and rebuilds each census ledger, without the review threads
   this run wrote (the created rows of `runs/threads/*.posted.json`; a thread it only found open
   stays in, and so does its own open thread for a finding the audit has withdrawn). A byte-identical rebuild re-observes every mechanical row the census seeded (changed
   files, CI failures, review threads). A PR that is no longer open is not rebuilt: its final head,
   and whether it merged, decide. It then checks the verdicts and writes the receipt and
   `uncovered.json`.

   | `census` | Meaning | Attests the PR |
   |---|---|---|
   | `REBUILT_IDENTICAL` | open, head unmoved, same ledger | yes |
   | `SETTLED` | merged at the audited head | yes |
   | `SETTLED_CLOSED` | closed at the audited head without merging | no: `U-SETTLED-<n>`, which adds no convergence block of its own |
   | `SETTLED_MOVED` | merged or closed at another head | no: `U-SETTLED-<n>`, as above |
   | `DIFFERS` | something else changed on the PR since the freeze | no: `U-RECEIPT` |
   | `STALE` | the head moved | no: `U-RECEIPT`; the PR needs its lane on the new head |

   The `merged_tree` probe tested an open PR with other PRs' audited heads, so what became of them
   can withhold its attestation too. `U-RECEIPT` then names the other PR:

   | The other PR is… | Withholds the PR when the other one is |
   |---|---|
   | a stack parent, direct or further down | `STALE`, `SETTLED_CLOSED` or `SETTLED_MOVED`: the PR contains a head that is gone |
   | any other PR of its `stack_group`: a stacked child, an overlap partner, or one connected through them | merged at another head (`SETTLED_MOVED`): the base now holds content nobody tested with the PR |

   An overlap partner that is `STALE` withholds nothing: the base has not changed, and the partner
   is not READY itself, so it owes the test against this PR on its new head. One closed without
   merging changes nothing on the base. A PR that already merged at its audited head keeps its
   verdict whatever happens to the others.

The receipt it writes has this shape:

```json
{
  "schema": "l9.pr-audit.verification-run-receipt/v2",
  "produced_by": "run_audit.py verify",
  "judgment_sha256": "<sha256 of judgment.json>",
  "verify_sha256": {"verify-<verifier>.json": "<sha256>"},
  "head_by_pr": {"1": "<40-hex frozen head>", "2": "<40-hex frozen head>"},
  "census": {"1": "REBUILT_IDENTICAL", "2": "STALE"},
  "verdicts": {"F-2-1": {"verdict": "REPRODUCED", "verifier_lane": "checker", "head_sha": "<40-hex>"}},
  "settled": [{"pr": 3, "state": "closed", "merged": true, "head_sha": "<40-hex>"}],
  "own_threads": {"<comment id left out of the rebuild>": "F-2-1 on #2"},
  "missing_verdicts": ["<blocking finding ids without a REPRODUCED or NOT_REPRODUCED verdict>"],
  "stale": [{"pr": 2, "reason": "re-collected head ... is not the frozen head ..."}],
  "rejected": [{"where": "verify-x.json verifications[0]", "finding_id": "F-1-1", "reason": "lane x judged PR [1]; it cannot verify it"}]
}
```

The assembler reads only `runs/verification/receipt.json` (another `runs/*/receipt.json` is not
this verification) and only schema v2; a v1 receipt is refused with the repair `re-run
run_audit.py verify`. A receipt that does not bind the frozen heads, or lacks its
`judgment_sha256` / `verify_sha256` digests, attests no PR. `finalize` also refuses one when a
finding of its `own_threads` has left the audit since. A bound one attests a PR when its `census`
value and the PRs it was tested with do (above), each of its merge-blocking findings has a decided verdict that
is not stale, and the assembler's own count of undecided blockers in `lanes/verify-*.json` agrees
(a blocker the receipt omits is a gap). It attests exactly that: the head, the census, and an
independent verdict on each blocker. It re-runs no lane probe or validation command; those project
`PASS` labelled `lane-reported`. For a PR it does not attest, probes and validation runs record
`NOT_EXECUTED`, nothing is stamped `SURVIVED`, READY is withheld, and `U-RECEIPT` lists the PR and
the gap and blocks convergence; the other PRs keep their verdicts. Rows a lane decided (surface dispositions, probes, requirements, domains) are lane
evidence, validated structurally; they are not re-observed by a second agent.

## Cross-verification

No lane verifies another's findings. Attach a `reproduction` to every merge-blocking finding: a
check a script can run with no judgment (`schemas/lane-findings.schema.json` `$defs/reproduction`).

| `kind` | Fields | Reproduced when |
|---|---|---|
| `command` | `ref`, `argv`, `expect_result` (`PASS` or `FAIL`), optional `env`, `expect_output` (regex) | `run_tests.py` gives that result on that ref and, if given, the log matches |
| `source` | `ref`, `path`, `pattern` (regex), `expect` (`PRESENT` or `ABSENT`) | the pattern is, or is not, in that file at that ref |

`ref` is a `run_tests.py` ref (`pr/N`, `base:N`, `merged:A+B`). Prefer the command you already
ran for the finding (your `validation_runs[].test_run` argv): the result is then a cache hit.
Do not attach a command that only repeats a required CI check on the PR's own head; CI's result
is already the evidence for that.

`run_audit.py finalize --check --lane <lane>` runs `scripts/reproduce_findings.py` for your lane
as you hand back, so each lane's blockers are reproduced while other lanes still run. `verify`
(or `close`) reproduces what is left, parent findings included, and writes
`lanes/verify-machine.json`. The verdict is the check's outcome: observed equals expected is
`REPRODUCED`, differs is `NOT_REPRODUCED`, and a tree that will not build, a missing file or an
invalid pattern is `INCONCLUSIVE`.

A blocking finding that is `NOT_REPRODUCED` stops blocking. One with no `reproduction`, or no
`REPRODUCED` verdict, stays blocking and is named in `U-RECEIPT` and `U-VERIFY-<id>`. A
hand-written `lanes/verify-<lane>.json` is still accepted; a lane never verifies a PR it judged.

## Parent reconciliation (`judgment.json`)

The parent owns what no single lane can see: the authority table and its conflicts, the
component/boundary model (with a `control` judgment per PR for every SECURITY, POLICY_ENFORCEMENT,
VALIDATION or SOURCE_OF_TRUTH boundary), `reconcile` overrides of a lane's blocking verdict with
the cross-lane evidence that justifies them, `parent_findings` for defects that span lanes (one
rule applied unevenly, duplicated changes), and the merge order. `authorities` must include one
`MUTATION_GUARD` authority, and each `unknowns` entry has the shape under Lane-level fields
(with `blocks_readiness` required). Then run `run_audit.py close` (verify, then finalize). Editing `judgment.json` afterwards changes which findings
block, so `finalize` refuses until `verify` runs again.
