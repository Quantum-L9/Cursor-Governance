# End-session brief 3 of 3 — CTO protocol brief (master CTO, LAST-MILE-MATCHING)

Session `session_013kCcgLQDJ5e32dDYgTPMLB` · role: /lcto master CTO, campaign LAST-MILE-MATCHING-2026-11-30 · ran 2026-11-30 to 2026-12-01 EST, wound down on the operator's halt, written 2026-12-06 EST.

Scope: eight repositories (EIE, CEG, Constellation.Gate, Gate_SDK, l9-ci-core, l9-ci-sdk, Cursor-Governance, .github), six sub-CTO sessions, each with its own builder and auditor agents. This session merged 95 pull requests, every one through `ops/autonomy/stack_safe_merge.py`.

This brief looks only at the CTO protocol itself: `governance/cto-mode/MODE.yaml`, `commands/lcto.md`, `commands/lcto-pec.md`, `ops/autonomy/cto_campaign.py` and the hooks around them.

**/lcto-pec:** this session ran `/lcto` only. Nothing below is first-hand evidence about `/lcto-pec`. Where a point should apply to both, it says so and is marked as inference.

## 1. Where coordination failed or stalled

| What happened | Evidence | Cost |
|---|---|---|
| The master archived 18 Cursor-Governance agents on the halt without first reading each agent's stand-down line. Archiving releases the container. | Master handoff on main, "lost at archive" section; friction `master-archive-destroys-local-work` in brief 2 | Local-only work lost: G28 preparation and a merge-queue train (lane A), MQ-f red tests `e3375ac` (lane G), audit tests for #1322, #1335 and #1338 (lane H), one lane unknown |
| A sub-CTO cannot archive or unarchive its own agents; the auto-mode classifier refuses both calls. | Refusals reported by the Cursor-Governance and EIE sub-CTOs | Every agent lifecycle step went through the master, which became the bottleneck during the halt |
| `stack_safe_merge.py` refused every merge on EIE and .github: GitHub answers 404 for classic branch protection on a repository governed by a ruleset. | Fixed by Cursor-Governance #1337 | EIE #476 and .github #300 sat green and unmergeable until #1337 merged and `/ff` ran |
| The master read "get the EIE agent to … push" as "restart the EIE swarm" after the operator had halted it. | Operator's reply: "No. Halt … cto and his agent" | Three sessions unarchived, then interrupted and re-archived; no commits, but operator attention spent |
| The master reported train 3 (#1339) as ready from its members' ready lines; the train-level audit was FAIL. | Corrected in chat and in the master handoff | One wrong status to the operator |
| Each docs-only handoff merged to Cursor-Governance moved strict `main`, so the next handoff was behind and needed main merged in and a full CI run. | #1344 was republished three times; final head `cfed0f65` | About one CI cycle per handoff, during wind-down, with seven handoffs queued |
| The `cto_campaign.py` registry mirror was refused in every repository, so `campaign.json` and `decisions.json` existed only in containers until a handoff copied them. | Friction `ledger-registry-mirror-refused` | A ledger is one archive away from being lost; decisions M18 and M19 were still PENDING at halt and their outcome is UNKNOWN to this session |
| `list_sessions` and `list_events` return full records; one call was about 90 KB. | Friction `list-sessions-output-overflows` | The master found children by grep over a saved file; context spent on plumbing |
| PR-activity events kept arriving for heads a builder had already replaced. | Many wake-ups whose head no longer matched the PR | Each one cost a REST read to discover it was stale |
| Six days after the halt, the master handoff on main still lists #1337, .github #300 and EIE #476 as open. Other sessions finished #299, G28, #473, #474, #455 and #1334 with no record flowing back. | Finding `master-handoff-stale-lines` in brief 1 | The next reader of the handoff is told three merged PRs are blocked |

## 2. What scaled well

- **Ready line → REST pre-check → one merge tool.** A sub-CTO sent `READY <repo>#<n>@<sha>` with audit verdict; the master re-read head, check runs, review threads and mergeable state over `gh api`, then ran `stack_safe_merge.py`. 95 merges, no wrong-head merge, no force-push.
- **One sub-CTO per repository.** Repository law (contracts, invariants, CI shape) stayed in the session that had read it. The master never needed to hold eight AGENTS.md files.
- **One PR per lane, disjoint file scopes.** Overlap blocks were rare; when they happened the overlap gate named the PR and the owner committed into it.
- **Builder and auditor as different sessions.** Auditors found real defects (the train 3 failure, EIE's Gate-ingress cases) that builders' own green runs had not.
- **Handoffs in git with the ledgers copied verbatim.** This is the only reason the campaign record survived the archive.
- **`make pr` as the only first publication.** No session in the campaign opened a PR another way, so every PR carried the same gate evidence.

## 3. Gaps in MODE.yaml, the commands, hooks and gates, with a proposal for each

1. **No archive preflight.** Add `cto_campaign.py archive-preflight --session <id>`: reads the child's last stand-down line, and refuses to recommend archive unless it says `unpushed_work: none` or names a pushed branch for each item. MODE.yaml: "a master never archives a child whose last line is not a stand-down line".
2. **No stand-down line contract.** Define one in MODE.yaml next to the ready line: `STOOD-DOWN <session> head=<sha|none> unpushed=<none|paths> pr=<n|none>`. A halted agent's last act is to push or to list what it could not push.
3. **Halt has no protocol.** "Halt" currently means whatever the master infers. Add a `cto_halt` section: interrupt → collect stand-down lines → publish or record local work → handoff → archive, in that order. Add the rule this session broke: a halted swarm restarts only on an instruction that names restart; anything ambiguous is answered with a one-line question. Inference: applies equally to `/lcto-pec`, where the workers are containers rather than sessions and local work is lost the same way.
4. **Sub-CTOs cannot manage their own agents.** Either grant the sub-CTO role archive and unarchive for sessions it created, or state in MODE.yaml that agent lifecycle is master-only so sub-CTOs stop trying and report instead.
5. **Train readiness is not member readiness.** A ready line for a stack must carry the train-level audit verdict, and the master's pre-check must refuse a train with members-only verdicts.
6. **Ledgers live in containers.** Make the campaign ledger a file on a campaign branch from the first decision (`docs/campaigns/<date>/<campaign>/`), appended by `cto_campaign.py decide`, published with the first PR of the campaign. The refused registry mirror then stops mattering.
7. **Handoffs serialise on strict main.** Wind-down handoffs for one campaign go into one PR, each session in its own folder, exactly as PR 1518 does for these briefs. Seven CI cycles become one.
8. **No compact status call.** Add `cto_campaign.py status --children`, printing one line per child (session, role, state, last ready or stand-down line). The master stops paging raw session lists.
9. **Stale PR events.** The CTO check-in should drop an event whose head differs from the PR's current head before it reaches the model. A hook can do this with one REST read.
10. **No close-out after halt.** A campaign that halts with open items needs an owner for them. Add `superseded_by` to the handoff schema and a rule that whichever session finishes a halted item appends one line to the campaign ledger. Today the record on main is wrong and nothing detects it.
11. **The merge tool's protection probe.** Fixed by #1337 for rulesets; the general gap is that the tool had no test against a ruleset-governed repository. Add one fixture per protection style the organisation uses.

## 4. /lcto and /lcto-pec

| Question | /lcto (first-hand) | /lcto-pec |
|---|---|---|
| Worker unit | Cloud session per builder or auditor | DeepSeek PEC coding agent in a Docker container, per `commands/lcto-pec.md`; not run here |
| Loss on teardown | Archive destroys local work (section 1) | UNKNOWN; by inference the same, since a removed container holds the same unpushed state |
| Lifecycle authority | Master only, in practice | UNKNOWN |
| Ready and stand-down lines | Ready line used; no stand-down line | UNKNOWN whether PEC workers emit either |

Proposals 1, 2, 3, 6, 7 and 10 are about campaign state and should be written once in MODE.yaml and bound by both commands rather than restated in each.

## 5. If only three things change

1. Stand-down line plus archive preflight (proposals 1 and 2). It is the only failure here that destroyed work.
2. Ledger on a campaign branch from the first decision (proposal 6).
3. A written halt protocol with the restart rule (proposal 3).
