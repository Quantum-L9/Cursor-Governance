#!/usr/bin/env python3
"""Batch reply + resolve PR review threads. Stdlib only.

Replaces the 36-cold-`gh` serial loop that looked hung: unflushed stdout,
no timeout, one `gh` call per thread.

Two transports, selected by `_rest_only()`:

GraphQL (local CLI/Desktop): batched `addPullRequestReviewThreadReply` +
`resolveReviewThread`, CHUNK_SIZE threads per call, keyed on `thread_id`.

REST (Claude Code Web/Mobile): the session gateway answers `gh api graphql`
with 403 and names its replacements, so reply/resolve/summary each take a
REST route, keyed on `comment_id`, one call per thread (no batch form):

    reply    POST /repos/{o}/{r}/pulls/{n}/comments/{cid}/replies   (native)
    resolve  POST /repos/{o}/{r}/pulls/{n}/ccr/comments/{cid}/resolve
    list     GET  /repos/{o}/{r}/pulls/{n}/ccr/review_threads
    summary  POST /repos/{o}/{r}/issues/{n}/comments                (native)

`ccr/review_threads` never emits a GraphQL node id, so `thread_id` is
unobtainable on that surface and the ledger must carry `comment_id`
instead — see `_require_inspected`.

Run with `python3 -u` (or this file's prints flush). Inspect cited files
before setting inspected=true — this script refuses unverified dispositions.

Thread replies and resolutions are the run's only GitHub output. The per-PR batch
summary comment is off by default (6.2.0); an operator outside Converge may ask for it
with `--with-summary` (or `--summary-only`), and `--converge` refuses both.

Before any GitHub write, every text it would post (each reply body and, when asked for,
each batch summary) is checked by ops/scripts/validate_cited_commits.py against the
checkout named by `--repo-path` (default: the current directory), against
what origin advertises now (`git ls-remote origin`): a cited commit that no
ref origin serves is or contains is refused. A local ref name (a branch,
`HEAD`, a hand-made remote-tracking or evidence ref) publishes nothing; an
`--evidence-ref` must itself be served by origin. A check that cannot be
evaluated (no git repository, origin unreachable) refuses too. Nothing is
posted in any of these cases (#1473).

`--push-receipt .l9/pr/cycle-{pr}.json` (repeatable, one per PR; written by
publish_cycle.py) is required whenever the ledger claims a remediation commit
(`commit` set) and a reply would post on a thread answered `fixed`. After the
citation check and before anything posts, it refuses unless Gate E holds on the
PR as GitHub serves it: exactly one commit carries the cycle's trailer, it is the
receipt's commit, and the live head is that commit or the one gate writer-rewrite
commit on top of it (the push landed, and no second commit followed), optionally
followed only by merges from the base (a catch-up after the push), directly or by a
join with update-branch merges stacked on the receipt's head_before. Each base merge
must change no file the base did not change (REST `commits/{sha}` against
`compare/{first}...{second}`), and a join may change only files its side line's base
merges brought in, so no merge carries the PR's own edits. With a
receipt, every `fixed` thread must name a `finding` in its `fix_ids`, and the
summary's commit is the receipt's.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

from protocol import base_merge_plan as _base_merge_plan
from protocol import rest_only as _rest_only
from protocol import validate_cycle_publish as _validate_cycle_publish
from protocol import validate_cycle_receipt as _validate_cycle_receipt

_OPS_SCRIPTS = Path(__file__).resolve().parents[3] / "ops" / "scripts"
if str(_OPS_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_OPS_SCRIPTS))
from lib.pr_thread_routes import comment as _comment_route  # noqa: E402
from lib.pr_thread_routes import reply as _reply_route  # noqa: E402
from lib.pr_thread_routes import resolve as _resolve_route  # noqa: E402
from validate_cited_commits import EvaluationError as _CitationUnresolved  # noqa: E402
from validate_cited_commits import scan_texts as _scan_cited_commits  # noqa: E402

GH_TIMEOUT_SEC = 30
CHUNK_SIZE = 6
#: Every disposition closes its thread: the reply is posted, then the thread is
#: resolved. ``decided`` is a decision the remediator took itself (a product or
#: policy choice), implemented and explained in the reply (CANONICAL_LAW §6.2.24).
VALID_DISPOSITIONS = frozenset({"fixed", "decided", "acknowledged", "disagreed"})
#: Leaving a finding for later is not a Converge outcome: under ``--converge`` a thread
#: that is not fixed is decided, answered, or disagreed with, and closed. Outside
#: Converge a ``deferred`` reply is still accepted and leaves its thread open.
DEFERRED = "deferred"


def _log(msg: str) -> None:
    print(msg, flush=True)


def _fail(msg: str) -> NoReturn:
    print(f"FAIL: {msg}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def _run_gh(argv: list[str], *, input_text: str | None = None) -> str:
    try:
        proc = subprocess.run(  # noqa: S603
            argv,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SEC,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        _fail(f"gh timed out after {GH_TIMEOUT_SEC}s: {' '.join(argv[:6])}: {exc}")
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()[-800:]
        _fail(f"gh exit {proc.returncode}: {' '.join(argv[:6])}: {err}")
    return proc.stdout


def _graphql(payload: dict[str, Any]) -> dict[str, Any]:
    raw = _run_gh(
        ["gh", "api", "graphql", "--input", "-"],
        input_text=json.dumps(payload),
    )
    data = json.loads(raw)
    errors = data.get("errors")
    if errors:
        _fail(f"graphql errors: {json.dumps(errors)[:800]}")
    return data


def _comment_id(th: dict[str, Any]) -> int:
    raw = th.get("comment_id")
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        _fail(
            f"thread {th.get('thread_id') or '<no thread_id>'} has no usable "
            f"comment_id ({raw!r}) — REST surfaces key on comment_id, which "
            "ingest_signals.py sources from ccr/review_threads"
        )
        # Unreachable: _fail raises SystemExit. Stated explicitly because static
        # analysis does not infer NoReturn through the helper, and an `except`
        # that falls through implicitly returns None from a `-> int` function.
        raise


def _reply_rest(repo: str, number: int, threads: list[dict[str, Any]]) -> int:
    calls = 0
    for th in threads:
        _reply_route(repo, number, _comment_id(th), str(th["body"]), run=_run_gh)
        calls += 1
    return calls


def _resolve_rest(repo: str, number: int, threads: list[dict[str, Any]]) -> int:
    calls = 0
    for th in threads:
        _resolve_route(repo, number, _comment_id(th), run=_run_gh)
        calls += 1
    return calls


def _chunks(items: list[Any], size: int) -> list[list[Any]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _th_label(th: dict[str, Any]) -> str:
    return str(th.get("thread_id") or th.get("comment_id") or "<unkeyed>")


def _require_inspected(
    prs: list[dict[str, Any]], *, summary_only: bool = False, converge: bool = False
) -> None:
    # Key requirement is transport-dependent: GraphQL addresses a thread by its
    # node id, REST by a comment id, and ccr/review_threads cannot supply a node
    # id at all. Demand the key this surface can actually use.
    rest = _rest_only()
    key, other = ("comment_id", "thread_id") if rest else ("thread_id", "comment_id")
    for pr in prs:
        for th in pr.get("threads") or []:
            label = _th_label(th)
            if th.get("inspected") is not True:
                _fail(
                    f"PR #{pr.get('number')} thread {label} "
                    "missing inspected=true — read the cited file before reply"
                )
            disp = str(th.get("disposition") or "").lower()
            if disp == DEFERRED and converge:
                _fail(
                    f"PR #{pr.get('number')} thread {label} is deferred; Converge closes every "
                    "thread: fix it, or reply decided / acknowledged / disagreed"
                )
            if disp not in VALID_DISPOSITIONS and disp != DEFERRED:
                _fail(f"PR #{pr.get('number')} thread {label} invalid disposition {disp!r}")
            if disp == "decided" and not str(th.get("decision") or "").strip():
                _fail(
                    f"PR #{pr.get('number')} thread {label} is decided but names no decision "
                    "(ledger field `decision`)"
                )
            if converge and _is_human_decision(th) and disp in {"fixed", "acknowledged"}:
                _fail(
                    f"PR #{pr.get('number')} thread {label} needs a decision: reply decided "
                    "with the decision taken, or disagreed with the evidence"
                )
            if not summary_only and not str(th.get("body") or "").strip():
                _fail(f"PR #{pr.get('number')} thread {label} empty body")
            if not str(th.get(key) or "").strip():
                _fail(
                    f"PR #{pr.get('number')} thread {label} missing {key} "
                    f"({'REST' if rest else 'GraphQL'} surface). Ledgers carrying "
                    f"only {other} must be regenerated by ingest_signals.py"
                )


def _reply_chunk(threads: list[dict[str, Any]]) -> None:
    selections: list[str] = []
    variables: dict[str, Any] = {}
    var_decls: list[str] = []
    for i, th in enumerate(threads):
        tid_k, body_k = f"t{i}", f"b{i}"
        var_decls.append(f"${tid_k}: ID!")
        var_decls.append(f"${body_k}: String!")
        variables[tid_k] = th["thread_id"]
        variables[body_k] = th["body"]
        selections.append(
            f"r{i}: addPullRequestReviewThreadReply(input: {{"
            f"pullRequestReviewThreadId: ${tid_k}, body: ${body_k}}}) "
            "{ comment { id } }"
        )
    _graphql(
        {
            "query": f"mutation({', '.join(var_decls)}) {{ {' '.join(selections)} }}",
            "variables": variables,
        }
    )


def _resolve_chunk(threads: list[dict[str, Any]]) -> None:
    selections: list[str] = []
    variables: dict[str, Any] = {}
    var_decls: list[str] = []
    for i, th in enumerate(threads):
        tid_k = f"t{i}"
        var_decls.append(f"${tid_k}: ID!")
        variables[tid_k] = th["thread_id"]
        selections.append(
            f"s{i}: resolveReviewThread(input: {{threadId: ${tid_k}}}) "
            "{ thread { isResolved } }"
        )
    _graphql(
        {
            "query": f"mutation({', '.join(var_decls)}) {{ {' '.join(selections)} }}",
            "variables": variables,
        }
    )


def _summary_markdown(
    pr: dict[str, Any],
    *,
    cycle: int,
    commit: str,
    verify: str,
    threads_resolved: int | None = None,
) -> str:
    threads = list(pr.get("threads") or [])
    buckets: dict[str, list[dict[str, Any]]] = {
        "fixed": [],
        "decided": [],
        "deferred": [],
        "acknowledged": [],
        "disagreed": [],
    }
    for th in threads:
        buckets[str(th["disposition"]).lower()].append(th)

    def _rows(items: list[dict[str, Any]], cols: tuple[str, ...]) -> str:
        if not items:
            return "_none_"
        header = "| " + " | ".join(cols) + " |"
        sep = "|" + "|".join(["---"] * len(cols)) + "|"
        lines = [header, sep]
        for th in items:
            finding = str(th.get("finding") or th.get("path") or _th_label(th)[-8:])
            path = str(th.get("path") or "")
            note = str(th.get("note") or th.get("disposition"))
            issue = str(th.get("issue") or "")
            if cols == ("Finding", "File", "Change"):
                lines.append(f"| {finding} | `{path}` | {note} |")
            elif cols == ("Finding", "Reason", "Issue"):
                lines.append(f"| {finding} | {note} | {issue} |")
            elif cols == ("Finding", "Response"):
                lines.append(f"| {finding} | {note} |")
            else:
                lines.append(f"| {finding} | {note} |")
        return "\n".join(lines)

    total = len(threads)
    if threads_resolved is None:
        footer = f"*Local verify: {verify} | Threads: replied (resolve not run this pass)*"
    else:
        footer = f"*Local verify: {verify} | Threads resolved: {threads_resolved}/{total}*"
    return (
        f"## PR Remediation — Cycle {cycle} Summary\n\n"
        f"**Commit:** `{commit}` | **Findings processed:** {total} | "
        f"**CI gates:** {verify}\n\n"
        f"### Fixed ({len(buckets['fixed'])})\n"
        f"{_rows(buckets['fixed'], ('Finding', 'File', 'Change'))}\n\n"
        f"### Decided ({len(buckets['decided'])})\n"
        f"{_rows(buckets['decided'], ('Finding', 'Response'))}\n\n"
        f"### Deferred ({len(buckets['deferred'])})\n"
        f"{_rows(buckets['deferred'], ('Finding', 'Reason', 'Issue'))}\n\n"
        f"### Acknowledged ({len(buckets['acknowledged'])})\n"
        f"{_rows(buckets['acknowledged'], ('Finding', 'Response'))}\n\n"
        f"### Disagreed ({len(buckets['disagreed'])})\n"
        f"{_rows(buckets['disagreed'], ('Finding', 'Reason'))}\n\n"
        f"---\n"
        f"{footer}\n"
    )


def _post_summary(repo: str, number: int, body: str) -> None:
    # Native REST on every surface, not `gh pr comment`. That subcommand is one
    # of the GraphQL-backed `gh pr` forms a REST-only gateway refuses, and it is
    # absent from the guard list in ops/scripts/lib/gh_graphql.sh — so it failed
    # here while looking allowed. A PR comment is an issue comment; this route
    # is unconditional because it is correct on local CLI too.
    _comment_route(repo, number, body, run=_run_gh)


def _outgoing_texts(
    prs: list[dict[str, Any]],
    *,
    summary_only: bool,
    no_summary: bool,
    cycle: int,
    commit: str,
    verify: str,
    commit_by_pr: dict[int, str] | None = None,
) -> list[tuple[str, str]]:
    """Every text this run would post, labelled for a finding."""
    texts: list[tuple[str, str]] = []
    for pr in prs:
        number = pr.get("number")
        threads = list(pr.get("threads") or [])
        if not summary_only:
            for th in threads:
                texts.append((f"PR #{number} thread {_th_label(th)} reply", str(th["body"])))
        if not no_summary:
            summary = _summary_markdown(
                pr,
                cycle=cycle,
                commit=(commit_by_pr or {}).get(int(number or 0), commit),
                verify=verify,
                threads_resolved=None if summary_only else len(threads),
            )
            texts.append((f"PR #{number} batch summary", summary))
    return texts


def _require_published_citations(
    texts: list[tuple[str, str]], repo_path: Path, evidence_refs: list[str]
) -> None:
    """Refuse to post a commit origin does not carry; refuse when that cannot be decided."""
    try:
        findings, stats = _scan_cited_commits(texts, repo_path, evidence_refs, live_origin=True)
    except _CitationUnresolved as exc:
        _fail(
            f"cannot verify the commits these replies cite ({exc}); nothing was posted. "
            "Run from the PR's checkout (or pass --repo-path) with origin fetched"
        )
    if findings:
        lines = [
            f"{f.path} line {f.line}: {f.token} ({f.sha or 'ambiguous'}) {f.status}: {f.detail}"
            for f in findings
        ]
        _fail(
            "a reply cites a commit origin does not carry; nothing was posted. "
            "Push the commit (or fix the citation), `git fetch origin`, then rerun:\n  "
            + "\n  ".join(lines)
        )
    _log(f"cited commits: {stats['commits']} checked, all on origin")


def _live_pr(repo: str, number: int) -> dict[str, Any]:
    raw = _run_gh(["gh", "api", f"repos/{repo}/pulls/{number}"])
    try:
        doc = json.loads(raw or "{}")
    except json.JSONDecodeError:
        _fail(f"live PR {repo}#{number} is not JSON")
    if not isinstance(doc, dict):
        _fail(f"live PR {repo}#{number} is not an object")
    return doc


def _pr_commits(repo: str, number: int) -> list[dict[str, Any]]:
    """The PR's commits as GitHub serves them (REST, paged; GitHub caps the list at 250)."""
    out: list[dict[str, Any]] = []
    for page in range(1, 4):
        raw = _run_gh(
            [
                "gh",
                "api",
                "--method",
                "GET",
                f"repos/{repo}/pulls/{number}/commits?per_page=100&page={page}",
            ]
        )
        try:
            batch = json.loads(raw or "[]")
        except json.JSONDecodeError:
            _fail(f"commit list of {repo}#{number} is not JSON")
        if not isinstance(batch, list):
            _fail(f"commit list of {repo}#{number} is not a list")
        out.extend(item for item in batch if isinstance(item, dict))
        if len(batch) < 100:
            break
    return out


def _gh_json(argv: list[str], what: str) -> Any:
    raw = _run_gh(argv)
    try:
        return json.loads(raw or "null")
    except json.JSONDecodeError:
        _fail(f"{what} is not JSON")


def _file_names(doc: Any, what: str) -> list[str]:
    files = doc.get("files") if isinstance(doc, dict) else None
    if not isinstance(files, list):
        _fail(f"{what} carries no file list")
    return [str(f.get("filename") or "") for f in files if isinstance(f, dict)]


def _merge_files(
    repo: str, doc: dict[str, Any], head: str, commits: list[dict[str, Any]]
) -> dict[str, dict[str, list[str]]]:
    """File evidence for each merge above the cycle commit (REST).

    ``changed`` is the merge against its first parent (``commits/{sha}``). For a merge
    from the base, ``base_changed`` is what the base changed since the merge base
    (``compare/{first}...{second}``); a join merge needs none (protocol bounds it by
    its side line). Empty when no merge sits on top."""
    plan = _base_merge_plan(str(doc["commit_sha"]), head, commits, str(doc["head_before"])) or []
    parents_of = {str(c.get("sha") or ""): c.get("parents") or [] for c in commits}
    out: dict[str, dict[str, list[str]]] = {}
    for entry in plan:
        sha = entry["sha"]
        merge = _gh_json(["gh", "api", f"repos/{repo}/commits/{sha}"], f"commit {sha[:12]}")
        record = {"changed": _file_names(merge, f"commit {sha[:12]}")}
        if entry["kind"] == "base":
            parents = [str(p.get("sha") if isinstance(p, dict) else p) for p in parents_of[sha]]
            compare = _gh_json(
                ["gh", "api", f"repos/{repo}/compare/{parents[0]}...{parents[1]}"],
                f"compare {parents[0][:12]}...{parents[1][:12]}",
            )
            record["base_changed"] = _file_names(compare, "base compare")
        out[sha] = record
    return out


def _fixed_threads(pr: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        th for th in pr.get("threads") or [] if str(th.get("disposition") or "").lower() == "fixed"
    ]


def _load_push_receipts(
    repo: str, prs: list[dict[str, Any]], paths: list[Path]
) -> dict[int, dict[str, Any]]:
    """Read the push receipts and match them to the ledger. No network."""
    receipts: dict[int, dict[str, Any]] = {}
    for path in paths:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            _fail(f"cannot read push receipt {path}: {exc}")
        errors = _validate_cycle_receipt(doc)
        if errors:
            _fail(f"push receipt {path}: " + "; ".join(errors))
        if str(doc["repo"]) != repo:
            _fail(f"push receipt {path} names {doc['repo']}, not --repo {repo}")
        number = int(doc["pr"])
        if number in receipts:
            _fail(f"two push receipts for PR #{number}")
        receipts[number] = doc
    ledger = {int(pr["number"]): pr for pr in prs}
    for number in receipts:
        if number not in ledger:
            _fail(f"push receipt for PR #{number}, which is not in the ledger")
    return receipts


def _require_fixed_coverage(
    prs: list[dict[str, Any]],
    receipts: dict[int, dict[str, Any]],
    *,
    commit: str,
    summary_only: bool,
) -> None:
    """A run that claims a remediation commit posts only on that commit's receipt.

    When the ledger names a commit (`commit` set), every PR answering threads `fixed`
    needs a receipt whose `commit_sha` is that commit. Whenever a receipt is given,
    every `fixed` thread must name a finding the receipt's commit fixed. A ledger that
    claims no commit (`commit: none`) posts no `Fixed in` for this cycle."""
    if summary_only:
        return
    claimed = commit.strip().lower() not in {"", "none"}
    for pr in prs:
        number = int(pr["number"])
        fixed = _fixed_threads(pr)
        if not fixed:
            continue
        doc = receipts.get(number)
        if doc is None:
            if claimed:
                _fail(
                    f"PR #{number} answers threads `fixed` for commit {commit} but no "
                    "--push-receipt names it: run publish_cycle.py, authorize-release and "
                    "its publish command first"
                )
            continue
        if claimed and not str(doc["commit_sha"]).startswith(commit.strip().lower()):
            _fail(
                f"ledger commit {commit} is not the published commit "
                f"{str(doc['commit_sha'])[:12]} of PR #{number}'s receipt"
            )
        fix_ids = {str(x) for x in doc.get("fix_ids") or []}
        for th in fixed:
            finding = str(th.get("finding") or "")
            if finding not in fix_ids:
                _fail(
                    f"PR #{number} thread {_th_label(th)} is answered `fixed` for finding "
                    f"{finding or '<none>'!r}, which the published commit did not fix "
                    f"(receipt fix_ids {sorted(fix_ids)})"
                )


def _require_push_landed(repo: str, receipts: dict[int, dict[str, Any]]) -> None:
    """Gate E on the live PR: the one push landed and no second commit followed."""
    for number, doc in receipts.items():
        live = _live_pr(repo, number)
        head = str((live.get("head") or {}).get("sha") or "")
        commits = _pr_commits(repo, number)
        errors = _validate_cycle_publish(
            doc,
            live_head=head,
            pr_commits=commits,
            merge_files=_merge_files(repo, doc, head, commits),
        )
        if errors:
            _fail(f"PR #{number}: nothing posted — " + "; ".join(errors))
        _log(f"PR #{number}: push receipt holds (commit {str(doc['commit_sha'])[:12]})")


def _is_human_decision(th: dict[str, Any]) -> bool:
    ownership = str(th.get("ownership") or th.get("owner") or "").upper()
    return bool(th.get("human_decision")) or ownership == "HUMAN"


def _resolves(th: dict[str, Any]) -> bool:
    """Every replied thread is resolved, a decision thread included, since the
    remediator takes the decision (CANONICAL_LAW §6.2.24). Only a ``deferred`` reply,
    refused under ``--converge``, leaves its thread open."""
    return str(th.get("disposition") or "").lower() != DEFERRED


def _recheck_live(
    repo: str,
    pr: dict[str, Any],
    *,
    ledger_repo: str | None,
) -> str:
    """Re-check repository, pull request, live head, and thread identity."""
    number = int(pr["number"])
    if ledger_repo and ledger_repo != repo:
        _fail(f"ledger repository {ledger_repo} does not match --repo {repo}")
    if pr.get("repo") and str(pr.get("repo")) != repo:
        _fail(f"PR #{number} repository {pr.get('repo')} does not match --repo {repo}")
    live = _live_pr(repo, number)
    live_repo = str((live.get("base") or {}).get("repo", {}).get("full_name") or "")
    if live_repo and live_repo != repo:
        _fail(f"live repository {live_repo} does not match --repo {repo}")
    live_number = live.get("number")
    if live_number is not None and int(live_number) != number:
        _fail(f"live pull request {live_number} does not match #{number}")
    head = str((live.get("head") or {}).get("sha") or "")
    if not head:
        _fail(f"live head missing for {repo}#{number}")
    expected = str(pr.get("head_sha") or pr.get("head") or "")
    if expected and expected != head:
        _fail(f"PR #{number} head {expected} does not match live head {head}")
    for th in pr.get("threads") or []:
        if not str(th.get("disposition") or "").strip():
            _fail(f"PR #{number} thread {_th_label(th)} has no current disposition")
        if th.get("isResolved") is True and str(th.get("disposition") or "").lower() == "fixed":
            continue
    return head


def _decode_paginated(raw: str, label: str) -> list[Any]:
    """Decode one JSON value or the concatenated pages ``gh api --paginate`` emits."""
    text = (raw or "[]").strip() or "[]"
    decoder = json.JSONDecoder()
    rows: list[Any] = []
    index = 0
    try:
        while index < len(text):
            while index < len(text) and text[index].isspace():
                index += 1
            if index >= len(text):
                break
            value, end = decoder.raw_decode(text, index)
            index = end
            if isinstance(value, list):
                rows.extend(value)
            elif isinstance(value, dict):
                nested = value.get("comments") or value.get("nodes")
                if isinstance(nested, list):
                    rows.extend(nested)
                else:
                    rows.append(value)
            else:
                _fail(f"{label} are not a list")
    except json.JSONDecodeError:
        _fail(f"{label} are not JSON")
    return rows


def _index_graphql_comments(
    nodes: list[Any], record: dict[str, Any], index: dict[str, dict[str, Any]]
) -> None:
    for comment in nodes:
        if not isinstance(comment, dict):
            continue
        if comment.get("databaseId") is not None:
            index[str(comment["databaseId"])] = record
        if comment.get("id"):
            index[str(comment["id"])] = record


def _index_graphql_threads(repo: str, number: int, index: dict[str, dict[str, Any]]) -> None:
    """Index GraphQL review-thread node ids and the comments they contain."""
    if "/" not in repo:
        _fail(f"repository {repo} is not owner/name")
    owner, name = repo.split("/", 1)
    cursor: str | None = None
    while True:
        payload = _graphql(
            {
                "query": (
                    "query($owner: String!, $name: String!, $number: Int!, $cursor: String) {"
                    " repository(owner: $owner, name: $name) {"
                    " pullRequest(number: $number) {"
                    " reviewThreads(first: 100, after: $cursor) {"
                    " pageInfo { hasNextPage endCursor }"
                    " nodes { id isResolved comments(first: 100) {"
                    " pageInfo { hasNextPage endCursor }"
                    " nodes { id databaseId } } }"
                    " } } } }"
                ),
                "variables": {
                    "owner": owner,
                    "name": name,
                    "number": number,
                    "cursor": cursor,
                },
            }
        )
        threads = (
            ((payload.get("data") or {}).get("repository") or {}).get("pullRequest") or {}
        ).get("reviewThreads") or {}
        for node in threads.get("nodes") or []:
            if not isinstance(node, dict) or not node.get("id"):
                continue
            record = {
                "id": node.get("id"),
                "node_id": node.get("id"),
                "resolved": node.get("isResolved"),
            }
            index[str(node["id"])] = record
            comments = node.get("comments") or {}
            _index_graphql_comments(comments.get("nodes") or [], record, index)
            comment_info = comments.get("pageInfo") or {}
            comment_cursor = str(comment_info.get("endCursor") or "") or None
            while comment_info.get("hasNextPage") and comment_cursor:
                more = _graphql(
                    {
                        "query": (
                            "query($id: ID!, $cursor: String) {"
                            " node(id: $id) { ... on PullRequestReviewThread {"
                            " comments(first: 100, after: $cursor) {"
                            " pageInfo { hasNextPage endCursor }"
                            " nodes { id databaseId } } } } }"
                        ),
                        "variables": {"id": node["id"], "cursor": comment_cursor},
                    }
                )
                comments = ((more.get("data") or {}).get("node") or {}).get("comments") or {}
                _index_graphql_comments(comments.get("nodes") or [], record, index)
                comment_info = comments.get("pageInfo") or {}
                comment_cursor = str(comment_info.get("endCursor") or "") or None
        info = threads.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return
        cursor = str(info.get("endCursor") or "") or None
        if cursor is None:
            return


def _index_rest_resolution(repo: str, number: int, index: dict[str, dict[str, Any]]) -> None:
    """Copy REST review-thread resolution onto the live comment records.

    ``ccr/review_threads`` is the REST route that reports ``resolved``. The
    comments route does not, so a post-write read-back cannot observe a failed
    resolve unless this state is attached.
    """
    raw = _run_gh(["gh", "api", f"repos/{repo}/pulls/{number}/ccr/review_threads", "--paginate"])
    rows = _decode_paginated(raw, f"live review threads for {repo}#{number}")
    for thread in rows:
        if not isinstance(thread, dict):
            continue
        resolved = thread.get("resolved") is True
        for comment_id in thread.get("comment_ids") or []:
            row = index.get(str(comment_id))
            if isinstance(row, dict):
                row["resolved"] = resolved


def _live_thread_index(repo: str, number: int) -> dict[str, dict[str, Any]]:
    """Index live review comments by REST id, comment node id, and GraphQL thread id."""
    raw = _run_gh(["gh", "api", f"repos/{repo}/pulls/{number}/comments", "--paginate"])
    rows = _decode_paginated(raw, f"live threads for {repo}#{number}")
    index: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("id") is not None:
            index[str(row["id"])] = row
        if row.get("node_id"):
            index[str(row["node_id"])] = row
    if _rest_only():
        _index_rest_resolution(repo, number, index)
    else:
        _index_graphql_threads(repo, number, index)
    return index


def _match_live_thread(th: dict[str, Any], index: dict[str, dict[str, Any]]) -> dict[str, Any]:
    keys = [
        str(th.get(key)) for key in ("comment_id", "thread_id") if th.get(key) not in (None, "")
    ]
    if not keys:
        _fail(f"thread {_th_label(th)} has no identity to match on the live pull request")
    for key in keys:
        if key in index:
            return index[key]
    _fail(f"thread {_th_label(th)} is not present on the live pull request")


def _assert_live_threads(
    repo: str,
    pr: dict[str, Any],
    *,
    after_write: bool = False,
) -> None:
    """Confirm each ledger thread still exists, and read resolution back after a write."""
    number = int(pr["number"])
    index = _live_thread_index(repo, number)
    for th in pr.get("threads") or []:
        live = _match_live_thread(th, index)
        if after_write and _resolves(th):
            if live.get("resolved") is not True:
                _fail(f"PR #{number} thread {_th_label(th)} is still unresolved after the write")


def _read_back(
    repo: str,
    number: int,
    expected_head: str,
    pr: dict[str, Any] | None = None,
) -> None:
    live = _live_pr(repo, number)
    head = str((live.get("head") or {}).get("sha") or "")
    if head and expected_head and head != expected_head:
        _fail(f"PR #{number} head moved during reply ({expected_head} -> {head})")
    if pr is not None:
        _assert_live_threads(repo, pr, after_write=True)


def _load_input(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        _fail(f"invalid --input {path}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("prs"), list):
        _fail("--input must be a JSON object with a prs array")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--input", required=True, type=Path, help="JSON thread ledger")
    parser.add_argument(
        "--with-summary",
        action="store_true",
        help="operator only, outside Converge: also post the per-PR batch summary comment "
        "(off by default: thread replies are the run's only GitHub output)",
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="operator only, outside Converge: post batch summaries only (threads already replied)",
    )
    parser.add_argument(
        "--no-summary",
        action="store_true",
        help="the default since 6.2.0 (kept so older invocations still run): no summary",
    )
    parser.add_argument(
        "--repo-path",
        type=Path,
        default=Path.cwd(),
        help="checkout whose origin refs judge cited commits (default: current directory)",
    )
    parser.add_argument(
        "--evidence-ref",
        action="append",
        default=[],
        dest="evidence_refs",
        help="a ref vouching for citations; it must itself be served by origin (repeatable)",
    )
    parser.add_argument(
        "--push-receipt",
        action="append",
        default=[],
        type=Path,
        dest="push_receipts",
        help=".l9/pr/cycle-{pr}.json from publish_cycle.py; required for `fixed` replies "
        "(repeatable, one per PR)",
    )
    parser.add_argument(
        "--converge",
        action="store_true",
        help="Converge: refuse `deferred`; every thread is replied to and resolved "
        "(CANONICAL_LAW §6.2.24)",
    )
    args = parser.parse_args(argv)
    if args.converge and (args.with_summary or args.summary_only):
        _fail(
            "--converge posts thread replies and resolutions only: no summary or other PR "
            "comment (l9-pr-remediation 6.2.0, converge-laws law 14)"
        )
    # No summary unless an operator asks for one explicitly.
    no_summary = args.no_summary or not (args.with_summary or args.summary_only)

    rest = _rest_only()
    _log(f"transport: {'REST (ccr routes)' if rest else 'GraphQL (batched)'}")

    data = _load_input(args.input)
    prs: list[dict[str, Any]] = data["prs"]
    _require_inspected(prs, summary_only=args.summary_only, converge=args.converge)
    cycle = int(data.get("cycle") or 1)
    commit = str(data.get("commit") or "none")
    verify = str(data.get("local_verify") or "Unknown")
    receipts = _load_push_receipts(args.repo, prs, list(args.push_receipts))
    commit_by_pr = {number: str(doc["commit_sha"]) for number, doc in receipts.items()}
    _require_published_citations(
        _outgoing_texts(
            prs,
            summary_only=args.summary_only,
            no_summary=no_summary,
            cycle=cycle,
            commit=commit,
            verify=verify,
            commit_by_pr=commit_by_pr,
        ),
        args.repo_path,
        args.evidence_refs,
    )
    _require_fixed_coverage(prs, receipts, commit=commit, summary_only=args.summary_only)
    _require_push_landed(args.repo, receipts)

    gh_calls = 0
    replied = 0
    resolved = 0
    summaries = 0

    for pr in prs:
        number = int(pr["number"])
        threads = list(pr.get("threads") or [])
        live_head = _recheck_live(args.repo, pr, ledger_repo=str(data.get("repo") or "") or None)
        if threads:
            _assert_live_threads(args.repo, pr)
        _log(f"PR #{number}: {len(threads)} thread(s)")

        resolvable = [th for th in threads if _resolves(th)]
        if not args.summary_only and threads:
            if rest:
                # No batch form on the REST routes: one call per thread, and
                # reply before resolve so a resolve failure never strands a
                # thread silently closed with no reply on it.
                _log(f"PR #{number}: reply via REST ({len(threads)})")
                gh_calls += _reply_rest(args.repo, number, threads)
                replied += len(threads)
                _log(f"PR #{number}: resolve via REST ({len(resolvable)})")
                gh_calls += _resolve_rest(args.repo, number, resolvable)
                resolved += len(resolvable)
            else:
                for i, chunk in enumerate(_chunks(threads, CHUNK_SIZE), start=1):
                    _log(f"PR #{number}: reply chunk {i} ({len(chunk)})")
                    _reply_chunk(chunk)
                    gh_calls += 1
                    replied += len(chunk)
                for i, chunk in enumerate(_chunks(resolvable, CHUNK_SIZE), start=1):
                    _log(f"PR #{number}: resolve chunk {i} ({len(chunk)})")
                    _resolve_chunk(chunk)
                    gh_calls += 1
                    resolved += len(chunk)
            _read_back(args.repo, number, live_head, pr)

        if not no_summary:
            _log(f"PR #{number}: posting batch summary")
            resolved_for_summary: int | None = None if args.summary_only else len(threads)
            _post_summary(
                args.repo,
                number,
                _summary_markdown(
                    pr,
                    cycle=cycle,
                    commit=commit_by_pr.get(number, commit),
                    verify=verify,
                    threads_resolved=resolved_for_summary,
                ),
            )
            gh_calls += 1
            summaries += 1

    _log(
        f"done transport={'rest' if rest else 'graphql'} replied={replied} "
        f"resolved={resolved} summaries={summaries} gh_calls={gh_calls} "
        f"timeout={GH_TIMEOUT_SEC}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
