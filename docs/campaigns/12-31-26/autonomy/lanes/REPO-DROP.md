Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: REPO-DROP
Brief-Kind: builder
Brief-SHA256: 4780c310ba66581d5896387259f002b20f8eac74725072d34c893d6081917f2f
Repository: Quantum-L9/Cursor-Governance

# REPO-DROP: a CTO can take a repository off its campaign

## CONTEXT
Assigned by the master as CTO DIRECTIVE L-64. `ops/autonomy/cto_campaign.py` copies every decision into a registry issue in each repository that `campaign["repos"]` lists. Only `init` sets that list, and nothing takes a repository off it. That is how a campaign opened an issue in the operator's scratch repository without anyone asking for it.

## WRITE PATHS
- `ops/autonomy/cto_campaign.py` (the new command and what it calls)
- `ops/autonomy/cto_claims.py` only if a write to the removed repository starts there
- the existing tests in `tests/ops/autonomy/`: `test_cto_campaign.py`, `test_cto_registry_adopt.py`, or one new file beside them
- `commands/lcto.md`, `governance/cto-mode/MODE.yaml` only for one line that names the command, if they list the campaign commands
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/REPO-DROP.md` (this spec, and your proposal)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/REPO-DROP.md`.

- First list every place where the campaign tools write to a listed repository: decision mirror, hold and release, notices, claims, labels, the tick. Record the list in the lane document.
- Add one command by which the CTO that owns the campaign removes one repository, with a reason. Follow the style of the existing commands.
- Afterwards the campaign tools write nothing more to that repository, and the command itself writes nothing there either: no closing comment, no edit, no label. The list survives a restart and a State restore, so the repository does not come back.
- It refuses, with a reason and without changing anything: a caller that does not own the campaign; a repository that is not on the list; the last repository; and a repository in which a lane still has an open pull request or an active claim.
- A repository that has been removed can be added again only on purpose, by an existing or equally explicit step. Say which.
- Records already in the removed repository stay as they are. The output names the existing issue, so that a person can decide what to do with it.

Acceptance criteria:
- Each rule above is a test. One test removes a repository and then runs ask, answer, retract, push, hold, release and a tick against a recording client, and sees no write to it.
- Campaigns that remove nothing behave exactly as today; the existing tests pass with their assertions unchanged.
- Everything is tested with fixtures and test doubles. No request goes to a real repository's issues, and none to live State. Nothing at all touches Quantum-L9/l9-wip: it is the operator's scratch pad.

## PROPOSAL, not to be built
Write at the end of the lane document, in at most one page: should a campaign write such an issue into a listed repository by default at all? State is the record of campaigns since 2026-12-21. Say who reads the issue today, with file and line; what would break without it; and compare three options: as today, off unless the campaign asks for it, and only in one home repository. Recommend one. The master decides.

## NON-GOALS
- Changing the default, closing or editing existing issues, and removing the mirror.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

The brief ends here. The rest is the builder's.

## WHERE THE CAMPAIGN TOOLS WRITE TO A REPOSITORY

Only three REST calls write, all in `ops/autonomy/cto_claims.py`: `ensure_registry` opens the issue (POST), `_write` posts or edits the campaign's comment (POST or PATCH), and `label` labels a pull request (POST). They are reached as follows. Names, not lines, because lines move.

| Start | Repositories | What it writes | After a removal |
|---|---|---|---|
| `cto_campaign.py decide ask`, `answer`, `route`, `supersede`, `retract`, `push` → `push_ledger` → `put_decisions` | every one on the list | opens the issue when there is none; the campaign's comment | not on the list, so not reached |
| `cto_campaign.py hold`, `release` → `set_campaign_hold` → `set_hold` | every one on the list | the comment | not reached |
| `cto_campaign.py tick` | reads pull requests and notices of the listed ones | nothing | nothing |
| `cto_claims.py register`, `release` (with State on, also `_mirror_registry`) | the one in `--repo` | issue (`register`) and comment | refused, `REPO_REMOVED` |
| `cto_claims.py notice`, `gate-change` | the one in `--repo` | issue and comment | refused |
| `cto_claims.py adopt`, `reclaim`, `adopt-lanes` | the one in `--repo` | the comment (`adopt-lanes`: two) | refused |
| `cto_claims.py label` | the one in `--repo` | labels on a pull request | refused |
| `cto_claims.add_verdict` | its argument | the comment | no tool calls it |

`cto_claims.py check` and `records` only read. `renew` and `expire` write to State, not to the repository. `cto_claims.py` never looked at the campaign's list, so a write could start there; that is why the refusal is in that file too.

## WHAT WAS BUILT

- `cto_campaign.py repo remove --repo <owner/name> --reason <text>`. The caller must be the session that campaign.json names as its CTO. There is no option to name another session.
- **The way back** is `cto_campaign.py repo add --repo <owner/name> --reason <text>`, with the same owner check. The existing step, `init --force`, also works, but it empties the pool, so it is no fair price for one repository. `pool set`, a claim or a restore never puts a repository on the list.
- What cannot be read counts as open: a pull request that does not answer, a pull request number without a known repository, an unreadable registry, State out of reach. Each is a refusal.
- **Which claims are active.** With State off, the issue decides. With State on, State does: its reservations in the repository, and the lanes the issue shows as live unless State has released them. An expired lane stays live in the issue for good, and would otherwise block the removal for good.
- The shorter list is in campaign.json, and State carries that record whole. That is what survives a restart and a State restore.
- GitHub ignores case in a repository name, and so do all of these checks. Every spelling on the list goes at once.
- **The record is an entry in the campaign's decision ledger** (CTO decision AD-R10, after audit finding F2500-1): `repo-change-<n>`, with the action, the repository, the reason, the caller and the time. State carries the ledger, so there is no second file and no new schema. The entry is `retracted` from the start. As an answered decision it would appear in briefs and in memory as the operator's own words.
- The repository leaves the list before the ledger is saved, and the ledger is mirrored only to repositories on the list. So the record never reaches the removed one. The command itself mirrors nothing; the next `decide` command does.
- **How `cto_claims.py` knows.** It gets a campaign id and looks in that campaign's ledger: the one in the current directory, or else the one in State. If the latest entry for the repository is a removal and the list does not name it, the command refuses. That also holds after a restore, and in a directory without the campaign's files.

**What stays open.** With State off, in a directory without the campaign's files, nothing can know of a removal. With State on but out of reach, in such a directory, `register` and `release` stop as they always did; the others go on as today and say on stderr that they could not check. A campaign that removed nothing must keep working then, and the two cannot be told apart.

A directory with an older copy of the campaign's files goes by that copy, even with State on. After a removal, run no campaign command from an old copy: its list still names the repository, so it writes there.

## PROPOSAL: should a campaign write this issue by default?

**Who reads it today**

| Reader | Where | What for |
|---|---|---|
| Launch gate | `ops/autonomy/swarm_role_gate.py`, `read_hold` (553) | a HOLD stops launches and assignments |
| Ready check | `ops/autonomy/cto_campaign.py`, `hold_reader` (8790) | a HOLD stops every ready line |
| Other campaigns | `ops/autonomy/cto_claims.py`, `check` (1344) | which paths another campaign has claimed |
| Tick | `cto_campaign.py`, `campaign_notices` (1348) | notices from other campaigns |
| `decide ask` | `cto_campaign.py`, `mirror_id_check` (4750) | an id that a lost ledger already used |
| `decide show --remote`, `decide restore` | `cto_campaign.py`, `ledger_mismatch` (1269), `restore_ledger` (1291) | compare or rebuild the decisions |
| Master, people | `cto_claims.py`, `read_records` (2241), and the page itself | follow a campaign without State |

**What would break without it.** The last three rows would lose little: `state-restore` already rebuilds campaign and decisions from State. The first four would lose something real, because State does not hold it in a form they read. A HOLD is written only to the issue. So are notices. State has reservations for each repository, but `check` does not read them. A gate that finds no record takes it as "no hold", so simply not writing would switch HOLD off without a word.

**Options**

| | For | Against |
|---|---|---|
| A. As today | nothing to build | opens issues in repositories where the campaign does nothing; that is how this lane came about |
| B. Off unless the campaign asks | no surprise issue | HOLD, notices and overlap go quiet in every campaign that forgets to ask |
| C. One home repository | one issue per campaign; HOLD and decisions need only one copy | overlap and notices are looked up in the repository they concern, so claims still have to be written there |

**Recommendation: C for decisions and HOLD, and claims stay where the work is.** A campaign names one home repository, by default the first on its list. Decisions, pool and HOLD go only there, and the gate, the ready check and the id check read only there. Another repository gets an issue only when a lane registers a claim in it, or someone sends a notice there: when the campaign really does something there. This would have prevented the issue in the scratch repository, and no reader goes blind.

It has to be one change for writers and readers together; the launch gate is among them, so it is a lane of its own. B becomes the better answer once HOLD, notices and overlap are read from State. That is the larger step, and C does not stand in its way.
