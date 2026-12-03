# Dependabot updates closed unmerged (2026-12-02)

Closed by the Cursor-Governance CTO on the master's ruling under OP-DELEGATE (owner, 2026-12-02: "Close dependabot PR's?"). Reason: they cannot merge until the Dependabot `GH_TOKEN` secret exists (the memory lifecycle proof fails closed with `NOT_RUN: Dependabot run lacks GH_TOKEN` since #1333, merged in train B), #1202 is superseded by CG-PIN's `uv.lock` (#1331), and they held the drain open. No `@dependabot ignore` was used. These are the updates they carried, so none is lost.

## #1200: actions-minor-patch group (head 2df61b7e281e9d690a0bc0f37b84ae34c5e14658)

| Action | From | To | Files |
|---|---|---|---|
| `github/codeql-action/init` | v4.39.3 `33d7b85da1a04171e211befe2c739303b9a4c066` | v4.39.5 `915412ff23e8b7659517e607487dbeae018f2934` | `.github/workflows/codeql-reusable.yml` |
| `github/codeql-action/analyze` | v4.39.3 `33d7b85da1a04171e211befe2c739303b9a4c066` | v4.39.5 `915412ff23e8b7659517e607487dbeae018f2934` | `.github/workflows/codeql-reusable.yml` |
| `actions/dependency-review-action` | v5.0.0 `a1d282b36b6f3519aa1f3fc636f609c47dddb294` | v5.0.1 `bbc44d14a204704ccc493733616cd1e93a0321ec` | `.github/workflows/supply-chain.yml` |

## #1201: reusable CodeQL workflow pin (head a4417d65f525cf8b576e2630827829229bd7aa13)

`Quantum-L9/Cursor-Governance/.github/workflows/codeql-reusable.yml` from `24f0c4db99ba3ba170e5f872cd1c402684e47b81` to `4e5c78a2e4f8cd31b2535d5f6f0a4dbfcb8c3268`, in `.github/workflows/codeql-nightly.yml` and `.github/workflows/codeql.yml` (callers' inputs and comments unchanged).

## #1202: python-minor-patch group (head 4864fa0dbf9f00c368e59882ffe8999305877f2c)

| Package | From | To |
|---|---|---|
| pydantic | 2.14.3 | 2.14.4 |
| pyyaml | 6.0.3 | 6.0.4 |
| langgraph | 1.2.22 | 1.2.24 |
| boto3 | 1.44.3 | 1.44.9 |
| claude-agent-sdk | 0.2.182 | 0.2.187 (`pyproject.toml`) |

Lock: `uv.lock`, superseded by CG-PIN (#1331).

## Re-opening

The GitHub docs do not say whether Dependabot reopens a version-update pull request for the same version after a plain close (checked 2026-12-02: the "Managing pull requests for dependency updates" page and the "Dependabot pull request comment commands" page; stored preferences are documented only for the `@dependabot ignore` commands). If no fresh pull request appears after the secret is provisioned, apply these updates from this record.
