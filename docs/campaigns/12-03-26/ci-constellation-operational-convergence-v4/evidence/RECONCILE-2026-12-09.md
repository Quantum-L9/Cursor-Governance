# Reconciliation 2026-12-09 — amendment A4 (Master CTO)

Amendment A4 continues revision 4. It replaces nothing and changes no acceptance status. D18, D19, D23
and D24 stand. Nothing in this file is acceptance evidence (D23). It records merges, operator
decisions and launch state since A3.

Master CTO session `session_013kCcgPMGXCB33EN7knn6gb`. Main heads are `git ls-remote <repo> refs/heads/main`
reads taken at 2026-12-09T00:49:55Z. The first read (REST `commits/main`, 00:32Z) returned `.github` `575ed15e`, which was
already behind `refs/heads/main` (`4054cd82`, committed 00:31:00Z; auditor-1, comment 7536073357), so all heads were re-read
over git. PR heads and merge commits are REST reads of `/pulls/<n>` at 00:32Z.

## Main heads

| Repository | main |
|---|---|
| .github | `8f0ac1d628d342cb6ae6794efdab57a0dbae7e78` |
| Cursor-Governance | `ea56d4a39ea0344d9fd21eb38d9f6df5592dc36f` |
| l9-ci-core | `39b03bac9ef68d618989fc142424f0d860e30d38` |
| l9-assurance | `42fd8d578601b1517d6449ad565f3ba4a336f321` |
| l9-ci-sdk | `342f80b547eb228b394cb70464d34ac0897ec2bc` |
| l9-ci-debt-resolver | `989def385b1a49e450163bec87627a2c962ea705` |
| l9-ci-debt-intelligence | `31a8da77e98926837f8e96258891038b92110779` |
| l9-ci-debt-lsp | `a8cd17b2571650ca43a714549dbc2ef6938a3137` |
| l9-graphiti-memory | `e547b1c1ac7db996d333a0899317a0e6f5f2951f` |
| l9-conformance | `42dcd69a109ad1d5ad44605fb225cff70a13f74c` |

## Merged since A3

All merged through `stack_safe_merge.py` on operator approval (FW-D5M, FW-D11, FW-D14, FW-D15, FW-D16),
each with audit PASS at the live head by an agent other than its author.

| PR | Lane | PR head | Merge commit | Merged at |
|---|---|---|---|---|
| l9-ci-debt-resolver#90 | RES-ACQ-WITNESS | `30d28ab3` | `866af985` | 2026-12-08T15:32:14Z |
| l9-ci-debt-resolver#92 | RES-SUBJECT-ATTEMPT | `c2e2c71e` | `04a2702a` | 2026-12-08T18:54:32Z |
| l9-ci-debt-resolver#94 | RES-SINK-LOOKUP | `fe2f328e` | `f3e8062f` | 2026-12-08T19:12:44Z |
| l9-ci-debt-resolver#93 | RES-MECHANISM-FIELD | `6184ca5a` | `83161338` | 2026-12-08T19:32:26Z |
| l9-ci-debt-resolver#91 | RES-CLASSIFY-NOISE | `acfd5914` | `e6956bfc` | 2026-12-08T19:49:35Z |
| l9-ci-debt-resolver#96 | RES-ABSENT-SUBJECT | `f319a8ab` | `858d42f5` | 2026-12-08T20:40:52Z |
| l9-ci-debt-resolver#95 | RES-SUBJECT-UNBOUND | `328f2dc6` | `fdc29132` | 2026-12-08T21:00:59Z |
| l9-ci-debt-resolver#97 | RES-REF-ADVANCE | `6c0baafc` | `989def38` | 2026-12-08T21:22:20Z |
| Cursor-Governance#1668 | amendment A3 | `65bdd315` | `4bf8e133` | 2026-12-08T15:31:40Z |
| Cursor-Governance#1684 | swarm-gate fix (FW-D6, taken over under FW-D16) | `2bce5054` | `3b731191` | 2026-12-08T23:02:27Z |

PR heads differing from the heads at approval are merge-from-main catch-ups required by the resolver's
up-to-date rule, each re-audited at the new head before merge.

Emission of `failure.mechanism`, the `code_scanning_ratchet` category and the `subject_unbound` absence
reason stays disabled until Intelligence qualifies them (FW-D8).

## Swarm-gate canary (FW-D6)

After #1684 reached the SSOT and SessionStart reprojected settings, the live swarm-gate hook timeout is
15 s (internal decision deadline 8 s). Canary `send_message` (tool use `toolu_01HV7eznVieBWMMdCu7MLWMW`):
elapsed 1660 ms, exit 0, not killed. The four CTO launches of 2026-12-09 decided in 1529–1935 ms, exit 0.
Residual: a host kill at 15 s would still fail open; the 8 s internal deadline lies inside it.

## Operator decisions since A3

| Id | Decision |
|---|---|
| FW-D11 | Merge Resolver #91–#94 on FW-D5 terms |
| FW-D12 | Read-only C1 SSH only if already enabled — it was not, so nothing was activated |
| FW-D13 | Launch of CTO-GOVERNANCE (#1667) not approved — superseded by FW-D17 |
| FW-D14 | Merge Resolver #96 then #95 |
| FW-D15 | Merge RES-REF-ADVANCE (#97) |
| FW-D16 | Take over and merge Cursor-Governance #1684 (FW-D10 exception for that PR only) |
| FW-D17 | Launch repository CTOs now; runnable work proceeds without asking (supersedes FW-D13) |
| FW-M2 (amended), FW-M3 | Master lane rulings: the `subject_unbound` reason is a value of `NO_SDK_EVIDENCE_REASONS` in its own lane; auditor-1 restates the tests and canary-1 issues the verdict |

## Launch state (FW-D17)

| CTO | Session | Lanes |
|---|---|---|
| CTO-RESOLVER | `session_013kCcgMvqKMVk33q725REEE` | S-MYPY (receipt lane, builder-2; auditor-1 repeats) |
| CTO-SDK | `session_013kCcgPVyPjH3QzG9YESiM2` | T-PROBE D23 repeat (`session_013kCcgKtytLk55zDhwmEiVd`); SDK-REL-2 BLOCKED |
| CTO-CORE | `session_013kCcgKNmScTeBK6B9T9fpE` | ADV-DIGEST; central-nightly feedback trigger |
| CTO-LSP | `session_013kCcgLFD3sSi5gTaHbgoqb` | E2E-EDITOR-SDK (B05, B07) and its D23 repeat |
| CTO-INTELLIGENCE | `session_013kCcgLxwHvrX3mAn3bjmbY` | FW-D8 qualification; nightly trigger with Core; INT-LISTENER-REPIN repeats |

## Blockers

- **I-READBACK:** 2026-12-08T21:44Z from the operator's Mac, `ssh c1` exit 255 (port 22 timed out) and
  ICMP 0 received to `46.62.243.82`. All readback items UNKNOWN. Deferred to the operator (2026-12-09).
- **SDK-REL-2:** l9-ci-sdk tags are only v1.0.0 (`f546f122`) and v0.1.0; Assurance trusts `>=2.0.0 <3.0.0`.
  Needs an SDK-owner v2.0.0 release or an Assurance-owner range correction; agents may not cut releases.
- **CORE-DEEP-ADMIT** (D21) and **CORE-ATTEST** (org admin, D27=B): unchanged.
- **Central-nightly feedback trigger:** no listener invokes resolver-feedback on a central-nightly failure
  (FW-D7 residual), now with CTO-CORE and CTO-INTELLIGENCE.
- E01, E02, E09, E10 and V01–V05 remain IMPLEMENTED_NOT_RUN on a real run.
