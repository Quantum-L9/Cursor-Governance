# ops/ci_parity — edit-time scanner feedback (hosted Claude Code)

**Amendment 2026-12-03 — retired from the PR path
([ADR-0057](../../docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md)).**
Operator: "CI-parity is an older concept and must be either retired or
renovated"; the CTO chose to retire its PR-path role. `make pr` runs no
CI-parity job on any surface. The commit-time background scan, its snapshot
clone, lock and receipts, the whole-tree lanes (`semgrep-l9`, `semgrep-pro`,
`osv-scanner`), the commit trigger in `ci_parity_posttool.py` and
`ci_parity_push_gate.py` are gone. Two reasons: the PR check it mirrored no
longer exists (l9-ci-core removed Semgrep from PR CI on 2026-11-21,
`docs/semgrep-runs-nightly.md`; Analyze (central Core) runs verification,
Biome, toolchain alignment and the security scan, and Semgrep and CodeQL run in
Core's nightly sink), and every `make pr` failure on 2026-12-03 came from that
heavy half (snapshot-lock waits, whole-tree Semgrep timeouts, orphaned
`semgrep-core`). The ADR maps each former check to where it runs now. Earlier
amendment the same day: CodeQL stopped being a local lane.

What is left is the edit-time `--file` mode: when Claude edits a file, the fast
lanes run on it and the findings on the edited lines go back to the agent as
context. It never blocks. Cursor never invokes any of it.

## Files

| File | Role |
|---|---|
| `tools.yaml` | Pin manifest: tool versions, sha256, CI evidence (`ci_ref`), the fast lanes |
| `manifest.py` | Loader shared by every consumer; the kill switch `L9_CI_PARITY=0` |
| `validate_manifest.py` | Fails when a recorded CI pin moves without a re-pin |
| `install.py` | sha256-verified, flock single-flight, idempotent install (`--check` to audit, `--resolve <tool>` for the pinned binary) |
| `findings.py` | One finding shape; SARIF/JSON parsers; changed-line filter |
| `fixtures.py` | Declared expect-fail fixtures: named rules must fire on fixture paths and do not block |
| `expect_fail_fixtures.json` | Consumer-repository data for `fixtures.py`: fixture roots and per-file rule ids |
| `run.py` | `--file PATH...`: the fast lanes on edited files |
| `lsp_plugin.py` | `ensure [--check]`: the native L9 LSP plugin on local Claude terminals (below) |
| `defense_pack.py` | `ensure`, `start`, `deliver`: the LSP's defense pack, and sending back what it flags (below) |
| `lsp_telemetry.py` | When the LSP may report, and when its queue is sent; called by `defense_pack.py` |
| `sonar_status.py` | Read-only SonarCloud PR quality gate + issues (never a scanner run) |
| `lanes/yamllint.yaml` | yamllint config for the lane |

Other users of this package, outside the edit hook: the `make pr` security
wave (`ops/scripts/run_pr_security.sh`) resolves its pinned Semgrep through
`install.py --resolve semgrep` and judges Bandit fixtures through
`fixtures.py`; SessionStart (`session_deps_cloud.sh`) and the web setup run
`install.py`.

## When it runs

| Moment | Trigger | What | Blocks |
|---|---|---|---|
| Edit | PostToolUse Edit/Write/MultiEdit/NotebookEdit (`ci_parity_posttool.py`) | fast lanes: ruff, shellcheck, actionlint, zizmor, yamllint, biome, on the edited file in the workspace; `l9-debt-lsp` where the native plugin is not active (below) | no — findings on the edited lines go back to the agent |
| Shell write | PostToolUse Bash (`ci_parity_posttool.py`) | the same fast lanes on the files the command wrote: changed vs HEAD or untracked, written since this session last checked that repository, in the repository of the command's cwd, one it `cd`s to, or one it names by absolute path (a task worktree); three repositories at most. The newest three files; the rest are counted, not checked. A file written and committed by one command has no changed line left: it is named as not analyzed | no |
| After push | PostToolUse Bash on `git push` | SonarCloud PR read (`sonar_status.py --auto`) | no |
| Publish | `make pr` | no CI-parity job (security wave only, see above) | — |
| CI / nightly | GitHub | Biome, security scan (Analyze (central Core)); Semgrep, CodeQL (nightly sink) | CI |

A lane runs only on edited files it globs. Findings are kept when they land on
a line changed vs HEAD (the whole file for a file with no HEAD version). The
`biome` lane declares `scope: changed-files` and keeps every finding in the
edited file, because Core's `biome ci` fails on any finding in a changed file
(a whole-file format diagnostic anchors wherever Biome puts it); like Core it
runs only when the repository root has `biome.json` or `biome.jsonc`. `block`
only labels a finding; nothing at edit time blocks.

A check that timed out or crashed names the files it did not analyze, and a
hosted session whose LSP is not installed yet is told so for each Python file.
Silence means the lanes ran and had nothing to say about the edited lines.

## The `l9-debt-lsp` lane (LSP prevention where native delivery is unavailable)

Hosted Claude Code does not start plugin language servers, so the L9 CI Debt
language server reaches a hosted agent through this lane
(LSP-PREVENTION-ACTIVATION L5). The lane runs `l9-debt-lsp-check`, the
LSP-owned headless client: it starts the real `l9_debt_lsp.server` in the tool's
own environment (its locked SDK evaluator, the pinned Semgrep on PATH, the
installed trusted pack) and relays the server's own diagnostics. This package
does not evaluate anything; it maps the relayed diagnostics to the finding
shape (`findings.parse_l9_debt_lsp`).

- **Exclusive with native delivery.** On a local Claude terminal,
  `lsp_plugin.py` (below) installs the same server as a native plugin and
  records it; `skip_when_native: l9-debt-lsp` then keeps this lane silent, so
  the same document is never evaluated twice. Cursor never runs this observer
  (it uses the extension).
- **Fallback where native cannot run.** Hosted sessions start no plugin
  servers, and Claude Code gives each file extension to one server, so where
  another enabled plugin (a type checker such as `pyright-lsp`) already owns
  `.py`, the native plugin is not installed and this lane delivers instead.

## Defense pack (`defense_pack.py`)

The LSP reads its learned rules from an installed, activated defense pack.
`defense_pack.py ensure` provisions the newest published one with the LSP's own
commands: it finds the newest `defense-v*` release of
`Quantum-L9/l9-ci-debt-intelligence`, writes the publisher's public key to
`<state root>/trust/trusted-keys.json`, then runs
`l9-debt-lsp-contracts install-pack`, `activate-pack` and `active-pack`. The LSP
verifies the signature, checksums and compatibility; nothing here does.

- **The key is committed.** `defense-pack-publisher.pem` is a public key, so it
  needs review, not secrecy. It was read from the vault until 2026-12-25, when a
  refused vault login left hosted sessions with no pack. A new signing key needs
  a change to that file and to its copy, l9-deploy `scripts/defense-pack-publisher.pem`.
  Reporting events still needs the vault: the ingress token is a secret.
- **Where it runs.** `install.py` after a full install, SessionStart
  (`session_deps_cloud.sh`, detached), `lsp_plugin.py ensure` on local
  terminals, and the `l9-debt-lsp` lane when the last check is over six hours
  old (detached, so it serves the next edit).
- **Channel.** A release is on the channel its `publication-manifest.json`
  names: `experimental`, `shadow` or `stable`. A machine follows `stable`.
  Hosted Claude Code (`CLAUDE_CODE_REMOTE=true`) follows all three (founder
  decision, 2026-12-23), so a new pack is proven there first.
  `L9_DEFENSE_PACK_CHANNELS` overrides both, comma separated (for example
  `stable`). The newest release on a followed channel is
  installed, reading at most five releases newest first; a newer release on
  another channel is passed over and one line says so. An unknown channel name
  is reported as a fault and nothing is installed. Retirements do not reach a
  machine yet: the publisher's retirement ledger has no published location.
- **One state root.** `L9_DEBT_LSP_STATE_ROOT` when set, otherwise the LSP's own
  default. The lane and the plugin's `.lsp.json` both receive it.
- **Fail-open.** No published pack, no network or a refused pack
  prints one line and the LSP keeps the pack it had, or its SDK baseline rules.
- **Rollback stands.** A release already activated here is not activated again,
  so `rollback-pack` holds until a newer release is published.
- **Transport.** Plain git and release-asset HTTPS, not the GitHub API: a hosted
  session's API access covers only the repositories attached to it.

The last result is `~/.local/share/l9-ci-parity/defense-pack.json`.

## Reporting what the pack flags (`lsp_telemetry.py`)

A pack is only worth keeping if what it catches is counted. The LSP can queue an
event for each diagnostic it shows and send the queue to CI intelligence; this
step decides when, and the LSP does the rest. Founder decision D4 of
CI-INTELLIGENCE-LOOP-CONVERGENCE-01 (2026-12-22): organization-controlled, on
every surface where this package installs the LSP.

- **Only with a published pack.** `ops/config/ci-debt-lsp-telemetry-policy.json`
  is applied (`telemetry-policy-apply`) while the active pack is the one
  `defense_pack.py` installed from a release, and withdrawn after a rollback or
  a deactivation. The server reports what it shows with or without a pack, and
  an event naming no published pack can never become an outcome: it would only
  pollute an append-only corpus. Until a pack is published, nothing is
  configured and nothing is queued.
- **Shown means shown to the agent.** The lane tells the client which lines
  changed (`L9_DEBT_LSP_VISIBLE_LINES`), because only findings on them are
  displayed. From LSP 1.5.0 a finding elsewhere in the file is not counted, a
  finding is counted once however many edits follow, and correcting it is
  reported (LSP ADR-LSP-026). Counts from 1.4.0 and earlier have none of this.
- **What leaves the machine.** Pack, rule and finding ids, an installation and a
  session pseudonym. Never source, paths, repository names or a developer's
  identity: the LSP refuses to queue an event that carries them.
- **Sending.** A detached worker (`defense_pack.py deliver --linger`) sends one
  batch, after an edit the LSP checked or at session start, at most once every two
  minutes, and looks again two minutes later until nothing new is queued. The bearer `L9_INTELLIGENCE_INGRESS_TOKEN` reaches only that command,
  through `ops/secrets/capability_exec.py`. While it is unbound nothing is sent
  and the events stay queued. A failed delivery prints one `WARN` line at the
  next session start (`lsp-telemetry.json` holds the last result).
- **When a hosted session ends.** Its container, and the spool in it, is
  discarded. SessionEnd (`session_end_close.py`) sends every queued batch
  (`deliver --at-end`). After each failed attempt, and at the end, the number
  still unsent or refused is kept as one `holds` line of the session's l9-state
  record, where it outlives the container; it is withdrawn if the events go out.
  A count that cannot be read is said to be unknown. Not covered: a container
  killed without a SessionEnd within two minutes of its last edit, before the
  worker looked again, or while State is unreachable.
- **Turning it off.** For everyone: set `mode` to `disabled` and `consent` to
  `organization_disabled` in the policy file. On one machine: apply your own
  policy with `l9-debt-lsp-contracts telemetry-policy-apply`; it stands until
  the organization's policy or the installed pack changes.
- **Limit.** Cursor has no install path for the LSP here. A machine where a
  local Claude terminal provisioned it shares one state root with Cursor's
  extension, and so one policy; a machine that runs only Cursor is not covered.

## Native plugin on local terminals (`lsp_plugin.py`)

`lsp_plugin.py ensure` (run by `claude_projection.py`'s plugins domain and by
`setup_claude_code_plugins.sh`) reconciles `plugins.desired.json` `local_lsp`:
it installs the pinned `l9-debt-lsp-check` runtime and Semgrep with
`install.py`, renders a local directory marketplace (`l9-local`, under
`~/.l9/claude/local-marketplace`, or `L9_LOCAL_PLUGIN_ROOT`) whose `.lsp.json`
names the installed `l9-debt-lsp` server by absolute path for `.py`/`.pyi`,
installs it at user scope, and writes `~/.l9/claude/native-lsp.json`
(`L9_NATIVE_LSP_MARKER`). It is idempotent, skips hosted surfaces
(`CLAUDE_CODE_REMOTE` / `SKIP_PLUGIN_MARKETPLACE`), and uninstalls its own
plugin rather than displace another server that claims the same extension.
`ensure --check` reports drift without changing anything.
- **Never silent when incomplete.** A timeout, an unsupported file, an
  unavailable server, or the server's own `l9.analysis.incomplete` (for
  example "only the packaged SDK profile was evaluated" when no pack is
  active) prints as a `note`, never as a clean result.
- **Overlap with ruff is intentional.** `E722` (ruff) and
  `L9-PYTHON-BROAD-EXCEPT` can flag the same line. They are distinct checks:
  ruff mirrors the CI lint, and the L9 rule carries the canonical rule and pack
  identity that prevention learning attributes outcomes to.

## Expect-fail fixtures (canaries and parity witnesses)

A canary deliberately carries code a central rule must flag. Without a
declared class a gate either blocks it, so the witness can never be published,
or is relaxed by hand, so nothing proves the rule still fires.
`expect_fail_fixtures.json` declares the class as consumer-repository data:
per repository, fixture `roots`, and per file under them the exact rule ids
each scanner must report (`bandit`, a fast lane, ...). `fixtures.py` applies it:

| Finding | Outcome |
|---|---|
| A named rule on its declared file | expected; not reported as a finding |
| A named rule that did not fire on a file the scanner covered | FAIL, rule `ci-parity/expected-finding-missing`, so a witness cannot rot silently |
| Any other finding on a fixture path, including a file under a root with no entry | reported as before |
| Any finding outside every root, or in a repository with no entry | unchanged |
| A malformed manifest | FAIL, rule `ci-parity/fixture-manifest-invalid`; never read as "no fixtures" |

The Bandit step of `ops/scripts/run_pr_security.sh` routes fixture files
through the same manifest (`fixtures.py split`, then `fixtures.py bandit` on a
JSON report), so a fixture needs no `# nosec`. Entries naming `semgrep-l9` are
data for the consumer repositories' own CI canaries; no local lane reads them
since 2026-12-03.

## Operating

```bash
python3 ops/ci_parity/install.py --check      # pinned tools installed?
python3 ops/ci_parity/run.py --file PATH...   # what the edit hook runs
python3 ops/ci_parity/validate_manifest.py --remote   # pins still match l9-ci-core main
python3 ops/ci_parity/sonar_status.py --auto  # SonarCloud for this branch's PR
L9_CI_PARITY=0                                # session kill switch
```

## Re-pinning

When `validate_manifest.py` reports a moved CI pin: read the CI log for the
version it now runs, update `version`, `url`, `sha256` and `ci_ref` in
`tools.yaml` together, then run `install.py`.

A tool may declare `track: ci_ref` to follow its CI file instead of the hand
pin: `install.py` installs the one revision `ci_ref.extract` finds there and
records `source: ci_ref` in `state.json`. No tool uses it since the `l9-ci`
SDK pin was retired with `semgrep-l9` (2026-12-03); the mechanism and its tests
stay for the next tool that needs it.

## History

The parity proofs that justified the retired lanes (CodeQL on #659,
2026-09-24; Core's Semgrep gate on #829, 2026-11-06; Constellation scope,
2026-11-13) are in this file's git history before 2026-12-03 and in the
campaign records under `docs/campaigns/`.
