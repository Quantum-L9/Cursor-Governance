## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md`
- A task declares `allowed_commands`: a list of exact command patterns such as `python3 tools/build_rehearsal_venv.py`, `npm run build`, and composite forms like `make build && make test`. The worker's allow-list is rendered from that declaration plus today's safe defaults.
- Anything outside the declaration and the defaults is still refused. Test both directions with the E02 example: the declared command runs, and an undeclared one is refused.
- Composite commands (G2a) are allowed only when every component is itself declared; a composite with one undeclared part is refused.
- A declared rebuild command (G2b) may write only paths inside the task's write scope. Its outputs are attributed to the task by the existing mediation (coordinate with P1-B via a CTO-QUESTION if you need its mechanism).
- Scratch: the worker gets a task-private scratch directory under the run directory instead of bare /tmp, and that path is in its allow-list.
- G3b: the worker's git exclude of .l9/ is scoped so it cannot hide or leak target files. A test proves a target file under a path the exclude used to cover is still visible to the scope gate.
- check-input refuses an `allowed_commands` entry that is empty, contains a shell metacharacter not in the allowed composite grammar, or names a path outside the repository.
