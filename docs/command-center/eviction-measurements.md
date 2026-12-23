# Command Center eviction: before and after

Measured 2026-12-22. "Before" is Cursor-Governance at `3ed0bfdef` with the application in
the tree. "After" is Command Center v0.1.1 (`Quantum-L9/l9-command-center` at `2f86b8d6`)
and this repository once the application is removed.

| | Before, inside Cursor-Governance | After, standalone |
|---|---|---|
| Application and schema | 20 files, 5,584 lines here | 0 here. A 184-line read-only client remains |
| Application tests | 1,888 lines here | 0 here. The client's 123-line test remains |
| Tracked files in the repository that ships it | 6,970 | 97 |
| Locked Python packages shipped with it | 130 | 22, development tools included. Two runtime dependencies |
| Image | Shared with the governance MCP. Size NOT MEASURED | 242 MB, local build made before the v0.1.0 release |
| Release workflow, push to `main` | 415 s (run 51055632252, 4.0.1) | 248 s (run 51190334117, 0.1.1) |
| Longest pull-request check | 128 s (`governance-self-check`, #2314) | The one pull-request run read took 53 s in total |
| Agent tools ready | After the governance container's session binding: 88 s cold, 8 s restart (ADR-0061) | 1.4 s from starting the bridge to its `initialize` reply |
| Effect of a governance outage | Page and tools down | None. Both tools answered while the governance MCP returned 502 |

The release and check times are single runs, not averages.

## Evidence that the numbers agree

On 2026-12-22 at 22:55 UTC, with the governance MCP returning 502, the MCP tools, the JSON
API, the export and the page snapshot returned one digest per window:

- `1h`, generated 22:35:52Z: `sha256:dfb2107e6076…`, 16 of 16 repositories collected.
- `today`, generated 21:27:40Z: `sha256:abe008410803…`, 16 of 16 repositories collected.

Both snapshots were taken before the v0.1.1 deployment and survived it.

## Left behind on purpose

The `Dockerfile` still installs `gh` and creates the old snapshot mount point. Nothing uses
them. The file is add-only
([root-file-protection.json](../../ops/config/root-file-protection.json)), so removing the
lines needs a human `ALLOW-ROOT-DELETION`.
