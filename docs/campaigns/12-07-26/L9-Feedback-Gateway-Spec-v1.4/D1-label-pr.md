# D1 — label PR draft

Status: prepared. Do not open. Do not push. Opening waits on ruling D1.

Repository: `Quantum-L9/.github`. File: `.github/labels.yml`. The current taxonomy does not define these four names. Append them. Do not delete or rewrite existing labels.

```yaml
- { name: "origin:user", color: "1d76db", description: "User Request" }
- { name: "type:improvement", color: "0e8a16", description: "Improvement to existing functionality" }
- { name: "area:ui", color: "1d76db", description: "User interface" }
- { name: "change:upgrade", color: "5319e7", description: "Explicit upgrade, not a primary type" }
```

Colors follow the families already in that file (`area:*` blue, `type:feature` green, `breaking` purple). The owner may change a color before opening. Descriptions come from `ISSUE_CONTRACT.md`: `origin:user` means User Request, improvement is not a feature, and upgrade is not a primary type.

Proposed PR title: Admit the feedback-gateway pilot labels.

After that PR merges, the org sweep `.github/workflows/sync-labels-all.yml` still covers Quantum-L9 repositories only. The targeted sync, not run in this session, is:

```bash
scripts/sync-labels.sh cryptoxdog/IB-Odoo_19
```

`policies/repo-classes.yml` already lists `cryptoxdog/IB-Odoo_19` under `extra_targets`. That listing is not this sync. Do not create a git ref in `IB-Odoo_19`.
