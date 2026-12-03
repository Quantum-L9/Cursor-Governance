---
name: Local toolchain manifest
overview: Redefine `requirements-dev.txt` as the local developer toolchain with the
  same pins it already has. `requirements-ci.txt` is already gone, and `pr-repair`
  is already off the Odoo runtime manifest.
todos:
- id: rewrite-dev-manifest
  content: Replace requirements-dev.txt comments with the local-toolchain header;
    keep every pin, including pr-repair
  status: completed
- id: correct-prose
  content: Fix LOCAL_DEV_SETUP and the ci.yml pyyaml comment; append additive_only
    corrections to Makefile, pyproject.toml, and AGENTS.md
  status: completed
- id: guard-and-marker
  content: Lock the requirement lines and the no-CI-install rule in a test; commit
    with ALLOW-ROOT-DELETION for requirements-dev.txt only
  status: completed
isProject: false
built: true
status: built
---

# Redefine the local toolchain manifest

The recommended dependency set is already what this checkout installs. [requirements-dev.txt](requirements-dev.txt) pins `pytest==9.1.1`, `pytest-timeout==2.4.0`, `pytest-cov==5.0.0`, `ruff==0.16.1`, `mypy==2.3.0`, `semgrep==1.171.0`, `pre-commit==4.4.0`, `pyyaml==6.0.3`, `lxml==6.0.2`, `defusedxml==0.7.1`, `requests>=2.28.0`, `MarkupSafe==2.1.5`, `pymssql>=2.3.0`, and the existing `pr-repair` git pin. Those tool versions match [ci/core-toolchain-lock.json](ci/core-toolchain-lock.json). No workflow runs `pip install -r` against either manifest. `requirements-ci.txt` is not in the tree. [tests/test_pr_repair_not_runtime.py](tests/test_pr_repair_not_runtime.py) already keeps `pr-repair` off [requirements.txt](requirements.txt) and on the dev file. [constraints.txt](constraints.txt) already says the same.

Do not add `l9-ci-sdk`, Bandit, pip-audit, or any other CI-only tool. Do not drop or move the `pr-repair` pin. [scripts/pr_repair_adapter.py](scripts/pr_repair_adapter.py) still imports it.

## Rewrite the dev manifest

Replace the body of [requirements-dev.txt](requirements-dev.txt) with the recommended text: local developer and coding-agent toolchain, not installed by Odoo.sh, bootstrapped by `make venv`, versions following the Core lock, CI provisioning its own dependencies. Keep every requirement line byte-for-byte, including the `pr-repair` SHA.

That file is `additive_only` in [ops/config/root-file-protection.json](ops/config/root-file-protection.json). Replacing the current header and per-package comments deletes lines, so the commit message must contain:

`ALLOW-ROOT-DELETION: requirements-dev.txt — comment-only ownership rewrite; every requirement pin is unchanged`

An append-only header would leave the current "DEVELOPER / CI-only" title and "pins match ci.yml" comments in force. The marker is what makes the simplified file legal.

## Correct the leftover ownership sentences

- [docs/LOCAL_DEV_SETUP.md](docs/LOCAL_DEV_SETUP.md) is not protected. Replace the `make venv` paragraph that calls this file the single pin source and names **ruff 0.16.0**. State that `make venv` installs the local toolchain, shared versions follow `ci/core-toolchain-lock.json` (ruff `0.16.1`), and CI jobs install their own pins.
- [.github/workflows/ci.yml](.github/workflows/ci.yml) line 81–82 says the local venv gets `pyyaml` through `pr-repair`. `pyyaml` is a direct pin and that job installs `pyyaml==6.0.3` itself. Correct the comment only.
- [Makefile](Makefile), [pyproject.toml](pyproject.toml), and [AGENTS.md](AGENTS.md) are `additive_only`. Do not rewrite existing lines. Append a short correction on each:
  - Makefile, after the `venv` target: `requirements-dev.txt` is the local toolchain; `ci/core-toolchain-lock.json` owns shared versions; CI does not install that file. The "single pin source" sentence above is superseded. The `lock-deps` note that `pr-repair` is SHA-locked in `requirements.txt` is also superseded.
  - `pyproject.toml`: the "dev/CI-only deps" sentence is superseded the same way.
  - `AGENTS.md`: append after the 2026-11-25 correction. The Tooling SSOT row that calls `requirements-dev.txt` "Dev/CI deps" for GitHub Actions Tier 3 is superseded. Listing it among install sites means `make venv` only. Workflows pin tools themselves and do not read the file. `requirements-ci.txt` stays retired. `pr-repair` stays a local pin.

## Guard

Extend [tests/test_pr_repair_not_runtime.py](tests/test_pr_repair_not_runtime.py) (or a sibling pure-Python test) so the non-comment lines of `requirements-dev.txt` stay exactly the recommended set, the header names the local toolchain, and no file under `.github/workflows/` mentions `requirements-ci.txt` or `pip install -r requirements-dev.txt`. [tests/test_core_toolchain_pins.py](tests/test_core_toolchain_pins.py) already fails a lock-owned pin that drifts.

Run `python3 -m pytest tests/test_pr_repair_not_runtime.py tests/test_core_toolchain_pins.py -q`. Do not run `make venv`; the pins do not change.

## Build evidence (auto)

- detected_at: `2026-11-25T16:29:20Z`
- conversation_id: `bfde0371-9f68-4fdd-8a3e-b878a79cf3a1`
- generation_id: `868f0a06-ebbd-4655-90b9-d67fd122de86`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1/bfde0371-9f68-4fdd-8a3e-b878a79cf3a1.jsonl`
- todos at build time:
- `rewrite-dev-manifest`: completed
- `correct-prose`: completed
- `guard-and-marker`: completed

