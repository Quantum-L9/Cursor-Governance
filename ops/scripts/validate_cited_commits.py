#!/usr/bin/env python3
"""Fail when a document cites a commit of this repository that origin does not carry.

Program Execution workers cited container-local SHAs as evidence: commits that
existed only in the worker's clone and never reached the remote, so nobody else
could check them. This validator makes that visible.

For every 7-40 hex token in the named files:

* the token is resolved as an object-id prefix against the repository's object
  database (``git rev-parse --disambiguate``), never as a branch or tag name; an
  abbreviated SHA is resolved to full;
* a token that is not a commit object (other hex, a tree or blob id, an object
  this clone does not have) is skipped and never fails the run;
* a commit must be reachable from some ``refs/remotes/origin/*`` ref, or from
  an evidence ref named with ``--evidence-ref``;
* a line that says ``container-local`` declares its commits unpublished on
  purpose, and they are not checked;
* a short SHA that names more than one commit cannot be judged, so it is
  reported (status ``ambiguous``) rather than guessed.

Validation is observational and fails closed (``l9.contract/validation-and-
correctness@1``): an unreadable file, a path that is not a git repository, an
evidence ref that does not resolve, or a repository with no origin ref and no
evidence ref leaves reachability unresolved, and the run exits 2 instead of 0.

Live origin (``--live-origin``, and always for the reply posters): reachability is
judged against what origin advertises now (``git ls-remote origin``), never against a
local ref name. A commit counts as published only when it is, or is an ancestor of, a
tip origin currently serves; local refs are used only to walk ancestry, so a local
branch, ``HEAD`` or a hand-made ``refs/remotes/origin/*`` or ``refs/l9/evidence/*`` ref
publishes nothing. An ``--evidence-ref`` must itself pass that test, or the run is
unresolved (exit 2). An unreachable or empty origin is unresolved too.

Sources: positional files, ``--body-file`` (a draft text such as a review reply, repeatable)
and ``--stdin``. At least one is required. ``scan_texts`` is the in-process form that
``skills/l9-pr-remediation/scripts/reply_threads.py`` calls before it posts a reply (#1473).

Exit codes: 0 every cited commit is reachable, 1 at least one finding,
2 the run could not be evaluated.

Limit: a commit this clone does not hold is an unknown object, and is skipped.
The check proves "cited and present here, but not on origin"; it cannot see a
commit that exists only in some other container.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

#: A hex run of 7-40 characters that is not part of a longer word. The
#: boundaries keep 64-hex digests and identifiers such as ``abc1234_x`` out.
TOKEN = re.compile(r"(?<![0-9A-Za-z_])[0-9a-fA-F]{7,40}(?![0-9A-Za-z_])")
CONTAINER_LOCAL = re.compile(r"(?<![\w-])container-local(?![\w-])", re.IGNORECASE)
NEGATED_CONTAINER_LOCAL = re.compile(
    r"\b(?:not|non|no|never|isn't|is\s+not)[\s-]+container-local", re.IGNORECASE
)
ORIGIN_PREFIX = "refs/remotes/origin/"


class EvaluationError(Exception):
    """The run cannot reach a verdict (exit 2)."""


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    token: str
    sha: str | None
    status: str  # "unreachable" | "ambiguous"
    detail: str


def _git(repo: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


class Resolver:
    """Resolve tokens to commits and judge their reachability, with caching."""

    def __init__(self, repo: Path, evidence_refs: list[str], *, live_origin: bool = False) -> None:
        probe = _git(repo, "rev-parse", "--git-dir")
        if probe.returncode != 0:
            raise EvaluationError(f"not a git repository: {repo}")
        self.repo = repo
        self._reach: dict[str, bool] = {}
        self.live: frozenset[str] | None = self._live_tips() if live_origin else None
        self.evidence: dict[str, str] = {}
        for ref in evidence_refs:
            out = _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
            if out.returncode != 0 or not out.stdout.strip():
                raise EvaluationError(f"evidence ref does not resolve to a commit: {ref}")
            sha = out.stdout.strip()
            if self.live is not None and not self._served_by_origin(sha):
                raise EvaluationError(
                    f"evidence ref {ref} ({sha}) is not on origin: origin serves no ref "
                    "that is or contains it, so it cannot vouch for a citation"
                )
            self.evidence[ref] = sha
        origin = _git(repo, "for-each-ref", "--format=%(refname)", ORIGIN_PREFIX)
        if origin.returncode != 0:
            raise EvaluationError(f"cannot list origin refs: {origin.stderr.strip()}")
        self.origin_refs = [r for r in origin.stdout.split() if r]
        if self.live is None and not self.origin_refs and not self.evidence:
            raise EvaluationError(
                "no refs/remotes/origin/* ref and no --evidence-ref: "
                "reachability cannot be established"
            )
        self._kind: dict[str, tuple[str, list[str]]] = {}
        shallow = _git(repo, "rev-parse", "--is-shallow-repository")
        self.shallow = shallow.stdout.strip() == "true"

    def classify(self, tokens: set[str]) -> None:
        """Fill the cache: token -> (kind, commit shas).

        A token is resolved as an object-id prefix only, never as a refname: a branch or
        tag spelled like a short SHA (``cafe123``) must not stand in for, or hide, the
        object it is not. ``git rev-parse --disambiguate`` lists the objects whose id
        starts with the token and consults no ref.
        """
        for token in sorted(t for t in tokens if t not in self._kind):
            self._kind[token] = self._objects(token)

    def _objects(self, token: str) -> tuple[str, list[str]]:
        out = _git(self.repo, "rev-parse", f"--disambiguate={token}")
        if out.returncode != 0:
            raise EvaluationError(
                f"git rev-parse --disambiguate={token} failed: {out.stderr.strip()}"
            )
        candidates = [c for c in out.stdout.split() if c]
        if not candidates:
            return ("unknown", [])
        check = _git(
            self.repo, "cat-file", "--batch-check", stdin="".join(f"{c}\n" for c in candidates)
        )
        if check.returncode != 0:
            raise EvaluationError(f"git cat-file failed: {check.stderr.strip()}")
        rows = [line.split() for line in check.stdout.split("\n") if line.strip()]
        if len(rows) != len(candidates) or any(len(row) != 3 for row in rows):
            raise EvaluationError(f"git cat-file gave an unexpected answer for {token}")
        commits = sorted(row[0] for row in rows if row[1] == "commit")
        if not commits:
            return ("non-commit", [])
        if len(commits) == 1:
            return ("commit", commits)
        return ("ambiguous", commits)

    def kind(self, token: str) -> tuple[str, list[str]]:
        return self._kind[token]

    def _live_tips(self) -> frozenset[str]:
        """Every object id origin advertises now. Unreadable or empty is unresolved."""
        out = _git(self.repo, "ls-remote", "origin")
        if out.returncode != 0:
            raise EvaluationError(f"cannot list origin's refs: {out.stderr.strip()}")
        tips = frozenset(
            line.split()[0].lower() for line in out.stdout.splitlines() if line.split()
        )
        if not tips:
            raise EvaluationError("origin advertises no refs: reachability cannot be established")
        return tips

    def _served_by_origin(self, sha: str) -> bool:
        """True when ``sha`` is, or is an ancestor of, a tip origin advertises now.

        Ancestry is walked through local refs, but a ref only counts when its tip is one
        origin serves: no local name can make a commit published.
        """
        assert self.live is not None
        if sha in self._reach:
            return self._reach[sha]
        result = sha.lower() in self.live
        if not result:
            out = _git(self.repo, "for-each-ref", f"--contains={sha}", "--format=%(objectname)")
            if out.returncode != 0:
                raise EvaluationError(f"cannot test reachability of {sha}: {out.stderr.strip()}")
            result = any(tip.lower() in self.live for tip in out.stdout.split())
        self._reach[sha] = result
        return result

    def reachable(self, sha: str) -> bool:
        if self.live is not None:
            return self._served_by_origin(sha)
        if sha in self._reach:
            return self._reach[sha]
        result = False
        if self.origin_refs:
            out = _git(
                self.repo,
                "for-each-ref",
                f"--contains={sha}",
                "--count=1",
                "--format=%(refname)",
                ORIGIN_PREFIX,
            )
            if out.returncode != 0:
                raise EvaluationError(f"cannot test reachability of {sha}: {out.stderr.strip()}")
            result = bool(out.stdout.strip())
        for target in self.evidence.values():
            if result:
                break
            out = _git(self.repo, "merge-base", "--is-ancestor", sha, target)
            if out.returncode == 0:
                result = True
            elif out.returncode != 1:
                raise EvaluationError(
                    f"cannot test {sha} against evidence ref: {out.stderr.strip()}"
                )
        self._reach[sha] = result
        return result


def _read(path: Path) -> list[str]:
    """The file's lines, numbered the way an editor and ``grep -n`` number them.

    Split on ``\\n`` only (a trailing ``\\r`` is dropped): ``str.splitlines`` also breaks
    on ``\\f``, ``\\v``, ``\\x1c``-``\\x1e``, NEL and U+2028/9, which would shift every
    later line number.
    """
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise EvaluationError(f"cannot read {path}: {exc}") from exc
    return [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]


def _container_local(text: str) -> bool:
    """True when the line marks its commits container-local, and does not negate it.

    ``NOT container-local``, ``non-container-local`` and ``never container-local``
    state the opposite, so they exempt nothing (fail closed).
    """
    return bool(CONTAINER_LOCAL.search(text)) and not NEGATED_CONTAINER_LOCAL.search(text)


def _lines(text: str) -> list[str]:
    """Split ``text`` exactly as ``_read`` splits a file."""
    return [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]


def cites_candidates(text: str) -> bool:
    """True when ``text`` holds a commit-id-shaped token outside a container-local line.

    A text with none cites no commit, so there is nothing to verify; a caller that
    cannot reach a repository may then proceed. Any candidate must be judged.
    """
    return any(TOKEN.search(line) and not _container_local(line) for line in _lines(text))


def scan(
    files: list[Path], repo: Path, evidence_refs: list[str], *, live_origin: bool = False
) -> tuple[list[Finding], dict[str, int]]:
    documents = [(str(path), _read(path)) for path in files]
    return _scan_documents(documents, repo, evidence_refs, live_origin=live_origin)


def scan_texts(
    texts: list[tuple[str, str]],
    repo: Path,
    evidence_refs: list[str],
    *,
    live_origin: bool = False,
) -> tuple[list[Finding], dict[str, int]]:
    """Judge in-memory texts, each a ``(label, text)`` pair; the label names it in findings."""
    documents = [(label, _lines(text)) for label, text in texts]
    return _scan_documents(documents, repo, evidence_refs, live_origin=live_origin)


def _scan_documents(
    documents: list[tuple[str, list[str]]],
    repo: Path,
    evidence_refs: list[str],
    *,
    live_origin: bool = False,
) -> tuple[list[Finding], dict[str, int]]:
    resolver = Resolver(repo, evidence_refs, live_origin=live_origin)
    occurrences: list[tuple[str, int, str]] = []
    exempt = 0
    for path, lines in documents:
        for number, text in enumerate(lines, start=1):
            tokens = [m.group(0).lower() for m in TOKEN.finditer(text)]
            if not tokens:
                continue
            if _container_local(text):
                exempt += len(tokens)
                continue
            occurrences.extend((path, number, t) for t in tokens)
    resolver.classify({t for _, _, t in occurrences})
    findings: list[Finding] = []
    stats = {
        "files": len(documents),
        "tokens": len(occurrences) + exempt,
        "container_local": exempt,
        "commits": 0,
        "skipped_non_commit": 0,
        "shallow": int(resolver.shallow),
    }
    for path, number, token in occurrences:
        kind, shas = resolver.kind(token)
        if kind == "ambiguous":
            stats["commits"] += 1
            findings.append(
                Finding(
                    path,
                    number,
                    token,
                    None,
                    "ambiguous",
                    f"short sha names {len(shas)} commits: {', '.join(shas)}",
                )
            )
        elif kind == "commit":
            stats["commits"] += 1
            if not resolver.reachable(shas[0]):
                findings.append(
                    Finding(
                        path,
                        number,
                        token,
                        shas[0],
                        "unreachable",
                        "not reachable from any ref origin serves now"
                        if resolver.live is not None
                        else "not reachable from refs/remotes/origin/* or any --evidence-ref",
                    )
                )
        else:
            stats["skipped_non_commit"] += 1
    return findings, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument(
        "--body-file",
        action="append",
        default=[],
        type=Path,
        dest="body_files",
        help="a draft text to check, such as a review reply body (repeatable)",
    )
    parser.add_argument(
        "--stdin", action="store_true", help="also check the text read from standard input"
    )
    parser.add_argument(
        "--live-origin",
        action="store_true",
        help="judge against what origin advertises now (git ls-remote), not local refs",
    )
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--evidence-ref", action="append", default=[], dest="evidence_refs")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.files and not args.body_files and not args.stdin:
        parser.error("name at least one source: FILE, --body-file or --stdin")
    try:
        documents = [(str(path), _read(path)) for path in [*args.files, *args.body_files]]
        if args.stdin:
            try:
                documents.append(("<stdin>", _lines(sys.stdin.read())))
            except (OSError, UnicodeDecodeError) as exc:
                raise EvaluationError(f"cannot read standard input: {exc}") from exc
        findings, stats = _scan_documents(
            documents, args.repo, args.evidence_refs, live_origin=args.live_origin
        )
    except EvaluationError as exc:
        if args.json:
            print(json.dumps({"verdict": "UNRESOLVED", "error": str(exc)}))
        else:
            print(f"UNRESOLVED: {exc}", file=sys.stderr)
        return 2
    verdict = "FAIL" if findings else "PASS"
    if args.json:
        print(
            json.dumps(
                {"verdict": verdict, "stats": stats, "findings": [asdict(f) for f in findings]},
                indent=2,
            )
        )
    else:
        for f in findings:
            print(f"{f.path}:{f.line}: {f.token} ({f.sha or 'ambiguous'}) {f.status}: {f.detail}")
        print(
            f"{verdict}: {stats['commits']} cited commit(s) checked in {stats['files']} file(s); "
            f"{len(findings)} finding(s); "
            f"{stats['container_local']} token(s) marked container-local; "
            f"{stats['skipped_non_commit']} non-commit token(s) skipped"
        )
        if stats["shallow"]:
            print(
                "NOTE: shallow clone; a cited commit outside the fetched history is an "
                "unknown object here and was skipped, not verified"
            )
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
