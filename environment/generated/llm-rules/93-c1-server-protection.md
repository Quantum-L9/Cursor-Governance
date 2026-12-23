---
description: 'C1 server protection: no Docker, deploy, or .env changes and no remote git operations without explicit user approval.'
---

# C1 Server Protection Rules

> **Memory writes:** C1 memory endpoints are **deprecated** — use Graphiti (`03-graphiti-memory.mdc`). C1 infra protection rules below still apply for Docker/deploy.

## 🚨 ULTRA-CRITICAL: Docker File Protection

**Effective: 2026-01-31**

### ALL Docker Files Are PROTECTED

**NO TOUCH without EXPLICIT authorization:**
- `docker-compose.yml`
- `docker-compose.*.yml`
- `Dockerfile`
- `Dockerfile.*`
- `.env`
- `.env.*`
- Any file in `deploy/` related to Docker/containers

**Before ANY modification:**
1. **STOP** — Do not proceed
2. **ASK** — "This is a protected Docker file. Do I have explicit approval to modify?"
3. **WAIT** — Only proceed after receiving explicit "APPROVED" or "YES"

---

## 🚨 ULTRA-CRITICAL: Git Operations on VPS/Remote

**NO git push/pull on remote servers without EXPLICIT approval:**
- `git push` — REQUIRES explicit approval
- `git pull` — REQUIRES explicit approval  
- `git reset` — REQUIRES explicit approval
- `git checkout` on remote — REQUIRES explicit approval

**Before ANY git operation on VPS/C1:**
1. **STOP** — Do not proceed
2. **ASK** — "This requires git operation on C1. Do I have explicit approval?"
3. **WAIT** — Only proceed after receiving explicit "APPROVED" or "YES"

---

## C1 Server Baseline (2026-01-31)

**Git commit:** `c07d0c96`

### Container Configuration (9 total)

| Container | Port Binding | Status |
|-----------|-------------|--------|
| l9-api | 127.0.0.1:8000->8000/tcp | healthy |
| l9-mcp-memory | 127.0.0.1:9002->9002/tcp | healthy |
| l9-neo4j | 127.0.0.1:7474->7474/tcp, 127.0.0.1:7687->7687/tcp | healthy |
| l9-postgres | 127.0.0.1:5432->5432/tcp | healthy |
| l9-redis | 127.0.0.1:6379->6379/tcp | healthy |
| l9-nginx | 0.0.0.0:80->80/tcp | running |
| l9-grafana | 127.0.0.1:3000->3000/tcp | healthy |
| l9-jaeger | 127.0.0.1:6831, 127.0.0.1:14268, 127.0.0.1:16686 | healthy |
| l9-prometheus | 127.0.0.1:9090->9090/tcp | healthy |

### Baseline Verification

Any deviation from this baseline = something is wrong.

**To verify baseline:**
```bash
ssh c1 "docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'"
```

The 2026-01-31 container table is a historical snapshot. Access is below.

## C1 SSH access (2026-12-02)

`ssh c1` is the access command. Host `c1` in `~/.ssh/config` is `root` at `46.62.243.82` with identity `~/.ssh/Hetzner-C1`. The Apple SSH agent holds the unlocked key. Confirmed `ssh -o BatchMode=yes c1` returned `ok` on 2026-12-02 after the operator added the identity. The loaded fingerprint is `SHA256:F2Kdeeeh36Vnqsn/U0zJssW1ABcXTtGIeTF56NTRISE`.

This Mac's OpenSSH is 10.5 and does not honor `UseKeychain`. A passphrase prompt means the Apple agent does not have the key. Stop and ask the operator to run this in their own terminal:

```bash
ssh-add --apple-use-keychain ~/.ssh/Hetzner-C1
```

They type the passphrase. The agent does not. After a reboot the agent is empty until they run that command again. `SSH_AUTH_SOCK` must be the Apple launchd socket, not the 1Password agent socket.

Do not use the 1Password SSH agent. Do not open 1Password. Do not use `~/.ssh/Hetzner-C1-nopass`. Do not log in as `actions`. Do not copy the key or its passphrase into `.env` or Infisical.

This section is authentication only. It does not authorize Docker, deploy, git, or file changes on C1.

---

## Deploys through l9-deploy (2026-12-23) — CANONICAL_LAW §6.2.25

The operator's chat instruction naming the product and the host, once the agent has
recorded it in the version's pull request, is the approval for a deploy that
`Quantum-L9/l9-deploy` carries out, on C1 and C2 alike, safe repeats of the same release
included, unless the operator set a limit such as "once only". Do not ask again. A merge
that starts the release of such a product, a version bump above all (§6.2.25 item 9),
starts its deploy, so it needs the same instruction: a general order to merge,
`/l9-pr-remediation` included, is not enough. The instruction approves nothing else in
this rule: Docker and environment files, git on a server, and any command you would run
on a server yourself still need the approval above.

---

## Lesson Learned

**2026-01-31:** Agent modified docker-compose.yml on C1 without authorization, changing port binding from `127.0.0.1:9002` to `0.0.0.0:30902`. This violated protected file rules and required rollback.

**Root cause:** Agent attempted to "fix" a connection issue by modifying infrastructure instead of asking for guidance.

**Prevention:** These rules are now LOCKED. No Docker/infrastructure modifications without explicit approval.

<!-- generated-from: rules/93-c1-server-protection.mdc; do-not-edit -->
