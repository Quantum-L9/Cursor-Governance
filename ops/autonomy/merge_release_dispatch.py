#!/usr/bin/env python3
"""Dispatch a release for a merged head that is an untagged version bump (MC-A544).

``stack_safe_merge.py --run`` calls :func:`after_merge` once it has read the
merge back from GitHub. This module then asks Core's release engine, at the
revision releases run at (``l9_release.released_pin``), to ``plan`` the merge
commit. It dispatches exactly that one repository, through the existing
``ops/scripts/l9_release.py`` ``dispatch(pin, slug)`` (the factory's release
schedule, the same path as ``l9 release DISPATCH=1``), only when:

* the repository is declared (``.l9/release.json``; ``configured`` is true),
* the merge commit's version is untagged (``create_tag`` is true: the version's
  exact tag does not exist yet), and
* that version could not be released from the default branch before this merge:
  the commit it was made on, its first parent, did not have it waiting. So the
  merge brought the version, or what the engine needs to release it (its dated
  changelog section, a valid ``.l9/release.json``).

Anything else is ``skipped`` with its reason: an undeclared repository, one that
releases only through its own merged receipt (``l9_release.RECEIPT_GATED``), a head
whose exact tag already exists (here or elsewhere), a version the engine refuses
(exit 1: not ahead of the latest release, without its dated changelog section, or
under an invalid declaration; the reason quotes the engine), a merge into another
branch, a pull request that was merged before this call, and a version that was
waiting before the merge. That last one is a release that is still running (the
engine tags only after its build), one that stopped, or one nobody asked for yet.
It may deploy to production, so an unrelated merge must not start it: ``l9 release
DISPATCH=1`` does, when no run for it is under way. A plan that fails starts
nothing and is ``failed``, and so is a merge that nobody can attribute to this call.

A release dispatch never fails or reverts the merge. Every outcome, including
an error in this module, is one ``RELEASE-DISPATCH`` line on stderr naming the
slug, the head and the run or the reason, and a record that the caller adds to
its MERGED receipt. No new credential is used (the dispatch is ``gh`` as the
caller already is), nothing is scheduled, and no other repository is touched.

Gaps, by design: a merge made outside ``stack_safe_merge.py --run`` (the GitHub
UI, the merge queue path ``--queue``, a binding-engine auto-merge) is not seen
here. Recovery is ``l9 release DISPATCH=1`` from a checkout of that repository.

Before the merge, ``--run`` asks the same question (:func:`merge_starts_release`), because
CANONICAL_LAW 6.2.25 item 9 lets such a merge happen only under the operator's instruction
for that release. The base's ``.l9/release.json`` and the changed files settle an ordinary
pull request. The engine runs only when the pull request changes a file the declaration
names, or the declaration. Where the merge would start a release, :func:`recorded_approval`
looks for the record the law asks for.

Offline (tests): with ``L9_STACK_PROBE_FILE`` set, the PR's probe entry supplies
``release_plan`` (the plan JSON; or ``{"exit": n}`` for a refused or failed
plan), ``release_plan_before`` (the same for the commit the merge was made on;
absent means nothing was waiting there), ``merged_before`` (true: merged before
this call) and ``release_dispatch`` (``{"run": url}`` or ``{"error": text}``); an
entry without ``release_plan`` is skipped. Nothing is fetched or dispatched.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

_HERE = Path(__file__).resolve().parent
_SCRIPTS = _HERE.parent / "scripts"
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import l9_release  # noqa: E402
import merge_authority_switch  # noqa: E402
from merge_gate import _gh_rest_json, _probe_file_entry  # noqa: E402

#: A repository's release declaration. It names the version file and the changelog.
DECLARATION = ".l9/release.json"

DISPATCHED = "dispatched"
SKIPPED = "skipped"
FAILED = "failed"

#: Core's ``plan`` exit codes (tools/l9_release/__main__.py): 1 refused by a
#: precondition (a version not ahead of the latest release is not a release),
#: 2 tool, transport or contract failure. Python also exits 1 when the engine
#: crashes; only this line on its output says that it refused.
_PLAN_REFUSED = 1
_REFUSAL = "l9-release: refused:"
_PLAN_FAILED = 2


def _line(record: dict[str, Any]) -> None:
    detail = (
        f"run={record['run']}"
        if record.get("run")
        else f"reason={' '.join(str(record.get('reason') or 'unknown').split())}"
    )
    print(
        f"RELEASE-DISPATCH slug={record['slug']} head={record['head']} "
        f"result={record['status']} {detail}",
        file=sys.stderr,
        flush=True,
    )


def _plan_json(stdout: str) -> dict[str, Any] | None:
    """The plan's JSON object: the last ``{...}`` block the engine printed."""
    start = stdout.rfind("\n{")
    text = stdout[start + 1 :] if start >= 0 else stdout
    if not text.lstrip().startswith("{"):
        return None
    try:
        document = json.loads(text)
    except ValueError:
        return None
    return document if isinstance(document, dict) else None


def _checkout(repo: str, sha: str, into: Path) -> None:
    """A one-commit checkout of ``repo`` at ``sha`` with ``origin`` set for the plan."""
    url = f"https://github.com/{repo}"
    steps = (
        ("init", "--quiet"),
        ("remote", "add", "origin", url),
        ("fetch", "--quiet", "--depth", "1", "origin", sha),
        ("checkout", "--quiet", "--detach", "FETCH_HEAD"),
    )
    for step in steps:
        proc = l9_release._git(into, *step)
        if proc.returncode != 0:
            raise RuntimeError(
                f"cannot check out {repo}@{sha[:12]}: {(proc.stderr or proc.stdout).strip()}"
            )


def _checkout_merge(url: str, head: str, base: str, into: Path) -> None:
    """A checkout of the merge of ``head`` into the branch ``base``, made here and now.

    No merge driver runs, as on GitHub. Nothing is pushed. Raises when the two conflict.
    """

    def git(*step: str) -> str:
        proc = l9_release._git(into, *step)
        if proc.returncode != 0:
            said = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"cannot merge {head[:12]} into {base} here: {said}")
        return proc.stdout.strip()

    git("init", "--quiet")
    git("remote", "add", "origin", url)
    git("fetch", "--quiet", "--filter=blob:none", "origin", f"refs/heads/{base}:refs/l9/base", head)
    merge = l9_release._git(
        into, "merge-tree", "--write-tree", "--name-only", "--no-messages", "refs/l9/base", head
    )
    tree, *paths = merge.stdout.split("\n\n")[0].split("\n")
    if merge.returncode == 1:
        raise RuntimeError(f"it conflicts with {base} in {', '.join(p for p in paths if p)}")
    if merge.returncode != 0:
        raise RuntimeError(f"cannot merge {head[:12]} into {base} here: {merge.stderr.strip()}")
    who = ("-c", "user.name=l9-release", "-c", "user.email=l9-release@localhost")
    commit = git(*who, "commit-tree", tree, "-p", "refs/l9/base", "-p", head, "-m", "merge")
    git("checkout", "--quiet", "--detach", commit)


def live_plan(repo: str, sha: str, pin: dict[str, str]) -> tuple[int, dict[str, Any] | None, str]:
    """Run the ``plan`` of ``pin``'s Core on ``repo`` at ``sha``: (exit code, plan JSON, output)."""
    return _plan(repo, pin, lambda workspace: _checkout(repo, sha, workspace))


def merged_plan(
    repo: str, head: str, base: str, pin: dict[str, str]
) -> tuple[int, dict[str, Any] | None, str]:
    """:func:`live_plan` on the tree that merging ``head`` into the branch ``base`` makes."""
    url = f"https://github.com/{repo}"
    return _plan(repo, pin, lambda workspace: _checkout_merge(url, head, base, workspace))


def _plan(
    repo: str, pin: dict[str, str], checkout: Callable[[Path], None]
) -> tuple[int, dict[str, Any] | None, str]:
    core = l9_release.materialize_core(pin)
    with tempfile.TemporaryDirectory(prefix="l9-merge-release-") as scratch:
        workspace = Path(scratch)
        checkout(workspace)
        argv = [
            sys.executable,
            "-m",
            pin["engine_module"],
            "--workspace",
            str(workspace),
            "--repository",
            repo,
            "plan",
        ]
        env = {k: v for k, v in l9_release.engine_env().items() if k != "GITHUB_OUTPUT"}
        proc = subprocess.run(  # noqa: S603 - argv only
            argv, cwd=core, env=env, text=True, capture_output=True, check=False
        )
    output = (proc.stdout or "") + (proc.stderr or "")
    if "no .l9/release.json" in output and proc.returncode == 0:
        return 0, {"configured": "false"}, output
    if proc.returncode == _PLAN_REFUSED and _REFUSAL not in output:
        return _PLAN_FAILED, None, output
    return proc.returncode, _plan_json(proc.stdout or ""), output


def decide(code: int, plan: dict[str, Any] | None) -> tuple[bool, str]:
    """Whether a plan result is an untagged version bump of a declared repository."""
    if code == _PLAN_REFUSED:
        return False, "release plan refused"
    if code != 0:
        return False, f"release plan failed (exit {code})"
    if plan is None:
        return False, "release plan printed no decision"
    if str(plan.get("configured", "true")).lower() == "false":
        return False, "repository declares no release (.l9/release.json absent)"
    if str(plan.get("create_tag", "")).lower() != "true":
        reason = str(plan.get("reason") or "").strip()
        tag = plan.get("exact_tag") or "the exact tag"
        return False, reason or f"{tag} already exists; not an untagged version bump"
    return True, f"untagged version bump to {plan.get('exact_tag') or plan.get('version')}"


def _said(output: str) -> str:
    """The engine's last line: why it refused or failed, in its own words."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return f": {lines[-1]}" if lines else ""


def _was_waiting(code: int, before: dict[str, Any] | None, plan: dict[str, Any]) -> bool:
    """Whether the commit the merge was made on already had ``plan``'s release waiting.

    ``plan`` is for a version without a tag, so an earlier commit that the engine
    plans at the same version had it waiting too. One it refused could not release it.
    """
    if code == _PLAN_REFUSED:
        return False
    if code != 0 or before is None:
        raise RuntimeError(f"cannot plan the commit before this merge (exit {code})")
    return before.get("exact_tag") == plan.get("exact_tag")


class Answer(NamedTuple):
    """Whether a merge starts a release, why, and the version it would release."""

    starts: bool
    reason: str
    version: str = ""


class Undetermined(RuntimeError):
    """Nobody can say whether a merge starts a release. ``version`` is the one it would bring:
    the head's, when the head has all of its base. Otherwise it is unknown, and empty."""

    def __init__(self, message: str, version: str = "") -> None:
        super().__init__(message)
        self.version = version


Planner = Callable[[str, str, dict[str, str]], tuple[int, dict[str, Any] | None, str]]


def would_release(
    repo: str, head: str, base: str, *, planner: Planner | None = None
) -> tuple[bool, str]:
    """Whether merging ``head`` into ``base`` would bring a version that starts a release.

    The question :func:`after_merge` answers once the merge exists, asked before it, so a
    batch can leave that pull request to the operator (CANONICAL_LAW 6.2.25 item 9). Reads
    only. Raises when the engine gives no decision: unknown is not "no release".
    """
    answer = release_answer(repo, head, base, planner=planner)
    return answer.starts, answer.reason


def release_answer(
    repo: str, head: str, base: str, *, planner: Planner | None = None, behind: bool = False
) -> Answer:
    """:func:`would_release` with the version. ``--run`` and ``--batch`` both ask it.

    ``behind`` says that ``base`` has commits ``head`` lacks. Then the version can stand on one
    side and its changelog section on the other, so the engine is asked about the merge.
    """
    if gate := l9_release.receipt_gate(repo):
        return Answer(False, gate)
    pin = l9_release.released_pin(l9_release.load_pin())
    ask = planner or live_plan
    code, plan, output = merged_plan(repo, head, base, pin) if behind else ask(repo, head, pin)
    if code not in (0, _PLAN_REFUSED):
        raise RuntimeError(f"release plan failed (exit {code}){_said(output)}")
    release, reason = decide(code, plan)
    if not release or plan is None:
        return Answer(False, reason + (_said(output) if code != 0 else ""))
    code, before, _ = ask(repo, base, pin)
    if _was_waiting(code, before, plan):
        return Answer(False, f"{plan['exact_tag']} was already waiting for its release")
    version = str(plan.get("version") or plan.get("exact_tag") or "").removeprefix("v")
    return Answer(True, reason, version)


def _absent(exc: Exception) -> bool:
    return "HTTP 404" in str(exc)


def _file_at(repo: str, path: str, ref: str) -> str | None:
    """The text of ``path`` at ``ref``, or None when there is no such file. Raises otherwise."""
    where = f"repos/{repo}/contents/{urllib.parse.quote(path)}?ref={urllib.parse.quote(ref)}"
    try:
        document = _gh_rest_json(where)
    except RuntimeError as exc:
        if _absent(exc):
            return None
        raise
    if not isinstance(document, dict) or document.get("encoding") != "base64":
        raise RuntimeError(f"{path} of {repo} at {ref} is not a readable file")
    return base64.b64decode(str(document.get("content") or "")).decode("utf-8")


def _pull_facts(repo: str, pr: str) -> dict[str, Any]:
    """The pull request as it is now: its base and its number of changed files."""
    return _gh_rest_json(f"repos/{repo}/pulls/{pr}")


def _changed_files(repo: str, pr: str, count: int | None) -> list[str]:
    """Every path the pull request changes, renames under both names, proven complete."""
    return merge_authority_switch.changed_files(repo, pr, expected=count)


def _declaration(repo: str, ref: str) -> dict[str, Any] | None:
    """``.l9/release.json`` at ``ref``; None when the repository declares no release there."""
    text = _file_at(repo, DECLARATION, ref)
    if text is None:
        return None
    document = json.loads(text)
    if not isinstance(document, dict):
        raise RuntimeError(f"{DECLARATION} of {repo} at {ref} is not a JSON object")
    return document


def declared_paths(declaration: dict[str, Any]) -> frozenset[str]:
    """The files that decide a release, as the declaration names them: itself, the file with
    the version, and the changelog with its dated section (6.2.25 item 9)."""
    named = (declaration.get("version_authority"), declaration.get("changelog"))
    return frozenset({DECLARATION, *(str(path) for path in named if path)})


def _head_version(repo: str, head: str) -> str:
    """The version ``head`` carries in the file its declaration names; empty when unreadable."""
    try:
        path = str((_declaration(repo, head) or {}).get("version_authority") or "")
        text = _file_at(repo, path, head) if path else None
        if text is None:
            return ""
        if path.endswith(".toml"):
            return str(tomllib.loads(text)["project"]["version"])
        return str(json.loads(text)["version"])
    except (RuntimeError, ValueError, KeyError, TypeError):
        return ""


def _is_behind(repo: str, head: str, base: str) -> bool:
    """Whether the branch ``base`` has commits that ``head`` lacks. Raises when unreadable."""
    where = f"repos/{repo}/compare/{urllib.parse.quote(base, safe='/')}...{head}"
    behind = (_gh_rest_json(where) or {}).get("behind_by")
    if not isinstance(behind, int):
        raise RuntimeError(f"cannot tell whether the head is behind {base}")
    return behind > 0


def _brought_version(repo: str, head: str, base: str) -> str:
    """The version the merge would bring, without the engine; empty when that is not certain."""
    try:
        return "" if not base or _is_behind(repo, head, base) else _head_version(repo, head)
    except RuntimeError:
        return ""


def merge_starts_release(
    repo: str,
    pr: str,
    head: str,
    *,
    planner: Planner | None = None,
) -> Answer:
    """Whether merging pull request ``pr`` at ``head`` starts a release, asked before the merge.

    A repository that declares no release, at the base or at the head, is settled by that.
    Any other ordinary pull request is settled by its changed files too, so it meets no
    engine. Raises :class:`Undetermined` when these, or the engine, give no answer.
    """
    if gate := l9_release.receipt_gate(repo):
        return Answer(False, gate)
    base = ""
    try:
        pull = _pull_facts(repo, pr)
        target = pull["base"]
        base = str(target["ref"])
        default = str((target.get("repo") or {}).get("default_branch") or "")
        if default and base != default:
            return Answer(False, f"merges into {base}; a release is made from {default}")
        declaration = _declaration(repo, base)
        if declaration is None:
            if _declaration(repo, head) is None:
                return Answer(False, f"repository declares no release ({DECLARATION} absent)")
        elif not declared_paths(declaration).intersection(
            _changed_files(repo, pr, pull.get("changed_files"))
        ):
            return Answer(False, "changes nothing that decides a release")
        behind = _is_behind(repo, head, base)
        return release_answer(repo, head, base, planner=planner, behind=behind)
    except Exception as exc:  # noqa: BLE001 - unknown is not "no release"
        said = " ".join(str(exc).split()) or type(exc).__name__
        raise Undetermined(said, _brought_version(repo, head, base)) from exc


# --- the recorded approval of a release (CANONICAL_LAW 6.2.25, 6.2.27, 6.2.28) ---------------
#
# One record counts, the one the law asks for; nothing here writes one. It is the private
# record of 6.2.28 item 5 or, in a private repository without a general order, a text in the
# version's pull request (6.2.25 item 2). Both hold the same parts: the product and its exact
# version, the operator's words as a quotation, their date and the session.
#
# The private record states the product and the version in rows, and only those rows name them.
# Its row "Approval state" says whether the approval stands. A record without that row is an
# older one: there, what it says outside the operator's words decides.

_PAGE = 100
_LAW = "6.2.25"
_SESSION = re.compile(
    r"\bsession_[A-Za-z0-9]{8,}|\bsession\b\W{0,12}[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-", re.I
)
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?!\d)")
_FENCE = re.compile(r"\s{0,3}(`{3,}|~{3,})")
_INLINE_QUOTE = re.compile(r'"(?:(?!\n\s*\n)[^"]){2,}"|“[^”]{2,}”')
_ANNOUNCED = re.compile(r"\bwords?\b[^\n]*\s*$", re.I)
#: A last line that is only a link, or that names the session that wrote the text.
_FOOTER = re.compile(
    r"\W*(?:claude-session:\W*)?(?:\[[^\]]*\]\()?https?://\S+\W*$"
    r"|[-*_\s]*$|.*(?<![a-z])generated (?:with|by)\b",
    re.I,
)
_HEADING = re.compile(r"(#{1,6})\s")
_HELD = re.compile(r"\bHELD\b")
_STOPPED = re.compile(
    r"\b(?:held|on[- ]hold|stopped|aborted|rolled[- ]back|roll(?:ed)?[- ]?back to|reverted"
    r"|withdr[ae]wn?|revoked|cancell?ed|rejected|denied|expired|superseded|void(?:ed)?|draft"
    r"|no approval|requires?|(?:still|yet) (?:has|have|needs?) to|(?:has|have) yet to"
    r"|still to come|to come|not yet|pending|awaiting|waiting for|outstanding"
    r"|not (?:approved|released?|given)|to be (?:approved|confirmed|decided|given|signed))\b",
    re.I,
)
_CONDITION = re.compile(r"\bcondition(?:s|al|ally)?\b", re.I)
#: In a sentence, the word states a condition only like this. Elsewhere it is talked about.
_STATED = re.compile(
    r"\bon (?:the |this |one )?conditions?\b|\bconditional|\bconditions?\W*(?:is\b|are\b|that\b|:)",
    re.I,
)
_NO_CONDITION = re.compile(r"\b(?:no|without(?: any)?)(?: \w+)? conditions?\b", re.I)
_IF = re.compile(
    r"\b(?:only (?:if|when|after|once)|provided|subject to|unless|until|as soon as|once(?! only)"
    r"|(?:release|deploy|merge|publish|ship|start)[a-z]*\b[^.|\n]*\b(?:when|after))\b",
    re.I,
)
_OPEN = re.compile(r"\b(?:open|not|no|must|be|until|unless|still|yet|unmet)\b", re.I)
_MET = re.compile(
    r"\b(?:met|fulfilled|satisfied)\b(?: \w+){0,2} \(?\d{4}-\d{2}-\d{2}(?:T[\d:]+Z?)?\W*$", re.I
)
#: Where one condition ends and the next begins. "X, met on <date>" is one.
_NEXT = re.compile(r"[;\n]|\.\s|\band\b|,(?!\s*(?:met|fulfilled|satisfied)\b)", re.I)
_GENERAL = re.compile(r"\bgeneral\b(?:\s+\w+){0,3}\s+order\b|6\.2\.28(?!\d)", re.I)
#: What stands right before or after the words when the record says that it is not under one.
_NOT_UNDER = re.compile(
    r"\b(?:not|no|without|outside)(?:\s+(?:stands?|listed|named|covered|given|issued|part|of|in|on"
    r"|under|by|within|a|an|any|the|this))*\s*$",
    re.I,
)
_NOT_COVERED = re.compile(
    r"\W*\|\s*(?:no|none|not)\b|\s+(?:does|did|do)\s+not\s+(?:cover|name|include|apply|list)", re.I
)
#: A sentence, not a row, that says who named the release under a general order.
_NAMED_BY = re.compile(
    r"^[^|\n]*(?:\bassignments?\b[^.|\n]*\d{4}-\d{2}-\d{2}|\bsession\b[^.|\n]{0,120}\bnamed\b)",
    re.I | re.M,
)
_PLACEHOLDER = re.compile(
    r"\W*(?:(?:missing|unknown|none|n/?a|tbd|todo|open|pending|to be \w+)\b.*)?\W*|\W*<[^>]*>\W*",
    re.I | re.S,
)
_NO_WORDS = re.compile(
    r"\W*(?:(?:the )?operator.?s words|missing|tbd|todo|to be filled.*)?\W*|\W*<[^>]*>\W*",
    re.I | re.S,
)


def approval_record(repo: str, version: str) -> tuple[str, str]:
    """``(repository, path)`` of the private record, as 6.2.28 item 5 names it."""
    return "Quantum-L9/l9-state", f"release-approvals/{repo.rpartition('/')[2]}-{version}.md"


def _names(text: str, version: str) -> bool:
    return bool(re.search(rf"(?<![\w.])v?{re.escape(version)}(?![\w-]|\.\d)", text))


def _quotations(text: str) -> list[tuple[int, int]]:
    """Where ``text`` quotes something: closed code blocks, block quotes, quotation marks."""
    found: list[tuple[int, int]] = []
    lines = text.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    at = 0
    while at < len(lines):
        end = at + 1
        if fence := _FENCE.match(lines[at]):
            while end < len(lines) and not lines[end].strip().startswith(fence[1]):
                end += 1
            inside = "".join(lines[at + 1 : end]).strip()
            if end < len(lines):
                end += 1
                if inside:
                    found.append((starts[at], starts[end]))
            else:
                end = at + 1  # never closed: a line like any other
        elif lines[at].lstrip().startswith(">"):
            while end < len(lines) and lines[end].lstrip().startswith(">"):
                end += 1
            if "".join(lines[at:end]).strip("> \t\n"):
                found.append((starts[at], starts[end]))
        at = end
    found += [
        match.span()
        for match in _INLINE_QUOTE.finditer(text)
        if not any(start <= match.start() < end for start, end in found)
    ]
    return sorted(found)


def _rows(text: str, *labels: str) -> list[str]:
    """The values of every table row with one of these labels, without their formatting."""
    found = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            label, _, value = line.strip().strip("|").partition("|")
            if label.strip(" *`:").casefold() in labels:
                found.append(value.strip(" *`"))
    return found


def _under_general_order(text: str) -> bool:
    """Whether the text says so anywhere, other than to deny it."""
    return any(
        not _NOT_UNDER.search(text[: said.start()]) and not _NOT_COVERED.match(text[said.end() :])
        for said in _GENERAL.finditer(text)
    )


def _names_who_chose(own: str) -> bool:
    """Whether the record says which assignment or session named this release."""
    rows = _rows(own, "named by", "assignment")
    if rows:
        return all(
            not _PLACEHOLDER.fullmatch(value) and re.search(r"\d|\bsession\b", value, re.I)
            for value in rows
        )
    return bool(_NAMED_BY.search(own))


def _own_text(text: str) -> tuple[str, bool]:
    """``(what the record says itself, whether it quotes the operator)``.

    The operator's words are every quotation that is announced as such, else the first one.
    Every other quotation stays in the record's own text.
    """
    quotes = _quotations(text)
    theirs = [q for q in quotes if _ANNOUNCED.search(text[: q[0]])] or quotes[:1]
    own, said, at = [], [], 0
    for start, end in theirs:
        own.append(text[at:start])
        said.append(re.sub(r"(?m)^\s*(?:`{3,}|~{3,}).*$|^\s*>", "", text[start:end]))
        at = end
    own.append(text[at:])
    return "\n".join(own), bool(said) and not any(_NO_WORDS.fullmatch(words) for words in said)


def _settled(state: str) -> bool:
    """Whether a condition's state says nothing but "none", or "met on <date>" for each part."""
    state = state.strip(" \t\n:*|.-–—")
    if state.casefold() == "none":
        return True
    parts = [part for part in _NEXT.split(state) if part.strip(" \t*|-–—")]
    return bool(parts) and all(_MET.search(p) and not _OPEN.search(p) for p in parts)


def _open_condition(own: str) -> str:
    """What is wrong with the first condition that is not met; empty when there is none."""
    lines = own.splitlines()
    for number, line in enumerate(lines):
        word = None if _NO_CONDITION.search(line) else _CONDITION.search(line)
        if word is None:
            if _IF.search(line) and not _settled(line):
                return 'a condition outside the operator\'s words does not say "met on <date>"'
            continue
        before, state = line[: word.start()], line[word.end() :]
        in_row = line.lstrip().startswith("|")
        if not in_row and not _HEADING.match(line) and not _STATED.search(line):
            continue
        if _HEADING.match(line):
            rest = lines[number + 1 :]
            until = next((n for n, text in enumerate(rest) if _HEADING.match(text)), len(rest))
            state = "\n".join([state, *rest[:until]])
        if _OPEN.search(before) or not _settled(state):
            where = "row" if in_row else "text"
            return f'its "Condition" {where} does not say "met on <date>"'
    return ""


def _without_footer(text: str) -> str:
    lines = text.rstrip().splitlines()
    while lines and _FOOTER.match(lines[-1]):
        lines.pop()
    return "\n".join(lines)


def record_gap(text: str, repo: str, version: str, *, in_its_pull: bool = False) -> str:
    """What keeps a record from covering ``repo`` at ``version``; empty when nothing.

    ``in_its_pull``: the text stands in the pull request of that repository, which names it,
    and may name the version in a sentence. Rows it has count all the same.
    """
    text = _without_footer(text)
    own, quoted = _own_text(text)
    products = [value.casefold() for value in _rows(own, "product", "repository")]
    versions = [value.removeprefix("v") for value in _rows(own, "version")]
    parts = {
        'the repository in a row "Product"': in_its_pull or bool(products),
        'the version in a row "Version"': bool(versions) or (in_its_pull and _names(own, version)),
        "the operator's words as a quotation": quoted,
        "the date": bool(_DATE.search(own)),
        "the session": bool(_SESSION.search(own)),
    }
    if missing := [name for name, there in parts.items() if not there]:
        return "it does not hold " + ", ".join(missing)
    if set(products) - {repo.casefold()}:
        return 'its "Product" row names another repository'
    if set(versions) - {version}:
        return 'its "Version" row names another version'
    state = _rows(own, "approval state")
    if any(value != "stands" for value in state):
        return 'its "Approval state" row does not say "stands"'
    if _HELD.search(text):
        return "it says HELD"
    if not all(_settled(value) for value in _rows(own, "condition", "conditions")):
        return 'its "Condition" row does not say "met on <date>"'
    if not state:
        if said := _STOPPED.search(own):
            return f'it says "{said[0]}"'
        if unmet := _open_condition(own):
            return unmet
    if _under_general_order(text) and not _names_who_chose(own):
        return (
            "it stands under a general order and names neither the assignment nor the session "
            "that named this release"
        )
    return ""


def _sections(text: str) -> list[str]:
    """``text`` by heading, each with its deeper headings; the whole when it has none."""
    lines = text.splitlines()
    heads = [(n, len(h[1])) for n, line in enumerate(lines) if (h := _HEADING.match(line))]
    if not heads:
        return [text]
    found = ["\n".join(lines[: heads[0][0]])]
    for start, level in heads:
        end = next((n for n, depth in heads if n > start and depth <= level), len(lines))
        found.append("\n".join(lines[start:end]))
    return found


def _is_private(repo: str) -> bool:
    """Only an answer that says so; a repository nobody can classify counts as public."""
    try:
        return (_gh_rest_json(f"repos/{repo}") or {}).get("visibility") == "private"
    except (RuntimeError, AttributeError):
        return False


def _pull_texts(repo: str, pr: str) -> list[tuple[str, str]]:
    """``(where, text)``: the description and each comment of one pull request, bots left out."""
    texts = [("the description", str(_gh_rest_json(f"repos/{repo}/pulls/{pr}").get("body") or ""))]
    page = 1
    while True:
        batch = _gh_rest_json(f"repos/{repo}/issues/{pr}/comments?per_page={_PAGE}&page={page}")
        texts += [
            (f"comment {item.get('id')}", str(item.get("body") or ""))
            for item in batch
            if (item.get("user") or {}).get("type") != "Bot"
        ]
        if len(batch) < _PAGE:
            return texts
        page += 1


def _pull_record(repo: str, pr: str, version: str) -> tuple[dict | None, str]:
    looked = f"the approval of {version} in the description or one comment of {repo}#{pr}"
    if not _is_private(repo):
        return None, f"{looked} (not looked for: the repository is not known to be private)"
    approval, gap = None, ""
    try:
        for where, text in _pull_texts(repo, pr):
            if _HELD.search(text):
                approval, gap = None, ": one says HELD"
                continue
            for section in _sections(_without_footer(text)):
                if _LAW not in section or not _names(section, version):
                    continue
                if not (why := record_gap(section, repo, version, in_its_pull=True)):
                    approval, gap = {"kind": "pull_request_record", "where": where}, ""
                    break
                gap = f": {why}"
    except (RuntimeError, AttributeError, TypeError) as exc:
        return None, f"{looked} (not readable: {exc})"
    return approval, "" if approval else f"{looked} (none there{gap})"


def _private_record(repo: str, version: str) -> tuple[dict | None, str]:
    store, path = approval_record(repo, version)
    looked = f"the private record {path} in {store}"
    try:
        record = _file_at(store, path, "main")
    except (RuntimeError, ValueError) as exc:
        return None, f"{looked} (not readable: {exc})"
    if record is None:
        return None, f"{looked} (not there, or {store} is not attached to this session)"
    if gap := record_gap(record, repo, version):
        return None, f"{looked} ({gap})"
    return {"kind": "private_record", "where": f"{store}:{path}"}, ""


def recorded_approval(repo: str, pr: str, version: str) -> tuple[dict[str, Any] | None, list[str]]:
    """``(approval, looked_for)``: the record that covers ``repo`` at ``version``, or None and
    each record that was looked for with why it does not."""
    if not version:
        return None, ["nothing: the version this merge would bring is not known"]
    missing = []
    for look in (
        lambda: _private_record(repo, version),
        lambda: _pull_record(repo, pr, version),
    ):
        approval, why = look()
        if approval is not None:
            return {**approval, "covers": f"{repo} {version}"}, []
        missing.append(why)
    return None, missing


def approval_remedy(repo: str, version: str) -> str:
    """How the approval is recorded, in the law's own terms."""
    store, path = approval_record(repo, version or "<version>")
    return (
        "The operator's order for this release is recorded before the merge (CANONICAL_LAW "
        f"6.2.25 item 2, 6.2.28 item 5) as {path} in the private {store}: the rows "
        '"Product" (owner/name), "Version" and "Approval state" (stands), the operator\'s words '
        'as a quotation, the date and the session, under a general order also a row "Named by" '
        'with the assignment or the session, and for a condition "met on <date>". Without a '
        "general order the record of a private "
        "repository stands in the version's pull request, in one text that names 6.2.25 and "
        "holds the same parts. Attach the repository that holds the record when this session "
        "cannot read it"
    )


def _probe_outcome(
    entry: dict[str, Any], key: str = "release_plan"
) -> tuple[int, dict[str, Any] | None] | None:
    plan = entry.get(key)
    if not isinstance(plan, dict):
        return None
    if "exit" in plan:
        return int(plan["exit"]), None
    return 0, plan


def after_merge(
    repo: str,
    pr: str,
    merge_sha: str | None,
    *,
    pin_path: Path = l9_release.PIN_PATH,
    planner: Callable[[str, str, dict[str, str]], tuple[int, dict[str, Any] | None, str]]
    | None = None,
    dispatcher: Callable[[dict[str, str], str], dict[str, Any]] | None = None,
    merged_before: bool | None = False,
) -> dict[str, Any]:
    """Plan the merged head and dispatch its release when this merge is its untagged bump.

    ``merged_before`` says that the pull request was merged before this call, which
    then starts nothing; None says that nobody could tell. Never raises: the merge
    has already happened and is reported regardless.
    """
    record: dict[str, Any] = {"slug": repo, "head": merge_sha, "status": SKIPPED}
    try:
        if not merge_sha:
            record["reason"] = "merge readback named no merge commit"
            return record
        if merged_before is None:
            raise RuntimeError("cannot tell whether this call merged the pull request")
        if merged_before:
            record["reason"] = (
                "the pull request was merged before this call; if its version still waits for "
                "its release, `l9 release DISPATCH=1` starts it when no run for it is under way"
            )
            return record
        if gate := l9_release.receipt_gate(repo):
            record["reason"] = gate
            return record
        entry = (
            _probe_file_entry(repo, str(pr))
            if os.environ.get("L9_STACK_PROBE_FILE", "").strip()
            else None
        )
        if os.environ.get("L9_STACK_PROBE_FILE", "").strip():
            outcome = _probe_outcome(entry or {})
            if outcome is None:
                record["reason"] = "probe supplies no release plan"
                return record
            code, plan = outcome
            output = ""
        else:
            pin = l9_release.load_pin(pin_path)
            if planner is None:
                # Once, for both plans: a second read can fail and name an older engine,
                # and what only that one refuses would look like "not waiting before".
                pin = l9_release.released_pin(pin)
            code, plan, output = (planner or live_plan)(repo, merge_sha, pin)
        release, reason = decide(code, plan)
        record["reason"] = reason + (_said(output) if code != 0 else "")
        if not release or plan is None:
            if code != _PLAN_REFUSED and plan is None:
                record["status"] = FAILED  # no decision, and no later merge makes up for it
            return record
        if os.environ.get("L9_STACK_PROBE_FILE", "").strip():
            earlier = _probe_outcome(entry or {}, "release_plan_before")
            code, before = earlier or (_PLAN_REFUSED, None)
        else:
            base = l9_release._api(f"repos/{repo}/pulls/{pr}")["base"]
            if base["ref"] != base["repo"]["default_branch"]:
                record["reason"] = (
                    f"merged into {base['ref']}; a release is made from "
                    f"{base['repo']['default_branch']}"
                )
                return record
            parents = l9_release._api(f"repos/{repo}/commits/{merge_sha}")["parents"]
            code, before, _ = (planner or live_plan)(repo, parents[0]["sha"], pin)
        if _was_waiting(code, before, plan):
            record["reason"] = (
                f"{plan['exact_tag']} was waiting for its release before this merge, which "
                "starts nothing; `l9 release DISPATCH=1` starts it when no run for it is "
                "under way"
            )
            return record
        if os.environ.get("L9_STACK_PROBE_FILE", "").strip():
            dispatched = (entry or {}).get("release_dispatch") or {}
            if "error" in dispatched:
                raise l9_release.Refused(l9_release.EXIT_TRANSPORT, str(dispatched["error"]))
            run = str(dispatched.get("run") or "")
        else:
            pin = l9_release.load_pin(pin_path)
            run = str((dispatcher or l9_release.dispatch)(pin, repo)["html_url"])
        record.update(status=DISPATCHED, run=run)
        return record
    except Exception as exc:  # noqa: BLE001 - a dispatch failure never fails the merge
        record.update(status=FAILED, reason=f"{type(exc).__name__}: {exc}")
        return record
    finally:
        _line(record)
