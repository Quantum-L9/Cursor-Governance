#!/usr/bin/env python3
"""Deny merge / force / admin-destructive git operations (Autonomy Surface Profile).

Claude Code PreToolUse adapter: environment/agents/adapters/claude-code/hooks/merge_gate_wrap.py
calls this module. Brain lives under ops/ per CANONICAL_LAW §2.1.

Merge authority is a human act, never an invocation (CANONICAL_LAW §6.2.12,
§6.2.13). A merge — `gh pr merge`, the REST merge endpoint (gh api or curl),
an MCP merge tool, or `stack_safe_merge.py --run` — is allowed only when one
of these holds:

  a human GitHub authorization on the named head          # ordinary path (§6.2.13)
  L9_MERGE_AUTHORIZED=<nonempty reason string>            # human session breakglass
  ~/.l9/autonomy/merge-authorization.json                 # optional legacy grant
    {"authorizations": [{"repo": "org/repo", "pr": 53,
                          "head_sha": "<40-hex>", "issuer": "human",
                          "issued_at": <unix-seconds>,
                          "expires_at": <unix-seconds>, "reason": "..."}]}
    Overridable for tests via L9_MERGE_AUTHORIZATION_FILE (this hook's own
    environment, which a tool call cannot set). A grant authorizes only when:
    repo and PR number match exactly (a repository-wide "*" never matches);
    issuer is "human"; expires_at is in the future and no further out than
    MAX_GRANT_TTL_SECONDS; and the merge names the grant's exact head SHA
    (`--match-head-commit`, `-f sha=`, an MCP `sha`, or `--head-sha`). A moved
    head, an unnamed head, or a stale grant is MERGE_PENDING.

The ordinary records are a human GitHub approval or the exact line
``authorize merge <owner>/<repo>#<pr>@<sha>`` on that pull request
(``github_merge_authorization.py``), and an explicit merge instruction the
operator typed, recorded by the host's prompt hook
(``operator_merge_instruction.py``) and transcribed into the grant file by
``authorize_merge.py --operator-instruction``. A terminal transcription is not
required. An agent tool call may run ``authorize_merge.py`` only in that mode
and only when a live, uncancelled recorded instruction covers the named
repository and PR and the receipt is bound to the live session: the PreToolUse
event's ``session_id`` and ``transcript_path`` match the receipt's hook
provenance and a human turn of that transcript carries the instruction. Any
other run of it, an agent run of the instruction recorder (other than ``show``)
or of its host prompt adapters, a direct write of the grant file, the
instruction receipt or a host transcript, an approving review, or a posted
authorization line is denied (self-issuance). An operator cancellation ("do not
merge #n") recorded after a grant or alongside a GitHub record withdraws it:
the merge is MERGE_PENDING until the operator authorizes again.
An agent's own Skill call to l9-pr-remediation, Converge reached any other way,
green CI, an L4 release receipt, make pr, or an agent-written receipt is NOT
authorization. The operator typing /l9-pr-remediation is (CANONICAL_LAW
§6.2.15): the host prompt hook records it as a fleet instruction, and only the
parent agent — never a subagent, whose events carry an ``agent_id`` — may
transcribe it into per-PR grants. A standing environment
boolean is not an authority either: the retired L9_AUTONOMY_AUTONOMOUS_MERGE
flag has no effect.

Shell ``git``/``gh`` commands are exempt from the *workflow* plane
(``git_execution_exemption``), but a merge is an effect, so merge authority
applies to them. Auto-merge enablement (`gh pr merge --auto`, MCP
`enable_pr_auto_merge`, REST `ccr/auto_merge`) merges at a future head no grant
can bind, and is denied without the human breakglass. The one sanctioned
enqueue into a GitHub merge queue is ``stack_safe_merge.py --queue`` (and
``--run`` on a queue-protected base), gated here on a grant for every named
head exactly like ``--run``; see ``_stack_safe_run_reason``. Stack safety is applied
after authority: ``gh pr merge --squash|--rebase`` (or an unspecified method)
of a stack parent is denied on Shell and MCP alike. Agents must use
``stack_safe_merge.py`` so the method is selected in code, not guessed. The
never-waive set still applies to the MCP merge tool.

Stack safety
------------
Squash and rebase merges replace the head branch's commits with a new commit
that shares no ancestry with them. Any open PR based on that head therefore
loses its merge base: it rewinds to the pre-merge tip, where files the merged
PR deleted still exist. Git then reads "child preserved the file" and "child
never touched the file" as the same snapshot and resolves delete-wins with no
conflict, silently dropping the child's content.

So an authorized merge is additionally denied when the head branch is the base
of an open PR and the method is squash/rebase (or unspecified). Merge with
--merge, or land the children bottom-up first. Probe order:

  L9_STACK_CHECK_BYPASS=<reason>   # skip the probe (human breakglass)
  L9_STACK_PROBE_FILE              # JSON {"owner/name#12": {"children": [13]}}
  gh pr view / gh pr list          # live probe, fail-closed on error

L9_MERGE_AUTHORIZED (session env, human-set per merge) also skips the probe. A
human grant does not -- the grant authorizes the merge, the probe still decides
whether the chosen method would orphan a child PR.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import account_home  # noqa: E402
import dotgithub_protected_paths  # noqa: E402
import merge_authority_switch  # noqa: E402
import session_role  # noqa: E402
from command_parse import (  # noqa: E402
    ENV_ASSIGN_RE,
    argv_words,
    segment_words,
    split_segments,
    strip_heredoc_bodies,
    unwrap_command,
    wrapper_subcommands,
)
from git_execution_exemption import event_is_git_or_gh  # noqa: E402
from github_merge_authorization import verdict_for_hook  # noqa: E402
from l4_local import workspace_from_event  # noqa: E402
from operator_merge_instruction import (  # noqa: E402
    INSTRUCTION_FILE_NAME,
    find_instruction,
    fleet_instruction,
    receipt_verdict,
    revocation_for,
    revocation_reason,
)

DENY_TOOL_NAMES = {
    "mcp__github__merge_pull_request",
    "MergePullRequest",
}
#: Any MCP server's merge tool (plugin-namespaced GitHub servers included).
MERGE_TOOL_SUFFIX = "__merge_pull_request"
AUTO_MERGE_TOOL_SUFFIX = "__enable_pr_auto_merge"
#: D-02 F13: an MCP tool is judged by what its action does, never by its server's name.
#: The action is the part after ``mcp__<server>__``, split on ``_`` / ``-`` and camel case.
#: A merge action starts with one of these verbs and names something that merges
#: (``merge_pull_request``, ``merge_pr``, GitLab's ``merge_merge_request`` and
#: ``accept_merge_request``, ``squash_merge``, ``merge_branch``).
_MCP_MERGE_VERBS = frozenset({"merge", "accept", "squash"})
_MCP_MERGE_NOUNS = frozenset(
    {"merge", "pull", "pr", "request", "branch", "mr", "change", "changes"}
)
#: Enabling auto-merge: ``enable_pr_auto_merge``, ``enable_auto_merge``, ``set_auto_merge``,
#: ``auto_merge``, ``enableAutoMerge``. ``disable_auto_merge`` merges nothing.
_MCP_AUTO_MERGE_VERBS = frozenset({"enable", "set", "turn", "auto", "automerge", "schedule"})
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
#: D-02 F14: the reason a hook event the gate cannot read is denied with.
MALFORMED_EVENT_REASON = (
    "MERGE_GATE_MALFORMED_EVENT: the merge gate could not read this hook event ({detail}), "
    "so it cannot tell whether the call merges; it is refused (fail closed, D-02 F14). "
    "This is an event-shape fault, not a policy decision about the call."
)

#: Human merge grants (authorize_merge.py writes these).
GRANT_ISSUER = "human"
MAX_GRANT_TTL_SECONDS = 4 * 60 * 60
GRANT_FILE_NAME = "merge-authorization.json"
#: Files only a human act may produce: the grant, and the host-recorded
#: operator instruction the grant may be transcribed from. An agent tool call
#: that writes either one is self-issuance.
PROTECTED_RECORD_FILES = frozenset({GRANT_FILE_NAME, INSTRUCTION_FILE_NAME})
OPERATOR_FLAG = "--operator-instruction"
#: The recorder and the host adapters that feed it. Only the host's own prompt
#: hook may run them; an agent tool call that does is manufacturing a receipt.
#: ``show`` is the recorder's read-only subcommand and stays allowed.
RECORDER_SCRIPT = "operator_merge_instruction.py"
_RECORDER_MODULE = RECORDER_SCRIPT.removesuffix(".py")
_RECORDER_TARGETS = frozenset(
    {RECORDER_SCRIPT, _RECORDER_MODULE, f"ops.autonomy.{_RECORDER_MODULE}"}
)
_RECORDER_ADAPTERS = frozenset(
    {
        "operator_merge_instruction_wrap.py",
        "before_submit_merge_instruction.py",
        "before-submit-merge-instruction.py",
    }
)
_HOOK_LAUNCHERS = frozenset({"l9_hook_exec.sh"})
#: Text that names the recorder's implementation inside inline interpreter code
#: (``python -c``, ``python - <<EOF``), where no script argv can be resolved.
_RECORDER_TOKENS = (
    _RECORDER_MODULE,
    "before_submit_merge_instruction",
    "before-submit-merge-instruction",
    "record_instructions(",
)
#: The host-written session transcript the gate corroborates a receipt against.
#: Appending to it would forge the corroboration, so a shell or file-tool write
#: to one is denied; reading it is not.
_HOST_TRANSCRIPT = re.compile(r"\.claude/projects/[^\s'\"<>|;&]*\.jsonl\b")
_FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
FILE_TOOL_NAMES = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SHELL_TOOL_NAMES = {"Bash", "bash", "Shell", "shell"}
#: Heads that only read a file, so naming the grant file with them is not a write.
_READ_ONLY_HEADS = frozenset(
    "cat less more head tail jq ls stat wc test [ grep rg diff file git".split()
)
REST_AUTO_MERGE_PATH = re.compile(r"(?:^|/)repos/[^/\s]+/[^/\s]+/pulls/\d+/ccr/auto_merge/?$", re.I)
#: REST "Merge a pull request asynchronously" (``PUT pulls/{n}/merge-async``) and its result
#: route (``GET pulls/{n}/merge-async/{uuid}``). A write here merges (``direct_merge``) or
#: enqueues (``merge_queue``); only GET reads the result (CIR-L11).
REST_MERGE_ASYNC_PATH = re.compile(
    r"(?:^|/)repos/[^/\s]+/[^/\s]+/pulls/\d+/merge-async(?:/[^/\s]*)?/?$", re.I
)

MERGE_BASH = re.compile(r"\bgh\s+pr\s+merge\b", re.I)
#: The REST merge endpoint, reached by `gh api` or curl. `gh pr merge` is a
#: GraphQL call; where GraphQL is unavailable this path is the merge, so the
#: gate must recognise it as one. Matched against argv words, method checked
#: separately (GET on this path only reports whether the PR is merged).
REST_MERGE_PATH = re.compile(r"(?:^|/)repos/[^/\s]+/[^/\s]+/pulls/\d+/merge/?$", re.I)
#: Same endpoint, capturing owner / name / number so the stack probe and the
#: authorization receipt can resolve a REST merge's target.
#: \b, not (?:^|/): this one is searched in the whole command line, where the
#: path is preceded by a space rather than a slash or the string start.
REST_MERGE_TARGET = re.compile(r"\brepos/([\w.-]+)/([\w.-]+)/pulls/(\d+)/merge\b", re.I)
ADMIN_MERGE_BASH = re.compile(r"\bgh\s+pr\s+merge\b.*--admin\b", re.I)
FORCE_PUSH_BASH = re.compile(r"\bgit\s+push\s+.*(--force|-f)\b", re.I)
HARD_RESET_BASH = re.compile(r"\bgit\s+reset\s+--hard\b", re.I)
CLEAN_FD_BASH = re.compile(r"\bgit\s+clean\s+-fd\b", re.I)
REPO_SCOPE = {"*", "all", "ALL"}

SQUASH_FLAG = re.compile(r"--squash\b", re.I)
REBASE_FLAG = re.compile(r"--rebase\b", re.I)
MERGE_COMMIT_FLAG = re.compile(r"--merge\b", re.I)

# Methods that rewrite the head's commits and orphan any PR based on it.
ANCESTRY_BREAKING = {"squash", "rebase", "unspecified"}

GH_TIMEOUT_SECONDS = 20

SWARM_CHILD_MERGE_REASON = (
    "merge denied: this session is a registered /lcto swarm child "
    "(ops/autonomy/session_role.py). Swarm agents hold no merge authority "
    "(governance/cto-mode/MODE.yaml roles.swarm); publish the lane and write "
    "CTO-STATUS — the CTO integrates and the operator approves merges."
)
AUDITOR_MERGE_REASON = (
    "merge denied: this session is registered as an auditor (ops/autonomy/session_role.py). "
    "An auditor holds no merge authority (governance/cto-mode/MODE.yaml auditor_system_prompt); "
    "post the verdict on the pull request and write CTO-STATUS: audited — the CTO integrates."
)
NEVER_WAIVE_REASON = (
    "Autonomy Surface Profile never waives force-push, hard-reset, "
    "destructive clean, or admin-merge."
)

#: Copy-ready command prefixes for every grant / merge instruction this package
#: emits. They must run from any directory -- the human, or a remediation lane,
#: may be in a consumer repository where a relative ``ops/autonomy/...`` path does
#: not exist -- and AGENTS.md requires the locked governance interpreter.
GOV_PYTHON = '"$HOME/.cursor-governance/.venv/bin/python"'
GRANT_COMMAND = f'{GOV_PYTHON} "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py"'
MERGE_COMMAND = f'{GOV_PYTHON} "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py"'

MERGE_DENY_REASON = (
    "MERGE_PENDING: merging requires human authorization bound to this "
    "repository, PR and exact head SHA (CANONICAL_LAW §6.2.13). That is either an "
    "APPROVED review on that head, or a pull-request comment whose body contains the "
    "exact line `authorize merge <owner>/<repo>#<n>@<40-hex>`, from a human with write "
    "access; or a merge instruction the operator gave in their own words in this "
    "session's chat, recorded by the host prompt hook and transcribed with "
    f"{GRANT_COMMAND} --operator-instruction --repo <owner/name> --pr <n> --head-sha "
    "<live sha>. That chat instruction is sufficient, including for the operator's own "
    "pull request and governance-protected paths (§6.2.14): never ask the operator to "
    "repeat it or to post a GitHub comment. "
    "The operator typing /l9-pr-remediation is such an instruction for its repository's "
    "open pull requests (§6.2.15); an agent's own Skill call, green CI, an L4 release, "
    "make pr, a local receipt, or a terminal transcription is not merge permission, and a "
    "standing environment boolean is not an authority. A subagent never transcribes; it "
    "merges only against a grant the parent wrote. Report MERGE_PENDING and continue "
    "independent work. "
    f"With that authorization: {MERGE_COMMAND} --repo <owner/name> --pr <n> "
    "--head-sha <sha> --run (no --admin), oldest first."
)

SELF_ISSUE_REASON = (
    "Merge authorization is a human act, never by an agent "
    "(CANONICAL_LAW §6.2.13): an agent tool call may not run authorize_merge.py "
    "except as `--operator-instruction`, from the agent the operator spoke to (never a "
    "subagent), backed by a host-recorded operator prompt "
    "that names this repository and PR, belongs to this live session, is "
    "corroborated by a human turn in the session's host transcript, and has not "
    f"been cancelled; may not run {RECORDER_SCRIPT} (other than `show`) or its host "
    f"prompt adapters; may not write {GRANT_FILE_NAME}, {INSTRUCTION_FILE_NAME} or a "
    "host transcript; and may not submit an approving review or post an "
    "`authorize merge` line. Report MERGE_PENDING: the operator authorizes in their "
    "own prompt, or on the pull request."
)

#: The always-on tripwire for the operator-instruction record (ADR-0064, D-3). It does not
#: read the merge-authority switch: a Strategic Plan admission rests on that record whatever
#: the switch says. It is a tripwire, not proof. It stops the ordinary agent routes (the
#: recorder, its host adapters, a write to the store, a write to a host transcript); an agent
#: with a shell can still fabricate local files, which is why an admitted manifest cites the
#: operator's event in the hosted session's own record.
INSTRUCTION_RECORD_TRIPWIRE_REASON = (
    "The operator-instruction record is written only by the host's prompt hook, on a prompt "
    f"the operator typed (ADR-0064): an agent tool call may not run {RECORDER_SCRIPT} (other "
    "than `show`), its host prompt adapters, or inline interpreter code that names the "
    f"recorder; and may not name {INSTRUCTION_FILE_NAME} or a host session transcript in a "
    "file-tool write or in any shell command other than a plain read "
    f"({', '.join(sorted(_READ_ONLY_HEADS - {'['}))}) with no redirection. A copy, a checksum "
    "or an interpreter read of them is refused too: the check cannot tell them from a write. "
    "This holds in every merge-authority mode. A Strategic Plan admission needs the "
    "operator's own typed line; report that it is missing instead of recording it."
)

AUTO_MERGE_DENY_REASON = (
    "MERGE_PENDING: auto-merge (gh pr merge --auto, enable_pr_auto_merge, REST "
    "ccr/auto_merge) merges at a future head that no human grant can bind "
    "(CANONICAL_LAW §6.2.12). Only the human session breakglass "
    "L9_MERGE_AUTHORIZED=<reason> enables it."
)


# MQ-c (campaign CG-GOV-FRICTION-2026-12-01-v1): every enqueue into a GitHub merge queue goes
# through the merge tool, in both switch modes. Only enqueue routes are named here; a base
# without a merge_queue rule keeps exactly today's decision.
ENQUEUE_ROUTE_DENY_REASON = (
    "MERGE_QUEUE_ROUTE_DENIED: {route} enqueues outside the merge tool. The only sanctioned "
    "enqueue is " + MERGE_COMMAND + " --repo <owner/name> --queue <pr>@<head> (or --run on a "
    "queue-protected base), which binds the head it enqueues (MQ-c; denied whatever "
    "ops/config/merge-authority.json says)."
)
#: CIR-L11: REST merge-async merges or enqueues at whatever head GitHub sees when it runs.
#: The merge tool sends it bound to the granted head (``sha``) and reconciles the outcome;
#: any other caller is denied in every merge-authority mode, breakglass included.
MERGE_ASYNC_DENY_REASON = (
    "MERGE_QUEUE_ROUTE_DENIED: REST merge-async (PUT pulls/{n}/merge-async) merges or enqueues "
    "outside the merge tool. The only sanctioned enqueue is " + MERGE_COMMAND + " --repo "
    "<owner/name> --queue <pr>@<head> (or --run on a queue-protected base), which binds the "
    "granted head and reconciles the request (CIR-L11; denied whatever "
    "ops/config/merge-authority.json or L9_MERGE_AUTHORIZED says). A GET of "
    "pulls/{n}/merge-async/{uuid} only reads a result and stays allowed."
)
MERGE_QUEUE_FILE = _HERE.parents[1] / "ops" / "config" / "merge-queue.json"
MERGE_QUEUE_FILE_ENV = "L9_MERGE_QUEUE_FILE"
MERGE_QUEUE_SCHEMA = "l9.merge-queue.v1"
QUEUE_FILE_DENY_REASON = (
    "MERGE_QUEUE_UNKNOWN: {file} is unreadable or malformed ({detail}), so whether this merge "
    "enqueues cannot be told; it fails closed until the file is fixed (MQ-c). The merge tool "
    + MERGE_COMMAND
    + " --run reads the base itself."
)
QUEUE_REPO_DENY_REASON = (
    "MERGE_QUEUE_UNKNOWN: this merge names no repository (no --repo/-R) and the workspace "
    "origin remote did not resolve one, while {file} lists merge queues; it fails closed (MQ-c). "
    "Pass --repo <owner/name>, or use " + MERGE_COMMAND + " --queue / --run."
)
_QUEUE_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_QUEUE_BASE = re.compile(r"^[^*?\[\]\s]+$")
GRAPHQL_ENQUEUE = re.compile(r"\benqueuePullRequest\b", re.I)
_REST_METHOD_FLAGS = ("-X", "--method", "--request")


def _stack_deny_reason(pr: str, head: str, children: list[int], method: str) -> str:
    kids = ", ".join(f"#{c}" for c in children)
    shown = method if method != "unspecified" else "the default method (unspecified)"
    return (
        f"Stack safety: PR #{pr} head '{head}' is the base of open PR(s) {kids}, and "
        f"{shown} rewrites that head's commits. The child would lose its merge base and "
        "silently drop any file this PR deletes (delete-wins, no conflict). "
        f"Either merge {kids} first (bottom-up), retarget them to the base branch, or "
        "merge this PR with --merge to preserve ancestry. "
        "Human breakglass: L9_STACK_CHECK_BYPASS=<reason>."
    )


def _stack_unknown_reason(pr: str, repo: str, detail: str, kind: str = "unknown") -> str:
    """Fail-closed message. The DECISION never varies on `kind`; the advice does.

    Naming the obstacle matters because the old message sent operators to
    `gh pr list`, which on a GraphQL-restricted surface is refused by the same
    policy that just broke the probe -- advice that cannot be followed.
    """
    target = f"{repo}#{pr}" if repo else f"#{pr}"
    slug = repo or "<owner/name>"
    head = (
        "Stack safety: both probe transports were refused by this session "
        if kind == "transport_blocked"
        else "Stack safety: cannot determine whether "
    )
    body = f"for {target}" if kind == "transport_blocked" else f"{target} is the base of an open PR"
    verify = (
        f"`gh api 'repos/{slug}/pulls?state=open' --jq '.[]|\"#\\(.number) base=\\(.base.ref)\"'`"
    )
    return (
        f"{head}{body} ({detail}). A squash/rebase merge of a stacked head "
        "silently destroys the child PR's content, so this is fail-closed. "
        f"Verify over REST with {verify} -- no open PR may name this PR's head as "
        "its base -- then re-run with --merge, or set "
        "L9_STACK_CHECK_BYPASS=<reason> in the gate process environment."
    )


def _argv_skip_env(words: list[str]) -> list[str]:
    index = 0
    while index < len(words) and "=" in words[index] and not words[index].startswith(("-", "/")):
        index += 1
    return words[index:]


def _argv_is_cli_merge(rest: list[str]) -> bool:
    return len(rest) >= 3 and rest[0] == "gh" and rest[1] == "pr" and rest[2] == "merge"


def _argv_is_rest_merge(rest: list[str]) -> bool:
    method = ""
    for index, word in enumerate(rest):
        if word in ("-X", "--method", "--request") and index + 1 < len(rest):
            method = rest[index + 1].strip("'\"").upper()
        elif word.startswith(("--method=", "--request=", "-X=")):
            method = word.split("=", 1)[1].strip("'\"").upper()
    return method == "PUT" and any(REST_MERGE_PATH.search(word.strip("'\"")) for word in rest)


def _segment_is_cli_pr_merge(segment: str) -> bool:
    """True when this segment *invokes* ``gh pr merge``, not when it mentions it."""
    if _argv_is_cli_merge(_argv_skip_env(segment_words(segment))):
        return True
    return any(_segment_is_cli_pr_merge(sub) for sub in wrapper_subcommands(segment))


def _segment_is_rest_pr_merge(segment: str) -> bool:
    """True when this segment merges a PR over REST rather than the ``pr`` verb.

    ``gh pr merge`` is a GraphQL call. Where GraphQL is unavailable — this
    Claude surface serves only a pinned set of PR-review operations and 403s
    the rest — the working transport is the REST endpoint:

        gh api -X PUT repos/<owner>/<name>/pulls/<n>/merge -f merge_method=squash

    Matching the literal words ``gh pr merge`` therefore recognised only the
    transport that does not work here, and the one that does slipped past
    every check this module performs — stack safety included, which is the
    check that keeps a squash of a stack parent from silently dropping a
    child PR's content. The verb is not the merge; the effect is.

    Transport-agnostic on purpose: ``gh api`` and ``curl`` reach the same
    endpoint, and the curl form skipped even *authorization*, since it is not
    a git/gh event and the old ``MERGE_BASH`` regex looked for the CLI verb.
    A PUT to that path is a merge whatever binary issues it. GET on the same
    path only asks whether the PR is merged, so the method is required.
    """
    if _argv_is_rest_merge(_argv_skip_env(segment_words(segment))):
        return True
    return any(_segment_is_rest_pr_merge(sub) for sub in wrapper_subcommands(segment))


def _segment_is_pr_merge(segment: str) -> bool:
    """True for either transport: the ``gh pr merge`` verb or a REST merge."""
    return _segment_is_cli_pr_merge(segment) or _segment_is_rest_pr_merge(segment)


def _command_is_pr_merge(command: str) -> bool:
    """True only for an executed merge. Heredoc/commit text does not count."""
    return any(
        _segment_is_pr_merge(segment) for segment in split_segments(strip_heredoc_bodies(command))
    )


def _merge_segments(command: str, depth: int = 0) -> list[str]:
    """Every executed merge segment (innermost text), descending wrappers.

    Authority and stack safety are judged per segment, so a grant, a head SHA
    or a PR number elsewhere in the command line can never vouch for a merge
    that does not itself carry them, and a second merge in the same command is
    judged on its own.
    """
    found: list[str] = []
    for segment in split_segments(strip_heredoc_bodies(command)):
        rest = _argv_skip_env(segment_words(segment))
        if _argv_is_cli_merge(rest) or _argv_is_rest_merge(rest):
            found.append(segment)
        elif depth < 3:
            for sub in wrapper_subcommands(segment):
                found.extend(_merge_segments(sub, depth + 1))
    return found


#: `gh pr merge` flags that take a value, so the value is not the PR argument.
_CLI_VALUE_FLAGS = frozenset(
    "-R --repo -b --body -F --body-file -t --subject --match-head-commit -A --author-email".split()
)
_FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "-d", "--data", "--data-raw")
_JSON_SHA = re.compile(r'"sha"\s*:\s*"([0-9a-fA-F]{7,40})"')


def _segment_merge_target(segment: str) -> tuple[str, str, str]:
    """(repo, pr, head_sha) named by THIS merge segment's own argv; '' when absent.

    The CLI PR must be a number (a branch or URL argument cannot be matched to
    a grant, so it reads as unknown and denies). The head is the segment's own
    ``--match-head-commit`` or REST ``sha`` field — the binding GitHub enforces.
    """
    rest = _argv_skip_env(segment_words(segment))
    if _argv_is_cli_merge(rest):
        args, pr, index = rest[3:], "", 0
        while index < len(args):
            word = args[index]
            if word in _CLI_VALUE_FLAGS:
                index += 2
                continue
            if not word.startswith("-"):
                pr = word.strip("'\"")
                break
            index += 1
        repo = _argv_value(rest, "--repo") or _argv_value(rest, "-R")
        return repo, pr if pr.isdigit() else "", _argv_value(rest, "--match-head-commit")
    repo = pr = sha = ""
    for index, word in enumerate(rest):
        match = REST_MERGE_TARGET.search(word.strip("'\""))
        if match and not pr:
            repo, pr = f"{match.group(1)}/{match.group(2)}", match.group(3)
        value = ""
        if word in _FIELD_FLAGS and index + 1 < len(rest):
            value = rest[index + 1].strip("'\"")
        elif word.startswith(tuple(f"{flag}=" for flag in _FIELD_FLAGS)):
            value = word.split("=", 1)[1].strip("'\"")
        if value.startswith("sha="):
            sha = value[4:]
        elif json_sha := _JSON_SHA.search(value):
            sha = json_sha.group(1)
    return repo, pr, sha


def _rest_merge_method(rest: list[str]) -> str:
    """merge_method named on a `gh api` argv via -f/-F/--field/--raw-field.

    Unspecified stays "unspecified" — ANCESTRY_BREAKING, so a REST merge that
    does not name its method is treated as unsafe for a stack parent. That is
    deliberate and needs no claim about the endpoint's server-side default:
    this module's own contract is that the method is "selected in code, not
    guessed", and naming it costs the caller one flag.
    """
    field_flags = ("-f", "-F", "--field", "--raw-field")
    for index, word in enumerate(rest):
        value = ""
        if word in field_flags and index + 1 < len(rest):
            value = rest[index + 1]
        elif any(word.startswith(f"{flag}=") for flag in field_flags):
            value = word.split("=", 1)[1]
        elif word.startswith("merge_method="):
            value = word
        if value.startswith("merge_method="):
            method = value.split("=", 1)[1].strip().strip("'\"").lower()
            if method in ("squash", "rebase", "merge"):
                return method
    return "unspecified"


def _merge_method(command: str) -> str:
    """Merge method named on the executed merge argv, not on nearby text."""
    for segment in split_segments(strip_heredoc_bodies(command)):
        if not _segment_is_pr_merge(segment):
            continue
        rest = _argv_skip_env(segment_words(segment))
        if _segment_is_rest_pr_merge(segment) and not _segment_is_cli_pr_merge(segment):
            return _rest_merge_method(rest)
        if "--squash" in rest:
            return "squash"
        if "--rebase" in rest:
            return "rebase"
        if "--merge" in rest:
            return "merge"
        return "unspecified"
    if SQUASH_FLAG.search(command):
        return "squash"
    if REBASE_FLAG.search(command):
        return "rebase"
    if MERGE_COMMIT_FLAG.search(command):
        return "merge"
    return "unspecified"


def _gh_json(args: list[str]) -> Any:
    """Run a gh command returning JSON. Raises RuntimeError with a short detail."""
    if not shutil.which("gh"):
        raise RuntimeError("gh not on PATH")
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["gh", *args],
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"gh failed: {exc}") from exc
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or "gh returned non-zero").strip().splitlines()[-1][:200])
    try:
        return json.loads(proc.stdout or "null")
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"gh emitted non-JSON: {exc}") from exc


class ProbeError(RuntimeError):
    """A stack probe that could not answer, tagged with WHY it could not.

    The deny decision never varies on the kind: an unanswerable probe is
    fail-closed regardless. The kind exists so the operator-facing message can
    name the actual obstacle. A transport that is switched off for the whole
    session and a genuinely ambiguous repository topology are different
    problems with different remedies, and reporting both as "unknown" sent
    people to verify with a command that was also switched off.
    """

    def __init__(self, detail: str, kind: str = "unknown") -> None:
        super().__init__(detail)
        self.kind = kind


def _transport_blocked(detail: str) -> bool:
    """True when the failure looks like the transport, not the repository."""
    low = detail.lower()
    return any(
        marker in low
        for marker in (
            "graphql query is not enabled",
            "not enabled for this session",
            "http 403",
            "403 forbidden",
            "gh not on path",
        )
    )


def _gh_rest_json(path: str) -> Any:
    """GET a REST path through gh. Raises ProbeError tagged by failure kind.

    REST is the surface that stays available when the session gateway serves
    only a pinned set of GraphQL operations, which is what every `gh pr`
    subcommand is built on.
    """
    try:
        return _gh_json(["api", path])
    except RuntimeError as exc:
        detail = str(exc)
        kind = "transport_blocked" if _transport_blocked(detail) else "probe_failed"
        raise ProbeError(detail, kind) from exc


def _stacked_children_rest(repo: str, pr: str) -> tuple[str, list[int]]:
    """Resolve (head, children) over REST only.

    `GET /repos/{owner}/{repo}/pulls/{n}` carries `head.ref`, and
    `GET /repos/{owner}/{repo}/pulls?state=open&base=<head>` lists exactly the
    open pull requests based on it. That is everything the stack probe needs,
    with no GraphQL.
    """
    view = _gh_rest_json(f"repos/{repo}/pulls/{pr}")
    head = str(((view or {}).get("head") or {}).get("ref") or "")
    if not head:
        raise ProbeError("REST did not report a head branch", "probe_failed")
    listing = _gh_rest_json(f"repos/{repo}/pulls?state=open&base={head}&per_page=100")
    children = [
        int(item["number"])
        for item in (listing or [])
        if isinstance(item, dict) and "number" in item
    ]
    return head, [c for c in children if str(c) != pr]


def _stacked_children_cli(repo: str, pr: str) -> tuple[str, list[int]]:
    """Resolve (head, children) through `gh pr`, which is GraphQL-backed."""
    try:
        view = _gh_json(["pr", "view", pr, "--repo", repo, "--json", "headRefName"])
        head = str((view or {}).get("headRefName") or "")
        if not head:
            raise ProbeError("gh did not report a head branch", "probe_failed")
        listing = _gh_json(
            ["pr", "list", "--repo", repo, "--state", "open", "--base", head, "--json", "number"]
        )
    except ProbeError:
        raise
    except RuntimeError as exc:
        detail = str(exc)
        kind = "transport_blocked" if _transport_blocked(detail) else "probe_failed"
        raise ProbeError(detail, kind) from exc
    children = [int(item["number"]) for item in (listing or []) if "number" in item]
    return head, [c for c in children if str(c) != pr]


def _probe_file_entry(repo: str, pr: str) -> dict[str, Any] | None:
    """Injected probe result, so the gate is deterministic offline and in tests."""
    override = os.environ.get("L9_STACK_PROBE_FILE", "").strip()
    if not override:
        return None
    try:
        payload = json.loads(Path(override).expanduser().read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(f"unreadable L9_STACK_PROBE_FILE ({exc})") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("L9_STACK_PROBE_FILE is not a JSON object")
    entry = payload.get(f"{repo}#{pr}") if repo else None
    if entry is None:
        entry = payload.get(f"#{pr}", payload.get("default"))
    if entry is None:
        return {"head": "", "children": []}
    if not isinstance(entry, dict):
        raise RuntimeError("L9_STACK_PROBE_FILE entry is not a JSON object")
    return entry


def _stacked_children(repo: str, pr: str) -> tuple[str, list[int]]:
    """Return (head branch, open PR numbers based on it). Raises ProbeError if unknown.

    Two transports, tried in order, first answer wins:

      1. REST  -- `gh api repos/{o}/{r}/pulls...`
      2. `gh pr view` / `gh pr list` -- GraphQL-backed

    REST leads because it is the transport that survives a session gateway
    serving only a pinned set of GraphQL operations; on such a surface every
    `gh pr` subcommand returns 403 and this gate denied every squash merge it
    was asked about, including of leaf pull requests that were provably safe.

    The fallback exists so a surface where the reverse holds still gets an
    answer. If BOTH transports fail the probe still raises, and the caller
    still fails closed -- this widens how the question can be answered, never
    what happens when it cannot be.
    """
    entry = _probe_file_entry(repo, pr)
    if entry is not None:
        children = [int(c) for c in entry.get("children") or []]
        return str(entry.get("head") or ""), children

    if not repo:
        raise ProbeError("no --repo on the command and no probe file", "no_repo")

    failures: list[str] = []
    kinds: list[str] = []
    for label, resolver in (("rest", _stacked_children_rest), ("gh pr", _stacked_children_cli)):
        try:
            return resolver(repo, pr)
        except ProbeError as exc:
            failures.append(f"{label}: {exc}")
            kinds.append(getattr(exc, "kind", "unknown"))

    # Only call it a transport problem when EVERY transport was refused that
    # way. One blocked transport plus one real repository error is a repository
    # error, and saying otherwise would send the operator to the wrong remedy.
    # A substantive failure therefore outranks a blocked one, whichever
    # transport happened to run last.
    detail = "; ".join(failures)
    substantive = [k for k in kinds if k != "transport_blocked"]
    if substantive:
        kind = substantive[0]
    elif kinds:
        kind = "transport_blocked"
    else:
        kind = "unknown"
    raise ProbeError(detail, kind)


def _stack_safety_reason(
    command: str,
    tool_name: str,
    tool_input: dict[str, Any],
    target: tuple[str, str] | None = None,
) -> str | None:
    """Deny reason when this merge would orphan an open child PR, else None."""
    if os.environ.get("L9_STACK_CHECK_BYPASS", "").strip():
        return None
    repo, pr = target or _target_from_input(tool_name, tool_input)
    if not pr:
        return None
    method = _merge_method(command)
    try:
        head, children = _stacked_children(repo, pr)
    except RuntimeError as exc:
        if method in ANCESTRY_BREAKING:
            return _stack_unknown_reason(pr, repo, str(exc), getattr(exc, "kind", "unknown"))
        return None
    if not children:
        return None
    if method in ANCESTRY_BREAKING:
        return _stack_deny_reason(pr, head or "<unknown>", children, method)
    return None


def _auth_file_path() -> Path:
    override = os.environ.get("L9_MERGE_AUTHORIZATION_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    return account_home.autonomy_store(GRANT_FILE_NAME)


def _instruction_file_path() -> Path:
    """The host-recorded operator instructions. Hook-environment override for tests only."""
    override = os.environ.get("L9_OPERATOR_INSTRUCTION_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    return account_home.autonomy_store(INSTRUCTION_FILE_NAME)


def _session_binding(event: dict[str, Any] | None) -> tuple[str, str]:
    """(session_id, transcript_path) the host put on the PreToolUse event."""
    if not isinstance(event, dict):
        return "", ""
    session = event.get("session_id")
    transcript = event.get("transcript_path")
    return (
        session.strip() if isinstance(session, str) else "",
        transcript.strip() if isinstance(transcript, str) else "",
    )


def _is_subagent_event(event: dict[str, Any] | None) -> bool:
    """A tool call made inside a subagent or in-process teammate, not the parent."""
    if not isinstance(event, dict):
        return False
    agent = event.get("agent_id")
    return isinstance(agent, str) and bool(agent.strip())


def _operator_grant_run_allowed(argv: list[str], event: dict[str, Any] | None = None) -> bool:
    """True when this ``authorize_merge.py`` argv transcribes a recorded operator instruction.

    The run must ask for ``--operator-instruction`` and name a repository and PR
    that a live, unrevoked receipt covers (a cohort receipt covers the pull
    requests in its recorded snapshot). The receipt must then be bound to the
    live session: the PreToolUse event names the session and its host-written
    transcript, the receipt must carry the same session and transcript in its
    hook provenance, and a human turn of that transcript must carry the
    instruction. The script also rechecks the live head and the operator's
    repository authority, so this check gates the attempt, not the grant. A
    host whose receipts cannot be bound this way (Cursor) is
    BLOCKED_HOST_ORIGIN for this channel.

    Only the agent the operator spoke to may transcribe (CANONICAL_LAW §6.2.15).
    A subagent's tool call carries the parent's ``session_id`` and
    ``transcript_path`` plus its own ``agent_id`` (observed 2026-10-16, Claude
    Code 2.1.301), so without this check a worker would pass the session
    binding as if it were the parent. Workers consume the parent's grant
    through ``stack_safe_merge.py --run``; they never write one. A pull request
    outside every instruction may still be the stacked successor of a live
    fleet invocation; the attempt is admitted and the script proves the lineage
    on GitHub before it writes anything.
    """
    if OPERATOR_FLAG not in argv:
        return False
    if _is_subagent_event(event):
        return False
    repo = _argv_value(argv, "--repo")
    pr = _argv_value(argv, "--pr")
    if not repo or not pr.isdigit():
        return False
    entry = find_instruction(repo, pr, path=_instruction_file_path())
    if entry is None:
        entry = fleet_instruction(repo, pr, path=_instruction_file_path())
    if entry is None:
        return False
    session, transcript = _session_binding(event)
    if not session or not transcript:
        return False
    return bool(receipt_verdict(entry, session_id=session, transcript_path=transcript).get("ok"))


def _is_interpreter(head: str) -> bool:
    name = Path(head.strip("'\"")).name
    return name.startswith("python") or head.startswith("$")


def _agent_runs_recorder(command: str) -> bool:
    """A shell segment that executes the instruction recorder or a host adapter.

    Resolved from argv like the grant-writer check, so ``cat``, ``grep``,
    ``git diff``, a linter or pytest naming the file only reads it, and the
    recorder's own read-only ``show`` stays allowed. Inline interpreter code
    (``python -c``, ``python - <<EOF``) that names the implementation is denied
    by text: no argv can be resolved for it, and the gap §6.2.12 names is
    exactly an agent reaching the Python API around the command filter.
    """
    inline_interpreter = False
    for words in _executed_segments(command):
        if not words:
            continue
        if Path(words[0].strip("'\"")).name in _HOOK_LAUNCHERS and any(
            Path(word.strip("'\"")).name in _RECORDER_ADAPTERS for word in words[1:]
        ):
            return True
        target = _invoked_target(words)
        if target is None:
            inline_interpreter = inline_interpreter or _is_interpreter(words[0])
            continue
        name, argv = target
        if name in _RECORDER_TARGETS:
            if argv and argv[0].strip("'\"") == "show":
                continue
            return True
        if name in _RECORDER_ADAPTERS:
            return True
        if name in _HOOK_LAUNCHERS and any(
            Path(word.strip("'\"")).name in _RECORDER_ADAPTERS for word in argv
        ):
            return True
    if inline_interpreter and any(token in command for token in _RECORDER_TOKENS):
        return True
    return False


def _shell_writes_host_transcript(command: str, event: dict[str, Any] | None = None) -> bool:
    """A shell segment that writes a host session transcript.

    Matched by shape (``.claude/projects/*.jsonl``) and, when the PreToolUse
    event names the live session's transcript, by that exact path as well, so
    the file the gate corroborates receipts against cannot be appended to from
    a tool call wherever the host keeps it.
    """
    _, live = _session_binding(event)
    live_names = {live, Path(live).name} - {""} if live else set()

    def _names(text: str) -> bool:
        return bool(_HOST_TRANSCRIPT.search(text)) or any(name in text for name in live_names)

    if not _names(command):
        return False
    for segment in split_segments(command):
        if not _names(segment):
            continue
        words = _argv_skip_env(segment_words(segment))
        head = Path(words[0].strip("'\"")).name if words else ""
        if head not in _READ_ONLY_HEADS or ">" in segment:
            return True
    for words in _executed_segments(command):
        if words and _invoked_target(words) is None and _is_interpreter(words[0]):
            return True
    return False


def _target_from_input(tool_name: str, tool_input: dict[str, Any]) -> tuple[str, str]:
    """Return (repo, pr) parsed conservatively from the tool input; ('', '') when unknown.

    Two MCP argument shapes reach this gate. Some servers pass a single
    ``repo="owner/name"`` with ``pull_number``; the GitHub MCP server splits the
    identity across ``owner`` + ``repo`` and spells the number ``pullNumber``.
    Parsing only the first shape yielded ``("name", "")`` for the second, which
    no receipt can match (``authorize_merge.py`` refuses a repo without an
    owner) and which silently disabled the stack-safety probe, since that probe
    returns early on an empty PR number.
    """
    repo = str(tool_input.get("repo") or tool_input.get("repository") or "")
    owner = str(tool_input.get("owner") or "")
    # Only join when the repo is a bare name: never rewrite an explicit owner/name.
    if owner and repo and "/" not in repo:
        repo = f"{owner}/{repo}"
    pr = str(
        tool_input.get("pull_number")
        or tool_input.get("pullNumber")
        or tool_input.get("pr")
        or tool_input.get("number")
        or ""
    )
    if not (repo and pr) and tool_name in {"Bash", "bash", "Shell", "shell"}:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        match = re.search(r"\bgh\s+pr\s+merge\s+(\d+)", command, re.I)
        if match:
            pr = match.group(1)
            repo_match = re.search(r"--repo\s+([\w.-]+/[\w.-]+)", command, re.I)
            repo = repo_match.group(1) if repo_match else ""
        else:
            # A REST merge carries both identifiers in the endpoint path, and
            # nowhere else. Without parsing them the stack probe returns early
            # on an empty PR number and every REST merge reads as safe -- so
            # recognising the transport in _segment_is_rest_pr_merge only
            # matters if the target can be resolved from it too.
            rest_match = REST_MERGE_TARGET.search(command)
            if rest_match:
                repo = f"{rest_match.group(1)}/{rest_match.group(2)}"
                pr = rest_match.group(3)
    return repo, pr


def grant_matches(
    entry: Any, repo: str, pr: str, head_sha: str, *, now: float | None = None
) -> bool:
    """True when ``entry`` is a live human grant for exactly repo#pr@head_sha.

    Every binding is required. A repository-wide "*" scope, a missing or
    unparseable head, a non-human issuer, a missing or past expiry, and an
    expiry further out than MAX_GRANT_TTL_SECONDS all fail: authorize_merge.py
    never writes such an entry, so one on disk is legacy or forged.
    """
    if not isinstance(entry, dict):
        return False
    stamp = time.time() if now is None else now
    expires = entry.get("expires_at")
    if not isinstance(expires, (int, float)) or isinstance(expires, bool):
        return False
    if expires <= stamp or expires > stamp + MAX_GRANT_TTL_SECONDS:
        return False
    if entry.get("issuer") != GRANT_ISSUER:
        return False
    entry_repo = str(entry.get("repo") or "")
    if not entry_repo or not repo or entry_repo != repo:
        return False
    entry_pr = str(entry.get("pr") or entry.get("number") or "").strip()
    if entry_pr in REPO_SCOPE or not entry_pr.isdigit() or not pr or entry_pr != str(pr).strip():
        return False
    entry_sha = str(entry.get("head_sha") or "").strip().lower()
    named_sha = head_sha.strip().lower()
    return bool(_FULL_SHA.match(entry_sha)) and named_sha == entry_sha


def find_grant(
    repo: str,
    pr: str,
    head_sha: str,
    *,
    path: Path | None = None,
    now: float | None = None,
) -> dict[str, Any] | None:
    """The first live human grant for repo#pr@head_sha in ``path``, else None."""
    source = path or _auth_file_path()
    if not source.is_file():
        return None
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
        entries = payload.get("authorizations", []) if isinstance(payload, dict) else []
    except (json.JSONDecodeError, OSError):
        return None
    for entry in entries if isinstance(entries, list) else []:
        if grant_matches(entry, repo, pr, head_sha, now=now):
            return dict(entry)
    return None


def _revocation(repo: str, pr: str, *, since: float | None = None) -> dict[str, Any] | None:
    """The operator's live cancellation covering ``repo#pr``, issued at or after ``since``.

    "Do not merge #735", "cancel the merge of #735" and the repository-wide
    forms are recorded by the same host prompt hook as the instruction they
    withdraw. The latest instruction wins: a cancellation withdraws every
    authority issued before it (a grant's ``issued_at`` is ``since``) until the
    operator authorizes again. A GitHub record carries no comparable issue time
    here, so a live cancellation withdraws it until a newer prompt instruction
    re-authorizes the pull request.
    """
    if not repo or not str(pr).strip().isdigit():
        return None
    return revocation_for(repo, str(pr).strip(), path=_instruction_file_path(), since=since)


def _file_authorizes(repo: str, pr: str, head_sha: str = "") -> bool:
    """True when a live, unrevoked human grant binds this exact repo, PR and named head."""
    grant = find_grant(repo, pr, head_sha)
    if grant is None:
        return False
    issued = grant.get("issued_at")
    since = (
        float(issued) if isinstance(issued, (int, float)) and not isinstance(issued, bool) else None
    )
    return _revocation(repo, pr, since=since) is None


def _github_verdict(repo: str, pr: str, head_sha: str) -> dict[str, Any]:
    """GitHub authorization verdict. A short or missing SHA fails closed."""
    if not repo or not str(pr).strip().isdigit() or not _FULL_SHA.match(head_sha.strip().lower()):
        return {
            "authorized": False,
            "reason": "the merge did not name the repository, PR and full head SHA",
        }
    return verdict_for_hook(repo, str(pr).strip(), head_sha.strip().lower())


def _github_authorizes(repo: str, pr: str, head_sha: str) -> bool:
    """True when a human GitHub record covers this head and no operator cancellation stands."""
    if not _github_verdict(repo, pr, head_sha).get("authorized"):
        return False
    return _revocation(repo, pr) is None


def _missing_detail(repo: str, pr: str, head_sha: str) -> str:
    """Why no authority covers the merge: an operator cancellation first, else GitHub's reason."""
    revoked = _revocation(repo, pr)
    if revoked is not None:
        return revocation_reason(revoked)
    return str(_github_verdict(repo, pr, head_sha).get("reason") or "")


_AUTH_LINE_IN_COMMAND = re.compile(r"(?i)authorize merge [\w.-]+/[\w.-]+#[1-9]\d*@[0-9a-fA-F]{40}")
_APPROVE_EVENT = re.compile(r'(?i)\bevent"?\s*[=:]\s*"?APPROVE\b')
#: MCP tools that create the review or comment the gate trusts (same act as
#: ``gh pr review`` / ``gh pr comment``): denied when they carry the record.
#: Matched case-insensitively on the tool part, whatever the server is called:
#: providers spell the same act differently, and an agent must not be able to
#: post the record by picking the provider this list forgot.
_GITHUB_RECORD_TOOL_SUFFIXES = (
    # github/github-mcp-server
    "__pull_request_review_write",
    "__add_comment_to_pending_review",
    "__add_issue_comment",
    "__update_issue_comment",
    "__add_reply_to_pull_request_comment",
    # earlier github-mcp-server and @modelcontextprotocol/server-github releases
    "__create_pull_request_review",
    "__create_and_submit_pull_request_review",
    "__create_pending_pull_request_review",
    "__submit_pending_pull_request_review",
    "__add_pull_request_review_comment_to_pending_review",
    "__create_issue_comment",
    # other GitHub MCP providers (``action`` carries the verdict, ``comment`` the text)
    "__add_review_to_pr",
    "__add_comment_to_issue",
)
#: Argument names a provider uses for the review verdict.
_REVIEW_VERDICT_KEYS = frozenset({"event", "action", "state", "review_event", "reviewevent"})
_PAYLOAD_VALUE_FLAGS = {
    "-f",
    "--raw-field",
    "-F",
    "--field",
    "--body",
    "-b",
    "-d",
    "--data",
    "--data-binary",
    "--data-raw",
}
_MAX_PAYLOAD_BYTES = 1_000_000


def _payload_text(path_text: str) -> str | None:
    """File body, or None when the path is missing, huge, or not a file."""
    raw = path_text.strip().strip("'\"")
    if not raw or raw == "-":
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        if not path.is_file() or path.stat().st_size > _MAX_PAYLOAD_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _referenced_payloads(words: list[str]) -> tuple[str, bool]:
    """Text of inline and file payloads. The flag is true when a file cannot be read.

    ``gh pr review`` and ``gh pr comment`` use ``-F`` as a body file. ``gh api``
    uses ``-F`` as a field, and ``@path`` as that field's file.
    """
    pr_body = _gh_record_subcommand(words) is not None
    file_flags = {"--body-file", "--input"}
    value_flags = set(_PAYLOAD_VALUE_FLAGS)
    if pr_body:
        file_flags.add("-F")
        value_flags.discard("-F")
    chunks: list[str] = []
    hidden = False
    index = 0
    while index < len(words):
        word = words[index]
        value = ""
        consumed = 1
        if word in value_flags and index + 1 < len(words):
            value = words[index + 1].strip("'\"")
            consumed = 2
        else:
            for flag in value_flags:
                if word.startswith(f"{flag}="):
                    value = word.split("=", 1)[1].strip("'\"")
                    break
        index += consumed
        if not value:
            continue
        if value.startswith("@"):
            body = _payload_text(value[1:])
            if body is None:
                hidden = True
            else:
                chunks.append(body)
        else:
            chunks.append(value)
    for flag in file_flags:
        named = _argv_value(words, flag)
        if not named:
            continue
        body = _payload_text(named)
        if body is None:
            hidden = True
        else:
            chunks.append(body)
    return "\n".join(chunks), hidden


def _url_is_github_api_record(token: str) -> bool:
    """True when this argv token is a URL whose host is exactly api.github.com."""
    from urllib.parse import urlparse

    parsed = urlparse(token.strip("'\""))
    if (parsed.hostname or "").lower() != "api.github.com":
        return False
    path = parsed.path or ""
    return "/reviews" in path or "/comments" in path


def _gh_record_subcommand(words: list[str]) -> str | None:
    """``review`` or ``comment`` when argv is ``gh pr review|comment`` or ``gh issue comment``.

    ``gh`` is matched by basename: ``/usr/bin/gh`` creates the same record.
    """
    if len(words) < 3 or Path(words[0]).name != "gh":
        return None
    if words[1] == "pr" and words[2] in {"review", "comment"}:
        return words[2]
    if words[1] == "issue" and words[2] == "comment":
        return "comment"
    return None


def _is_authorization_write(words: list[str]) -> bool:
    """True when this argv can create the GitHub review or comment the gate trusts."""
    if not words:
        return False
    head = Path(words[0]).name
    joined = " ".join(words)
    subcommand = _gh_record_subcommand(words)
    review = subcommand == "review"
    comment = subcommand == "comment"
    api = (
        head == "gh"
        and len(words) >= 2
        and words[1] == "api"
        and any(
            token in joined
            for token in (
                "/reviews",
                "/comments",
                "addPullRequestReview",
                "submitPullRequestReview",
                "addComment",
            )
        )
    )
    curl = head == "curl" and any(_url_is_github_api_record(word) for word in words)
    if not (review or comment or api or curl):
        return False
    if api or curl:
        method = (
            _argv_value(words, "-X")
            or _argv_value(words, "--method")
            or _argv_value(words, "--request")
        ).upper()
        writes = method in {"POST", "PATCH", "PUT"} or any(
            token in words for token in ("-d", "--data", "--data-binary", "--data-raw", "--input")
        )
        if api and "graphql" in words:
            writes = True
        if not writes:
            return False
    return True


def _segment_posts_github_authorization(words: list[str]) -> bool:
    """True when this argv would create, or could hide, the GitHub record the gate trusts."""
    if not _is_authorization_write(words):
        return False
    joined = " ".join(words)
    if any(token in joined for token in ("$(", "`", "<<")) or " <" in f" {joined}":
        return True
    if "--editor" in words or "--web" in words or "--approve" in words:
        return True
    if _gh_record_subcommand(words) == "review" and "-a" in words:
        return True  # gh pr review -a is --approve
    visible, hidden = _referenced_payloads(words)
    if hidden:
        return True
    blob = f"{joined}\n{visible}"
    return _AUTH_LINE_IN_COMMAND.search(blob) is not None or _APPROVE_EVENT.search(blob) is not None


def _approves(value: Any, depth: int = 0) -> bool:
    """True when any review-verdict argument, at any nesting, is APPROVE(D)."""
    if depth > 8:
        return False
    if isinstance(value, dict):
        for key, item in value.items():
            if (
                str(key).lower() in _REVIEW_VERDICT_KEYS
                and isinstance(item, str)
                and item.strip().upper() in {"APPROVE", "APPROVED"}
            ):
                return True
            if _approves(item, depth + 1):
                return True
    elif isinstance(value, list):
        return any(_approves(item, depth + 1) for item in value)
    return False


def _mcp_posts_github_authorization(tool_name: str, tool_input: dict[str, Any]) -> bool:
    """True when an MCP review/comment tool would submit APPROVE or post the line."""
    if not tool_name.lower().endswith(_GITHUB_RECORD_TOOL_SUFFIXES):
        return False
    if _approves(tool_input):
        return True
    return _AUTH_LINE_IN_COMMAND.search(json.dumps(tool_input, default=str)) is not None


def _shell_posts_github_authorization(command: str) -> bool:
    if ("<<" in command or "$(" in command or "`" in command) and any(
        _is_authorization_write(words) for words in _executed_segments(command)
    ):
        return True
    return any(_segment_posts_github_authorization(words) for words in _executed_segments(command))


def live_head_sha(repo: str, pr: str) -> str:
    """The PR's current head SHA from GitHub, lowercased. Raises ProbeError.

    L9_STACK_PROBE_FILE entries may carry ``sha`` so tests stay offline; an
    entry without one reports the head as unknown rather than guessing.
    """
    entry = _probe_file_entry(repo, pr)
    if entry is not None:
        sha = str(entry.get("sha") or "").strip().lower()
        if not _FULL_SHA.match(sha):
            raise ProbeError("probe file names no head sha", "probe_failed")
        return sha
    if not repo:
        raise ProbeError("no repository to recheck the head against", "no_repo")
    view = _gh_rest_json(f"repos/{repo}/pulls/{pr}")
    sha = str(((view or {}).get("head") or {}).get("sha") or "").strip().lower()
    if not _FULL_SHA.match(sha):
        raise ProbeError("REST did not report a head sha", "probe_failed")
    return sha


_LAST_EFFECTIVE: dict[str, str] = {}


def effective_merge_authority() -> dict[str, str]:
    """The last L9_MERGE_AUTHORIZED presence merge_gate actually read."""
    return dict(_LAST_EFFECTIVE)


def _human_breakglass() -> bool:
    """L9_MERGE_AUTHORIZED is human-set; it accepts the stack risk explicitly."""
    raw = os.environ.get("L9_MERGE_AUTHORIZED", "").strip()
    _LAST_EFFECTIVE["L9_MERGE_AUTHORIZED"] = "set" if raw else "empty"
    return bool(raw)


_SHA_INPUT_KEYS = ("sha", "head_sha", "expected_head_sha", "expected_head_oid", "match_head_commit")
_MATCH_HEAD_BASH = re.compile(r"--match-head-commit[= ]+([0-9a-fA-F]{7,40})")


def _head_sha_from_input(tool_name: str, tool_input: dict[str, Any]) -> str:
    """The head revision the caller names for this merge, or '' when unnamed."""
    for key in _SHA_INPUT_KEYS:
        value = tool_input.get(key)
        if value:
            return str(value)
    if tool_name in {"Bash", "bash", "Shell", "shell"}:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        match = _MATCH_HEAD_BASH.search(command)
        if match:
            return match.group(1)
    return ""


def _merge_authorized(tool_name: str, tool_input: dict[str, Any]) -> bool:
    # Authority only; stack safety is evaluated separately in evaluate(). Merge
    # authority is the human per-session breakglass or a scoped, expiring receipt
    # bound to the repo (and PR, and optionally the head revision). A standing
    # environment boolean is deliberately not consulted: an env var set once in
    # the account/session configuration must never grant unattended merge.
    if _human_breakglass():
        return True
    repo, pr = _target_from_input(tool_name, tool_input)
    head_sha = _head_sha_from_input(tool_name, tool_input)
    return _file_authorizes(repo, pr, head_sha) or _github_authorizes(repo, pr, head_sha)


def _executed_segments(command: str, depth: int = 0) -> list[list[str]]:
    """argv of every executed segment, descending ``bash -c``-style wrappers."""
    found: list[list[str]] = []
    for segment in split_segments(strip_heredoc_bodies(command)):
        found.append(_argv_skip_env(segment_words(segment)))
        if depth < 3:
            for sub in wrapper_subcommands(segment):
                found.extend(_executed_segments(sub, depth + 1))
    return found


_PASSTHROUGH_HEADS = {"env", "exec", "nohup", "nice", "command"}


def _invoked_target(words: list[str], depth: int = 0) -> tuple[str, list[str]] | None:
    """(script-or-module, argv after it) that ``words`` executes, else None.

    The target of an interpreter is its first non-option argument or its ``-m``
    module — so ``python3 x/authorize_merge.py`` runs the script while ``python
    -m ruff check x/authorize_merge.py`` runs ruff. A head that is an unexpanded
    variable (``"$GOV_PY"``) is read as an interpreter, because that is how the
    governed skills spell the locked venv. Launchers (``env``, ``uv run``,
    ``timeout``) are looked through.
    """
    if not words or depth > 4:
        return None
    head = words[0].strip("'\"")
    name = Path(head).name
    rest = words[1:]
    if name in _PASSTHROUGH_HEADS:
        while rest and ("=" in rest[0] or rest[0].startswith("-")):
            rest = rest[1:]
        return _invoked_target(rest, depth + 1)
    if name == "timeout":
        while rest and rest[0].startswith("-"):
            rest = rest[1:]
        return _invoked_target(rest[1:], depth + 1)
    if name == "uv":
        if rest[:1] != ["run"]:
            return None
        rest = rest[1:]
        valued = {"--with", "--python", "--project", "--directory"}
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in valued else rest[1:]
        return _invoked_target(rest, depth + 1)
    if name.startswith("python") or head.startswith("$"):
        index = 0
        while index < len(rest):
            word = rest[index]
            if word == "-m" and index + 1 < len(rest):
                return rest[index + 1], rest[index + 2 :]
            if word in {"-c", "-"}:
                return None
            if word.startswith("-"):
                index += 1
                continue
            return Path(word).name, rest[index + 1 :]
        return None
    return name, rest


def _script_argvs(command: str, script: str) -> list[list[str]]:
    """argv after ``script`` for every segment of the command that executes it.

    ``cat``, ``git diff``, ``grep`` or a linter naming the file only reads it.
    """
    module = script.removesuffix(".py")
    found: list[list[str]] = []
    for words in _executed_segments(command):
        target = _invoked_target(words)
        if target and target[0] in {script, module, f"ops.autonomy.{module}"}:
            found.append(target[1])
    return found


def _argv_value(argv: list[str], flag: str) -> str:
    for index, word in enumerate(argv):
        if word == flag and index + 1 < len(argv):
            return argv[index + 1].strip("'\"")
        if word.startswith(f"{flag}="):
            return word.split("=", 1)[1].strip("'\"")
    return ""


def _shell_writes_grant_file(command: str) -> bool:
    """A shell segment that names the grant or instruction file with anything but a reader.

    Name-based on purpose and therefore a speed bump, not a proof: it stops the
    ordinary agent path (``cat > …``, ``tee``, ``python - <<…``, ``cp``) while
    deliberate obfuscation remains the host-enforcement gap of §6.2.12.
    """
    return _shell_writes_record_file(command, PROTECTED_RECORD_FILES)


def _shell_writes_record_file(command: str, names: frozenset[str]) -> bool:
    """:func:`_shell_writes_grant_file` for the given record file names."""
    if not any(name in command for name in names):
        return False
    for segment in split_segments(command):
        if not any(name in segment for name in names):
            continue
        words = _argv_skip_env(segment_words(segment))
        head = Path(words[0]).name if words else ""
        if head not in _READ_ONLY_HEADS or ">" in segment:
            return True
    return False


#: The one record the tripwire guards in every switch mode. The merge grant file is not in
#: it: writing a grant stays allowed while the switch is disabled (CANONICAL_LAW §6.2.16).
_INSTRUCTION_RECORD_FILES = frozenset({INSTRUCTION_FILE_NAME})


def instruction_record_tripwire(
    tool_name: str, tool_input: dict[str, Any], event: dict[str, Any] | None = None
) -> str | None:
    """The deny reason for an agent tool call that would manufacture operator evidence.

    Switch-independent (ADR-0064, D-3): the recorder and its host adapters, and any command
    that names the instruction store or a host session transcript and is not a plain read. A
    plain read is a segment whose command is one of ``_READ_ONLY_HEADS`` and has no
    redirection, so ``cat``, ``jq`` and ``grep`` stay allowed while ``cp``, ``sha256sum`` and
    an interpreter are refused even when they would only read. The recorder's ``show`` stays
    allowed. It changes no merge decision: it runs after merge authority has decided, and it
    does not name the grant file.

    Under the shipped ``disabled`` switch this is the only check that answers for these
    commands. ``tests/ops/autonomy/test_instruction_record_tripwire.py``
    (``DISABLED_VERDICT_CHANGES``) lists every command of the merge suites' corpus whose
    verdict it changed there; no verdict changed under ``strict``.
    """
    if tool_name in FILE_TOOL_NAMES:
        _, live = _session_binding(event)
        for key in ("file_path", "notebook_path", "path"):
            value = str(tool_input.get(key) or "")
            if not value:
                continue
            if Path(value).name in _INSTRUCTION_RECORD_FILES or _HOST_TRANSCRIPT.search(value):
                return INSTRUCTION_RECORD_TRIPWIRE_REASON
            if live and Path(value).name == Path(live).name:
                return INSTRUCTION_RECORD_TRIPWIRE_REASON
        return None
    if tool_name in SHELL_TOOL_NAMES:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        if (
            _agent_runs_recorder(command)
            or _shell_writes_record_file(command, _INSTRUCTION_RECORD_FILES)
            or _shell_writes_host_transcript(command, event)
        ):
            return INSTRUCTION_RECORD_TRIPWIRE_REASON
    return None


def _file_tool_writes_grant_file(tool_input: dict[str, Any]) -> bool:
    for key in ("file_path", "notebook_path", "path"):
        value = str(tool_input.get(key) or "")
        if value and Path(value).name in PROTECTED_RECORD_FILES:
            return True
        if value and _HOST_TRANSCRIPT.search(value):
            return True
    return False


def _command_enables_auto_merge(command: str) -> bool:
    """`gh pr merge --auto` or a PUT to the REST auto-merge route."""
    for words in _executed_segments(command):
        if len(words) >= 3 and words[:3] == ["gh", "pr", "merge"] and "--auto" in words:
            return True
        method = _argv_value(words, "-X") or _argv_value(words, "--method")
        if method.upper() == "PUT" and any(
            REST_AUTO_MERGE_PATH.search(word.strip("'\"")) for word in words
        ):
            return True
    # CIR-L11 F1 (fix-first): the same PUT inside an inline interpreter program.
    return _inline_program_writes(command, _INLINE_AUTO_MERGE)


#: Flags by which gh api (``-f``/``-F``/``--field``/``--raw-field``/``--input``) or curl
#: (``-d``/``--data*``/``--json``, and ``-T``/``--upload-file``, which curl sends as PUT) send
#: a body. With no explicit method either tool then writes (gh api switches to POST), so a
#: merge-async path with one of these is a write.
_BODY_FLAGS = (
    "--field",
    "--raw-field",
    "--input",
    "--data",
    "--json",
    "--upload-file",
    "-f",
    "-F",
    "-d",
    "-T",
)


def _segment_writes_merge_async(words: list[str]) -> bool:
    """A non-GET call to REST ``pulls/{n}/merge-async`` (gh api or curl). Fails closed.

    An explicit method decides (GET and HEAD read). With no method, any body flag makes it a
    write; ``-f`` glued to curl flags (``-fsSL``) also counts, so such a read must say ``-X GET``.
    """
    if not any(REST_MERGE_ASYNC_PATH.search(word.strip("'\"").split("?", 1)[0]) for word in words):
        return False
    method = _rest_method(words)
    if method:
        return method not in {"GET", "HEAD"}
    return any(word.strip("'\"").startswith(_BODY_FLAGS) for word in words)


#: An interpreter given an inline program (``-c``/``-e``/``-E``, or a heredoc / here-string
#: such as ``python3 - <<'PY'``). Its program is one opaque word to the segment reader, so
#: the route and the method inside it are read from the raw command text instead (CIR-L11 F1).
_INLINE_INTERPRETER = re.compile(
    r"(?:^|[\s/;&|(`])(?:python[0-9.]*|pypy[0-9.]*|node(?:js)?|deno|bun|ruby|perl|php|lua"
    r"|bash|sh|zsh|dash|ksh|pwsh|powershell|osascript)\b[^\n;&|]*?(?:\s-[A-Za-z]*[ceE]\b|<<)",
    re.I,
)
#: A write inside such a program: a quoted write method, a method flag naming one, or a quoted
#: body / upload flag (which makes gh api or curl write without a method).
_INLINE_WRITE = re.compile(
    r"""['"](?:PUT|POST|PATCH|DELETE)['"]"""
    r"""|(?:-X|--method|--request)[\s=,'"]*(?:PUT|POST|PATCH|DELETE)\b"""
    r"""|method\s*[:=]\s*['"](?:PUT|POST|PATCH|DELETE)['"]"""
    r"""|\.(?:put|post|patch)\s*\("""
    r"""|['"](?:-f|-F|--field|--raw-field|--input|-d|--data[\w-]*|--json|-T|--upload-file)['"]""",
    re.I,
)
_INLINE_MERGE_ASYNC = re.compile(r"repos/[^/\s'\"]+/[^/\s'\"]+/pulls/\d+/merge-async\b", re.I)
_INLINE_AUTO_MERGE = re.compile(
    r"repos/([^/\s'\"]+)/([^/\s'\"]+)/pulls/(\d+)/ccr/auto_merge\b", re.I
)


def _inline_program_writes(command: str, route: re.Pattern[str]) -> bool:
    """True when an inline interpreter program in *command* names *route* and a write.

    Static and fail-closed: the literal route and a write token in the command text are
    enough; a program that only reads (no write method, no body flag) is left alone. A route
    assembled at run time (a shell or program variable) is beyond a static reader.
    """
    return bool(
        _INLINE_INTERPRETER.search(command)
        and route.search(command)
        and _INLINE_WRITE.search(command)
    )


def _command_writes_merge_async(command: str) -> bool:
    return any(
        _segment_writes_merge_async(words) for words in _executed_segments(command)
    ) or _inline_program_writes(command, _INLINE_MERGE_ASYNC)


def _is_merge_async_tool(tool_name: str, tool_input: dict[str, Any]) -> bool:
    """An MCP merge tool driving the asynchronous merge (``async`` or a ``merge_action`` field)."""
    if not _is_merge_tool(tool_name):
        return False
    return "async" in _mcp_action_words(tool_name) or "merge_action" in (tool_input or {})


def _merge_async_reason(tool_name: str, tool_input: dict[str, Any]) -> str | None:
    """CIR-L11: a merge-async write outside the merge tool, denied in every mode."""
    if _is_merge_async_tool(tool_name, tool_input):
        return MERGE_ASYNC_DENY_REASON
    if tool_name in SHELL_TOOL_NAMES:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        if _command_writes_merge_async(command):
            return MERGE_ASYNC_DENY_REASON
    return None


def _mcp_action_words(tool_name: str) -> list[str]:
    """Lower-case words of an MCP tool's action (``mcp__<server>__<action>``), else []."""
    if not tool_name.startswith("mcp__"):
        return []
    action = tool_name.split("__")[-1]
    return [w for w in re.split(r"[_\-\s]+", _CAMEL.sub("_", action).lower()) if w]


def _is_auto_merge_tool(tool_name: str) -> bool:
    """An MCP tool that turns auto-merge on, whatever its server is called (F13)."""
    if tool_name.endswith(AUTO_MERGE_TOOL_SUFFIX):
        return True
    words = _mcp_action_words(tool_name)
    joined = "_".join(words)
    if not ("auto_merge" in joined or "automerge" in words):
        return False
    return words[0] in _MCP_AUTO_MERGE_VERBS


def _is_merge_tool(tool_name: str) -> bool:
    """Any merge transport exposed as a tool, judged by its action, not its server (F13)."""
    if tool_name in DENY_TOOL_NAMES or tool_name.endswith(MERGE_TOOL_SUFFIX):
        return True
    words = _mcp_action_words(tool_name)
    if not words or _is_auto_merge_tool(tool_name) or words[0] not in _MCP_MERGE_VERBS:
        return False
    if words[0] == "merge":
        return len(words) == 1 or any(word in _MCP_MERGE_NOUNS for word in words[1:])
    return "merge" in words[1:]


def _is_merge_attempt(tool_name: str, tool_input: dict[str, Any]) -> bool:
    """Any merge transport or merge-authorizing step, in any switch mode."""
    if _is_merge_tool(tool_name) or _is_auto_merge_tool(tool_name):
        return True
    if tool_name not in SHELL_TOOL_NAMES:
        return False
    command = str(tool_input.get("command") or tool_input.get("cmd") or "")
    return bool(
        MERGE_BASH.search(command)
        or _command_is_pr_merge(command)
        or _command_enables_auto_merge(command)
        or _command_writes_merge_async(command)
        or _script_argvs(command, "stack_safe_merge.py")
        or _script_argvs(command, "authorize_merge.py")
    )


def _role_merge_reason(
    tool_name: str, tool_input: dict[str, Any], session_id: str | None
) -> str | None:
    """Why this session's role never merges, or None: a swarm child and an auditor."""
    if not _is_merge_attempt(tool_name, tool_input):
        return None
    if session_role.is_child(session_id):
        return SWARM_CHILD_MERGE_REASON
    return AUDITOR_MERGE_REASON if session_role.is_auditor(session_id) else None


def _pinned_items(argv: list[str], flag: str) -> list[tuple[str, str]]:
    """``<pr>@<sha>`` items following ``flag`` (up to the next flag), or in ``flag=item``."""
    words: list[str] = []
    for index, word in enumerate(argv):
        if word.startswith(f"{flag}="):
            words.append(word.split("=", 1)[1])
        elif word == flag:
            for item in argv[index + 1 :]:
                if item.startswith("-"):
                    break
                words.append(item)
    items: list[tuple[str, str]] = []
    for word in words:
        pr, _, sha = word.strip("'\"").partition("@")
        items.append((pr, sha.lower()))
    return items


def _queue_items(argv: list[str]) -> list[tuple[str, str]]:
    """``<pr>@<sha>`` items following ``--queue`` (up to the next flag)."""
    return _pinned_items(argv, "--queue")


def _batch_items(argv: list[str]) -> list[tuple[str, str]]:
    """``<pr>@<sha>`` items following ``--batch``: a base without a queue, one ``--run`` each."""
    return _pinned_items(argv, "--batch")


def _train_items(argv: list[str]) -> list[str]:
    """PR numbers following ``--train`` (up to the next flag)."""
    if "--train" not in argv:
        return []
    items: list[str] = []
    for word in argv[argv.index("--train") + 1 :]:
        if word.startswith("-"):
            break
        items.append(word.strip("'\""))
    return items


def _stack_safe_run_reason(argv: list[str]) -> str | None:
    """Deny a ``stack_safe_merge.py --run`` or ``--queue`` that no human grant covers.

    The helper's own entrypoint re-verifies the grant against the live head; this
    check exists because its inner ``gh`` calls are subprocesses no hook sees.

    ``--queue`` is the only sanctioned enqueue. Ad-hoc auto-merge stays denied
    (AUTO_MERGE_DENY_REASON) because an armed auto-merge waits for a future
    head that no grant can bind. The queue path is allowed because the helper
    binds the grant to the head itself: it enqueues only a granted ``board=merge``
    head into a base whose rules carry ``merge_queue``, accepts the enqueue only
    when the PR is observed queued at that head (otherwise it disarms), and its
    watcher dequeues -- or reports UNBOUND_QUEUE_ENTRY and stops enqueuing for
    the repository -- when the head moves. Whether GitHub itself drops a queued
    PR on a push is UNKNOWN: its documented removal reasons do not name a push,
    and a push by a writer leaves auto-merge enabled. So the binding does not
    rest on GitHub; it rests on the watcher.
    """
    # Both name exact heads, so both need the same grant for each one.
    queued = [*_queue_items(argv), *_batch_items(argv)]
    trained = _train_items(argv)
    if trained:
        # --train enqueues heads that do not exist yet (regen_refresh creates them), so no
        # grant can name them. It runs only where no per-head grant is required: the
        # merge-authority switch is disabled, or every PR is routine under scoped authority.
        repo = _argv_value(argv, "--repo")
        if merge_authority_switch.disabled():
            return None
        unrouted = [pr for pr in trained if not merge_authority_switch.routine(repo, pr)]
        if not unrouted:
            return None
        return (
            f"{MERGE_DENY_REASON} --train re-enqueues refreshed heads that no grant binds; "
            "with merge authority enforced, enqueue each granted head with "
            f"--queue <pr>@<sha> instead (not routine: "
            + ", ".join(f"#{pr}" for pr in unrouted)
            + ")"
        )
    if "--run" not in argv and not queued:
        return None
    # D-02 F7: L9_MERGE_AUTHORIZED is not read here. stack_safe_merge.py never honours it
    # (its environment belongs to whoever runs it), so a gate that waived the grant on it
    # let through a run the tool then refused. The breakglass still covers the direct
    # transports this hook judges; the merge tool needs a grant or a GitHub record.
    _LAST_EFFECTIVE["L9_MERGE_AUTHORIZED"] = "not honoured by stack_safe_merge.py"
    repo = _argv_value(argv, "--repo")
    if queued:
        for item_pr, item_sha in queued:
            if not (
                _file_authorizes(repo, item_pr, item_sha)
                or _github_authorizes(repo, item_pr, item_sha)
                or merge_authority_switch.routine(repo, item_pr)
            ):
                detail = _missing_detail(repo, item_pr, item_sha)
                return (
                    f"{MERGE_DENY_REASON} Missing prerequisite: {detail}. "
                    f"(item {repo or '<repo?>'}#{item_pr or '<pr?>'}"
                    f"@{item_sha or '<sha?>'})"
                )
        return None
    pr = _argv_value(argv, "--pr")
    head_sha = _argv_value(argv, "--head-sha")
    if _file_authorizes(repo, pr, head_sha) or _github_authorizes(repo, pr, head_sha):
        return None
    # Scoped merge authority (L9-ORG-007): a routine PR needs no human grant. Only this
    # transport is waived, because stack_safe_merge.py enforces the routine bar (audit PASS
    # plus required CI at the head); raw gh/REST/MCP merges stay under the grant check.
    if merge_authority_switch.routine(repo, pr):
        return None
    detail = _missing_detail(repo, pr, head_sha)
    return (
        f"{MERGE_DENY_REASON} Missing prerequisite: {detail}. "
        f"(target {repo or '<repo?>'}#{pr or '<pr?>'}"
        f"@{head_sha or '<head-sha not named>'}; effective L9_MERGE_AUTHORIZED="
        f"{_LAST_EFFECTIVE.get('L9_MERGE_AUTHORIZED', 'unread')})"
    )


def _authorized_merge_reason(
    command: str,
    tool_name: str,
    tool_input: dict[str, Any],
    target: tuple[str, str, str] | None = None,
) -> str | None:
    """Authority first, then stack safety. None when the merge may proceed.

    ``target`` is (repo, pr, head_sha) read from the merge segment itself; MCP
    calls leave it None and are read from their structured input.
    """
    effective = lambda: _LAST_EFFECTIVE.get("L9_MERGE_AUTHORIZED", "unread")  # noqa: E731
    if target is None:
        authorized = _merge_authorized(tool_name, tool_input)
        stack_target = None
    else:
        authorized = _human_breakglass() or _file_authorizes(*target) or _github_authorizes(*target)
        stack_target = (target[0], target[1])
    if not authorized:
        if target is None:
            named_repo, named_pr = _target_from_input(tool_name, tool_input)
            named_sha = _head_sha_from_input(tool_name, tool_input)
        else:
            named_repo, named_pr, named_sha = target
        detail = _missing_detail(named_repo, named_pr, named_sha)
        missing = f" Missing prerequisite: {detail}." if detail else ""
        return f"{MERGE_DENY_REASON}{missing} (effective L9_MERGE_AUTHORIZED={effective()})"
    if _human_breakglass():
        return None
    stack = _stack_safety_reason(command, tool_name, tool_input, stack_target)
    if stack:
        return f"{stack} (effective L9_MERGE_AUTHORIZED={effective()})"
    return None


def _shell_merge_reason(command: str, tool_name: str) -> str | None:
    """Judge every executed merge segment on its own argv; deny the first failure.

    A command that names a merge only in a form no segment parse can resolve
    (``eval``, an unusual wrapper) cannot be bound to a grant, so it is denied
    unless the human breakglass is set.
    """
    segments = _merge_segments(command)
    if not segments:
        if _human_breakglass():
            return None
        return (
            f"{MERGE_DENY_REASON} (no executed merge segment could be resolved to a "
            "repository, PR and head; run the merge as its own command)"
        )
    for segment in segments:
        if _names_admin(_argv_skip_env(segment_words(segment))):
            return NEVER_WAIVE_REASON
        reason = _authorized_merge_reason(
            segment, tool_name, {"command": segment}, _segment_merge_target(segment)
        )
        if reason:
            return reason
    return None


#: git global options that take the next word as their value.
_GIT_GLOBAL_VALUED = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
)
#: `git push` options that force, whatever else the command says.
_FORCE_PUSH_OPTS = frozenset({"--force", "--force-with-lease", "--force-if-includes"})
#: Short `git push` options that take a value, so their value is not read as a flag cluster.
_PUSH_SHORT_VALUED = frozenset({"-o"})


def _git_subcommand(words: list[str]) -> tuple[str | None, list[str]]:
    """(git subcommand, its arguments) for a git argv, else (None, [])."""
    index = 0
    while index < len(words) and ENV_ASSIGN_RE.match(words[index]):
        index += 1
    if index >= len(words) or Path(words[index]).name != "git":
        return None, []
    index += 1
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in _GIT_GLOBAL_VALUED else 1
    if index >= len(words):
        return None, []
    return words[index], words[index + 1 :]


def _push_args_force(args: list[str]) -> bool:
    """True when a `git push` argument list forces: a force option, a short-option cluster
    holding ``f`` (``-f``, ``-fu``), or a ``+`` refspec."""
    skip = False
    for arg in args:
        if skip:
            skip = False
            continue
        if arg == "--":
            return any(rest.startswith("+") for rest in args[args.index(arg) + 1 :])
        base = arg.split("=", 1)[0]
        if base in _FORCE_PUSH_OPTS:
            return True
        if arg.startswith("--"):
            continue
        if arg.startswith("-") and len(arg) > 1:
            if arg in _PUSH_SHORT_VALUED:
                skip = True
                continue
            if "f" in arg[1:]:
                return True
            continue
        if arg.startswith("+"):
            return True
    return False


def _forces_push(command: str) -> bool:
    """True when a git push this command executes forces the remote ref (#1505).

    Judged on each executed push's own arguments, never on the text around it: a branch
    named ``…/P1-F``, a later ``rm -f`` or a heredoc body that mentions force made an
    auditor's fast-forward of a lane branch read as a force-push (witness: issue #1505,
    campaign pec-hardening-2026-12, PRs #1501-#1503). A git word that is not a builtin
    (an alias) is still judged by the pattern on its own command (fail closed), and a
    command the parser cannot read falls back to the pattern on the whole line.
    """
    # nosemgrep: l9.baseline.python.broad-except -- unreadable: wider old rule
    try:
        commands = unwrap_command(strip_heredoc_bodies(command)).commands
    except Exception:  # noqa: BLE001 - an unreadable command keeps the old, wider rule
        return bool(FORCE_PUSH_BASH.search(command))
    builtins = None
    for inner in commands:
        try:
            words = argv_words(inner)  # a redirection is not a push argument (#1688)
        except ValueError:
            if FORCE_PUSH_BASH.search(inner):
                return True
            continue
        sub, args = _git_subcommand(words)
        if sub is None:
            continue
        if sub == "push":
            if _push_args_force(args):
                return True
            continue
        if builtins is None:
            builtins = _git_builtin_names()
        if sub not in builtins and FORCE_PUSH_BASH.search(inner):
            return True
    return False


def _git_builtin_names() -> frozenset[str]:
    try:
        from first_publication_gate import _git_builtins
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.first_publication_gate import _git_builtins
    return _git_builtins()


#: The body of an inline alias (`git -c alias.x='reset --hard' x`), read without `git`.
_ALIAS_NEVER_WAIVED = re.compile(r"\breset\b[^;&|]*\s--hard\b|\bclean\s+-fd\b", re.I)
_NEVER_WAIVE_TEXT = (HARD_RESET_BASH, CLEAN_FD_BASH, ADMIN_MERGE_BASH, _ALIAS_NEVER_WAIVED)


def _guardrail_destroys(command: str) -> bool | None:
    """True when ``git_guardrails`` (the one brain for destructive git effects, CTO ANSWER
    Q3) reads a hard reset or a forced clean of directories in what ``command`` executes;
    None when it cannot read the command.

    The guardrail is asked with a static clean probe, so it names each operation's effect
    without reading any repository: merge_gate's rule is that these operations are never
    waived, whatever the tree holds, while the guardrail itself judges the same operations
    by what the tree holds."""
    try:
        import git_guardrails  # noqa: PLC0415 - one classifier for destructive git effects
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy import git_guardrails  # type: ignore[no-redef]
    probe = git_guardrails.StaticProbe(published_head=False, unique_commits=False, lease_known=True)
    # nosemgrep: l9.baseline.python.broad-except -- unreadable: old patterns judge
    try:
        decision = git_guardrails.evaluate_command(
            command, git_guardrails.GuardContext(env={}, probe=probe)
        )
    except Exception:  # noqa: BLE001 - an unreadable command is judged by the old patterns
        return None
    for finding in decision.findings:
        operation = finding.operation
        if operation.startswith("git reset --hard"):
            return True
        if operation.startswith("git clean") and finding.effect is (
            git_guardrails.Effect.UNTRACKED_DELETION
        ):
            flags = [word for word in operation.split()[2:] if word.startswith("-")]
            short = "".join(word[1:] for word in flags if not word.startswith("--"))
            if "d" in short:
                return True
    return False


def _names_admin(words: list[str]) -> bool:
    """``--admin`` in any spelling gh accepts: bare, or ``--admin=<value>`` (#1736 audit)."""
    return any(word == "--admin" or word.startswith("--admin=") for word in words)


#: A heredoc opener and its delimiter; group 1 is the quote (or backslash) that makes the
#: body literal. An unquoted body runs its ``$( … )`` and backtick substitutions.
_HEREDOC_OPENER = re.compile(r"<<-?\s*(['\"\\]?)([A-Za-z_][A-Za-z0-9_]*)")


def _expanding_heredoc_bodies(command: str) -> list[str]:
    """Bodies of unquoted heredocs that carry a command substitution (the shell runs it)."""
    lines = command.splitlines()
    found: list[str] = []
    index = 0
    while index < len(lines):
        opener = _HEREDOC_OPENER.search(lines[index])
        if opener is None:
            index += 1
            continue
        quoted, delimiter = opener.group(1), opener.group(2)
        end = next(
            (later for later in range(index + 1, len(lines)) if lines[later].strip() == delimiter),
            len(lines),
        )
        body = "\n".join(lines[index + 1 : end])
        if not quoted and ("$(" in body or "`" in body):
            found.append(body)
        index = end + 1
    return found


def _executes_never_waived(command: str) -> bool:
    """True when a command this one executes is a hard reset, a forced clean of directories
    or an admin merge (lane GATE-EFFECT).

    Hard reset and clean are read by ``git_guardrails`` (``_guardrail_destroys``), the one
    classifier for destructive git effects (CTO ANSWER Q3): merge_gate keeps the rule that
    they are never waived and no longer parses them itself. Before this, merge_gate ran its
    own patterns over the whole line, so a heredoc or a ``gh api`` body that mentioned
    ``git reset --hard`` was refused, while ``git clean -f -d`` was not. An admin merge is
    read here (no guardrail classifies it). A git word that is not a builtin (an alias the
    guardrail does not resolve) and a command no parser can read are still judged by the
    patterns on their own text (fail closed).

    Fail closed (spec F5, #1736 audit): a heredoc fed to a shell is that shell's script and
    is unwrapped as commands (bodies are not stripped first); an unquoted heredoc runs its
    command substitutions, so such a body keeps the text patterns; and when the unwrapper
    reports anything it could not read (a command word built at run time, an unterminated
    quote, nesting too deep), the whole command keeps the text patterns. Each command the
    unwrapper does read is put to the guardrail again on its own.
    """

    def patterned(text: str) -> bool:
        return any(pattern.search(text) for pattern in _NEVER_WAIVE_TEXT)

    destroys = _guardrail_destroys(command)
    if destroys is None:
        return patterned(command)
    if destroys:
        return True
    if any(patterned(body) for body in _expanding_heredoc_bodies(command)):
        return True
    # nosemgrep: l9.baseline.python.broad-except -- unreadable: wider old rule
    try:
        unwrapped = unwrap_command(command)
    except Exception:  # noqa: BLE001 - an unreadable command keeps the old, wider rule
        return patterned(command)
    if unwrapped.unparseable:
        return patterned(command)
    builtins = None
    for inner in unwrapped.commands:
        try:
            words = _argv_skip_env(segment_words(inner))
        except ValueError:
            if patterned(inner):
                return True
            continue
        if words and Path(words[0]).name == "gh":
            if words[1:3] == ["pr", "merge"] and _names_admin(words):
                return True
            continue
        sub, _args = _git_subcommand(words)
        if sub is None:
            continue
        if builtins is None:
            builtins = _git_builtin_names()
        if sub not in builtins:
            if patterned(inner):
                return True
            continue
        if _guardrail_destroys(inner) is not False:
            return True
    return False


def _never_waive_command(command: str) -> bool:
    return _forces_push(command) or _executes_never_waived(command)


def _never_waive_tool(tool_name: str, tool_input: dict[str, Any]) -> bool:
    if _is_merge_tool(tool_name) and bool(
        tool_input.get("admin") or tool_input.get("admin_override")
    ):
        return True
    return False


def _deny(reason: str) -> int:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    return 0


def _rest_method(words: list[str]) -> str:
    """The HTTP method a gh api / curl segment names (-X, --method, --request, -XPUT)."""
    for flag in _REST_METHOD_FLAGS:
        value = _argv_value(words, flag)
        if value:
            return value.upper()
    for word in words:
        if word.startswith("-X") and len(word) > 2 and word[2:].isalpha():
            return word[2:].upper()
    return ""


def _segment_puts_auto_merge(words: list[str]) -> bool:
    """A raw PUT to REST ``…/pulls/{n}/ccr/auto_merge`` (gh api or curl)."""
    return _rest_method(words) == "PUT" and any(
        REST_AUTO_MERGE_PATH.search(word.strip("'\"").split("?", 1)[0]) for word in words
    )


def _graphql_payload(words: list[str]) -> tuple[str, bool] | None:
    """(argv and payload-file text, some file unreadable) of a GraphQL call, else None."""
    graphql = (len(words) >= 3 and words[:3] == ["gh", "api", "graphql"]) or any(
        word.strip("'\"").split("?", 1)[0].rstrip("/").endswith("/graphql") for word in words
    )
    if not graphql:
        return None
    payload, unreadable = _referenced_payloads(words)
    chunks = [*words, payload]
    for word in words:
        # gh api fields name a file as key=@path (``-F query=@mutation.graphql``).
        key, sep, value = word.strip("'\"").partition("=@")
        if sep and key and not key.startswith("-"):
            body = _payload_text(value)
            if body is None:
                unreadable = True
            else:
                chunks.append(body)
    return "\n".join(chunks), unreadable


def _segment_enqueues_over_graphql(words: list[str]) -> bool:
    """A GraphQL call whose inline or file payload names the ``enqueuePullRequest`` mutation.

    An unreadable payload file on a GraphQL call counts as naming it (fail closed).
    """
    payload = _graphql_payload(words)
    return payload is not None and (payload[1] or bool(GRAPHQL_ENQUEUE.search(payload[0])))


_PR_URL = re.compile(r"^https?://github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)", re.I)
_REMOTE_REPO = re.compile(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", re.I)
_AUTO_MERGE_TARGET = re.compile(r"repos/([^/\s]+)/([^/\s]+)/pulls/(\d+)/ccr/auto_merge", re.I)


def _command_dir(event: dict[str, Any] | None) -> Path:
    """The directory the shell command runs in: the event's own cwd, else this process's.

    Not the L4 workspace (``WS`` / ``L9_L4_WORKSPACE``): a repo-less CLI merge resolves its
    repository from the directory it runs in, so the gate reads the same remote.
    """
    event = event or {}
    tool_input = event.get("tool_input") or {}
    for source in (tool_input if isinstance(tool_input, dict) else {}, event):
        for key in ("cwd", "working_directory"):
            value = source.get(key)
            if isinstance(value, str) and value.strip() and Path(value).is_dir():
                return Path(value)
    return Path.cwd()


def _origin_repo(event: dict[str, Any] | None) -> str:
    """owner/name of the command directory's ``origin`` remote on github.com; '' when unread."""
    try:
        workspace = _command_dir(event)
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(workspace), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return ""
    match = _REMOTE_REPO.search(proc.stdout.strip()) if proc.returncode == 0 else None
    return f"{match.group(1)}/{match.group(2)}" if match else ""


def _cli_merge_repo(rest: list[str]) -> str:
    """The repository a CLI merge names (--repo/-R, else a PR URL); '' when it names none."""
    repo, _, _ = _segment_merge_target(" ".join(rest))
    if repo:
        return repo
    args, index = rest[3:], 0
    while index < len(args):
        word = args[index]
        if word in _CLI_VALUE_FLAGS:
            index += 2
            continue
        if not word.startswith("-"):
            match = _PR_URL.match(word.strip("'\""))
            return f"{match.group(1)}/{match.group(2)}" if match else ""
        index += 1
    return ""


def _auto_merge_put_target(words: list[str]) -> tuple[str, str]:
    """(owner/name, pr) a REST auto-merge PUT names; repo '' for a {owner}/{repo} placeholder."""
    for word in words:
        match = _AUTO_MERGE_TARGET.search(word.strip("'\""))
        if match:
            repo = "" if "{" in match.group(0) else f"{match.group(1)}/{match.group(2)}"
            return repo, match.group(3)
    return "", ""


def _cli_merge_pr(rest: list[str]) -> str:
    """The PR number a CLI merge names (a number or a PR URL); '' otherwise."""
    _, pr, _ = _segment_merge_target(" ".join(rest))
    if pr:
        return pr
    for word in rest[3:]:
        match = _PR_URL.match(word.strip("'\""))
        if match:
            return match.group(3)
    return ""


def _probe_base(repo: str, pr: str) -> str:
    """The PR's base from the offline probe (the ``base`` stack_safe_merge.pr_base reads); ''."""
    if not pr:
        return ""
    try:
        entry = _probe_file_entry(repo, pr)
    except RuntimeError:
        return ""
    return str((entry or {}).get("base") or "")


def _probe_targets() -> set[tuple[str, str]] | None:
    """Every (repo, base) the offline probe knows; None when there is no readable probe."""
    override = os.environ.get("L9_STACK_PROBE_FILE", "").strip()
    if not override:
        return None
    try:
        payload = json.loads(Path(override).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    targets: set[tuple[str, str]] = set()
    for key, entry in payload.items():
        repo = str(key).partition("#")[0]
        if repo and isinstance(entry, dict) and entry.get("base"):
            targets.add((repo.lower(), str(entry["base"])))
    return targets


def _listed(queues: frozenset[tuple[str, str]], repo: str, pr: str) -> bool:
    """True when *repo*'s PR *pr* merges into a listed base. With the base unknown (the gate
    reads nothing live), any listed base of the repository counts: it fails closed."""
    base = _probe_base(repo, pr)
    if base:
        return (repo.lower(), base) in queues
    return any(listed == repo.lower() for listed, _ in queues)


class QueueConfigError(RuntimeError):
    """ops/config/merge-queue.json cannot be read or does not match l9.merge-queue.v1."""


def merge_queue_file() -> Path:
    override = os.environ.get(MERGE_QUEUE_FILE_ENV, "").strip()
    return Path(override).expanduser() if override else MERGE_QUEUE_FILE


def load_merge_queues(path: Path | None = None) -> frozenset[tuple[str, str]]:
    """The (repo, base) pairs where a merge queue exists: the gate's only source of queue state.

    The file never enables a queue; it tells the gate where one exists. Repository names
    compare case-insensitively (GitHub's rule); a base is an exact branch name.
    Raises QueueConfigError when the file is unreadable or malformed.
    """
    path = path or merge_queue_file()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise QueueConfigError(f"unreadable: {exc}") from exc
    if not isinstance(payload, dict):
        raise QueueConfigError("not a JSON object")
    extra = sorted(set(payload) - {"$schema", "schema", "queues"})
    if extra:
        raise QueueConfigError(f"unknown keys {extra}")
    if "$schema" in payload and not isinstance(payload["$schema"], str):
        raise QueueConfigError("$schema is not a string")
    if "schema" in payload and payload["schema"] != MERGE_QUEUE_SCHEMA:
        raise QueueConfigError(f"schema is not {MERGE_QUEUE_SCHEMA}")
    queues = payload.get("queues")
    if not isinstance(queues, list):
        raise QueueConfigError("queues is not a list")
    found: set[tuple[str, str]] = set()
    for index, entry in enumerate(queues):
        if not isinstance(entry, dict) or set(entry) != {"repo", "base"}:
            raise QueueConfigError(f"queues[{index}] must name exactly one repo and one base")
        repo, base = entry["repo"], entry["base"]
        if not isinstance(repo, str) or not _QUEUE_REPO.match(repo):
            raise QueueConfigError(f"queues[{index}].repo is not owner/name")
        if not isinstance(base, str) or not _QUEUE_BASE.match(base):
            raise QueueConfigError(f"queues[{index}].base is not one branch name")
        key = (repo.lower(), base)
        if key in found:
            raise QueueConfigError(f"queues[{index}] repeats {repo}@{base}")
        found.add(key)
    return frozenset(found)


_GH_GLOBAL_REPO_FLAGS = ("-R", "--repo")


def _raw_executed_segments(command: str, depth: int = 0) -> list[list[str]]:
    """argv of every executed segment with its leading assignments kept (``GH_REPO=x gh ...``).

    Same traversal as ``_executed_segments``; the queue check needs the assignments that
    ``_argv_skip_env`` drops, because ``GH_REPO`` names the repository the CLI acts on.
    """
    found: list[list[str]] = []
    for segment in split_segments(strip_heredoc_bodies(command)):
        words = segment_words(segment)
        found.append(words)
        if depth < 3:
            for sub in [*wrapper_subcommands(segment), *_shell_bundled_c_operands(words)]:
                found.extend(_raw_executed_segments(sub, depth + 1))
    return found


_SHELLS = frozenset({"sh", "bash", "dash", "zsh", "ksh"})
_BUNDLED_C = re.compile(r"^-[a-zA-Z]*c[a-zA-Z]*$")


def _shell_bundled_c_operands(words: list[str]) -> list[str]:
    """The command string of a shell run with ``-c`` bundled into other flags (``bash -lc``).

    ``wrapper_subcommands`` descends only an exact ``-c``; the shell reads ``-lc '...'`` the same.
    The exact ``-c`` is left to it, so nothing is read twice.
    """
    bare = [_bare_word(word) for word in words]
    found: list[str] = []
    for index, word in enumerate(bare[:-1]):
        if word == "-c" or not _BUNDLED_C.match(word):
            continue
        if any(Path(head.strip("'\"")).name in _SHELLS for head in bare[:index]):
            found.append(words[index + 1].strip("'\""))
    return found


def _gh_repo_assignment(word: str) -> str | None:
    name, eq, value = word.partition("=")
    return value.strip("'\"") if eq and name == "GH_REPO" else None


def _bare_word(word: str) -> str:
    """*word* without the shell grouping glued to it.

    ``(``, ``{``, ``$(`` and backticks before; ``)``, ``}``, backticks and ``;`` after:
    ``(GH_REPO=x`` -> ``GH_REPO=x``, ``x=$(gh`` -> ``gh``.
    """
    word = word.rstrip(")};`")
    for opener in ("$(", "`"):
        if opener in word:
            word = word.rsplit(opener, 1)[1]
    return word.lstrip("({")


def _cli_merge_invocation(words: list[str]) -> tuple[list[str], str] | None:
    """(the CLI merge argv from ``gh``, repo from GH_REPO or a gh global flag) when *words* runs it.

    Fail closed on the class, not on a list of launchers (MQ-c audit rounds 1-2): any word of
    the segment whose basename is ``gh`` and whose next words, after gh's global flags, are
    ``pr`` and the merge subcommand is a CLI merge, whatever precedes it (assignments, ``env``,
    ``sudo``, ``timeout -s KILL 30``, ``nice -n 5``, a path to the binary, a ``( ... )``
    subshell, a ``$( ... )`` substitution). The repository is the gh global ``-R``/``--repo``,
    else the last ``GH_REPO=`` assignment before the binary, else ''.
    """
    bare = [_bare_word(word) for word in words]
    for index, word in enumerate(bare):
        if Path(word.strip("'\"")).name != "gh":
            continue
        repo = ""
        for before in bare[:index]:
            repo = _gh_repo_assignment(before) or repo
        rest = bare[index + 1 :]
        while rest and rest[0].startswith("-"):
            flag = rest[0]
            if flag in _GH_GLOBAL_REPO_FLAGS and len(rest) > 1:
                repo, rest = rest[1].strip("'\""), rest[2:]
                continue
            if flag.startswith("--repo="):
                repo = flag.split("=", 1)[1].strip("'\"")
            rest = rest[1:]
        argv = ["gh", *rest]
        if _argv_is_cli_merge(argv):
            return argv, repo
    return None


def _enqueue_route_reason(
    tool_name: str, tool_input: dict[str, Any], event: dict[str, Any] | None
) -> str | None:
    """Why the command enqueues into a merge queue outside ``stack_safe_merge.py`` (MQ-c).

    ``ops/config/merge-queue.json`` is the only queue source; the gate reads no GitHub state.
    A raw REST auto-merge PUT and the CLI merge enqueue when their (repo, base) is listed: the
    repository comes from the command or the workspace origin, the base from the offline probe,
    and an unknown base counts every listed base of that repository. A GraphQL
    ``enqueuePullRequest`` names neither, so it enqueues when a probed (repo, base) is listed,
    or, with no probe, whenever any queue is listed. The file is read only for these routes:
    unreadable or malformed, the merge is denied; a merge whose repository cannot be resolved
    is denied only when the list is non-empty. Anything not listed keeps today's decision.
    """
    if tool_name not in SHELL_TOOL_NAMES:
        return None
    command = str(tool_input.get("command") or tool_input.get("cmd") or "")
    queues: frozenset[tuple[str, str]] | None = None
    exported_repo = ""  # `export GH_REPO=o/r` earlier in the same command
    if _inline_program_writes(command, _INLINE_AUTO_MERGE):
        # CIR-L11 F1: the raw auto-merge PUT inside an inline interpreter program.
        try:
            queues = load_merge_queues()
        except QueueConfigError as exc:
            return QUEUE_FILE_DENY_REASON.format(file=merge_queue_file(), detail=exc)
        for match in _INLINE_AUTO_MERGE.finditer(command):
            repo = "" if "{" in match.group(0) else f"{match.group(1)}/{match.group(2)}"
            repo = repo or _origin_repo(event)
            if queues and (not repo or _listed(queues, repo, match.group(3))):
                return ENQUEUE_ROUTE_DENY_REASON.format(
                    route="REST auto-merge (PUT ccr/auto_merge) in an inline program"
                )
    for raw in _raw_executed_segments(command):
        words = _argv_skip_env(raw)
        if words[:1] == ["export"]:
            for word in words[1:]:
                exported_repo = _gh_repo_assignment(word) or exported_repo
            continue
        graphql = _segment_enqueues_over_graphql(words)
        cli = None if graphql else _cli_merge_invocation(raw)
        if graphql:
            route, repo, pr = "GraphQL enqueuePullRequest", "", ""
        elif _segment_puts_auto_merge(words):
            route = "REST auto-merge (PUT ccr/auto_merge)"
            repo, pr = _auto_merge_put_target(words)
        elif cli is not None:
            route = "the CLI merge on a merge-queue base"
            rest, env_repo = cli
            # gh's precedence: --repo/-R after the subcommand, then the global flag or
            # GH_REPO, then an exported GH_REPO, then the workspace origin.
            repo = _cli_merge_repo(rest) or env_repo or exported_repo
            pr = _cli_merge_pr(rest)
        else:
            continue
        if queues is None:
            try:
                queues = load_merge_queues()
            except QueueConfigError as exc:
                return QUEUE_FILE_DENY_REASON.format(file=merge_queue_file(), detail=exc)
        if not queues:
            continue
        if graphql:
            probed = _probe_targets()
            if probed is None or probed & queues:
                return ENQUEUE_ROUTE_DENY_REASON.format(route=route)
            continue
        repo = repo or _origin_repo(event)
        if not repo:
            return QUEUE_REPO_DENY_REASON.format(file=merge_queue_file())
        if _listed(queues, repo, pr):
            return ENQUEUE_ROUTE_DENY_REASON.format(route=route)
    return None


# --- Owner-authorized paths of Quantum-L9/.github, direct transports (CANONICAL_LAW §6.2.26) ---
#
# ``stack_safe_merge.py --queue`` judges its own enqueue. The CLI merge, the raw auto-merge PUT,
# GraphQL ``enqueuePullRequest`` and merge-async are refused above whatever they touch. What is
# left can merge around that check while the switch is off: the REST merge endpoint (gh api,
# curl, an inline program), the GraphQL merge and auto-merge mutations, and an MCP merge tool.

#: The REST merge route in one argv word, whatever spells its repository and number.
_MERGE_ROUTE = re.compile(
    r"(?:^|/)repos/(?P<repo>[^\s?#]+?)/pulls/(?P<pr>[^/\s?#]+)/merge/?(?:[?#]|$)", re.I
)
#: The same route inside an inline interpreter program.
_INLINE_MERGE_ROUTE = re.compile(
    r"\brepos/(?P<repo>[^\s'\"?#]+?)/pulls/(?P<pr>[^/\s'\"?#]+)/merge(?![\w-])", re.I
)
#: A word that makes gh api or curl send PUT (``PUT``, ``--method=PUT``, ``-XPUT``, ``-sXPUT``),
#: an upload flag (curl sends it as PUT), or a method only the shell knows.
_PUT_WORD = re.compile(
    r"^(?:PUT|--(?:method|request)=['\"]?(?:PUT|\$.*)|-[a-z]*X=?['\"]?(?:PUT|\$.*)"
    r"|(?-i:-T.*)|--upload-file.*)['\"]?$",
    re.I,
)
_GRAPHQL_MERGE = re.compile(r"\b(?:mergePullRequest|enablePullRequestAutoMerge)\b", re.I)
_PR_NODE_ID = re.compile(r"\bPR_[A-Za-z0-9_-]+")
#: Under the 15 s the settings template gives this hook (launcher and interpreter included).
_PROTECTED_PATH_SECONDS = 10.0
_NAMES_DOTGITHUB = re.compile(r"(?<![\w.-])quantum-l9/\.github(?![\w-])", re.I)


def _mentions_dotgithub(text: str, event: dict[str, Any] | None) -> bool:
    """The text names Quantum-L9/.github, or the command runs in a checkout of it."""
    return bool(_NAMES_DOTGITHUB.search(text)) or dotgithub_protected_paths.applies(
        _origin_repo(event)
    )


def _route_repo(spelled: str, context: str, text: str, event: dict[str, Any] | None) -> str:
    """The repository a merge route names; '' when it cannot be told and nothing says .github.

    ``context`` is ``GH_REPO``, which fills gh's ``{owner}``/``{repo}`` before the origin does.
    A name only the shell or the program knows reads as .github when the command mentions it.
    """
    name = urllib.parse.unquote(spelled.strip("'\""))
    if "{owner}" in name or "{repo}" in name:
        owner, _, repo = (context or _origin_repo(event)).partition("/")
        if owner and repo:
            name = name.replace("{owner}", owner).replace("{repo}", repo)
    if _QUEUE_REPO.match(name):
        return name
    return dotgithub_protected_paths.REPOSITORY if _mentions_dotgithub(text, event) else ""


def _graphql_merge_targets(text: str) -> list[tuple[str, str]]:
    """(repo, pr) of every pull request node id beside a GraphQL merge mutation in ``text``.

    A node id names no repository, so GitHub is asked. When it cannot answer, the mutation
    could not have run either, and the target counts as an unnamed .github pull request.
    """
    query = (
        "query=query($id:ID!){node(id:$id){... on PullRequest{number repository{nameWithOwner}}}}"
    )
    targets: list[tuple[str, str]] = []
    for node in sorted(set(_PR_NODE_ID.findall(text))):
        try:
            found = _gh_json(["api", "graphql", "-f", query, "-f", f"id={node}"])["data"]["node"]
            targets.append((str(found["repository"]["nameWithOwner"]), str(found["number"])))
        except (RuntimeError, KeyError, TypeError):
            targets.append((dotgithub_protected_paths.REPOSITORY, ""))
    return targets


def _direct_merge_targets(
    tool_name: str, tool_input: dict[str, Any], event: dict[str, Any] | None
) -> list[tuple[str, str]]:
    """(repo, pr) of every merge the call makes over a transport no other rule refuses.

    A number the text does not spell out is '' (unknown). A route or a node id assembled
    entirely at run time is beyond a static reader, as it is for ``_inline_program_writes``.
    """
    if _is_merge_tool(tool_name) or _is_auto_merge_tool(tool_name):
        repo, pr = _target_from_input(tool_name, tool_input)
        text = " ".join(str(value) for value in tool_input.values())
        if "/" not in repo and _NAMES_DOTGITHUB.search(text):
            repo = dotgithub_protected_paths.REPOSITORY
        return [(repo, pr)]
    if tool_name not in SHELL_TOOL_NAMES:
        return []
    command = str(tool_input.get("command") or tool_input.get("cmd") or "")
    targets: list[tuple[str, str]] = []
    exported = ""
    for raw in _raw_executed_segments(command):
        words = _argv_skip_env(raw)
        assigned = [value for word in raw if (value := _gh_repo_assignment(_bare_word(word)))]
        if words[:1] == ["export"]:
            exported = assigned[-1] if assigned else exported
            continue
        payload = _graphql_payload(words)
        if payload is not None and _GRAPHQL_MERGE.search(payload[0]):
            found = _graphql_merge_targets(payload[0])
            if not found and _mentions_dotgithub(command, event):
                found = [(dotgithub_protected_paths.REPOSITORY, "")]
            targets.extend(found)
            continue
        bare = [_bare_word(word).strip("'\"") for word in raw]
        by_name = _rest_method(words).startswith("$")
        if not by_name and not any(_PUT_WORD.match(word) for word in bare):
            continue
        for word in raw:
            # Not _bare_word: a trailing ``}`` may close ``${N}`` inside the route itself.
            match = _MERGE_ROUTE.search(word.strip("'\")`;"))
            if match:
                context = assigned[-1] if assigned else exported
                repo = _route_repo(match["repo"], context, command, event)
                targets.append((repo, match["pr"] if match["pr"].isdigit() else ""))
    if _inline_program_writes(command, _INLINE_MERGE_ROUTE):
        for match in _INLINE_MERGE_ROUTE.finditer(command):
            repo = _route_repo(match["repo"], "", command, event)
            targets.append((repo, match["pr"] if match["pr"].isdigit() else ""))
    if _INLINE_INTERPRETER.search(command) and _GRAPHQL_MERGE.search(command):
        targets.extend(_graphql_merge_targets(command))
    return targets


def _protected_path_reason(
    tool_name: str, tool_input: dict[str, Any], event: dict[str, Any] | None
) -> str | None:
    """Deny a direct merge of a Quantum-L9/.github pull request that touches an
    owner-authorized path without the operator's recorded instruction, in every mode of the
    merge-authority switch.

    The host stops a hook that outlives its timeout, and the call may then go through, so a
    verdict that GitHub is too slow to give is a denial.
    """
    verdict: list[str | None] = []
    failure: list[Exception] = []

    def judge() -> None:
        try:
            for repo, pr in dict.fromkeys(_direct_merge_targets(tool_name, tool_input, event)):
                refused = dotgithub_protected_paths.refusal(
                    repo, pr, store=_instruction_file_path()
                )
                if refused is not None:
                    verdict.append(f"MERGE_PENDING: {refused['code']}: {refused['reason']}")
                    return
            verdict.append(None)
        except Exception as exc:  # noqa: BLE001 - raised again below, in the hook's own thread
            failure.append(exc)

    worker = threading.Thread(target=judge, daemon=True)
    worker.start()
    worker.join(_PROTECTED_PATH_SECONDS)
    if failure:
        raise failure[0]
    if verdict:
        return verdict[0]
    return (
        f"MERGE_PENDING: {dotgithub_protected_paths.CODE}: GitHub did not answer within "
        f"{_PROTECTED_PATH_SECONDS:g}s whether this merge touches an owner-authorized path of "
        f"{dotgithub_protected_paths.REPOSITORY} (CANONICAL_LAW §6.2.26); try again"
    )


# --- Lane G-FF (#1505): a push is forced when it is not a fast-forward ---------------
#
# `_never_waive_command` (#1560) decides from a push's own flags (--force, -f,
# --force-with-lease, +refspec). This layer adds what flags cannot show: a push whose
# remote ref is not an ancestor of its source commit, decided by git alone (ls-remote,
# fetch, `merge-base --is-ancestor`), never by the branch name or the command's prose.
# Undeterminable ancestry, a deletion, a glob refspec and every-ref pushes are forced.

#: `git push` options that take the next word as their value (when not `--opt=value`).
_FF_PUSH_VALUED = frozenset({"-o", "--push-option", "--repo", "--receive-pack", "--exec"})
#: `git push` options that name every ref of a kind; their ancestry is not decided here.
_FF_PUSH_ALL_REFS = frozenset({"--all", "--branches", "--tags", "--mirror", "--prune", "--stdin"})
#: Git subcommands that update remote refs, and the programs that run them directly
#: (`"$(git --exec-path)/git-push"`, `/usr/lib/git-core/git-send-pack`).
_FF_PUSH_SUBCOMMANDS = frozenset({"push", "send-pack"})
_FF_PUSH_PROGRAMS = frozenset({"git-push", "git-send-pack"})
#: How deep an alias may expand into another alias before the expansion is undeterminable.
_FF_ALIAS_DEPTH = 5
_FF_GIT_TIMEOUT_SECONDS = 20
_FF_PUSH_WORDS = re.compile(r"\bgit\b.*\bpush\b")


def _ff_git(cwd: Path, *args: str) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            timeout=_FF_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return proc.returncode, proc.stdout.strip()


def _ff_full_dst(cwd: Path, src: str, dst: str) -> str | None:
    """The remote ref a refspec updates, qualified as git qualifies it."""
    if dst.startswith("refs/"):
        return dst
    if dst == "HEAD":
        code, branch = _ff_git(cwd, "symbolic-ref", "--quiet", "HEAD")
        return branch if code == 0 and branch else None
    code, full = _ff_git(cwd, "rev-parse", "--symbolic-full-name", src)
    if code == 0 and full.startswith("refs/tags/"):
        return f"refs/tags/{dst}"
    return f"refs/heads/{dst}"


def _ff_default_target(cwd: Path, remote: str | None) -> tuple[str, str] | None:
    """(remote, remote ref) a refspec-less `git push` updates, from git's push config."""
    code, branch = _ff_git(cwd, "symbolic-ref", "--quiet", "HEAD")
    if code != 0 or not branch:
        return None
    code, line = _ff_git(
        cwd, "for-each-ref", "--format=%(push:remotename) %(push:remoteref)", branch
    )
    parts = line.split()
    if code != 0 or len(parts) != 2:
        return None
    if remote is not None and parts[0] != remote:
        return None
    return parts[0], parts[1]


def _ff_ancestry_detail(cwd: Path | None, remote: str, src: str, dst_ref: str) -> str | None:
    """None when updating ``dst_ref`` on ``remote`` to ``src`` is a fast-forward.

    The remote ref is read (`ls-remote`), fetched, and must be an ancestor of the
    source commit (`merge-base --is-ancestor`). Anything undecidable is forced. A ref
    the remote does not have is created, not overwritten; the first-publication gate
    still governs that push.
    """
    if cwd is None:
        return f"cannot tell which repository pushes {dst_ref} (directory unknown)"
    code, src_sha = _ff_git(cwd, "rev-parse", "--verify", "--quiet", f"{src}^{{commit}}")
    if code != 0 or not src_sha:
        return f"source {src!r} does not resolve to a commit"
    code, listing = _ff_git(cwd, "ls-remote", remote, dst_ref)
    if code != 0:
        return f"cannot read {dst_ref} on {remote!r}"
    remote_sha = ""
    for line in listing.splitlines():
        sha, _, ref = line.partition("\t")
        if ref == dst_ref:
            remote_sha = sha
    if not remote_sha:
        return None
    code, _ = _ff_git(
        cwd, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", remote, dst_ref
    )
    if code != 0:
        return f"cannot fetch {dst_ref} from {remote!r}"
    code, _ = _ff_git(cwd, "merge-base", "--is-ancestor", remote_sha, src_sha)
    if code == 0:
        return None
    if code == 1:
        return f"{remote!r} {dst_ref} at {remote_sha[:12]} is not an ancestor of {src}"
    return f"cannot decide whether {dst_ref} on {remote!r} is an ancestor of {src}"


def _ff_push_detail(args: list[str], cwd: Path | None) -> str | None:
    """Why a push without a forcing flag still rewrites or removes a remote ref, or None."""
    positional: list[str] = []
    index = 0
    while index < len(args):
        word = args[index]
        index += 1
        if word == "--":
            positional.extend(args[index:])
            break
        if word.startswith("--"):
            name, has_value, value = word.partition("=")
            if name == "--delete":
                return "--delete removes a remote ref"
            if name in _FF_PUSH_ALL_REFS:
                return f"{name} updates refs whose ancestry is not checked here"
            if name in _FF_PUSH_VALUED and not has_value and index < len(args):
                if name == "--repo":
                    positional.insert(0, args[index])
                index += 1
            elif name == "--repo" and has_value:
                positional.insert(0, value)
            continue
        if word.startswith("-") and len(word) > 1:
            if "d" in word[1:]:
                return "-d removes a remote ref"
            if word.endswith("o") and index < len(args):
                index += 1
            continue
        positional.append(word)
    remote = positional[0] if positional else None
    refspecs = positional[1:]
    if not refspecs:
        target = _ff_default_target(cwd, remote) if cwd is not None else None
        if target is None:
            return "cannot tell which ref a refspec-less push updates"
        return _ff_ancestry_detail(cwd, target[0], "HEAD", target[1])
    for refspec in refspecs:
        src, _, dst = refspec.lstrip("+").partition(":")
        if not src:
            return f"refspec {refspec} deletes a remote ref"
        if "*" in refspec:
            return f"refspec {refspec} names refs whose ancestry is not checked here"
        dst_ref = _ff_full_dst(cwd, src, dst or src) if cwd is not None else None
        if dst_ref is None or remote is None:
            return f"cannot tell which remote ref {refspec} updates"
        detail = _ff_ancestry_detail(cwd, remote, src, dst_ref)
        if detail:
            return detail
    return None


def _ff_dash_c(words: list[str], cwd: Path) -> Path:
    """The directory a `git` argv runs in after its own `-C` options."""
    index = 1
    here = cwd
    while index < len(words) and words[index].startswith("-"):
        if words[index] == "-C" and index + 1 < len(words):
            here = here / words[index + 1]
        index += 2 if words[index] in _GIT_GLOBAL_VALUED else 1
    return here


def _ff_git_globals(words: list[str]) -> tuple[int, list[str]]:
    """(index of the subcommand, the global options before it minus `-C`) for a git argv."""
    index = 1
    kept: list[str] = []
    while index < len(words) and words[index].startswith("-"):
        word = words[index]
        takes_value = word in _GIT_GLOBAL_VALUED and index + 1 < len(words)
        if word != "-C":
            kept.extend(words[index : index + (2 if takes_value else 1)])
        index += 2 if takes_value else 1
    return index, kept


def _ff_alias(
    cwd: Path | None, name: str, globals_: list[str], env: dict[str, str]
) -> tuple[str | None, str | None]:
    """(alias expansion or None, why it is undeterminable or None) for `git <name>`.

    Read from git's own config as this command would see it: the repository's config,
    the command's `-c` / `--config-env` options and its GIT_* environment assignments.
    """
    if cwd is None:
        return None, f"cannot read alias {name!r} (directory unknown)"
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), *globals_, "config", "--get", f"alias.{name}"],
            capture_output=True,
            text=True,
            timeout=_FF_GIT_TIMEOUT_SECONDS,
            check=False,
            env={**os.environ, **env},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, f"cannot read alias {name!r}"
    if proc.returncode == 1:
        return None, None
    if proc.returncode != 0:
        return None, f"cannot read alias {name!r}"
    return proc.stdout.strip(), None


def _ff_push_invocation(
    words: list[str], cwd: Path | None, depth: int = 0
) -> tuple[list[str] | None, str | None]:
    """(push arguments or None, why undeterminable or None) for one executed argv.

    A push is `git push`, `git send-pack`, the `git-push` / `git-send-pack` program run
    directly, or a git alias that expands to one of those. A shell alias (`!…`) is a
    command line of its own and is classified as one. Undeterminable expansion is forced.
    """
    if depth > _FF_ALIAS_DEPTH:
        return None, "an alias expands deeper than can be followed"
    start = 0
    env: dict[str, str] = {}
    while start < len(words) and ENV_ASSIGN_RE.match(words[start]):
        key, _, value = words[start].partition("=")
        if key.startswith("GIT_"):
            env[key] = value
        start += 1
    words = words[start:]
    if not words:
        return None, None
    program = Path(words[0]).name
    if program in _FF_PUSH_PROGRAMS:
        return words[1:], None
    if program != "git":
        return None, None
    index, globals_ = _ff_git_globals(words)
    if index >= len(words):
        return None, None
    sub, rest = words[index], words[index + 1 :]
    if sub in _FF_PUSH_SUBCOMMANDS:
        return rest, None
    if sub in _git_builtin_names():
        return None, None
    expansion, why = _ff_alias(cwd, sub, globals_, env)
    if why:
        return None, why
    if expansion is None:
        return None, None
    if expansion.startswith("!"):
        line = " ".join([expansion[1:], *(shlex.quote(word) for word in rest)])
        detail = _push_ancestry_detail(line, cwd, _depth=depth + 1)
        if detail is None and _forces_push(line):
            detail = "a shell alias that force-pushes"
        return None, detail
    try:
        expanded = shlex.split(expansion)
    except ValueError:
        return None, f"cannot read alias {sub!r}"
    return _ff_push_invocation(["git", *globals_, *expanded, *rest], cwd, depth + 1)


#: A word that is one parameter expansion: `$v`, `${v}`, `${a[@]}`, `${a[*]}`.
_FF_EXPANSION = re.compile(r"^\$(?:\{([A-Za-z_]\w*)(\[[@*]\])?\}|([A-Za-z_]\w*))$")
#: A statement that assigns an array literal: `a=(git push origin)`.
_FF_ARRAY_ASSIGN = re.compile(r"^\s*([A-Za-z_]\w*)=\((.*)\)\s*$", re.S)


#: Words that force a push wherever they appear after the command word (CTO decision).
_FF_FORCING_WORDS = frozenset({"--force", "-f", "--force-with-lease", "--mirror", "--delete", "-d"})
_FF_SHORT_CLUSTER_WITH_F = re.compile(r"^-[A-Za-z]*f[A-Za-z]*$")
#: Shells that read a command line from standard input when given no script or `-c`.
_FF_STDIN_SHELLS = frozenset({"sh", "bash", "dash", "zsh"})


def _ff_forcing_word(word: str) -> bool:
    return (
        word in _FF_FORCING_WORDS
        or word.startswith("--force-with-lease=")
        or (word.startswith("+") and len(word) > 1)
        or bool(_FF_SHORT_CLUSTER_WITH_F.match(word))
    )


def _ff_unreadable(word: str) -> bool:
    """A word whose value the line does not show: any expansion or substitution."""
    return "$" in word or "`" in word


def _ff_stdin_shell(words: list[str]) -> bool:
    """True when ``words`` run a shell that reads its commands from standard input."""
    if not words or Path(words[0]).name not in _FF_STDIN_SHELLS:
        return False
    for word in words[1:]:
        if word.startswith("<"):
            continue
        if word.startswith("-"):
            if "c" in word.lstrip("-") and not word.startswith("--"):
                return False
            if word == "-s":
                return True
            continue
        return False
    return True


def _ff_piped_text(words: list[str]) -> str | None:
    """The literal text an `echo` / `printf` writes, or None for any other producer."""
    if not words:
        return None
    name, args = Path(words[0]).name, words[1:]
    if name == "echo":
        while args and args[0] in ("-n", "-e", "-E", "-ne", "-en"):
            args = args[1:]
        return " ".join(args)
    if name == "printf" and args:
        if "%" in args[0]:
            return "\n".join(args[1:])
        return args[0].replace("\\n", "\n")
    return None


def _ff_shell_code_detail(text: str, cwd: Path | None, depth: int) -> str | None:
    """Classify ``text`` handed to a shell as the command line it is."""
    detail = _push_ancestry_detail(text, cwd, _depth=depth + 1)
    if detail is None and _forces_push(text):
        detail = "shell code handed to a shell force-pushes"
    return detail


#: A `for NAME in …` header's variable name.
_FF_LOOP_NAME = re.compile(r"^[A-Za-z_]\w*$")
#: Characters that make a `for` list word something the shell expands (a parameter, a
#: substitution, a glob, a brace list, a tilde) instead of the literal the line shows.
_FF_LOOP_DYNAMIC = frozenset("$`*?[{~")
#: Most combinations of loop values one command is classified under; past it the loop
#: variables are left unread, which is the ruling the command had before loops were read.
_FF_LOOP_BINDINGS = 64


def _ff_record_loop(words: list[str], loops: dict[str, list[list[str]]]) -> None:
    """Record the literal values a `for NAME in w1 w2 …` header gives ``NAME``.

    Every word of the list must be a literal the line shows; one expansion, substitution
    or glob among them, an empty list, or a header with no `in` (the positional
    parameters) leaves ``NAME`` unknown. Each value is kept as the words an unquoted
    `$NAME` splits into, like a literal assignment.
    """
    if len(words) < 2 or words[0] != "for" or not _FF_LOOP_NAME.match(words[1]):
        return
    name, items = words[1], words[3:]
    if words[2:3] != ["in"] or not items or any(_FF_LOOP_DYNAMIC & set(item) for item in items):
        loops.pop(name, None)
        return
    loops[name] = [item.split() for item in items]


#: Builtins that assign a name they are given as a word (`read g`, `unset g`, `printf -v g`).
_FF_ASSIGNING_BUILTINS = (
    "read|readarray|mapfile|getopts|unset|declare|typeset|local|export|readonly|printf|let"
)


def _ff_loop_reassigned(name: str, command: str) -> bool:
    """Whether ``command`` assigns ``name`` anywhere other than its `for` header.

    A loop body such as `do g=$(echo git); $g push …` (F-2219-3) is one segment that starts
    with `do`, so _ff_record_assignments never sees its assignment. Any such assignment, in
    any position (`do NAME=…`, `then NAME=…`, a newline-led body line, `NAME+=…`, an
    indexed `NAME[i]=…`, `${NAME:=…}`, or a builtin such as `read NAME`), leaves the loop
    variable unread instead of the stale literal. A false match only leaves it unread too,
    which is the ruling the command had before loops were read.

    Constructs the gate does not model rebind a loop variable unseen too (F-2219-6): a
    second `for NAME` header or any `select NAME` header (a nested loop's header sits in a
    segment that starts with `do`), a sourced file (`source f`, `. f`), `eval` (whose
    quoted text can assign `NAME`), and a shell function (whose body runs at the call).
    Any of them leaves the loop variable unread (fail closed).
    """
    word = re.escape(name)
    patterns = (
        rf"(?<![\w$./-]){word}(?:\[[^\]]*\])?\+?=",
        rf"\$\{{{word}:?=",
        rf"\b(?:{_FF_ASSIGNING_BUILTINS})\b[^;&|\n]*?(?<![\w$./-]){word}(?!\w)",
        rf"(?<![\w$./-])select\s+{word}(?!\w)",
        r"(?<![\w$./-])(?:source|eval)(?![\w.-])",
        r"(?:^|[\s;&|(`])\.\s",
        r"(?<![\w$./-])function\s+[\w.:-]+",
        r"(?<![\w$./-])[A-Za-z_][\w.:-]*\s*\(\s*\)",
    )
    headers = re.findall(rf"(?<![\w$./-])for\s+{word}(?!\w)", command)
    return len(headers) > 1 or any(re.search(pattern, command) for pattern in patterns)


def _ff_record_assignments(
    segment: str,
    variables: dict[str, list[str]],
    loops: dict[str, list[list[str]]] | None = None,
) -> bool:
    """Record what an assignment-only statement sets; True when ``segment`` is one.

    Only literal values are recorded. A value that holds an expansion or a substitution
    is unknown here, so the variable is dropped and later reads of it stay unresolved.

    A `for NAME in <all literal words>` header is recorded too, in ``loops``: ``NAME``
    holds each listed literal in turn, so a later `--pr $NAME` reads as those literals.
    The header is not an assignment-only statement (False): it is still classified as
    the command line it is. A name is in ``variables`` or in ``loops``, never both.
    """
    loops = {} if loops is None else loops
    array = _FF_ARRAY_ASSIGN.match(segment)
    if array:
        try:
            items = shlex.split(array.group(2))
        except ValueError:
            items = None
        loops.pop(array.group(1), None)
        if items is None or any("$" in item or "`" in item for item in items):
            variables.pop(array.group(1), None)
        else:
            variables[array.group(1)] = items
        return True
    words = segment_words(segment)
    if words[:1] == ["for"]:
        if len(words) > 1:
            variables.pop(words[1], None)
        _ff_record_loop(words, loops)
        return False
    if words[:1] == ["export"]:
        words = words[1:]
    if not words or not all(ENV_ASSIGN_RE.match(word) for word in words):
        # `g=$(echo git push)` splits into words that are not all assignments, yet it
        # still sets `g` to a value the line does not show: an earlier literal is stale.
        if words and ENV_ASSIGN_RE.match(words[0]):
            name, _, value = words[0].partition("=")
            if "$" in value or "`" in value:
                variables.pop(name, None)
                loops.pop(name, None)
        return False
    for word in words:
        name, _, value = word.partition("=")
        loops.pop(name, None)
        if "$" in value or "`" in value:
            variables.pop(name, None)
        else:
            # An unquoted expansion splits on whitespace and does not re-read quotes.
            variables[name] = value.split()
    return True


def _ff_loop_bindings(
    text: str, variables: dict[str, list[str]], loops: dict[str, list[list[str]]]
) -> list[dict[str, list[str]]]:
    """Every set of variable values ``text`` can run under, one per combination of the
    values of the loop variables it reads.

    A command that reads a loop variable is classified once per value, so a value that
    is a push is judged as that push and no value hides behind another. A command that
    reads none gets ``variables`` unchanged. Past _FF_LOOP_BINDINGS combinations the loop
    variables are left out, so the command is judged as if they could not be read.
    """
    names = [name for name in loops if re.search(r"\$\{?" + re.escape(name) + r"(?!\w)", text)]
    if not names:
        return [variables]
    total = 1
    for name in names:
        total *= len(loops[name])
    if total > _FF_LOOP_BINDINGS:
        return [variables]
    bindings: list[dict[str, list[str]]] = [dict(variables)]
    for name in names:
        bindings = [{**bound, name: value} for bound in bindings for value in loops[name]]
    return bindings


def _ff_expand(words: list[str], variables: dict[str, list[str]]) -> tuple[list[str], str | None]:
    """(words with resolvable expansions in the command or git-subcommand position
    substituted, why a remaining one cannot be classified or None).

    An expansion the line itself assigned a literal is replaced by that literal and the
    result is classified like any command. One that cannot be read is undeterminable,
    and fails closed where it could carry a push: a bare expansion as the whole command,
    an array expansion, a command word followed by `push` / `send-pack`, or any git
    subcommand. An unrelated expansion with literal arguments (`$EDITOR notes.md`,
    `"$PYTHON" -m pytest`) is not a push and stays allowed.
    """
    start = 0
    while start < len(words) and ENV_ASSIGN_RE.match(words[start]):
        start += 1
    head = words[start:]
    if not head:
        return words, None
    match = _FF_EXPANSION.match(head[0])
    resolvable = match is not None and (match.group(1) or match.group(3)) in variables
    if (
        _ff_unreadable(head[0])
        and not resolvable
        and Path(head[0]).name not in _FF_PUSH_PROGRAMS
        and any(_ff_forcing_word(word) for word in head[1:])
    ):
        return words, f"command word {head[0]} cannot be read and carries a forcing flag"
    if match:
        name = match.group(1) or match.group(3)
        value = variables.get(name)
        if value is not None:
            head = [*value, *head[1:]]
        elif match.group(2):
            return words, f"command word {head[0]} is an array expansion that cannot be read"
        elif len(head) == 1:
            return words, f"command {head[0]} is an expansion that cannot be read"
        elif any(word in _FF_PUSH_SUBCOMMANDS for word in head[1:]):
            return words, f"command word {head[0]} before a push cannot be read"
        else:
            return words, None
    if head and Path(head[0]).name == "git":
        index, _ = _ff_git_globals(head)
        if index < len(head) and _ff_unreadable(head[index]):
            match = _FF_EXPANSION.match(head[index])
            if match is None:
                return words, f"git subcommand {head[index]} cannot be read"
            if match:
                value = variables.get(match.group(1) or match.group(3))
                if value is None:
                    return (
                        words,
                        f"git subcommand {head[index]} is an expansion that cannot be read",
                    )
                head = [*head[:index], *value, *head[index + 1 :]]
    return [*words[:start], *head], None


def _push_ancestry_detail(command: str, root: Path | None = None, *, _depth: int = 0) -> str | None:
    """Why an executed `git push` in ``command`` is not a fast-forward, or None.

    Only executed pushes count: a heredoc body or a quoted argument is data. Wrappers
    are peeled with ``unwrap_command``; a segment whose wrappers cannot be read and that
    names a push fails closed. A `cd` inside a wrapped string makes the directory
    unknown, which fails closed too.
    """
    from command_parse import (  # noqa: PLC0415 - G-FF layer
        heredoc_bodies,
        heredoc_delimiter_in,
        segments_with_directories,
    )

    if _depth > _FF_ALIAS_DEPTH:
        return "shell code nested deeper than can be followed"
    variables: dict[str, list[str]] = {}
    loops: dict[str, list[list[str]]] = {}
    aliases: dict[str, str] = {}
    bodies = heredoc_bodies(command)
    previous: str | None = None
    for segment, here in segments_with_directories(command, root, nested=False):
        prior, previous = previous, segment
        recorded = _ff_record_assignments(segment, variables, loops)
        for name in [name for name in loops if _ff_loop_reassigned(name, command)]:
            loops.pop(name)
        if recorded:
            continue
        seg_words = segment_words(segment)
        if seg_words[:1] == ["alias"]:
            for definition in seg_words[1:]:
                name, has_value, value = definition.partition("=")
                if has_value and name:
                    aliases[name] = value
            continue
        if seg_words and seg_words[0] in aliases:
            line = " ".join([aliases[seg_words[0]], *(shlex.quote(w) for w in seg_words[1:])])
            detail = _ff_shell_code_detail(line, here, _depth)
            if detail:
                return detail
            continue
        if _ff_stdin_shell(seg_words):
            delimiter = heredoc_delimiter_in(segment)
            if delimiter and delimiter in bodies:
                detail = _ff_shell_code_detail(bodies[delimiter], here, _depth)
                if detail:
                    return detail
            if prior is not None and re.search(
                re.escape(prior) + r"\s*\|(?!\|)\s*" + re.escape(segment), command
            ):
                text = _ff_piped_text(segment_words(prior))
                if text is not None:
                    detail = _ff_shell_code_detail(text, here, _depth)
                    if detail:
                        return detail
        unwrapped = unwrap_command(segment)
        if unwrapped.unparseable and _FF_PUSH_WORDS.search(segment):
            return "a push inside a wrapper that cannot be read"
        commands = list(unwrapped.commands)
        moved = any(
            _git_subcommand(segment_words(inner))[0] is None and segment_words(inner)[:1] == ["cd"]
            for inner in commands
        )
        for inner in commands:
            # A command inside a `for NAME in <literals>` loop is classified once per value
            # of each loop variable it reads.
            for bound in _ff_loop_bindings(inner, variables, loops):
                # A redirection is not a push argument: `git push o HEAD:x 2>&1` read `2>&1`
                # as a refspec source and refused it as a force-push (#1688, #1769, #1777,
                # #1784, #1820).
                words, why = _ff_expand(argv_words(inner), bound)
                if why:
                    return why
                cwd = None if moved else here
                if cwd is not None and inner != segment:
                    start = 0
                    while start < len(words) and ENV_ASSIGN_RE.match(words[start]):
                        start += 1
                    cwd = _ff_dash_c(words[start:], cwd)
                args, why = _ff_push_invocation(words, cwd, _depth)
                if why:
                    return why
                if args is None:
                    continue
                if _push_args_force(args):
                    return "a forcing flag or +refspec"
                detail = _ff_push_detail(args, cwd)
                if detail:
                    return detail
    return None


def evaluate(
    tool_name: str,
    tool_input: dict[str, Any],
    *,
    root: Path | None = None,
    event: dict[str, Any] | None = None,
) -> str | None:
    """Return deny reason or None if allowed to proceed (no decision).

    Order, in both switch modes: a registered swarm child or auditor is denied; an enqueue
    route outside the merge tool is denied next (MQ-c), naming the sanctioned route, whatever
    the breakglass says; so is a direct merge of a Quantum-L9/.github pull request that touches an
    owner-authorized path without the operator's instruction (§6.2.26); merge authority
    (``_evaluate_authority``) then decides with its denials unchanged. A call merge
    authority leaves undecided is then checked by
    :func:`instruction_record_tripwire`, which no switch mode turns off.
    """
    session_id = str((event or {}).get("session_id") or "") or None
    role_reason = _role_merge_reason(tool_name, tool_input, session_id)
    if role_reason:
        return role_reason
    merge_async = _merge_async_reason(tool_name, tool_input)
    if merge_async:
        return merge_async
    enqueue = _enqueue_route_reason(tool_name, tool_input, event)
    if enqueue:
        return enqueue
    protected = _protected_path_reason(tool_name, tool_input, event)
    if protected:
        return protected
    authority = _evaluate_authority(tool_name, tool_input, root=root, event=event)
    if authority:
        return authority
    # After merge authority, so no merge verdict changes; before returning "no decision", so
    # the disabled switch's early return cannot skip it (ADR-0064, D-3).
    return instruction_record_tripwire(tool_name, tool_input, event)


def _evaluate_authority(
    tool_name: str,
    tool_input: dict[str, Any],
    *,
    root: Path | None = None,
    event: dict[str, Any] | None = None,
) -> str | None:
    """Return deny reason or None if allowed to proceed (no decision).

    Shell git/gh commands are exempt from the workflow plane, not from merge
    authority: a merge is an effect (§6.2.12). Every merge transport needs a
    human grant (or the human breakglass); stack safety runs after authority.
    ``event`` is the host's PreToolUse payload; its ``session_id`` and
    ``transcript_path`` bind an operator receipt to the live session.
    While the merge-authority switch is ``disabled`` (§6.2.16) only the
    never-waive set is denied.
    """

    # A registered swarm child or auditor never merges, whatever the switch says: the role
    # narrows authority (L9-MONOTONIC-001), so it applies before the disabled
    # short-circuit that otherwise allows every merge outside the never-waive set.
    session_id = str((event or {}).get("session_id") or "") or None
    role_reason = _role_merge_reason(tool_name, tool_input, session_id)
    if role_reason:
        return role_reason

    if merge_authority_switch.disabled():
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        if _never_waive_tool(tool_name, tool_input) or (
            tool_name in SHELL_TOOL_NAMES and _never_waive_command(command)
        ):
            return NEVER_WAIVE_REASON
        # D-02 F19: auto-merge merges at a future head nobody has seen, so it is gated in
        # every switch mode. The sanctioned queue route (stack_safe_merge.py --queue/--run,
        # CANONICAL_LAW §6.2.17) is a stack_safe_merge invocation, not an auto-merge
        # enablement, and stays allowed.
        if (
            _is_auto_merge_tool(tool_name)
            or (tool_name in SHELL_TOOL_NAMES and _command_enables_auto_merge(command))
        ) and not _human_breakglass():
            return AUTO_MERGE_DENY_REASON
        if tool_name in SHELL_TOOL_NAMES:
            detail = _push_ancestry_detail(command, root)
            if detail:
                return f"{NEVER_WAIVE_REASON} (force-push: {detail})"
        return None

    if tool_name in FILE_TOOL_NAMES:
        if _file_tool_writes_grant_file(tool_input):
            return SELF_ISSUE_REASON
        _, live = _session_binding(event)
        for key in ("file_path", "notebook_path", "path"):
            value = str(tool_input.get(key) or "")
            if live and value and Path(value).name == Path(live).name:
                return SELF_ISSUE_REASON
        return None

    if _mcp_posts_github_authorization(tool_name, tool_input):
        return SELF_ISSUE_REASON

    if tool_name in SHELL_TOOL_NAMES:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        for grant_argv in _script_argvs(command, "authorize_merge.py"):
            if not _operator_grant_run_allowed(grant_argv, event):
                return SELF_ISSUE_REASON
        if _agent_runs_recorder(command):
            return SELF_ISSUE_REASON
        if _shell_writes_grant_file(command) or _shell_writes_host_transcript(command, event):
            return SELF_ISSUE_REASON
        if _shell_posts_github_authorization(command):
            return SELF_ISSUE_REASON
        for run_argv in _script_argvs(command, "stack_safe_merge.py"):
            reason = _stack_safe_run_reason(run_argv)
            if reason:
                return reason
        if _command_enables_auto_merge(command) and not _human_breakglass():
            return AUTO_MERGE_DENY_REASON

    if event_is_git_or_gh(tool_name, tool_input):
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        if _command_is_pr_merge(command):
            return _shell_merge_reason(command, tool_name)
        return None

    if _never_waive_tool(tool_name, tool_input):
        return NEVER_WAIVE_REASON

    if tool_name in SHELL_TOOL_NAMES:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        if _never_waive_command(command):
            return NEVER_WAIVE_REASON
        detail = _push_ancestry_detail(command, root)
        if detail:
            return f"{NEVER_WAIVE_REASON} (force-push: {detail})"
        # _command_is_pr_merge covers the REST endpoint reached by curl, which
        # is not a git/gh event and so lands here.
        if MERGE_BASH.search(command) or _command_is_pr_merge(command):
            return _shell_merge_reason(command, tool_name)
        return None

    if _is_auto_merge_tool(tool_name):
        return None if _human_breakglass() else AUTO_MERGE_DENY_REASON

    if _is_merge_tool(tool_name):
        method = str(tool_input.get("merge_method") or tool_input.get("method") or "")
        pseudo = f"gh pr merge --{method.lower()}" if method else "gh pr merge"
        return _authorized_merge_reason(pseudo, tool_name, tool_input)
    return None


def malformed_event_detail(event: Any) -> str | None:
    """Why a hook event cannot be judged, or None when it can (D-02 F14).

    A JSON object with a non-empty string ``tool_name`` and an object (or absent)
    ``tool_input``. Anything else used to be allowed silently.
    """
    if not isinstance(event, dict):
        return f"the event is a {type(event).__name__}, not a JSON object"
    name = event.get("tool_name")
    if not isinstance(name, str) or not name.strip():
        return "the event names no tool (tool_name missing or empty)"
    tool_input = event.get("tool_input")
    if tool_input is not None and not isinstance(tool_input, dict):
        return f"tool_input is a {type(tool_input).__name__}, not an object"
    return None


def main() -> int:
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        return _deny(MALFORMED_EVENT_REASON.format(detail=f"not JSON: {exc}"))
    detail = malformed_event_detail(event)
    if detail:
        return _deny(MALFORMED_EVENT_REASON.format(detail=detail))
    tool_name = str(event["tool_name"])
    tool_input = event.get("tool_input") or {}
    root = workspace_from_event(event)
    reason = evaluate(tool_name, tool_input, root=root, event=event)
    if reason:
        return _deny(reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
