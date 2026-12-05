# Reconciliation — 2026-12-05 (amendment A2)

CTO assignment V4-RECONCILE: a pack update only, with no new ledger. Inputs:

- the CTO's read-only reconciliation (about 03:50Z, with CTO corrections);
- each SHA and run in it, re-read by this lane over REST (`gh api`) and `git ls-remote`, about 03:55Z.

No repository other than this pack was modified.

Statuses use the A2 vocabulary: `PASS_INDEPENDENT`, `IMPLEMENTED_NOT_RUN`, `FAIL`, `BLOCKED(owner)` and `NOT_RUN`.
- Every status other than `NOT_RUN` carries receipts in `campaign.json` that are bound to a revision (a PR, a SHA, a run id or a comment URL).
- A merge never sets `PASS` (D23, L9-PROMOTION-001).
- A case the CTO did not list stays `NOT_RUN`.

**Verified here vs reported.** "Verified" means this lane read it from GitHub. "CTO" means it came from the CTO's reconciliation and was not independently re-read here:
- **Verified:**
  - every merge SHA and PR head below;
  - every main head;
  - the existence, head and conclusion of every run cited;
  - the two quoted failure lines (S08, CORE-ATTEST);
  - the three audit comments (#120, #161, LSP #98);
  - that the #87, #88 and Intel #124 PR heads are a merge of main onto the audited commit and nothing else.
- **CTO:**
  - the other audit PASS heads (each equals its PR head);
  - the B06 repeat transcript (it no longer counts as a receipt; see the R3 correction);
  - the B01/B02 repeats by auditor-1 and builder-res-validate;
  - the listener runs' contents (finding count, 201);
  - the ratchet counts in loop item 1;
  - operator decisions D12=B, D14=C, D27=B and D28:B. These are numbered in the CTO decisions record, apart from this pack's D12, D14, D27 and D28. Their verbatim text is not in this pack.

## R1 Main heads (`git ls-remote refs/heads/main`)

| Repository | V4 pin (`source_heads`) | `main` 2026-12-05 |
|---|---|---|
| l9-ci-core | `e59d14cb` | `7d41ba9b` (#434) |
| l9-ci-sdk | `e9407b71` | `e6db9e72` (#160) |
| l9-ci-debt-intelligence | `3838b5a6` | `76cdc5ea` (#124) |
| l9-ci-debt-lsp | `2f912a7d` | `76c3778c` (#98) |
| l9-ci-debt-resolver | `4da3302d` | `a0c000ca` (#88) |
| l9-pr-repair | `921b2fc4` | `ccbff104` (#104) |
| l9-conformance | — (A2 pin `af00129c`, CONF-G1's base) | `42dcd69a` (#12) |
| l9-assurance | `42fd8d57` | `42fd8d57` |
| l9-observability-core | `45d925fc` | `45d925fc` |
| l9-harness | `dcd461c2` | `dcd461c2` |
| Cursor-Governance | `e8c1bdcd` | `e98eba2b` |
| .github | `95015fcb` | `7ed3ac56` |

Full SHAs are in `campaign.json` `main_heads`. The V4 pins are unchanged except that `l9-conformance` was added.

## R2 Lane state

The PR heads below are the final heads that were merged. "Audit" is the head that received AUDIT PASS. The three flagged rows differ from their PR head only by a merge from main, verified commit by commit.

| Order | State | PR | Merged as | PR head | Audit |
|---|---|---|---|---|---|
| INT-DEEP | MERGED | Intel #120 | `c4350c3d` | `abf7bf27` | `abf7bf27` |
| SDK-154 | MERGED | SDK #154 | `6156ce9c` | `85e048c6` | `85e048c6` |
| CORE-419 | MERGED | Core #419 | `a52254e4` | `9000d3a3` | `9000d3a3` |
| CORE-SHADOW | BLOCKED (#420 owner, builder-d) | Core #428 | `67c07582` into #420's branch, **not main** | `0d2fba58` | — |
| RES-FEEDBACK | MERGED | Resolver #85 | `fbad1941` | `70d127f6` | `70d127f6` |
| RES-KNOWLEDGE | MERGED | Resolver #86, #88 | `0e392ae5`, `a0c000ca` | `2b3681df`, `ec5f8542` | `2b3681df`, `974e00b0` (merge-from-main only) |
| INT-LISTENER-REPIN | MERGED | Intel #121, #123 | `e273256d`, `b2ab3c66` | `a095d112`, `60890a89` | same |
| RES-VALIDATE | MERGED | Resolver #87 | `75f656c0` | `6e302977` | `0db46ac4` (merge-from-main only) |
| LSP-PKG | MERGED | LSP #92 | `b00db756` | `e8a09b83` | `e8a09b83` |
| LSP-EMIT | MERGED | LSP #93 | `6e55a3ab` | `6a290d92` | `6a290d92` |
| LSP-CONSENT-REMEDIATION | MERGED | LSP #95 | `7bac1ac5` | `7a9ceea1` | `7a9ceea1` |
| INT-OUTCOME | MERGED | Intel #122, #124 | `256b4448`, `76cdc5ea` | `22513109`, `965ff6f3` | `22513109`, `80082718` (merge-from-main only) |
| PR-ACTIVATE | MERGED, S08 FAIL | PR Repair #104 | `ccbff104` | `58e75633` | `58e75633` |
| SDK-EVAL-API | MERGED | SDK #159 | `6faf06a0` | `f4f4b700` | `f4f4b700` |
| SDK-EVAL-IMPL | MERGED | SDK #161 | `a1875686` | `7eebdad4` | `7eebdad4` |
| SDK-R1-COVERAGE | MERGED | SDK #160 | `e6db9e72` | `4887a4d5` | `4887a4d5` |
| CORE-CODEQL-OOM | MERGED | Core #431 | `a6e5b4ca` | `9baa91e8` | `9baa91e8` |
| LSP-SDK-BIND | MERGED | LSP #96 | `7a3ae4c7` | `132bcae7` | `132bcae7` |
| E2E-EDITOR-SDK | IN_PROGRESS | LSP #98 (LSP-PUBLISH-FIX, no lane file) | `76c3778c` | `acf75bda` | `acf75bda` |
| CORE-432 | MERGED (new record) | Core #433 | `bf1e962b` | `24a26d08` | `24a26d08` |
| CORE-OBS-SHADOW | MERGED (new record) | Core #434 | `7d41ba9b` | `18935048` | `18935048` |
| CONF-G1 | MERGED (new record) | conformance #12 | `42dcd69a` | `232bb77d` | `232bb77d` |
| CORE-DEEP-ADMIT | BLOCKED (PR Repair owner / sibling campaign) | — | not started; D21 reservation | | |
| I-READBACK | BLOCKED (ingress host owner, operator) | — | | | |
| CORE-ATTEST | BLOCKED (Org admin) | — | attestation red on every Core main push, e.g. run `47473433554` at `7d41ba9b`: `FAIL required status-check freshness` (job `145527192955`); operator decision D27=B | | |
| SDK-REL-2 | BLOCKED (SDK + Assurance owners) | — | latest release v1.0.0 (2026-07-31, `f546f122`) | | |
| INT-EMIT | IN_PROGRESS (builder-intel) | — | Path A per operator decision D14=C | | |
| T-PROBE | RECEIPT_RECORDED | — | [`T-PROBE-RECEIPT-2026-12-04.md`](T-PROBE-RECEIPT-2026-12-04.md); no D23 repeat, no SDK-owner class acceptance | | |
| S-MYPY, ADV-DIGEST | NOT_STARTED | — | no receipt | | |

Core #420 is open, and its live head moved from the recorded `ad1f9e6d` to `67c07582` because #428 merged into it. `pr_heads` and CORE-SHADOW's stacked base now name `67c07582`. The A1 values are kept as `pr_heads_a1` and `base_a1`.

## R3 Acceptance statuses (123 cases)

| Status | Count | Cases |
|---|---|---|
| PASS_INDEPENDENT | 4 | S07, S11, B01, B02 |
| FAIL | 1 | S08 |
| BLOCKED | 13 | S02, S09 (#420 owner; S02 also Org admin); I01, I02, I03, T03 (ingress host owner); G01, G03 (Org admin); A06 (SDK + Assurance owners); PR05 (CORE-DEEP-ADMIT); K01, K02, K08 (INT-EMIT merge; NF24 deferred under operator decision D12=B; I-READBACK) |
| IMPLEMENTED_NOT_RUN | 26 | S03, S04, S05, S12, E01, E02, E09, E10, B03, B05, B06, B07, V01–V05, M01–M06, L11, PR01, T05 |
| NOT_RUN | 79 | the other 76 V3/A1 cases (including T01 and T02), plus the new S13, A07 and H06 |

The CTO's arithmetic (BLOCKED 15, IMPLEMENTED_NOT_RUN 26, NOT_RUN 73) does not match its own case list. Recounted from that list, the totals are BLOCKED 13, IMPLEMENTED_NOT_RUN 25 and NOT_RUN 76 over the 120 cases. Adding the three new cases makes NOT_RUN 79 over 123. The B06 correction below then moves one case from PASS_INDEPENDENT to IMPLEMENTED_NOT_RUN, giving 4 and 26.

Key receipts (the full receipt per case is in `campaign.json`):

- **S07, S11.** Deep-apply run [`47474901131`](https://github.com/Quantum-L9/l9-ci-debt-intelligence/actions/runs/47474901131):
  - Context: a `workflow_dispatch` at `76cdc5ea`, dispatched by this lane, which is not the INT-DEEP implementer. The run succeeded.
  - Result: `make test` (`pytest -q`) gave 317 passed, 0 failed.
  - S11 also has the #120 auditor's known-bad/known-good ([comment 7423729377](https://github.com/Quantum-L9/l9-ci-debt-intelligence/pull/120#issuecomment-7423729377)).
  - Local repro in fresh clones, with an untracked `.venv/.../cacert.pem` planted: red at `3838b5a6` (`1 failed, 2 passed`), green at `76cdc5ea` (`6 passed`).
- **B01, B02.** [SDK #161 comment 7428965293](https://github.com/Quantum-L9/l9-ci-sdk/pull/161#issuecomment-7428965293) at `7eebdad4`, plus the repeats by auditor-1 and builder-res-validate (CTO).
- **B06 (corrected after audit).** B06 is IMPLEMENTED_NOT_RUN.
  - Auditor-1's AUDIT FAIL of this PR at `bf25706f` ([comment 7431702083](https://github.com/Quantum-L9/Cursor-Governance/pull/1519#issuecomment-7431702083)) found that the builder-sdk-core seam repeat on `7a3ae4c7` exists only as a session transcript (`session_017xwbxxTBvFeYw3P4npy6ez`), which is not a GitHub-bound receipt.
  - Per the CTO's ruling, B06 cites LSP #96 (`7a3ae4c7`) and the #96 audit ([comment 7430644613](https://github.com/Quantum-L9/l9-ci-debt-lsp/pull/96#issuecomment-7430644613), AUDIT PASS at `132bcae7`).
  - The first A2 value is kept as `status_a2_initial`.
  - The auditor's test `tests/environment/test_v4_pack_a2_independent_receipts_audit.py` was committed byte-identical as delivered (sha256 `266e2e6b95f971f304c1bbaf0636d8da4520989e76372a87e488c9ee697bf1c4`, commit `590a3b72`); it failed on B06 at `bf25706f`.
  - `make pr`'s formatter then joined one expression onto one line (`4ee6dff7`), giving sha256 `10ca60718d847e335e9850f52ad90739fbae83611e76ec88e0c33c60c3d7d413`. Required CI runs `ruff format --check .`, so the CTO ruled option (a): auditor-1 re-issues the verdict for the formatted bytes, and the old bytes are not restored.
- **S08 FAIL.** PR Repair run `47445242651` at `ccbff104`, job `145432908705`: `resolve-governance: event 'push' is not allowed for profile 'pr_fast'` (NF31).
- **B05, B07.** Pending the final E2E on `76c3778c`:
  - first, a FAIL on `7a3ae4c7`;
  - then a pre-merge PASS at `acf75bda` by builder-adv and by the auditor ([LSP #98 comment 7431203803](https://github.com/Quantum-L9/l9-ci-debt-lsp/pull/98#issuecomment-7431203803)).
- **E01, E09, E10.** Listener runs, both verified as success:
  - `47451744017` at `76cdc5ea`: a bundle with 0 findings, 201 (CTO);
  - `47450112896` at `b2ab3c66`: absence `no_analysis_run`, 201 (CTO).
- **V01–V05.** Fixture-level only.
- **S12.** The post-merge meta-injector CodeQL run is UNKNOWN.

## R4 Primary loop

| # | Stage | State |
|---|---|---|
| 1 | Real failure | Present: Core nightly sink run `47301120016` (schedule, failure), CEG job `144932703045` (failure, verified); L9-PYTHON-BROAD-EXCEPT 34→34→38 (CTO) |
| 2 | SDK evidence | Partial: no bundle with ≥1 finding has reached feedback |
| 3 | Diagnosis | NOT_RUN |
| 4 | Repair | NOT_RUN |
| 5 | Recovery verification | Implemented (RES-VALIDATE #87), fixture-level only |
| 6 | Durable learning | Admission only (201); readback BLOCKED (I-READBACK) |
| 7 | Candidate | INT-EMIT in progress |
| 8 | Signed pack | NOT_RUN |
| 9 | Editor detection | Fixed by LSP #98; the final E2E is pending |
| 10 | Effectiveness | Implemented (#122, #124), not run |

## R5 Lane records added (run without a lane file)

| Order | Phase / work units | Case | Findings | Authority |
|---|---|---|---|---|
| CORE-432 | S / CO-04 | S13 | NF27; NF28 (requirements/*.lock trigger gap, fails open; routed to the CTO, no order yet) | CTO assignment (Core issue #432) |
| CORE-OBS-SHADOW | A / CO-06, AS-05 | A07 | NF29 | operator decision D28:B (CTO record) |
| CONF-G1 | H / HA-02 | H06 | NF30 | CTO lane (conformance issue #10). Phase H and HA-02 are the nearest V3 placement, recorded for traceability only. |

Each has a full order (behaviour, write scope taken from its merged diff, witnesses, validation, acceptance, stop) and a rendered lane file. It has no launch brief, because it is merged.

## R6 Tooling (pack `tools/`)

- **`verify_campaign.py`:**
  - It admits the A2 status set only with revision-bound receipts; `PASS_INDEPENDENT` must also name the independent repeat, and `BLOCKED` its `blocked_owner`.
  - It validates `lane_state` (states, 40-hex merged and head SHAs, a blocker and owner for BLOCKED and IN_PROGRESS).
  - A MERGED lane holds no write claim in the collision check.
  - The four collision controls reopen the lanes they name, so they still exercise the live-claim mechanism.
  - Eight new negative controls were added. "Claim PASS without evidence" is still rejected, because `PASS` is not in the vocabulary.
- **`render_lanes.py`:**
  - Renders `lane_state` in each lane file and a lane-state column in FRONTIER.md.
  - Takes the amendment id from `campaign.json`.
  - Launches only `NOT_STARTED` orders. The 13 briefs of lanes now past that state are removed: they are rendered output, kept in git history.
- **`verify_sources.py`:**
  - Does not re-check a merged lane's launch scope.
  - Accepts a merged PR whose live head is the `pr_head` its `lane_state` records.
  - Its self-test reopens the lane under test.

## R7 Validation (this pack, 2026-12-05)

```text
$ python3 tools/verify_campaign.py
PASS (structural only): 19 phases, 31 edges, 30 orders, 92 dispositions, 123 acceptance cases (BLOCKED 13, FAIL 1, IMPLEMENTED_NOT_RUN 26, NOT_RUN 79, PASS_INDEPENDENT 4)
$ python3 tools/verify_campaign.py --self-test
SELF-TEST PASS (44 controls rejected, 0 accepted)
$ python3 tools/render_lanes.py --check
RENDER CHECK PASS
$ python3 tools/verify_sources.py --repos <checkouts>
SOURCE CHECK PASS (15 writing orders)
$ python3 tools/verify_sources.py --repos <checkouts> --self-test
SOURCE SELF-TEST PASS
$ python -m pytest tests/environment/test_v4_pack_sdk_r1_witnesses_audit.py   # auditor test, unchanged
7 passed
```

`verify_sources.py` needs a Resolver checkout containing `4da3302d` and REST access to `l9-conformance`. Without them it reports UNVERIFIABLE, and that is not a pass.

## R8 Open items

- **D14 record.** DECISIONS.md keeps "Operator decision D14 — pending" byte-identical, because the auditor test pins it. The CTO-reported answer (C) is recorded below it as a separate dated entry; the operator's verbatim text is UNKNOWN to this lane.
- **NF28** (requirements/*.lock trigger gap) has no order.
- **LSP-PUBLISH-FIX** (LSP #98) has no lane record of its own. It is recorded under E2E-EDITOR-SDK's lane state.
- **CORE-SHADOW** stays BLOCKED until Core #420 merges, and S02/S09 stay BLOCKED with it.
