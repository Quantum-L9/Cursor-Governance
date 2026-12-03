#!/usr/bin/env python3
"""CTO mode — opt-in, session-bound binding of the technical-coordination projection.

Contract: governance/cto-mode/MODE.yaml (`l9.cursor-governance.cto-mode/v1`).
State: <workspace>/.l9/cto-mode/session.json (`l9.cto-mode-session/v1`, gitignored).
Entrypoint: commands/lcto.md. The implementation is ops/autonomy/projection_mode.py.

Commands: on | off | status | child-prompt | launch-spec. launch-spec prints the
create_session arguments and the child's add_repo list (CTO mode only).
Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE, 2 usage, 4 launch refused.

launch-spec takes the child's brief (``--brief <path>``, lane E3). A coding-agent launch is
refused unless the brief is complete: a builder brief carries a ``## PUBLISH`` step naming
``PR_REMEDIATE=0 make pr`` (or ``l9 pr``) and a ``## SPEC`` section that names the CTO's
lane spec (a ``.md`` path, the file the lane's pull request carries beside the code) and
carries at least one non-placeholder list item, an acceptance criterion (decisions
AUDIT-FLOW, SPEC-IN-PR). Anything less is refused ``BRIEF_SPEC_ACCEPTANCE_MISSING``. Who
wrote the criteria is not checked, and a ``## AUDITOR ACCEPTANCE`` list no longer satisfies
it. ``Brief-Kind: auditor`` is exempt; ``Brief-Kind: docs`` is exempt while every write path
named in ``## WRITE PATHS`` is documentation: every path on every line of the section,
whatever the list marker (``-``, ``*``, ``+``, ``1.``), several to a line, and under its
``###`` sub-headings, with none at all refused. The section is every ``## WRITE PATHS``
heading however decorated (``## WRITE PATHS:``, ``## **Write paths**``). On a line with code
spans the spans and the path-shaped bare tokens are paths; on a list item or line without
code spans every word is a path, so an extension-less ``Makefile`` cannot pass as prose. An
absent kind is ``builder`` (fail closed). The brief is judged after argparse's usage errors
and before the stub-revision preflight, so ``--allow-stub-drift`` never overrides a refusal.
An admitted spec carries ``"brief": {"path", "sha256", "kind"}``. ``--role cto`` needs no
brief. The library ``projection_mode.build_launch_spec`` takes no brief.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import posixpath
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from projection_mode import (  # noqa: E402
    ADMITTED,
    REPO,
    ROLE_CTO,
    SESSION_ENVS,
    ContractError,
    ProjectionMode,
    resolve_session_id,
)

#: Exit code of a refused launch (the stub preflight's refusal uses the same code).
BRIEF_REFUSED_EXIT = 4
BRIEF_KINDS = ("builder", "auditor", "docs")
BRIEF_DEFAULT_KIND = "builder"
_KIND_LINE = re.compile(r"^Brief-Kind:[ \t]*(\S*)[ \t]*$", re.M)
_SECTION = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_PLACEHOLDERS = frozenset({"", "-", "tbd", "todo", "none", "n/a"})
#: Acceptance-item classification (E3, review 4765286862 on #1359, audit F-1324-3). Positive
#: rule: an item is a criterion only when it carries no unfinished marker, no deferral phrase,
#: and at least one substantive word once placeholder, deferral and filler words are removed.
#: An unfinished marker anywhere makes the item a placeholder (``TODO: define later``,
#: ``docs/lane.md and TBD``).
_UNFINISHED_MARKER = re.compile(
    r"(?<![a-z0-9])(?:todo|tbd|tbc|tba|fixme|xxx|placeholder|lorem ipsum)(?![a-z0-9])"
)
#: A deferral phrase: the criterion is promised, not stated (``define acceptance later``,
#: ``to be defined``, ``fill in later``).
_DEFERRAL_PHRASE = re.compile(
    r"\b(?:define[ds]?|decide[ds]?|fill(?:ed)?(?: in)?|add(?:ed)?|write|written|specif(?:y|ied))"
    r" (?:[a-z0-9/._-]+ ){0,3}?(?:later|eventually|soon)\b"
    r"|\bto be (?:defined|determined|decided|confirmed|written|added|announced|specified)\b"
    # "will be added in the next PR", "gets covered later": promised in any tense.
    r"|\b(?:will|shall|would|should|must|to|gets?|got) be (?:added|written|defined|done|covered"
    r"|handled|provided|specified|decided|determined|confirmed|filled|supplied|addressed)\b"
    # "to follow", "follows later"
    r"|\bto follow\b|\bfollows? (?:later|soon|eventually)\b"
    # "in the next PR", "a follow-up PR", "a later commit", "a subsequent change"
    r"|\b(?:next|later|follow-?up|subsequent|future|separate|upcoming|another) (?:pr|prs"
    r"|pull requests?|changes?|commits?|lanes?|rounds?|iterations?|patch(?:es)?|steps?)\b"
)
#: An item that is only a pointer ("see the spec", "refer to the lane doc") states nothing
#: checkable: the pointer and the document words it points at are not substantive.
_POINTER_LEAD = re.compile(r"^(?:see|refer(?:s)? to|ref|cf|per|as per|as in|check|read)\b")
_POINTER_WORDS = frozenset(
    {
        "spec",
        "specs",
        "doc",
        "docs",
        "document",
        "brief",
        "section",
        "file",
        "lane",
        "readme",
        "notes",
        "plan",
        "ticket",
        "issue",
        "pr",
        "link",
        "details",
        "description",
        "refer",
        "ref",
        "cf",
        "per",
        "check",
        "read",
        "see",
    }
)
#: Words that say nothing checkable on their own: placeholders, deferrals and filler. An item
#: made only of these (``n/a for now``, ``none yet``, ``?``) is not a criterion.
_NON_CRITERION_WORDS = frozenset(
    {
        # placeholders
        "n/a",
        "na",
        "none",
        "nothing",
        "nil",
        "null",
        "unknown",
        "pending",
        "wip",
        "tbd",
        "todo",
        "same",
        "etc",
        "misc",
        # deferrals
        "later",
        "yet",
        "now",
        "soon",
        "eventually",
        "someday",
        "afterwards",
        "next",
        "time",
        "future",
        "pass",
        "skip",
        # filler
        "a",
        "an",
        "the",
        "and",
        "or",
        "for",
        "to",
        "of",
        "in",
        "on",
        "at",
        "by",
        "as",
        "is",
        "be",
        "it",
        "this",
        "that",
        "will",
        "with",
        "not",
        "no",
        "some",
        "any",
        "all",
        "here",
        "there",
        "see",
        "below",
        "above",
        "cto",
        "fill",
        "acceptance",
        "criteria",
        "criterion",
        "test",
        "tests",
        "define",
        "defined",
        "add",
        "added",
        "item",
        "items",
    }
)
_WORD = re.compile(r"[a-z0-9][a-z0-9/._:#=-]*")


def _normalize_item(item: str) -> str:
    """Lower-case item text without code-span ticks, emphasis, brackets or a task checkbox."""
    text = re.sub(r"^\[[ xX]?\][ \t]*", "", item.strip())
    text = re.sub(r"[`*_~\[\](){}<>\"']+", " ", text)
    text = " ".join(text.lower().split())
    # "n.a.", "N.A", "n / a" are the same placeholder as "n/a".
    return re.sub(r"(?<![a-z0-9])n[ \t]*[./][ \t]*a(?![a-z0-9])\.?", "n/a", text)


def is_acceptance_criterion(item: str) -> bool:
    """True when a ``## SPEC`` list item states something checkable (see the rule above)."""
    text = _normalize_item(item)
    if _UNFINISHED_MARKER.search(text) or _DEFERRAL_PHRASE.search(text):
        return False
    words = [word.strip(".,:;!?-") for word in _WORD.findall(text)]
    ignored = _NON_CRITERION_WORDS | (_POINTER_WORDS if _POINTER_LEAD.match(text) else frozenset())
    return any(word and word not in ignored for word in words)


_PUBLISH_STEP = re.compile(r"PR_REMEDIATE=0[ \t]+(?:make|l9)[ \t]+pr\b")
#: A Markdown list marker: ``-``, ``*``, ``+`` or an ordered ``1.`` / ``1)``.
_LIST_MARKER = re.compile(r"^(?:[-*+]|\d+[.)])(?:[ \t]+|$)")
_CODE_SPAN = re.compile(r"`([^`]*)`")
#: A bare token is a path when it has a directory separator or a file extension.
_PATH_SHAPE = re.compile(r"/|\.[A-Za-z0-9]+$")


def _sections(text: str) -> dict[str, list[str]]:
    """Body lines of each ``## <NAME>`` section, keyed by the upper-cased name."""
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        heading = _SECTION.match(line)
        if heading:
            current = sections.setdefault(heading.group(1).strip().upper(), [])
        elif line.startswith("#"):
            current = None
        elif current is not None:
            current.append(line)
    return sections


def _heading_name(heading: str) -> str:
    """A heading's words, upper-cased, without decoration: ``**Write paths:**`` is WRITE PATHS."""
    return " ".join(re.sub(r"[^A-Za-z0-9]+", " ", heading).split()).upper()


def _section_with_subsections(text: str, name: str) -> list[str]:
    """Every line of every ``## <name>`` section, ``###``-and-deeper sub-headings included."""
    lines: list[str] = []
    inside = False
    for line in text.splitlines():
        heading = _SECTION.match(line)
        if heading:
            inside = _heading_name(heading.group(1)) == name
        elif re.match(r"^#(?:[ \t]|$)", line):
            inside = False
        elif inside:
            lines.append(line)
    return lines


def _write_paths(lines: list[str]) -> list[str]:
    """Every path named on the lines, fail closed.

    Any list marker is accepted and a line may name several paths, so a code path cannot hide
    beside a documentation path, behind a ``*`` or numbered marker, or under a sub-heading. A
    line that quotes its paths in code spans may carry prose around them, and only its
    path-shaped bare tokens (a ``/`` or an extension) are paths besides the spans. A line with no
    code span carries paths only, so every word on it is a path: an extension-less file such as
    ``Makefile`` is judged, never mistaken for prose. Sub-heading text is a label, so only its
    code spans and path-shaped tokens are paths.
    """
    paths: list[str] = []
    for line in lines:
        stripped = line.strip()
        is_heading = stripped.startswith("#")
        stripped = _LIST_MARKER.sub("", stripped.lstrip("#").strip(), count=1)
        spans = [span.strip() for span in _CODE_SPAN.findall(stripped) if span.strip()]
        paths.extend(spans)
        every_word = not spans and not is_heading
        for token in _CODE_SPAN.sub(" ", stripped).split():
            token = token.strip("([{\"'").rstrip(".,;:)]}\"'")
            if token and (every_word or _PATH_SHAPE.search(token)):
                paths.append(token)
    return paths


def _items(lines: list[str]) -> list[str]:
    """The text of each ``-`` list item, stripped of the marker and of code backticks."""
    items = []
    for line in lines:
        stripped = line.strip()
        if stripped == "-" or stripped.startswith("- "):
            items.append(stripped[1:].strip().strip("`").strip())
    return items


def _spec_acceptance(lines: list[str]) -> tuple[list[str], list[str]]:
    """(spec ``.md`` paths, acceptance criteria) named in a ``## SPEC`` section.

    A list item that only names the spec path is the path, not a criterion. Any other item is a
    criterion only when ``is_acceptance_criterion`` holds: no unfinished marker (TODO, TBD,
    FIXME, ...), no deferral phrase in any wording (``define ... later``, ``to be defined``,
    ``will be added in the next PR``, ``to follow``) and at least one substantive word once
    placeholder (``n/a`` in any spelling), deferral, filler and, for a bare pointer
    (``see the spec``), pointer words are removed, so ``?``, ``n.a.`` and ``none yet`` are not
    criteria. This is a guardrail against empty or template briefs, not a proof of acceptance.
    """
    specs = [path for path in _write_paths(lines) if path.lower().endswith(".md")]
    criteria: list[str] = []
    for line in lines:
        stripped = line.strip()
        marker = _LIST_MARKER.match(stripped)
        if not marker:
            continue
        item = stripped[marker.end() :].strip()
        bare = item.strip("`").strip()
        if bare.lower() in _PLACEHOLDERS or bare in specs:
            continue
        if not is_acceptance_criterion(item):
            continue
        criteria.append(item)
    return specs, criteria


def _is_documentation(path: str) -> bool:
    normalized = posixpath.normpath(path.strip())
    if normalized.startswith("../") or normalized == ".." or normalized.startswith("/"):
        return False
    return normalized == "docs" or normalized.startswith("docs/") or normalized.endswith(".md")


def judge_brief(text: str) -> tuple[str | None, str]:
    """(refusal reason or None, kind) for a launch brief's text."""
    kinds: list[str] = []
    for raw in _KIND_LINE.findall(text):
        kind_name = raw.strip().lower()
        if kind_name not in kinds:
            kinds.append(kind_name)
    if len(kinds) > 1:
        return "BRIEF_KIND_CONTRADICTORY", kinds[0]
    kind = kinds[0] if kinds else BRIEF_DEFAULT_KIND
    if kind not in BRIEF_KINDS:
        return "BRIEF_KIND_UNKNOWN", kind
    sections = _sections(text)
    if kind == "auditor":
        return None, kind
    if kind == "docs":
        paths = _write_paths(_section_with_subsections(text, "WRITE PATHS"))
        if not paths or not all(_is_documentation(path) for path in paths):
            return "BRIEF_DOCS_KIND_WRITES_CODE", kind
        return None, kind
    specs, criteria = _spec_acceptance(_section_with_subsections(text, "SPEC"))
    if not specs or not criteria:
        return "BRIEF_SPEC_ACCEPTANCE_MISSING", kind
    if not _PUBLISH_STEP.search("\n".join(sections.get("PUBLISH", []))):
        return "BRIEF_PUBLISH_STEP_MISSING", kind
    return None, kind


def _refuse(reason: str) -> int:
    print(json.dumps({"mode": "REFUSED", "reason": reason}, sort_keys=True))
    return BRIEF_REFUSED_EXIT


@dataclass(frozen=True)
class CtoMode(ProjectionMode):
    """CTO mode: ``ProjectionMode("cto")`` whose launch-spec judges the child's brief (E3)."""

    def _parser(self) -> argparse.ArgumentParser:
        parser = super()._parser()
        parser.add_argument(
            "--brief",
            type=Path,
            help=(
                "launch-spec: the child's brief (Markdown). A coding-agent launch needs a complete "
                "one: Brief-Kind builder (the default) carries a ## PUBLISH step with "
                "PR_REMEDIATE=0 make pr and a ## SPEC naming the lane spec (.md) with at least one "
                "acceptance criterion; auditor is exempt; docs writes docs only"
            ),
        )
        return parser

    def _print_launch_spec(self, parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
        # Usage errors first (exit 2), exactly as the delegated handler reports them.
        if not args.cto_session or not args.cto_session.strip():
            parser.error("launch-spec requires --cto-session")
        if not args.lane_repo:
            parser.error("launch-spec requires at least one --lane-repo")
        if not args.model or not args.model.strip():
            parser.error("launch-spec requires --model")
        record: dict[str, Any] | None = None
        if args.role != ROLE_CTO:
            if args.brief is None:
                return _refuse("BRIEF_REQUIRED")
            try:
                raw = args.brief.read_bytes()
                text = raw.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                return _refuse("BRIEF_UNREADABLE")
            reason, kind = judge_brief(text)
            if reason:
                return _refuse(reason)
            record = {
                "path": str(args.brief),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "kind": kind,
            }
        if record is None:
            return super()._print_launch_spec(parser, args)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = super()._print_launch_spec(parser, args)
        printed = out.getvalue()
        if code != 0:
            sys.stdout.write(printed)
            return code
        spec = json.loads(printed)
        spec["brief"] = record
        print(json.dumps(spec, indent=2, sort_keys=True))
        return 0


MODE = CtoMode("cto")
MODE_CONTRACT = MODE.contract
STATE_REL = MODE.state_rel
load_contract = MODE.load_contract
evaluate = MODE.evaluate
request = MODE.request
release = MODE.release
state_path = MODE.state_path
main = MODE.main

__all__ = [
    "ADMITTED",
    "BRIEF_KINDS",
    "BRIEF_REFUSED_EXIT",
    "MODE",
    "MODE_CONTRACT",
    "REPO",
    "SESSION_ENVS",
    "STATE_REL",
    "ContractError",
    "CtoMode",
    "evaluate",
    "judge_brief",
    "load_contract",
    "main",
    "release",
    "request",
    "resolve_session_id",
    "state_path",
]

if __name__ == "__main__":
    sys.exit(main())
