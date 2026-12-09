# CORE-FEEDBACK-TRIGGER — design receipt (2026-12-09)

Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` rev 4, amendment A3, CTO-CORE pool. Brief-Kind: docs.
Residual: FW-D7 — no listener invokes resolver feedback when a central nightly run in Core fails.
Lane spec: launch brief plus [`lanes/RES-FEEDBACK.md`](../lanes/RES-FEEDBACK.md). Constraint: D19
([`DECISIONS.md:40-46`](../DECISIONS.md)).

**Outcome.** No existing edge carries a failed Core central nightly run to `resolver-feedback.yml`. Core has
no feedback listener, and Core contains no reference to the resolver feedback workflow or to `RESOLVER_REF`.
Design T1 is recommended: a new opt-in scheduled poller owned by Intelligence. It calls the existing reusable
workflow with `repository: Quantum-L9/l9-ci-core` and needs no Core change (D19: zero Core diff). One prerequisite
is UNKNOWN: whether the caller's ambient token can read Core's job logs and artifacts across repositories.
That has to be witnessed before T1 is enabled.

This receipt is design only. Nothing was written, dispatched or commented in Core, Resolver or Intelligence.

## Pinned sources

| Repository | Revision read | How |
|---|---|---|
| `Quantum-L9/l9-ci-core` | `39b03bac9ef68d618989fc142424f0d860e30d38` (main, 2026-12-08T20:57Z) | anonymous git clone, read-only |
| `Quantum-L9/l9-ci-debt-resolver` | `989def385b1a49e450163bec87627a2c962ea705` (main, #97) | anonymous git clone, read-only |
| `Quantum-L9/l9-ci-debt-intelligence` | `31a8da77e98926837f8e96258891038b92110779` (main) | anonymous git clone, read-only |
| `Quantum-L9/.github` (authority) | `4054cd829a6cb138561c35ae3002eb6422623573`, non-shallow, HEAD = origin/main | coding-agent mode ACTIVE, bundle `@acbd296b0714` |

Authority applied: source class `l9.projection/coding-agent-execution@1` (ADMITTED_AND_CURRENT, bundle revision
`acbd296b0714`). Invariants L9-AUTH-001 (no self-expansion: access was not widened), L9-EVIDENCE-001 (this
receipt confers no authority) and L9-UNKNOWN-001 (unreadable state stays UNKNOWN).

### UNKNOWN (access refused, not widened)

REST GET on Core was refused for this session (`GitHub access to this repository is not enabled for this
session … (HTTP 403)`) for `repos/Quantum-L9/l9-ci-core`, `…/actions/runs/47301120016` and
`…/actions/workflows/nightly-sink.yml/runs`. Widening this would need `add_repo` with push, which this lane
does not take. So the following stay **UNKNOWN**:

- live Core nightly run history and conclusions;
- the repository's visibility as an API fact (`add_repo` described Core, Resolver and Intelligence as public);
- whether `L9_FEEDBACK_TOKEN` and `L9_FEEDBACK_PSEUDONYM_KEY` are organization secrets or repository secrets,
  and in which repositories;
- whether a caller repository's `github.token` can download another public repository's job logs and run
  artifacts (`resolver-feedback.yml:81,127` use the caller's `github.token`).

## Edge map

### Core central nightly workflows (Core @ `39b03bac`)

| Workflow | `name:` | Trigger | Edge to Intelligence or Resolver |
|---|---|---|---|
| [`nightly-sink.yml`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/workflows/nightly-sink.yml#L27-L31) | `Nightly findings sink (Core)` | `schedule` `47 8 * * *`, `workflow_dispatch` (L28-31) | Scans every repository in `.l9/promotion-canary.json`. The matrix job is `Nightly ${{ matrix.repository }}` (L67-68) and writes `.l9/runtime/<matrix-id>/finding-bundle.json` (L302, L325). This is the job name and artifact the resolver looks up (below). No call to Resolver or Intelligence. |
| [`org-nightly-dispatch.yml`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/workflows/org-nightly-dispatch.yml#L25-L29) | `Organization nightly plan and apply` | `schedule` `17 7 * * *`, `workflow_dispatch` | `apply` (L109-199) mints `L9_NIGHTLY_APP` with `actions: write` for every `scheduling: dispatch` repository (L143-174) and runs `tools/nightly_apply.py apply` (L175-184). That dispatches each changed repository's deep entrypoint, Intelligence and Resolver included (next row). This is the only Core→Intelligence/Resolver *write* edge. |
| [`nightly-deep.yml`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/workflows/nightly-deep.yml#L20-L24) | `Nightly deep tests` | `schedule` `17 7 * * *`, `workflow_dispatch` | Core's own deep suite (`scheduling: self`). No edge. |
| [`nightly-full-suite.yml`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/workflows/nightly-full-suite.yml#L16-L20) | `Nightly full suite (Core)` | `schedule` `13 10 * * *`, `workflow_dispatch` | Matrix `Full suite ${{ matrix.repository }}` (L72-73) through `run-repository-verification`. No call to Resolver or Intelligence. |

### Every existing Core→Intelligence/Resolver edge (Core @ `39b03bac`)

`git grep` for `intelligence|debt-resolver|resolver[-_]feedback|RESOLVER_REF|feedback\.quantum|workflow_run|repository_dispatch`
over Core found these, and only these, that name Intelligence or Resolver as a target:

1. [`.github/nightly/deep-entrypoints.json:23-40`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/nightly/deep-entrypoints.json#L23-L40):
   Intelligence and Resolver `deep-plan.yml`, contracts `intelligence-deep/v1` and `resolver-deep/v1`,
   `scheduling: dispatch`. Consumed by `org-nightly-dispatch.yml` apply. Both targets are named
   `Deep nightly` (Intelligence and Resolver `deep-plan.yml:18`).
2. `.github/actions/run-repository-verification/contract-policy.json:23,25` and
   `required-repositories.receipt.json:32,34`: Intelligence and Resolver are verification subjects of the full suite.
Not an edge: `.l9/promotion-canary.json` (the nightly-sink and full-suite scan set) names Cursor-Governance,
Cognitive.Engine.Graphs, Enrichment.Inference.Engine, l9-ci-sdk, l9-ci-core and `.github`. It names neither
Intelligence nor Resolver. A failed Core nightly-sink run is therefore about those subjects, and the resolver
binds each bundle to its own subject (below).

No Core file contains a `workflow_run` trigger, a `resolver-feedback` reference, `RESOLVER_REF`, or the ingress
host. This agrees with Command 13 in [`RES-ACQ-WITNESS-BRIEFS-2026-12-08.md`](RES-ACQ-WITNESS-BRIEFS-2026-12-08.md)
(Core at `e59d14cb`, no match).

### Resolver feedback producer (Resolver @ `989def38`)

- [`resolver-feedback.yml:17-42`](https://github.com/Quantum-L9/l9-ci-debt-resolver/blob/989def385b1a49e450163bec87627a2c962ea705/.github/workflows/resolver-feedback.yml#L17-L42):
  `on: workflow_call` only. Inputs `run-id` (required), `repository` (optional, default caller) and
  `attempt-number`. Secrets `L9_FEEDBACK_TOKEN` and `L9_FEEDBACK_PSEUDONYM_KEY` are required. The pseudonym key
  must be stable across all events (L16). Permissions `contents: read`, `actions: read`.
  **The interface already accepts a foreign repository.** A Core run can be fed back with no Resolver change.
- L78-105, "Acquire failed run": `GITHUB_TOKEN: ${{ github.token }}`, `REPOSITORY: ${{ inputs.repository || github.repository }}` (L81-82).
- L107-517, "Locate SDK finding bundle": uses the same `github.token` against `repos/${REPOSITORY}/…` (L127-137).
  It matches only jobs named `Nightly <owner/name>` (L208-219, citing Core `nightly-sink.yml:68`) and binds each
  bundle to its scanned subject. This step was written for Core nightly-sink runs.
- L518-587 "Build feedback event", L588-617 "Publish feedback" (`publish-feedback --destination
  https://feedback.quantumaipartners.com/api/v1/events`, L606-610), L618+ outbox preserved on failure.
- `src/l9_debt_resolver/feedback/`: `builder.py:76-87` (identity from the repository pseudonym plus the failure
  fingerprint), `emission.py:34-46` (all additive fields default off), `delivery.py`, `outbox.py`.
- Resolver has no listener of its own (`resolver-feedback` appears only in `resolver-feedback.yml`). Its own
  `Deep nightly` failures are not fed back either. That is a related gap outside FW-D7.
- Prior witness: `docs/specs/RES-REF-ADVANCE.md:43` records this workflow's acquire, locate and build scripts run
  locally against `Quantum-L9/l9-ci-core` run 47301120016 at `858d42f5`, every step exit 0. The run was local
  with an operator token, not a cross-repository `github.token` run, so it does not settle the token UNKNOWN.

### Intelligence listener (Intelligence @ `31a8da77`)

- [`.github/workflows/resolver-feedback-listener.yml:12-39`](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/31a8da77e98926837f8e96258891038b92110779/.github/workflows/resolver-feedback-listener.yml#L12-L39):
  `workflow_run`, `types: [completed]`, over 12 workflow names. All are Intelligence's own workflows,
  `Deep nightly` included (L20). It calls `resolver-feedback.yml@a0c000ca…` (L35) with no `repository` input,
  using `secrets: inherit`. `workflow_run` names workflows of the listener's own repository, which is why its
  header (L3-5) gives the trigger as "a token scoped to this repository". Inference, not re-witnessed: the trigger
  cannot observe a Core run. Core-dispatched `Deep nightly` runs *in Intelligence* are covered. Core's central runs are not.
- Its pin `a0c000ca` carries `RESOLVER_REF 0e392ae5` (`git show a0c000ca:.github/workflows/resolver-feedback.yml:50`),
  which is behind main's `858d42f5`. INT-LISTENER-REPIN owns that pin. It is not this lane's.
- [`src/l9_debt_intelligence/ingestion/resolver_feedback.py:34-109`](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/31a8da77e98926837f8e96258891038b92110779/src/l9_debt_intelligence/ingestion/resolver_feedback.py#L34-L109):
  `PRODUCER_ID` is the Resolver and the contract is `l9.intelligence-feedback-event/v1`. It projects onto
  `l9.corpus-event/v1` and does not check the originating repository.
- `schemas/intelligence/consumers/resolver-feedback.schema.json`: the repository appears only as
  `repository_pseudonym` `^repository_[0-9a-f]{64}$` (L41-43). There is no allowlist of producing repositories,
  so an event about a Core run is admissible as is.

## RESOLVER_REF pin

- **Location:** `Quantum-L9/l9-ci-debt-resolver`, [`.github/workflows/resolver-feedback.yml:54`](https://github.com/Quantum-L9/l9-ci-debt-resolver/blob/989def385b1a49e450163bec87627a2c962ea705/.github/workflows/resolver-feedback.yml#L49-L54)
  `RESOLVER_REF: "858d42f50f9eee8810a5b4a639501ea27fd3c1da"`, with its reason at L49-53. It was set by #97 (`989def3`).
- **Excludes #95:** yes. #95 merged as `fdc29132`. `git merge-base --is-ancestor fdc2913 858d42f` returns false,
  and `858d42f` is an ancestor of main `989def3`. Order on main: `858d42f` (#96) → `fdc2913` (#95) → `989def3` (#97).
  #95 adds only a default-off refusal of the `subject_unbound` absence reason, and "No producer emits it"
  (commit message). Running at a pin without #95 therefore emits nothing that #95 would refuse.
- **Does Core own it?** **No.** A `git grep` for `RESOLVER_REF`, `858d42f5` and `resolver-feedback.yml@` over Core
  `39b03bac` returns no match. The only other pin on the path is Intelligence
  `resolver-feedback-listener.yml:35` (`@a0c000ca`), owned by Intelligence. Moving either pin needs no Core change.

## Trigger designs

All three call the existing `resolver-feedback.yml` unchanged, with `repository: Quantum-L9/l9-ci-core`, `run-id`
and `attempt-number` of the failed Core run. Ingress idempotency (`builder.py:76-87`) collapses re-observed runs,
so a polling overlap does not double-count.

### T1 — Intelligence-owned scheduled poller (RECOMMENDED)

- **Write:** `Quantum-L9/l9-ci-debt-intelligence` `.github/workflows/core-nightly-feedback-poller.yml` (new file). Nothing else.
- **Shape:** `schedule` after Core's last central cron (for example `43 11 * * *`, after sink 08:47 and full
  suite 10:13), plus `workflow_dispatch` with an optional `run-id`. The job runs only when the repository variable
  `L9_CORE_FEEDBACK_ENABLED == 'true'`, so it is opt-in and off by default. The plan job does a REST GET of
  `repos/Quantum-L9/l9-ci-core/actions/workflows/{nightly-sink,nightly-full-suite,nightly-deep,org-nightly-dispatch}.yml/runs?status=failure&created=>=<now-26h>`
  and emits a matrix of `(id, run_attempt)`. The feedback job is `uses: Quantum-L9/l9-ci-debt-resolver/.github/workflows/resolver-feedback.yml@989def385b1a49e450163bec87627a2c962ea705`
  with `repository: Quantum-L9/l9-ci-core` and `secrets: inherit`. That SHA is the workflow commit that carries
  `RESOLVER_REF 858d42f5`, so the workflow and the resolver move together, per the L49 rule.
- **Why Intelligence:** it already holds the listener, the `secrets: inherit` feedback secrets and the corpus that
  consumes the events (the first real consumer). It also keeps the existing listener file and its pin, which
  belong to INT-LISTENER-REPIN, untouched.
- **Core change:** none.
- **D19:** zero Core diff. No Core required check, input, facade or pin changes, and no consumer needs a bump or
  repin. Core is only read. Coupling recorded: the poller depends on Core's workflow file names and, through the
  resolver, on the `Nightly <owner/name>` job name and `l9-semgrep-nightly-*` artifact name. If Core renames them,
  events degrade to named absences and do not fail Core.
- **Prerequisite (UNKNOWN, gates enablement):** Intelligence's `github.token` must read Core run job logs and
  artifacts (`resolver-feedback.yml:81,127`). Witness it with one `workflow_dispatch` on a known failed Core run,
  with the variable on, before enabling the schedule. If the read is refused, T1 needs an App token with
  `actions: read` on Core. `resolver-feedback.yml` has no input for one today, and adding an optional secret input
  is a Resolver interface change → CTO-QUESTION, not part of this design.

### T2 — Resolver-owned scheduled poller

- **Write:** `Quantum-L9/l9-ci-debt-resolver` `.github/workflows/core-nightly-feedback.yml` (new). The shape is the
  same as T1 but calls `./.github/workflows/resolver-feedback.yml` in the same repository, so there is no
  cross-repository workflow pin.
- **Core change:** none. **D19:** zero Core diff, the same coupling as T1.
- **Cost:** needs `L9_FEEDBACK_TOKEN` and the *same* `L9_FEEDBACK_PSEUDONYM_KEY` value as Intelligence
  (L14-16; the pseudonym must be stable), available in Resolver. Their presence there is UNKNOWN. It shares T1's
  cross-repository token UNKNOWN. A poller in the producer's repository would also make the producer the
  scheduler of feedback about another repository, which duplicates the Intelligence listener's role.

### T3 — Core-side `workflow_run` listener (not recommended)

- **Write:** `Quantum-L9/l9-ci-core` `.github/workflows/resolver-feedback-listener.yml` (new), from the Resolver
  template `docs/templates/resolver-feedback-listener.yml`, listing the four Core workflow names.
- **Core change:** yes. This is a Core merge, which is fleet production (D19), in the nightly area that
  `ci-core-analyze-01` (owner `ci-core-architect`) has claimed. It needs feedback secrets in Core, and it must pass
  Core's SHA-pin rule (`nightly-sink.yml:1593-1614` family) and workflow inventory tests.
- **D19:** additive. It changes no consumer check, input, facade or pin, so it would satisfy D19, but it remains
  a Core change outside this campaign's write authority. It solves the token UNKNOWN, because a same-repository
  token reads its own logs. Keep it only as the fallback if T1's witness fails *and* the Resolver interface
  change is declined. It would then be routed to `ci-core-architect`.

## Recommendation and next owner

T1. It is additive, opt-in (off by default), touches only Intelligence and makes no Core change. Next: a lane in
`l9-ci-debt-intelligence` writes the single poller file, then one witness dispatch against a failed Core
nightly-sink run settles the token UNKNOWN. Acceptance is one schema-valid event per evidence bundle reaching
`/api/v1/events`, with the run id recorded. Until that evidence exists, every acceptance case for this residual
stays NOT_RUN.

## Commands run

- `coding_agent_mode.py on --authority-root $HOME/.l9/authority/.github` → `mode: ACTIVE`, blockers `[]`.
- `git clone --depth 50` of the three repositories (anonymous, read-only), then `git grep`, `sed -n`,
  `git merge-base --is-ancestor`, `git show <sha>:<path>` as cited.
- `gh api -X GET` on Core (three endpoints) → HTTP 403, recorded above.
- Tests: NOT RUN (docs-only receipt; no code changed).
