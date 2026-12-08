# Reconciliation 2026-12-08 — amendment A3 (Master CTO, verification-flywheel mandate)

Amendment A3 continues revision 4. It changes no decision. D18 (one writer per surface), D19 (Core must
not ripple), D23 (acceptance stays NOT_RUN until independently repeated) and D24 (no merge authority)
stand unchanged. Every acceptance id, every sibling campaign's ownership and all earlier evidence are
preserved. Nothing in this file is acceptance evidence (D23). It re-states lane, ownership and authority
state only.

Master CTO session `session_013kCcgPMGXCB33EN7knn6gb` (`/lcto` ACTIVE). Every SHA below is a REST read of
`repos/Quantum-L9/<repo>/commits/main` or `/pulls/<n>` taken at 2026-12-08T14:17Z.

## Authority projection currentness (FW-D4)

The admitted projection revision and the current Foundation `main` differ. That difference is not taken
as invalid. Currentness was read through the native mode mechanism (`cto_mode.py status`):
`ADMITTED_AND_CURRENT`, `current_at_authority_main: true` at authority main `0203266d`, bundle
`acbd296b`, admitted revision `f8e44d1`, integrated `true`. The eight `/lcto` projections are
ADMITTED_AND_CURRENT at `.github@acbd296b`: technical-coordination@1, architecture@1,
governance@1, evidence-provenance@1, contracts-conformance@2, capabilities-dependencies@1,
identity-attribution@1 and strategic-value@1.

## Main heads

| Repository | main | Change since A2 (2026-12-05) |
|---|---|---|
| .github | `0203266d336ec8a1b4fa89374f87d16fec74eecc` | Foundation lanes #333–#337 open (below) |
| Cursor-Governance | `b973fb05ce6e064b94095c7da61dce6d02de8c4e` | #1647 AUD-PATCH-ROUTE merged `ed337187`; #1650 REUSE-ATTRIB merged `426cd3d4`; P0 issue #1667 opened (below) |
| l9-ci-core | `2ec625781a3f652cca2770526b1c68a772b79d04` | #420 merged `092b5dc3` (2026-12-07, carries #428 CORE-SHADOW); #444 merged `2e24ffcb`; #449 Analyze receipt merged `2ec62578` |
| l9-assurance | `42fd8d578601b1517d6449ad565f3ba4a336f321` | unchanged |
| l9-ci-sdk | `342f80b547eb228b394cb70464d34ac0897ec2bc` | no open PRs |
| l9-ci-debt-resolver | `77552d3847ae4069eda1381acfce25319fdbe880` | #90 RES-ACQ-WITNESS open (below) |
| l9-ci-debt-intelligence | `31a8da77e98926837f8e96258891038b92110779` | #126 INT-EMIT merged (2026-12-05) |
| l9-ci-debt-lsp | `a8cd17b2571650ca43a714549dbc2ef6938a3137` | #100 and #101 open (below) |
| l9-graphiti-memory | `b3d8e1cbf94d1128c0c800c60a4593192ed66e0b` | issue #269 and PR #295 open |
| l9-conformance | `42dcd69a109ad1d5ad44605fb225cff70a13f74c` | unchanged (= CONF-G1 #12) |

## Lane-state deltas against A2

- **INT-EMIT:** IN_PROGRESS → MERGED (Intelligence #126 `31a8da77`, head `ad64fee7`). K01, K02 and K08 now wait only on I-READBACK and downstream consumption.
- **CORE-SHADOW:** BLOCKED (on #420) → MERGED. #428 merged into #420's branch at `67c07582`; #420 merged to Core main at `092b5dc3`. The post-merge witness for S02/S09 is NOT_RUN.
- **Core Analyze receipt (#449, `2ec62578`):** the producer exists. Consumer verification and reconciliation with Foundation #333 are NOT_RUN.

## Existing PRs reconciled, not restarted (FW-D4)

| PR | Head | Writer | Disposition |
|---|---|---|---|
| l9-ci-core #452, #454, #455, #456 | `4b743d6e`, `24d32402`, `d3e9ea2b`, `47972df3` | `session_01X2K62JuuE1hf91oxUojJ9P` (commit trailer; not reachable from the master's host) | D18: that writer keeps them. CTO-CORE coordinates and never takes over. #454 (Core pin advance `f750d4b` → `2ec6257`) is checked against D19 before any lane depends on it. |
| l9-ci-debt-lsp #101 | `d8cfb692` | UNKNOWN session (`claude/lsp-semgrep-ref`) | Seam 7 (`semgrep_reference` consumption through the SDK). CTO-LSP first reconciles the owner. Its work is continued, never re-done. |
| l9-ci-debt-lsp #100 | `ce330d63` | UNKNOWN session (`agent/claude-code/lsp-mypy-counts`) | CTO-LSP reconciles the owner. |
| .github #333 / #334 / #335 / #336 / #337 | `4e81ab0a` / `cbe4a602` / `0277e104` / `3584c76c` / `c426710f` | Foundation CTO (`agent/fnd-*`) | Foundation mutation and merge stay operator-owned. The master coordinates only. |
| l9-ci-debt-resolver #90 | `30d28ab3` | CTO-RESOLVER's coding agent | Evidence-only RES-ACQ-WITNESS (Core run 47301120016, job 144932703045). CI complete with no failed suites. No merge under D24. |
| Cursor-Governance #1649, #1658–#1660, #1662–#1664 | — | conformance-auditor and CTO-protocol writers | CTO-GOVERNANCE avoids those paths. #1661 is an open issue, not a PR (`GET pulls/1661` returns 404), so it is not in this table. |

## Operator decisions recorded 2026-12-08 (master ledger `FW-*`)

- **FW-D1 (A, discovery first):** qualify the existing Intelligence ingress (`feedback.quantumaipartners.com`). Do not commission a new one. The historical `l9-intelligence serve-feedback-ingress` + `/srv/l9-intelligence/corpus` binding is UNVERIFIED. CTO-INTELLIGENCE does read-only discovery through existing authorized access, never reads a secret value, then runs I-READBACK. Missing access returns the exact missing prerequisite. A test instance never closes hosted persistence. No new infrastructure, spending, replacement or restart.
- **FW-D2 (labelled FW-D2G in the ledger), governance launch enforcement:** P0 to the Cursor-Governance protocol owner (below). Launch-path expansion is held until enforcement evidence exists.
- **FW-D3, task-delivery reliability:** reconcile created / task delivered / acknowledged / role registered / operationally ready from session state and transcripts before any retry. No duplicate assignment and no new messaging service.
- **FW-D4, continuity:** this amendment.

## Launch path: canary and enforcement finding

- **Canary:** CTO-RESOLVER `session_013kCcgMvqKMVk33q725REEE` (child of the master) launched one coding agent, `session_013kCcgLRwDbjGUpaLpGV9Sv`, nested under itself. The child's CTO-STATUS at 2026-12-08T14:11:10Z carries `coding_agent_mode` ACTIVE (ADMITTED_AND_CURRENT, bundle `acbd296b0714`, no blockers). CTO-RESOLVER reported `canary-active` at 14:14:53Z. That proves the launch mechanics only. Enforcement is next.
- **Enforcement (P0 [Cursor-Governance#1667](https://github.com/Quantum-L9/Cursor-Governance/issues/1667)):** on the master's host, PreToolUse `swarm_role_gate_wrap.py` (timeout 5 s) was killed (`outcome: killed`, exit 143) on `create_session` (`toolu_013FnJtQ5Wwjk59SpSuuEFE5`, 4991 ms) and on `send_message` with `CTO ASSIGN` (`toolu_013LMjM38HM2nLmui4JTuVB1`, 4996 ms). Both tools executed. Cause: `swarm_role_gate.read_hold()` makes sequential REST reads per campaign repository, each bounded only at 60 s. Measured at 8.78 s with nine repositories. The gate fails open whenever it outlives the host timeout.
- **Hold:** no further subordinate-CTO launch until #1667 carries the negative controls listed there. CTO-RESOLVER acknowledged at 14:17:06Z and holds its pool at 3 sessions (canary-1, builder-2, auditor-1), all launched before the hold reached it. Independently authorized work continues.
- **Delivery (FW-D3), reconciled from session state and transcripts:** for CTO-RESOLVER itself, the `create_session` initial prompt did not arrive. The brief was delivered once by `send_message` `[M-1]`, with no duplicate session. For its coding agent `session_013kCcgLRwDbjGUpaLpGV9Sv` (reported by CTO-RESOLVER from its own transcript):
  - created 14:00:36.64Z;
  - task delivered: the initial prompt arrived with no resend (exact time UNKNOWN, no later than 14:01:44.66Z);
  - role registered: register-child at 14:01:54Z and `coding_agent_mode on` at 14:02:01Z;
  - acknowledged: first CTO-STATUS at 14:08:50Z, without the mode JSON;
  - operationally ready under the protocol (first CTO-STATUS with mode ACTIVE): 14:11:10Z.

  The initial-prompt drop is therefore intermittent, not systematic. 1 of 2 launches observed dropped it.
- **Gate on the reporting CTO's host:** all 5 of its gate records completed (exit 0, outcome exit), 241 ms without `campaign.json` and 1377–1539 ms with one repository, including 3 launches. Latency scales with the number of campaign repositories; see the #1667 comment.

## Operator decisions FW-D5 to FW-D10 (2026-12-08, ledger)

FW-D5 is merge authorization for CG #1668 and Resolver #90 only. It is ledgered as FW-D5M, because the earlier
FW-D5 holds the Cursor-Governance PR scope rule. FW-D6 sets the P0 enforcement requirements, now on
#1667. FW-D7 is the Resolver identity correction, FW-D8 consumer-first schema compatibility, FW-D9 independent
work under the launch hold. FW-D10: touch only PRs this swarm opened, in every repository; every other PR,
including another in-flight campaign's, is read-only. #90's briefs and verdicts are preserved in
[RES-ACQ-WITNESS-BRIEFS-2026-12-08.md](RES-ACQ-WITNESS-BRIEFS-2026-12-08.md).

## FW-D1 ingress discovery (read-only; no secret value read)

- **DNS:** `feedback.quantumaipartners.com` resolves to `46.62.243.82`, the C1 host. That shows only where the
  name points; which process serves it is UNKNOWN. From the agent sandbox HTTPS reset at the egress proxy, so
  reachability from here is UNKNOWN. Resolver listener runs reached `/api/v1/events` with a 201
  (DISCOVERY-2026-12-03 line 58; Intelligence run 47451744017). A 201 is admission, not storage.
- **Deployment records:** none name the ingress host, unit or container, port, reverse-proxy site or
  storage root.
  - l9-ci-debt-intelligence `main`: no deploy/, unit, Caddy, nginx or compose file, and no `.l9/deployment.yaml`.
  - l9-deploy at `cb40977d`: one mention of l9-ci-debt-intelligence, in an issue template. Its Caddy templates
    are generic `{{ hostname }} → {{ upstream }}`, and no site for `feedback.` is declared.
  - L9_Original_Repo `deploy/c1/C1-DNS-CONFIGURATION.md`: no `feedback` entry.
  - Org code search: `l9-intelligence/corpus` has 0 hits.
- **Code-defined behavior (not deployment facts):** `l9-intelligence serve-feedback-ingress --storage-root <dir>`
  with defaults `--host 127.0.0.1` and `--port 8080`. `--storage-root` is required and has no default. TLS
  termination is required in front. The token comes from env `L9_INTELLIGENCE_INGRESS_TOKEN` (name only).
  The historical `/srv/l9-intelligence/corpus` stays UNVERIFIED.
- **Missing prerequisite (exact):** read-only shell on C1. It is needed to read the listening process and its
  `--storage-root`, the systemd unit or container, and the Caddy site for `feedback.`, and then to run
  I-READBACK (`l9-intelligence verify-store`, ledger and record lookup). That access exists only on the
  operator's workstation (`ssh c1`), and the C1 protection rule requires the operator's explicit approval even
  for read-only commands. I01–I03 stay BLOCKED.

## Stale advisory claim on `.github/workflows/resolver-feedback.yml` (FW-D9)

CTO-RESOLVER checked over read-only REST at about 14:36Z. #85 merged at `fbad1941`. None of the 11 open PRs touches
the file. None of the 14 non-main branches carries it in its diff. Main changed it last in #86 and #88, both
merged. The only other registry claim is CI-CONSTELLATION-V4-A1 / RES-FEEDBACK (`session_017xwbxy1rCKHi1faryYJ1wy`,
planned, no PR). get_session for that session returns not found. No competing writer is found. Under the
registry's own rules only that claim's owner can release it, or the owner's renamed campaign can supersede it,
so it stays as written. Advisory only, it is recorded here as stale by evidence, and RES-SINK-LOOKUP may write
the path.
