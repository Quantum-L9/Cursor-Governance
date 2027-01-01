Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: HOME-REPO
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 5c1ae2eaa45deab99540e4592b14c1cd2d8462b81abf79db51e1f3fe4bea42cb

# HOME-REPO: a campaign keeps its decisions and its HOLD in one home repository

## CONTEXT
A campaign can list several repositories. Its registry record (decisions, pool and HOLD) lives in one of them, the home repository, and every reader looks there. This is option C of `docs/campaigns/12-31-26/autonomy/lanes/REPO-DROP.md`.

## WRITE PATHS
- `ops/autonomy/cto_campaign.py`, `ops/autonomy/cto_claims.py`
- `ops/autonomy/swarm_role_gate.py`: only `read_hold` and what it needs
- their existing tests, or new files beside them, under `tests/ops/autonomy/`
- `commands/lcto.md`, `governance/cto-mode/MODE.yaml`: only lines that describe the registry issue or the new option
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/HOME-REPO.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/HOME-REPO.md`.

1. Writers and every reader use the home repository: decisions, pool, hold and release; launch gate, ready check, id check, tick, `decide show --remote` and restore.
2. A home record that is missing or cannot be read is unknown. The launch gate refuses then, with a reason that says what to do. A new campaign gets its home record before its first launch.
3. A HOLD that stands in any repository on the list is carried to the home record, or refuses the launch.
4. A claim or a notice creates an issue only in a repository that the campaign may write to, and never in one that was removed from the list.
5. The home repository is named explicitly when a campaign has more than one. Otherwise the first on the list is the default, and the tool prints which one it took.
6. Existing issues stay as they are.
7. The setting lives where State already carries it and where it survives a restore. No schema file changes.
8. `register` and `release` say that a command goes on only when it does. Removing a repository leaves a record of the removal also when saving the ledger fails.

Acceptance criteria:
- Each numbered rule is a test. The tests for 2, 3 and 4 fail when their rule is taken out.
- In the test for 3, the hold stands only in a repository that is not the home.
- A campaign with one repository behaves as today.
- A campaign that already runs, with one or several repositories, finds its decisions, pool and HOLD without a manual step. The test starts from a record that the earlier code wrote.
- A session with the earlier code and one with this code, in both directions: a test shows what each reads for HOLD.
- `test_a_command_that_state_stops_is_not_said_to_go_on` runs outside the campaign's own folder.
- Everything runs on fixtures and test doubles.

## Result

`Brief-SHA256` covers the text above this section, without its own line.

- **Where the setting lives (rule 7).** The home repository is the first entry of `repos` in the campaign record. State carries that record whole and in order, and `state-restore` writes it back, so the home comes back with it. No schema file changed. Naming another home moves it to the front and adds a `repo-change-<n>` entry to the decision ledger, which State carries too.
- **Naming it (rule 5).** `init --home-repo`, also with `--carry-from`, or later `cto_campaign.py repo home --repo <r> --reason <why>` by the campaign's own CTO. That command mirrors decisions and pool to the new home and sets a standing HOLD there. `init`, `repo`, `decide push`, `hold` and `release` print which repository it is.
- **Writers and readers (rule 1).** `decide`, `hold` and `release` write to the home record. The id check, `decide show --remote` and `decide restore` read it. Notices and claims stay in the repository they are about; the tick reads the notices there.
- **Unknown (rule 2).** Without a record in the home repository the launch gate and `ready-check` refuse, whatever the other repositories hold, and name `cto_campaign.py decide push`. `init` prints that step and does not write the record itself, so calling `init` never opens an issue.
- **Running campaigns.** While the home record is missing or holds no decision, decisions and pool are read from the records an earlier release wrote to the other repositories. The next `decide` command writes the home record. An earlier release wrote to every listed repository, so its campaigns have their home record already and nothing has to be done by hand.
- **HOLD (rule 3).** The gate still looks at every listed repository. A HOLD in any of them refuses, and one that cannot be read refuses too. `release` ends the HOLD wherever it stands. A repository with a HOLD, and the home repository, cannot be removed.
- **Issues (rule 4).** In a repository that is not on the list, or for a campaign that no ledger knows, an existing issue is used and none is opened. With State on, `register` records the claim there and says in one line that no issue was opened. Without State it refuses. A `notice` has no other place and is refused.
- **The record of a change (rule 8).** The ledger entry is saved first, then the list. If either cannot be saved, neither stands. `register` and `release` stop with `STATE_REQUIRED` when State does not answer, and say nothing about going on.

A session with the earlier code beside one with this code: the earlier one reads every listed repository, so it sees a HOLD that this code sets in the home repository. Its own HOLD goes to every repository, and this code sees it. Its `release` stops at the first listed repository that has no record of the campaign; by then the home record is released.

Older tests: several expected a copy of the decisions in every repository, or an issue opened for a repository off the list. They now expect the home record, or start from a repository that has its issue. In `test_cto_ready_head_mismatch.py` and `test_swarm_role_gate_hold.py` a campaign without its home record is now unknown instead of free.

With one rule taken out at a time, these tests of `test_cto_home_repo.py` fail: rule 2: 2, rule 3: 4, rule 4: 6.
