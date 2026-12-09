# FACTORY-RELIABILITY-01 — observed final state (2026-12-09)

Observed state only, written at the operator-requested wind-down (master STEP 2), by the
FINDINGS-STATE lane (session_0144YsS46vrUWiC4pvyampAd). No plans and no new items. Open-PR
heads, checks, verdicts and queue state were read over REST at 2026-12-09T03:41Z; anything read
later may differ. The findings inventory is `findings.yaml`; the campaign snapshot is
`state/campaign.json`.

## Open pull requests (Quantum-L9/Cursor-Governance)

Verdict is the latest `AUDIT PASS`/`AUDIT FAIL` comment on the PR and the head it names.
Queue is the latest merge-queue timeline event (none = never enqueued or no event recorded).

| PR | Lane | Head | Base | Checks | Verdict | Queue | Title |
|---|---|---|---|---|---|---|---|
| #1601 | — | `9f1a23ae` | `main` | failure 1, skipped 3, success 19; red: Exact-head memory lifecycle proof | none posted | none | chore(deps): bump the actions-minor-patch group with 3 updates |
| #1602 | — | `0192674f` | `main` | failure 1, skipped 3, success 19; red: Exact-head memory lifecycle proof | none posted | none | chore(deps): bump Quantum-L9/Cursor-Governance/.github/workflows/codeql-reusable.yml from  |
| #1603 | — | `6729bedd` | `main` | failure 2, skipped 3, success 18; red: Exact-head memory lifecycle proof, pip-audit | none posted | none | chore(deps): bump the python-minor-patch group with 5 updates |
| #1608 | — | `3ac557e0` | `main` | failure 1, skipped 1, success 21; red: Lint and Type Check | none posted | none | Land the local docs worktree on a branch. |
| #1614 | — | `8b5241c7` | `main` | skipped 1, success 22 | none posted | none | docs(campaigns): 12-09-26 campaign packs for l9-ci-core, l9-ci-sdk, l9-meta-injector, l9-c |
| #1676 | — | `f4158708` | `main` | cancelled 1, skipped 2, success 23; red: pr / body | none posted | none | Add a fail-closed n8n draft so the L9 Feedback pack can execute without publishing. |
| #1681 | PROTO-SWARM | `526f209e` | `main` | failure 1, skipped 1, success 21; red: Analyze (central Core) | FAIL at d5c2b818, not the live head | none | feat(cto-protocol): wake pulse, master sweep and keep-busy rules (PROTO-PERSIST item o) |
| #1685 | AUDITOR-CONVERGE | `6f1e5bf2` | `main` | skipped 1, success 22 | FAIL at live head | none | AUD-FRICTION: fresh-clone guardrail, strict verdict grammar named, explicit stack-base CI, |
| #1690 | PROTO-SWARM | `84d92a00` | `main` | skipped 1, success 22 | FAIL at 8fbabf7c, not the live head | none | [M-111] MERGE-INSTRUCTION-PARSE: operator merge lists bind every named PR; unbound PRs are |
| #1696 | AUDITOR-CONVERGE | `b6982458` | `agent/claude-code/AUD-FRICTION` | failure 1, skipped 1, success 9; red: Test Suite | none posted | none | AUD-FRICTION F6 (stacked on #1685): ready-check refuses a PR whose base is not the default |
| #1708 | AUDITOR-CONVERGE | `e045b154` | `main` | skipped 1, success 22 | FAIL at d2172f44, not the live head | none | fix(auditor-attest): prove the auditor's parent is a commissioned CTO (CG#1623) |
| #1714 | SWARM-LAUNCH | `d150fc21` | `main` | skipped 1, success 22 | none posted | none | docs(lcto-pec): LCTO-PEC-AUDITOR-LAUNCH-R lane spec (stacked on #1695) |
| #1720 | PEC-CONVERGE | `8e6e01f7` | `main` | skipped 1, success 22 | none posted | none | docs(campaign): lane spec PEC-CONVERGE (stacked on #1717) |
| #1724 | AUDITOR-CONVERGE | `c8ef9a2b` | `agent/claude-code/AUDITOR-ATTEST` | failure 1, skipped 1, success 9; red: Test Suite | FAIL at 3cf66f63, not the live head | none | feat(cto-mode): auditor commission parent-event step (FR-M1, CG#1623; stacked on #1708) |
| #1728 | PROTO-SWARM | `7b85e2a9` | `agent/claude-code/MERGE-INSTRUCTION-PARSE` | failure 1, skipped 1, success 9; red: Test Suite | none posted | none | PROTO-SWARM: refuse a merge list with a non-PR entry whole; tick voids stale ready lines |
| #1733 | AUDITOR-CONVERGE | `639787b5` | `main` | cancelled 1, failure 1, skipped 3, success 24; red: pr / body, Analyze (central Core) | PASS at 4d97b337, not the live head | none | fix(cto-grants): portable validator, --auditor-entry, --verify-briefs bound to committed a |
| #1736 | GATE-EFFECT | `6e54b969` | `main` | cancelled 1, failure 1, skipped 2, success 22; red: pr / body, Analyze (central Core) | FAIL at f65350ca, not the live head | none | fix(gates): judge effect, not command text (GATE-EFFECT) |
| #1740 | GATE-EFFECT | `447b996d` | `agent/claude-code/GATE-EFFECT` | cancelled 1, failure 1, skipped 2, success 10; red: pr / body, Test Suite | none posted | none | fix(gates): auditor sections, merged-branch delete, variable commands (GATE-EFFECT-2) |
| #1742 | — | `11c92bc7` | `main` | cancelled 1, skipped 2, success 23; red: pr / body | PASS at live head | none | docs(campaign): CI convergence v4 amendment A4 — 2026-12-09 |
| #1743 | GATE-EFFECT | `4884fa14` | `main` | cancelled 1, failure 1, skipped 2, success 22; red: pr / body, Analyze (central Core) | FAIL at 0f47dca2, not the live head | none | fix(footprint): admit CTO-granted lane remediation (FR-M2) |
| #1744 | — | `76558dee` | `main` | cancelled 1, skipped 2, success 23; red: pr / body | PASS at live head | none | docs(campaign): CORE-FEEDBACK-TRIGGER receipt — option A verification (FW-D7) |
| #1746 | — | `90cb4e25` | `agent/master-cto/campaign-v4-a4` | failure 1, skipped 1, success 9; red: Test Suite | FAIL at live head | none | docs(campaign): regenerate v4 lane renders for amendment A4 |
| #1747 | AUDITOR-CONVERGE | `e9fcb113` | `main` | skipped 1, success 22 | none posted | none | docs(campaign): AUDITOR-CONVERGE launch brief, verbatim (CTO DIRECTIVE W6) |
| #1748 | GATE-EFFECT | `c0b7f2f1` | `agent/claude-code/GATE-EFFECT` | failure 1, skipped 1, success 9; red: Test Suite | none posted | none | docs(campaign): commit the GATE-EFFECT launch brief verbatim (W6) |
| #1757 | — | `0f67cbc9` | `main` | skipped 1, success 22 | PASS at live head | none | docs(campaign-v4): land D23 T-PROBE independent repeat receipt (A3) |
| #1758 | — | `843b6f37` | `main` | failure 1, skipped 1, success 21; red: Biome | none posted | none | docs(end-session): CTO-COMPILER briefs and handover for session_013kCcgNLTd6NHTiHvCT2To6 |
| #1760 | — | `820b4234` | `main` | skipped 1, success 22 | PASS at live head | none | docs(campaign): ADV-DIGEST advisory digest receipt on nightly-sink run 48023458856 |
| #1764 | PEC-CONVERGE | `5ddf5f4a` | `main` | skipped 1, success 22 | FAIL at live head | none | STACKPROOF-FIX: land the auditor criteria for #1716 (negated without/nor is use) + PEC-CON |
| #1775 | PEC-CONVERGE | `97a04895` | `main` | in_progress 1, skipped 1, success 21 | FAIL at 666dd0c9, not the live head | none | fix(pec): a prohibition continued by nor stays a prohibition (audit #1764 F1; stacked on # |
| #1781 | — | `f229169b` | `main` | skipped 1, success 22 | none posted | none | docs(campaign): publish E2E-EDITOR-SDK run 3 and run 4 receipts |
| #1782 | PE-HARDEN | `282af030` | `main` | in_progress 1, skipped 1, success 21 | none posted | none | fix(pec): bind verification to the committed candidate; refuse empty, duplicate or unprove |
| #1791 | — | `cc45dee2` | `main` | in_progress 1, skipped 1, success 21 | none posted | none | MEM-G6: hook envelopes admit no operation the memory server forbids (distill, phase_lock) |
| #1792 | FINDINGS-STATE | `78af871c` | `main` | skipped 1, success 22 | none posted | none | docs(campaign): FACTORY-RELIABILITY-01 lane specs (PEC-CONVERGE, PROTO-SWARM) and post-#17 |

## Lanes and builder sessions

Sessions and brief digests are from `state/campaign.json`. A builder session's live state is
not observable from this lane; the column records its published PRs as observed above and
under Merged.

| Lane | Session | Brief sha256 (prefix) | Observed PRs |
|---|---|---|---|
| AUDITOR | session_0144YsS4PAADzHenhW2ybtKn | a70703887de0 | open: none open |
| PE-HARDEN | session_0144YsS5GX5ZMcW7maT8zvn3 | 38350ffeab62 | open: #1782 |
| PE-COMPILER | session_0144YsS4yWtAckPGqcHQEDna | 8846f6e527a8 | open: none open |
| PEC-CONVERGE | session_0144YsS3b3zawRJfUPiahToE | 6ec99d343475 | open: #1720, #1764, #1775 |
| SWARM-LAUNCH | session_0144YsS5SY5cZHThM6f6RoD2 | ca06137942b4 | open: #1714 |
| AUDITOR-CONVERGE | session_0144YsS2SXWHSkH6Yq6kGW8y | 3402121f3981 | open: #1685, #1696, #1708, #1724, #1733, #1747 |
| CI-MAIN | session_0144YsS2YujEATX363TrvXF5 | 104c2e71486b | open: none open |
| GATE-EFFECT | session_0144YsS1rSezHBXvhJRKD1Lf | 17026f54c7a7 | open: #1736, #1740, #1743, #1748 |
| VAULT-ACCESS | session_0144YsS4JUdTQKEgtZWBaScA | 10797a7e430f | open: none open |
| FINDINGS-STATE | session_0144YsS46vrUWiC4pvyampAd | 2bd79d5e0cb4 | open: #1792 |
| PROTO-SWARM | session_0144YsS3ZzVgmfWWsb51Hvn5 | 9093562850e8 | open: #1681, #1690, #1728 |

## Blockers (as recorded at wind-down)

Listed by the master in the wind-down directive; recorded here unchanged.

- FR-M11: grant schema mismatch.
- GATE-EFFECT: parked commit `8359b52a0`.
- #1736 / #1740: seven bypasses.
- #1743 F3: pushurl.
- #1775 F2.

## Handoffs and unfinished work (FINDINGS-STATE)

- #1792 (`agent/claude-code/FR-LANE-SPECS`): lane specs PEC-CONVERGE and PROTO-SWARM plus the
  findings recorded after #1725 froze (FR-008, FR-179, FR-103 fixed-verified; FR-134, FR-140
  invalid-superseded; FR-180, FR-181, FR-182). Open; see the table for its checks and verdict.
- GATE-EFFECT's lane spec is not on main: #1736 and #1740 add different versions of
  `lanes/GATE-EFFECT.md` (blobs `92f302fe` and `160e4a82`).
- PE-HARDEN's lane spec was on no remote branch when this lane looked; branch
  `agent/builder-pe/pe-harden` (#1782) now exists.
- `findings.yaml` was rendered from a generator held in this session's scratch space; it is
  not committed. The committed `findings.yaml` is the record; later edits are made to it directly.

## Merged pull requests this campaign

PRs merged into `main` from 2026-12-08T23:00Z (this lane's start) to the read time above.

| PR | Merge commit | Merged at | Title |
|---|---|---|---|
| #1684 | `3b731191` | 2026-12-08T23:02:27Z | fix(swarm-gate): decide inside the hook budget, fail closed on a slow hold read (#1667) |
| #1713 | `57ddc309` | 2026-12-08T23:09:06Z | fix(merge-policy): collect literal node --test files from the repo-test-fast recipe (CG-MP |
| #1694 | `63c3efa6` | 2026-12-09T00:00:07Z | PEC container targets (meta, topology, state, compiler, EIE, CEG); TARGET passthrough with |
| #1718 | `96bfccbc` | 2026-12-09T00:01:43Z | fix(merge-policy): scope the node audit-test disabled scan to the PR's change (CG-MP2) |
| #1709 | `d999f5b5` | 2026-12-09T00:02:00Z | docs(end-session): ci-core-analyze-01 sub-CTO handoff under operator halt [M-163] |
| #1716 | `3c7229c3` | 2026-12-09T00:42:22Z | fix(pec): stack-proof ignores prohibitions; docker and neo4j docs records (PEC-STACK-PROOF |
| #1731 | `a35a2b6c` | 2026-12-09T00:47:27Z | test(cto-campaign): ready-check voids an AUDIT PASS at any head but the live one (AUDITOR- |
| #1723 | `377bada8` | 2026-12-09T00:47:50Z | fix(ci): identity refresh judges staleness with project_canonical_identity.py --check (CI- |
| #1738 | `ea56d4a3` | 2026-12-09T00:49:27Z | docs(end-session): M5 sub-CTO end-session briefs (wb-c11-sce-gdr-02) |
| #1722 | `88d69d06` | 2026-12-09T00:51:22Z | fix(session-role): narrow the ccr record so mypy reports no errors (CI-MAIN) |
| #1719 | `5004edd4` | 2026-12-09T00:53:09Z | fix(pe): reject gate-refused validation commands at campaign compile |
| #1697 | `df2451b2` | 2026-12-09T00:53:09Z | fix(tests): keep root pytest from leaving bytecode in skill packs (NIGHTLY-FIX) |
| #1717 | `703a991a` | 2026-12-09T00:53:26Z | fix(pec): host CPU floor measures /proc/stat idle and re-measures before refusing |
| #1692 | `83649329` | 2026-12-09T00:53:26Z | fix(binding-gate): the swarm gate's hold cache is a protected store ([M-80] D7) |
| #1711 | `463d7896` | 2026-12-09T00:59:27Z | docs(handoff): SCE-REL CTO-COMPILER handoff at operator halt |
| #1715 | `6feda55c` | 2026-12-09T00:59:27Z | docs(campaign): lane spec PEC-TARGETS-R |
| #1704 | `360fa15e` | 2026-12-09T00:59:27Z | docs(end-session): briefs for swarm coding agent session_01X2K62JfrP4k9HwjLjw1EBH |
| #1710 | `7742cc04` | 2026-12-09T01:03:41Z | docs(handoffs): master CTO + Foundation end-session handoffs (stacked on #1709, single han |
| #1737 | `ddc4dcb2` | 2026-12-09T01:19:39Z | fix(cto-reparent): record the operator's reparent prompt; only it clears CTO REPARENT |
| #1726 | `b0919779` | 2026-12-09T01:19:39Z | fix(swarm-launch): launch-spec seeds the brief as create_session.prompt; swarm gate decide |
| #1730 | `ca00875d` | 2026-12-09T01:19:39Z | fix(pe): base_ref has one grammar on both sides; compiler keeps bulleted/dotfile paths and |
| #1739 | `b0fff163` | 2026-12-09T01:55:56Z | fix(pec): resolve the stack base on the host, pass it into the container (PE-STACK-BASE-HO |
| #1734 | `142b3dc0` | 2026-12-09T01:55:56Z | fix(cto-campaign): liveness reads real host rows; reports NEVER-STARTED children (stacked  |
| #1721 | `07b1020b` | 2026-12-09T01:55:56Z | fix(ci): collect tests/governance whole in the required test-fast selection (CI-MAIN) |
| #1691 | `2366374a` | 2026-12-09T01:55:56Z | PEC-GENERATORS-2 [M-118]: admit pip cache residue; a refused generator run restores the wo |
| #1756 | `3419103e` | 2026-12-09T01:57:42Z | docs(campaign): FACTORY-RELIABILITY-01 cto-grants.json registers the pool auditor |
| #1749 | `a08b2118` | 2026-12-09T02:13:16Z | VAULT-ACCESS (FACTORY-RELIABILITY-01): three-fact secrets doctrine, vault_http to capabili |
| #1741 | `0e53acd3` | 2026-12-09T02:13:16Z | fix(pe): markdown route keeps generators, budgets and Verification; pec-fill proves open-P |
| #1695 | `1d3ebfca` | 2026-12-09T02:23:56Z | fix(lcto-pec): admit a sub-CTO's one auditor launch (ONE AUDITOR PER CTO) |
| #1759 | `cd29d57b` | 2026-12-09T02:40:32Z | docs(campaign): FACTORY-RELIABILITY-01 auditor's commissioned launch brief (stacked on #17 |
| #1732 | `3cb8a8b1` | 2026-12-09T03:28:12Z | MP2-FIX: refuse PR code applying a base-declared node:test disabling option |
| #1774 | `17c8332d` | 2026-12-09T03:28:12Z | fix(ci): collect tests/ops/secrets in the required test-fast selection (MAIN RED) |
| #1773 | `8b37b511` | 2026-12-09T03:28:12Z | docs(memory-12-07-26): seed MEM-G6 grant, Memory auditor, lane spec and auditor brief |
| #1772 | `1995dbef` | 2026-12-09T03:28:12Z | MP2-FIX (stacked on #1732): auditor tests for F1-F3, F3 spread fix, lane brief |
| #1771 | `9db9bbef` | 2026-12-09T03:28:12Z | test(binary-lock): the bare-PATH fixture survives a dangling /usr/bin link (CI-MAIN F1, st |
| #1727 | `27e01337` | 2026-12-09T03:28:13Z | fix(tests): binary-lock security-gate test survives a dangling /usr/bin link (CI-MAIN) |
| #1725 | `1ee1c9d1` | 2026-12-09T03:35:19Z | docs(findings-state): FACTORY-RELIABILITY-01 findings inventory, lane index and schema tes |
| #1712 | `2836b4a6` | 2026-12-09T03:35:19Z | PEC-GENERATORS-3 [M-141]: generators in the target's exec_env, generator-output pins attri |
