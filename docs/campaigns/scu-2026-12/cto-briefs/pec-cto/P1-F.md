# Lane P1-F — worker allow-list rendered from the task's declared commands
Brief-Kind: builder

## EVIDENCE
Ledger D3, G2a, G2b and G3b; issues #1441, #1463, #1464 and #1466.
- PEC workers run in a permission mode that refuses commands the task legitimately needs (E02 `tools/build_rehearsal_venv.py`; scratch under /tmp), with "This command requires approval".
- Worker validation refuses composite commands (`a && b`, pipelines) and cannot rebuild dist/.
- `environment/program-execution/adapters/claude-code/provider.py:74` excludes .l9/ through git exclude in the worker worktree, leaking into the target's state.
- The allow-list is built in `adapters/claude-code/permission_renderer.py` and passed as `--allowedTools`/`--disallowedTools` (provider.py ~317).

## WRITE PATHS
- `environment/program-execution/adapters/claude-code/{provider.py,permission_renderer.py}`. provider.py is also touched by open PR #1486 (timeout classification), so keep your hunks away from it.
- the task-contract field that declares commands, in pec/contracts.py (also touched by open PR #1455, path matching; keep away from path_allowed) and the campaign-source schema (also touched by #1486; add only your field)
- new test `environment/program-execution/adapters/claude-code/tests/test_declared_commands_allowlist.py` and its placeholder `..._audit.py` (module docstring only) in your first push
- `docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md`
- A task declares `allowed_commands`: a list of exact command patterns such as `python3 tools/build_rehearsal_venv.py`, `npm run build`, and composite forms like `make build && make test`. The worker's allow-list is rendered from that declaration plus today's safe defaults.
- Anything outside the declaration and the defaults is still refused. Test both directions with the E02 example: the declared command runs, and an undeclared one is refused.
- Composite commands (G2a) are allowed only when every component is itself declared; a composite with one undeclared part is refused.
- A declared rebuild command (G2b) may write only paths inside the task's write scope. Its outputs are attributed to the task by the existing mediation (coordinate with P1-B via a CTO-QUESTION if you need its mechanism).
- Scratch: the worker gets a task-private scratch directory under the run directory instead of bare /tmp, and that path is in its allow-list.
- G3b: the worker's git exclude of .l9/ is scoped so it cannot hide or leak target files. A test proves a target file under a path the exclude used to cover is still visible to the scope gate.
- check-input refuses an `allowed_commands` entry that is empty, contains a shell metacharacter not in the allowed composite grammar, or names a path outside the repository.
