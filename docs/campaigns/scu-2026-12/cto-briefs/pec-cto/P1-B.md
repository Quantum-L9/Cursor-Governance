# Lane P1-B — mediated, attributed byte-exact writes
Brief-Kind: builder

## EVIDENCE
Ledger D2 and E4; issue #1437.
- The PEC gate refuses "unmediated worktree writes with no root authorization" (`environment/program-execution/scripts/run_campaign.py` ~3938-3986, `integrations/autonomy-control-plane/grant.py:940` `unmediated_changed_paths`). It does this for files a worker produces through the shell (cp/cat), or by running a script, even one the worker wrote with Write.
- A pin move needs about 10 byte-exact copies (2–23 KB each) of authority files at a fixed git revision, plus regenerated compiled goldens. The only sanctioned path today is retyping about 140 KB through Write.
- E4: the rendered worker contract does not state the mediated-write rule. A refusal names only paths, not the writing process (for example "python3 tests/_a04b_helper.py").

## WRITE PATHS
- `environment/program-execution/scripts/run_campaign.py` (the mediation gate only; lane P1-D edits the batch planner in the same file, so keep your hunks away from it)
- `environment/program-execution/integrations/autonomy-control-plane/grant.py` (unmediated-path accounting only)
- the controller operation and CLI in `environment/program-execution/core/program-execution-controller-template/scripts/pec/{controller.py,cli.py}`. Lane P1-E (decisions) touches these files, so keep your hunks local.
- the task-contract field for declared generators, in pec/contracts.py and the campaign-source schema (P1-E and P1-F also touch these; add only your fields)
- new test `environment/program-execution/scripts/tests/test_pec_mediated_writes.py` and the empty placeholder `..._audit.py` (module docstring only) in your first push
- `docs/campaigns/pec-hardening-2026-12/lanes/P1-B.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-B.md`
- A controller-provided operation (for example `pec write-from-git --task <id> --source git:<repo>@<rev>:<path> --dest <repo path>`) writes a file byte-exactly from a git object. The dest must be in the task's write scope. The rev is resolved to a full sha and the source repository must be declared. The operation records an attribution receipt (task, source repo, rev sha, path, blob sha, dest, dest sha256), and the mediation gate counts the write as mediated.
- A task may declare `generators: [{command, outputs: [patterns]}]`. Running a declared generator through the controller attributes its outputs to the task. Outputs must fall inside both the declared output patterns and the task write scope. Any write outside them is refused and named, and the generator's own script must already exist in the base tree or be a mediated write.
- The protection stays: any other untracked, unattributed write is still refused. E4: the refusal names the writing process when it is known (the generator command or the shell command), not only the paths, and the rendered worker contract states the mediated-write rule and lists the two sanctioned operations.
- Tests in both directions: a git-sourced byte-exact write is accepted with a correct receipt (sha256 equals the blob); a dest outside scope is refused; an unknown rev or an undeclared repo is refused; a declared generator's in-scope outputs are accepted; its out-of-scope output is refused with the command named; a plain cp/cat write is still refused.
