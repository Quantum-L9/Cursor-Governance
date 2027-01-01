Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: REGISTRY-STATE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 566c4567b339e8834a4c4a8d74f3b6ce2fa10ab122ed09126c57449b0b3c58ef

# REGISTRY-STATE: campaign records live in State, and a registry issue only in a private repository

## CONTEXT
`ops/autonomy/cto_claims.py` and `ops/autonomy/cto_campaign.py` keep campaign records: claims, decisions, pool and HOLD. State holds the campaign record with decisions and pool, and the claims. A registry issue is the second place. With this lane State is the home of all of them when the State backend is on, and a registry issue is written only in a repository that is private.

## WRITE PATHS
- `ops/autonomy/cto_claims.py`, `ops/autonomy/cto_campaign.py`, `ops/autonomy/cto_state_backend.py`
- `ops/autonomy/swarm_role_gate.py`: only `read_hold` and what it needs
- `tests/ops/autonomy/test_cto_registry_state.py` (new) and the existing tests of these files
- `commands/lcto.md`, `governance/cto-mode/MODE.yaml`: only lines that describe the registry
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/REGISTRY-STATE.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/REGISTRY-STATE.md`.

1. Every write to a registry issue, the opening of one included, goes through one place. It reads the repository's visibility first and writes only when the answer is private. Public, or no answer, is a refusal with a line that says so and what to do.
2. With the State backend on, claims, decisions, pool and HOLD are written to State, and the command succeeds without a registry issue. An entry that State has no place for is refused in a repository that is not private. The text of a decision is kept only in State; a registry issue gets its id, state and date.
3. HOLD is its own object `hold` in the campaign's scope, under the admitted session-aggregate schema, in its list `holds`. No schema file changes. `hold` and `release` write State first and fail loudly when that write fails.
4. The launch gate and the ready check read HOLD from State and from every registry record that exists. Either place that says HOLD holds. "Not found" in State means never held only when State answered so.
5. State without an answer is a refusal that names State as the reason. The one launch that the present rule allows while State gives no answer stays, and only when the last known HOLD answer is of the same age limit and says "not held".
6. The gate's time limit follows a measurement of opening the port and one read, and lies inside the hook's registered time.
7. `check` finds overlapping claims in State as well as in registry issues.
8. With the State backend off, everything works as before in a private repository.
9. Existing registry records stay as they are. No command edits or deletes one in a repository that is not private.

Acceptance criteria, each a test:
- For every command that writes a registry record: with a public repository, and with an unreadable visibility, no write request is sent.
- A campaign whose repositories are all public registers, decides, sets its pool, holds, releases, launches and passes the ready check, with State on.
- A HOLD in an old registry record still stops a launch, and `release` ends it for the gate without editing that record.
- A session with the earlier code and one with this code, in both directions: a HOLD that either sets stops the other, or the lane document names the case where it cannot and says what the CTO does.
- Rules 3, 5, 6 and 7 hold.
- Everything runs on fixtures and test doubles.
