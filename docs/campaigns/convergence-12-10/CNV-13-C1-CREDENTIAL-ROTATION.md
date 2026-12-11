# CNV-13 — coordinated C1 credential rotation (legacy L9 stack), 2026-12-10

Lane CNV13-ROTATION-PROC. This document is a procedure only. Nothing in it has
been executed. It holds no credential value, no IP address, and no excerpt of
an env file, compose file or diagnostic dump. Keys are named, files are given
as `path:line`, and every value in a command is a placeholder.

The operator runs every C1 step (`ssh c1`, rule 93). The `.env` and compose
files on C1 are protected (rules 90/93): only the operator edits them, after an
explicit `APPROVE` for this change. Agents have no C1 access, write no secret
store, and deploy nothing.

## 0. Scope and verdicts

| # | Credential | Exposed in | Live owner (server side) | Verdict |
|---|---|---|---|---|
| 1 | Legacy Neo4j password (user `neo4j`) | private `Quantum-L9/L9_Original_Repo` @`661178ea`: `TODO.md:276`, `deploy/c1/scripts/Deep_MRI_Results.md:510`, `agents/cursor/cursor_neo4j_query.py:71-74`, `agents/cursor/docs/CURSOR-MEMORY-CLIENT.md:436-439`; one agent transcript | container `l9-neo4j` (auth store in its data volume) | **Legacy.** This is not the Memory graph (`l9-memory-graph-neo4j`). None of the four Infisical `cursor-governance/prod` Neo4j names matched it by hash (prior recon lane). |
| 2 | `L9_EXECUTOR_API_KEY` | `Deep_MRI_Results.md:497` @`661178ea`; one agent transcript | env of container `l9-api`, checked as a Bearer token (`api/auth.py:44-45,86`) | **Legacy** L9 API key. |
| 3 | Postgres password inside `MEMORY_DSN` | `Deep_MRI_Results.md:509` (and `:528`) @`661178ea`; one agent transcript | container `l9-postgres`, role `${POSTGRES_USER}` from the C1 `.env` | **Legacy, not live Memory.** Evidence follows. |

### Why (3) is legacy

Fixed-string presence counts on `Deep_MRI_Results.md` @`661178ea` (counts only;
no line was printed):

| Marker | Count |
|---|---|
| `@l9-postgres` | 2 (both on DSN lines, `:488` and `:509`) |
| `l9-graphiti-memory-postgres` | 0 |
| `L9_MEMORY_POSTGRES_DSN` | 0 |

- Live Memory reads `L9_MEMORY_POSTGRES_DSN`, not `MEMORY_DSN`. It connects to
  `l9-graphiti-memory-postgres` (database and role `l9_memory`, no published
  port). Sources: `Quantum-L9/l9-graphiti-memory` `.l9/deployment.yaml:46-50`,
  `:125-127`, and `RUNBOOK.md` §B (`:645-675`).
- `MEMORY_DSN` is the legacy stack's DSN. `docker-compose.prod.yml:114`
  (service `l9-api`) and `:191` (service `l9-mcp-memory`) in
  `L9_Original_Repo` interpolate it from `POSTGRES_USER` and
  `POSTGRES_PASSWORD`. `.env.vps.template:10-16` declares those keys.
- Memory CTO answer (CTO ANSWER, 2026-12-10): the live
  `L9_MEMORY_POSTGRES_DSN` is in Infisical project slug
  `l9-graphite-memory-4b-bv` (name `l9-graphite-memory`), environment `prod`.
  Evidence is l9-deploy run 48622463207, step "Render runtime secrets", which
  runs `scripts/infisical-oidc-env.sh` (l9-deploy
  `.github/workflows/deploy-dispatch.yml:224-228`). This repository records the
  same project at `ops/secrets/infisical-cursor-governance.yaml:317-327`.
- **Defect, owned by Memory:** `l9-graphiti-memory` `RUNBOOK.md:659,669`
  spell the project `l9-graphiti-memory` (the slug is
  `l9-graphite-memory-4b-bv`), and `--projectId` there is a placeholder.
  `RUNBOOK.md:37` `l9/memory/postgres_dsn` is a legacy path that l9-deploy
  does not read.

Consequence: this rotation does not touch live Memory. Memory `/readyz` is a
"must stay healthy" check (§5), not a rotation target.

## 1. Consumers

Keys are named only. "UNKNOWN (owner)" means this lane could not verify it, and
names who can. Paths without a repository prefix are in `L9_Original_Repo`.

### 1.1 Legacy Neo4j password

| Consumer | Where it reads the value | Evidence | Status |
|---|---|---|---|
| `l9-neo4j` server | auth store in its data volume. `NEO4J_AUTH` (built from the `NEO4J_PASSWORD` key in C1 `.env`) is only the **initial** password: "Setting `NEO4J_AUTH` does not override the existing authentication" (Neo4j Operations Manual, Docker introduction) | `docker-compose.yml:75-78` | rotate in the server (§3.2) |
| `l9-api` | `NEO4J_PASSWORD` key, env_file `.env` | `docker-compose.prod.yml:109-120` | recreate |
| `l9-mcp-memory` | `NEO4J_PASSWORD` key, env_file `.env` | `docker-compose.prod.yml:186-197` | recreate |
| `l9-bootstrap` (one-shot) | `NEO4J_PASSWORD` key | `docker-compose.prod.yml:65-73` | next run only |
| C1 deploy script | `NEO4J_PASSWORD` key | `deploy/c1/scripts/c1-deploy-update.sh:246,467,476` | reads `.env`; nothing to do |
| Cursor helper (operator workstation) | `NEO4J_PASSWORD` key | `agents/cursor/cursor_neo4j_query.py:71-74` | UNKNOWN where it is set (operator) |
| CG `ops/graphiti/docker-compose.yml` (`graphiti-neo4j-cursor`, `graphiti-mcp-cursor`) | `NEO4J_PASSWORD` key from `graphiti.env` | CG `ops/graphiti/docker-compose.yml:3,11-16,34-41`, `ops/graphiti/config-docker-neo4j.yaml:34` (protected) | separate Neo4j instance. Whether it runs on C1 today and whether it holds the same value is UNKNOWN (operator: §3.0 hash pre-check) |
| AWS SM `openclaw-igorbot/neo4j` (`password`) | igorbot `bin/secure-env.sh:122-130` and `/opt/igorbot/.env` (igorbot `deploy.sh:43,89,248-259`) | CG `ops/secrets/openclaw-igorbot.registry.yaml:310-320` | igorbot runs its **own** `neo4j-l9` (igorbot `graphiti/docker-compose.yml:12-17,41-43`) on its own VPS. Whether the value is the same is UNKNOWN (operator; no AWS SM binding on this surface) |
| `l9-graphiti-mcp` | `NEO4J_AUTH` of `$NEO4J_CONTAINER`, **default `l9-memory-graph-neo4j`** | `l9-graphiti-memory` `tools/ci/c1_graph_ops.sh:43,166-178` | **Correction to prior recon:** it is not a consumer of `l9-neo4j` unless `NEO4J_CONTAINER` is overridden. No workflow overrides it (`git grep NEO4J_CONTAINER` finds only the script). It needs no step, only the §5 verification. |
| Infisical `cursor-governance/prod` `NEO4J_PASSWORD`, `L9_MEMORY_NEO4J_PASSWORD`, `L9_MEMORY_GRAPH_NEO4J_PASSWORD`, `CEG_NEO4J_PASSWORD` | — | CG `ops/secrets/infisical-cursor-governance.yaml:46,101,106,118` | **no match** by hash (prior lane). Not a store of this credential, so leave it alone. |
| GitHub Actions `NEO4J_PASSWORD` (L9_Original_Repo) | documented only; no workflow reads it | `.github/CI-SECRETS.md:17,39` | UNKNOWN whether it exists (operator: REST `actions/secrets` returns 403 on this surface) |

### 1.2 `L9_EXECUTOR_API_KEY`

| Consumer | Where | Evidence | Status |
|---|---|---|---|
| `l9-api` (verifier) | env via env_file `.env` | `api/auth.py:44-45`, `docker-compose.prod.yml:109-110` | recreate |
| `l9-mcp-memory` | env_file `.env` (same file) | `docker-compose.prod.yml:186-187` | recreate (it inherits the whole `.env`) |
| Cursor memory client (operator workstation) | process env | `agents/cursor/cursor_memory_client.py:182` | UNKNOWN where it is set (operator) |
| Scripts and tests that call the legacy API | process env | `scripts/memory/*.py`, `scripts/e2e_test_GODMODE.sh`, `scripts/deployment/sync_local_env_to_vps.sh`, `mcp_memory/tests/verify_main_pipeline_e2e.py` | used manually; update the operator env |
| `deploy/k8s/helm/l9-platform/values.yaml` | k8s values | — | not deployed on C1 (UNKNOWN, operator) |
| Infisical | — | `capability_bind.py --list` does not list `L9_EXECUTOR_API_KEY`, and CG `infisical-cursor-governance.yaml` has no such name | not in the CG inventory. Other Infisical projects: UNKNOWN (operator) |
| AWS SM | — | `readme/adr/0067-aws-secrets-manager-integration.md` names the key | UNKNOWN whether a secret exists (operator; no AWS binding here) |
| GitHub Actions | no workflow references `secrets.L9_EXECUTOR_API_KEY` in L9_Original_Repo, l9-deploy, igorbot, l9-graphiti-memory or CG | grep of `.github/` | none referenced |

### 1.3 Postgres password in legacy `MEMORY_DSN`

| Consumer | Where | Evidence | Status |
|---|---|---|---|
| `l9-postgres` server | role `${POSTGRES_USER}`. `POSTGRES_PASSWORD` is only the image's **initial** password, and an existing data directory keeps its own (same rule as Neo4j) | `docker-compose.yml:42-50` | rotate in the server (§3.2) |
| `l9-api` | `MEMORY_DSN`, interpolated from `POSTGRES_USER` and `POSTGRES_PASSWORD` | `docker-compose.prod.yml:113-114` | recreate |
| `l9-mcp-memory` | same | `docker-compose.prod.yml:190-191` | recreate |
| `l9-bootstrap` | `POSTGRES_PASSWORD` | `docker-compose.prod.yml:68` | next run only |
| C1 `.env` literal keys | `MEMORY_DSN`, `DATABASE_URL` may hold the value literally as well | `.env.vps.template:10-11` | the operator edits all such keys (§3.3) |
| Migrations | `scripts/vps/run_migrations.sh` | reads `MEMORY_DSN` | nothing to do |
| GitHub Actions `MEMORY_DSN` | documented only | `.github/CI-SECRETS.md:14,36` | UNKNOWN whether it exists (operator) |
| live Memory | separate role, database and container | §0 | **not a consumer** |

UNKNOWN, owner operator: which compose file and project is live on C1. The
repository's base `docker-compose.yml` names the service `neo4j` with no
`container_name`, but the live container is `l9-neo4j`, so the deployed files
may differ from the repository. §3.0 finds the live file from container labels.

## 2. Order, and why

One window. The three credentials share consumers (`l9-api` and
`l9-mcp-memory` read all three from one `.env`), so one recreate of each
consumer picks up all three values. Rotating them one by one would need three
restarts.

1. **Pre-check (read-only).** Confirm by hash that each live value is the
   exposed one, find the live compose file, and back up `.env`. If a hash does
   not match, stop for that credential: the exposed value is not live, so
   record it and rotate nothing.
2. **Generate the new values** on C1 into root-only files on tmpfs. They are
   never shown.
3. **Change the server credentials** (Postgres role, then Neo4j user). Pooled
   sessions that are already authenticated survive, and new connections that
   carry the old value start failing. That is the intended cut-over: the old
   value stops working the moment it is rotated.
4. **Edit `.env`** (operator, protected) with all three new values.
5. **Recreate the database containers** (`l9-postgres`, `l9-neo4j`). Their auth
   lives in the data volumes and does not change, but `docker inspect` still
   shows the exposed value in their env until they are recreated. Doing this
   before the apps means the apps reconnect once, not twice.
6. **Recreate the consumers in dependency order:** `l9-mcp-memory`, then
   `l9-api` (the API depends on memory), then `nginx` only if its health check
   fails. A plain `docker restart` does **not** re-read `env_file`; use
   `up -d --force-recreate --no-deps`.
7. **Verify (§5),** then update off-box stores (AWS SM, GitHub, the operator
   workstation) only where §3.0 proved they hold the same value.

**Split-brain is avoided** because no consumer is given the new value before
the server accepts it (step 3 comes before steps 4 to 6), and no consumer keeps
the old value once its container is recreated. Infisical holds none of these
three values (§1), so it has no staged copy to drift.

**Downtime:** the legacy API cannot open new database connections between
steps 3 and 6. Run them back to back; that is seconds plus container start
time. Zero downtime would need a second role or user and a cut-over, which
this legacy stack does not justify. Live Memory is unaffected throughout.

## 3. Operator steps on C1 (`ssh c1`)

Shell hygiene for the whole window: `set +o history`. Never `cat`, `echo` or
`printenv` a value to the terminal. Each command below prints a hash, a count,
a name or a status, never a value. New values are hexadecimal
(`openssl rand -hex 32`), so they need no quoting in SQL, Cypher, `.env` or an
HTTP header. This follows the `l9-graphiti-memory` `RUNBOOK.md` §B step 4/5
convention (`:645-675`), adapted here; that runbook covers first-time
provisioning, and no rotation runbook exists in any repository read.

### 3.0 Pre-check and backup

```bash
set +o history
umask 077; install -d -m 700 /run/l9-rotate

# Live compose file, project and service names, from container labels:
for c in l9-api l9-mcp-memory l9-postgres l9-neo4j; do
  docker inspect "$c" --format '{{.Name}} {{index .Config.Labels "com.docker.compose.project.config_files"}} {{index .Config.Labels "com.docker.compose.service"}}'
done

# Key NAMES present in the live .env (no values):
grep -n -o -E '^(MEMORY_DSN|DATABASE_URL|POSTGRES_USER|POSTGRES_PASSWORD|NEO4J_PASSWORD|L9_EXECUTOR_API_KEY)=' <LIVE_DIR>/.env

# Backup of .env, root-only, never displayed:
install -m 600 <LIVE_DIR>/.env /root/l9-env.pre-cnv13.$(date -u +%Y%m%dT%H%M%SZ)
```

Hash pre-check. The operator places each **exposed** value in a 0600 file
under `/run/l9-rotate/` (`exposed-neo4j`, `exposed-executor`, `exposed-pg`),
using an editor and never a command line. The live value is hashed inside its
container:

```bash
# (1) Neo4j: exposed, live env, and a real login with the env value
sha256sum < /run/l9-rotate/exposed-neo4j | cut -c1-64
docker exec l9-neo4j sh -c 'printf %s "${NEO4J_AUTH#*/}" | sha256sum | cut -c1-64'
docker exec l9-neo4j sh -c 'cypher-shell -u "${NEO4J_AUTH%%/*}" -p "${NEO4J_AUTH#*/}" "RETURN 1" >/dev/null 2>&1 && echo login-ok || echo login-fails'

# (2) Executor key
sha256sum < /run/l9-rotate/exposed-executor | cut -c1-64
docker exec l9-api sh -c 'printf %s "$L9_EXECUTOR_API_KEY" | sha256sum | cut -c1-64'

# (3) Postgres
sha256sum < /run/l9-rotate/exposed-pg | cut -c1-64
docker exec l9-postgres sh -c 'printf %s "$POSTGRES_PASSWORD" | sha256sum | cut -c1-64'
```

Proceed per credential only when the hashes are equal, and for Neo4j only if
the login also prints `login-ok`. If the env hash matches but the login fails,
the live password was already changed. Record that and do not rotate.

Repeat the same hash on each off-box store before deciding whether it is in
scope: the AWS SM `openclaw-igorbot/neo4j` `password`, the `NEO4J_PASSWORD` key
in igorbot `/opt/igorbot/.env`, CG `graphiti.env` and the
`graphiti-neo4j-cursor` env. Read each through its CLI piped straight into
`sha256sum`.

Also confirm that Postgres will not log the `ALTER ROLE` statement:

```bash
docker exec l9-postgres sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "SHOW log_statement"'
```

Expected: `none` or `mod`. If it is `ddl` or `all`, set it to `none` for the
window first (operator decision), because PostgreSQL documents that an
`ALTER ROLE … PASSWORD` can be recorded in the server log.

### 3.1 Generate new values

```bash
for n in neo4j executor pg; do openssl rand -hex 32 | tr -d '\n' > /run/l9-rotate/new-$n; chmod 600 /run/l9-rotate/new-$n; done
```

### 3.2 Server-side changes (back to back with 3.3 and 3.4)

Postgres. The SQL travels on stdin over the container's local socket, as in
`l9-graphiti-memory` `RUNBOOK.md` §B step 4 (`:645-655`). Syntax per
PostgreSQL 16 `ALTER ROLE name [ WITH ] PASSWORD`; sessions that are already
authenticated stay open.

```bash
{ printf 'ALTER ROLE CURRENT_USER WITH PASSWORD '\'''; cat /run/l9-rotate/new-pg; printf "';\n"; } \
  | docker exec -i l9-postgres sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d postgres'
```

Neo4j. The user changes its own password with `ALTER CURRENT USER SET PASSWORD
FROM … TO …`, which is routed to the `system` database (Neo4j Operations
Manual, manage users). The old value comes from the container's own env, and
the statement arrives on stdin:

```bash
{ printf "ALTER CURRENT USER SET PASSWORD FROM '"; docker exec l9-neo4j sh -c 'printf %s "${NEO4J_AUTH#*/}"'; printf "' TO '"; cat /run/l9-rotate/new-neo4j; printf "';\n"; } \
  | docker exec -i l9-neo4j sh -c 'cypher-shell -u "${NEO4J_AUTH%%/*}" -p "${NEO4J_AUTH#*/}" -d system'
```

Executor key: it has no server-side store. The value is only the `l9-api` env
(§3.3).

### 3.3 Edit the protected `.env` (operator, after `APPROVE`)

In `<LIVE_DIR>/.env`, using an editor (no `sed -i` with a value on the command
line), set the `POSTGRES_PASSWORD`, `NEO4J_PASSWORD` and `L9_EXECUTOR_API_KEY`
keys to the contents of `/run/l9-rotate/new-pg`, `new-neo4j` and
`new-executor`. If the key-name grep in §3.0 showed literal `MEMORY_DSN` or
`DATABASE_URL` keys, replace the password part of those as well. Do not edit
the compose files: they interpolate from `.env`.

### 3.4 Recreate the databases, then the consumers

```bash
cd <LIVE_DIR>
docker compose -f <LIVE_COMPOSE> up -d --force-recreate --no-deps <POSTGRES_SERVICE> <NEO4J_SERVICE>
docker compose -f <LIVE_COMPOSE> up -d --force-recreate --no-deps <MCP_MEMORY_SERVICE>
docker compose -f <LIVE_COMPOSE> up -d --force-recreate --no-deps <API_SERVICE>
```

The service names come from the `com.docker.compose.service` labels printed in
§3.0.

### 3.5 Off-box stores (only those whose hash matched in §3.0)

- AWS SM `openclaw-igorbot/neo4j`: on the igorbot host, run the same
  `ALTER CURRENT USER` against `neo4j-l9`. Then update the secret (operator:
  `aws secretsmanager put-secret-value --secret-id openclaw-igorbot/neo4j
  --secret-string file://<0600 JSON file>`) and the `/opt/igorbot/.env` key,
  then `systemctl restart openclaw`. That instance is independent, so it is a
  window of its own.
- GitHub Actions `MEMORY_DSN` and `NEO4J_PASSWORD` in L9_Original_Repo, if
  present: update them through the repository settings, or delete them (no
  workflow reads them).
- Operator workstation env (`cursor_memory_client.py`, `cursor_neo4j_query.py`,
  scripts): set the new values from the secure store the operator uses.

## 4. Agent steps (names only)

| Step | Command | Prints |
|---|---|---|
| Confirm which names exist in the governed inventory | `"$GOV/.venv/bin/python" "$GOV/ops/secrets/capability_bind.py" --list`, filtered for `NEO4J_PASSWORD` and `L9_EXECUTOR_API_KEY` | names |
| Confirm a name binds | `capability_bind.py --check NEO4J_PASSWORD` | bound/source |
| Infisical sync | **none**. None of the three rotated values lives in Infisical (§1). No agent write is needed, and none is authorized on this lane. | — |
| Post-rotation hash parity with Infisical | the Infisical Neo4j names must still not match the old value and must not equal the new one, because they belong to other instances | match / no match |

**Gap (owner: Cursor-Governance):** `capability_bind.py` has a values-off CLI
(`--check`, `--list`, `--for-host`; `ops/secrets/capability_bind.py:536-560`)
but no hash-compare mode, and a swarm child may not run an inline Python
program. The "match / no match" comparison over `capability_bind.bind()` has no
governed CLI today. Until one exists, cross-store hash parity is the operator
`sha256sum` comparison in §3.0 and §5.

## 5. Post-rotation verification

`<OLD>` / `<NEW>` below are the files `/run/l9-rotate/exposed-*` and
`/run/l9-rotate/new-*`. Each value enters the container on stdin, never on the
host command line.

| Check | Command (C1) | Expected |
|---|---|---|
| Neo4j old rejected, new accepted | `docker exec -i l9-neo4j sh -c 'read -r P; cypher-shell -u neo4j -p "$P" "RETURN 1"' < <OLD or NEW neo4j>` | auth failure / `1` |
| Postgres old rejected, new accepted | `docker exec -i l9-postgres sh -c 'read -r P; PGPASSWORD="$P" psql -h localhost -U "$POSTGRES_USER" -d postgres -Atc "select 1"' < <OLD or NEW pg>` | auth failure / `1` |
| Executor old rejected, new accepted | build a 0600 header file `Authorization: Bearer ` plus the value, then `curl -s -o /dev/null -w '%{http_code}\n' -H @<header file> <L9_API_LOCAL_URL>/<AUTHED_ROUTE>` | `401`/`403` / `200` |
| L9 API health | `curl -fsS <L9_API_LOCAL_URL>/health` (`api/server.py:3067`) | ok |
| Consumers healthy | `docker ps --filter name=l9- --format '{{.Names}} {{.Status}}'` | all `healthy`, per the rule 93 baseline |
| graphiti-mcp unaffected | `l9-graphiti-memory` `tools/ci/c1_graph_ops.sh verify-graphiti-mcp` (it binds `l9-memory-graph-neo4j`) | pass |
| Memory unaffected | `curl -fsS http://localhost:8200/readyz` (`l9-graphiti-memory` `RUNBOOK.md:764`) | 200, status ok |
| Exposed value gone from container metadata | the §3.0 env-hash commands on `l9-neo4j`, `l9-postgres`, `l9-api` | hash ≠ exposed hash, hash = `new-*` hash |
| Store parity | the hash of each updated off-box store equals the hash of its `/run/l9-rotate/new-*` | equal |

`<L9_API_LOCAL_URL>` and `<AUTHED_ROUTE>` are UNKNOWN to this lane. The
operator takes them from the live compose ports and `api/agent_routes.py`.

Close the window: `shred -u /run/l9-rotate/*; rmdir /run/l9-rotate; set -o history`.
Keep the `.env` backup until the rollback window ends, then `shred -u` it.

## 6. Rollback

Rollback restores the **exposed** value, so use it only to restore service,
and then schedule the rotation again at once. Run it before §5's
`shred`, while the `exposed-*` and `new-*` files still exist.

| Credential | Rollback |
|---|---|
| Neo4j | `ALTER CURRENT USER SET PASSWORD FROM '<new>' TO '<old>'` in the same stdin form as §3.2 (the container env now carries the new value, and the old value comes from `exposed-neo4j`), restore `.env` from the §3.0 backup, then §3.4 |
| Postgres | `ALTER ROLE` back to the old file in the same stdin form, restore `.env`, then §3.4 |
| Executor key | restore `.env` from the backup, then recreate the API and MCP-memory services |
| Partial failure inside the window | the `.env` backup restores all three keys at once. Reverse only the server changes already applied; check each with the §5 login tests first |

## 7. Open items

| Item | Owner |
|---|---|
| Live compose file, service names, `<L9_API_LOCAL_URL>` | operator (§3.0 labels) |
| Hash identity of AWS SM `openclaw-igorbot/neo4j`, igorbot `.env` and CG `graphiti.env` vs the exposed Neo4j value | operator |
| Existence of GitHub Actions secrets `MEMORY_DSN` / `NEO4J_PASSWORD` in L9_Original_Repo (REST 403 here) | operator |
| Executor key in any Infisical project other than `cursor-governance`, or in AWS SM | operator |
| Governed hash-compare CLI over `capability_bind` | Cursor-Governance |
| `RUNBOOK.md:659,669` project spelling; `:37` legacy path | Memory (l9-graphiti-memory) |
| Purging the exposed values from `L9_Original_Repo` (the dump file is still on its default branch) | operator decision; outside this lane |

Sources read: `Quantum-L9/L9_Original_Repo` @`661178ea` and HEAD `d398d7f`;
`Quantum-L9/l9-graphiti-memory` @`383efa4`; `Quantum-L9/igorbot` @`d943e79`;
`Quantum-L9/l9-deploy` @`6a20f6b`; this repository @`715f4869`. Official docs:
Neo4j Operations Manual (manage users; Docker introduction) and PostgreSQL 16
`ALTER ROLE`. Context7 was unavailable (not authorized), so the official pages
were used instead.
