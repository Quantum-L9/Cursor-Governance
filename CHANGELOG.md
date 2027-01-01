# Changelog

All notable changes to this repo are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Entries before this
file existed (2026-07-19) are not reconstructed — see `git log` for that
history instead of trusting a backfilled entry here.

## [Unreleased]

### Changed
- `make release DRY_RUN=1` stops before its first phase, and names the repair, when the
  checkout's local `main` is not the `main` on GitHub or the head does not contain it.
- A halt that arrives while the campaign runner prepares several tasks leaves the prepared ones as
  they are: they keep lease, grant and attempt count, and go on after `pec resume`.
- The State client check is skipped, and says so, on a Dependabot pull request without the
  credential. A failed wheel download names the HTTP status, the requests left and their reset.
- The mediated-write tests build their campaign once and give each test a fresh copy: 30 seconds
  instead of 95, with the same 63 tests.

## [5.3.0] - 2027-01-01

Agents can ask L9's own graph what provides or uses a repository before they change it. Root
governance runs with or without Program Execution installed. The architect and auditor modes bind
the current admitted domains.

### Added
- **Questions to L9's graph** (`ops/autonomy/topology_ceg.py`): `ask` names the repositories that
  provide a capability, `dependents` names what refers to a repository, with file, line and
  revision (#2459, #2460). Each answer says what it covers (#2473) and whether a fact is
  confirmed, unconfirmed or retired (#2502). An empty answer is `NOT_OBSERVED`, never "none".
  Sending evidence to the graph is a dry run unless `--live` is given (#2426). With
  `--reconcile`, `feed` and `send` also withdraw what earlier runs left there (#2527).
  `verify --emit-outcomes`, and `feed` after a live send, also record which providers were named
  rightly or wrongly, so that the graph can learn from it. The result of the
  check stays the same (#2542).
- Agents are told to ask the graph before they change a shared component, and each read is
  counted (#2466, #2479). The check for existing solutions before new code is asked once for
  each area of a repository, not once for each session, and can refuse a step until it is
  done (#2486).
- The always-loaded rule on graph layers says which organization read answers which question,
  and where its answers end (#2501).
- **The governance server reports its request counts at `/metrics`**, in the names every
  constellation node uses (#2514). Only the runtime network can read them; the public address
  answers 404. constellation-node-sdk is 1.4.1 (#2535).
- Every CTO check-in lists Command Center's next actions for its campaign (#2511). The reconciler
  can take findings of the Enrichment Inference Engine as claims to check, never as proof
  (#2531).
- **Coding-agent mode joins the run that its gate checks**: `coding_agent_run.py`
  `begin | status | end` (#2419).
- **The PR audit and auditor mode bind the six domains of `pr-audit@2`**, all or none (#2458). An
  auditor's evidence bundle can be carried to a commit unchanged (#2464).
- A launched CTO starts with its registration command (#2494). The owning CTO can take a
  repository off its campaign (#2500).
- `skills/l9-architecture-expression` 1.7.0 reports accepted intent that nothing executes, follows
  a law to the witness that runs it, and qualifies a pack with the compiled packages it consumes
  (#2504, #2512). Before anything is written, `requirements` lists every field the selected
  compiler needs, with examples it has just confirmed and the questions that are still open, and
  `check-contract` judges one draft contract by itself (#2530).

### Changed
- **The global architect and architect mode use `gar@3`** (#2472). Listing a design's obligations
  (`/architect`, operation `obligations`, also over MCP) now needs the completed First-Order
  decision as the document `first_order_decision`, and the run-state check verifies the order
  (#2439).
- **Program Execution is an optional part.** Without it, root suites, make targets, hooks and CI
  run, and a command that needs it says in one line that it is not installed (#2485, #2490,
  #2491, #2493, #2495, #2499, #2503, #2506, #2510). With it installed the commands are
  unchanged. Its campaign roster lives only in its own policy (#2483).
- **`pec halt` stops a campaign from any shell, with no setting.** While a campaign is halted, no
  task is claimed or started, no grant is issued or resumed, and every action that a running task
  asks for is refused. `pec resume` lifts the halt and keeps its guard; a running task goes on
  with the same lease, grant and attempt count. Other campaigns and root sessions are not
  affected (#2539).
- A CTO may have two live auditors (#2488), and a pull request stays with the auditor that
  audited it before (#2498).
- A campaign closes only with its combined proof and a settled ledger (#2418).
- Green pull requests of `Quantum-L9/.github` enter its merge queue without a named instruction
  (#2465). The paths listed in `ops/config/dotgithub-owner-authorized-paths.json` need the
  operator's recorded instruction (#2467, CANONICAL_LAW 6.2.26).
- Agents push finished work without asking, one clean worktree for each pull request (#2437). The
  operator's words of approval are kept out of public pull requests (#2468).
- One general order of the operator can approve several releases and their safe rollbacks for at
  most 24 hours, and release records stand in one private place (#2534, CANONICAL_LAW 6.2.28).
- The projection bundles are bound at admitted Foundation releases up to v3.68.2 (#2430, #2442,
  #2471).
- The Planner sends the graph opaque keys, never the text of a Strategic Plan (#2450).
- New campaign authorizations leave out `max_files_changed`, `max_lines_changed`,
  `max_runtime_minutes`, `max_tool_failures`, `revoke_on_scope_drift` and
  `revoke_on_policy_conflict`. Older ones that have them stay valid, and what is allowed or
  refused does not change. Seven policy files of the Program Execution Controller say that they
  are descriptions; its code holds the rules (#2524).
- A tool name that the capability map does not hold is refused as `TOOL_UNMAPPED` (#2528).
- The autonomy, publication, merge and Controller texts say what the law and the gates do now
  (#2522, #2526, #2529).
- CI: the whole-tree type check is held to a committed ceiling (#2434, #2462, #2533). The nightly
  test run is Core's (#2425), `main` is scanned by CodeQL every night (#2440), and the projection
  bundles, the license report and the SBOM each take fewer jobs (#2429, #2433). Core is pinned at
  `a86b0154` (#2420, #2424, #2432, #2443, #2454, #2474).
- Dependencies: pyyaml 6.0.5, langgraph 1.3.5, playwright 1.66.1, boto3 1.45.6 and
  claude-agent-sdk 0.2.201 (#2453).

### Removed
- The command `autonomy/adapters/heartbeat_hook.py`, which nothing ran (#2525).

### Fixed
- `topology_query.py` keeps a repository that the newest runs skipped and marks it `STALE`
  (#2446), names the repositories it needs (#2427, #2436), and a repository that the graph holds
  is no longer called unknown (#2515).
- A session without the l9-state client is told the remedy and reads State as soon as the client
  is installed (#2455, #2509). Memory is asked about a campaign's work, not about its role line
  (#2451). The prompt hook no longer fails on its first prompt after a refresh (#2523).
- CTO campaigns: a launch can be accepted and a session archived over open work is reported
  (#2444), a broken ledger names a repair that works (#2441), a CTO can unarchive its own child
  (#2449), claims are read faster (#2438), and launched agents are no longer told to call a
  Memory tool they may not use (#2470). The check of who registered an auditor needs the full
  history and names the command that fetches it (#2496).
- **A growing campaign ledger stays under the size that State accepts** (#2541). Above 96 KiB,
  closed items and the older events of open items move to history records beside the ledger,
  and every reader gets the whole ledger back. **Upgrade note:** a session on an older version
  reads a moved ledger without its closed items and without those older events. Update every
  session that reads a campaign's ledger before its owner writes it with 5.3.0.
- `make pr` gives each issue a branch closes its own keyword, `Closes #12, closes #40`, and
  reads both forms from commit messages in any letter case (#2403). A squash-merged
  branch no longer counts as unpushed work (#2517).
- `skills/l9-architecture-expression` reads a native value as what its place declares (#2482).
- The CI-parity hook counts what it could not deliver and names what it did not analyze (#2431).
- The record of graph reads no longer counts a command that only names a graph reader in text
  (#2501).
- Tests: scoped selections collect Program Execution's tests (#2445), an interrupted fast run says
  what it did not prove (#2475), and no test leaves a git process behind (#2513).
- Hosted commands read the mode contracts faster (#2475).
- See `git log v5.2.1..v5.3.0` for every commit.

## [5.2.1] - 2026-12-27

### Fixed
- The released governance image records the commit it was built from. The release workflow never
  passed `SOURCE_REVISION`, so the 5.2.0 server answered `SOURCE_REVISION_UNKNOWN` and refused
  hosted commands (`/architect`, `/planner`) and hosted session starts.

## [5.2.0] - 2026-12-27

ChatGPT can run `/architect` and `/planner` themselves, through one mechanism that any later
command can use. 5.1.0 was never released, so this release carries both.

### Added
- **`governance_command`** (`environment/agents/adapters/manus/tools/command.py`): turns a slash
  command's own mode control on, checks it, and turns it off for one session. It serves the
  command, its contract, its skill and its admitted projections, and runs the validators the
  contract names. Mode state lives in private scratch per host and session.
- **`hosted_execution`** in `governance/architect-mode/MODE.yaml` and
  `governance/planner-mode/MODE.yaml`: what a host without a checkout may do, and what it cannot,
  with the reason. Adding a command is a contract change and no server change.
- ChatGPT is an intended host of planner mode. Admission of a Strategic Plan is not hosted.
- `governance_commands` says for a named host which commands it can run, and why not for the rest.

### Changed
- `governance_command` with `/architect` takes the place of 5.1.0's unreleased
  `governance_gar_runtime`, `governance_gar_view` and `governance_gar_check`.
- The governance container keeps the sealed projection verdict cache on its scratch volume, so a
  hosted command call no longer verifies every projection from the start.

### Fixed
- The generated decision index was stale for ADR-0065, which made the release suite refuse 5.1.0.

## [5.1.0] - 2026-12-26

The hosted governance server can serve ChatGPT through L9-Ops-MCP, and run GAR there.

### Added
- **ChatGPT is a governance host of its own** (`governance/host-bindings/chatgpt.yaml`), with its
  own actor, surface and session receipt. A receipt issued for another host is refused.
- **Named callers for the governance MCP** (`environment/agents/adapters/manus/callers.py`,
  `contracts/callers.v1.yaml`). The caller `l9-ops-mcp` has its own credential
  (`L9_GOVERNANCE_OPS_TOKEN`), one fixed host and 14 tools. It cannot refresh the authority
  checkout or name a workspace. The main credential is unchanged.
- **GAR over MCP**: `governance_gar_runtime` serves the pack in its own load order,
  `governance_gar_view` releases a bound view only when every projection GAR binds is current,
  and `governance_gar_check` runs the pack's own validators.
- `skills/l9-global-architect/scripts/validate_run_state.py`: evaluates the predicates GAR already
  declares for a terminal state. It adds no rule, and what it cannot read blocks.
- Every governance MCP result names the source commit and the authority revision.
- The GAR checks run against authority main, not the revision the image was built at.

## [5.0.0] - 2026-12-24

A major version because a skill was removed. It is also the first version that can
deploy to the rebuilt C2.

### Removed
- **Skill `l9-idea-execute`**, its route and its settings entries. The full note is
  under Unreleased below.

### Added
- The release skill reports whether a release runs on its host, and every deploy goes
  through that one skill (#2326).
- Skill `l9-architecture-expression` 1.3.2, with compiler-input qualification (#2325).

### Changed
- The operator's chat instruction naming a product and its host approves its release and
  deploy (CANONICAL_LAW 6.2.25, #2330).
- Only the merge that brings a version starts its release, and a trial builds that
  release (#2331).
- After a merge, CI runs only the checks the pull request did not pass on that tree
  (#2323). Types are checked for real and the nightly suite finishes (#2321).

### Fixed
- **The C2 deployment contract pins the rebuilt C2.** C2 was rebuilt on 2026-12-24 and
  has a new SSH host key. l9-deploy reads the contract from the released tag and refuses
  a host whose key differs, so no earlier version can deploy there.
- The C2 contract declares `docker: managed`, as l9-deploy ADR 0013 requires on C2, so
  this service can deploy to a rebuilt host that has no Docker yet.
- A safety gate that times out or crashes refuses the action instead of allowing it
  (#2332).
- The hosted memory hook principal holds only the five operations it calls (#2338).
- A CTO ledger held in State can authorise a launch and keeps every edit (#2329). The
  lifted auditor hold is recorded (#2327).
- An audit that posts its findings can report a pull request as ready (#2316).

## [4.0.2] - 2026-12-23

### Fixed
- **The C2 deployment contract declares its persistent-volume directory**
  (`/srv/l9/data/cursor-governance/scratch`) owned by uid/gid 10001, through
  l9-deploy's ADR-0014 host prerequisites. Docker had created it owned by root,
  so the v4.0.1 container exited 1 with "L9_CONTAINER_SCRATCH is not a writable
  directory" and the startup probe failed (l9-deploy Deploy Dispatch
  51056984557).

### Removed
- **The Command Center application, its two MCP tools, its page routes and its
  `command-center` volume** leave the governance service (#2319); the Command
  Center is its own hosted service, and agents read it there (#2314, #2317).
  Scratch is the deployment's only persistent volume.

### Changed
- The hosted Claude Code CI Debt LSP follows every defense-pack channel and
  reports what its pack flags (#2307, #2315, #2320); ci-debt-lsp binding 1.3.1
  (#2318). The release front door reports its own run's result (#2313).
- Retired legacy configuration, wiring, archives, the direct Graphiti provider
  residue and the capability broker (#2301, #2302, #2303, #2305, #2309, #2312).
- See `git log v4.0.1..v4.0.2` for every commit.

## [4.0.1] - 2026-12-22

### Fixed
- **The governance MCP image runs as numeric `USER 10001:10001`** (#2296), the
  uid its `useradd` creates. The C2 deploy of v4.0.0 (l9-deploy run
  51022289937) refused the named user `l9`, because a non-root deployment
  profile needs a uid it can verify. No other change since `v4.0.0`.

## [4.0.0] - 2026-12-21

Version `3.2.0` was prepared on 2026-12-18 but never tagged; the operator
ruled on 2026-12-21 that it ships as `4.0.0` and deploys to C2.

Changes since `v3.1.1` (546 merged PRs; triage in
`docs/campaigns/cg-consolidation-12-11/CG-RELEASE-READINESS.md`). It is the first
release Core's release engine cuts from `.l9/release.json`, and the first whose
governance MCP image deploys through l9-deploy, to C2 (`.l9/deployment.yaml`).

### Changed (consumer-facing)
- **Memory transport and write contract.** The Claude Code stdio Memory server
  and its signed-door provisioning are retired (#1293, #1314). Manus uses a
  hosted-native Memory connector with its own OAuth client and drives its
  memory lifecycle itself, as do Codex and Gemini (#1298, #1299, #1306). Agent
  writes follow contract v2: callers send no provenance tags, and the server
  stamps them (#1340). ChatGPT is admitted on the hosted door (#1498).
- **Memory pin follows the release deployed on C1** (#2020, #2024); memory is ON
  at SessionStart.
- **Merge and publish.** Fix-first: any pending or failing check blocks merge
  (#1645, #2042). CTO swarm children publish with `PR_REMEDIATE=1` (#2032). The
  Claude Code execution gate denies when it cannot decide within its deadline
  (#2015). The PR gate runs the workspace's Core phases before publishing (#2058).

### Added
- **CTO / swarm operating protocol:** CTO modes (`/lcto-pec`, master and
  sub-CTO), one PR per lane carrying spec and code, auditor lifecycle and
  attestation, decision ledger, claims registry with reclaim, a fresh worktree
  per lane (#1165, #1194, #1238, #1334, #1478, #1611, #1683, #1708, #1911,
  #2004, #2018).
- **l9-state consumer** for CTO campaign state and lane claims, behind
  `L9_CTO_STATE_BACKEND` (default off) (#2041, #2057).
- **Program Execution:** scope-disjoint parallel mutation, mediated writes,
  owner decisions with provenance, declared evidence refs, validation hardening
  (#1501, #1503, #1504, #1619, #1639, #1782, #1803).
- **Authority projections:** technical-coordination@2 and operating-plane@3
  bound at `.github` v3.56.0; bundles converged to v3.55.0 (#1850, #1916, #1960).
- **Release front door:** `make release` drives Core's release engine; this
  repository now declares itself in `.l9/release.json` (#1837).
- **Command center, hosted** (ADR-0061/0062 amendments, 2026-12-20), in the
  release container:
  - The hourly collector writes snapshots to a persistent volume. It is the
    only writer.
  - The dashboard is served on the MCP port behind the bearer token.
  - `command_center_status` and `command_center_read` refuse on a tokenless
    server.
  - Cursor and Claude Code reach the server through vault bridge
    `l9-governance`.
  - The `Dockerfile` pins every input, and the authority checkout follows the
    tree's own lock (#2214).

### Removed
- SonarCloud workflow and configuration (#1655); CI-parity on the PR path
  (#1434); the local CodeQL lane (#1423); the PEC operator-invocation gate
  (#1656); the end-session brief obligations (#2026); the retired L9-Memory
  connector tool prefix (#1914).

### Changed (CI ownership)
- Core owns test-fast and PR CodeQL (#1358); Cursor-Governance's CI-CLASS test
  roots are declared (#1631).

### Fixed
- Gate false positives and session-friction causes; 32 friction issues were
  closed against their fixing PRs in the CG-RELEASE-READINESS triage.

## [Unreleased]

### Fixed
- `make cc-read` and `make cc-status` reach every Command Center view and window. The client
  kept its own list, which refused `actions`, `work` and `health`, and defaulted to a window that
  is not the live one. The service now decides, and answers a wrong name with its own list.

### Changed
- Telemetry reaches three decisions through that read: an incident's triage, the hour after a
  release, and a `/lcto` sweep. It is evidence and authorizes nothing.
- **`l9-pr-remediation` 6.3.0: CI runs are never duplicated.** A pull request that is only
  behind keeps its head and its CI result. `stack_safe_merge.py`, `pr_board.py` and
  `catch_up.py` ask for an up-to-date head only where GitHub does: a strict ruleset that
  itself names a check. No local suite runs; `ops/autonomy/ci_receipts.py` says what CI
  already proved, Core's nightly full-suite receipt included.
- Audit state comes from the pull request's comments first and an audit file second. No
  comment and no file is `unaudited`: reported, not blocking. A hold covers only its own
  pull request.
- `UNSTABLE` with no check listed is a wait, not a red check. A board answer without
  telemetry carries every field, null where unread.

### Added
- `stack_safe_merge.py --batch <pr>@<head> ...` merges a set into a base without a merge
  queue, parents first, each through `--run`. It changes no branch, runs no test and
  starts no CI run. `pr_fleet.py plan` prints the call as `merge_commands`.

### Removed
- **Skill `l9-idea-execute` (18 files)**, its route and its settings entries.
  Software that an IdeaOS idea calls for now leaves through GAR,
  `l9-architecture-expression`, an independent review and the Semantic Compiler
  Engine (Quantum-L9/IdeaOS#21); nothing replaces the skill. `l9-plan` 4.5.0
  drops `idea_execute_binding`, which only this skill issued. `l9-repo-birth`
  3.0.0 drops it as a caller and follows the factory's current packager, which
  takes no IdeaOS, GAR, Plan or Program Execution history. GAR's decision record
  keeps its `idea_execute` block: that is the field's name, and IdeaOS fills it
  in. Recover any file with `git show 2cc08074:<path>`.
- **Eleven retired archive directories (571 files, 1.45 MB)**
  (CG-ARCHIVE-RETIREMENT-01): 13 skill packs under `skills/_archived/`, all of
  `commands/_archived/`, and the Suite-6 archives under `foundation/`,
  `environment/`, `telemetry/`, `rules/`, `workflows/`, `learning/failures/`,
  `ops/scripts/` and `skills/l9-audit-plans/scripts/`. This supersedes the
  earlier "corpus stays (TODO C2)" note for
  `foundation/security/_archived/`: those hash sidecars are deleted. Record
  and recovery revision: `reports/archive-retirement/retirement-receipt.json`.

### Fixed
- `l9-issue-remediation` 1.9.3: the handoff gate counts an issue with a verified
  architecture or contract hold as a leftover. It read the ownership class alone, so a
  finished run with a held source issue was refused its handoff to PR remediation.
- `l9-issue-remediation` 1.9.2: what its second repository run had to decide by hand.
  A tracker or bot-managed issue gets `Refs`, the run prints the lines a pull request
  carries, and the handoff gate refuses one that would close such an issue. The PR
  composer no longer turns an `Issue-Remediation-Cycle` trailer into a `Closes` line.
  `{repo}#n` names an issue in its own repository. An issue fixed earlier that nothing
  merged names is closed through the run's own pull request, from a fresh confirmation.
  `--checkout` replaces the undocumented `--todo-state`. A refused code-scanning listing
  is recorded once.
- `l9-issue-remediation` 1.9.1: closing and completion rules. `actions.json` is keyed by
  receipt row (issue, finding or unit) instead of by cluster, so files written for 1.9.0
  are refused by name. A commit without a pull request, and a merge that closed nothing,
  hold the run. `post_merge.py` takes `--actions` and closes only what the run recorded
  for that pull request. Both closing scripts share one guard.
- `l9-issue-remediation` 1.9.0: fifteen findings from its first repository run. A workflow
  defect is handed to `l9-pr-remediation` and answered with a receipt, each counted
  tracker finding has its own row, a human blocker is recorded instead of waited on, and
  issues that `l9-ci-core` closes itself are left to it. Inputs have schemas and
  templates, files go to a run directory, GitHub is reached only through `gh api`, and
  `post_merge.py` closes an issue with evidence once its fix is on the default branch.
- `l9-issue-remediation` 1.8.0: CTO registries and nightly trackers are recognised at
  ingest instead of after a hand-written verification record, so they no longer hold a run
  open, draw a comment, outrank a defect or block the pull-request handoff. Fleet
  discovery falls back to issue search where the organization listing is refused.
- **Manus session start now binds its machine prerequisites (adapter):** the
  installer is the SessionStart path because Manus fires no hook, but it left
  three things the later gates assume to the operator. `session_env.sh`
  provisions `$HOME/.cursor-governance` through `governance_sync.sh`, the owner
  that already performs the guarded clone-if-missing — `resolve_governance_paths.sh`
  accepts nothing else — so the `pass_filenames: false` `symlinks-check` hook
  no longer fails every `make pr` on a clean tree. It writes
  `~/.l9/cloud-session.env` from
  `environment.env.example` with `L9_GOVERNANCE_SURFACE=manus`, because an unset
  surface fails closed to Cursor and demands desktop plugin links on a Manus
  host. The installer also runs `ensure_authority_checkout.sh` before the
  binding, the step Cursor's `session_start_bootstrap.sh` already owned for its
  surface, so a fresh sandbox reaches BOUND instead of
  `CANONICAL_AUTHORITY_CHECKOUT_NOT_AVAILABLE`. `--check` reports all three
  without mutating them.

### Removed
- **Direct Graphiti provider path (memory realignment C11, ADR-0030):**
  `ops/graphiti/graphiti_memory_client.py` is a tombstone (exit 2, names
  `python -m ops.memory.cli`); deleted `graphiti_env_loader.py`,
  `graphiti.env.defaults/example`, `init_graphiti_machine_env.sh`,
  `group_resolver.py`, `episode_contract.py` (PII redaction moved to
  `ops/graphiti/hydration/redaction.py`), `outcome_label.py`, `prune.py`,
  `transcript_distiller.py`, `mcp.json.example`, the shadow reader in
  `compile_session_packet.py`, and their tests. The egress scanner runs in
  `enforce` mode. Do not restore.

### Removed
- **`execution-governance/`** (TODO A1): Suite-6 archive shell deleted after
  harvest C3/C1/C4 semantics landed in `ops/scripts/audit_rules_corpus.py`
  (inverted rule-enforcer coverage + named population). C5/C6 were already
  live. `operational-oversight.py` no longer soft-imports the retired
  `governance-monitor`. Do not restore the Flask API, dashboard, or Suite-6
  header validator.
- **Suite-6 integrity healer:** deleted `integrity/` (`hash-verifier.py`,
  `system-check.sh`, empty `manifest-lock.json`, `integrity-audit.md`) and
  `foundation/security/_archived/governance-integrity.py` plus its
  `.sig.json`. Makefile `integrity-check` / `integrity-snapshot` removed
  (`ALLOW-ROOT-DELETION`, GitHub #367). Live integrity stays git + `make pr`,
  PE MANIFEST hashes, `source-integrity-receipt.v1`, generated-artifact
  sync, and tip freshness. Lessons:
  `learning/failures/check-must-not-recreate-archived.md`,
  `learning/failures/integrity-tool-must-not-heal.md`. The
  `foundation/security/_archived/signatures/` corpus stays (TODO C2).

### Changed
- **Suite-6 intelligence archive cut-over (2026-08-28):** live wrappers no longer
  exec missing context extractors. Resume owner is Graphiti hydrate +
  `graphiti_memory_client.py`. Historical: nine Suite-6 files were archived
  2026-07-19 (`268608be`); `graphiti_sink.py` was intended but never wired.
- **Merge authority:** campaigns / `make pr` still end green + merge-ready
  and do not merge. Invoking `/l9-pr-remediation` authorizes ordinary
  `gh pr merge` for all open PRs in the target repo after Converge.
  Receipt SSOT: `ops/autonomy/authorize_merge.py`. Gate:
  `ops/autonomy/merge_gate.py` (force-push / admin-merge never waived).
- **IDE class:** `eslint_owned_repos` is empty. Website-Bot and SEO-Bot
  classify as `biome_default` unless the eslint-without-biome heuristic
  matches. Named-exception tests assert both product names are not
  hard-locked to ESLint.
- **`l9-setting-up-ci` 2.0.0:** consumer CI bootstrap now prefers the
  `Quantum-L9/.github` seeder / `l9-ci-pack`, then `l9-ci-core`
  `presets/typescript/stamp.sh`. Agents must not invent `ci.yml` or
  `biome.json`, and must not add ESLint/Prettier as a second JS/TS/JSON owner.

### Added
- **Rules corpus coverage (harvest C3/C1):** `audit_rules_corpus.py` reports
  every declared rule's named enforcers and stamps `population` on
  `reports/rules-corpus-audit.json`. Advisory only — not a `make pr` gate.
  `make rules-corpus-audit` and `pr-full-corpus` run it. Missing
  `rules/RULES-MANIFEST.yaml` fails closed.
- **L4 Local Autonomy (no mid-execution push):** standing doctrine in
  `ops/autonomy/surface_profile.yaml` (`l4_local_autonomy`), CANONICAL_LAW §6.2,
  AGENTS.md §2.0.2, rule `88-l4-local-autonomy.mdc`. Flow: stacked-branch local
  commits → finish program/contract → `kernels/Recursive Alignment.md` +
  `kernels/Validate & Repair.md` → `ops/autonomy/l4_local.py authorize-release`
  → scoped PR via `PULL_REQUEST_TEMPLATE.md`. Mechanical deny of mid-exec
  `git push` / `gh pr create` / `make pr` via `ops/autonomy/local_execution_gate.py`
  (Claude PreToolUse + Cursor `beforeShellExecution`) and
  `open_pr_after_gate.sh`. Make targets: `l4-status`, `l4-begin`,
  `l4-record-kernels`, `l4-authorize`.
- **Autonomy Surface Parity:** `ops/autonomy/surface_profile.yaml` (standing A4
  doctrine SSOT), `ops/scripts/reconcile_claude_settings.py` + `make claude-settings`,
  `ops/autonomy/merge_gate.py` PreToolUse enforcement, SessionStart Profile inject,
  llm-rules `zz-autonomy-surface-override.md`, CANONICAL_LAW §6.1. Peers cite Profile
  via ADAPTER_CONTRACT autonomy carrier.
- **Executable Peer Contract v1:** an executable agent is now an active registry
  identity with a valid surface→Program-adapter binding, canonical autonomy
  access, and fresh machine-verifiable readiness — not merely shell access.
  `agent_registry.yaml` moves to schema v2 with a per-agent
  `execution: {enabled, bindings:[{surface, adapter_id}]}` block; `enabled` is a
  strong assertion (Wave A: `cursor` + `claude-code` enabled; `codex`/`gemini`/
  `manus` `enabled: false` until their dormant worker adapters are promoted).
  Each registry-bound Program adapter descriptor now carries an
  `identity.agent_ref` foreign key (spec schema requires it when
  `binding == agent_registry`), replacing the hardcoded adapter→agent map in
  `identity_binding.py`. New `executable-peer-readiness.schema.json` +
  `integrations/bootstrap/peer_readiness.py` / `peer_context.py` produce
  binding-level readiness receipts under `$HOME/.l9/programs/_peer-readiness/`.
  New cross-registry validator `validate_executable_peers.py` (rules E1-E15) and
  `scripts/probe_executable_peers.py`, wired as `make peer-execution-validate`,
  `make peer-execution-probe`, and the composed `make peer-execution-conformance`
  (plus the `Peer Execution Conformance` CI workflow). Program Execution stays
  the sole controller and `autonomy/` is referenced, never copied. Contract:
  `environment/agents/PEER_EXECUTION.md`. New dormant program adapters
  `codex-cloud` (worker_host), `gemini-review` (verifier), `manus-cloud`
  (worker_host, manual handoff) remain registered for coverage.

### Fixed
- `environment/program-execution/scripts/apply_repository_alignment.py` could
  never apply its own nested `BLOCKS` key
  (`environment/agents/docs/WORK_CLAIM_PROTOCOL.md`) because `_child_file`
  rejected any path separator; replaced with a confined nested-path join
  (`_child_path`) that still blocks absolute paths and traversal. The
  adapter-layer conformance suite is now fully green (70 tests).

- **Portable UI Operator (GMP-1…3):** `ops/secrets/` AWS Secrets Manager registry
  SSOT (`sync_secrets_registry.py`, `resolve_secret.py`), skills `l9-aws-secrets`
  and `l9-ui-operator`, `ops/ui-operator/` console + cartridges (GitHub Packages
  Actions access + Vercel stub), pyproject optional-extra `ui-operator`
  (`playwright==1.56.0`, boto3). Make targets: `secrets-sync`, `secrets-check`,
  `ui-operator-sync`. No Keychain; secret values never committed.
- `AGENTS.md` — activation contract for future agent sessions (§2 documents
  the real `.sh`-hook activation mechanism)
- `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`,
  `PULL_REQUEST_TEMPLATE.md` — imported verbatim from `Quantum-L9/.github`.
  GitHub's org-default fallback is a UI/API-only pointer, not a file copy;
  these now exist locally for anyone who clones this repo offline.
- `.editorconfig`, `.gitattributes`, `pyproject.toml`, `.python-version`,
  `Makefile`, `.env.example`, `CODEOWNERS`
- `structlog>=24.0` and `langgraph>=0.2` added to `pyproject.toml` deps —
  re-derived the import scan per that file's own instruction
  (`grep -rhoE "^(import|from) [a-zA-Z0-9_]+"`) and found both were
  actively imported (10 files for structlog, 4 for langgraph under
  `workflows/`) but missing from the declared dependency list.
- `LICENSE` (MIT) — closes the `license: null` gap in the community profile
  that has no org-wide fallback (see `Quantum-L9/.github#6`)
- `.pre-commit-config.yaml` — wraps `validate_governance_no_hardcoded_paths.sh`
  and `validate_governance_symlinks.sh` as local hooks, plus ruff, so path-lint
  violations are caught pre-commit instead of only in CI

### Removed
- `start-session.yaml` (917 lines) — declarative YAML protocol that was never
  wired into any Cursor hook and had drifted from the pre-Graphiti learning
  pipeline archived in `ops/scripts/_archived/`.
  `ops/hooks/session_start_bootstrap.sh` is, and always was, the actual
  activation mechanism.

### Archived (Suite-6 → L9 cleanup, moved not deleted)

Cross-validated by 6 independent research passes against `CANONICAL_LAW.md`,
git history, and live-wiring references (skills, hooks, Makefile, `AGENTS.md`).
All moves used `git mv` to preserve history; nothing was hard-deleted. Every
`_archived/` directory involved is git-tracked (never gitignored) and now
excluded from pre-commit/ruff via the new `exclude` regex/glob added this
session (see below).

- `commands/workflow executors/` → `commands/_archived/workflow-executors/`
  (`gmp_executor.py`, `harvest_deploy.py`, `harvest_executor.py`,
  `use_harvest_executor.py`, `wire_executor.py`) — obsolete duplicate of the
  canonical `workflows/` tree (confirmed in `skills/AUTONOMY_MANIFEST.yaml`).
  **Exception:** `wire_executor.py`'s ~800-line implementation was the only
  complete one (the "canonical" `workflows/wire_executor.py` was a 17-line
  shim pointing at a nonexistent `core.codegen.wire_executor`) — migrated
  into `workflows/wire_executor.py` first, verified with `py_compile`, then
  the legacy copy was archived. `REPO_ROOT` computation is now correct as a
  side effect (previously resolved to `commands/`, now resolves to the actual
  repo root).
- `commands/dora-commands/do-templates/` → `commands/_archived/do-templates/`
  — orphaned `/do-init` scaffold (config templates + 3 stub `.py` files), no
  active codegen/skill references.
- `environment/{env-manager.py,env_loader.py}` → `environment/_archived/`
- `execution-governance/` (whole tree: `README.md`, `dashboard/`, `api/`,
  `monitoring/`, `testing/`, `validation/`) → `execution-governance/_archived/`
  — all 5 `.py` implementations confirmed Suite-6, docs described the same
  retired system.
- `foundation/{logic/,agents/}` → `foundation/_archived/{logic,agents}/`;
  `foundation/security/governance-integrity.py` →
  `foundation/security/_archived/` (existing archive folder)
- `telemetry/{calibration_dashboard.py,telemetry-collector.py}` →
  `telemetry/_archived/`
- `intelligence/learning/{auto_calibrator.py,chat-learning-extractor.py,
  feedback_collector.py}` → `intelligence/_archived/learning/`
- `intelligence/context-memory/context-extractor.py` →
  `intelligence/_archived/context-memory/` — pre-Graphiti extractor;
  `graphiti_sink.py` (kept, active) is its intended-but-never-wired
  replacement.
- `intelligence/workspace/{setup-new-workspace.py,setup-new-workspace.md}` →
  `intelligence/_archived/workspace/` — `setup-new-workspace.md` was a
  1000+ line Suite-6 doc (`.suite6-config.json`, hardcoded Dropbox paths).
  `SETUP_QUICK_START.md` rewritten to point at `AGENTS.md` instead.
- `workflows/session/dags/wire_dag.py` →
  `workflows/_archived/session/dags/wire_dag.py` — orphaned duplicate of the
  canonical `workflows/dags/wire_dag.py` (the one `dags/__init__.py` actually
  imports). Nothing referenced the `session/dags` path; the orphan also
  lacked the required DORA header/footer meta blocks.

### Investigated and kept (not archived, despite initial LEGACY flags)
- `integrity/hash-verifier.py` — **retired 2026-08-28.** The 2026-07-19
  ACTIVE keep was existence, not authority. Folder deleted; do not restore.
- `intelligence/reasoning/reasoning-snapshot-generator.py` — kept per
  explicit decision; needs a follow-up fix (see `TODO.md`).

### l9-ci-core v2 integration

- Audited the `Quantum-L9/.github` \u2194 `Quantum-L9/l9-ci-core` integration
  end-to-end (git tags, tree contents, registry). Found the org's
  `workflow-interface-registry.yml` and 8 of 9 `workflow-templates/*.yml`
  starters reference `l9-ci-core@v1`, a tag that does not exist (only
  `v0.1.0` exists) and describe a 9-kernel workflow set (`pr-pipeline.yml`
  etc.) that `l9-ci-core`'s v2 rewrite replaced entirely. Filed
  [`Quantum-L9/.github#7`](https://github.com/Quantum-L9/.github/issues/7).
- Added `.github/workflows/l9-lint-test.yml`, adopted verbatim from
  `l9-ci-core` v2's `docs/templates/l9-lint-test.yml` (the documented
  consumer-side replacement for the retired v1 `pr-pipeline.yml`'s generic
  lint/test half \u2014 Core v2 intentionally does not own this, per
  `docs/consumer-lint-test.md`). `TEST_DIR`/`SOURCE_DIR` set to `.` (no
  `tests/` convention exists yet in this repo).
- Investigated `l9-ci-core`'s governed `profile-normalize-semgrep.yml`
  reusable workflow as a CodeQL companion/replacement candidate.
  **Not adopted** \u2014 its nested `normalize-semgrep-report.yml` does its own
  independent `git checkout` of the caller's exact `github.sha` and reads
  `report-path` from that checkout (no `upload-artifact`/`download-artifact`
  hand-off from a prior job), meaning the raw semgrep report would need to
  already be committed at that revision before the workflow runs \u2014 an
  undocumented consumer contract gap in `l9-ci-core` itself, not something
  to build speculatively. CodeQL remains the security scanner for this repo.
- Added `[tool.pytest.ini_options]` to `pyproject.toml` (`testpaths = ["."]`,
  `norecursedirs` mirroring the ruff archived-dir exclude list) so the new
  workflow's `pytest .` invocation doesn't collect
  `commands/_archived/do-templates/test_example.py`.

### Pre-commit / ruff hardening
- `.pre-commit-config.yaml` — added top-level
  `exclude: '(^|/)_?archive(d)?/'` so every hook (present and future) skips
  `_archived`/`_archive`/`archive`/`archived` directories. They remain fully
  git-tracked — this only exempts them from lint/format checks.
- `pyproject.toml` — added `force-exclude = true` plus glob patterns
  (`**/_archived`, `**/_archive`, `**/archive`, `**/archived`) under
  `[tool.ruff]`. `force-exclude` matters because pre-commit passes explicit
  filenames, which bypasses plain `exclude` (directory-discovery-only).

### Fixed
- `ops/scripts/resolve_governance_paths.sh` — removed the Dropbox fallback
  path entirely; `$HOME/.cursor-governance` (the GitHub clone) is now the
  sole resolvable governance root.
- `ops/scripts/backup_to_github.sh` — removed a stale `CANONICAL_LAW.md`
  copy step that, combined with the Dropbox fallback above, was reintroducing
  stale content into `main` on every session end and had caused a real merge
  conflict.
- `ops/scripts/operational-oversight.py` — fixed dangling references to
  `startup/REASONING_STACK.yaml` and `verify-startup-files.sh`, both of which
  no longer exist.
- `end-session.yaml` — `sister_file` now points at
  `ops/hooks/session_start_bootstrap.sh` instead of the deleted
  `start-session.yaml`.

## [2.0.0] - 2026-07-04

Post-Suite-6, Graphiti-native governance rewrite (per `README.md`
frontmatter). Predates this changelog — consult `git log` rather than a
backfilled entry.

## [1.x] - 2025-01-27 and earlier

Predates this changelog.
