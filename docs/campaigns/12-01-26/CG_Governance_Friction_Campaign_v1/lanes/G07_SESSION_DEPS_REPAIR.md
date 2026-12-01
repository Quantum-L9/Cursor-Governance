# Lane G07: Foreground venv repair and Python-minor guard in `session_deps_cloud.sh`

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G07` (SESSION_DEPS_REPAIR), priority P2-MEDIUM, wave 1.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: B1, B6 (venv), T10, B3 (warning).
- Dependencies: none.

## OBJECTIVE

A venv deleted by a container restart is rebuilt only at the next SessionStart, and the background tail can still be running; the `python3 -m venv` fallback uses the host minor (3.13 here) whatever the repository pins; consumer `language: system` hooks run the PATH interpreter.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh:1-38`, `:517` (`uv sync --locked`), `:272-301` (pip path), `:276` (`uv venv`), `:278` (bare `python3 -m venv`), `:685` (detached worker).
- `web/setup.sh:272-277` disclaims consumer toolchains.
- `.pre-commit-config.yaml:55-117` (`language: system`); `ops/scripts/run_pr_precommit.sh:211-225`.

## PROPOSED FIX (one bounded change)

Add a foreground mode `--workspace <repo> --budget 0` that repairs a missing or invalid venv now; the cached-ready check verifies the venv exists, not only the fingerprint; the `python3 -m venv` fallback refuses (and logs) when the host minor differs from `.python-version`/`requires-python`; warn when a consumer hook is `language: system` with a bare `python`/`python3`/`pytest`/`mypy` entry.

## WRITE PATHS

- `environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh`
- `tests/environment/adapters/test_session_deps_cloud.py`

## TESTS

- venv deleted, fingerprint unchanged ⇒ reinstall, not cached ready
- `--budget 0` runs in the foreground and exits non-zero on failure
- fallback with mismatched host minor refuses and logs
- bare-python system hook in a fixture config ⇒ warning

## DECISION

none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
