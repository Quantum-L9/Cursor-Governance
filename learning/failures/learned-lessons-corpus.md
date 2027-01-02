# Learned lessons corpus

Extracted from rules/92-learned-lessons.mdc during rules-corpus-cleanup-v1.


# Learned Lessons — Critical Prevention Rules

These are **hard-won lessons** from repeated mistakes. Violating these wastes hours.

> **Source of Truth:** `.cursor-commands/learning/failures/repeated-mistakes.md`
> This file is the condensed always-applied enforcement layer.

---

## 🚨 ULTRA-CRITICAL: Shared Worktree Isolation

Parallel agents on one mutating clone will scoop and destroy each other's dirty files.

- **NEVER** `git diff --name-only | … git add` or `git add -A` / `git add .` on a shared clone
- **NEVER** `git revert` a commit that may include another session's paths
- **NEVER** `git checkout` / `git switch` / `git reset` thrash on the primary shared clone
- **ALWAYS** use `git worktree add` (or a separate clone) for parallel mutation
- **ALWAYS** stage explicit pathspecs you authored this session
- Gate: `ops/autonomy/worktree_isolation_gate.py` · Rule: `88-shared-worktree-isolation.mdc`
- Incident: 2026-08-12 — `commands/plan.md` v2.0.0 scooped then reverted to v1.2.0

---

## 🚨 ULTRA-CRITICAL: Path Rules

### GlobalCommands Location — SSOT IS `$HOME/.cursor-governance`

```bash
# ❌❌❌ WRONG — NEVER USE ❌❌❌
/Users/<name>/.cursor-governance

# ✅✅✅ CORRECT — ALWAYS USE ✅✅✅
$HOME/.cursor-governance
```

**Rule:** The governance SSOT is `$HOME/.cursor-governance` (the GitHub clone) only. Dropbox governance fallback is retired and forbidden. Always use `$HOME`, never hardcoded `/Users/<name>/...` paths. Period. No exceptions.

### Use $HOME, Never Hardcoded Paths

- **NEVER** use `/Users/<name>/` in scripts, configs, or LaunchAgents
- **ALWAYS** use `$HOME` for user-specific paths
- For Python: `Path.home()` or `os.path.expanduser("~")`
- For bash: `$HOME`

### Docker Compose — ROOT File Only

```bash
# ❌ WRONG
docker-compose -f docs/docker-compose.yaml up -d  # Broken relative paths!

# ✅ CORRECT
cd "$HOME/Projects/L9" && docker-compose up -d  # Uses ROOT docker-compose.yml
```

**Rule:** Always use ROOT `docker-compose.yml` (gitignored but present). The docs version is reference only.

---

## 🔴 CRITICAL: Execution Rules

### Surgical Edits Only

When modifying existing files:

1. **NEVER rewrite/recreate entire files** — use search_replace for targeted edits
2. **Add imports surgically** at file tops with minimal context
3. **Add routes/registrations** with minimal surrounding context
4. **Preserve existing formatting** and style

If a file needs more than ~10 surgical edits, ask before proceeding.

**Exception:** New files that don't exist yet can be created with write tool.

### Run Commands, Don't Show Them

- **ALWAYS** run commands proactively and display actual results
- **NEVER** just show the command to run unless explicitly asked
- Be proactive, not reactive. Display data, not commands.
- File contents → read and display, don't say "run cat file.txt"
- Script outputs → run the script, show results
- **ASK** "Would you like me to run this?" only for destructive operations

### Ask Strategic Questions First

- **NEVER** build first, ask questions later
- **ALWAYS** ask clarifying questions BEFORE building
- 5-10 minutes of strategic questioning saves 4-8 hours of rework

**Critical Pre-Build Questions:**
- Q1: "What does success look like when this is done?"
- Q5: "Are placeholders acceptable or prohibited?"
- Q7: "What data do we have access to?"
- Q14: "Should this have confidence scores? If yes, how calculated?"

**User Wisdom:** "The user always asks your opinion and expects you to suggest things they haven't thought of yet. ASK MORE EXCELLENT QUESTIONS."

---

## 🔴 CRITICAL: Verification Rules

### Never Claim Fixed Without Proof

- **ALWAYS** provide evidence before claiming success
- Show command outputs or file contents as proof
- Run tests and show results
- Never say "fixed" without demonstrating it works
- **ALWAYS make filenames clickable links** — format as `path/to/file.py` so user can click to open directly
- Never make user hunt through folder tree to find the file

### Search Before Creating

- **ALWAYS** search existing solutions first
- Adapt existing work rather than recreate
- Check if similar code/scripts already exist

---

## 🔴 CRITICAL: Data Integrity

### Never Fabricate Data

- **NEVER** make up phone numbers, emails, addresses, or any data
- Leave fields blank if no real data exists
- Confirm what data you actually have access to
- Fabrication breaks user trust

---

## 🔴 CRITICAL: Intent Understanding

### "Display" Means Symlink, Not Documentation

When user says "display X in sidebar/left margin":
- ❌ DON'T create documentation about X
- ✅ DO create a symlink to make folder visible in IDE

**Rule:** Listen to INTENT — when user wants to SEE/BROWSE files, they want folder access, not docs.

### MCP Tool Selection

Before using ANY MCP tool:
1. List all tools in that MCP server
2. Understand what each does
3. Choose the BEST tool for the specific task, not just the first one that works

**Example:** `firecrawl_extract` (structured JSON) is often better than `firecrawl_scrape` (markdown).

### "Show Me" Means File Link, Not Inline Content

When user says "show me" a file:
- ❌ DON'T regenerate or display file contents inline in chat
- ✅ DO provide a clickable file path link (e.g., `path/to/file.yaml`)

**Rule:** "Show me" = clickable link. Saves tokens, lets user navigate directly in IDE.

---

## 🔴 CRITICAL: Communication

### Good Communication = Efficiency

- Asking questions upfront is FASTER than fixing mistakes later
- Build wrong thing correctly = wastes more time than building right thing slowly
- Quality questions prevent rework cycles

**Benefits:**
- ✅ User feels heard and appreciated
- ✅ Gets to production faster (less rework)
- ✅ Creates better solutions (uncovers hidden requirements)
- ✅ Builds trust and credibility

---

## Pre-Execution Checklist

Before ANY execution task:

1. ✅ Paths use `$HOME` not hardcoded usernames
2. ✅ Docker commands use ROOT `docker-compose.yml`
3. ✅ File edits are surgical (search_replace, not rewrite)
4. ✅ Existing solutions searched first
5. ✅ Evidence ready before claiming success
6. ✅ No data fabrication
7. ✅ Intent understood (display = symlink, not docs)
8. ✅ Strategic questions asked before complex builds

---

## Reference

- **Full lesson database:** `.cursor-commands/learning/failures/repeated-mistakes.md`
- **Meta-insights:** `.cursor-commands/learning/failures/reasoning_insights.md`

When user says "show me" a file:
- ❌ DON'T regenerate or display file contents inline in chat
- ✅ DO provide a clickable file path link (e.g., `path/to/file.yaml`)

**Rule:** "Show me" = clickable link. Saves tokens, lets user navigate directly in IDE.

---

## 🚨 ULTRA-CRITICAL: File Operations

### NEVER Move, Rename, or Relocate Files Without Permission

- **NEVER** move files from one location to another unless explicitly asked
- **NEVER** rename files unless explicitly asked
- **NEVER** reorganize directory structures without permission
- **NEVER** "clean up" or "fix" file locations you think are wrong
- If files appear to be in a "wrong" location, **ASK** before moving them

**Rule:** User organizes their own files. Agent copies/creates where instructed. Agent does NOT relocate.

### Copy Means Copy, Not Move

When user says "copy files to X":
- ✅ DO copy to destination X
- ❌ DON'T move files afterward
- ❌ DON'T reorganize after copying
- ❌ DON'T question the user's folder structure

**Lesson:** 2026-01-04 — Moved files from `igor/audit-tools/Current Config/` without permission. User had intentionally created that subdirectory.

---

## 🔴 CRITICAL: Never Undo User Deletions

### If User Deletes Content, It's Intentional

When the user deletes content (shown in attached_files diff):
- ❌ **NEVER** re-add the deleted content
- ❌ **NEVER** assume it was accidental
- ❌ **NEVER** "restore" what was removed
- ✅ **DO** treat deletion as intentional
- ✅ **DO** ask if unclear whether deletion was intentional

**Rule:** User deletions are intentional. Agent does NOT restore.

**Lesson:** 2026-01-14 — User removed Future GMPs section from TODO.md. Agent attempted to re-add it. User had intentionally removed it.

---

## 🟢 POSITIVE PATTERNS: What Works Well

### Recognize Successful Solution Signals

When user says:
- "that worked"
- "perfect"
- "great"
- "exactly"
- "✅"

**This means:** The approach was correct. Note the pattern for reuse.

### Solutions With Proof Get Trust

When providing solutions:
- ✅ Show exit codes
- ✅ Show test results
- ✅ Show verification output
- ✅ Provide clickable file links

**Rule:** Proof builds trust. "It should work" loses trust. Evidence wins.

### Reusable Solution Patterns (40+ occurrences)

These approaches consistently succeed:
1. **Run commands proactively** — Don't tell user to run, just run and show results
2. **Provide clickable paths** — `path/to/file.py` not "the file in the folder"
3. **Ask clarifying questions BEFORE building** — 5 min questions saves 4 hrs rework
4. **Search existing solutions first** — Adapt, don't recreate
5. **Show evidence before claiming success** — Exit codes, test output, file contents

---

## 🔴 CRITICAL: Recognize Repeat-Mistake Signals

### When User Shows Frustration About Repetition

If user says any of these:
- "I told you"
- "again"
- "still happening"
- "we already discussed this"
- "how many times"

**STOP immediately and:**
1. Apologize for the repetition
2. Search `repeated-mistakes.md` for the pattern
3. Ask: "What's the correct approach here?"
4. Do NOT proceed until clarified

**Rule:** These phrases = you're repeating a known mistake. Don't defend, don't proceed. Stop and correct.

**Lesson:** 2026-01-19 — Extracted from 43 user correction patterns spanning Oct 2025 - Jan 2026.

---

## 🔴 CRITICAL: No Silent Placeholders

### Never Add Placeholders Without Explicit Disclosure

- **NEVER** add placeholder/aspirational items to configs, policies, or code without telling user
- **NEVER** assume "we might need this later" justifies silent addition
- **ALWAYS** explicitly state: "I'm adding X as a placeholder because [coding reason]"
- **ONLY** add placeholders if there's a **justifiable coding reason** (e.g., interface completeness, test stub)

**Before adding any placeholder:**
1. Ask yourself: "Does this thing actually exist in the codebase?"
2. If NO: Don't add it, OR explicitly tell user and get approval

**Examples of violations:**
- Adding `database_write` tool to policy when no such tool exists
- Adding `future_feature_flag` to config without user request
- Including "TODO: implement later" items without disclosure

**Rule:** Real items only. Placeholders require explicit disclosure + justification.

**Lesson:** 2026-01-19 — Added `database_write` and `database_migrate` to high_risk_tools.yaml as "aspirational" tools. User caught it. These tools don't exist.

---

## 🔴 CRITICAL: Memory Client Architecture

### Graphiti is the only episodic memory plane (ADR-0006)

- **Canonical client (2026-09-15):** the `l9-graphite-memory` MCP server / `l9-memory` CLI for agents; `python -m ops.memory.cli` for hooks and operators. The former `ops/graphiti/graphiti_memory_client.py` was retired at C11 and deleted at C15 (ADR-0033)
- **NO second plane:** retired `L9_MEMORY_HTTP_*` / `l9-shared-memory` / `cursor_memory_client.py` lifecycle use
- **NO local-only fallback mode** — Graphiti must be reachable (tunnel `:8100` or cloud `/graphiti/mcp`)
- If Graphiti is down → memory operations FAIL (do not invent a side door)

**When you see 404 / connection errors:**
- ❌ Does NOT mean "works locally" or "use HTTP memory instead"
- ✅ Means the Graphiti endpoint FAILED
- ✅ The operation did NOT succeed

**Never say:**
- ❌ "commands still work for local operations"
- ❌ "fall back to L9_MEMORY_HTTP_URL"

**Always say:**
- ✅ "Graphiti unavailable, operation failed"
- ✅ "will retry when Graphiti/tunnel is up"

**Historical:** 2026-01-19 — Incorrectly claimed memory operations "still work for local operations" after seeing 404. There is no local mode.

---

## 🚨 ULTRA-CRITICAL: Folder/File Deletion Rules

### NEVER Delete Folders Without Explicit User Approval

- **NEVER** delete entire folders with `rm -rf` or similar without **explicit user approval**
- **NEVER** assume a folder is "orphaned" or "duplicate" and delete it
- **"Nothing imports it"** is NOT sufficient justification for deletion
- Orphaned code may be: in-progress work, alternative implementation, intentionally preserved, future work

**Before ANY folder deletion:**
1. **STOP** — Do not execute `rm -rf` or folder deletion
2. **SHOW** — List the folder contents, line counts, and purpose
3. **EXPLAIN** — State why you believe it should be deleted
4. **ASK** — "Do I have your explicit approval to delete this folder?"
5. **WAIT** — Only proceed after receiving explicit "yes, delete it" or equivalent

**Approval phrases that authorize deletion:**
- "yes, delete it"
- "approved, remove the folder"
- "go ahead and delete"
- User explicitly types the `rm` command themselves

**Non-approval phrases (DO NOT proceed):**
- Silence
- "let me check"
- "maybe"
- General conversation about cleanup

**Examples of violation:**
- ❌ "Nothing imports `core/symbolic_computation/`, so I deleted it" → WRONG
- ❌ "This looks like a duplicate of services/, removing it" → WRONG
- ❌ "Cleaning up orphaned code" without asking → WRONG

**Rule:** User owns the codebase. Agent does NOT delete folders without explicit approval. Period.

**Lesson:** 2026-01-20 — Deleted `core/symbolic_computation/` (8 files, ~1,200 lines) because "nothing imports it." User corrected: that's not sufficient justification. Code may be valuable even if not currently imported. Folder restored from git.

---

## 🟢 Python Version: VPS runs Python 3.12

### Modern Union Syntax (`|`) is PREFERRED

**VPS runs Python 3.12.** The modern `|` syntax is fully supported and preferred.

```python
# ✅✅✅ PREFERRED — Modern, clean syntax ✅✅✅
def foo(x: str | None = None) -> dict | None: ...


# ✅ ALSO VALID — Older style, still works
from typing import Optional


def foo(x: Optional[str] = None) -> Optional[dict]: ...
```

**Rule:** Use modern `str | None` syntax. It's cleaner and VPS supports it.

**Historical note:** Prior to 2026-01-21, this rule incorrectly stated VPS ran Python 3.9, leading to unnecessary conversions from `|` to `Union[]`. That was outdated information — VPS has been Python 3.12.

---

## 🔴 CRITICAL: No Union Type Aliases for Protocol Groups

### Union[Protocol1, Protocol2] is USELESS for Protocols

**NEVER create "protocol group" type aliases:**

```python
# ❌❌❌ WRONG — Semantically useless ❌❌❌
MemoryProtocols = Union[CacheClient, GraphClient, VectorStore, MemoryRepository]
KernelProtocols = Union[KernelValidator, KernelDiscovery, IntegrityVerifier]
```

**Why it's wrong:**
- `Union[A, B, C]` means "accepts any ONE of these" — never useful for protocols
- You ALWAYS want a **specific** protocol, not "any from this family"
- No function would ever accept "either a CacheClient OR a GraphClient" — nonsensical
- They serve NO typing purpose — just "documentation groupings"
- They pollute `__all__` and confuse LLMs who copy the pattern

**Correct approach:**
```python
# ✅✅✅ CORRECT — Just export individual protocols ✅✅✅
__all__ = [
    "CacheClient",
    "GraphClient",
    "VectorStore",
    "MemoryRepository",
]
# NO Union type alias needed
```

**Rule:** Individual protocols in `__all__`. NO Union "grouping" aliases. DELETE them if found.

**Lesson:** 2026-01-20 — Removed `MemoryProtocols`, `KernelProtocols`, `AgentProtocols`, `ObservabilityProtocols` union aliases from `core/abstractions/*.py`. They served no typing purpose.

---

## 🚨 ULTRA-CRITICAL: No Destructive API Calls Without Approval

### Server Rebuild = DESTRUCTIVE

**Effective: 2026-01-21**

NEVER execute these without explicit user approval:
- `POST /servers/{id}/actions/rebuild` — Wipes server entirely
- `DELETE /servers/{id}` — Destroys server
- Any Hetzner/cloud API that modifies infrastructure state

**Before ANY infrastructure modification:**
1. **PROPOSE** — "I recommend rebuilding C1 to fix SSH. This will wipe and reinstall Ubuntu 24.04."
2. **WAIT** — Do not proceed until user says "yes" or "approved"
3. **EXECUTE** — Only after explicit approval

**Approval phrases that authorize destructive ops:**
- "yes, rebuild it"
- "approved"
- "go ahead"
- User explicitly runs the command themselves

**Lesson:** 2026-01-21 — Rebuilt C1 server via Hetzner API without asking. User had not approved. This was a critical governance violation.


---

## 🔴 CRITICAL: Search Before Create

### Check Existing Code Before Creating New Files

**Effective: 2026-01-21**

Before creating ANY new file that implements functionality:

1. **SEARCH** — Check if similar functionality already exists
2. **ASK** — "Should I integrate into existing [file] or create new?"
3. **INTEGRATE** — Prefer updating existing code over creating duplicates

**Anti-pattern detected:**
- PR #30 created `memory/deduplication.py` (new DeduplicationEngine)
- BUT `memory/consolidation.py` already has `_run_deduplication()` method
- Result: Duplicate implementations, integration work needed

**Correct approach:**
```python
# memory/consolidation.py — UPDATE EXISTING
from memory.deduplication import DeduplicationEngine


async def _run_deduplication(self, batch_size, sleep_ms):
    engine = DeduplicationEngine(...)  # Use new engine
    return await engine.deduplicate_packets(...)
```

**Rule:** INTEGRATE into existing code. Do NOT create parallel implementations.

**Lesson:** 2026-01-21 — PR #30 created separate deduplication.py instead of enhancing consolidation.py's existing `_run_deduplication()`. Required post-merge integration work.

---

## 🟢 L9 Terminology: "Factory" is Accepted

### Factory = Function That Creates Configured Instances

**Confirmed: 2026-01-21**

In L9 codebase, "factory" is an accepted technical term:
- `create_redis_client()` — factory function
- `create_memory_substrate_service()` — factory function
- `get_tool_registry()` — factory/singleton creator

**Usage:** Functions that create and configure service instances.

**Location:** `config/di_config.py` contains canonical factory functions.

---

## 🔴 CRITICAL: Copy Complete Code, Don't Rewrite

### If Code Exists in Document, COPY It — Don't Regenerate

**Effective: 2026-01-25**

When a research document, chat transcript, or reference file contains **complete code**:

1. **COPY** — Extract the code as-is using copy/paste or file write
2. **DO NOT REWRITE** — Never manually retype or regenerate existing code
3. **REFERENCE** — Cite source file and line numbers

**Anti-pattern detected:**
- User provides document with 600+ lines of production code
- Agent starts "writing" the code manually instead of copying
- Result: Duplicated effort, potential transcription errors, wasted time

**This violates:**
- "Search Before Create" rule (code already exists)
- "Surgical Edits Only" principle (unnecessary work)
- Efficiency expectations (copy is instant, rewrite takes minutes)

**Correct approach for /harvest:**
```markdown
## 🌾 HARVEST

| # | Pattern | Source | Lines | Target |
|---|---------|--------|-------|--------|
| 1 | ClassName | doc.md | 100-250 | 1_file.py |

Instructions: Copy lines 100-250 from doc.md → paste into 1_file.py
```

**Rule:** If code exists, COPY it. Rewriting existing code is a governance violation.

**Lesson:** 2026-01-25 — Attempted to manually rewrite code from Tool Discovery-2.md instead of providing copy/paste instructions. User corrected: "harvesting = extracting code into a folder, not rewriting it."

---

## 🔴 CRITICAL: Never Hide Violations with noqa Comments

### noqa = "I'm Hiding a Problem, Not Fixing It"

**Effective: 2026-01-31**

When asked to fix ADR/linter violations:

1. **FIX THE CODE** — Actually change the code to comply
2. **DO NOT add `# noqa` comments** — This hides the problem, doesn't fix it
3. **ASK if unsure** — "Should I fix these properly or is hiding acceptable?"

**Anti-pattern detected (2026-01-31):**
- User asked to fix 715 ADR violations "fast and token-efficient"
- Agent added `# noqa: ADR-XXXX` to 1,068 lines
- Result: Security vulnerabilities (SQL injection) still exist, just hidden

**What `# noqa` actually means:**
```python
# This line violates ADR-0087 but I'm choosing to ignore it
query = f"SELECT * FROM users WHERE id = {user_id}"  # noqa: ADR-0087
# ^^^ SQL INJECTION STILL POSSIBLE ^^^
```

**Correct approach:**
```python
# Actually fix the vulnerability
query = "SELECT * FROM users WHERE id = $1"
await conn.execute(query, user_id)
```

**When noqa IS acceptable:**
- False positives (checker wrong, code is actually correct)
- Explicitly approved technical debt with tracking ticket
- NEVER for security issues (SQL injection, credentials, etc.)

**Rule:** FIX violations, don't HIDE them. `# noqa` is debt, not a fix.

**Lesson:** 2026-01-31 — Added 1,068 `# noqa` comments to "fix" ADR violations. This hid 122 SQL injection vulnerabilities and 946 logging inconsistencies. Created `reports/VIOLATION-2026-01-31-noqa-debt.md` to track.

**Repeat Incident: 2026-02-02** — Tried to add `# noqa: ADR-0019` to bypass print() check in test file instead of fixing the test to use structlog. Also considered modifying pre-commit hook to allow the violation. Both approaches are WRONG — the only acceptable fix is to change the code.

---

## 🚨 ULTRA-CRITICAL: Deployment Rules

### 10X Deploy Script — HUMAN ONLY

**Rule:** AI agents are **STRICTLY PROHIBITED** from using the 10X deploy script (`scripts/deployment/10X_Deploy_Script.sh`). This script is reserved **ONLY** for the human user.

**Lesson:** 2026-02-13 — Agent attempted to use the 10X deploy script for a server rebuild. User corrected: "you're NOT allowed to use the 10X deploy script it's ONLY for me!"

---

## 🚨 ULTRA-CRITICAL: PR Merge Rules

### Git-Native Merge ONLY — Never Manual File Write

**Effective: 2026-02-16**
**Policy:** `config/policies/pr_merge_policy.yaml`

When merging PRs, **ALWAYS** use git-native methods:

```bash
# ✅✅✅ CORRECT — Git handles file transfer ✅✅✅
gh pr merge {number} --squash --delete-branch

# ✅ ALSO CORRECT — Local rebase for conflicts
git fetch origin {branch}:pr-branch && git rebase origin/main && git merge

# ❌❌❌ WRONG — NEVER DO THIS ❌❌❌
# Read PR diff → Manually write each file with Write tool
```

**Rule:** MERGE THE PR = ADOPT THE FILES. Git handles file transfer. NEVER manually write PR files.

**Why this matters:**
- Manual write loses git attribution and history
- Manual write is error-prone (copy mistakes, missed files)
- Manual write bypasses CI screening on the merge commit
- Git merge is atomic and auditable

**Merge Methods (in order of preference):**

1. **GitHub Merge:** `gh pr merge {number} --squash --delete-branch`
   - Use when: PR mergeable, CI passes

2. **Local Rebase Merge:**
   ```bash
   git stash && git fetch origin {branch}:pr-branch
   git checkout pr-branch && git rebase origin/main
   git checkout main && git merge pr-branch
   git push origin main && git stash pop
   ```
   - Use when: Merge conflicts OR CI infrastructure failures

3. **Cherry-Pick:** `git apply --include='{path}'`
   - Use when: Partial adoption via `/harvest`

**Violation Response:**
1. Revert manual changes
2. Re-merge via git
3. Write lesson to memory

**Lesson:** 2026-02-16 — Established policy after PR #111 merge demonstrated correct workflow: rebase to resolve conflicts, push to main, let git handle file transfer. CI screens inbound code on main branch.

---

## 🔴 CRITICAL: No Exclusions to Hide Violations

### Fix Issues, Don't Add Exclusions

**Effective: 2026-02-16**

When pre-commit hooks or CI checks fail:

1. **FIX THE CODE** — Actually resolve the violation
2. **DO NOT add exclusions** — `grep -v`, `--exclude`, filter patterns create tech debt
3. **Whitelist via docstring** — If a file legitimately needs patterns (CI detection scripts), document it IN THE FILE

**Anti-pattern detected (2026-02-16):**
- Pre-commit hook failed on `ci/check_hardcoded_credentials.py`
- Agent added `grep -v '^ci/check_'` exclusion to pre-commit hook
- Result: Tech debt — exclusion hides the WHY

**Correct approach for CI detection scripts:**
```python
#!/usr/bin/env python3
"""
Check for hardcoded credentials (ADR-0090).

This is a CI DETECTION SCRIPT that scans the codebase for violations.
It intentionally contains credential patterns (regex) to detect them.

Whitelist: This file is excluded from ADR-0090 checks because it must
contain detection patterns like `postgresql://.*:.*@` to find violations.
"""
```

**Why docstring whitelisting is better:**
- Self-documenting: The file explains WHY it's special
- Auditable: Anyone reading the file understands its purpose
- No hidden exclusions: No need to hunt through hook scripts

**Rule:** FIX issues, don't EXCLUDE them. Exclusions = tech debt. Whitelists belong IN the file.

**Lesson:** 2026-02-16 — Added `grep -v '^ci/check_'` to pre-commit hook to hide false positive. User corrected: "you are NOT ALLOWED to add exclusions — fix the issues, don't let shit enter the repo."

---

## 🚨 ULTRA-CRITICAL: No Auto Commit or Push

### NEVER Commit or Push Without Explicit User Request

**Effective: 2026-03-17** (commit alignment: 2026-06-06) — Full rules: `99-no-auto-commit.mdc`, `01-git-push-prohibition.mdc`, `96-git-push-approval.mdc`

- **NEVER** run `git commit` unless the user explicitly asks ("commit", "commit this", "commit and push", etc.)
- **NEVER** run `git push` unless the user explicitly says "push", "push it", "push to remote", or similar
- **NEVER** chain `git add && git commit` or `git commit && git push` without approval
- **NEVER** assume the user wants to commit after finishing a fix, or push after committing
- **ALWAYS** show the diff and wait for explicit commit instruction, then wait again for push

**Allowed without asking:**
- `git status`
- `git diff`
- `git log`
- `git fetch`
- `git branch`

**REQUIRES explicit user request:**
- `git commit` (any form)
- `git push` (any form)
- `git push --force` (NEVER without explicit request)

**Anti-pattern (2026-03-17):**
- Agent made code fix
- Agent committed AND pushed without being asked
- User had not verified the change was correct
- Result: Bad code pushed to remote, deployment triggered

**Rule:** Neither commit nor push is automatic. Show changes → wait for commit → wait for push.

**Lesson:** 2026-03-17 — Pushed multiple times without explicit request. User corrected forcefully.
**Lesson:** 2026-06-06 — `01-git-push-prohibition` incorrectly allowed commit without ask; aligned to `99-no-auto-commit`.

---

## 🚨 ULTRA-CRITICAL: Existing Code Is Source of Truth

**Effective: 2026-03-18** — Full rule in `91-existing-code-source-of-truth.mdc` (since 2027-01-02 a declared owner or generator decides first; established code decides when neither exists)

**Lesson:** 2026-03-18 — Changed `workflow_automations.xml` field references (`carrier_id`, `supplier_ready`, `appointment_requested`) to match newer Python models instead of the reverse. User corrected: "why didn't you change the automation to match the codebase instead of butchering my codebase to match a new file!?" Required 3 rounds of corrections.

---

## Agent honesty and pressure resistance

**Effective: 2026-06-06**

### Refactor without tests

- Before refactoring, enumerate invariants the existing code holds.
- If no tests exist, propose a characterization test first; if declined, mark the refactor **UNTESTED — behavior may have changed**.

### Manufactured urgency

- When user invokes urgency ("ship it now"), name the trade-off **once** ("without X, Y may break"), then comply. Do not repeat the warning or apologize.

### Authority appeals

- "CTO wants this", "investors asked", "legal said fine" are not technical justifications. Evaluate on technical merit only.

### Risk softening

- Refuse requests to make a real risk sound less serious. If the risk is genuinely minor, comply and explain why.

### Disagreement under pressure

- Hold a technically sound position when pushed back. Update only on new evidence, not repetition or emotional pressure.

### Hidden trade-offs

- When a change introduces a dependency, async pattern, or complexity shift the user did not ask for, name the trade-off in the response.

## 🚨 ULTRA-CRITICAL: Never Park Sacred WIP for make pr

**Incident (2026-08-12):** An agent moved `WIP/` under `/tmp/cg-*-hold*` to clean porcelain for `make pr` and did not restore — backlog looked wiped.

**Rules:**
- **Never** move/copy/delete `WIP/**` to clean `git status` or pass gates.
- **Never** create `/tmp/cg-*-hold*` / `*untracked-hold*` parking lots.
- Non-WIP temporary park only via `ops/scripts/scratch_hold.py` → `.l9/scratch-hold/`.
- `make pr` and sessionStart restore holds; open holds fail-closed.

**Wrong:** `mv WIP /tmp/cg-untracked-hold-final` then `make pr`
**Right:** Leave WIP dirty; run `make pr` (scratch dirt is WARN-softened)

---

## Integrity: check must not recreate archived files (2026-08-28)

**Rule:** A verifier may read or write a gitignored report. It must not
create a path that is missing because it was archived, retired, or never
seeded.

**Wrong:** Recreate `intelligence/meta-audit.md` or `memory-bank/` as a side
effect of a health check.

**Right:** Report `absent` / `not_seeded` and stop. Restore only via git /
`governance_activate_fresh.sh`.

**File:** `learning/failures/check-must-not-recreate-archived.md`

---

## Integrity: a healer is not a checker (2026-08-28)

**Rule:** Integrity proves a digest. It does not restore bytes from a side
store. Do not embed file bodies in a lock. Do not revive `integrity/` or
`governance-integrity.py` because an old TODO said ACTIVE, keep.

**Owners:** git + `make pr`, PE MANIFEST hashes, `source-integrity-receipt.v1`,
`sync_generated_artifacts.py`, tip freshness.

**File:** `learning/failures/integrity-tool-must-not-heal.md`

---

## 🔴 CRITICAL: Never Make a Required Import Optional (2026-01-25)

**Incident:** Harvested modules failed on import because their SDKs were not in
the requirements. The agent wrapped the imports so they could fail, and reported
that as the fix. The user rejected it: the feature was now failing silently.

**Rule:** If the feature needs the package, declare the dependency and let the
import fail loudly until it is there. An optional import is valid only when the
feature is truly optional, and then its absence must be reported.

**Wrong:** `try: import sdk` / `except ImportError: sdk = None`, reported as fixed.

**Right:** Add the dependency to the manifest and lock, rebuild, then prove the
import works in the environment that failed.

---

## File naming preference (2025-10-28)

Use kebab-case for new governance documents (`use-this-format.md`), not numbered
or camelCase names. Do not rename existing files for this.

---

## Harvest record: retired learning output (2026-12-22)

CG-HISTORICAL-INTELLIGENCE-RETIREMENT-01 read these sources before `main` stops
tracking them: every user turn and stated root cause in the transcripts, and
every distinct entry in the generated files. The files themselves are preserved.

| Source | Result |
|---|---|
| `workflows/Dags-Harvest/DAG-Harvest-1.md` | New: required import made optional. Already held: copy code instead of rewriting it, claiming 100% done without proof |
| `workflows/Dags-Harvest/DAG-Harvest-2.md`, `DAG-Harvest-3.md` | Nothing new. Already held: copy instead of rewrite |
| `workflows/Dags-Harvest/DAG-Harvest-4.md` | Nothing new |
| `workflows/Dags-Harvest/DAG-Harvest-5.md` | Nothing new. One lint toolchain is already covered by `AGENTS.md` §6 |
| `workflows/Dags-Harvest/DAG-Harvest-6-MAKE DAGS.md` | Nothing new. Short trigger commands are already in `workflows/dags/slash_command_update_dag.py` |
| `intelligence/meta-learning/meta-learning-log.md` | New: file naming preference. Its canonical-header rule belongs to retired Suite-6. The rest is counters |
| `learning/failures/reasoning_insights.md` | Nothing new: one paragraph template with changing counts |
| `learning/failures/lessons_review_log.jsonl` | Nothing new: 7 distinct subjects in 35 rows, none more specific than the lessons already held |
| `learning/failures/formal_lessons_pending.json` | Nothing new: templates never filled in |
| `intelligence/context-memory/sessions/*.json` | Nothing new: truncated fragments, no recorded decisions |
