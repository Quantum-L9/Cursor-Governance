# Lane CG-AUD-REC-2: record this campaign's second auditor

Campaign: L9-DOMAIN-OPERATIONALIZATION-01. Assigned by the CTO, session_01X2K62GfAezbcF68WRQL2Li, on 2026-12-31.

Brief-SHA256: 7da6c698a2d504dd90c2bc042318adc03f989361381fdb4f14d7b37b8a8d2f75

The CTO supplied this digest with the brief.

## Objective

A builder may apply an auditor's commit only when `cto-grants.json` on main names that auditor. The record named one
auditor since #2489 (`fa102c28`). The second auditor's tests for #2502 need a second entry. The gate allows two
auditors since #2488.

## The record

The first entry is unchanged. The `grants` list stays empty, so the file grants no path. The new entry:

| Field | Value |
|---|---|
| `session` | `session_01X2K62HiNfcK67NpT32bUwQ` |
| `cto_session` | `session_01X2K62GfAezbcF68WRQL2Li` |
| `author` | `Claude <noreply@anthropic.com>` |
| `brief_sha256` | `196d8e0253d4712a8a9c8ed8c6ef4e71813fda7ac7c843592be81a3b1d1e5190` |

The CTO supplied all four values. The auditor does not write this file. The builder does not have the auditor's brief,
so it did not recompute `brief_sha256`.

Authority, as the CTO's brief quotes it: Master CTO, L-56, 2026-12-31: "For the audit-patch route the second one needs
its own entry in the cto-grants.json of the repository concerned, docs only, grants empty."

## Acceptance criteria

- AC-1: the entry of the first auditor is unchanged, and the file passes the schema and
  `ops/scripts/validate_cto_grants.py`.
- AC-2: the pull request changes only the two files under Write paths.
- AC-3: the merge starts no release and no deployment.

## What the merge starts

Two workflows run on every push to main: `l9-lint-test.yml` and `post-merge.yml`. Other workflows that listen to main
are limited to paths that this change does not touch. None of these releases or deploys. A release needs a new version
in `pyproject.toml`, from which Core's release engine cuts a `v*.*.*` tag. Only that tag, or a run by hand, starts
`l9-release.yml`. The version stays 5.2.1, whose tag exists.

## Write paths

- `docs/campaigns/L9-DOMAIN-OPERATIONALIZATION-01/cto-grants.json`
- `docs/campaigns/L9-DOMAIN-OPERATIONALIZATION-01/lanes/CG-AUD-REC-2.md`

## Not in this lane

Any path grant, the branch of #2502, any change to the schema or the validator, and any other campaign's file.
