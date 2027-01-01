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
for that release. Two reads settle an ordinary pull request: its changed files and the
base's ``.l9/release.json``. The engine runs only when the pull request changes a file the
declaration names, or the declaration. Where the merge would start a release,
:func:`recorded_approval` looks for the approval the law asks for.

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
import operator_merge_instruction as omi  # noqa: E402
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


def live_plan(repo: str, sha: str, pin: dict[str, str]) -> tuple[int, dict[str, Any] | None, str]:
    """Run the ``plan`` of ``pin``'s Core on ``repo`` at ``sha``: (exit code, plan JSON, output)."""
    core = l9_release.materialize_core(pin)
    with tempfile.TemporaryDirectory(prefix="l9-merge-release-") as scratch:
        workspace = Path(scratch)
        _checkout(repo, sha, workspace)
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
    """Nobody can say whether a merge starts a release. ``version`` is the one the head
    carries, when that could be read."""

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


def release_answer(repo: str, head: str, base: str, *, planner: Planner | None = None) -> Answer:
    """:func:`would_release` with the version. ``--run`` and ``--batch`` both ask it."""
    if gate := l9_release.receipt_gate(repo):
        return Answer(False, gate)
    pin = l9_release.released_pin(l9_release.load_pin())
    ask = planner or live_plan
    code, plan, output = ask(repo, head, pin)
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
    """The pull request as it is now: its base, its number of changed files, its test merge."""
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


def _merged_tree(repo: str, head: str, base: str, pull: dict[str, Any]) -> str:
    """A commit with the tree the merge will have: ``head`` itself when it contains ``base``,
    else GitHub's test merge of exactly this head and this base."""
    where = f"repos/{repo}/compare/{urllib.parse.quote(base, safe='/')}...{head}"
    behind = (_gh_rest_json(where) or {}).get("behind_by")
    if behind == 0:
        return head
    test = str(pull.get("merge_commit_sha") or "")
    if behind and test:
        tip = _gh_rest_json(f"repos/{repo}/commits/{urllib.parse.quote(base, safe='')}")["sha"]
        parents = [p["sha"] for p in _gh_rest_json(f"repos/{repo}/commits/{test}")["parents"]]
        if parents == [tip, head]:
            return test
    raise RuntimeError(
        f"the head is behind {base} and GitHub holds no test merge of both as they are now; "
        "merge the base into it, or try again"
    )


def merge_starts_release(
    repo: str,
    pr: str,
    head: str,
    *,
    planner: Planner | None = None,
) -> Answer:
    """Whether merging pull request ``pr`` at ``head`` starts a release, asked before the merge.

    An ordinary pull request is settled by its changed files and the base's declaration, so
    it meets no engine. Raises :class:`Undetermined` when that, or the engine, gives no answer.
    """
    if gate := l9_release.receipt_gate(repo):
        return Answer(False, gate)
    try:
        pull = _pull_facts(repo, pr)
        target = pull["base"]
        base = str(target["ref"])
        default = str((target.get("repo") or {}).get("default_branch") or "")
        if default and base != default:
            return Answer(False, f"merges into {base}; a release is made from {default}")
        changed = _changed_files(repo, pr, pull.get("changed_files"))
        if DECLARATION not in changed:
            declaration = _declaration(repo, base)
            if declaration is None:
                return Answer(False, f"repository declares no release ({DECLARATION} absent)")
            if not declared_paths(declaration).intersection(changed):
                return Answer(False, "changes nothing that decides a release")
        return release_answer(repo, _merged_tree(repo, head, base, pull), base, planner=planner)
    except Exception as exc:  # noqa: BLE001 - unknown is not "no release"
        said = " ".join(str(exc).split()) or type(exc).__name__
        raise Undetermined(said, _head_version(repo, head)) from exc


# --- the recorded approval of a release (CANONICAL_LAW 6.2.25, 6.2.27, 6.2.28) ---------------
#
# Two records count, the two the law already knows; nothing here adds one or writes one:
#
# * the operator's own instruction, recorded by the host prompt hook, when it names this
#   pull request and orders a release or deploy;
# * the release approval the law asks for: the private record of 6.2.28 item 5, or, in a
#   private repository, a text in the version's pull request (6.2.25 item 2).
#
# An answer says that a record exists and what it covers.

_PAGE = 100
_LAW = "6.2.25"
_SESSION = re.compile(
    r"\bsession_[A-Za-z0-9]{8,}|\bsession\b\W{0,12}[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-", re.I
)
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
#: The operator's words as a record quotes them: in quotation marks, a code block or a quote.
_WORDS = re.compile(
    r'"[^"]{2,}"|“[^”]{2,}”|^(?P<fence>`{3,}|~{3,})[^\n]*\n\s*(?!(?P=fence))\S|^>[ \t]*\S', re.M
)
_HELD = re.compile(r"\bHELD\b")
#: A table row of the record that states a condition of the approval, and how it says "met".
_CONDITION = re.compile(r"^\|\s*\**conditions?\**\s*\|(?P<state>.*?)\|?\s*$", re.I | re.M)
_NO_CONDITION = re.compile(r"^\W*none\b", re.I)
_MET = re.compile(
    r"(?<!\bbe )(?<!\bnot )(?<!\bnot yet )\b(?:met|fulfilled|satisfied)\b"
    r"[^|]{0,40}?\d{4}-\d{2}-\d{2}",
    re.I,
)


def approval_record(repo: str, version: str) -> tuple[str, str]:
    """``(repository, path)`` of the private record, as 6.2.28 item 5 names it."""
    return "Quantum-L9/l9-state", f"release-approvals/{repo.rpartition('/')[2]}-{version}.md"


def _names(text: str, version: str) -> bool:
    return bool(re.search(rf"(?<![\w.])v?{re.escape(version)}(?![\w-]|\.\d)", text))


def record_gap(text: str, repo: str, version: str) -> str:
    """What keeps a private record from covering ``repo`` at ``version``; empty when nothing."""
    parts = {
        "the repository": repo.casefold() in text.casefold(),
        "the version": _names(text, version),
        "the operator's words as a quotation": bool(_WORDS.search(text)),
        "the date": bool(_DATE.search(text)),
        "the session": bool(_SESSION.search(text)),
    }
    if missing := [name for name, there in parts.items() if not there]:
        return "it does not hold " + ", ".join(missing)
    for row in _CONDITION.finditer(text):
        state = row["state"]
        if not _NO_CONDITION.match(state) and not _MET.search(state):
            return 'its "Condition" row does not say "met on <date>"'
    return ""


def _approves(text: str, version: str) -> bool:
    """Whether one text of a private repository's pull request is the record of 6.2.25 item 2."""
    return bool(
        _LAW in text and _names(text, version) and _SESSION.search(text) and not _HELD.search(text)
    )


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


def _instruction(repo: str, pr: str, version: str, store: Path) -> tuple[dict | None, str]:
    looked = f"the operator's recorded instruction to release or deploy {repo}#{pr}"
    verdict = omi.instruction_verdict(repo, pr, path=store)
    entry = verdict.get("instruction")
    if not verdict.get("authorized") or not isinstance(entry, dict):
        return None, f"{looked} ({verdict.get('reason')})"
    if not omi.orders_release(entry, version):
        return None, f"{looked} (the recorded one orders no release of it)"
    receipt = omi.receipt_verdict(entry)
    if not receipt.get("ok"):
        return None, f"{looked} (the recorded one does not count: {receipt.get('reason')})"
    return {"kind": "operator_instruction", "id": entry.get("id")}, ""


def _pull_record(repo: str, pr: str, version: str) -> tuple[dict | None, str]:
    looked = f"the approval of {version} in the description or one comment of {repo}#{pr}"
    if not _is_private(repo):
        return None, f"{looked} (not looked for: the repository is not known to be private)"
    try:
        for where, text in _pull_texts(repo, pr):
            if _approves(text, version):
                return {"kind": "pull_request_record", "where": where}, ""
    except (RuntimeError, AttributeError, TypeError) as exc:
        return None, f"{looked} (not readable: {exc})"
    return None, f"{looked} (none there)"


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


def recorded_approval(
    repo: str, pr: str, version: str, *, store: Path
) -> tuple[dict[str, Any] | None, list[str]]:
    """``(approval, looked_for)``: the record that covers ``repo`` at ``version``, or None and
    each record that was looked for with why it does not."""
    if not version:
        return None, ["nothing: the version this head carries could not be read"]
    missing = []
    for approval, why in (
        _instruction(repo, pr, version, store),
        _pull_record(repo, pr, version),
        _private_record(repo, version),
    ):
        if approval is not None:
            return {**approval, "covers": f"{repo} {version}"}, []
        missing.append(why)
    return None, missing


def approval_remedy(repo: str, version: str) -> str:
    """How the approval is recorded, in the law's own terms."""
    store, path = approval_record(repo, version or "<version>")
    return (
        "The operator's order for this release is recorded before the merge (CANONICAL_LAW "
        f"6.2.25 item 2, 6.2.28 item 5) as {path} in the private {store}, with the repository, "
        "the version, the operator's words, the date and the session. Without a general order "
        "the record of a private repository stands in the version's pull request, in one text "
        "that names 6.2.25, the version and the session. Attach the repository that holds the "
        "record when this session cannot read it"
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
