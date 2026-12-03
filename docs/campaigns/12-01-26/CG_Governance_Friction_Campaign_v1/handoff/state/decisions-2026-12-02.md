# Decision ledger: CG-GOV-FRICTION-2026-12-01-v1 (resumed 2026-12-02)

Export of the Cursor-Governance CTO's `.l9/cto-mode/decisions.json` (CTO session_0144YsS5TV8aXMMBLMDZjaUb, reporting to master session_0144YsS5THiynBxq3ho8BE6b), exported 2026-12-02. Fields are verbatim. A decision marked SUPERSEDED is replaced by the one that names it.

## CG-RESUME (ANSWERED)

- Question: Resume the Cursor-Governance campaign?
- Answer: A — resume with a new CTO; first fix up the open PRs and merge each when ready so the merge queue can be safely turned on for Cursor-Governance; l9-graphiti-memory comes next, not now
- Note: operator 2026-12-02: queue activation itself stays an operator act
- Recorded: 2026-12-02T02:38:38Z

## MODELS (SUPERSEDED)

- Question: Which model runs each role?
- Answer: A — master is the only Fable session; CTOs and every swarm agent are claude-opus-5-5 at medium effort
- Note: test
- Recorded: 2026-12-02T02:38:31Z

## POOL-CAP (ANSWERED)

- Question: Pool size per repo CTO?
- Answer: A — at most 5 active coding sessions and exactly 1 auditor per CTO; the auditor is a member of that CTO's swarm
- Note: operator 2026-12-02
- Recorded: 2026-12-02T02:38:40Z

## OC (ANSWERED)

- Question: Merge queue scope?
- Answer: A — Cursor-Governance main ONLY; per-repo+base detection; non-queue repositories and bases behave byte-identically; fail closed per merge
- Note: operator 12-01: NOT break merging without queue; other repos stay as they are
- Recorded: 2026-12-02T02:38:41Z

## ONE-PR (ANSWERED)

- Question: Acceptance tests: separate PRs?
- Answer: A — no separate acceptance PRs: the auditor commits its failing tests onto the lane's single PR (or its red branch is the lane PR); byte-identity proof at audit; any builder edit to them fails the audit
- Note: operator ~23:20Z 12-01; MODE text D-ONEPR
- Recorded: 2026-12-02T02:38:42Z

## MQC-1 (ANSWERED)

- Question: merge_gate queue source?
- Answer: A — committed ops/config/merge-queue.json, shipped empty, offline; repo-less command resolves to local origin; activation = file PR first then ruleset rule; rollback reverse
- Note: CTO, master approved 12-01 21:42Z
- Recorded: 2026-12-02T02:38:43Z

## MQ-RULES (ANSWERED)

- Question: Queue rulings?
- Answer: A — on a queue base L9_MERGE_AUTHORIZED does not allow a raw ccr/auto_merge PUT; strict reason keeps auto-merge; MQ-e reads the issue timeline only on a queue base
- Note: CTO 12-01 21:40Z
- Recorded: 2026-12-02T02:38:44Z

## MQA-METHOD (ANSWERED)

- Question: Undeclared queue merge_method?
- Answer: A — cite GitHub's default or treat as UNKNOWN and refuse only a PR with a stacked child
- Note: master 12-01 22:12Z
- Recorded: 2026-12-02T02:38:45Z

## TRAINS (ANSWERED)

- Question: Merge volume?
- Answer: A — trains of audited heads with plain --no-ff merges and a mechanical per-member diff audit
- Note: master 12-01 23:22Z
- Recorded: 2026-12-02T02:38:46Z

## TEST-FIRST (ANSWERED)

- Question: Round-2 findings R01-R13?
- Answer: A — auditor ports each witness to a native failing test on the lane's PR, shows it red at the current head; only then a builder fixes product code until green; builders never edit auditor tests; R10-R12 policy items and R13 matrix semantics go to the CTO as questions, never changed unilaterally
- Note: master brief 2026-12-02
- Recorded: 2026-12-02T02:38:47Z

## MODELS-2 (ANSWERED)

- Question: Which model runs each role?
- Answer: A — master is the only Fable session; CTOs and every swarm agent are claude-opus-5-5 at medium effort
- Note: operator 2026-12-02: "you are master - you are fable - they are opus 5.5 medium" (re-recorded: MODELS carried a typing slip in its note)
- Supersedes: MODELS
- Recorded: 2026-12-02T02:39:02Z

## R10-MISSING (ANSWERED)

- Question: #1322 vs #1320: a missing ops/config/merge-queue.json. Should the publisher keep its own 'missing = plain' reading?
- Answer: A — no; the publisher takes merge_gate.py's existing verdict for a missing file through the one shared parser, so both readers agree and the gate is unchanged
- Note: master under OP-DELEGATE 2026-12-02: publisher takes merge_gate.load_merge_queues result incl. QueueConfigError. Conditions: (1) missing = broken install; refusal is a named state naming the file and how to restore it, never a bare traceback; (2) a test proves every non-queue repository publishes byte-identically with the shipped empty file; (3) 1322 lands after 1320 or carries its parser; prove by running 1322 suite on the combined tree; (4) test_a_missing_queue_file_is_plain assertion is replaced only by the new contract test, stated in the PR body as a ruled intent change
- Recorded: 2026-12-02T02:48:59Z

## R10-NOEVENTS (ANSWERED)

- Question: #1322: an issue timeline with no events. Is it not_queued (publisher today) or unknown (#1332 producer)?
- Answer: A — unknown on a queue base only; the publisher refuses a push it cannot prove safe there, and non-queue bases are byte-identical (they never read the timeline, per MQ-RULES)
- Note: master under OP-DELEGATE 2026-12-02
- Recorded: 2026-12-02T02:49:01Z

## R13-SEQ (ANSWERED)

- Question: #1341: LANE_MATRIX 'sequenced with' prose. Hard predecessor or soft ordering? Hard makes G03a->G26->G28->G03a a cycle.
- Answer: A — soft; only explicit prerequisites ('after X', 'X admitted', 'before X' as the reverse edge) are hard; 'sequenced with' is advisory ordering shown in tick, never blocking; cycle detection stays and reports a concrete cycle on any hard-edge cycle
- Note: master under OP-DELEGATE 2026-12-02: hard-edge cycle reported as a contradiction naming the cycle, never as ordinary blocked lanes; add one LANE_MATRIX legend line defining soft and hard; keep real-matrix test and synthetic two-node cycle test
- Recorded: 2026-12-02T02:49:02Z

## OP-DELEGATE (ANSWERED)

- Question: Who decides what the pack calls operator decisions?
- Answer: A — the master CTO decides, except what the owner kept: money and accounts, secrets and keys, production deploys, GitHub settings (repo visibility, rulesets, merge-queue activation, orphan-ref deletion), law changes (CANONICAL_LAW, 6.2.17/6.2.18/S12 texts, text defining the master's authority), sending private source to an outside provider, production deploy files; not yet in law: a gate demanding the operator's own words still refuses and nobody fabricates them
- Note: operator 2026-12-02 via master: "Yes. All that reports to operator will report to master cto."
- Recorded: 2026-12-02T02:47:48Z

## MEM-DEFER (ANSWERED)

- Question: When does l9-graphiti-memory work resume?
- Answer: A — only after all open PRs in Cursor-Governance are merged; draining them gates the next campaign
- Note: operator 2026-12-02 via master: "Defer resuming l9-graphiti-memory work until all open PRs in Cursor-Governance are merged."
- Recorded: 2026-12-02T02:47:50Z

## D-1311 (ANSWERED)

- Question: PR 1311 (E1 spec, audit FAIL F1/F2): disposition?
- Answer: A — un-parked; a builder fixes F1 (secret-scan/verdict/manifest ordering contradiction) and F2 (A7 checks overall, which nothing publishes without an artifact); auditor re-audits; ready line; merges as docs
- Note: master under OP-DELEGATE 2026-12-02
- Recorded: 2026-12-02T02:54:00Z

## D-1325 (ANSWERED)

- Question: PR 1325 (G28): disposition?
- Answer: A — held; needs the owner's admission line for .github 299 and merges in one window with it; master carries it; CTO reports the moment everything else is merged
- Note: master under OP-DELEGATE 2026-12-02
- Recorded: 2026-12-02T02:54:03Z

## D-DEPENDABOT (ANSWERED)

- Question: Dependabot 1200/1201/1202: disposition?
- Answer: A — GATE after 1333 and 1331 merge; each: green on a dependabot rebase, then audit per the acceptance map (1200 action shas are upstream release commits; 1201 reusable-CodeQL callers keep inputs, permissions and check names; 1202 lock aligned with CG-PIN uv.lock) and ready line; if 1202 is superseded by CG-PIN's lock, close it naming 1331; no agent pushes to a dependabot branch
- Note: master under OP-DELEGATE 2026-12-02
- Recorded: 2026-12-02T02:54:05Z

## D-1347 (ANSWERED)

- Question: PR 1347?
- Answer: A — master's PR (round-2 pack plus master record docs/campaigns/12-02-26/MASTER_CTO/); CTO reports its checks; master directs its merge
- Note: master under OP-DELEGATE 2026-12-02
- Recorded: 2026-12-02T02:54:07Z

## D-LEVERAGE (ANSWERED)

- Question: Order and trains for the drain?
- Answer: A — leverage ranking (a) merge tool/gate/publication/train, (b) CTO/launch protocol, (c) CI coverage and pins, (d) memory train and dependents, (e) specs/docs/acceptance/Dependabot; trains T1=1320>1322>1332>1335, T2=1334>1324>1338>1341, T3=1336>1331>1330>1333; a lagging member is dropped not waited on; MQ-f stacks on main after T1; finish before start; merges by the master from ready lines
- Note: owner 2026-12-02 via master directive; plan accepted by master 03:09Z
- Recorded: 2026-12-02T03:10:20Z

## D-CLI-HEADLESS (SUPERSEDED)

- Question: CLI-HEADLESS lane?
- Answer: A — spec only now: auditor writes the acceptance list into a lane spec in a gap between T1 audits, never delaying (a)-(c); no builder until T1 merged and one is free; outcome: one supported headless entry leaving a clean container with governance, authority checkout, workspace trust and coding_agent_mode ACTIVE; DeepSeek route bound through Infisical with no key file; acceptance test in a clean container; gates failing closed stay
- Note: master 03:09Z; owner: "Claude Code cli bootstrap and projection binding may need repair." Defects on main 0ece061: (1) SETUP_FIELD.txt exits 0 unless CLAUDE_CODE_REMOTE=true and make claude-install assumes an existing clone; (2) scripts/claude-deepseek.sh sources DEEPSEEK_API_KEY from .env.local against the Infisical in-process rule; (3) no workspace trust for headless runs (114 permissions.allow ignored); (4) launcher model defaults unchecked vs DeepSeek API reference; (5) authority checkout provisioned only in session_start_claude_governance.sh ~line 1006
- Recorded: 2026-12-02T03:10:23Z

## D-VERDICT (ANSWERED)

- Question: Audit verdict record and docs exemption?
- Answer: A — non-docs PRs and trains: verdict is a PR comment whose first line is 'AUDIT PASS|FAIL Quantum-L9/Cursor-Governance#<n>@<40-char head>', then spec path, what ran, findings with cited decisions/invariants, footer; train comments list member heads and diff proof; transcript-only verdicts are not merged on. Docs-only PRs (every file under docs/, no workflow/code/law) are audit-exempt: CTO sends the ready line, master merges
- Note: master 03:11Z
- Recorded: 2026-12-02T03:11:40Z

## CLI-BOOTSTRAP (ANSWERED)

- Question: CLI lane scope?
- Answer: A — lane CLI-BOOTSTRAP replaces CLI-HEADLESS, ranked with group (b), never taking a Train 1 slot: one bootstrap (the Web one: install.sh / bootstrap_agent_environment.sh, no CLI-only path), coding agent by default on the CLI surface (design brought as ONE CTO-QUESTION before any build: it changes a MODE contract), governed DeepSeek route (no key in any file/shell/wrapper/settings; research apiKeyHelper with Context7/official docs), retire-or-rewrite scripts/claude-deepseek.sh and make claude-deepseek (Makefile append-only), acceptance red first in a clean container
- Note: owner verbatim 2026-12-02 via master: "I think it's not just headless cli I think it's Claude Code cli. It never worked perfectly. It needs to use as much of the Claude Code Web bootstrap existing code. But be a coding agent by default. With projections bound for coding agent like Claude Code web coding agents"
- Supersedes: D-CLI-HEADLESS
- Recorded: 2026-12-02T03:13:41Z

## Q-1334-RED (ANSWERED)

- Question: #1334 F-1334-2: MODE says that when a lane is tests-first with no PR, the auditor's red-test branch is the lane PR. make pr refuses a red tree (run_pr_gate.sh _gate_run_pytest) and a raw first push is denied (CANONICAL_LAW 6.2.8), so the route has no sanctioned publication path (it also blocks MQ-f).
- Answer: A — change 1334's MODE text: when no lane PR exists, the builder publishes the lane's first green commit (spec amendment or scaffold) through make pr, then the auditor pushes red tests onto that open PR; no gate change
- Note: master 03:21Z: first published lane commit is green and carries the lane SPEC only (no product code); auditor then pushes red tests onto the open PR; builder builds after. Amends owner-approved D-ONEPR sentence: exact replacement sentence goes to the master for the owner; 1334 never holds a train for it
- Recorded: 2026-12-02T03:22:12Z

## Q-1334-ENFORCE (ANSWERED)

- Question: #1334 F-1334-1: one_pr_per_lane and test byte-identity are prompt text only, with no code check. Does procedure suffice?
- Answer: A — procedure suffices for this drain: the auditor proves byte-identity in every PASS comment; mechanical enforcement is a follow-up lane after the drain
- Note: master 03:21Z: mechanical check is a follow-up lane after the drain, specced now in one pack paragraph
- Recorded: 2026-12-02T03:22:14Z

## Q-1333-NEUTRAL (ANSWERED)

- Question: #1333 F-1333-1/2: on Dependabot runs without GH_TOKEN the memory proof records not_run and the job concludes success; stack_safe_merge.py:730 reads that as passed. What is the declared neutral outcome?
- Answer: A — fail closed with a named state: the job concludes failure with 'NOT_RUN: Dependabot run lacks GH_TOKEN', removal trigger = owner provisions the Dependabot secret; such PRs cannot merge until then; authority/owner line added to the exception (F-1333-2)
- Note: master 03:21Z: exception names its authority (this ruling) and owner (the repository owner); NOT RUN is never PASS; 1200-1202 cannot merge until the owner provisions the Dependabot secret (master carries it as a drain blocker)
- Recorded: 2026-12-02T03:22:16Z

## D-TRAIN-RULE (ANSWERED)

- Question: When is a train cut?
- Answer: A — whenever three or more members hold a posted AUDIT PASS at a green head; never wait for a member in a fix loop; first train now = 1332>1335>1338>1341 (+1324 if PASS before the cut); 1320 then 1322 lead the next train
- Note: master 03:21Z: owner wants merged code now and the count falling
- Recorded: 2026-12-02T03:22:18Z

## BOOTSTRAP-SEPARATE (ANSWERED)

- Question: Does CLI-BOOTSTRAP share or unify with the Manus bootstrap?
- Answer: A — no; CLI-BOOTSTRAP reuses the Claude Code WEB bootstrap only; nothing under environment/agents/adapters/manus/ is in its write paths or refactored/shared/unified; any shared file the Manus path also reads (e.g. ops/scripts/bootstrap_agent_environment.sh) is named in the spec and keeps Manus-visible behaviour byte-identical; acceptance includes the existing Manus adapter tests (environment/agents/adapters/manus/tests/, validate_manus_adapter.py) green and unedited; the C1 deployment serving Manus is production and out of scope for every lane
- Note: owner verbatim 2026-12-02 via master: "No. Claude Code cli and Manius have separate bootstraps Because Mani's works and Claude Code cli doesn't."
- Recorded: 2026-12-02T03:23:25Z

## GITLEAKS-RULES (ANSWERED)

- Question: Local gitleaks config detects nothing (/.gitleaks.toml: allowlist only, zero rules, no [extend] useDefault). Fix?
- Answer: A — keep the config local and extend the defaults ([extend] useDefault = true, verified against the pinned gitleaks version's docs); path allowlist kept exactly; auditor reviews each allowlist entry and brings any that could hide a live secret as a CTO-QUESTION; run the fixed gate over the tree, classify every hit; a true secret is a CTO-BLOCKER with the path only; test first (red test plants a run-time-generated, never-valid default-shaped token); group (a); may ride the next train
- Note: master under OP-DELEGATE 03:31Z; found by the Gate CTO's builder (Gate #106), verified by master on main 3208766c
- Recorded: 2026-12-02T03:33:31Z

## DOCS-TRAIN (SUPERSEDED)

- Question: How do docs PRs merge?
- Answer: A — never singly: they ride a docs train cut from main after the code train of that cycle; plain --no-ff merges, one CI run, audit-exempt, each member's head noted in the PR body; first docs train after 1353 merges: 1311@a49fb0b5, 1347@de2ceb41, 1343 if docs-only and green
- Note: master 03:33Z
- Recorded: 2026-12-02T03:33:34Z

## D-ONEPR-2 (SUPERSEDED)

- Question: Owner approval of the D-ONEPR replacement sentence in PR 1334 @2845a2bf
- Answer: A — approved as written
- Note: owner verbatim 2026-12-02 via master: "D-ONEPR-2: A"
- Recorded: 2026-12-02T03:47:51Z

## LAW-PR-SPRAWL (ANSWERED)

- Question: PR sprawl?
- Answer: A — append a dated CANONICAL_LAW section (next free number after reserved 6.2.17/6.2.18; protected-root append procedure; final wording to the master before merge) and apply now as a directive: one lane one PR; no PR only for tests/acceptance/spec/records; batch into trains (code then docs); finish before start; close carried PRs at once; a replacement PR closes the one it replaces; every check-in reports the open count and delta; GITLEAKS-RULES, LAW-PR-SPRAWL, CLI-BOOTSTRAP spec and pack updates make at most two new PRs
- Note: owner verbatim 2026-12-02 via master: "I'm disappointed you made auditors increase pr sprawl that had to get fixed after. I hope it's fixed. Update canonical law that pr sprawl is to be avoided and prevented so merging takes less time and compute"
- Recorded: 2026-12-02T03:44:05Z

## AUDIT-FLOW (SUPERSEDED)

- Question: Lane flow?
- Answer: A — the CTO writes the lane spec (pack or brief, no PR of its own); the builder codes to it and publishes the lane's one PR through make pr, green; the auditor audits the code at the exact head and delivers each defect as failing tests added to that open PR (no prose-only findings; no defect = PASS with no tests); the builder fixes code until they pass, never editing them; the auditor proves byte-identity and posts the verdict. No spec-only first commit, no auditor acceptance list as a precondition, no red-test branch as a first publication
- Note: owner verbatim 2026-12-02 via master: "Coding agent codes to spec from cto. Auditor audits code in pr and adds tests plural to open pr instead of audit findings. Coding agent fixes pr so tests pass." Also supersedes Q-1334-RED and TEST-FIRST (tests-before-build). 1334 MODE sentence: "An auditor's findings are delivered as failing tests committed to the lane's single open pull request, never as a separate pull request and never as prose alone: the builder codes to the CTO's spec and publishes the lane's pull request; the auditor audits the code in that pull request and adds its tests to it; the builder fixes the code until they pass; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit."
- Supersedes: D-ONEPR-2
- Recorded: 2026-12-02T03:49:57Z

## DOCS-DEFER (ANSWERED)

- Question: Docs this sitting?
- Answer: A — defer docs, prioritise code: stop docs train 1 (leave it open if already published); no docs train while any code PR can be advanced; builders on docs move to code; auditor audits code heads only; the campaign-pack docs PR is not opened yet (pack edits held locally and listed in status); docs merge later in ONE batch when no code PR waits on a builder, auditor or CI
- Note: owner verbatim 2026-12-02 via master: "Defer docs prioritize code"
- Supersedes: DOCS-TRAIN
- Recorded: 2026-12-02T03:50:40Z

## SPEC-IN-PR (ANSWERED)

- Question: Where does the lane spec live?
- Answer: A — the CTO writes the spec and hands it to the builder in the brief; the builder commits it unchanged in the lane's PR with the code (never a spec-only PR or first publication); the PR body names the spec path; the auditor audits code against that spec; a spec change is a CTO edit the builder commits and states in the PR body; already-published lanes keep their spec where it is, path in the PR body. 1334 sentence: The builder codes to the CTO's spec and publishes the lane's single pull request carrying both the spec and the code; the auditor audits the code against that spec in the pull request and delivers its findings as failing tests committed to that same pull request, never as a separate pull request and never as prose alone; the builder fixes the code until they pass; at audit the auditor proves its test files are byte-identical to its own commit, and any builder edit to them fails the audit.
- Note: owner verbatim 2026-12-02 via master: "Coding agent should include the spec with the code so auditor has both"; amends AUDIT-FLOW step 1 (rest of AUDIT-FLOW stands)
- Supersedes: AUDIT-FLOW
- Recorded: 2026-12-02T03:51:44Z
