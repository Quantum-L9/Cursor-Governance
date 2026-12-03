---
name: Severity lookup types
overview: Clear the two basedpyright errors on the severity lookup in scripts/odools_diagnostics.py
  by narrowing the LSP value to int before it is used as a dict key. Behavior stays
  the same.
todos:
- id: narrow-severity
  content: Narrow the severity value to int before the SEVERITY_NAMES lookup in scripts/odools_diagnostics.py
  status: completed
- id: check-test
  content: Run tests/test_odools_diagnostics.py
  status: completed
isProject: false
built: true
status: built
---

# Severity lookup types

`scripts/odools_diagnostics.py` is the Staging copy. Both Problems rows are basedpyright on line 132, not OdooLS. `SEVERITY_NAMES` is `dict[int, str]`. `diagnostic` is an untyped `dict`, so `diagnostic.get("severity")` is `Unknown | None`, which cannot be a key.

```132:132:scripts/odools_diagnostics.py
        "severity": SEVERITY_NAMES.get(diagnostic.get("severity"), str(diagnostic.get("severity"))),
```

In `_row`, replace that expression with a call to a small helper in the same file:

```python
def _severity_name(severity: object) -> str:
    if isinstance(severity, int):
        return SEVERITY_NAMES.get(severity, str(severity))
    return str(severity)
```

Known codes `1`–`4` still become `error`, `warning`, `information`, and `hint`. Any other value, including a missing severity, still becomes `str(severity)`, which is what `.get(..., str(...))` does today.

No other line changes. This is `scripts/`, so no module version bump. `tests/test_odools_diagnostics.py` already asserts severity `1` formats as `[error]` and severity `2` as `[warning]`; run that test only.

## Build evidence (auto)

- detected_at: `2026-11-25T15:46:23Z`
- conversation_id: `564370f4-62a7-443c-b0ff-a36adaa7ea53`
- generation_id: `2aa3ff81-c94f-488b-aa93-a74dd17547b8`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/564370f4-62a7-443c-b0ff-a36adaa7ea53/564370f4-62a7-443c-b0ff-a36adaa7ea53.jsonl`
- todos at build time:
- `narrow-severity`: completed
- `check-test`: completed

