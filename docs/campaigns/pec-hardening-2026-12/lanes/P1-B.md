# Lane P1-B — mediated, attributed byte-exact writes

Campaign `pec-hardening-2026-12`. Ledger D2 and E4. Issue #1437. Spec section of the lane brief,
committed verbatim.

## SPEC
Spec file: docs/campaigns/pec-hardening-2026-12/lanes/P1-B.md
- A controller-provided operation (for example `pec write-from-git --task <id> --source git:<repo>@<rev>:<path> --dest <repo path>`) writes a file byte-exactly from a git object. The dest must be in the task's write scope. The rev is resolved to a full sha and the source repository must be declared. The operation records an attribution receipt (task, source repo, rev sha, path, blob sha, dest, dest sha256), and the mediation gate counts the write as mediated.
- A task may declare `generators: [{command, outputs: [patterns]}]`. Running a declared generator through the controller attributes its outputs to the task. Outputs must fall inside both the declared output patterns and the task write scope. Any write outside them is refused and named, and the generator's own script must already exist in the base tree or be a mediated write.
- The protection stays: any other untracked, unattributed write is still refused. E4: the refusal names the writing process when it is known (the generator command or the shell command), not only the paths, and the rendered worker contract states the mediated-write rule and lists the two sanctioned operations.
- Tests in both directions: a git-sourced byte-exact write is accepted with a correct receipt (sha256 equals the blob); a dest outside scope is refused; an unknown rev or an undeclared repo is refused; a declared generator's in-scope outputs are accepted; its out-of-scope output is refused with the command named; a plain cp/cat write is still refused.

## Lane decisions
- covers ledger G P15 (A04c-r4)
