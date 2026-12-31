#!/usr/bin/env python3
"""CTO mode — opt-in, session-bound binding of the technical-coordination projection.

Contract: governance/cto-mode/MODE.yaml (`l9.cursor-governance.cto-mode/v1`).
State: <workspace>/.l9/cto-mode/session.json (`l9.cto-mode-session/v1`, gitignored).
Entrypoint: commands/lcto.md. The implementation is ops/autonomy/projection_mode.py.

Commands: on | off | status | child-prompt | launch-spec | assign-spec. launch-spec prints the
create_session arguments and the child's add_repo list (CTO mode only). assign-spec renders a
CTO ASSIGN for an idle pool session with the brief inline, judged as launch-spec judges it
(item 15) and carries ``brief_delivery`` (B7): a committed, pushed brief is cited by
``path@sha``, anything else travels inline; a container-local path is never what is sent.
launch-spec with ``--brief`` also carries the brief text as ``create_session.prompt`` (the
child's seed prompt, SWARM-LAUNCH), so the CTO passes create_session unchanged. ``--role cto``
takes no brief: its seed prompt is the new CTO's registration command, and the master appends the
assignment to it.
``--mode lcto-pec`` selects /lcto-pec (governance/lcto-pec-mode/MODE.yaml): launch-spec --role cto
renders a sub-CTO from that contract (as many as the master decides, [M-89-A] 2026-12-08)
and refuses a brief or --role coding-agent; on/off/status
also record/remove the sub-CTO receipt under .l9/lcto-pec-mode/. Without the flag every command is
/lcto, byte for byte, except that launch-spec refuses while this session holds that receipt.
Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE, 2 usage, 4 launch refused.

launch-spec takes the child's brief (``--brief <path>``, lane E3). A coding-agent launch is
refused unless the brief is complete: a builder brief carries a ``## PUBLISH`` step naming
``PR_REMEDIATE=1 make pr`` (or ``l9 pr``; ``=0`` or unset is refused) and a ``## SPEC``
section that names the CTO's lane spec (a ``.md`` path, the file the lane's pull request
carries beside the code) and carries at least one non-placeholder list item, an
acceptance criterion (decisions AUDIT-FLOW, SPEC-IN-PR). Anything less is refused
``BRIEF_SPEC_ACCEPTANCE_MISSING``. Who wrote the criteria is not checked, and a
``## AUDITOR ACCEPTANCE`` list no longer satisfies it. ``Brief-Kind: auditor`` is exempt;
``Brief-Kind: docs`` is exempt while every write path named in ``## WRITE PATHS`` is
documentation: every path on every line of the section, whatever the list marker (``-``,
``*``, ``+``, ``1.``), several to a line, and under its ``###`` sub-headings, with none at
all refused. The section is every ``## WRITE PATHS``
heading however decorated (``## WRITE PATHS:``, ``## **Write paths**``). On a line with code
spans the spans and the path-shaped bare tokens are paths; on a list item or line without
code spans every word is a path, so an extension-less ``Makefile`` cannot pass as prose. An
absent kind is ``builder`` (fail closed). The brief is judged after argparse's usage errors
and before the stub-revision preflight, so ``--allow-stub-drift`` never overrides a refusal.
An admitted spec carries ``"brief": {"path", "sha256", "kind"}``. ``--role cto`` needs no
brief. ``--role auditor`` (lane A1) needs a ``Brief-Kind: auditor`` brief and refuses any other
kind ``AUDITOR_ROLE_BRIEF_KIND_MISMATCH``; its prompt is the contract's auditor_system_prompt,
and it carries the audit-verdict grammar exactly as a ``Brief-Kind: auditor`` launch does.
The library ``projection_mode.build_launch_spec`` takes no brief.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import posixpath
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from projection_mode import (  # noqa: E402
    ADMITTED,
    EXIT,
    REPO,
    ROLE_AUDITOR,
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


#: PUBLISH-REMEDIATE-ON (operator rulings M-DIR-CG-61 and M-ANS-CG-63, "I meant 1 for both"):
#: a child publishes with remediation on, explicitly. ``PR_REMEDIATE=1 make pr`` (or
#: ``l9 pr``) is the one accepted step; a PUBLISH section that names ``PR_REMEDIATE=0``
#: (or any value but 1) or leaves it unset is refused ``BRIEF_PUBLISH_STEP_MISSING``.
_PUBLISH_STEP = re.compile(r"(?<![\w=])PR_REMEDIATE=1[ \t]+(?:make|l9)[ \t]+pr\b")
_PUBLISH_REMEDIATE_NOT_ON = re.compile(r"PR_REMEDIATE=(?!1(?!\w))")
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
    publish = "\n".join(sections.get("PUBLISH", []))
    if not _PUBLISH_STEP.search(publish) or _PUBLISH_REMEDIATE_NOT_ON.search(publish):
        return "BRIEF_PUBLISH_STEP_MISSING", kind
    return None, kind


#: B2: the one valid PASS evidence, an ``audit_verdict.py`` comment on the PR at its exact head.
#: Emitted by launch-spec for a ``Brief-Kind: auditor`` launch, in the spec and in the
#: auditor's system prompt. The grammar is ``ops/autonomy/audit_verdict.py``'s.
AUDIT_VERDICT_TEMPLATE = (
    "AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex head sha>\n"
    "\n"
    "Auditor: <your session id>\n"
    "Required CI at <40-hex head sha>: <n>/<m> success\n"
    "Lane spec: <owner>/<repo>:<spec path>@<40-hex commit on origin>\n"
)
# WORKTREE-PER-LANE (2026-12-11): a reused pool session must not carry a previous lane's
# checkout into the next one. The same sentence sits in the contract's child and auditor
# system prompts (governance/cto-mode/MODE.yaml); assign-spec prepends it to every CTO
# ASSIGN, after the ASSIGN line and outside the brief, so the brief's sha256 is unchanged.
LANE_WORKTREE_START = (
    "START EVERY LANE, including one received by CTO ASSIGN, in its own fresh worktree "
    "branched from fetched origin/main via bash "
    '"$HOME/.cursor-governance/ops/scripts/agent_worktree_start.sh" '
    "--agent-id <id> --task-id <lane>, run from the lane repository; never reuse a previous "
    "lane's checkout; when make pr or the L4 check refuses on dirt, commit your own paths, "
    "regenerate generated churn, park your own scratch with "
    '"$HOME/.cursor-governance/.venv/bin/python" '
    '"$HOME/.cursor-governance/ops/scripts/scratch_hold.py", and move your commits to a fresh '
    "worktree by cherry-pick when the dirt is foreign; never stash, reset, delete dirty files "
    "or bypass hooks."
)
AUDIT_VERDICT_INSTRUCTION = (
    "AUDIT VERDICT (B2): post every verdict as one issue comment on the PR, in exactly this "
    "form; the first line names the PR's exact live head, and `Required CI at` is required on "
    "a PASS. A verdict anywhere else (a transcript line, a relay) is not evidence and nothing "
    "merges on it. A pure merge of the base onto a head you passed gets a verdict at the new "
    "head, carried from the audited one. Verify every cross-engine wire claim against the "
    "peer's code at its pinned SHA, never against the CTO's relay or a brief's paraphrase.\n"
    + AUDIT_VERDICT_TEMPLATE
)


def with_audit_verdict(prompt: str) -> str:
    """An auditor launch prompt with the B2 verdict instruction appended, as launch-spec emits."""
    return prompt.rstrip("\n") + "\n" + AUDIT_VERDICT_INSTRUCTION


def auditor_launch_prompt(contract: dict[str, Any], cto_session: str) -> str:
    """The exact ``append_system_prompt`` of ``launch-spec --role auditor`` for ``cto_session``.

    swarm_role_gate.py compares a /lcto-pec sub-CTO's auditor launch with it byte for byte.
    """
    from projection_mode import render_auditor_prompt  # noqa: PLC0415

    return with_audit_verdict(render_auditor_prompt(contract, cto_session))


def launch_caller_session() -> str:
    """The cross-session id of the session running launch-spec, or "" when the host does
    not name one (PROTO-NEST). create_session makes the caller the child's parent."""
    from session_role import remote_session_id  # noqa: PLC0415 - session_role imports this

    return remote_session_id()


def _attach_launch_record(
    spec: dict[str, Any], args: argparse.Namespace, brief: str, kind: str
) -> str | None:
    """CG#1623: render the auditor's complete seed with its launch record; or why not.

    The caller must be in CTO mode (``session_role.cto_session_mode``: a role record ``cto``
    or this session's /lcto marker in the workspace). The record binds the seed body, lane,
    Lane-PR and parent, and names the commissioning event the child re-reads from the server.
    """
    import secrets  # noqa: PLC0415

    import session_role  # noqa: PLC0415 - session_role imports this module

    if kind != "auditor":
        return "LAUNCH_RECORD_NEEDS_AUDITOR_BRIEF"
    workspace = Path(args.workspace).resolve()
    if session_role.cto_session_mode(args.session_id, workspace) is None:
        return "LAUNCH_RECORD_CALLER_NOT_CTO"
    event = str(args.commission_event).strip()
    if not re.fullmatch(r"[0-9a-fA-F-]{8,64}", event):
        return "LAUNCH_RECORD_COMMISSION_EVENT_MALFORMED"
    lane_pr = session_role._LANE_PR.search(brief)
    if lane_pr is None:
        return "LAUNCH_RECORD_LANE_PR_MISSING"
    lane = (getattr(args, "launch_lane", None) or "").strip() or Path(args.brief).stem
    if not re.fullmatch(r"[A-Za-z0-9._-]+", lane):
        return "LAUNCH_RECORD_LANE_MALFORMED"
    # AUD-SUCC-COMMISSION-WIRE: a CTO a master launched names its master's operator-typed
    # /lcto event; the chain's first hop (the master) comes from this session's own
    # register-cto --reports-to record, never from an argument.
    delegation = None
    upstream = (getattr(args, "delegation_event", None) or "").strip()
    if upstream:
        if not re.fullmatch(r"[0-9a-fA-F-]{8,64}", upstream):
            return "LAUNCH_RECORD_DELEGATION_EVENT_MALFORMED"
        adoption = (getattr(args, "adoption_event", None) or "").strip() or None
        if adoption is not None and not re.fullmatch(r"[0-9a-fA-F-]{8,64}", adoption):
            return "LAUNCH_RECORD_ADOPTION_EVENT_MALFORMED"
        try:
            delegation = session_role.launch_delegation(
                upstream, session_id=args.session_id, adoption_event=adoption
            )
        except ValueError as error:
            if str(error).startswith("ADOPTION_NOT_REPARENTED"):
                return "LAUNCH_RECORD_ADOPTION_NOT_REPARENTED"
            return "LAUNCH_RECORD_DELEGATION_CALLER_NOT_REPORTING_CTO"
    verdict = AUDIT_VERDICT_INSTRUCTION.rstrip("\n")
    # The auditor's hooks bind it to the campaign exactly as a builder's do (seam S1).
    line = campaign_binding(workspace, brief)[1]["line"]
    head = f"CTO ASSIGN {lane}\n\n" + (f"{line}\n\n" if line else "")
    body = f"{head}{brief.rstrip()}\n\n{verdict}"
    launch = session_role.build_launch_record(
        cto_session=args.cto_session.strip(),
        lane=lane,
        lane_pr=lane_pr.group("pr"),
        body=body,
        commission_event=event,
        nonce=secrets.token_hex(16),
        delegation=delegation,
    )
    session = spec.setdefault("create_session", {})
    session["prompt"] = body + "\n" + session_role.encode_launch_record(launch)
    spec["launch_record"] = launch
    return None


#: SWARM-LAUNCH (FACTORY-RELIABILITY-01): a brief refusal names the form that clears it, so a
#: CTO fixes the brief in one pass instead of reading judge_brief.
REFUSAL_EXPECTED = {
    "BRIEF_SPEC_ACCEPTANCE_MISSING": (
        "a '## SPEC' section naming the lane spec as a .md path, e.g. 'Spec file: "
        "docs/campaigns/<campaign>/lanes/<LANE>.md', and at least one '- ' list item that "
        "is a concrete acceptance criterion (no TODO/TBD/n/a/deferral)"
    ),
    "BRIEF_PUBLISH_STEP_MISSING": (
        "a '## PUBLISH' section naming 'PR_REMEDIATE=1 make pr' (or 'PR_REMEDIATE=1 l9 pr'), "
        "with no PR_REMEDIATE=0 or other value"
    ),
    "BRIEF_CAMPAIGN_MISMATCH": (
        "the brief's 'Campaign: <id>' line naming this workspace's campaign "
        "(.l9/cto-mode/campaign.json), or no Campaign line at all: the launch adds it"
    ),
    "BRIEF_CAMPAIGN_AMBIGUOUS": (
        "at most one 'Campaign: <id>' line in the brief's head, with an id of letters, "
        "digits, '.', '_' and '-'"
    ),
    "WORKSPACE_CAMPAIGN_ID_UNUSABLE": (
        "a campaign id of letters, digits, '.', '_' and '-' in .l9/cto-mode/campaign.json; "
        "a child cannot be bound to any other form"
    ),
}


def _refuse(reason: str) -> int:
    verdict = {"mode": "REFUSED", "reason": reason}
    if reason in REFUSAL_EXPECTED:
        verdict["expected"] = REFUSAL_EXPECTED[reason]
    print(json.dumps(verdict, sort_keys=True))
    return BRIEF_REFUSED_EXIT


# --- campaign binding of a launch or ASSIGN (L9-STATE-CAMPAIGN-CONTINUITY-01, seam S1) ------
# A child's session hooks bind it to a campaign only from an explicit ``Campaign: <id>`` line
# in the head of the prompt its launch or ASSIGN delivers (ops/autonomy/session_state.py
# ``binding_of``). A CTO's workspace knows its campaign, so the producer states it: the line
# is added outside the brief (the brief's sha256 is unchanged), and a brief that names a
# different campaign, or more than one, is refused instead of launched.

CAMPAIGN_FILE_REL = Path(".l9") / "cto-mode" / "campaign.json"


def workspace_campaign(workspace: Path) -> str | None:
    """The campaign id of the CTO ledger in ``workspace``, or None when it holds none."""
    try:
        record = json.loads((workspace / CAMPAIGN_FILE_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    name = record.get("campaign") if isinstance(record, dict) else None
    return name if isinstance(name, str) and name.strip() else None


def campaign_binding(workspace: Path, brief: str) -> tuple[str | None, dict[str, Any]]:
    """(refusal reason or None, the spec's ``campaign`` record) for a brief sent from a workspace.

    ``line`` is the ``Campaign: <id>`` line the producer must add, or None when the brief
    already states the workspace's campaign or there is no campaign to state.
    """
    import session_state  # noqa: PLC0415 - the consumer's own parser, so the two cannot drift

    held = workspace_campaign(workspace)
    named, problem = session_state.binding_of(brief)
    stated = (named or {}).get("campaign") or None
    record: dict[str, Any] = {"id": stated or held, "workspace": held, "brief": stated}
    record["line"] = None
    if problem and "campaign" in problem and "no campaign" not in problem:
        return "BRIEF_CAMPAIGN_AMBIGUOUS", record
    if held and stated and stated != held:
        return "BRIEF_CAMPAIGN_MISMATCH", record
    if held and not session_state.valid_campaign_id(held):
        return "WORKSPACE_CAMPAIGN_ID_UNUSABLE", record
    if held and not stated:
        record["line"] = f"Campaign: {held}"
    return None, record


def _campaign_entry(campaign: dict[str, Any]) -> dict[str, Any]:
    """The brief record's ``campaign`` entry; absent when no campaign is stated anywhere, so a
    launch from a workspace with no campaign is exactly what it was."""
    return {"campaign": campaign} if campaign.get("id") else {}


def _seeded_with_brief(spec: dict[str, Any], brief: str) -> dict[str, Any]:
    """SWARM-LAUNCH (FACTORY-RELIABILITY-01): the brief is the child's seed prompt.

    ``create_session.prompt`` is the exact brief text whose sha256 the spec's brief record
    carries, so the CTO passes create_session unchanged and never pastes the brief by hand.
    When the workspace holds a campaign the brief does not state, its ``Campaign: <id>`` line
    comes first, outside the brief (``campaign_binding``; the brief record says so).
    A later, fuller seed (an auditor launch record) replaces it."""
    session = spec.get("create_session")
    if isinstance(session, dict):
        session["prompt"] = brief
    return spec


# --- B7: brief delivery ------------------------------------------------------------------
# A child reads its brief as inline text or at a committed, pushed path. A path that exists
# only in the CTO's container never reaches the child, so it is never what the CTO sends.


def _git_out(cwd: Path, *args: str) -> tuple[int, str]:
    try:
        done = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, check=False, timeout=30
        )
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return done.returncode, done.stdout.strip()


def committed_brief_ref(path: Path) -> str | None:
    """``<path>@<sha>`` when the brief is tracked, clean and its commit is on a remote ref.

    Local git only (no network): a commit contained in a remote-tracking branch has been
    pushed. Anything else is container-local and is delivered inline instead.
    """
    try:
        absolute = path.resolve()
    except OSError:
        return None
    cwd = absolute.parent
    code, top = _git_out(cwd, "rev-parse", "--show-toplevel")
    if code != 0 or not top:
        return None
    rel = absolute.relative_to(Path(top).resolve()).as_posix()
    if _git_out(Path(top), "ls-files", "--error-unmatch", "--", rel)[0] != 0:
        return None
    code, dirty = _git_out(Path(top), "status", "--porcelain", "--", rel)
    if code != 0 or dirty:
        return None
    code, sha = _git_out(Path(top), "log", "-1", "--format=%H", "HEAD", "--", rel)
    if code != 0 or not re.fullmatch(r"[0-9a-f]{40}", sha):
        return None
    code, remotes = _git_out(Path(top), "branch", "-r", "--contains", sha)
    if code != 0 or not remotes:
        return None
    return f"{rel}@{sha}"


def brief_delivery(path: Path, text: str) -> dict[str, Any]:
    """How the brief reaches the child (B7): a committed ref, else the text inline."""
    ref = committed_brief_ref(path)
    if ref is not None:
        return {"mode": "committed", "ref": ref, "container_local_path_sent": False}
    return {"mode": "inline", "text": text, "container_local_path_sent": False}


def assign_spec_main(argv: list[str]) -> int:
    """``assign-spec --session S --brief FILE [--lane L]``: a CTO ASSIGN, brief inline (item 15).

    The brief is judged exactly as launch-spec judges it; the message carries the brief text
    (or its committed ref), never a container-local path (B7).
    """
    parser = argparse.ArgumentParser(prog="cto_mode.py assign-spec")
    parser.add_argument("--session", required=True, help="the idle pool session to assign")
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--lane", default=None, help="lane id named in the ASSIGN line")
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="the CTO workspace whose campaign the ASSIGN states (default: the current directory)",
    )
    args = parser.parse_args(argv)
    if not args.session.strip():
        parser.error("assign-spec requires --session")
    try:
        raw = args.brief.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return _refuse("BRIEF_UNREADABLE")
    reason, kind = judge_brief(text)
    if reason:
        return _refuse(reason)
    refused, campaign = campaign_binding(args.workspace.resolve(), text)
    if refused:
        return _refuse(refused)
    delivery = brief_delivery(args.brief, text)
    lane = (args.lane or "").strip() or args.brief.stem
    stated = f"{campaign['line']}\n\n" if campaign["line"] else ""
    body = (
        delivery["text"]
        if delivery["mode"] == "inline"
        else f"Your brief is committed at {delivery['ref']}; read it at that commit."
    )
    if kind == "auditor":
        body = body.rstrip("\n") + "\n\n" + AUDIT_VERDICT_INSTRUCTION
    spec = {
        "send_message": {
            "session_id": args.session.strip(),
            "message": f"CTO ASSIGN {lane}\n\n{stated}{LANE_WORKTREE_START}\n\n{body}",
        },
        "brief": {
            "path": str(args.brief),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "kind": kind,
            **_campaign_entry(campaign),
        },
        "brief_delivery": {k: v for k, v in delivery.items() if k != "text"},
        "grants_permission": False,
    }
    print(json.dumps(spec, indent=2, sort_keys=True))
    return 0


# --- /lcto-pec mode (governance/lcto-pec-mode/MODE.yaml) -----------------------------------
# A separate option selected only by ``--mode lcto-pec``. Without that flag every command
# behaves exactly as /lcto; the one addition to the default path is the interim worker
# restriction, which refuses a launch only while this session holds a /lcto-pec receipt.

LCTO_PEC = "lcto-pec"
MODE_CHOICES = (LCTO_PEC,)
LCTO_PEC_CONTRACT = REPO / "governance" / "lcto-pec-mode" / "MODE.yaml"
LCTO_PEC_SCHEMA = "l9.cursor-governance.lcto-pec-mode/v1"
LCTO_PEC_STATE_SCHEMA = "l9.lcto-pec-mode-session/v1"
LCTO_PEC_STATE_REL = Path(".l9") / "lcto-pec-mode" / "session.json"
#: [M-89-A] (operator directive "PEC Maximum Velocity", 2026-12-08): how many /lcto-pec
#: sub-CTOs a master launches in a campaign is the master's decision. Not a number.
LCTO_PEC_SUB_CTOS_PER_CAMPAIGN = "decided_by_master"
LCTO_PEC_WORKER_CEILING = 8
LCTO_PEC_WORKER_MODEL = "deepseek-v4-pro[1m]"
LCTO_PEC_RECON_MODEL = "deepseek-flash[1m]"
LCTO_PEC_CREDENTIAL_NAME = "DEEPSEEK_API_KEY"
LCTO_PEC_RUNNER_TARGET = "pec-container"
LCTO_PEC_RUNNER_MAKEFILE = "ops/make/program-execution.mk"
#: The exact entrypoint the sub-CTO prompt names (CTO DIRECTIVE Q11): never a bare
#: ``make pec-container``, which would need a root registration and a law change.
LCTO_PEC_RUNNER_ENTRY = (
    "make -f ops/make/program-execution.mk pec-container CAMPAIGN=<campaign source path> "
    "WS=<target checkout> [WORKERS=<n>] [CONFIG=<path>]"
)
LCTO_PEC_RUNNER_CONFIG = "environment/program-execution/container/pec-container.yaml"
LCTO_PEC_BUDGET_REGISTRY = "environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml"
LCTO_PEC_ENFORCEMENT = "enforced at launch-spec and at swarm_role_gate"
LCTO_PEC_PLACEHOLDER = "{cto_session}"
#: Tokens the rendered sub-CTO prompt must carry: the reporting route, the mode activation,
#: the container runner by make target and config path, the DeepSeek route by credential
#: NAME, the budgets by registry reference, the HX3 exclusions and the merge rule.
LCTO_PEC_PROMPT_REQUIRED = (
    "ROLE: CTO reporting to a master CTO, in /lcto-pec mode",
    "REPORTING (this rule overrides any other reporting instruction you receive)",
    "CTO-STATUS:",
    "CTO-QUESTION:",
    "CTO-BLOCKER:",
    LCTO_PEC_PLACEHOLDER,
    'session_role.py" register-cto --reports-to {cto_session}',
    'cto_mode.py" on --mode lcto-pec',
    "Never address the operator",
    # invariants.cto_upward_send_is_mandatory (operator directive 2026-12-11).
    "UPWARD SEND IS MANDATORY",
    # invariants.memory_hydrate_at_start (operator directive 2026-12-11).
    "MEMORY HYDRATE AT START",
    LCTO_PEC_RUNNER_ENTRY,
    LCTO_PEC_RUNNER_CONFIG,
    "At most 8 workers per container",
    "Never call create_session for a coding agent",
    # PEC-VELOCITY: the work-conserving fill rule and its check-in finding.
    "WORK-CONSERVING",
    'cto_campaign.py" pec-fill --queue',
    "--pec-queue",
    "IDLE_CAPACITY",
    "Refill on each exit, never in waves",
    # PEC MAXIMUM VELOCITY (operator directive ~14:55Z 2026-12-08), verbatim.
    "Idle capacity while eligible work remains queued is an orchestration failure.",
    "PROACTIVE DISPATCH",
    "keep 8/8 containers productive",
    LCTO_PEC_WORKER_MODEL,
    LCTO_PEC_RECON_MODEL,
    "L9_PE_INFERENCE_ROUTE",
    LCTO_PEC_CREDENTIAL_NAME,
    "bound in-process from Infisical",
    LCTO_PEC_BUDGET_REGISTRY,
    "CANONICAL_LAW.md",
    "AGENTS.md",
    "governance/*/MODE.yaml",
    "environment/agents/adapters/manus/",
    "the memory lane",
    "only on a CTO DIRECTIVE from the master",
    "PR_REMEDIATE=0 make pr",
    # PROTO-PERSIST (operator directive 2026-12-08): the persisted protocol rules a to k.
    "READ-ONLY REPOSITORY ACCESS (operator decision 2026-12-08)",
    "ONE AUDITOR PER CTO",
    # Operator 2026-12-31: at most two live auditors.
    "TWO AUDITORS PER CTO",
    "IDLE STAND-DOWN, THEN FRESH RELAUNCH",
    "CL16 (operator decision 2026-12-08)",
    "QUANTUM-L9/.GITHUB MERGES",
    "QUANTUM-L9/.GITHUB QUEUE WITHOUT A NAMED INSTRUCTION",
    "QUANTUM-L9/.GITHUB OWNER-AUTHORIZED PATHS",
    "Continue all independent lanes. Escalate only genuinely material decisions.",
    "REUSE BEFORE LAUNCH",
    "BOUNDED OPERATOR DELEGATION",
    "ACT ON EVERY AUDIT VERDICT",
    "AUDIT HELPERS (operator decision 2026-12-08",
    "FIX-FIRST (operator directive 2026-12-08)",
    "NESTING (PROTO-NEST",
)
#: PEC-VELOCITY: the contract's work_conserving block names the cap's one owner and the
#: check-in finding, so the rule cannot be dropped while the prompt still cites it.
LCTO_PEC_CAP_SOURCE = (
    "environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml "
    "campaign_host.max_concurrent_containers"
)
LCTO_PEC_IDLE_FINDING = "IDLE_CAPACITY"
#: The extension point (consumer_registry.py) of the container runner this mode's workers are.
LCTO_PEC_RUNNER_POINT = "container-runner"
LCTO_PEC_RUNNER_UNAVAILABLE = "LCTO_PEC_RUNNER_UNAVAILABLE"
_SEND_TOOL_NAMES = ("send_message", "SendMessage")
#: A credential VALUE shape (``NAME=value``, a bearer or an ``sk-`` key) never appears in
#: the contract or its rendered prompt; only the credential NAME does.
SECRET_VALUE = re.compile(
    r"(?:DEEPSEEK_API_KEY|ANTHROPIC_AUTH_TOKEN|ANTHROPIC_API_KEY)\s*[:=]\s*\S"
    r"|\bsk-[A-Za-z0-9_-]{8,}|\bBearer\s+[A-Za-z0-9._-]{8,}"
)


def lcto_pec_runner_refusal() -> str | None:
    """Why no /lcto-pec sub-CTO may start here, or None when its container runner is present.

    Asked only before a launch, its prompt or ``on``. Never by ``off``, ``status`` or the worker
    restriction: a missing runner must not widen what a receipt holder may do.
    """
    import consumer_registry  # noqa: PLC0415 - only /lcto-pec asks

    try:
        consumer_registry.provider_path(LCTO_PEC_RUNNER_POINT)
    except consumer_registry.ProviderUnavailable as exc:
        return f"{LCTO_PEC_RUNNER_UNAVAILABLE}: {exc}"
    return None


def load_lcto_pec_contract(path: Path | None = None) -> dict[str, Any]:
    """The /lcto-pec contract, validated fail closed (``ContractError`` on any gap)."""
    import yaml  # noqa: PLC0415  (projection_mode already requires it)

    path = path or LCTO_PEC_CONTRACT
    try:
        raw = path.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw)
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ContractError(f"LCTO_PEC_CONTRACT_UNREADABLE: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != LCTO_PEC_SCHEMA:
        raise ContractError("LCTO_PEC_CONTRACT_SCHEMA_MISMATCH")
    if doc.get("grants_permission") is not False:
        raise ContractError("LCTO_PEC_CONTRACT_GRANTS_PERMISSION")
    activation = doc.get("activation") or {}
    if activation.get("default") is not False or activation.get("always_enabled") is not False:
        raise ContractError("MODE_MUST_BE_OPT_IN")
    workers = doc.get("workers") or {}
    runner = workers.get("runner") or {}
    route = workers.get("inference_route") or {}
    model = workers.get("model") or {}
    launch = doc.get("launch") or {}
    checks = {
        # [M-89-A] (operator, 2026-12-08): how many sub-CTOs is the master's decision; a
        # contract that reinstates a numeric cap is refused.
        "launch.sub_ctos_per_master_campaign": launch.get("sub_ctos_per_master_campaign")
        == LCTO_PEC_SUB_CTOS_PER_CAMPAIGN,
        "launch.launched_by": launch.get("launched_by") == "master_cto",
        "launch.coding_agent_role": launch.get("coding_agent_role") == "refused",
        "launch.hand_written_brief": launch.get("hand_written_brief") == "refused",
        "workers.exclusive": workers.get("exclusive") is True,
        "workers.cloud_coding_agents": workers.get("cloud_coding_agents") == "forbidden",
        "workers.worker_ceiling": workers.get("worker_ceiling") == LCTO_PEC_WORKER_CEILING,
        "workers.model.worker": model.get("worker") == LCTO_PEC_WORKER_MODEL,
        "workers.model.read_only_recon_subagents": model.get("read_only_recon_subagents")
        == LCTO_PEC_RECON_MODEL,
        "workers.runner.make_target": runner.get("make_target") == LCTO_PEC_RUNNER_TARGET,
        "workers.runner.makefile": runner.get("makefile") == LCTO_PEC_RUNNER_MAKEFILE,
        "workers.runner.invocation": runner.get("invocation") == LCTO_PEC_RUNNER_ENTRY,
        "workers.runner.config": runner.get("config") == LCTO_PEC_RUNNER_CONFIG,
        "workers.inference_route.credential_name": route.get("credential_name")
        == LCTO_PEC_CREDENTIAL_NAME,
        "workers.budgets.registry": (workers.get("budgets") or {}).get("registry")
        == LCTO_PEC_BUDGET_REGISTRY,
        "enforcement.no_cloud_coding_agents": " ".join(
            str((doc.get("enforcement") or {}).get("no_cloud_coding_agents", "")).split()
        )
        == LCTO_PEC_ENFORCEMENT,
        "work_conserving.cap_source": (doc.get("work_conserving") or {}).get("cap_source")
        == LCTO_PEC_CAP_SOURCE,
        "work_conserving.check_in_finding": (doc.get("work_conserving") or {}).get(
            "check_in_finding"
        )
        == LCTO_PEC_IDLE_FINDING,
    }
    failed = sorted(name for name, ok in checks.items() if not ok)
    if failed:
        raise ContractError(f"LCTO_PEC_CONTRACT_INCOMPLETE: {', '.join(failed)}")
    template = doc.get("sub_cto_system_prompt")
    if not isinstance(template, str) or not template.strip():
        raise ContractError("LCTO_PEC_PROMPT_MALFORMED")
    missing = [token for token in LCTO_PEC_PROMPT_REQUIRED if token not in template]
    if missing:
        raise ContractError(f"LCTO_PEC_PROMPT_INCOMPLETE: {', '.join(missing)}")
    named = [token for token in _SEND_TOOL_NAMES if token in template]
    if named:
        raise ContractError(f"LCTO_PEC_PROMPT_NAMES_SEND_TOOL: {', '.join(named)}")
    if SECRET_VALUE.search(raw):
        raise ContractError("LCTO_PEC_CONTRACT_CARRIES_SECRET_VALUE")
    return doc


def render_lcto_pec_prompt(contract: dict[str, Any], cto_session: str) -> str:
    """The /lcto-pec sub-CTO launch system prompt, the master's session filled in."""
    if not cto_session.strip():
        raise ContractError("CTO_SESSION_UNRESOLVED")
    return str(contract["sub_cto_system_prompt"]).replace(LCTO_PEC_PLACEHOLDER, cto_session.strip())


def build_lcto_pec_launch_spec(
    contract: dict[str, Any],
    cto_session: str,
    lane_repos: list[str],
    *,
    model: str,
    title: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """create_session arguments for one /lcto-pec sub-CTO, from the contract only.

    Called once per sub-CTO: the master launches as many as it decides, each nested under
    the master session through its tag and prompt.
    """
    from projection_mode import (  # noqa: PLC0415
        LAUNCH_HOST,
        LAUNCH_SPEC_SCHEMA,
        REPORTING_CTO_ASSIGNMENT_NOTE,
        _attachment_list,
        _create_session_args,
        _declared_child_session,
        _lane_coordinates,
        reporting_cto_seed,
    )

    child = _declared_child_session({"operating_protocol": contract.get("launch") or {}})
    if not model or not model.strip():
        raise ContractError("CHILD_MODEL_REQUIRED")
    prompt = render_lcto_pec_prompt(contract, cto_session)
    lanes = _lane_coordinates(lane_repos)
    spec = {
        "schema": LAUNCH_SPEC_SCHEMA,
        "grants_permission": False,
        "host": LAUNCH_HOST,
        "role": ROLE_CTO,
        "mode": LCTO_PEC,
        "create_session": _create_session_args(
            child,
            prompt,
            cto_session,
            model=model,
            title=title,
            tags=[f"role:{ROLE_CTO}", f"mode:{LCTO_PEC}", *(tags or [])],
        ),
        "add_repo": _attachment_list(lanes),
        "assignment": REPORTING_CTO_ASSIGNMENT_NOTE,
    }
    spec["create_session"]["prompt"] = reporting_cto_seed(prompt, cto_session)
    return spec


def lcto_pec_state_path(workspace: Path) -> Path:
    return workspace / LCTO_PEC_STATE_REL


#: Session-keyed records, outside every workspace, so a sub-CTO that changes directory is
#: still recognized (L9-AUTH-001: the restricted session cannot widen itself). Override with
#: ``L9_LCTO_PEC_SESSION_DIR`` (tests); default ``~/.l9/lcto-pec-mode/sessions``.
LCTO_PEC_SESSION_DIR_ENV = "L9_LCTO_PEC_SESSION_DIR"


def lcto_pec_session_dir() -> Path:
    override = os.environ.get(LCTO_PEC_SESSION_DIR_ENV, "").strip()
    return Path(override) if override else Path.home() / ".l9" / "lcto-pec-mode" / "sessions"


def lcto_pec_session_path(session_id: str) -> Path:
    digest = hashlib.sha256(session_id.strip().encode("utf-8")).hexdigest()[:32]
    return lcto_pec_session_dir() / f"{digest}.json"


def lcto_pec_session_record(session_id: str | None) -> dict[str, Any] | None:
    """The session-keyed /lcto-pec record of ``session_id``, or None.

    Fail closed: a record that exists but cannot be read counts as held."""
    if not session_id or not session_id.strip():
        return None
    path = lcto_pec_session_path(session_id)
    if not path.exists():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {"path": str(path), "state": "UNREADABLE"}
    if not isinstance(state, dict):
        return {"path": str(path), "state": "UNREADABLE"}
    return {**state, "path": str(path)}


def lcto_pec_receipt(workspace: Path, session_id: str | None = None) -> dict[str, Any] | None:
    """This session's /lcto-pec restriction, or None.

    Held when the session-keyed record of the current session exists (whatever the working
    directory), or when ``workspace`` holds a receipt of this session. Fail closed: an
    unreadable record or receipt, or a receipt whose session or the current session cannot be
    resolved, counts as held. Only a readable receipt proven to belong to another session is
    not this session's.
    """
    current = resolve_session_id(session_id)
    record = lcto_pec_session_record(current)
    if record is not None:
        return record
    path = lcto_pec_state_path(workspace)
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {"path": str(path), "state": "UNREADABLE"}
    if not isinstance(state, dict):
        return {"path": str(path), "state": "UNREADABLE"}
    held = state.get("session_id")
    if isinstance(held, str) and held and current and held != current:
        return None
    return {**state, "path": str(path)}


def lcto_pec_cto_address(held: dict[str, Any], current_session: str | None = None) -> str | None:
    """The one id the /lcto-pec sub-CTO's own children address as their CTO, or None.

    On Claude Code cloud a session has two ids: the host id the receipt is keyed by
    (``resolve_session_id``, what PreToolUse sends as ``session_id``) and the cross-session id
    ``session_<x>`` (``session_role.remote_session_id``), which create_session makes the
    child's parent and which PROTO-NEST requires as ``--cto-session``. The receipt binds both;
    the cross-session id is the canonical address when one is known, else the host id.

    A receipt written before it bound the cross-session id resolves it from the live host only
    when ``current_session`` is the receipt's own session. Fail closed: an unreadable receipt,
    or one without an owning session, has no address.
    """
    if held.get("state") == "UNREADABLE":
        return None
    owner = held.get("session_id")
    if not isinstance(owner, str) or not owner.strip():
        return None
    bound = held.get("remote_session_id")
    if isinstance(bound, str) and bound.strip():
        return bound.strip()
    if current_session and current_session.strip() == owner.strip():
        live = launch_caller_session()
        if live:
            return live
    return owner.strip()


def lcto_pec_launch_refusal(
    held: dict[str, Any], role: str, cto_session: str, current_session: str | None = None
) -> str | None:
    """The launch-spec refusal for a /lcto-pec receipt holder, or None for its auditors.

    TWO AUDITORS PER CTO (governance/lcto-pec-mode/MODE.yaml): the sub-CTO launches auditors
    only, as its own children; swarm_role_gate.py holds the pool to two live. Every other
    role (a coding agent, a CTO) stays refused. Fail
    closed: an unreadable receipt, or one whose CTO address (``lcto_pec_cto_address``) is not
    the auditor's ``--cto-session``, refuses the auditor too.
    """
    if role != ROLE_AUDITOR:
        return "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION"
    address = lcto_pec_cto_address(held, current_session)
    if address is None:
        return "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION"
    if cto_session.strip() != address:
        return "LCTO_PEC_AUDITOR_NOT_OWN_CHILD"
    return None


def request_lcto_pec(workspace: Path, session_id: str | None = None) -> Path:
    """Record this session's /lcto-pec receipt (narrowing only)."""
    from projection_mode import _ensure_state_git_exclude  # noqa: PLC0415

    load_lcto_pec_contract()
    current = resolve_session_id(session_id)
    if current is None:
        raise ContractError("SESSION_UNRESOLVED: pass --session-id or run inside a host session")
    path = lcto_pec_state_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {
        "schema": LCTO_PEC_STATE_SCHEMA,
        "mode": LCTO_PEC,
        "session_id": current,
        # The cross-session id this session's children address as their CTO (cloud only).
        "remote_session_id": launch_caller_session() or None,
        "contract": str(LCTO_PEC_CONTRACT),
        "contract_sha256": hashlib.sha256(LCTO_PEC_CONTRACT.read_bytes()).hexdigest(),
        "enforcement": LCTO_PEC_ENFORCEMENT,
        "effect": (
            "narrowing only: launch-spec refuses every session launch from this session "
            "except its auditors (at most two live)"
        ),
    }
    for target in (path, lcto_pec_session_path(current)):
        target.parent.mkdir(parents=True, exist_ok=True)
        record = {**state, "workspace": str(workspace)} if target != path else state
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(target)
    _ensure_state_git_exclude(workspace)
    return path


# Bounded replanning (campaign scu-2026-12, lane P5; corrected by doc 05 item B). The CTO's
# standing defaults carry the bound invariant L9-AUTONOMY-003 (autonomous revision of future
# work, ADR-035) by reference: its id and statement are read from the loaded
# autonomy@1 composed view, never written here, and cited by the bundle's authority revision.
# Operator ruling 2026-12-12 (M-ASN-CG-171): autonomy is its own projection, split out of
# technical-coordination (@3). Both were admitted in Quantum-L9/.github v3.59.0 (ADR-051,
# bf6016cb), where autonomy@1 selects L9-AUTONOMY-001..003 and technical-coordination@3 selects
# none of them (verified, lane AUTONOMY-PROJECTION-REBIND).
# The reference is declared in code because governance/cto-mode/MODE.yaml and the
# contract-equal operating_protocol are pinned by guard tests; it is emitted beside them.
BOUNDED_REPLANNING_INVARIANT = "L9-AUTONOMY-003"
BOUNDED_REPLANNING_PROJECTION = "l9.projection/autonomy@1"
# The reporting CTO's strategic-value boundary is scoped to the blocker's affected dependency
# closure, which is L9-AUTONOMY-002's obligation, not 003's. It was carried by the replanning
# constant above; it keeps its own id so correcting that constant does not move the closure.
AFFECTED_CLOSURE_INVARIANT = "L9-AUTONOMY-002"
BOUNDED_REPLANNING_SOURCE_CLASS = "invariants"
BOUNDED_REPLANNING_SOURCE_PATH = "semantics/invariants.yaml"
BOUNDED_REPLANNING_ABSENT = "BOUNDED_REPLANNING_INVARIANT_ABSENT"
AUTONOMY_STATEMENTS = ("L9-AUTONOMY-001", "L9-AUTONOMY-002", "L9-AUTONOMY-003")
AUTONOMY_INVARIANT_ABSENT = "AUTONOMY_INVARIANT_ABSENT"


def bounded_replanning(composed: Path) -> dict[str, Any] | None:
    """The bound L9-AUTONOMY-003 entry from an autonomy composed view, or None."""
    try:
        doc = json.loads(composed.read_text(encoding="utf-8"))
        lock = json.loads((composed.parent / "bundle.lock.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    source = (doc.get("payload") or {}).get(BOUNDED_REPLANNING_SOURCE_CLASS) or {}
    records = source.get("invariants") if isinstance(source, dict) else None
    record = next(
        (
            r
            for r in records or []
            if isinstance(r, dict) and r.get("id") == BOUNDED_REPLANNING_INVARIANT
        ),
        None,
    )
    statement = (record or {}).get("statement")
    if not isinstance(statement, str) or not statement.strip():
        return None
    component = next(
        (
            c
            for c in doc.get("components") or []
            if c.get("source_class") == BOUNDED_REPLANNING_SOURCE_CLASS
        ),
        {},
    )
    authority = lock.get("authority") or {}
    return {
        "invariant": BOUNDED_REPLANNING_INVARIANT,
        "statement": statement,
        "scope": record.get("scope"),
        "owner": record.get("owner"),
        "source": {
            "repository": authority.get("repository"),
            "path": BOUNDED_REPLANNING_SOURCE_PATH,
            "revision": authority.get("revision"),
        },
        "projection": BOUNDED_REPLANNING_PROJECTION,
        "projection_ref": component.get("projection_ref"),
        "projection_digest": component.get("projection_digest"),
        "composition_digest": doc.get("composition_digest"),
        "composed_view": str(composed),
        "grants_permission": False,
    }


def autonomy_statements(composed: Path) -> list[dict[str, Any]] | None:
    """The three bound autonomy statements from an autonomy composed view, or None."""
    try:
        doc = json.loads(composed.read_text(encoding="utf-8"))
        lock = json.loads((composed.parent / "bundle.lock.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    source = (doc.get("payload") or {}).get(BOUNDED_REPLANNING_SOURCE_CLASS) or {}
    records = source.get("invariants") if isinstance(source, dict) else None
    by_id = {
        r.get("id"): r
        for r in records or []
        if isinstance(r, dict) and isinstance(r.get("id"), str)
    }
    authority = lock.get("authority") or {}
    entries: list[dict[str, Any]] = []
    for invariant in AUTONOMY_STATEMENTS:
        record = by_id.get(invariant) or {}
        statement = record.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            return None
        entries.append(
            {
                "invariant": invariant,
                "statement": statement,
                "source": {
                    "repository": authority.get("repository"),
                    "path": BOUNDED_REPLANNING_SOURCE_PATH,
                    "revision": authority.get("revision"),
                },
                "composition_digest": doc.get("composition_digest"),
                "composed_view": str(composed),
                "grants_permission": False,
            }
        )
    return entries


# Qualitative Strategic Value appraisal at the two CTO decision boundaries (campaign
# scu-2026-12, lane V1cd). The appraisal is V1a's qualitative_strategic_value_screen, reused by
# reference: its eight questions, their citations into l9.projection/strategic-value@1 and its
# normalization (an unevidenced answer is the literal UNKNOWN) come from the planner contract,
# validated by planner_mode.check_appraisal, never copied here. Mode-local workflow only: not a
# global invariant, not a per-task preflight, not a coding-agent duty, never in the child launch
# prompt, and no number. The declaration lives here because governance/cto-mode/MODE.yaml is
# pinned by a guard test; a `strategic_value_appraisals` section in the contract replaces it.
SV_APPRAISALS_KEY = "strategic_value_appraisals"
SV_PROJECTION = "l9.projection/strategic-value@1"
SV_QUESTIONS_REF = "governance/planner-mode/MODE.yaml#/strategic_value_appraisal/questions"
SV_BOUNDARY_MASTER = "master_cto_cross_repo_scheduling"
SV_BOUNDARY_REPORTING = "reporting_cto_bounded_replanning"
SV_BOUNDARIES = (SV_BOUNDARY_MASTER, SV_BOUNDARY_REPORTING)
SV_APPRAISAL_SCHEMA = "l9.cto-sv-appraisal/v1"
SV_APPRAISALS: dict[str, Any] = {
    "kind": "qualitative_strategic_value_screen",
    "questions_ref": SV_QUESTIONS_REF,
    "source_projection": SV_PROJECTION,
    "numeric_score": False,
    "result_shape": "qualitative_per_question",
    "unknown_literal": "UNKNOWN",
    "scope": {
        "global_invariant": False,
        "per_task_preflight": False,
        "coding_agent_duty": False,
        "child_launch_prompt": False,
    },
    "boundaries": {
        SV_BOUNDARY_MASTER: {
            "role": "master_cto",
            "decision": "order work across repositories",
            "requires": "cross_repository_choice",
        },
        SV_BOUNDARY_REPORTING: {
            "role": "reporting_cto",
            "decision": "replan around a blocker",
            "requires": "choice_within_affected_closure",
            "closure_invariant": AFFECTED_CLOSURE_INVARIANT,
            "attached_to": "bounded_replanning",
        },
    },
}


def _planner():
    import planner_mode  # noqa: PLC0415  (V1a: the question set and its normalization)

    return planner_mode


#: A3: what the operator hears, and in which order (operating_protocol.operator_reporting).
OPERATOR_REPORT_SECTIONS = ("MERGED", "MERGE QUEUE", "BLOCKERS")
#: A3: every escalation states these, per Quantum-L9/.github ADR-035 / L9-AUTONOMY-001..003.
ESCALATION_STATES = (
    "coordinates",
    "undetermined",
    "recommendation",
    "consequences_with_counterexample",
    "work_continuing",
)
#: A2: operator-facing time.
OPERATOR_TIME_ZONE = "America/New_York"
OPERATOR_TIME_LABELS = ("EST", "EDT")


def check_operator_reporting(section: Any) -> dict[str, Any]:
    """Fail closed unless ``operator_reporting`` states the A2/A3 contract whole.

    The operator hears exactly MERGED, MERGE QUEUE and BLOCKERS, in that order; auditor
    progress, relays and "pushed" notices are excluded; every escalation states its
    coordinates, what is undetermined, a recommendation, the consequences with a
    counterexample, and the work that continues; operator time is America/New_York,
    EST/EDT, rendered by ops/autonomy/operator_time.py.
    """
    if not isinstance(section, dict):
        raise ContractError("OPERATOR_REPORTING_MISSING")
    sections = section.get("sections")
    names = (
        [s.get("name") for s in sections if isinstance(s, dict)]
        if isinstance(sections, list)
        else []
    )
    if (
        not isinstance(sections, list)
        or tuple(names) != OPERATOR_REPORT_SECTIONS
        or not all(isinstance(s.get("content"), str) and s["content"].strip() for s in sections)
    ):
        raise ContractError("OPERATOR_REPORTING_SECTIONS: exactly MERGED, MERGE QUEUE, BLOCKERS")
    excluded = section.get("excluded")
    text = " ".join(excluded) if isinstance(excluded, list) else ""
    missing = [w for w in ("auditor progress", "relays", "pushed") if w not in text]
    if missing:
        raise ContractError(f"OPERATOR_REPORTING_EXCLUSIONS_MISSING: {', '.join(missing)}")
    escalation = section.get("escalation")
    states = escalation.get("each_escalation_states") if isinstance(escalation, dict) else None
    if (
        not isinstance(escalation, dict)
        or not isinstance(states, list)
        or tuple(states) != ESCALATION_STATES
    ):
        raise ContractError("OPERATOR_REPORTING_ESCALATION_STATES")
    if not all(
        isinstance(escalation.get(k), str) and escalation[k].strip()
        for k in ("basis", "pre_start", "during", "escalates")
    ):
        raise ContractError("OPERATOR_REPORTING_ESCALATION_INCOMPLETE")
    time_rule = section.get("time")
    if not (
        isinstance(time_rule, dict)
        and time_rule.get("zone") == OPERATOR_TIME_ZONE
        and tuple(time_rule.get("labels") or ()) == OPERATOR_TIME_LABELS
        and isinstance(time_rule.get("renderer"), str)
        and (REPO / time_rule["renderer"]).is_file()
    ):
        raise ContractError("OPERATOR_REPORTING_TIME: America/New_York, EST/EDT, a renderer")
    return section


#: Item 18: the three conditions under which a CTO-QUESTION goes upward, in order.
ESCALATION_CONDITIONS = ("authority_exceeded", "context_held_by_master", "operator_decision")
#: Item 18: what every upward CTO-QUESTION states.
UPWARD_QUESTION_STATES = (
    "condition",
    "why_the_cto_cannot_close_it",
    "coordinates",
    "recommendation",
    "counterexample",
    "work_continuing",
)


def check_decisions(section: Any) -> dict[str, Any]:
    """Fail closed unless ``operating_protocol.decisions`` states item 18 whole.

    Exactly the three escalation conditions; questions settled by the architecture, an
    operator directive, a prior ANSWER or the ledger stay downstream; every upward question
    states its condition and the ADR-035 fields; precedent, downstream-first and two-way
    liveness are stated.
    """
    if not isinstance(section, dict):
        raise ContractError("DECISIONS_MISSING")
    conditions = section.get("escalate_only_when")
    ids = (
        [c.get("id") for c in conditions if isinstance(c, dict)]
        if isinstance(conditions, list)
        else []
    )
    if (
        not isinstance(conditions, list)
        or tuple(ids) != ESCALATION_CONDITIONS
        or not all(isinstance(c.get("test"), str) and c["test"].strip() for c in conditions)
    ):
        raise ContractError("DECISIONS_ESCALATION_CONDITIONS: exactly the three, in order")
    states = section.get("upward_question_states")
    if not isinstance(states, list) or tuple(states) != UPWARD_QUESTION_STATES:
        raise ContractError("DECISIONS_UPWARD_QUESTION_STATES")
    for key in ("settled_downstream", "precedent", "downstream_first", "two_way_liveness"):
        if not (isinstance(section.get(key), str) and section[key].strip()):
            raise ContractError(f"DECISIONS_INCOMPLETE: {key}")
    if "OPERATOR-ESCALATION" not in section["two_way_liveness"]:
        raise ContractError("DECISIONS_TWO_WAY_LIVENESS: OPERATOR-ESCALATION after two check-ins")
    return section


def check_sv_appraisals(section: Any) -> dict[str, Any]:
    """The CTO boundary appraisals, or ContractError with a named SV_APPRAISAL_* reason."""
    planner = _planner()
    if not isinstance(section, dict):
        raise ContractError("SV_APPRAISAL_ABSENT")
    if section.get("kind") != planner.APPRAISAL_KIND:
        raise ContractError("SV_APPRAISAL_KIND_NOT_QUALITATIVE_SCREEN")
    numbers = planner._numbers(section)
    if numbers or section.get("numeric_score") is not False:
        raise ContractError(f"SV_APPRAISAL_NUMERIC_SCORE: {numbers or ['/numeric_score']}")
    if section.get("result_shape") != "qualitative_per_question":
        raise ContractError("SV_APPRAISAL_NUMERIC_SCORE: /result_shape")
    scope = section.get("scope") if isinstance(section.get("scope"), dict) else {}
    for flag, reason in (
        ("global_invariant", "SV_APPRAISAL_GLOBAL_INVARIANT"),
        ("per_task_preflight", "SV_APPRAISAL_PER_TASK_PREFLIGHT"),
        ("coding_agent_duty", "SV_APPRAISAL_CODING_AGENT_DUTY"),
        ("child_launch_prompt", "SV_APPRAISAL_CODING_AGENT_DUTY"),
    ):
        if scope.get(flag) is not False:
            raise ContractError(reason)
    if section.get("unknown_literal") != planner.UNKNOWN:
        raise ContractError("SV_APPRAISAL_UNKNOWN_LITERAL")
    if (
        section.get("source_projection") != SV_PROJECTION
        or section.get("questions_ref") != SV_QUESTIONS_REF
    ):
        raise ContractError("SV_APPRAISAL_SOURCE_NOT_BOUND")
    boundaries = section.get("boundaries")
    if not isinstance(boundaries, dict) or sorted(boundaries) != sorted(SV_BOUNDARIES):
        raise ContractError(f"SV_APPRAISAL_BOUNDARY: {sorted(boundaries or {})}")
    reporting = boundaries[SV_BOUNDARY_REPORTING]
    if (
        not isinstance(reporting, dict)
        or reporting.get("closure_invariant") != AFFECTED_CLOSURE_INVARIANT
        or reporting.get("requires") != "choice_within_affected_closure"
    ):
        raise ContractError("SV_APPRAISAL_CLOSURE_UNBOUND")
    master = boundaries[SV_BOUNDARY_MASTER]
    if not isinstance(master, dict) or master.get("requires") != "cross_repository_choice":
        raise ContractError("SV_APPRAISAL_BOUNDARY: master scope")
    return section


def planner_sv_section() -> dict[str, Any]:
    """V1a's validated appraisal section: the questions, their citations, the source pins."""
    planner = _planner()
    return planner.check_appraisal(planner.MODE.load_contract())


def _closure_record(record: Any) -> tuple[str, list[str], list[str]]:
    if not isinstance(record, dict):
        raise _planner().AppraisalError("APPRAISAL_CLOSURE_MALFORMED")
    blocker = record.get("blocker")
    affected = record.get("affected")
    choice = record.get("choice")
    lists = (affected, choice)
    if (
        not isinstance(blocker, str)
        or not blocker.strip()
        or not all(isinstance(v, list) and v and all(isinstance(i, str) for i in v) for v in lists)
    ):
        raise _planner().AppraisalError("APPRAISAL_CLOSURE_MALFORMED")
    return blocker, affected, choice


def appraise_boundary(boundary: str, request: Any) -> dict[str, Any]:
    """Normalize one CTO boundary appraisal with V1a's rules (UNKNOWN unless evidenced).

    master_cto_cross_repo_scheduling: ``{repositories: [>=2 owner/name], answers: {...}}``.
    reporting_cto_bounded_replanning: ``{closure: {blocker, affected: [...], choice: [...]},
    answers: {...}}``; every chosen item must lie inside the blocker's affected closure.
    """
    planner = _planner()
    section = check_sv_appraisals(SV_APPRAISALS)
    if boundary not in SV_BOUNDARIES:
        raise planner.AppraisalError(f"APPRAISAL_BOUNDARY_UNKNOWN: {boundary!r}")
    if not isinstance(request, dict):
        raise planner.AppraisalError("APPRAISAL_NOT_A_MAPPING")
    numbers = planner._numbers({k: v for k, v in request.items() if k != "answers"})
    if numbers:
        raise planner.AppraisalError(f"APPRAISAL_NUMERIC_VALUE: {numbers}")
    record = planner.appraise(request.get("answers") or {}, planner_sv_section())
    scope: dict[str, Any]
    if boundary == SV_BOUNDARY_MASTER:
        repositories = request.get("repositories")
        if (
            not isinstance(repositories, list)
            or not all(isinstance(r, str) and r.strip() for r in repositories)
            or len(set(repositories)) < 2
        ):
            raise planner.AppraisalError("APPRAISAL_NOT_CROSS_REPOSITORY")
        scope = {"repositories": sorted(set(repositories))}
    else:
        blocker, affected, choice = _closure_record(request.get("closure"))
        outside = sorted(set(choice) - set(affected))
        if outside:
            raise planner.AppraisalError(f"APPRAISAL_OUTSIDE_AFFECTED_CLOSURE: {outside}")
        scope = {
            "closure_invariant": AFFECTED_CLOSURE_INVARIANT,
            "blocker": blocker,
            "affected": affected,
            "choice": choice,
        }
    return {
        **record,
        "schema": SV_APPRAISAL_SCHEMA,
        "boundary": boundary,
        "boundary_scope": scope,
        "questions_ref": section["questions_ref"],
    }


def sv_appraisal_entries(
    report: dict[str, Any], section: dict[str, Any], bounded: dict[str, Any]
) -> dict[str, Any]:
    """The two boundary entries of the effective view, cited to the loaded strategic-value@1."""
    loaded = {item.get("ref"): item for item in report.get("load") or []}
    sv = loaded.get(SV_PROJECTION)
    entries: dict[str, Any] = {}
    for boundary in SV_BOUNDARIES:
        entry: dict[str, Any] = {
            "boundary": boundary,
            **section["boundaries"][boundary],
            "kind": section["kind"],
            "questions_ref": section["questions_ref"],
            "source_projection": SV_PROJECTION,
            "unknown_literal": section["unknown_literal"],
            "numeric_score": False,
            "grants_permission": False,
        }
        if sv is None or not sv.get("composed_view"):
            entry.update(status="UNAVAILABLE", reason=f"{SV_PROJECTION} is not loaded")
        else:
            try:
                composed = json.loads(Path(sv["composed_view"]).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                composed = {}
            entry.update(
                status="BOUND",
                composed_view=sv["composed_view"],
                composition_digest=composed.get("composition_digest"),
            )
        if boundary == SV_BOUNDARY_REPORTING and bounded.get("status") == "UNAVAILABLE":
            entry.update(
                status="UNAVAILABLE",
                reason=f"bounded_replanning ({BOUNDED_REPLANNING_INVARIANT}) is unavailable",
            )
        entries[boundary] = entry
    return entries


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
                "PR_REMEDIATE=1 make pr and a ## SPEC naming the lane spec (.md) with at least one "
                "acceptance criterion; auditor is exempt; docs writes docs only. "
                "--role auditor needs a Brief-Kind: auditor brief"
            ),
        )
        parser.add_argument(
            "--commission-event",
            default=None,
            help=(
                "launch-spec, Brief-Kind: auditor (CG#1623): the uuid of this CTO session's own "
                "operator-typed /lcto event. Renders the complete seed (create_session.prompt) "
                "ending in an L9-Launch-Record line the auditor verifies against the server. "
                "Refused unless this session is in CTO mode. Absent: the spec is unchanged"
            ),
        )
        parser.add_argument(
            "--launch-lane",
            default=None,
            help="with --commission-event: the lane id named in the seed's CTO ASSIGN line",
        )
        parser.add_argument(
            "--delegation-event",
            default=None,
            help=(
                "with --commission-event, for a CTO a master launched (AUD-SUCC-COMMISSION): "
                "the uuid of the master's operator-typed /lcto event. --commission-event is "
                "then this CTO's own launch seed event. The master is read from this "
                "session's register-cto --reports-to record; the record's "
                "commission.delegation carries the chain the auditor verifies hop by hop"
            ),
        )
        parser.add_argument(
            "--adoption-event",
            default=None,
            help=(
                "with --delegation-event, for a CTO the master adopted rather than launched: "
                "the uuid of the operator-typed reparent event in THIS session (the one "
                "register-cto --instruction-id is bound to). The auditor reads it with "
                "get_event and accepts the hop only if the operator typed it"
            ),
        )
        parser.add_argument(
            "--mode",
            choices=MODE_CHOICES,
            default=None,
            help=(
                "lcto-pec: the /lcto-pec sub-CTO mode (governance/lcto-pec-mode/MODE.yaml). "
                "Absent: /lcto, unchanged"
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
        # PROTO-NEST: the host makes the calling session the child's parent, so the child's
        # CTO (--cto-session) must be the caller. A launch for another CTO's pool, or from
        # another session, is refused. A caller the host does not name (a local or
        # operator-driven session) is not judged.
        caller = launch_caller_session()
        if caller and args.cto_session.strip() != caller:
            return _refuse("LAUNCH_PARENT_NOT_CALLER")
        if args.mode == LCTO_PEC:
            return self._print_lcto_pec_launch_spec(args)
        # Worker restriction (governance/lcto-pec-mode/MODE.yaml enforcement): a sub-CTO
        # holding a /lcto-pec receipt launches no session except its auditors (TWO AUDITORS
        # PER CTO), as its own children; that launch still needs a Brief-Kind: auditor brief
        # below. No receipt, no change.
        held = lcto_pec_receipt(args.workspace.resolve(), args.session_id)
        if held is not None:
            refused = lcto_pec_launch_refusal(
                held, args.role, args.cto_session, resolve_session_id(args.session_id)
            )
            if refused:
                return _refuse(refused)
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
            # A1: the auditor role takes an auditor brief only. A well-formed kind that is not
            # auditor (an absent kind is builder) is refused for the role before its own checks.
            kind_malformed = reason in ("BRIEF_KIND_UNKNOWN", "BRIEF_KIND_CONTRADICTORY")
            if args.role == ROLE_AUDITOR and not kind_malformed and kind != "auditor":
                return _refuse("AUDITOR_ROLE_BRIEF_KIND_MISMATCH")
            if reason:
                return _refuse(reason)
            refused_campaign, campaign = campaign_binding(args.workspace.resolve(), text)
            if refused_campaign:
                return _refuse(refused_campaign)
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
        seed = f"{campaign['line']}\n\n{text}" if campaign["line"] else text
        spec = _seeded_with_brief(json.loads(printed), seed)
        spec["brief"] = {**record, **_campaign_entry(campaign)}
        if getattr(args, "delegation_event", None) and not getattr(args, "commission_event", None):
            return _refuse("LAUNCH_RECORD_DELEGATION_NEEDS_COMMISSION_EVENT")
        if getattr(args, "commission_event", None):
            refused = _attach_launch_record(spec, args, text, record["kind"])
            if refused is not None:
                return _refuse(refused)
        if record["kind"] == "auditor":
            spec["audit_verdict_template"] = AUDIT_VERDICT_TEMPLATE
            session = spec.get("create_session") or {}
            prompt = session.get("append_system_prompt")
            if isinstance(prompt, str):
                session["append_system_prompt"] = with_audit_verdict(prompt)
        print(json.dumps(spec, indent=2, sort_keys=True))
        return 0

    def load_contract(self, path: Path | None = None) -> dict[str, Any]:
        doc = super().load_contract(path)
        check_sv_appraisals(doc.get(SV_APPRAISALS_KEY, SV_APPRAISALS))
        protocol = doc.get("operating_protocol") or {}
        check_operator_reporting(protocol.get("operator_reporting"))
        check_decisions(protocol.get("decisions"))
        reporting = protocol.get("reporting_cto_system_prompt")
        if not isinstance(reporting, str) or "at most five coding agents" not in reporting:
            raise ContractError("REPORTING_POOL_PIN: at most five coding agents")
        return doc

    def evaluate(self, workspace: Path, **kwargs: Any) -> dict[str, Any]:
        report = self._evaluate_bounded(workspace, **kwargs)
        if report.get("mode") != "ACTIVE":
            return report
        contract = self.load_contract(kwargs.get("contract_path"))
        section = contract.get(SV_APPRAISALS_KEY, SV_APPRAISALS)
        projected = report["projected_operating_protocol"]
        projected["strategic_value_appraisals"] = sv_appraisal_entries(
            report, section, projected["bounded_replanning"]
        )
        session_id = kwargs.get("session_id")
        try:
            import session_role  # noqa: PLC0415

            sid = session_role.current_session_id(session_id)
            if session_role.role_of(sid or None) is None:
                import cto_campaign  # noqa: PLC0415

                report["campaign_ledger"] = cto_campaign.campaign_ledger_status(
                    workspace, sid or None
                )
        except Exception:  # noqa: BLE001 - ledger status never blocks mode evaluation
            report["campaign_ledger"] = {"status": "unknown"}
        return report

    def _evaluate_bounded(self, workspace: Path, **kwargs: Any) -> dict[str, Any]:
        """/lcto status plus the bound bounded-replanning entry when ACTIVE.

        The entry is read from the loaded autonomy projection. If that
        projection loads without the invariant, the mode is BLOCKED with a named blocker,
        never ACTIVE with the entry silently omitted. If the projection is optional and did
        not load, the entry is named UNAVAILABLE.
        """
        report = super().evaluate(workspace, **kwargs)
        if report.get("mode") != "ACTIVE":
            return report
        composed = next(
            (
                Path(item["composed_view"])
                for item in report.get("load") or []
                if item.get("ref") == BOUNDED_REPLANNING_PROJECTION and item.get("composed_view")
            ),
            None,
        )
        if composed is None:
            # An optional autonomy projection that did not load: the entry is
            # named unavailable, never silently omitted, and the contract's optionality holds.
            report["projected_operating_protocol"] = {
                "bounded_replanning": {
                    "invariant": BOUNDED_REPLANNING_INVARIANT,
                    "status": "UNAVAILABLE",
                    "reason": f"{BOUNDED_REPLANNING_PROJECTION} is not loaded",
                },
                "autonomy": {
                    "status": "UNAVAILABLE",
                    "reason": f"{BOUNDED_REPLANNING_PROJECTION} is not loaded",
                },
            }
            return report
        entry = bounded_replanning(composed)
        if entry is None:
            blocker = {
                "ref": BOUNDED_REPLANNING_PROJECTION,
                "required": True,
                "status": BOUNDED_REPLANNING_ABSENT,
                "reason": (
                    f"{BOUNDED_REPLANNING_INVARIANT} is not in the loaded "
                    f"{BOUNDED_REPLANNING_PROJECTION} {BOUNDED_REPLANNING_SOURCE_CLASS}"
                ),
            }
            return {**report, "mode": "BLOCKED", "blockers": [blocker], "load": []}
        statements = autonomy_statements(composed)
        if statements is None:
            blocker = {
                "ref": BOUNDED_REPLANNING_PROJECTION,
                "required": True,
                "status": AUTONOMY_INVARIANT_ABSENT,
                "reason": (
                    "L9-AUTONOMY-001 or L9-AUTONOMY-002 is not in the loaded "
                    f"{BOUNDED_REPLANNING_PROJECTION} {BOUNDED_REPLANNING_SOURCE_CLASS}"
                ),
            }
            return {**report, "mode": "BLOCKED", "blockers": [blocker], "load": []}
        report["projected_operating_protocol"] = {
            "bounded_replanning": entry,
            "autonomy": statements,
        }
        return report

    # --- /lcto-pec: reached only with --mode lcto-pec -------------------------------------

    def _print_lcto_pec_launch_spec(self, args: argparse.Namespace) -> int:
        """One /lcto-pec sub-CTO's create_session arguments; never a coding agent."""
        if args.role != ROLE_CTO:
            return _refuse("LCTO_PEC_NO_CLOUD_CODING_AGENTS")
        if args.brief is not None:
            # The sub-CTO prompt comes from the contract only, never a hand-written brief.
            return _refuse("LCTO_PEC_HAND_WRITTEN_BRIEF")
        if lcto_pec_receipt(args.workspace.resolve(), args.session_id) is not None:
            return _refuse("LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION")
        unavailable = lcto_pec_runner_refusal()
        if unavailable:
            return _refuse(unavailable)
        refused, preflight = self._preflight("launch-spec", args)
        if refused is not None:
            return refused
        try:
            spec = build_lcto_pec_launch_spec(
                load_lcto_pec_contract(),
                args.cto_session,
                args.lane_repo,
                model=args.model,
                title=args.title,
                tags=args.tag,
            )
        except ContractError as exc:
            print(json.dumps({"mode": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return EXIT["REJECTED"]
        spec["preflight"] = preflight
        print(json.dumps(spec, indent=2, sort_keys=True))
        return 0

    def _print_lcto_pec_prompt(self, args: argparse.Namespace) -> int:
        """Plain text on stdout: the /lcto-pec sub-CTO launch system prompt, verbatim."""
        unavailable = lcto_pec_runner_refusal()
        if unavailable:
            return _refuse(unavailable)
        refused, _ = self._preflight("child-prompt", args)
        if refused is not None:
            return refused
        try:
            from session_role import remote_session_id  # noqa: PLC0415

            session = (
                args.cto_session or remote_session_id() or resolve_session_id(args.session_id)
            ) or ""
            print(render_lcto_pec_prompt(load_lcto_pec_contract(), session))
        except ContractError as exc:
            print(json.dumps({"mode": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return EXIT["REJECTED"]
        return 0

    def main(self, argv: list[str] | None = None) -> int:
        parser = self._parser()
        args = parser.parse_args(argv)
        if args.mode != LCTO_PEC:
            return super().main(argv)
        if args.command == "launch-spec":
            return self._print_launch_spec(parser, args)
        if args.command == "child-prompt":
            return self._print_lcto_pec_prompt(args)
        unavailable = lcto_pec_runner_refusal() if args.command == "on" else None
        if unavailable:
            return _refuse(unavailable)
        workspace = args.workspace.resolve()
        try:
            contract = load_lcto_pec_contract()
            if args.command == "on":
                request_lcto_pec(workspace, args.session_id)
        except ContractError as exc:
            print(json.dumps({"mode": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return EXIT["REJECTED"]
        # `off` turns /lcto off but never lifts the restriction: the restricted session
        # cannot widen its own authority (L9-AUTH-001). Its records stay; the restriction
        # ends with the session (another session is never bound by them).
        # The sub-CTO is a /lcto CTO: on, off and status are /lcto's, plus this mode's state.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = super().main(argv)
        report = json.loads(out.getvalue())
        workers = contract["workers"]
        report["lcto_pec"] = {
            "mode": LCTO_PEC,
            "contract": str(LCTO_PEC_CONTRACT.relative_to(REPO)),
            "receipt": lcto_pec_receipt(workspace, args.session_id),
            "restriction": "kept for this session's lifetime; off does not lift it",
            "enforcement": LCTO_PEC_ENFORCEMENT,
            "worker_ceiling": workers["worker_ceiling"],
            "worker_model": workers["model"]["worker"],
            "runner": workers["runner"]["invocation"],
            "grants_permission": False,
        }
        print(json.dumps(report, indent=2, sort_keys=True))
        return code


MODE = CtoMode("cto")
MODE_CONTRACT = MODE.contract
STATE_REL = MODE.state_rel
load_contract = MODE.load_contract
evaluate = MODE.evaluate
request = MODE.request
release = MODE.release
state_path = MODE.state_path


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["appraise"]:
        return appraisal_main(argv[1:])
    if argv[:1] == ["assign-spec"]:
        return assign_spec_main(argv[1:])
    return MODE.main(argv)


def appraisal_main(argv: list[str]) -> int:
    """cto_mode.py appraise --boundary B --request FILE: one normalized boundary appraisal."""
    import yaml  # noqa: PLC0415

    parser = argparse.ArgumentParser(prog="cto_mode.py appraise")
    parser.add_argument("--boundary", choices=SV_BOUNDARIES, required=True)
    parser.add_argument("--request", type=Path, required=True)
    args = parser.parse_args(argv)
    planner = _planner()
    try:
        MODE.load_contract()
        request = yaml.safe_load(args.request.read_text(encoding="utf-8"))
        record = appraise_boundary(args.boundary, request)
    except (ContractError, planner.AppraisalError, OSError, yaml.YAMLError) as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}, sort_keys=True))
        return 1
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


__all__ = [
    "ADMITTED",
    "BOUNDED_REPLANNING_ABSENT",
    "BOUNDED_REPLANNING_INVARIANT",
    "AFFECTED_CLOSURE_INVARIANT",
    "bounded_replanning",
    "SV_APPRAISALS",
    "SV_BOUNDARIES",
    "appraise_boundary",
    "check_sv_appraisals",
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
