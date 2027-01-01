Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: FILE-LIST
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 888d8f0756d488b864fc859284bbeca5e5ef7b99802ec1de4cd7636c624becd5

# FILE-LIST: the generated file list matches today's tree

## CONTEXT
`filetree.md` is the repository's file inventory. `skills/l9-update-agent-docs/scripts/doc_filetree.py` generates it from the tree, and the README generator reads it.

## WRITE PATHS
- `filetree.md`, written by its generator
- other files that the same generator run writes, if its own rules require them together with `filetree.md`
- `docs/campaigns/12-31-26/autonomy/lanes/FILE-LIST.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/FILE-LIST.md`.

1. The generator writes the file on current main. Nothing in it is edited by hand.
2. A second run changes nothing.
3. The list names tracked files only: no local state, no worktree and no temporary file of this machine.
4. No generator, README or other document changes, unless write paths name it.

Acceptance criteria:
- The generator's own validation and its tests pass.
- Every path in the list exists in the commit, apart from what the generator's format summarises.
- The difference to the old list contains only files that were added, moved or removed since it was last written.
