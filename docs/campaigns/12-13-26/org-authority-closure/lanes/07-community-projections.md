# Lane 7 — community files

This repository has no `.l9/org-birth-profile.yaml` requiring a local
`CONTRIBUTING.md`. The local file was removed so GitHub inheritance applies.
`ops/config/root-file-protection.json` no longer registers the removed path.
The runtime contract now checks `governance/community-inheritance.json`.

No local reader required `.github/labels.yml`. The local definition was
removed. Label state is applied remotely. The receipt pins upstream blob
`4b4cf8021ba467e305c825bbfe05a5a6931f4036`.

The organization Copilot file was corrected on the `.github` worktree so it
names organization policy and semantics as the authority. The local Copilot
file is a projection of that correction plus a short Cursor-Governance review
section that cites `rules/*.mdc` as local operating rules.
