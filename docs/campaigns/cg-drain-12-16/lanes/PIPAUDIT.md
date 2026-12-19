# Lane PIPAUDIT — cg-drain-12-16: the PR security gate audits `requirements/*.lock`

Campaign: cg-drain-12-16 (DR17 item 5, one bounded fix lane under DR13).
Repository: Quantum-L9/Cursor-Governance. Read-only: Quantum-L9/gate_sdk.
Master CTO: session_0144YsS2LFjbsxeV43XGghwv.

## Fact

`ops/scripts/run_pr_security.sh` `run_pip_audit` (at base `79e3f9d`, :467-516):

- triggers only when a changed file is root `uv.lock`, `pyproject.toml`,
  `requirements.txt`, `requirements.lock`, `requirements-*.txt` or
  `constraints.txt`;
- audits only root files (`uv.lock`, then `requirements.txt`,
  `requirements.lock`, `requirements-ci.txt`) and otherwise exits 2 with
  "no supported lockfile";
- so a repository whose locks live in `requirements/*.lock` (such as
  Quantum-L9/gate_sdk) cannot pass the gate. No test covers pip-audit.

## Spec

1. Trigger: a changed `requirements/*.lock` or `requirements/*.txt` file
   triggers `run_pip_audit`, alongside the existing root patterns.
2. Inputs: when no root lockfile exists, every `requirements/*.lock` file is
   passed to ONE pip-audit invocation as repeated `-r <file>`. The root order
   (`uv.lock`, `requirements.txt`, `requirements.lock`, `requirements-ci.txt`)
   is unchanged and still takes precedence.
3. Error text: "no supported lockfile" names the patterns it looked for.
4. A real vulnerability still fails the gate. Nothing is weakened and no
   ignore list is added.
5. New test `tests/ops/scripts/test_pr_security_pip_audit.py`, with fake `uv`,
   `uvx` and `pip-audit` on PATH recording argv, proves:
   (a) a workspace with only `requirements/a.lock` and `requirements/b.lock`
   invokes pip-audit with both `-r` files; (b) a root `uv.lock` still wins;
   (c) no lockfile at all exits 2 with the new text; (d) a pip-audit failure
   fails the step.
6. Demonstration: `run_pr_security.sh` in gate mode against a scratch copy of
   Quantum-L9/gate_sdk main `398e3f0` with a changed `requirements/*.lock`;
   the line showing pip-audit ran on those files is quoted in the PR body.
7. Targeted tests pass; the full suite is reported NOT RUN (gate).

## Write paths

- `ops/scripts/run_pr_security.sh`
- `tests/ops/scripts/test_pr_security_pip_audit.py`
- `docs/campaigns/cg-drain-12-16/lanes/PIPAUDIT.md`

## Non-goals

No other scanner changes, no vulnerability ignore list, no gate weakening.

Decisions: DR13, DR17.
