## Set up a machine or workspace

The clone at `~/.cursor-governance` is the governance root. Every workspace reaches it through one
link, `.cursor-commands`.

- First time on a machine, for Cursor: `make -C "$HOME/.cursor-governance" cursor-install`
- Start or repair the open workspace: `make -C "$HOME/.cursor-governance" start WS="$(pwd)"`
- List every other command: `make -C "$HOME/.cursor-governance" capabilities`

After that, each session activates itself. Agents start from `AGENTS.md`; the binding law is
`CANONICAL_LAW.md`.
