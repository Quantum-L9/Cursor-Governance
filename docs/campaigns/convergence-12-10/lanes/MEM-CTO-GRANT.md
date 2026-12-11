Brief-Kind: builder

# Lane MEM-CTO-GRANT — master path grant for the Memory CTO (CTO-PATHS-GRANT), 2026-12-11

Repository: Quantum-L9/Cursor-Governance. ARCHITECTURE FROZEN, NO PEC. Data only: no gate, schema or code changes.

Authority: the founder's directive (relayed by the master, 2026-12-11 02:39Z) moves Memory operationalization to the
Memory CTO. The master's answer at 02:45Z fixes the grant's shape: grantor is the master
`session_01X2K62Gh7V5LnmLoJUTdmBV`; grantee is the Memory CTO `session_01X2K62JGXC5EbPGMKJzDqH8`; the file lives in the
Memory CTO's own campaign directory; `pyproject.toml` and `uv.lock` are excluded. The Memory CTO confirmed campaign id
`mem-conv-12-10` and that it reports to the master.

## Deliverable

`docs/campaigns/mem-conv-12-10/cto-grants.json` did not exist on origin/main @45f3e356 (checked with `git ls-tree`).
It now holds exactly one grant in the closed `l9.cto-grants/v1` shape
(`governance/cto-mode/schemas/cto-grants.schema.json`). The grant has no `auditors` field and these paths:

- `ops/memory/**`
- `environment/agents/adapters/claude-code/hooks/*memory*`
- `docs/memory/**`
- `tests/ops/memory/**`
- `ops/config/memory-binding.json`

Excluded and absent in every form: `pyproject.toml`, `uv.lock`, shared skill machinery, global governance, common
runtime contracts and projection infrastructure.

## Why the gate honours this grantor, grantee and campaign

`ops/autonomy/coding_agent_binding_gate.py`:

- `:493-495`: the grant file is `docs/campaigns/{campaign}/cto-grants.json` and is read only at `GRANTS_REF =
  "origin/main"`, so the grant takes effect only after this PR merges.
- `:535-545` `_campaign_id`: the campaign comes from the CTO's own local campaign record. The Memory CTO's record names
  `mem-conv-12-10`, the directory this file lives in.
- `:503-530` `_valid_grant` / `_valid_grant_document`: they require the four grant keys, non-empty strings, a non-empty
  path list, and `campaign` equal to the directory. This file satisfies all of them; the validator run is below.
- `:547-579` `committed_grants`: any malformed file or failed read grants nothing.
- `:582-602` `granted_paths`: a grant counts only when its grantee is this session and its grantor equals the CTO's
  registered reports-to, and never as a self-grant. Here the grantee is the Memory CTO, and the grantor is the master,
  which is its registered reports-to.
- `:676-681` `role_scope_decision`: the reports-to is `reporting_cto_record(...)["cto_session"]`. Each granted pattern is
  matched with `fnmatch.fnmatch(rel, pattern)` or as a directory prefix.

`ops/autonomy/first_publication_gate.py:1602-1640` `_granted_remediation` applies the same grantor and grantee rules at
the verified remote main and the same `fnmatch` semantics (`:1675-1680`).

## How the path forms match (Python `fnmatch`)

`fnmatch` translates `*` to `.*`, so `*` also matches `/`.

- `ops/memory/**`, `docs/memory/**` and `tests/ops/memory/**` match every path below those directories, at any depth.
  This is the intended `**` meaning, honoured as written.
- `ops/config/memory-binding.json` is an exact path.
- `environment/agents/adapters/claude-code/hooks/*memory*` matches the three hooks on main today: `memory_gate.py`,
  `memory_prefetch.py` and `memory_writeback.py`. Because `*` crosses `/`, it would also match a future nested path
  under `hooks/` whose remaining path contains `memory`. No subdirectory exists under `hooks/` on main.
  `fnmatch` cannot express "one level only", so the pattern is kept exactly as the brief lists it. The CTO was asked,
  through a CTO-QUESTION, whether to narrow it to the three file names instead. That would narrow the grant, never
  widen it.

## Validation

- `.venv/bin/python ops/scripts/validate_cto_grants.py --root .` printed `PASS: every campaign cto-grants.json is valid
  (schema and binding-gate shape)` and exited 0.
- `.venv/bin/python -m pytest -q tests/ops/autonomy/test_cto_paths_grant.py
  tests/ops/scripts/test_validate_cto_grants_portable.py` gave 73 passed.

## WRITE PATHS

- `docs/campaigns/mem-conv-12-10/cto-grants.json`
- `docs/campaigns/convergence-12-10/lanes/MEM-CTO-GRANT.md`
