# CI Constellation Operational Convergence — revision 4

**Status:** `EXECUTION_READY_WAVE_1_NOT_DISPATCHED`. **Supersedes:** revision 3, preserved file-for-file except five members recorded digest-only (three scripts, `baseline.json`; see `PREDECESSOR_DIGESTS.txt`). V3's own `SHA256SUMS.json` no longer matches the two whitespace-normalized files; `PREDECESSOR_DIGESTS.txt` is the check,
in [`predecessor-v3/`](predecessor-v3/) (ZIP sha256 `3b7183f2…1aded07a`, per-file digests in
`predecessor-v3/PREDECESSOR_DIGESTS.txt`; two Markdown files lost one trailing space to the repository's whitespace hook, and both original and stored digests are recorded). Prepared 2026-12-03 from source heads read that day.

## Start here

1. [`DECISIONS.md`](DECISIONS.md): the operator request, D01–D17 carried, and new D18–D24.
2. [`LANE_MATRIX.md`](LANE_MATRIX.md): waves, exclusive write paths and merge order.
3. [`campaign.json`](campaign.json): the single machine source (phases, edges, orders, finding
   dispositions, acceptance cases, source heads).
4. [`lanes/<ORDER>.md`](lanes/): a hydrated work order for each of the 20 orders. [`briefs/<ORDER>.md`](briefs/):
   launch briefs for the 12 launchable orders. Both are rendered from `campaign.json`; edit the JSON, then
   run `python3 tools/render_lanes.py`.
5. [`evidence/DISCOVERY-2026-12-03.md`](evidence/DISCOVERY-2026-12-03.md) and
   [`evidence/DISCOVERY-2026-12-03-part2.md`](evidence/DISCOVERY-2026-12-03-part2.md): what was read and reproduced.

## Primary gate

The closed loop: real CI failure → SDK evidence → diagnosis → authorized repair → independently verified
recovery → durable learning → executable prevention rule → signed defense pack → Cursor detection →
attributable effectiveness feedback. In the phase graph that is R (evidence, canary trust, teachability,
independent validation, durable corpus), then L (executable signed pack, real public editor binding,
attributable outcome bridge), repeated on installed releases in Q before C. S, A, H, O and P are tracked
independently and do not block the loop (V3 D12).

## Census at the V4 read (2026-12-03)

All nine primary heads equal the V3 pins: Core `e59d14cb`, SDK `e9407b71`, Intelligence `3838b5a6`,
Resolver `4da3302d`, LSP `2f912a7d`, Assurance `42fd8d57`, Harness `dcd461c2`, PR Repair `921b2fc4`,
Observability `45d925fc`. `.github` main `95015fcb`, Cursor-Governance `e8c1bdcd`.

| Capability | Implemented | Tested | Integrated | Released | Operationally demonstrated |
|---|---|---|---|---|---|
| SDK finding bundle | yes | yes | Resolver adapter exists, workflow does not use it (NF08) | `v1.0.0` tag; `2.0.0` untagged (NF09) | no |
| Resolver validation | self-confirming (F21, NF14) | self-confirming | no | no | no |
| Intelligence corpus / learning | yes | deep suite red ×10 (NF02) | listener only | no | no |
| Intelligence rule emission | placeholder (F22) | n/a | no | pack publisher never ran | no |
| LSP prevention | fail-closed stub, no rule execution (F23) | yes | no emission (NF04) | wheel/sdist only, no VSIX (NF06) | no |
| Effectiveness attribution | no telemetry→Outcome path (U15) | n/a | no | no | no |
| Core shadow mismatch | yes | ≤170 records only | red, ~185-record ceiling (DX03) | fleet via org ruleset | failing |
| Assurance / Harness trust | contracts only | yes | no consumer | no release | no |
| Observability core | contracts only | yes | zero producers | n/a | no |
| PR Repair CI | no facade; nightly fails at startup, cause UNKNOWN (NF10) | n/a | #102 blocked | n/a | failing |

## Changes from V3

- Kept: 19 phases, 31 edges, 67 work units, all 104 acceptance cases with every V3 field (the verifier
  checks ids and gate classes), all V3 node fields, D01–D17. V3 prose (designs, traceability, residual-gate
  detail) stays authoritative in `predecessor-v3/`. Every case names an owner: an order, else its phase.
- Replaced: V3's 25 work orders and 19 phase-level orders → 20 hydrated orders bound to the 2026-12-03 heads, each with known-bad
  and known-good witnesses, native validation commands, stop conditions and a receipt contract.
- Added: 16 new findings (NF01–NF16), 12 new acceptance cases (S09–S11, E09, E10, V05, M05, M06, K08,
  L11, A06, PR05), D18–D24, a structural verifier with negative controls, and a lane renderer.
- Re-sequenced: CORE-SHADOW stacks on Core #420 (NF01); LSP-EMIT follows LSP-PKG; Core changes bound by
  the operator's no-ripple constraint (D19).
- Dispositioned: 77 findings (F01–F26, U01–U16, AR01–AR12, DX01–DX07, NF01–NF16) in `campaign.json`
  `findings`; every one names an order, phase or owner.

## First wave

INT-DEEP, SDK-154, CORE-419, CORE-SHADOW, RES-FEEDBACK, RES-VALIDATE, LSP-PKG, INT-OUTCOME, PR-ACTIVATE,
T-PROBE, S-MYPY, SDK-EVAL-API (drafts a Proposed ADR). INT-DEEP goes first: the Intelligence deep suite has been red since 2026-11-24 and its
nightly certificate is the V3 false positive.

## Blocked work, owner decisions and proof requests

| Item | Kind | Owner | What is needed |
|---|---|---|---|
| SDK-EVAL-API acceptance | OWNER_DECISION | SDK owner | Accept or reject the Proposed ADR the SDK-EVAL-API lane drafts; unblocks B, INT-EMIT and real LSP binding |
| RES-KNOWLEDGE | PROOF_REQUEST | SDK / Core owners | Name the producer and artifact of an `l9.finding-bundle/v1` for a failed run; Core `org-ci.yml` uploads none today |
| CORE-ATTEST | OWNER_DECISION | Org admin | Choose strict required checks or a merge queue on ruleset 21895545; provision `L9_CONTROL_PLANE_TOKEN` in environment `control-plane-attestation` |
| SDK-REL-2 | OWNER_DECISION | SDK + Assurance owners | Tag and release SDK 2.0.0, or correct Assurance's `>=2.0.0` range; pin digests in the seam test |
| I-READBACK | PROOF_REQUEST | Ingress host owner | Read back a corpus record accepted by the listener (feedback.quantumaipartners.com) |
| O first producer | OWNER_DECISION | Observability owner | Name the first producer |
| U11 PR Repair continuation | OWNER_DECISION | PR Repair owner | Confirm standalone continuation (V3 D04) |
| E03–E08 | Evidence | none yet | A real failed CI run with SDK artifacts |
| NF15 | Environment | Memory operator | The hosted memory principal cannot read namespace `l9-ci-debt-intelligence` |

## Validation

Run `python3 tools/verify_campaign.py`, `python3 tools/verify_campaign.py --self-test` and
`python3 tools/render_lanes.py --check` from this folder, and `python3 tools/verify_sources.py --repos <dir of checkouts>`
(and `--self-test`) to check every path and Make target against the pinned bases. Results are recorded in
[`VALIDATION.md`](VALIDATION.md). PASS there is structural only (D23): every acceptance case is `NOT_RUN`.

## Not authorized by this publication

Merges, releases, tags, deployments, organization or repository settings, secret provisioning,
production access, and any Core change outside D19. The sibling Meta/TOP/Memory campaign's files are
not touched (D21).
