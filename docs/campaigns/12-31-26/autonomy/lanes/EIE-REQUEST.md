Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: EIE-REQUEST
Brief-Kind: builder
Brief-SHA256: 1dda369e7bc9a6b7fa7f2936a270f499c931c61e09f9c0fd7ddc89b394530455
Repository: Quantum-L9/Cursor-Governance

# EIE-REQUEST: the EIE reader sends the full v2 request and reads the answer's state first

## CONTEXT
`ops/autonomy/eie_intelligence.py` asks EIE through Gate to converge one repository. EIE's action takes a request of the contract `eie.converge.request/v2` and answers with a `state`. An EIE that has no cartridge for the domain answers normally, with the state `failed` and a reason that says so.

## WRITE PATHS
- `ops/autonomy/eie_intelligence.py`
- `tests/ops/autonomy/test_eie_intelligence.py`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/EIE-REQUEST.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/EIE-REQUEST.md`.

1. The request carries the members of the v2 contract: contract, cartridge with id and version, node, targets, observations, entity, object type, objective and the number of passes. The cartridge version stands in one constant.
2. The reader looks at `state` before anything else. `failed` with a reason that begins with `cartridge_not_found` is "not available", with its own status. Any other `failed` is a refusal and shows its reason. `degraded` is an answer that is marked as incomplete.
3. A caller sees from the status alone whether EIE was not reachable, does not serve the domain, refused, or answered.
4. Claims are built only from an answer, as before.

Acceptance criteria:
- One test for each outcome in 2 and 3, and one for the exact request body.
- The existing tests keep their assertions, apart from the request body.
- No test sends a request.

## Result

- `converge_request` builds the whole v2 body. The cartridge version is the constant `CARTRIDGE_VERSION`.
- The status of a reading is `OK` (answered), `PARTIAL` (answered, the run stopped early), `EIE_NOT_SERVED` (no cartridge for the domain), `REFUSED` (with EIE's reason), `FORBIDDEN` (the caller was refused), `EIE_UNAVAILABLE` (not reached) or `EIE_UNREADABLE` (an answer without a known state or without field evidence).
- Claims are built from `OK` and `PARTIAL` only.
- A call without observations is refused with `REFUSED` and its reason, before any request.
- The body was resolved once with EIE's own request resolver in a local checkout: accepted, with 14 targets.
