# CORE-FEEDBACK-TRIGGER — design receipt: option A verification (2026-12-09)

Campaign `CI-CONSTELLATION-OPERATIONAL-CONVERGENCE` rev 4, amendment A3, CTO-CORE pool. Brief-Kind: docs.
Residual: FW-D7 — no listener invokes resolver feedback when a central nightly run in Core fails.
Scope: launch brief, narrowed by the CTO DIRECTIVE of 2026-12-09. The master adopted **option A** from
CTO-INTELLIGENCE's design (`Quantum-L9/l9-ci-debt-intelligence#130@441d0f41`). This receipt verifies option A
read-only and proposes no other design. Constraint: D19 ([`DECISIONS.md:40-46`](../DECISIONS.md)).

**Option A, as adopted:** one new standalone workflow under Core `.github/workflows/`, triggered by
`workflow_run` on `"Nightly findings sink (Core)"` with `conclusion == 'failure'`, with permissions
`contents: read` and `actions: read`. It calls
`Quantum-L9/l9-ci-debt-resolver/.github/workflows/resolver-feedback.yml@989def38` with `run-id` and
`attempt-number`.

**Verdict.** Every point checked holds at the pinned SHAs, with one exception and two UNKNOWNs:

- **(F1) Core's workflow inventory is exact.** One new file alone fails Core's own test
  `tests/workflows/test_phase_scope.py:130-131` (`EXPECTED_WORKFLOWS == workflow_inventory(WORKFLOWS)`, set at
  L40). Option A therefore needs a second, Core-internal write: one entry in `EXPECTED_WORKFLOWS`. That entry is
  not consumer-facing, and D19 still holds (§4). It does change the change from one file to two.
- **UNKNOWN:** the names of the feedback secrets in Core. Not discovered, per the directive.
- **UNKNOWN:** the organization's policy on public reusable workflows, as an API fact.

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

REST GET on Core was refused for this session (`GitHub access to this repository is not enabled for this
session … (HTTP 403)`), for `repos/Quantum-L9/l9-ci-core`, `…/actions/runs/47301120016` and
`…/actions/workflows/nightly-sink.yml/runs`. Access was not widened. Repository settings, secrets, rulesets and
run history are therefore UNKNOWN unless a line below cites other evidence.

## (1) `resolver-feedback.yml@989def38`: inputs, secrets, cross-repository call

Source: [`.github/workflows/resolver-feedback.yml`](https://github.com/Quantum-L9/l9-ci-debt-resolver/blob/989def385b1a49e450163bec87627a2c962ea705/.github/workflows/resolver-feedback.yml).

| Item | Declaration (file:line) | Option A binding |
|---|---|---|
| Trigger | `on: workflow_call` only (L18-19) | called as a job-level `uses:` |
| `run-id` | `required: true`, `type: string` (L21-24) | `${{ github.event.workflow_run.id }}` |
| `repository` | `required: false`, `type: string`, `default: ""`; resolves to `inputs.repository \|\| github.repository` (L25-29; used at L82, L128, L521) | omitted → `github.repository` = `Quantum-L9/l9-ci-core`, the caller, which is correct |
| `attempt-number` | `required: false`, `type: number`, `default: 1` (L30-34) | `${{ github.event.workflow_run.run_attempt }}` |
| Secret `L9_FEEDBACK_TOKEN` | `required: true` (L36-37); the bearer for the Intelligence ingress (L15) | must be passed. Core secret name **UNKNOWN** |
| Secret `L9_FEEDBACK_PSEUDONYM_KEY` | `required: true` (L38-39); ≥ 32 bytes, "stable across all events" (L16) | must be passed with the **same value** Intelligence's listener uses, or Core events get a different repository pseudonym scheme. Core secret name **UNKNOWN** |
| Called-workflow permissions | `contents: read`, `actions: read` (L40-42) | equal to option A's grant; a called workflow can only keep or downgrade the caller's `GITHUB_TOKEN` permissions (GitHub docs, "Reusing workflow configurations") |
| Token use | `github.token` for acquisition (L81) and artifact lookup (L127-137) | a same-repository token reads Core's own run logs and artifacts. The token question raised in the earlier draft does not arise under option A |
| Pinned resolver | `RESOLVER_REF: "858d42f5…"` (L54), checked out at L61-67 | see §3 |
| Egress | `publish-feedback --destination https://feedback.quantumaipartners.com/api/v1/events` (L606-610) | unchanged |

**Fit with nightly-sink runs.** The "Locate SDK finding bundle" step matches only jobs named
`Nightly <owner/name>` (L208-219, citing Core `nightly-sink.yml:68`), and those are the jobs option A's trigger
produces. A failure in the sink's `plan` job (`Plan the nightly sink`, `nightly-sink.yml:44-45`) has no such job.
It yields an event with a named absence and does not fail. Resolver tests covering this lookup:
`tests/feedback/test_feedback_sink_lookup.py` (14/14 at `858d42f5`, per `docs/specs/RES-REF-ADVANCE.md:90`; not
re-run here).

**Can Core call it cross-repository?**

- **Rule (GitHub docs, Context7 `/websites/github_en_actions`, "Access to reusable workflows"):** a reusable
  workflow is callable from another repository if it lives in a public repository *and the organization allows
  public reusable workflows*. A private repository instead needs its Actions "Access" setting opened. A public
  caller can reach only public reusable workflows.
- **Resolver visibility:** public, by observation. The session's git proxy served an anonymous clone and
  `add_repo` classified the repository as "a public repository". The API `visibility` field is UNKNOWN (REST 403).
- **Precedent for a cross-repository call:** Intelligence already calls this workflow from another repository
  (`l9-ci-debt-intelligence` `.github/workflows/resolver-feedback-listener.yml:35`, `@a0c000ca`), and its runs
  reached the ingress with HTTP 201 (Intelligence run 47451744017;
  [`RECONCILE-2026-12-08.md:89-90`](RECONCILE-2026-12-08.md)). The organization therefore admits at least one
  cross-repository call to this resolver workflow. The organization policy and Core's own Actions policy are
  UNKNOWN as API facts.
- **Conclusion:** Core can call it, by observation and inference: the repository is public and an equivalent
  cross-repository call already succeeds in Intelligence. A live Core call is NOT RUN.

## (2) The exact `name:` of Core `nightly-sink.yml` at `39b03bac`

[`.github/workflows/nightly-sink.yml:27`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/workflows/nightly-sink.yml#L27):
`name: Nightly findings sink (Core)`, byte-for-byte the string in option A. Triggers: `schedule` `47 8 * * *` and
`workflow_dispatch` (L28-36). The matrix job is `Nightly ${{ matrix.repository }}` (L67-68).

The file is generated: `tools/nightly_sink.py render` writes it from `central-semgrep.yml` (header L1-4), and
`tests/tools/test_nightly_sink.py` fails on drift. A future change to the generator's `name:` would silently
detach option A's `workflow_run` filter. Nothing in Core pins the name today. Recorded as coupling, not a blocker.

`workflow_run` fires only from the workflow file on Core's default branch, which is where option A's file would live.

## (3) `RESOLVER_REF` pin owner

- **Location:** `Quantum-L9/l9-ci-debt-resolver`, [`.github/workflows/resolver-feedback.yml:54`](https://github.com/Quantum-L9/l9-ci-debt-resolver/blob/989def385b1a49e450163bec87627a2c962ea705/.github/workflows/resolver-feedback.yml#L49-L54):
  `RESOLVER_REF: "858d42f50f9eee8810a5b4a639501ea27fd3c1da"`, with its reason at L49-53. Set by #97 (`989def3`).
- **Excludes #95:** yes. `git merge-base --is-ancestor fdc2913 858d42f` returns false, and `858d42f` is an
  ancestor of main `989def3`. Main order: `858d42f` (#96) → `fdc2913` (#95) → `989def3` (#97). #95 only adds a
  default-off refusal of the `subject_unbound` absence reason, which "No producer emits" (commit message), so
  running without it emits nothing #95 would refuse.
- **Owner: Resolver. Core does not own it.** A `git grep` for `RESOLVER_REF`, `858d42f5` and `resolver-feedback`
  over Core `39b03bac` returns no match. Option A pins the *workflow* at `989def38`, and that commit carries
  `RESOLVER_REF 858d42f5` ("Bump both together", L49), so the resolver code is selected in the Resolver repository.
  Advancing `RESOLVER_REF` later is a Resolver change. Core then only moves its `@989def38` workflow pin, a
  Core-internal edit. The separate Intelligence pin (`resolver-feedback-listener.yml:35`, `@a0c000ca`, which
  carries `RESOLVER_REF 0e392ae5`) belongs to INT-LISTENER-REPIN and is unaffected.

## (4) D19 statement

> "if any changes to l9-ci-core will make downstream consumers fail ci or need a version bump or repin DO NOT DO IT" (D19)

Statement over option A's full Core diff, as adjusted by F1: one new file `.github/workflows/<listener>.yml`,
plus one added entry in `tests/workflows/test_phase_scope.py` `EXPECTED_WORKFLOWS`.

- **No consumer reads or pins it.** Consumers bind Core through `org-ci.yml` (organization-required workflow),
  the reusable `uses:` workflows, the composite actions, the `install-consumer-ci@v2` facade and the published
  schemas. A `workflow_run` listener has no `workflow_call` trigger, so it cannot be called, and nothing
  references the new path. No required check is added: `org-ci.yml` is untouched, and the new workflow runs only
  in Core on Core's own events. No input, output, facade, tag or pin changes, so no consumer needs a version bump
  or repin.
- **Core's own gates the file must pass**, all Core-internal:
  - `tests/workflows/test_workflow_permissions.py:12-16` needs `contents: read`, which option A has.
  - `:35-46` refuses any `write` outside three listed workflows; option A has none.
  - `tests/architecture/test_external_action_pins.py:14-36` needs a full 40-hex SHA on every external `uses:`;
    `@989def385b1a49e450163bec87627a2c962ea705` satisfies it, but `@989def38` (short) would **fail** it.
  - `tests/workflows/test_workflow_integrity_clean.py:35-47`
    (`test_all_core_workflows_and_actions_are_fail_closed`, through `tools/check_workflow_integrity.py:31,81-84`,
    which requires a full lowercase 40-character SHA on every remote `uses:`) also fails on a short pin. This is
    the auditor's verified observation, and the rule lines were re-read here.
  - `tests/workflows/test_phase_scope.py:130-131` is the exact inventory (F1).
- **Production effect:** a Core merge is fleet production (D19 note, org ruleset 21895545). The new workflow
  adds a Core-only job after a failed sink run. It reads Core logs and artifacts and posts one event per bundle to
  the Intelligence ingress. It does not write to Core or to any consumer repository.
- **Verdict:** D19 is satisfied. The change is Core-internal, additive, and changes no consumer check, input,
  facade or pin.

**Not D19, but a governance fact for the CTO.** Core `.github/workflows/` nightly paths are claimed by campaign
`ci-core-analyze-01` (owner `ci-core-architect`, per the launch brief). The F1 test entry is also a Core path.
Whoever writes option A needs that claim released or delegated.

## Context: existing Core → Intelligence/Resolver edges (Core @ `39b03bac`)

- [`.github/nightly/deep-entrypoints.json:23-40`](https://github.com/Quantum-L9/l9-ci-core/blob/39b03bac9ef68d618989fc142424f0d860e30d38/.github/nightly/deep-entrypoints.json#L23-L40):
  Intelligence and Resolver `deep-plan.yml` (`Deep nightly`), `scheduling: dispatch`, consumed by
  `org-nightly-dispatch.yml` apply (L109-199). This is the only Core → Intelligence/Resolver write edge today.
- `.github/actions/run-repository-verification/contract-policy.json:23,25` and `required-repositories.receipt.json:32,34`:
  both repositories are verification subjects of `nightly-full-suite.yml`.
- `.l9/promotion-canary.json` (the nightly-sink scan set) names Cursor-Governance, Cognitive.Engine.Graphs,
  Enrichment.Inference.Engine, l9-ci-sdk, l9-ci-core and `.github`, and neither Intelligence nor Resolver. A
  failed sink run is about those subjects, and the resolver binds each bundle to its own subject.
- No Core file contains `workflow_run` as a trigger, `resolver-feedback`, `RESOLVER_REF` or the ingress host,
  which agrees with Command 13 of [`RES-ACQ-WITNESS-BRIEFS-2026-12-08.md`](RES-ACQ-WITNESS-BRIEFS-2026-12-08.md).
- Intelligence consumer side: [`src/l9_debt_intelligence/ingestion/resolver_feedback.py:34-109`](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/31a8da77e98926837f8e96258891038b92110779/src/l9_debt_intelligence/ingestion/resolver_feedback.py#L34-L109)
  (`PRODUCER_ID` at L34; the file is 109 lines) and
  `schemas/intelligence/consumers/resolver-feedback.schema.json:41-43` identify the repository only by
  `repository_pseudonym` and keep no producing-repository allowlist, so a Core-originated event is admissible
  unchanged.

## Commands run

- `coding_agent_mode.py on --authority-root $HOME/.l9/authority/.github` → `mode: ACTIVE`, blockers `[]`
  (primary checkout and task worktree).
- `git clone --depth 50` of the three repositories (anonymous, read-only), then `git grep`, `sed -n`,
  `git merge-base --is-ancestor`, `git show <sha>:<path>` as cited.
- Context7 `query-docs /websites/github_en_actions` on reusable-workflow access and `GITHUB_TOKEN` permission downgrade.
- `gh api -X GET` on Core (three endpoints) → HTTP 403, recorded above.
- Tests: NOT RUN (docs-only receipt; no code changed in any repository).
