# Lane SEMGREP-AST-ROUTING-003

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, NIGHTLY-FIXES. Builder: b3. Spec as handed over by the CTO (SPEC-IN-PR).

## Spec (CTO)

"Nightly semgrep: rule AST-ROUTING-003 count rose 0→1 in environment/agents/tools/test_validators.py. Acceptance: the finding is fixed in code, not suppressed (no nosemgrep, no allowlist, no baseline row); semgrep with that rule returns 0 on the file; the file's tests stay green. HAZARD: never RUN environment/agents/tools/test_validators.py in a tree lacking commit 34ba5ce3 (main has it)." Read the rule's text first; if the rule itself is wrong for this file, that is a CTO-QUESTION, not a suppression.

## Builder record

- **Rule:** `l9.routing.hardcoded-peer-node-url` (canonical `AST-ROUTING-003`, l9-ci-sdk `l9_ci/rulesets/semgrep/python/l9-routing.yml`). It matches `http://[a-z0-9-]+:8000|https://[a-z0-9-]+\.internal` outside `monkeypatch.setenv/setattr`, "narrowed by code shape, never by path", so tests are in scope. The count rose 0→1 because the matching line arrived in `34ba5ce3` (#1301, VALIDATOR-A4); it matches the rule's `:8000` alternative.
- **Hit:** `environment/agents/tools/test_validators.py:190`, case `A4-J2 JSON loopback memory httpUrl refused`, literal `http://localhost:8000/mcp`.
- **Why the rule is not wrong here, and why the change keeps the test intent:** the case proves that validator rule A4 refuses a loopback memory `httpUrl`. `validate_agents.py` detects loopback by host token (`LOOPBACK_TOKENS = ("127.0.0.1", "localhost")`), never by port, so the `:8000` port (the L9 peer-node port shape the rule guards) is incidental. The literal becomes `http://localhost:8765/mcp`: still loopback, still refused, no longer peer-node shaped.
- **No suppression:** no `nosemgrep`, allowlist, baseline row or rule change.

## Acceptance evidence

- Semgrep with the SDK `l9-routing.yml` rules on the file: 1 finding (line 190) before the change, 0 findings and 0 errors after.
- `environment/agents/tools/test_validators.py` (tree contains `34ba5ce3`): 30/30 passed, including A4-J2.
- Full suite NOT RUN (gate).
