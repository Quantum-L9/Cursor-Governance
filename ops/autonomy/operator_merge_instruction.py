#!/usr/bin/env python3
"""Operator merge instructions, recorded by the host's prompt-submission hook.

CANONICAL_LAW §6.2.13, §6.2.14 (operator-prompt channel). The human who types a prompt is
the authorizer of the merges that prompt explicitly orders; the agent records
and executes that authority. This module is the recorder and the reader:

* ``record`` runs **only** inside a host prompt hook — Claude Code
  ``UserPromptSubmit`` or Cursor ``beforeSubmitPrompt`` — on the payload the host
  delivered. It records one receipt per explicit instruction into
  ``~/.l9/autonomy/operator-merge-instructions.json`` together with the hook's
  own provenance (event name, session, transcript path). A payload without that
  provenance records nothing, and ``merge_gate.py`` denies an agent tool call
  that runs this recorder, its host adapters, or writes the receipt file.
* ``find_instruction`` answers whether a live, unrevoked receipt covers one
  repository and one pull request. ``authorize_merge.py --operator-instruction``
  turns that into a head-bound grant after rechecking the live pull request and
  the receipt's provenance; ``merge_gate.py`` binds the receipt to the live
  session before letting that run proceed.

What is recognised (§6.2.14): an **affirmative merge instruction directed at
the agent**, in the imperative or first person, in ordinary language. Its
objects may be named or established by the conversation:

    merge PR #735 after the checks pass
    fix and merge #96 through #99 when green
    I need you to merge all open PR’s in https://github.com/Quantum-L9/l9-graphiti-memory
    merge these PRs                          (the PRs the agent just reported)
    go ahead and merge everything we just fixed

and an **explicit cancellation**, which revokes the authority above:

    do not merge PR #735 after all
    don’t merge them
    stop — do not merge anything

Typographic apostrophes and quotes are folded before parsing, a repository may
be written as ``owner/name`` or as a github.com URL, and ranges ("#96 through
#99") expand to each pull request. A pull request named without its repository
resolves from the sentence, the prompt, the conversation (a qualified reference
to that number, or the one repository it discusses), then the workspace
remote. A contextual object ("these PRs", "them", "everything we just fixed")
resolves, at recording time, to the pull requests named in the agent's latest
reply in the host transcript (else in the last few exchanges); the receipt
stores each resolved pull request, so the authority is frozen when spoken.

What is not an instruction: a question, a verb with no pull-request object,
text inside quotation marks, code fences, block quotes or ``<pasted_content>``,
material introduced by a colon ("the report says: …"), a third-person report
("the reviewer recommends that we merge …"), and any prompt carrying a host
relay marker (a scheduled task firing, a subagent reporting back, a
cross-session message, a webhook payload). Clauses are read independently, so
"don't merge #735, but merge #736" revokes one and authorizes the other. A
cancellation with no resolvable object ("stop, don't merge yet") revokes every
operator authority recorded before it; a cancellation never expires on its
own, so its lapse can never revive an older authorization. A merge of a branch
("don't merge main into it") is not a cancellation of a pull request.

Lists (M-111). A merge verb's object may be a comma- or space-separated list
("merge #12 #14 #15"), led by its repository ("merge Quantum-L9/.github PRs #41,
#42"), scoped by a repository written before it ("In owner/name: merge #12, #14"),
or written on the lines after a merge line that ends in a colon ("Merge these, in
this order:" then "- #51" lines). A repository a list states once carries to its
bare members ("owner/name#101, #102"). A batch line ("Batch 1: Immediately
eligible: #335, #308") authorizes its list only when the same prompt directs a
merge and cancels nothing; a withheld header ("Blocked:", "not eligible") never
does, and numbers inside a header ("Eligible after #335 lands") are conditions,
not targets. Every pull request the operator's text names that no instruction
bound is reported by number in the hook's output; nothing is recorded silently
or partially, and "all open" is never expanded into numbers. A directed list cut
short by an entry that is not a pull request ("merge #12, #14, 1x5") is refused
whole: no authorization in the prompt is recorded and the entry is named
(PROTO-SWARM item 2); revocations stand.

A cohort instruction ("all open PRs in <owner/name>") snapshots the
repository's open pull requests through the GitHub REST path at recording time;
a pull request not in the snapshot — opened later, or closed at the time and
reopened since — is outside the cohort, and a snapshot that could not be taken
covers nothing. It is never standing repository-wide authority.

A **direct invocation** of ``/l9-pr-remediation`` (CANONICAL_LAW §6.2.15) is
read from Claude Code's ``UserPromptExpansion`` event, which the host fires only
for a command the user typed (``expansion_type: slash_command``) and never for a
Skill tool call the model makes. It records the open-pull-request cohort of one
repository (named in the arguments, else the workspace remote, else the one the
operator's own turns named), each member merging when the readiness board says
so; arguments asking for Diagnose, a review or no merge record nothing. The
``UserPromptSubmit`` event for the same typed command records nothing, so the
invocation is recorded once. Its corroboration is the transcript's typed-command
record (``<command-name>/l9-pr-remediation</command-name>``, same ``promptId``)
on a human turn. Ordinary completion phrases ("finish and land the open PRs",
"get these PRs merged", "get them into main", "run PR remediation on
<repo>") read as their merge form. A subagent's hand-back relayed into the
parent is not an operator turn.

Capture is observable. Whenever a prompt carries merge intent the hook tells
the agent, in ``additionalContext``, exactly what was recorded or exactly why
nothing was, and a recorder failure is reported as a failure — never as a
capture.

Assurance, stated plainly. A receipt proves two things the agent cannot
produce through a gated tool call: the host prompt hook wrote it with the
hook's own provenance, and a human turn of the same session in the host-written
transcript carries the same text (Claude Code records ``turnOrigin: "human"``
on a typed prompt and ``task_notification`` on a relayed one; observed on
2026-10-15 and again on 2026-10-16 on a ``remote_mobile`` session, not a
documented contract, and its absence fails closed). It is not cryptographic
proof of who typed it; ``authorize_merge.py`` binds it to the session's
authenticated GitHub principal and that principal's repository permission. A
worker that runs arbitrary code as the same OS account could forge the store
and the transcript alike — the §6.2.12 item 7 gap. Cursor exposes no PreToolUse
merge gate and no transcript this module can read, so a Cursor receipt is
recorded for audit but never becomes a grant: BLOCKED_HOST_ORIGIN.

One more kind, which is not merge authority (issue #1499, decision CL11=A):
an **operator decision acceptance**, typed as its own sentence,

    accept decision CL11
    accept decision D1 in pec-hardening-2026-12

records a receipt bound to one Program Execution decision id, the program
(scope) that holds it, a digest of that decision's record (its material
revision) and the session. It is recorded whatever the merge-authority switch
says, because it is not merge authority. An unknown id, an id that more than
one program holds without the program being named, a superseded decision, or
an unreadable program store records nothing and says why.
:func:`decision_acceptance_verdict` is its only reader: it refuses a receipt
already used (replay), a decision whose record changed since (stale revision),
another program or session, a host whose transcript cannot be read, and any
receipt no human turn of the host transcript carries (agent-generated
evidence). The receipt authorizes accepting that one decision and nothing
else: it is never a merge instruction (:func:`receipt_verdict` refuses it,
:func:`find_instruction` never covers it), never publication, execution,
admission or deployment authority (INV-DECISION-ACCEPT-01).

A third kind that is not merge authority (ADR-0064, founder decision 2026-12-24): a
**Strategic Plan admission**. The typed line is the WHOLE prompt: exactly

    admit strategic plan <plan_ref> candidate <candidate_digest> graph <proposed_graph_digest>

or its withdrawal,

    revoke strategic plan admission <candidate_digest>

and nothing else. Lowercase words, single spaces, full ``sha256:<64 hex>`` digests, no
other line, tag, fence or surrounding text. A prompt that carries the line among anything
else records nothing, which removes the negation, context and paste-breakout classes. The
receipt binds that plan, that revision candidate and that proposed graph, in the session the
operator typed it. :func:`plan_admission_instruction` is its only reader. It refuses a
subject that differs in any of the three, a lapsed or withdrawn receipt, another session, a
host whose transcript cannot be read, a receipt that names any transcript but the host's own
for that session, and a receipt whose line is not exactly one human turn of that transcript.
The receipt lets ``strategic_plan.py admit`` emit the Memory admission arguments for that
one revision and nothing else: never a merge, a publication, another Plan revision or
standing Strategic Authority.

What this receipt is worth. It is local evidence, and local evidence is a tripwire, not
proof: an agent with a shell on the same account can fabricate a store entry and a
transcript file. ``merge_gate.py`` denies the ordinary agent routes to the recorder, the
store and the host transcripts in every switch mode, and that denial is a speed bump too.
The durable evidence is the operator's typed event in the hosted session's server-side
record, which an admitted manifest cites and any other session can fetch.

Metadata:
  layer: ops
  role: merge_authorization
  version: 4.4.0
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import account_home  # noqa: E402

SCHEMA = "l9.operator-merge-instruction.v1"
INSTRUCTION_FILE_NAME = "operator-merge-instructions.json"
#: An instruction outlives the grants it backs (grants expire within four
#: hours) so authorized remediation can re-issue a head-specific grant without
#: a repeated approval. After this the operator must say it again. A revocation
#: lives as long, so it outlives everything it revokes.
DEFAULT_TTL_SECONDS = 8 * 60 * 60
MAX_RECORDS = 64
EXCERPT_CHARS = 300
HOSTS = ("claude-code", "cursor")
#: The prompt-submission event each host fires; the payload names it.
HOST_EVENTS = {"claude-code": "UserPromptSubmit", "cursor": "beforeSubmitPrompt"}
#: Claude Code fires this for a command the user typed, after
#: ``UserPromptSubmit`` and with the same ``prompt_id``; never for a Skill tool
#: call the model makes (observed 2026-10-16, Claude Code 2.1.301).
EXPANSION_EVENT = "UserPromptExpansion"
#: Every host event a receipt may come from (CANONICAL_LAW §6.2.15).
RECORDING_EVENTS = {
    "claude-code": (HOST_EVENTS["claude-code"], EXPANSION_EVENT),
    "cursor": (HOST_EVENTS["cursor"],),
}
#: The one command whose direct user invocation is a fleet merge authorization.
FLEET_SKILL = "l9-pr-remediation"
SLASH_COMMAND = "slash_command"
#: ``source`` of a receipt recorded from that invocation.
SOURCE_SKILL = "skill_invocation"
#: Arguments that ask for the read-only intent, or for no merge.
_NO_MERGE_INTENT = re.compile(
    r"(?:^|[\s,;(])(?:--?)?(?:diagnose|diagnosis|diagnostic|readiness|dry[\s-]?run|"
    r"(?:review|read|report|status)[\s-]only|--review|no[\s-]?merge|"
    r"(?:do\s+not|don'?t|never|without)\s+merg\w*)\b",
    re.I,
)
_SKILL_COMMAND = re.compile(rf"^\s*/{re.escape(FLEET_SKILL)}(?:\s|$)", re.I)
#: The typed command as Claude Code writes it into the transcript.
_COMMAND_NAME_TAG = re.compile(r"<command-name>\s*/?(?P<name>[^<\s]+)\s*</command-name>", re.I)
_COMMAND_ARGS_TAG = re.compile(r"<command-args>(?P<args>.*?)</command-args>", re.I | re.S)
RECORDER = "host_prompt_hook"
KIND_AUTHORIZE = "authorize"
KIND_REVOKE = "revoke"
KINDS = (KIND_AUTHORIZE, KIND_REVOKE)
#: An operator's acceptance of one Program Execution decision (#1499). Not a
#: merge kind: it is kept out of ``KINDS`` so no merge reader can take it.
KIND_ACCEPT_DECISION = "accept_decision"
DECISION_KINDS = (KIND_ACCEPT_DECISION,)
#: An operator's instruction that this session's CTO now reports to a named master CTO
#: (FR-NEW-REPARENT). Not a merge kind and not a decision kind: only
#: ``session_role.recorded_reparent`` reads it, for the one master it names.
KIND_REPARENT = "reparent"
REPARENT_KINDS = (KIND_REPARENT,)
SCOPE_REPARENT = "cto_reparent"
SOURCE_REPARENT = "reparent_instruction"
SCOPE_DECISION = "pe_decision"
SOURCE_DECISION = "decision_acceptance"
#: An operator's admission of one Strategic Plan revision, and its withdrawal (ADR-0064).
#: Not merge, decision or reparent kinds: only :func:`plan_admission_instruction` reads them.
KIND_ADMIT_PLAN = "admit_plan"
KIND_REVOKE_PLAN_ADMISSION = "revoke_plan_admission"
PLAN_KINDS = (KIND_ADMIT_PLAN, KIND_REVOKE_PLAN_ADMISSION)
SCOPE_PLAN = "strategic_plan_admission"
SOURCE_PLAN = "plan_admission"
#: What a plan-admission receipt authorizes; stored on the receipt.
PLAN_AUTHORIZES = (
    "strategic_plan.py admit: emit the memory.phase_lock and memory.write_governed "
    "arguments for this exact plan, candidate digest and proposed-graph digest",
)
#: What a decision-acceptance receipt authorizes; stored on the receipt.
DECISION_AUTHORIZES = ("pec set-decision <id> accepted --actor operator",)
#: Program Execution workspaces live at ``<L9_ROOT>/programs/<program>/``.
PROGRAMS_DIR = "programs"
DECISION_DB = Path("runtime") / "state.sqlite"
#: Hosts whose receipts can be bound to a live session and corroborated by a
#: host-written transcript. Cursor is not one yet (see module docstring).
GRANTABLE_HOSTS = ("claude-code",)
BLOCKED_HOST_ORIGIN = "BLOCKED_HOST_ORIGIN"
#: Transcript ``turnOrigin`` / ``origin.kind`` values that mean a person typed it.
HUMAN_TURN_ORIGINS = frozenset({"human"})
_GH_TIMEOUT_SECONDS = 6

#: Scopes. ``all`` is a cancellation only: it covers every repository and PR.
SCOPE_PR = "pr"
SCOPE_COHORT = "open_cohort"
SCOPE_ALL = "all"
#: A range ("#96 through #99") expands to at most this many pull requests.
MAX_RANGE = 50
#: Pull requests a contextual object ("these PRs") may resolve to.
MAX_CONTEXT_MEMBERS = 25
#: Exchanges (a human turn and the agent's replies) read for conversation context.
CONTEXT_EXCHANGES = 3
#: Only the tail of a long host transcript is read for context.
TRANSCRIPT_TAIL_BYTES = 8 * 1024 * 1024
#: Cancellations kept in the store. A cancellation a later authorization has
#: superseded is dropped first; one still in force is dropped only past this cap.
MAX_REVOCATIONS = 1024
#: Agent reply text read per turn for conversation context.
MAX_AGENT_TURN_CHARS = 16 * 1024
#: Clause text the directed-instruction patterns examine.
MAX_CLAUSE_CHARS = 400

_SLUG = r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*/\.?[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
_SLUG_RE = re.compile(rf"(?<![\w/.@-])(?P<slug>{_SLUG})(?![\w/-])")
_GITHUB_URL_RE = re.compile(rf"https?://(?:www\.)?github\.com/(?P<slug>{_SLUG})(?:/|\b)", re.I)
_GITHUB_REPO_URL = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<name>[A-Za-z0-9_.-]+)",
    re.I,
)
#: Typographic apostrophes and spaces a phone keyboard produces. Folded before
#: parsing (after quoted spans are stripped), so "PR’s" and "don’t" read as
#: "PR's" and "don't".
_FOLD = str.maketrans(
    {
        "’": "'",
        "‘": "'",
        "ʼ": "'",
        "′": "'",
        "＇": "'",
        " ": " ",
        " ": " ",
        " ": " ",
    }
)
#: "PR", "PRs", "PR's", "pull requests".
_PR_NOUN = r"(?:pull[\s-]*requests?|prs?)(?:'s|s')?"
#: One pull-request reference: ``owner/name#12``, ``name#12``, ``#12``, ``PR 12``,
#: ``pull request #12`` or a github.com pull URL. ``name#12`` keeps the repository
#: name it was written with (D3/MC-M16): a bare ``#`` directly after a word is never
#: read as an unqualified ``#12``, so a name can no longer be dropped and the number
#: bound to some other repository.
_PR_REF = re.compile(
    rf"(?:(?<![\w.@/-])(?P<qualified>{_SLUG})#"
    rf"|https?://(?:www\.)?github\.com/(?P<url>{_SLUG})/pulls?/"
    rf"|\b{_PR_NOUN}(?:\s*#)?\s*"
    r"|(?<![\w.@/-])(?P<named>[A-Za-z0-9_][A-Za-z0-9_.-]*)#"
    r"|(?<![\w.-])#)"
    r"(?P<num>[1-9]\d*)\b",
    re.I,
)
#: "#96 through #99", "#96-#99", "96–99", "PRs 96 to 99". A spaced hyphen
#: counts only before another "#" ("#5 - 10 minutes" is not a range).
_RANGE_TAIL = (
    r"(?:\s+(?:through|thru|to)\s+|\s*\.\.\s*|[-–—]|\s+[-–—]\s+(?=#))"
    r"(?:#|(?:prs?|pull[\s-]*requests?)\s*#?)?"
    r"(?P<end>[1-9]\d*)\b"
)
_PR_REF_RANGE = re.compile(rf"{_PR_REF.pattern}(?:{_RANGE_TAIL})?", re.I)
#: List separators. Plain whitespace separates only when the next reference
#: starts with "#", a github.com URL or ``owner/name#`` (M-111: "merge #12 #14 #15");
#: "merge #12 in 5 minutes" never reads "5" as a pull request.
_REF_SEPARATOR = (
    r"(?:\s*,\s*(?:and\s+)?|\s+(?:and/or|and|&|then|plus)\s+"
    rf"|\s+(?=#[1-9]|https?://(?:www\.)?github\.com/|{_SLUG}#[1-9]))"
)
#: Bare numbers continuing a run that opened with a plural PR noun ("PRs 96, 97").
_BARE_CONTINUATION = re.compile(rf"(?:{_REF_SEPARATOR}#?([1-9]\d*)\b)+", re.I)
_BARE_NUMBER = re.compile(r"([1-9]\d*)\b")
_PLURAL_PR_LEAD = re.compile(r"^\s*(?:pull[\s-]*requests|prs)\b", re.I)
_PR_REF_ANON = re.sub(r"\(\?P<\w+>", "(?:", _PR_REF_RANGE.pattern)
_REF_RUN = re.compile(
    rf"(?:{_PR_REF_ANON})(?:{_REF_SEPARATOR}(?:{_PR_REF_ANON}))*",
    re.I,
)
#: A list's repository stated as its lead: "Quantum-L9/.github PRs #41, #42",
#: "in https://github.com/o/n: #1 #2" (M-111). Only before an explicit reference.
_LIST_REPO_LEAD = re.compile(
    rf"^(?:(?:in|on|for|from)\s+)?(?P<repo>https?://(?:www\.)?github\.com/{_SLUG}/?|{_SLUG})"
    rf"(?:'s)?\s*(?:{_PR_NOUN})?\s*[:,]?\s*(?=#[1-9])",
    re.I,
)
_MERGE_VERB = re.compile(r"\bmerg(?:e|es|ing)\b", re.I)
#: Words that may sit between the verb and its object: "merge of PR #1",
#: "merge the PRs #1 and #2". "merge and close PR #3" is deliberately NOT glue.
_GLUE = re.compile(
    r"^(?:\s*(?:(?:of|the|both|all|these|those|then|also|now|please|and\s+(?:then|also))\b"
    r"|them\s*:|,|&))*\s*",
    re.I,
)
#: A cancellation names its object through more words: "cancel the merge
#: authorization for #1", "withdraw my merge instruction on #2".
_REVOKE_GLUE = re.compile(
    r"^(?:\s*(?:(?:of|for|on|to|the|a|an|my|your|our|this|that|both|all|these|those|"
    r"authori[sz]ations?|instructions?|grants?|approvals?|requests?|orders?|commands?|"
    r"go-ahead)\b|them\s*:|,|&))*\s*",
    re.I,
)
#: What may precede the verb in an instruction directed at the agent: a
#: politeness or sequencing word, a permission ("you may"), a first-person
#: authorization ("I authorize the"), or a chain of coordinated verbs ("fix and",
#: "remediate, test and"). A third-person subject ("the report recommends that
#: we merge") never matches: the word before ``merge`` must be a coordinator.
_LEAD_IN = (
    r"(?:please|now|then|also|next|finally|just|kindly|and|&|ok|okay|yes|sure|"
    r"lgtm|approved|looks\s+good(?:\s+to\s+me)?|sounds\s+good|great|perfect|thanks|"
    r"thank\s+you|cool|alright|nice|ship\s+it|"
    r"let'?s|let\s+us|go\s+ahead\s+and|"
    r"(?:can|could|would|will)\s+you(?:\s+please)?|"
    r"you\s+(?:may|can|should|must|are\s+(?:authori[sz]ed|cleared|free)\s+to)|"
    r"i\s+(?:want|need|would\s+like)\s+you\s+to|i'?d\s+like\s+you\s+to)"
)
#: First-person authorization; only these may introduce the noun form
#: ("I authorize the merge of #96").
_AUTHORIZING = (
    r"(?:i\s+(?:authori[sz]e|approve|am\s+authori[sz]ing)(?:\s+you)?(?:\s+to)?|"
    r"(?:authori[sz]ation|approval|go-ahead)\s+(?:granted|given)\s*:?)"
)
_VERB_WORD = r"\b[a-z][a-z-]*\b"
_VERB_CHAIN = (
    rf"(?:{_VERB_WORD}(?:(?:\s*,\s*|\s+(?:and|then|&)\s+){_VERB_WORD})*"
    r"\s*,?\s+(?:and|then|&)\s+)"
)
_MERGE_ADJ = r"(?:(?:eventual|final|actual|subsequent|full|clean|safe)\s+|(?:squash|rebase)[\s-]+)"
#: The imperative verb is "merge"; "merging #96 broke the build" and "the merge
#: of #96 failed" are reports, not orders.
_DIRECTED = re.compile(
    rf"^\s*(?:{_LEAD_IN}\s*[,!:]?\s+)*(?:"
    rf"{_AUTHORIZING}\s+(?:(?:the|a|an)\s+)?{_MERGE_ADJ}?merg(?:e|es|ing)"
    rf"|(?:{_VERB_CHAIN})?{_MERGE_ADJ}?merge"
    r")\b",
    re.I,
)
#: "Fix the CI on #96 and merge it": an imperative clause, coordinated into the
#: merge. Accepted only when it does not open with a subject ("the reviewer
#: … and merge") and carries no reporting verb ("they asked to fix and merge").
_LOOSE_DIRECTED = re.compile(
    rf"^\s*(?:{_LEAD_IN}\s*[,!:]?\s+)*(?P<pre>(?:\S+\s+){{0,12}}?)(?:and|then|&)\s+"
    rf"(?:then\s+)?(?:just\s+|please\s+)?{_MERGE_ADJ}?merge\b",
    re.I,
)
_SUBJECT_START = re.compile(
    r"^\s*(?:the|a|an|i|they|he|she|we|you|someone|somebody|everyone|nobody|reviewers?|"
    r"it|this|that|these|those|there|here|our|their|his|her|its|my|your|copilot|codex|"
    r"bots?|ci|who|which|to|in\s+order|if|when|once|before|after|unless|how|why|whether)\b",
    re.I,
)
#: A leading condition before an imperative: "Once CI is green, merge #96".
_CONDITION_LEAD = re.compile(
    r"^\s*(?:once|when|whenever|after|if|as\s+soon\s+as|provided(?:\s+that)?)\b"
    r"[^,;:?]{1,100},\s*",
    re.I,
)
#: Subordinators that make a merge wait on something: "once CI is green",
#: "after I approve the release", "merge #96 if Legal agrees".
_CONDITION_CONJ = (
    r"(?:once|when|whenever|after|if|as\s+soon\s+as|provided(?:\s+that)?|providing|"
    r"so\s+long\s+as|as\s+long\s+as|assuming(?:\s+that)?|unless)"
)
#: A clause that is nothing but a condition: "After I approve the release" in
#: "After I approve the release, merge #96"; "only after I approve the release"
#: in "Merge #96, but only after I approve the release".
_CONDITION_CLAUSE = re.compile(
    rf"^\s*(?:(?:and|or)\s+)?(?:only\s+)?(?:then\s+)?(?P<conj>{_CONDITION_CONJ})\b(?P<body>.*)$",
    re.I | re.S,
)
#: A sentence after the instruction that restricts it: "But only after …".
_ONLY_CONDITION_SENTENCE = re.compile(
    rf"^\s*(?:but\s+)?only\s+(?P<conj>{_CONDITION_CONJ})\b(?P<body>.*)$", re.I | re.S
)
#: A condition trailing the merge's objects: "merge #96 after I approve the release".
#: "merge them all at once" is not one.
_TRAILING_CONDITION = re.compile(
    rf"(?:^|(?<=[\s,(]))(?<!\bat\s)(?P<conj>{_CONDITION_CONJ})\b(?P<body>[^;!?]*)", re.I
)
#: "merge #96 and if CI fails tell me": a new verb after "and"/"then" starts the
#: agent's next task; the condition is that task's, not the merge's.
_CONDITION_BREAK = re.compile(
    r"\b(?:and|then|also|&)\s+(?!(?:also\s+|then\s+)?(?:only\b|#|prs?\b|pull\b|\d|"
    r"[\w.-]+/[\w.-]+#|https?:|github\.com))",
    re.I,
)
#: Words that only soften an imperative: "if you can", "when you get a chance",
#: "as soon as possible", "merge #96 after all".
_COURTESY_CONDITION = re.compile(
    r"^(?:all|more|again|any|so|needed|necessary|possible|convenient|applicable|"
    r"you\s+(?:can|could|like|want|wish|please|prefer|get\s+to\s+it|can\s+manage)|"
    r"you(?:'re|\s+are)\s+(?:ready|able|free)|"
    r"you\s+(?:get|have|find)\s+(?:a\s+)?(?:chance|moment|minute|second|time)|"
    r"(?:it'?s|it\s+is)\s+(?:possible|convenient))$",
    re.I,
)
#: The operator, or anyone else, deciding something: never readable from the
#: pull request, so it waits for the operator's next instruction.
_DECISION_CONDITION = re.compile(
    r"\b(?:i|i'm|i've|i'll|i'd|me|my|myself|we|we're|we've|we'll|us|our|"
    r"approv\w*|sign(?:s|ed)?[\s-]+off|sign-?off|green-?light\w*|go-?ahead|"
    r"give[sn]?\s+(?:the\s+|an?\s+)?(?:ok|okay|nod)|ok(?:ay)?(?:s|'s|ed|'d)|"
    r"confirm\w*|agree\w*|decid\w*|decision|says?\s+so|said\s+so|review\w*|"
    r"releas\w*|deploy\w*|launch\w*|announc\w*|ship(?:s|ped|ping)?|legal|"
    r"permission|consent\w*|accept\w*)\b",
    re.I,
)
_READINESS_SUBJECT = (
    r"(?:(?:the|all|all\s+the|its|their|required|status|our)\s+)*"
    r"(?:ci(?:/cd)?|checks?|status\s+checks?|tests?|test\s+suite|builds?|pipelines?|"
    r"workflows?|(?:github\s+)?actions|jobs?|everything|it|they|this|these|those|"
    r"prs?|pull\s+requests?|branch(?:es)?|stack|(?:pr\s*)?#\d+)"
)
_READINESS_STATE = (
    r"(?:green|passing|passed|pass(?:es)?|succeed(?:s|ed)?|successful|clean|done|"
    r"finished|finish(?:es)?|complete(?:d|s)?|ready|mergeable|merge-?ready|ok(?:ay)?|"
    r"good|fine|safe|stable|validated|verified|fixed|resolved|conflict-?free)"
)
#: Readiness the existing board (``pr_board``) proves from the pull request
#: itself: required checks, review threads, conflicts and the stack at the live head.
_READINESS_CONDITION = re.compile(
    r"^(?:"
    rf"{_READINESS_SUBJECT}(?:'s|'re)?(?:\s+(?:is|are|has|have|goes|go|turns?|comes?\s+back|"
    r"gets?|looks?|stays?|been|all|now|fully|everything))*\s+(?:all\s+)?"
    rf"{_READINESS_STATE}"
    rf"|(?:all\s+)?{_READINESS_STATE}"
    r"|(?:the\s+)?(?:checks?|tests?|ci|validation|verification|remediation|"
    r"green\s+(?:ci|checks|build)|ci\s+green|fix(?:es)?\s+lands?)"
    r"|(?:(?:the\s+)?(?:merge\s+)?conflicts?|(?:the\s+)?(?:review\s+)?threads?)\s+"
    r"(?:are|is)\s+resolved"
    r"|you(?:'ve|\s+have|'re|\s+are)?\s+(?:fixed|fix|resolved|resolve|addressed|address|"
    r"finished|finish|completed|complete|repaired|repair|remediated|remediate|rebased|"
    r"rebase|updated|update|done|cleaned\s+up|clean\s+up)"
    r")(?:\s+[\w#/.'-]+){0,8}$",
    re.I,
)
#: "unless CI fails": readiness phrased as its failure.
_UNLESS_FAILURE = re.compile(
    rf"^(?:{_READINESS_SUBJECT}|something|anything)\s+(?:fails?|failed|breaks?|broke|"
    r"(?:is|are|goes|turns)\s+red|(?:has|have)\s+conflicts?)(?:\s+[\w#/.'-]+){0,6}$",
    re.I,
)
CONDITION_READINESS = "readiness"
CONDITION_PENDING_DECISION = "pending_decision"
CONDITION_UNRESOLVABLE = "unresolvable"
_CONDITION_RANK = {
    CONDITION_READINESS: 1,
    CONDITION_PENDING_DECISION: 2,
    CONDITION_UNRESOLVABLE: 3,
}
_REPORTING = re.compile(
    r"\b(?:said|says|say|asked|asks|recommend(?:s|ed)?|suggest(?:s|ed)?|wants?|wanted|"
    r"wrote|writes|comment(?:s|ed)|request(?:s|ed)|propos(?:es|ed)|claim(?:s|ed)?|"
    r"thinks?|thought|would|could|might|whether|if)\b|[?\"]",
    re.I,
)
#: "Ship it: merge #96" — a colon after an interjection does not present material.
_INTERJECTION = re.compile(
    r"^\s*(?:ship\s+it|go|ok|okay|lgtm|approved|yes|sure|decision|instruction|final\s+answer)\s*$",
    re.I,
)
#: "In Quantum-L9/l9-core: merge #12, #14" -- a colon after a bare repository scope
#: introduces the instruction, not presented material (M-111).
_REPO_SCOPE = re.compile(
    rf"^\s*(?:(?:in|on|for)\s+)?(?:https?://(?:www\.)?github\.com/)?{_SLUG}/?\s*$", re.I
)
#: "Can you merge #96?" is a request; "can you merge #96 or should we wait?" and
#: "could you check whether #96 should merge?" are questions.
_POLITE_REQUEST = re.compile(
    r"^\s*(?:please\s+)?(?:can|could|would|will)\s+you\s+(?:please\s+)?(?:go\s+ahead\s+and\s+)?"
    r"(?:\w+\s+(?:and|then)\s+)?merge\b",
    re.I,
)
_QUESTION_WORDS = re.compile(r"\b(?:or|whether|if|should|shall)\b", re.I)
#: "Can you please not merge #96?" / "Could you hold off on merging it?" is a
#: cancellation phrased politely, never a question to skip: a dropped
#: cancellation would leave the earlier authority standing.
_POLITE_CANCEL = re.compile(
    r"^\s*(?:please\s+)?(?:can|could|would|will)\s+you\s+(?:please\s+)?"
    r"(?:not|stop|hold(?:\s+off)?|avoid|refrain|cancel|pause|freeze)\b",
    re.I,
)
#: A deictic object followed by these merges something else into something:
#: "merge them into a single file", "merge it with the helper".
_DEICTIC_OTHER_TARGET = re.compile(
    r"^\s*(?:into|onto|inside|with|together|in\s+(?!order\b)|and\s+(?!then\b))", re.I
)
#: What may follow a bare "these" / "them" / "it" / "both" / "all" when it means
#: pull requests: the end, punctuation, a relative clause, an adverb.
_DEICTIC_CONTINUATION = re.compile(
    rf"^\s*(?:$|[.!?,;:)\]—–-]|{_PR_NOUN}\b|(?:we|you|i|that|which|now|please|too|then|when|"
    r"once|after|if|as|all|both|safely|bottom-?up|first|today|asap|for\s+me|in\s+order|but|so|"
    r"ok|thanks|one\s+by\s+one|in\s+sequence|oldest|again|also|already|just|right|"
    r"whenever|provided|immediately|together\s+now)\b)",
    re.I,
)
#: "all open PRs in <repo>", "every open pull request", "all PRs in <repo>",
#: "all open PR's in https://github.com/<owner>/<name>". The repository is
#: optional; without one the cohort resolves its repository like a bare "#12".
_COHORT_TAIL = re.compile(
    r"^(?:\s*(?:of|the|then|also|now|please|,|and\s+(?:then|also)))*\s*"
    r"(?:(?:all|any|every|each)\s+(?:of\s+)?(?:the\s+)?(?:currently\s+|now\s+|still\s+|remaining\s+)?"
    r"(?P<open1>open\s+)?"
    r"|(?:the\s+)?(?:currently\s+|now\s+|still\s+|remaining\s+)?(?P<open2>open)\s+)"
    rf"{_PR_NOUN}(?![\w#])"
    r"(?:\s+(?:that\s+are\s+)?(?P<open3>open))?"
    r"(?:\s+(?:in|of|on|for|from|under|across|at)\s+(?:the\s+)?(?:repo(?:sitory)?\s+)?"
    r"(?P<repo>[^\s,;]+)(?:\s+(?P<repo_word>repo(?:sitory)?)\b)?)?",
    re.I,
)
#: "cancel all merges in owner/name" — a repository-wide cancellation.
_COHORT_REVOKE_SHORT = re.compile(
    r"^\s*(?:in|for|on|across|of)\s+(?:the\s+)?(?:repo(?:sitory)?\s+)?(?P<repo>[^\s,;]+)",
    re.I,
)
#: An object the conversation established: "these PRs", "them", "it",
#: "everything we just fixed", "all of the green ones".
_DEICTIC = re.compile(
    r"^(?:\s*(?:of|then|also|now|please|,|&|and\s+(?:then|also))\b)*\s*"
    r"(?:(?:all|both|each|every\s+one)\s+(?:of\s+)?)?"
    r"(?:"
    r"(?P<single>it|this\s+one|that\s+one|(?:the|this|that)\s+(?:one|pr|pull[\s-]*request))"
    r"|them|these|those|everything|all|both|the\s+rest|the\s+lot"
    rf"|(?:the|these|those|our|my|your|their|all)\s+(?:[a-z0-9'-]+\s+){{0,3}}?"
    rf"(?:{_PR_NOUN}|ones|changes|fixes|branches|stack|train)"
    r")(?![\w#])",
    re.I,
)
#: A merge verb whose remaining clause names nothing else: "don't merge yet",
#: "no merge.", "without merging". "don't merge main into it" is not bare: it
#: merges a branch, so it cancels no pull request.
_BARE_TAIL = re.compile(
    r"^\s*(?:(?:it|them|this|that|these|those|anything|everything|any|yet|now|today|anymore|"
    r"again|automatically|ever|until|before|after|without|unless|while|once|when|please|"
    r"either|so\s+far|at\s+all|for\s+now|just\s+yet|after\s+all|any\s+more)\b|[.!?,;)\]]|$)",
    re.I,
)
_EVERYTHING = re.compile(
    r"\b(?:anything|everything|any\s+(?:more\s+)?(?:of\s+)?(?:them|prs?|pull[\s-]*requests?)|"
    r"all\s+(?:of\s+)?(?:them|merges))\b",
    re.I,
)
#: "don't merge anything else" limits scope; it cancels nothing.
_SCOPE_LIMIT = re.compile(r"\b(?:else|other|others|besides)\b", re.I)
#: "don't merge until CI is green" is a condition on the merge, not a cancellation.
_CONDITIONAL = re.compile(r"\b(?:until|till|before|unless)\b", re.I)
#: "don't merge until I say so" names no condition a check could meet: it is a stop that
#: holds until the operator lifts it, so it is recorded as a cancellation (fail closed).
_OPEN_ENDED_HOLD = re.compile(
    r"\b(?:until|till)\s+(?:(?:i|we)\s+(?:say|tell|confirm|approve|give|lift|ok|okay)\b"
    r"|(?:you\s+(?:hear|are\s+told)\b)|(?:further\s+notice|told\s+otherwise)\b)",
    re.I,
)
#: Tail words that make an unresolved directed merge worth reporting.
_PR_ISH = re.compile(
    rf"(?:\b(?:{_PR_NOUN}|them|these|those|it|everything|all|open|ones)\b|#\d|github\.com/)",
    re.I,
)
#: A negation that governs the merge verb: only auxiliaries and adverbs may
#: sit between ("don't ever merge", "do not yet merge"). "Don't forget to
#: merge", "no problem, merge" and "not a regular merge" are not cancellations.
_NEGATION = re.compile(
    r"\b(?:don'?t|do\s+not|never|not|without|no|instead\s+of|rather\s+than|"
    r"avoid|refrain\s+from|cannot|can'?t|won'?t|will\s+not|must\s+not|should\s+not|"
    r"shouldn'?t|no\s+longer)"
    r"(?:\s+(?:yet|ever|actually|just|really|please|you|we|i|anyone|it|be|to|even|"
    r"automatically|go\s+ahead\s+and)){0,2}"
    r"\s+(?:(?:squash|rebase)[\s-]+)?merg",
    re.I,
)
#: A cancelling verb whose object is the merge ("cancel the merge of #96",
#: "stop merging"), not a coordinated other object ("cancel the CI run and merge").
_REVOKE_VERB = re.compile(
    r"\b(?:cancel|revoke|withdraw|rescind|retract|abort|halt|stop|hold(?:\s+off)?(?:\s+on)?|"
    r"pause|freeze|suspend|undo|call\s+off)"
    r"(?:\s+(?:the|my|your|our|this|that|these|those|any|all|every|pending|planned|"
    r"scheduled|earlier|previous|auto)){0,2}\s+merg",
    re.I,
)
_QUESTION_LEAD = re.compile(
    r"^\s*(?:should|shall|can|could|may|might|would|will|is|are|was|were|do|does|did|"
    r"have|has|what|when|why|how|who|which|whether)\b",
    re.I,
)
#: Prompt text that the host relayed rather than a person typed. Claude Code
#: delivers these through UserPromptSubmit as well; none of them is an operator.
RELAY_MARKERS = (
    "<task-notification",
    "<wake ",
    "<event source=",
    "<webhook-payload",
    "<<autonomous-loop",
    "[artifact comment sent to claude]",
    "<standing_owner_message",
    "<child-session-event",
    "<untrusted_external_data",
    "<scheduled-task",
    "<cross-session-message",
    # A subagent's or teammate's hand-back, relayed into the parent as a turn
    # (observed 2026-10-16: a hand-back report was read as an operator
    # cancellation of every pending merge).
    "<agent-message",
    "[subagent hand-back]",
)
_STRIP_BLOCKS = (
    re.compile(r"<pasted_content\b[^>]*>.*?</pasted_content[^>]*>", re.I | re.S),
    # The host may stamp the closing tag too: ``</system-reminder id="…">``.
    re.compile(r"<system-reminder\b[^>]*>.*?</system-reminder\b[^>]*>", re.I | re.S),
    re.compile(r"```.*?```", re.S),
    re.compile(r"~~~.*?~~~", re.S),
)
#: Quoted material is being talked about, not said. Straight double quotes,
#: curly quotes, backticks, and a single-quoted *phrase* (an apostrophe inside
#: a word such as "don't" has no opening delimiter and is left alone).
_STRIP_QUOTES = (
    re.compile(r'"[^"\n]*"'),
    re.compile(r"“[^”\n]*”"),
    re.compile(r"‘[^’\n]*’(?!\w)"),
    re.compile(r"`[^`\n]*`"),
    re.compile(r"(?:^|(?<=[\s:(\[,]))'[^'\n]*'(?=$|[\s.,;:!?)\]])", re.M),
)
_BLOCKQUOTE = re.compile(r"^[ \t]*>.*$", re.M)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
#: Clause boundaries inside a sentence. A colon marks presented material: what
#: follows "the report says:" is quoted, whatever its mood.
_CLAUSE_SPLIT = re.compile(
    r"\s*;\s*|:\s+|,?\s+(?:but|however|whereas|while|instead|although|except|yet)\s+"
    r"|,\s+(?=(?:do\s+not|don'?t|never)\b)"
    r"|,\s+(?=(?:(?:please|then|just|instead|now)\s+)?merge\b)"
    r"|\s+[—–]\s+|\s+--\s+",
    re.I,
)
#: Agent-text sentences whose references are not put forward as ready: a
#: negation, a red or draft state, an unrelated or excluded PR.
_CONTEXT_EXCLUDE = re.compile(
    r"\b(?:not|never|no|don'?t|isn'?t|aren'?t|won'?t|red|fail(?:s|ed|ing)?|draft|blocked|"
    r"blocking|broken|excluded?|skip(?:ped)?|unrelated|closed|external|pending|wait(?:ing)?)\b",
    re.I,
)
#: GitHub issue-closing keywords: "Closes #45" names an issue.
_CLOSING_KEYWORD = re.compile(r"\b(?:close[sd]?|fix|fixes|resolve[sd]?)\s*:?\s*$", re.I)
_CONTEXT_SENTENCE = re.compile(r"(?<=[.!?;])\s+|\n+")
#: A bare "#12" after these words numbers something other than a pull request.
_NOT_A_PR_BEFORE = re.compile(
    r"(?:issues?|steps?|items?|phases?|lines?|options?|todos?|rows?|no\.|number|finding|f)\s*$",
    re.I,
)


# --- prompt parsing ----------------------------------------------------------


def fold_text(text: str) -> str:
    """Typographic apostrophes and spaces folded to ASCII."""
    return text.translate(_FOLD)


def sanitize_prompt(text: str) -> str | None:
    """Prompt text that may carry an operator instruction, or None when relayed.

    Pasted blocks, system reminders, fenced code, block quotes and quoted spans
    are removed: text copied from a repository file, a PR comment, a report or a
    tool result is not an instruction even when the operator pasted or quoted it.
    Typographic apostrophes are folded only after quoted spans are gone, so a
    curly-quoted phrase is still stripped and "PR’s" / "don’t" still parse.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    folded = text.casefold()
    if any(marker in folded for marker in RELAY_MARKERS):
        return None
    cleaned = text
    for pattern in _STRIP_BLOCKS:
        cleaned = pattern.sub(" ", cleaned)
    cleaned = _BLOCKQUOTE.sub(" ", cleaned)
    for pattern in _STRIP_QUOTES:
        cleaned = pattern.sub(" ", cleaned)
    return fold_text(cleaned)


def repo_from_token(token: str | None) -> str | None:
    """``owner/name`` from ``owner/name`` or a github.com URL, else None."""
    if not token:
        return None
    text = token.strip().strip("<>()[]{}\"'").rstrip(".,;:!?)]}>")
    match = _GITHUB_REPO_URL.match(text)
    if match:
        owner, name = match.group("owner"), match.group("name")
    elif re.fullmatch(_SLUG, text):
        owner, _, name = text.partition("/")
    else:
        return None
    name = name.removesuffix(".git").rstrip(".")
    slug = f"{owner}/{name}"
    return slug if re.fullmatch(_SLUG, slug) else None


def repo_from_cwd(cwd: str | None) -> str | None:
    """``owner/name`` of the GitHub ``origin`` remote at ``cwd``, else None."""
    if not cwd:
        return None
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(cwd), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    url = proc.stdout.strip()
    match = re.search(rf"github\.com[:/](?P<slug>{_SLUG})(?:\.git)?/?$", url, re.I)
    if not match:
        return None
    return match.group("slug").removesuffix(".git")


def plausible_repo(slug: str, known_owners: frozenset[str] = frozenset()) -> bool:
    """A bare ``owner/name`` that reads as a repository, not prose or a path.

    "CI/CD", "and/or" and "ops/autonomy" are not repositories. A slug counts when
    its owner is already known (the workspace remote, a URL, a qualified
    reference) or its name looks like a repository name (a hyphen, dot or digit).
    """
    owner, _, name = slug.partition("/")
    if not owner or not name:
        return False
    if owner.casefold() in known_owners:
        return True
    return bool(re.search(r"[-.\d]", name))


def _slug_candidates(text: str, known_owners: frozenset[str] = frozenset()) -> list[str]:
    found: list[str] = []
    for match in _GITHUB_URL_RE.finditer(text):
        found.append(match.group("slug"))
    for match in _SLUG_RE.finditer(text):
        slug = match.group("slug")
        owner, _, name = slug.partition("/")
        # A bare "owner/name" token; path-like fragments ("ops/autonomy") read
        # the same, so a slug must look like a repository, not a directory.
        if owner.startswith(".") or name in {"", "."} or "." in owner:
            continue
        if re.search(r"\.(?:py|md|json|ya?ml|sh|toml|txt|js|ts)$", name, re.I):
            continue
        if not plausible_repo(slug, known_owners):
            continue
        found.append(slug)
    unique: list[str] = []
    for slug in found:
        if slug.casefold() not in {item.casefold() for item in unique}:
            unique.append(slug)
    return unique


def _known_owners(text: str, *repos: str | None) -> frozenset[str]:
    owners = {slug.partition("/")[0].casefold() for slug in _github_url_slugs(text)}
    owners.update(repo.partition("/")[0].casefold() for repo in repos if repo)
    return frozenset(owners)


def _github_url_slugs(text: str) -> list[str]:
    return [match.group("slug") for match in _GITHUB_URL_RE.finditer(text)]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_SPLIT.split(text) if part and part.strip()]


def _clauses(sentence: str) -> list[tuple[str, bool]]:
    """``(clause, presented)`` pairs; ``presented`` marks text after a colon."""
    parts: list[tuple[str, bool]] = []
    position = 0
    presented = False
    for match in _CLAUSE_SPLIT.finditer(sentence):
        chunk = sentence[position : match.start()].strip()
        if chunk:
            parts.append((chunk, presented))
        presented = (
            match.group(0).strip().startswith(":")
            and not _INTERJECTION.match(chunk)
            and not _REPO_SCOPE.match(chunk)
        )
        position = match.end()
    tail = sentence[position:].strip()
    if tail:
        parts.append((tail, presented))
    return parts


_NEGATED_LEAD = re.compile(r"\s*(?:not|n'?t)\b", re.I)


def _is_question(sentence: str) -> bool:
    """A question mark, or an inverted auxiliary ("should we merge …").

    "Do not merge …" / "Don't merge …" start with an auxiliary too but are
    negative imperatives, read as cancellations rather than skipped.
    """
    stripped = sentence.strip()[:MAX_CLAUSE_CHARS]
    if _POLITE_CANCEL.match(stripped) and _is_negative(stripped):
        return False
    if _POLITE_REQUEST.match(stripped) and not _QUESTION_WORDS.search(stripped):
        return False
    if stripped.endswith("?"):
        return True
    # "When the checks pass, merge #96": a leading condition is not a question.
    for _ in range(3):
        condition = _CONDITION_LEAD.match(stripped)
        if not condition:
            break
        stripped = stripped[condition.end() :]
    lead = _QUESTION_LEAD.match(stripped)
    if not lead:
        return False
    return not _NEGATED_LEAD.match(stripped[lead.end() :])


def _is_negative(clause: str) -> bool:
    head = clause[:MAX_CLAUSE_CHARS]
    return bool(_NEGATION.search(head) or _REVOKE_VERB.search(head))


#: ``repo_source`` of a reference whose written repository name resolved to no single
#: ``owner/name``: such a reference records nothing, for authorization or cancellation.
UNRESOLVED_NAME = "unresolved_name"


class RepoName(str):
    """A repository written by name only (``l9-meta-injector#227``), not yet resolved.

    It binds only to the one ``owner/name`` whose name it is exactly
    (:func:`_repo_by_exact_name`); when none or several match, the reference records
    nothing (§6.2.15 item 4: "a name that resolves to none records nothing").
    """


def _ref_repo(match: re.Match[str], known_owners: frozenset[str]) -> str | None:
    """The repository a reference carries; an implausible "and/or#96" carries none."""
    if match.group("url"):
        return match.group("url")
    qualified = match.group("qualified")
    if qualified and plausible_repo(qualified, known_owners):
        return qualified
    named = match.group("named")
    if named:
        return RepoName(named.rstrip("."))
    return None


def _repo_by_exact_name(
    name: str, prompt_slugs: list[str], context: ConversationContext | None, cwd: str | None
) -> str | None:
    """The one ``owner/name`` among the known repositories whose name is ``name``."""
    wanted = name.casefold()
    candidates = list(prompt_slugs) + list(context.repos if context else [])
    if cwd:
        candidates.append(cwd)
    exact = {
        repo.casefold(): repo
        for repo in (repo_from_token(c) for c in candidates)
        if repo and repo.partition("/")[2].casefold() == wanted
    }
    return next(iter(exact.values())) if len(exact) == 1 else None


def _refs_in_run(
    run: str, known_owners: frozenset[str] = frozenset()
) -> list[tuple[str | None, int]]:
    """Every reference in ``run``; a range ("#96 through #99") yields each member."""
    refs: list[tuple[str | None, int]] = []
    for match in _PR_REF_RANGE.finditer(run):
        repo = _ref_repo(match, known_owners)
        start = int(match.group("num"))
        refs.append((repo, start))
        end = match.group("end")
        if end and start < int(end) <= start + MAX_RANGE:
            refs.extend((repo, number) for number in range(start + 1, int(end) + 1))
    return refs


def _context_refs(texts: list[str]) -> list[tuple[str | None, int]]:
    """Pull-request references the conversation put forward, in order, deduplicated.

    Only what a sentence offers as ready counts: a sentence carrying a negation
    or a red, draft, blocked, closed, unrelated or external state contributes
    nothing ("#99 is a draft - do NOT merge"), and an issue-closing keyword
    ("Closes #45") names an issue. A bare ``#12`` after "issue", "step", "item"
    … numbers something else. A bare reference takes the repository of its
    message when that message names exactly one. Each turn is read up to
    ``MAX_AGENT_TURN_CHARS``.
    """
    found: list[tuple[str | None, int]] = []
    for raw in texts:
        text = fold_text(raw[:MAX_AGENT_TURN_CHARS])
        slugs = _repo_mentions(text)
        own = slugs[0] if len(slugs) == 1 else None
        known = frozenset(slug.partition("/")[0].casefold() for slug in slugs)
        for sentence in _CONTEXT_SENTENCE.split(text):
            if not sentence or _CONTEXT_EXCLUDE.search(sentence):
                continue
            found.extend(_sentence_refs(sentence, own, known))
    return _dedupe_refs(found)


def _sentence_refs(
    sentence: str, own: str | None, known: frozenset[str]
) -> list[tuple[str | None, int]]:
    found: list[tuple[str | None, int]] = []
    for match in _PR_REF_RANGE.finditer(sentence):
        before = sentence[max(0, match.start() - 16) : match.start()]
        if _CLOSING_KEYWORD.search(before):
            continue
        carried = _ref_repo(match, known)
        if not carried and match.group(0).startswith("#") and _NOT_A_PR_BEFORE.search(before):
            continue
        if isinstance(carried, RepoName):
            # A name binds only to its own message's repository of that exact name.
            if not own or own.partition("/")[2].casefold() != carried.casefold():
                continue
            repo: str | None = own
        else:
            repo = repo_from_token(carried) or own
        start = int(match.group("num"))
        numbers = [start]
        end = match.group("end")
        if end and start < int(end) <= start + MAX_RANGE:
            numbers.extend(range(start + 1, int(end) + 1))
        found.extend((repo, number) for number in numbers)
    return found


def _dedupe_refs(found: list[tuple[str | None, int]]) -> list[tuple[str | None, int]]:
    unique: list[tuple[str | None, int]] = []
    keys: set[tuple[str | None, int]] = set()
    for repo, number in found:
        key = (repo.casefold() if repo else None, number)
        if key in keys:
            continue
        # A bare "#12" already known with its repository adds nothing.
        if repo is None and any(n == number for _, n in unique):
            continue
        keys.add(key)
        unique.append((repo, number))
    return unique[:MAX_CONTEXT_MEMBERS]


def _repo_mentions(text: str) -> list[str]:
    """Repositories a conversation turn names: URLs, qualified refs, and slugs
    that read as a repository rather than prose or a directory path."""
    found: list[str] = list(_github_url_slugs(text))
    for match in _PR_REF.finditer(text):
        qualified = match.group("qualified")
        if qualified and plausible_repo(qualified):
            found.append(qualified)
    anchored = frozenset(slug.partition("/")[0].casefold() for slug in found)
    found.extend(_slug_candidates(text, anchored))
    unique: list[str] = []
    for slug in found:
        repo = repo_from_token(slug)
        if repo and repo.casefold() not in {item.casefold() for item in unique}:
            unique.append(repo)
    return unique


class ConversationContext:
    """Pull requests and repositories the conversation has established.

    ``latest_refs`` are the references the agent put forward in its replies to
    the last human turn — what "these PRs" points at. ``recent_refs`` and
    ``repos`` span the last few exchanges; ``human_repos`` are the repositories
    the operator's own turns named. Read from the host-written transcript at
    recording time.
    """

    def __init__(
        self,
        latest_refs: list[tuple[str | None, int]] | None = None,
        recent_refs: list[tuple[str | None, int]] | None = None,
        repos: list[str] | None = None,
        human_repos: list[str] | None = None,
    ) -> None:
        self.latest_refs = list(latest_refs or [])
        self.recent_refs = list(recent_refs or [])
        self.repos = list(repos or [])
        self.human_repos = list(human_repos or [])

    def members(self) -> list[tuple[str | None, int]]:
        return self.latest_refs or self.recent_refs


def _single(repos: list[str]) -> str | None:
    unique = {repo.casefold(): repo for repo in repos}
    return next(iter(unique.values())) if len(unique) == 1 else None


def _resolve_repo(
    explicit: str | None,
    sentence_slugs: list[str],
    prompt_slugs: list[str],
    cwd_repo: str | None,
    *,
    context: ConversationContext | None = None,
    number: int | None = None,
    cohort: bool = False,
) -> tuple[str | None, str | None]:
    """``(repository, where it came from)``; ``(None, None)`` when unresolvable.

    The operator's words first (the reference, its sentence, the prompt), then
    a qualified reference to that exact number in the conversation, then the
    workspace remote, then the one repository the operator's own turns named.
    Only for a single pull request does the one repository the whole
    conversation discusses decide; agent text never names a cohort's repository.
    """
    if isinstance(explicit, RepoName):
        # A repository written by name binds to that name or to nothing: never to the
        # prompt's other repository, the conversation's or the workspace's (D3/MC-M16).
        named = _repo_by_exact_name(explicit, prompt_slugs, context, cwd_repo)
        return (named, "prompt") if named else (None, UNRESOLVED_NAME)
    if explicit:
        return repo_from_token(explicit) or explicit, "prompt"
    if len(sentence_slugs) == 1:
        return repo_from_token(sentence_slugs[0]) or sentence_slugs[0], "prompt"
    if len(prompt_slugs) == 1:
        return repo_from_token(prompt_slugs[0]) or prompt_slugs[0], "prompt"
    if context is not None and number is not None and not cohort:
        qualified = _single([repo for repo, n in context.recent_refs if n == number and repo])
        if qualified:
            return qualified, "conversation"
    if cwd_repo:
        return cwd_repo, "workspace"
    if context is None:
        return None, None
    named = _single(context.human_repos)
    if named:
        return named, "conversation"
    if not cohort:
        discussed = _single(context.repos)
        if discussed:
            return discussed, "conversation"
    return None, None


def _repo_by_name(
    word: str | None, prompt_slugs: list[str], context: ConversationContext | None, cwd: str | None
) -> str | None:
    """A repository written by name only ("in the l9-graphiti-memory repo")."""
    if not word:
        return None
    wanted = word.strip().strip(".,;:!?").casefold()
    if not wanted:
        return None
    candidates = (
        list(prompt_slugs) + list(context.repos if context else []) + ([cwd] if cwd else [])
    )
    exact = {c.casefold(): c for c in candidates if c.partition("/")[2].casefold() == wanted}
    if len(exact) == 1:
        return next(iter(exact.values()))
    partial = {c.casefold(): c for c in candidates if wanted in c.partition("/")[2].casefold()}
    return next(iter(partial.values())) if len(partial) == 1 else None


def _cohort_repo(match: re.Match[str]) -> tuple[str | None, str | None]:
    """(slug-or-url repository, name-only word) of a cohort match's repository slot."""
    token = match.group("repo")
    if not token:
        return None, None
    repo = repo_from_token(token)
    if repo:
        return repo, None
    return None, token


def _objects_after(
    tail: str, *, glue: re.Pattern[str], known_owners: frozenset[str] = frozenset()
) -> tuple[re.Match[str] | None, list[tuple[str | None, int]]]:
    """(cohort match, PR refs) named right after a merge verb; both empty when none.

    A cohort match counts only when it says "open" or names a repository;
    "merge all the PRs" is a contextual object, not a cohort. A run that opens
    with a plural PR noun carries bare numbers ("PRs 96, 97 and 98").
    """
    cohort, refs, _residue = _object_run(tail, glue=glue, known_owners=known_owners)
    return cohort, refs


def _object_run(
    tail: str, *, glue: re.Pattern[str], known_owners: frozenset[str] = frozenset()
) -> tuple[re.Match[str] | None, list[tuple[str | None, int]], str]:
    """:func:`_objects_after` plus the text left after the reference run (PROTO-SWARM).

    The residue lets the caller see a list cut short by an entry that is not a pull
    request ("merge #12, #14, 1x5"); it is empty when there is no run.
    """
    cohort = _COHORT_TAIL.match(tail)
    if cohort and (
        cohort.group("open1")
        or cohort.group("open2")
        or cohort.group("open3")
        or cohort.group("repo")
    ):
        return cohort, [], ""
    stripped = glue.match(tail)
    rest = tail[stripped.end() :] if stripped else tail
    # M-111: "merge Quantum-L9/.github PRs #41, #42" -- the list states its repository once.
    lead_repo: str | None = None
    lead = _LIST_REPO_LEAD.match(rest)
    if lead:
        token = lead.group("repo").rstrip("/")
        candidate = repo_from_token(token) or token
        if plausible_repo(candidate, known_owners):
            lead_repo = candidate
            rest = rest[lead.end() :]
    run = _REF_RUN.match(rest)
    if not run:
        return None, [], ""
    refs = _refs_in_run(run.group(0), known_owners)
    end = run.end()
    if refs and _PLURAL_PR_LEAD.match(run.group(0)):
        more = _BARE_CONTINUATION.match(rest, run.end())
        if more:
            repo = refs[-1][0]
            refs.extend((repo, int(n)) for n in _BARE_NUMBER.findall(more.group(0)))
            end = more.end()
    return None, _carry_list_repo(refs, lead_repo), rest[end:]


#: PROTO-SWARM item 2: the entry a list separator introduces after a reference run. An
#: entry joined by a comma, "and", "&" or "plus" that carries a digit or "#" was meant as
#: a pull request; one joined by plain whitespace counts only when it opens with "#".
_LIST_ENTRY_AFTER = re.compile(
    r"(?:\s*,\s*(?:and\s+)?|\s+(?:and/or|and|&|plus)\s+)(?P<tok>[^\s,;]+)"
    r"|\s+(?P<hash>#[^\s,;]*)",
    re.I,
)


def _unparsed_list_entry(residue: str) -> str | None:
    """The list entry that cut a reference run short, else None (PROTO-SWARM item 2).

    ``merge #12, #14, 1x5, #15`` leaves ", 1x5, #15": "1x5" is named. A residue that
    continues in words ("in 5 minutes", "and then close #20") names nothing.
    """
    match = _LIST_ENTRY_AFTER.match(residue)
    if not match:
        return None
    token = (match.group("hash") or match.group("tok") or "").rstrip(".:!?)")
    if match.group("hash") or "#" in token or re.search(r"\d", token):
        return token or None
    return None


def _unparsed_list_line(text: str, known_owners: frozenset[str] = frozenset()) -> str | None:
    """The entry of a list line that is not a pull request, else None (PROTO-SWARM item 2).

    Applies to a line :func:`_list_refs` could not read: one that opens with a reference
    or a bullet and names a pull request (``- #5x2``, ``#335, #3o8, #311``).
    """
    bullet = _LIST_BULLET.match(text)
    rest = _LIST_BULLET.sub("", text.strip(), count=1).strip()
    rest = rest[: _LIST_END.search(rest).start()] if rest else rest  # type: ignore[union-attr]
    lead = _LIST_REPO_LEAD.match(rest)
    if lead:
        rest = rest[lead.end() :]
    if not rest:
        return None
    run = _REF_RUN.match(rest)
    if run:
        return _unparsed_list_entry(rest[run.end() :])
    if (bullet or rest.startswith("#")) and re.search(r"#|\d", rest):
        return rest.split()[0].rstrip(".,;:!?)")
    return None


def _carry_list_repo(
    refs: list[tuple[str | None, int]], lead_repo: str | None = None
) -> list[tuple[str | None, int]]:
    """A repository stated once in a list applies to its bare members (M-111).

    ``owner/name#101, #102`` binds #102 to ``owner/name``; a list led by a repository
    (``owner/name PRs #1, #2``) binds every bare member to it. A member that states its
    own repository keeps it, and its repository carries to the bare members after it.
    Nothing is carried backwards and nothing is inferred beyond the operator's text.
    """
    carried = lead_repo
    out: list[tuple[str | None, int]] = []
    for repo, number in refs:
        if repo:
            carried = repo
        out.append((repo or carried, number))
    return out


def condition_status(conj: str, body: str) -> str | None:
    """How a merge's condition is met: ``readiness``, ``pending_decision``,
    ``unresolvable``, or None when the words only soften the imperative.

    Readiness is what the existing readiness board proves from the pull request
    (required checks, threads, conflicts). A decision by the operator or anyone
    else cannot be read from the pull request; neither can a condition this
    reader does not understand. Neither is ever read as permission to merge now.
    """
    text = re.sub(r"\s+", " ", body[:MAX_CLAUSE_CHARS]).strip().strip(" ,.:-").lower()
    text = re.sub(r"^(?:that|then)\s+", "", text)
    if _COURTESY_CONDITION.match(text):
        return None
    if _DECISION_CONDITION.search(text):
        return CONDITION_PENDING_DECISION
    if conj.strip().lower() == "unless":
        return CONDITION_READINESS if _UNLESS_FAILURE.match(text) else CONDITION_UNRESOLVABLE
    if _READINESS_CONDITION.match(text):
        return CONDITION_READINESS
    return CONDITION_UNRESOLVABLE


def _condition_reason(status: str, text: str) -> str:
    if status == CONDITION_READINESS:
        return (
            f"waits on readiness ({text}); authorized once the readiness board proves it at "
            "the live head"
        )
    if status == CONDITION_PENDING_DECISION:
        return (
            f"waits on a decision that cannot be read from the pull request ({text}); not "
            "authorized until the operator's next instruction says it is met"
        )
    return (
        f"waits on a condition that cannot be verified ({text}); not authorized until the "
        "operator's next instruction says it is met"
    )


def merge_condition(found: list[tuple[str, str]]) -> dict[str, str] | None:
    """The instruction's condition from every ``(conjunction, body)`` governing it.

    The most restrictive status wins: one decision among readiness conditions
    still waits on that decision.
    """
    statuses: list[tuple[str, str]] = []
    for conj, body in found:
        status = condition_status(conj, body)
        if status is not None:
            phrase = re.sub(r"\s+", " ", f"{conj} {body[:MAX_CLAUSE_CHARS]}").strip(" ,.;:")
            statuses.append((status, phrase[:EXCERPT_CHARS]))
    if not statuses:
        return None
    worst = max(statuses, key=lambda pair: _CONDITION_RANK[pair[0]])[0]
    text = "; ".join(phrase for _, phrase in statuses)
    return {"status": worst, "text": text, "reason": _condition_reason(worst, text)}


def _leading_conditions(text: str) -> tuple[int, list[tuple[str, str]]]:
    """Offset past every leading condition of ``text``, and those conditions."""
    offset = 0
    found: list[tuple[str, str]] = []
    for _ in range(3):
        condition = _CONDITION_LEAD.match(text[offset:])
        if not condition:
            break
        words = condition.group(0).strip().rstrip(",").strip()
        conj = re.match(r"(?i)as\s+soon\s+as|provided(?:\s+that)?|\w+", words)
        if conj:
            found.append((conj.group(0), words[conj.end() :]))
        offset += condition.end()
    return offset, found


def _trailing_conditions(tail: str) -> list[tuple[str, str]]:
    """A condition after the merge's objects that governs the merge itself."""
    window = tail[:MAX_CLAUSE_CHARS]
    match = _TRAILING_CONDITION.search(window)
    if not match or _CONDITION_BREAK.search(window[: match.start()]):
        return []
    return [(match.group("conj"), match.group("body"))]


def _condition_clause(clause: str) -> tuple[str, str] | None:
    """``(conjunction, body)`` when ``clause`` is only a condition, else None."""
    match = _CONDITION_CLAUSE.match(clause[:MAX_CLAUSE_CHARS])
    if not match or _MERGE_VERB.search(match.group("body")):
        return None
    return match.group("conj"), match.group("body")


def _clause_condition(
    clauses: list[tuple[str, bool]], index: int, end: int, following: str
) -> dict[str, str] | None:
    """Every condition governing the merge directed in ``clauses[index]``.

    The leading condition inside the clause, condition-only clauses just before
    or after it in the sentence ("After I approve the release, merge #96";
    "merge #96, but only after I approve the release"), a condition trailing its
    objects ("merge #96 once CI is green"), and a next sentence that restricts it
    ("Merge #96. But only after the release is approved.").
    """
    clause = clauses[index][0]
    _, found = _leading_conditions(clause[:MAX_CLAUSE_CHARS])
    before = index - 1
    while before >= 0:
        lead = _condition_clause(clauses[before][0])
        if lead is None:
            break
        found.insert(0, lead)
        before -= 1
    found.extend(_trailing_conditions(clause[end:]))
    after = index + 1
    while after < len(clauses):
        trail = _condition_clause(clauses[after][0])
        if trail is None:
            break
        found.append(trail)
        after += 1
    if after == len(clauses) and following:
        restriction = _ONLY_CONDITION_SENTENCE.match(following[:MAX_CLAUSE_CHARS])
        if restriction and not _MERGE_VERB.search(restriction.group("body")):
            found.append((restriction.group("conj"), restriction.group("body")))
    return merge_condition(found)


def _directed_end(clause: str) -> int | None:
    """Offset just past the merge verb of a clause directed at the agent, else None.

    A leading condition ("once CI is green, merge #96") is looked through to
    find the verb. It is not discarded: :func:`parse_prompt` records it with the
    instruction (:func:`merge_condition`), so it can never become permission to
    merge before it is met.
    """
    offset, _ = _leading_conditions(clause[:MAX_CLAUSE_CHARS])
    text = clause[:MAX_CLAUSE_CHARS][offset:]
    strict = _DIRECTED.match(text)
    if strict:
        return offset + strict.end()
    loose = _LOOSE_DIRECTED.match(text)
    if not loose:
        return None
    pre = loose.group("pre")
    if _SUBJECT_START.match(pre) or _REPORTING.search(pre) or _MERGE_VERB.search(pre):
        return None
    return offset + loose.end()


def _deictic_object(tail: str) -> re.Match[str] | None:
    """A contextual object that names pull requests, not code being merged.

    "merge them into a single file", "merge it with the helper", "merge both
    dictionaries" and "merge these two functions" merge something else.
    """
    deictic = _DEICTIC.match(tail)
    if not deictic:
        return None
    after = tail[deictic.end() :]
    if _DEICTIC_OTHER_TARGET.match(after):
        return None
    names_prs = re.search(
        rf"(?:{_PR_NOUN}|ones|changes|fixes|branches|stack|train)$", deictic.group(0), re.I
    )
    if not names_prs and not _DEICTIC_CONTINUATION.match(after):
        return None
    return deictic


_MERGE_MENTION = re.compile(r"\bmerge\b[^.!?]{0,40}?(?:#\d|\bprs?\b|pull\s+request)", re.I)

#: Ordinary ways to ask for the fleet workflow to finish (CANONICAL_LAW §6.2.15).
#: Each is rewritten to the merge form the parser already reads, so every
#: object, condition, negation and question rule applies to it unchanged.
#: "Run PR remediation on <repo>" asks for the workflow that §6.2.15 defines as
#: remediate-and-merge, so it reads as the open-pull-request cohort.
_RUN_REMEDIATION = re.compile(
    r"\b(?:run|start|launch|kick\s+off|do|perform|execute|begin|finish|complete)\s+"
    r"(?:the\s+|a\s+)?(?:(?:pr|pull[\s-]*requests?)[\s-]+remediation|/?l9-pr-remediation)\b"
    r"(?:\s+(?:on|for|in|against|across|of)\s+(?:the\s+)?(?P<repo>[^\s,;]+?)"
    r"(?:\s+repo(?:sitory)?)?(?=$|[\s,;.!]))?",
    re.I,
)
#: "land the open PRs", "finish and land these".
_LAND = re.compile(
    r"\bland\b(?=\s+(?:all|the|these|those|them|it|every|each|both|#|prs?\b|pull\b))", re.I
)
#: "get these PRs merged", "get them into main".
_GET_MERGED = re.compile(
    r"\bget\s+(?P<obj>(?:(?!\bget\b)[^.;!?]){1,80}?)\s+"
    r"(?:merged|landed|in(?:to)?\s+(?:main|master|the\s+(?:main|default|base)\s+branch))\b",
    re.I,
)


def completion_form(clause: str) -> str:
    """``clause`` with an ordinary fleet-completion phrase read as its merge form.

    "Finish and land the open PRs" reads as "Finish and merge the open PRs";
    "Get these PRs merged" as "merge these PRs"; "Run PR remediation on
    l9-graphiti-memory" as "merge all open PRs in l9-graphiti-memory". A clause
    that asks for the read-only intent ("run PR remediation in diagnose mode")
    is left as it is, so it records nothing.
    """
    if _NO_MERGE_INTENT.search(clause[:MAX_CLAUSE_CHARS]):
        return clause
    run = _RUN_REMEDIATION.search(clause)
    if run:
        target = f" in {run.group('repo').rstrip('.')}" if run.group("repo") else ""
        return f"{clause[: run.start()]}merge all open PRs{target}{clause[run.end() :]}"
    got = _GET_MERGED.search(clause)
    if got:
        return f"{clause[: got.start()]}merge {got.group('obj')}{clause[got.end() :]}"
    return _LAND.sub("merge", clause, count=1)


#: M-111: list lines in an operator prompt.
#: A bullet or numbering a list line may open with.
_LIST_BULLET = re.compile(r"^\s*(?:[-*\u2022+]\s+|\d+[.)]\s+)")
#: A sentence that is only list numbering ("1.") left by sentence splitting.
_LIST_NUMBERING = re.compile(r"^\s*\d+[.)]?\s*$")
#: What may close a list line: punctuation or an ellipsis.
_LIST_END = re.compile(r"[\s.;,\u2026]*$")
#: A batch or eligibility header: "Batch 1", "Wave 2", "Immediately eligible".
_BATCH_HEADER = re.compile(r"\b(?:batch|wave|tranche)\s*#?\d+[a-z]?\b|\beligible\b", re.I)
#: A header that withholds its list: blocked, held, skipped, not or ineligible.
_HEADER_WITHHELD = re.compile(
    r"\b(?:not|no|never|ineligible|blocked|block|hold|held|on\s+hold|skip(?:ped)?|"
    r"exclude[sd]?|excluding|defer(?:red)?|wait(?:ing)?|don'?t|do\s+not|draft|red|"
    r"failing|pending|needs?|requires?|await(?:s|ing)?|review(?:s|ed|ing)?|"
    r"approv\w*|unapproved|todo|tbd|later|maybe|candidates?|stale|rebase\w*|"
    r"conflict\w*|broken|dirty|behind)\b",
    re.I,
)
#: A prompt that limits its merge direction ("Merge #1 only", "do not merge anything
#: else", "just #1"): its batch lines are not directed, whatever they say (auditor
#: finding on #1690). Read on the prompt's own sentences, batch lines excluded.
_MERGE_RESTRICTED = re.compile(
    r"\b(?:only|solely|exclusively|just\s+(?:#|pr|pull)|nothing\s+else|"
    r"(?:anything|everything|any\s+other|all\s+other|the\s+rest)\s+(?:else\s+)?"
    r"(?:else|stays?|waits?|remains?|is\s+on\s+hold|on\s+hold)|no\s+other|"
    r"(?:anything|everything)\s+else|"
    # F2a (auditor, #1690@8fbabf7c): "then hold", "and stop", "leave the rest".
    r"hold|stop|pause|halt|leave\s+(?:the\s+)?(?:rest|others|remaining)|"
    r"no\s+more|that'?s\s+(?:it|all))\b",
    re.I,
)
#: F2 (auditor, #1690@8fbabf7c): a batch line is authorized only by a merge directive that
#: itself reaches past the PR it names: "Merge #335 first", "then the batches", "merge the
#: batches below", "and the rest". A merge of one named PR alone directs no batch.
_BATCH_DIRECTED = re.compile(
    r"\b(?:first|to\s+start|start(?:ing)?\s+with|begin(?:ning)?\s+with|"
    r"(?:then|and|plus)\s+(?:the\s+)?(?:batch(?:es)?|rest|others|remaining|eligible|following|"
    r"next\s+batch(?:es)?)|"
    r"(?:the|these|those|all)\s+(?:eligible\s+)?batch(?:es)?|batch(?:es)?\s+(?:below|above)|"
    r"the\s+following|(?:in|by)\s+batch(?:es)?|batch\s+by\s+batch)\b",
    re.I,
)


def _list_refs(
    text: str, known_owners: frozenset[str] = frozenset()
) -> list[tuple[str | None, int]] | None:
    """The references of a line that is only a list of references, else None (M-111).

    A list may open with a bullet or a number and with its repository
    ("Quantum-L9/.github PRs #1, #2"), and may close with punctuation; anything else on
    the line (a word, a cohort such as "all open PRs") makes it not a list.
    """
    rest = _LIST_BULLET.sub("", text.strip(), count=1).strip()
    rest = rest[: _LIST_END.search(rest).start()] if rest else rest  # type: ignore[union-attr]
    lead_repo: str | None = None
    lead = _LIST_REPO_LEAD.match(rest)
    if lead:
        token = lead.group("repo").rstrip("/")
        candidate = repo_from_token(token) or token
        if not plausible_repo(candidate, known_owners):
            return None
        lead_repo = candidate
        rest = rest[lead.end() :]
    if not rest or not _REF_RUN.fullmatch(rest):
        return None
    refs = _refs_in_run(rest, known_owners)
    return _carry_list_repo(refs, lead_repo) or None


def _batch_line(
    sentence: str, known_owners: frozenset[str] = frozenset()
) -> tuple[str, list[tuple[str | None, int]], bool] | None:
    """``(header, refs, withheld)`` of a "Batch 1: eligible: #1, #2" line, else None.

    The list is what follows the colon that precedes it; numbers inside the header
    ("Eligible after #335 lands") are conditions, never targets.
    """
    stripped = _LIST_BULLET.sub("", sentence, count=1)
    for index in range(len(stripped) - 1, -1, -1):
        if stripped[index] != ":":
            continue
        header, tail = stripped[:index], stripped[index + 1 :]
        refs = _list_refs(tail, known_owners)
        if refs is None:
            continue
        if not _BATCH_HEADER.search(header):
            return None
        return header, refs, bool(_HEADER_WITHHELD.search(header))
    return None


def _unparsed_batch_line(
    sentence: str, known_owners: frozenset[str] = frozenset()
) -> tuple[str, bool] | None:
    """``(token, withheld)`` of a batch line whose list has a non-PR entry, else None.

    PROTO-SWARM item 2: "Batch 1: eligible: #335, #3o8, #311" is a batch line that
    :func:`_batch_line` cannot read; it names "#3o8" instead of dropping the line.
    """
    stripped = _LIST_BULLET.sub("", sentence, count=1)
    for index in range(len(stripped) - 1, -1, -1):
        if stripped[index] != ":":
            continue
        header, tail = stripped[:index], stripped[index + 1 :]
        if not tail.strip().startswith("#"):
            continue
        if not _BATCH_HEADER.search(header):
            return None
        token = _unparsed_list_line(tail, known_owners)
        if token is None:
            return None
        return token, bool(_HEADER_WITHHELD.search(header))
    return None


def _named_numbers(sentences: list[str], known_owners: frozenset[str]) -> list[int]:
    """Every pull-request number the operator's text names, in order (M-111 reporting)."""
    named: list[int] = []
    for sentence in sentences:
        for _repo, number in _sentence_refs(sentence, None, known_owners):
            if number not in named:
                named.append(number)
    return named


def parse_prompt(
    prompt: str,
    *,
    cwd_repo: str | None = None,
    context: ConversationContext | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """``(instructions, notes)`` for ``prompt``.

    Each instruction: ``{"kind": "authorize"|"revoke", "scope": "pr"|"open_cohort"|"all",
    "repo": str|None, "pr": int|None, "excerpt": str, "source": str,
    "repo_source": str|None}``. ``source`` says where the pull request came
    from (``prompt``, ``range``, ``cohort``, ``conversation``, ``all``).

    An authorization is returned only for a clause directed at the agent
    (imperative or first person) that is not presented material. A revocation is
    returned for a clause whose negation governs merging a pull request.
    ``notes`` explain merge intent that resolved to nothing, so the hook can say
    so instead of staying silent.
    """
    cleaned = sanitize_prompt(prompt)
    if cleaned is None:
        return [], []
    known = _known_owners(cleaned, cwd_repo, *(context.repos if context else []))
    prompt_slugs = _slug_candidates(cleaned, known)
    #: References the operator named before the clause being read: the only
    #: antecedents a bare "don't merge it" may take ("Don't merge it, merge #97
    #: instead" never cancels #97).
    preceding: list[tuple[str | None, int]] = []
    found: list[dict[str, Any]] = []
    notes: list[str] = []
    seen: set[tuple[str, str, str | None, int | None]] = set()

    def _add(
        kind: str,
        scope: str,
        repo: str | None,
        pr: int | None,
        text: str,
        source: str,
        repo_source: str | None,
        condition: dict[str, str] | None = None,
    ) -> None:
        key = (kind, scope, repo.casefold() if repo else None, pr)
        if key in seen:
            return
        seen.add(key)
        found.append(
            {
                "kind": kind,
                "scope": scope,
                "repo": repo,
                "pr": pr,
                "excerpt": text.strip()[:EXCERPT_CHARS],
                "source": source,
                "repo_source": repo_source,
                "condition": condition if kind == KIND_AUTHORIZE else None,
            }
        )

    def _refs(
        kind: str,
        refs: list[tuple[str | None, int]],
        text: str,
        source: str,
        sentence_slugs: list[str],
        condition: dict[str, str] | None = None,
    ) -> None:
        for explicit, number in refs:
            repo, where = _resolve_repo(
                explicit,
                sentence_slugs,
                prompt_slugs,
                cwd_repo,
                context=context,
                number=number,
            )
            if where == UNRESOLVED_NAME:
                notes.append(
                    f"{explicit}#{number}: the repository name '{explicit}' resolves to no single "
                    "owner/name, so it binds nothing; restate it as "
                    f"owner/{explicit}#{number}"
                )
                if kind != KIND_AUTHORIZE:
                    # CANONICAL_LAW §6.2.14 item 6: a cancellation with no resolvable
                    # object withdraws every operator authority recorded before it. An
                    # unresolved name never binds a repository, so the cancellation
                    # fails closed as a global stop rather than being dropped (a
                    # dropped cancellation would leave a typo'd subject's
                    # authorization live; audit F-ctope-01).
                    notes.append(
                        f"{explicit}#{number}: the cancellation's repository is unresolved, so "
                        "it withdraws every prior merge authorization (CANONICAL_LAW §6.2.14 "
                        "item 6)"
                    )
                    _add(KIND_REVOKE, SCOPE_ALL, None, None, text, "all", None)
                    continue
            elif repo is None and kind == KIND_AUTHORIZE:
                notes.append(
                    f"#{number}: the repository could not be resolved (name it as owner/name "
                    "or a github.com URL)"
                )
            _add(kind, SCOPE_PR, repo, number, text, source, where, condition)

    def _cohort(
        kind: str,
        match: re.Match[str],
        text: str,
        sentence_slugs: list[str],
        condition: dict[str, str] | None = None,
    ) -> None:
        repo, word = _cohort_repo(match)
        where: str | None = "prompt" if repo else None
        if repo is None and word:
            repo = _repo_by_name(word, prompt_slugs, context, cwd_repo)
            where = "prompt" if repo else None
        if repo is None and not word:
            repo, where = _resolve_repo(
                None, sentence_slugs, prompt_slugs, cwd_repo, context=context, cohort=True
            )
        if repo is None:
            if kind == KIND_AUTHORIZE:
                notes.append(
                    "an open-pull-request cohort was named, but its repository could not be "
                    "resolved (name it as owner/name or a github.com URL)"
                )
            return
        _add(kind, SCOPE_COHORT, repo, None, text, "cohort", where, condition)

    def _context_members(single: bool) -> list[tuple[str | None, int]] | None:
        members = context.members() if context is not None else []
        if not members:
            return None
        if single and len({(r or "").casefold() + f"#{n}" for r, n in members}) != 1:
            return None
        return members

    sentences = _sentences(cleaned)
    #: M-111: sentences read as a list item of an earlier merge line, and batch lines
    #: held until the whole prompt is read (they authorize only under its direction).
    consumed: set[int] = set()
    batches: list[tuple[str, list[tuple[str | None, int]], bool]] = []
    list_headed = False
    #: PROTO-SWARM item 2: (token, text) of directed list entries that are not pull
    #: requests, and (token, line, withheld) of batch lines cut short by one.
    unparsed: list[tuple[str, str]] = []
    unparsed_batches: list[tuple[str, str, bool]] = []
    for position, sentence in enumerate(sentences):
        if position in consumed:
            continue
        batch = _batch_line(sentence, known)
        if batch is not None:
            batches.append((sentence, batch[1], batch[2]))
            continue
        broken = _unparsed_batch_line(sentence, known)
        if broken is not None:
            unparsed_batches.append((broken[0], sentence, broken[1]))
            continue
        if _is_question(sentence):
            continue
        before = len(found)
        sentence_slugs = _slug_candidates(sentence, known)
        sentence_preceding: list[tuple[str | None, int]] = []
        spoken = _clauses(sentence)
        # Ordinary completion phrases read in their merge form (§6.2.15); the
        # receipt keeps the operator's own words as its excerpt.
        clauses = [(completion_form(text), presented) for text, presented in spoken]
        following = sentences[position + 1] if position + 1 < len(sentences) else ""
        for index, (clause, presented) in enumerate(clauses):
            said = spoken[index][0]
            clause_refs = _refs_in_run(clause, known)
            negative = _is_negative(clause)
            if negative:
                _parse_cancellation(
                    clause,
                    sentence_refs=list(sentence_preceding),
                    prompt_refs=list(preceding),
                    sentence_slugs=sentence_slugs,
                    known_owners=known,
                    add=_add,
                    refs=_refs,
                    cohort=_cohort,
                    context_members=_context_members,
                    note=notes.append,
                )
            sentence_preceding.extend(clause_refs)
            preceding.extend(clause_refs)
            if negative or presented:
                continue
            end = _directed_end(clause)
            if end is None:
                continue
            tail = clause[end:]
            condition = _clause_condition(clauses, index, end, following)
            cohort, refs, residue = _object_run(tail, glue=_GLUE, known_owners=known)
            if cohort is not None:
                _cohort(KIND_AUTHORIZE, cohort, said, sentence_slugs, condition)
                continue
            if refs:
                entry = _unparsed_list_entry(residue)
                if entry is not None:
                    unparsed.append((entry, said))
                source = "range" if len(refs) > len(_PR_REF.findall(tail)) else "prompt"
                _refs(KIND_AUTHORIZE, refs, said, source, sentence_slugs, condition)
                continue
            if index == len(clauses) - 1 and sentence.rstrip().endswith(":"):
                # M-111: "Merge these, in this order:" followed by list lines.
                listed: list[tuple[str | None, int]] = []
                for later in range(position + 1, len(sentences)):
                    if _LIST_NUMBERING.match(sentences[later]):
                        consumed.add(later)
                        continue
                    items = _list_refs(sentences[later], known)
                    if items is None:
                        entry = _unparsed_list_line(sentences[later], known)
                        if entry is not None:
                            consumed.add(later)
                            unparsed.append((entry, sentences[later]))
                            continue
                        break
                    consumed.add(later)
                    listed.extend(items)
                if listed:
                    list_headed = True
                    _refs(KIND_AUTHORIZE, listed, said, "list", sentence_slugs, condition)
                    continue
            deictic = _deictic_object(tail)
            if deictic:
                single = bool(deictic.group("single"))
                # "Fix the CI on #96 and merge it": the clause itself names its object.
                named_before = _refs_in_run(clause[:end], known)
                if named_before and (not single or len(named_before) == 1):
                    _refs(KIND_AUTHORIZE, named_before, said, "prompt", sentence_slugs, condition)
                    continue
                members = _context_members(single)
                if members is None:
                    notes.append(
                        f"'{said.strip()[:80]}' refers to pull requests from the conversation, "
                        + (
                            "but more than one is under discussion"
                            if single and context is not None and context.members()
                            else "but no pull request could be found in the recent conversation"
                        )
                    )
                    continue
                _refs(KIND_AUTHORIZE, members, said, "conversation", sentence_slugs, condition)
                continue
            if _PR_ISH.search(tail) and not _DEICTIC.match(tail):
                notes.append(
                    f"'{said.strip()[:80]}' reads as a merge instruction, but no pull request "
                    "or repository could be resolved from it"
                )
        read_as = " ".join(text for text, _ in clauses)
        if len(found) == before and (
            _MERGE_MENTION.search(sentence) or _MERGE_MENTION.search(read_as)
        ):
            notes.append(
                f"'{sentence.strip()[:80]}' mentions merging a pull request but was not read as "
                "a merge instruction; if the operator meant one, nothing was recorded"
            )
    # M-111: a batch line authorizes its list only when this prompt itself directs a
    # merge and cancels nothing; a withheld header ("Blocked:", "not eligible") never does.
    # F2 (auditor, #1690@8fbabf7c): a batch is directed only by an unconditional merge
    # directive that reaches past the PR it names; a conditional directive directs none
    # (a batch may never be less conditioned than the merge it is read from).
    batch_lines = {line for line, _refs_unused, _withheld in batches}
    directives = [
        item
        for item in found
        if item["kind"] == KIND_AUTHORIZE and _BATCH_DIRECTED.search(str(item.get("excerpt") or ""))
    ]
    directing_sentences = [
        sentence
        for sentence in sentences
        if sentence not in batch_lines
        and _MERGE_VERB.search(sentence)
        and _BATCH_DIRECTED.search(sentence)
        and not _is_question(sentence)
        and not _is_negative(sentence)
        and not _refs_in_run(sentence, known)
    ]
    conditional = any(item.get("condition") for item in directives)
    directed = (list_headed or bool(directives) or bool(directing_sentences)) and not conditional
    cancelled = any(item["kind"] == KIND_REVOKE for item in found)
    restricted = any(
        _MERGE_RESTRICTED.search(sentence) for sentence in sentences if sentence not in batch_lines
    )
    cancelled = cancelled or restricted
    for line, refs, withheld in batches:
        if withheld or not directed or cancelled:
            continue
        _refs(KIND_AUTHORIZE, refs, line, "batch", _slug_candidates(line, known))
    # PROTO-SWARM item 2: a directed list is never partially parsed. One entry that is
    # not a pull request refuses every authorization in the prompt and is named;
    # revocations stand, since refusing an authorization never widens authority.
    unparsed.extend(
        (token, line)
        for token, line, withheld in unparsed_batches
        if not (withheld or not directed or cancelled)
    )
    if unparsed:
        found[:] = [item for item in found if item["kind"] != KIND_AUTHORIZE]
        for token, line in unparsed:
            notes.append(
                f"merge instruction refused whole: the list entry '{token}' in "
                f"'{line.strip()[:80]}' is not a pull request reference, so no pull request "
                "in this prompt was authorized; restate the list with every entry as #N"
            )
    # M-111: every pull request the operator named that no instruction bound is said,
    # by number, whenever the prompt carries merge intent. Never silent, never partial.
    if found or notes or batches:
        bound = {item["pr"] for item in found if item["pr"] is not None}
        unbound = [n for n in _named_numbers(sentences, known) if n not in bound]
        if unbound:
            notes.append(
                "pull requests named in this prompt but not bound to any merge instruction, so "
                "nothing was recorded for them: " + ", ".join(f"#{n}" for n in unbound)
            )
    return found, notes


def _parse_cancellation(
    clause: str,
    *,
    sentence_refs: list[tuple[str | None, int]],
    prompt_refs: list[tuple[str | None, int]],
    sentence_slugs: list[str],
    known_owners: frozenset[str],
    add: Callable[..., None],
    refs: Callable[..., None],
    cohort: Callable[..., None],
    context_members: Callable[[bool], list[tuple[str | None, int]] | None],
    note: Callable[[str], None] | None = None,
) -> None:
    """Record a negative clause as the narrowest cancellation that still covers it.

    Named objects first; then, for a bare cancellation ("don't merge it yet"),
    the pull requests the clause names, else those named before it in its
    sentence, else before it in the prompt; then, for a
    contextual object ("don't merge them"), the conversation's; then the one
    repository the clause names; then everything ("stop, don't merge yet").
    Not a cancellation: a merge whose object is something else ("don't merge
    main into it"), a scope limit ("don't merge anything else"), and a bare
    condition ("don't merge until CI is green", "do not merge before that").
    """
    named = False
    bare = False
    contextual = False
    for verb in _MERGE_VERB.finditer(clause[:MAX_CLAUSE_CHARS]):
        tail = clause[verb.end() : MAX_CLAUSE_CHARS]
        match, found = _objects_after(tail, glue=_REVOKE_GLUE, known_owners=known_owners)
        if match is not None:
            cohort(KIND_REVOKE, match, clause, sentence_slugs)
            named = True
            continue
        if found:
            refs(KIND_REVOKE, found, clause, "prompt", sentence_slugs)
            named = True
            continue
        short = _COHORT_REVOKE_SHORT.match(tail)
        if short and verb.group(0).lower() in {"merges", "merging", "merge"}:
            repo = repo_from_token(short.group("repo"))
            if repo:
                add(KIND_REVOKE, SCOPE_COHORT, repo, None, clause, "cohort", "prompt")
                named = True
                continue
        deictic = _DEICTIC.match(tail)
        if deictic and not re.match(r"\s*all\b", tail, re.I):
            contextual = True
        if _BARE_TAIL.match(tail) or deictic or _EVERYTHING.search(tail):
            bare = True
    if named or not bare:
        return
    if _SCOPE_LIMIT.search(clause):
        return
    if _CONDITIONAL.search(clause) and not _OPEN_ENDED_HOLD.search(clause):
        return
    if _EVERYTHING.search(clause):
        add(KIND_REVOKE, SCOPE_ALL, None, None, clause, "all", None)
        return
    own_refs = _refs_in_run(clause, known_owners)
    if not own_refs and not sentence_refs and sentence_slugs:
        # D3/MC-M16, ruled fail-closed (MC-A442): a bare negation in a sentence that
        # names a repository is scoped to that repository and never reaches another
        # repository's pull requests. A contextual object ("don't merge it/them") takes
        # its antecedent when that antecedent is in a repository the sentence names, so
        # "in o/r, don't merge it yet" cancels exactly o/r#13. Otherwise the negation
        # stops every pull request in each repository the sentence names, until it is
        # lifted: "In o/r, don't merge." and "prepare a PR to o/r …; do not merge." are
        # both repository-wide stops, never dropped (a dropped stop would leave every
        # outstanding authorization in that repository live).
        named_repos = [repo for repo in (repo_from_token(s) for s in sentence_slugs) if repo]
        named_keys = {repo.casefold() for repo in named_repos}

        def _in_named(found: list[tuple[str | None, int]]) -> list[tuple[str | None, int]]:
            return [
                (repo, number)
                for repo, number in found
                if repo
                and not isinstance(repo, RepoName)
                and (repo_from_token(repo) or "").casefold() in named_keys
            ]

        if contextual:
            prior = _in_named(prompt_refs)
            if prior:
                refs(KIND_REVOKE, prior, clause, "prompt", sentence_slugs)
                return
            members = _in_named(context_members(False) or [])
            if members:
                refs(KIND_REVOKE, members, clause, "conversation", sentence_slugs)
                return
        if named_repos:
            for repo in dict.fromkeys(named_repos):
                add(KIND_REVOKE, SCOPE_COHORT, repo, None, clause, "cohort", "prompt")
            return
        add(KIND_REVOKE, SCOPE_ALL, None, None, clause, "all", None)
        return
    for candidates in (own_refs, sentence_refs, prompt_refs):
        if candidates:
            refs(KIND_REVOKE, candidates, clause, "prompt", sentence_slugs)
            return
    members = context_members(False) if contextual else None
    if members:
        refs(KIND_REVOKE, members, clause, "conversation", sentence_slugs)
        return
    slugs = _slug_candidates(clause, known_owners)
    if len(slugs) == 1 and repo_from_token(slugs[0]):
        add(KIND_REVOKE, SCOPE_COHORT, repo_from_token(slugs[0]), None, clause, "cohort", "prompt")
        return
    add(KIND_REVOKE, SCOPE_ALL, None, None, clause, "all", None)


def parse_instructions(
    prompt: str,
    *,
    cwd_repo: str | None = None,
    context: ConversationContext | None = None,
) -> list[dict[str, Any]]:
    """Explicit merge instructions in ``prompt``, authorizations and revocations.

    The instruction half of :func:`parse_prompt`. A PR instruction whose
    repository cannot be resolved is still returned with ``repo: None``; it
    binds nothing.
    """
    return parse_prompt(prompt, cwd_repo=cwd_repo, context=context)[0]


# --- conversation context ------------------------------------------------------


def _is_typed_human_record(record: dict[str, Any]) -> bool:
    if record.get("type") != "user" or "toolUseResult" in record:
        return False
    if record.get("isMeta") or record.get("isSidechain"):
        return False
    message = record.get("message")
    if not isinstance(message, dict) or message.get("role") != "user":
        return False
    return _record_is_human_turn(record) is True


def _is_relayed_record(record: dict[str, Any]) -> bool:
    """A user-role turn the host relayed (marked non-human), not a tool result."""
    if record.get("type") != "user" or "toolUseResult" in record:
        return False
    if record.get("isMeta") or record.get("isSidechain"):
        return False
    return _record_is_human_turn(record) is False


def _assistant_text(record: dict[str, Any]) -> str:
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return ""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            str(part.get("text") or "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return ""


def _read_tail(path: Path) -> list[str] | None:
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            start = max(0, size - TRANSCRIPT_TAIL_BYTES)
            handle.seek(start)
            raw = handle.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    lines = raw.splitlines()
    return lines[1:] if start > 0 else lines


def conversation_context(
    transcript_path: str | Path | None,
    session_id: str,
    *,
    current_prompt: str | None = None,
    exchanges: int = CONTEXT_EXCHANGES,
) -> ConversationContext | None:
    """What the session's conversation has established, from the host transcript.

    Only typed human turns and the agent's visible replies count: tool results,
    relayed turns, meta records and sidechains are not conversation. The current
    prompt, if the host already wrote it, is not its own context. None when the
    transcript cannot be read.
    """
    if not transcript_path or not session_id:
        return None
    lines = _read_tail(Path(str(transcript_path)).expanduser())
    if lines is None:
        return None
    turns: list[tuple[str, str]] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(record, dict) or str(record.get("sessionId") or "") != session_id:
            continue
        if _is_typed_human_record(record):
            text = _record_text(record)
            if text:
                turns.append(("human", text))
            continue
        if _is_relayed_record(record):
            # A webhook, task notification or cross-session message closes the
            # exchange: the agent's reply to it is not what "these PRs" means.
            turns.append(("relay", ""))
            continue
        text = _assistant_text(record)
        if text:
            turns.append(("agent", text))
    if current_prompt:
        digest = prompt_digest(current_prompt)
        current = _normalized(current_prompt)
        while (
            turns
            and turns[-1][0] == "human"
            and (prompt_digest(turns[-1][1]) == digest or _normalized(turns[-1][1]) == current)
        ):
            turns.pop()
    grouped: list[list[tuple[str, str]]] = []
    for role, text in turns:
        if role in {"human", "relay"} or not grouped:
            grouped.append([])
        grouped[-1].append((role, text))
    # Exchanges a relayed turn opened are not conversation with the operator.
    conversational = [group for group in grouped if group[0][0] != "relay"]
    recent = conversational[-exchanges:] if exchanges > 0 else []
    latest_agent = [text for role, text in (recent[-1] if recent else []) if role == "agent"]
    recent_texts = [text for exchange in recent for role, text in exchange if text]
    human_texts = [text for exchange in recent for role, text in exchange if role == "human"]
    return ConversationContext(
        latest_refs=_context_refs(latest_agent),
        recent_refs=_context_refs(recent_texts),
        repos=_mentioned_repos(recent_texts),
        human_repos=_mentioned_repos(human_texts),
    )


def _mentioned_repos(texts: list[str]) -> list[str]:
    """Repositories named in ``texts``, most recent first."""
    repos: list[str] = []
    for text in reversed(texts):
        for repo in _repo_mentions(fold_text(text[:MAX_AGENT_TURN_CHARS])):
            if repo.casefold() not in {item.casefold() for item in repos}:
                repos.append(repo)
    return repos


# --- host provenance -----------------------------------------------------------


def host_provenance(host: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    """The hook payload's own provenance, or None when the payload is not one.

    Claude Code's ``UserPromptSubmit`` carries ``session_id`` and
    ``transcript_path``; Cursor's ``beforeSubmitPrompt`` carries
    ``conversation_id`` and ``generation_id``. A payload that does not name the
    event, or lacks the session identity, is not a host prompt event.
    """
    if host not in HOSTS or not isinstance(payload, dict):
        return None
    event = str(payload.get("hook_event_name") or "")
    if event not in RECORDING_EVENTS[host]:
        return None
    if host == "claude-code":
        session = payload.get("session_id")
        transcript = payload.get("transcript_path")
        if not isinstance(session, str) or not session.strip():
            return None
        if not isinstance(transcript, str) or not transcript.strip():
            return None
        cwd = payload.get("cwd")
        provenance: dict[str, Any] = {
            "hook_event_name": event,
            "session_id": session.strip(),
            "transcript_path": transcript.strip(),
            "cwd": cwd if isinstance(cwd, str) else None,
        }
        prompt_id = payload.get("prompt_id")
        if isinstance(prompt_id, str) and prompt_id.strip():
            provenance["prompt_id"] = prompt_id.strip()
        if event == EXPANSION_EVENT:
            for key in ("expansion_type", "command_name", "command_args", "command_source"):
                value = payload.get(key)
                provenance[key] = value if isinstance(value, str) else None
        return provenance
    conversation = payload.get("conversation_id")
    if not isinstance(conversation, str) or not conversation.strip():
        return None
    transcript = payload.get("transcript_path")
    roots = payload.get("workspace_roots")
    return {
        "hook_event_name": event,
        "session_id": conversation.strip(),
        "generation_id": payload.get("generation_id")
        if isinstance(payload.get("generation_id"), str)
        else None,
        "transcript_path": transcript if isinstance(transcript, str) and transcript else None,
        "workspace_roots": [r for r in roots if isinstance(r, str)]
        if isinstance(roots, list)
        else None,
    }


def _valid_provenance(host: str, provenance: Any, session_id: str) -> bool:
    if not isinstance(provenance, dict) or host not in HOSTS:
        return False
    event = provenance.get("hook_event_name")
    if event not in RECORDING_EVENTS[host]:
        return False
    if event == EXPANSION_EVENT and not is_fleet_invocation(provenance):
        return False
    if str(provenance.get("session_id") or "") != session_id or not session_id:
        return False
    if host == "claude-code":
        transcript = provenance.get("transcript_path")
        return isinstance(transcript, str) and bool(transcript.strip())
    return True


# --- direct invocation of the fleet workflow (§6.2.15) ---------------------------

#: Words an invocation's arguments may carry without naming a repository.
_ARG_FILLER = frozenset(
    "fix fixes remediate remediation converge babysit merge merged land finish complete run "
    "and then all every each the open remaining current currently these those them it pr prs "
    "pull request requests please now in on for of across to repo repository fleet green "
    "ready when once safely bottom-up oldest first".split()
)
_ARG_WORD = re.compile(r"[A-Za-z][\w.-]*")
_FLEET_CONDITION_TEXT = (
    "when ready: each pull request merges once the readiness board says merge at its live head"
)


def is_fleet_invocation(provenance: dict[str, Any] | None) -> bool:
    """A host ``UserPromptExpansion`` for the user-typed ``/l9-pr-remediation``.

    The host fires that event only for a command the user typed (a model's Skill
    tool call fires none), and ``expansion_type`` separates a slash command from
    an MCP prompt. Any other command, or a plugin-namespaced one, is not it.
    """
    if not isinstance(provenance, dict):
        return False
    if provenance.get("hook_event_name") != EXPANSION_EVENT:
        return False
    if provenance.get("expansion_type") != SLASH_COMMAND:
        return False
    name = str(provenance.get("command_name") or "").strip().lstrip("/")
    return name == FLEET_SKILL


def parse_fleet_invocation(
    args: str,
    *,
    cwd_repo: str | None = None,
    context: ConversationContext | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """``(instructions, notes)`` for a typed ``/l9-pr-remediation <args>``.

    The invocation authorizes the open-pull-request cohort of one repository,
    each member merging when ready (CANONICAL_LAW §6.2.15). The repository is
    the one the arguments name (``owner/name``, a URL, ``owner/name#n``, or a
    repository name the session already knows), else the workspace remote, else
    the one repository the operator's own turns named. Arguments that ask for
    the read-only intent ("diagnose", "review-only", "dry-run", "no merge")
    authorize nothing. A cancellation in the arguments ("don't merge #96") is
    recorded as one. More than one repository, or a name that resolves to
    none, records nothing and says so: the one question left is which
    repository. Pull request numbers are never required.
    """
    text = fold_text(args or "").strip()
    notes: list[str] = []
    cancellations: list[dict[str, Any]] = []
    if text:
        found, _ = parse_prompt(text, cwd_repo=cwd_repo, context=context)
        cancellations = [item for item in found if item["kind"] == KIND_REVOKE]
    invoked = f"/{FLEET_SKILL}" + (f" {text}" if text else "")
    if _NO_MERGE_INTENT.search(text):
        notes.append(
            f"'{invoked[:80]}' asks for the read-only intent or for no merge; no merge "
            "authorization was recorded"
        )
        return cancellations, notes
    mentioned = _repo_mentions(text)
    repo: str | None = None
    where: str | None = None
    if len(mentioned) > 1:
        notes.append(
            f"'{invoked[:80]}' names more than one repository ({', '.join(mentioned)}); no "
            "fleet was authorized. Ask the operator which repository, never for pull request "
            "numbers"
        )
        return cancellations, notes
    if mentioned:
        repo, where = mentioned[0], "prompt"
    else:
        stripped = _PR_REF_RANGE.sub(" ", text)
        words = [w.strip(".,;:!?") for w in _ARG_WORD.findall(stripped)]
        names = [w for w in words if w and w.casefold() not in _ARG_FILLER]
        resolved = {
            hit.casefold(): hit
            for hit in (_repo_by_name(word, [], context, cwd_repo) for word in names)
            if hit
        }
        if len(resolved) == 1:
            repo, where = next(iter(resolved.values())), "prompt"
        elif names:
            notes.append(
                f"'{invoked[:80]}' names a repository that could not be resolved "
                f"({', '.join(names[:3])}); no fleet was authorized. Ask the operator which "
                "repository (owner/name), never for pull request numbers"
            )
            return cancellations, notes
        elif cwd_repo:
            repo, where = cwd_repo, "workspace"
        elif context is not None and _single(context.human_repos):
            repo, where = _single(context.human_repos), "conversation"
    if repo is None:
        notes.append(
            f"'{invoked[:80]}' was invoked where no single repository is in scope; no fleet "
            "was authorized. Ask the operator which repository, never for pull request numbers"
        )
        return cancellations, notes
    authorization = {
        "kind": KIND_AUTHORIZE,
        "scope": SCOPE_COHORT,
        "repo": repo,
        "pr": None,
        "excerpt": invoked[:EXCERPT_CHARS],
        "source": SOURCE_SKILL,
        "repo_source": where,
        "condition": {
            "status": CONDITION_READINESS,
            "text": _FLEET_CONDITION_TEXT,
            "reason": _condition_reason(CONDITION_READINESS, _FLEET_CONDITION_TEXT),
        },
    }
    return [authorization, *cancellations], notes


# --- receipt store -----------------------------------------------------------


def default_store_path() -> Path:
    """Where the host hooks write: the hook environment's home."""
    return account_home.autonomy_store(INSTRUCTION_FILE_NAME)


def account_store_path() -> Path:
    """Where readers that an agent may run look: the account's home from the
    password database, not ``$HOME`` and not an environment override."""
    return account_home.autonomy_store(INSTRUCTION_FILE_NAME)


def prompt_digest(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8", errors="replace")).hexdigest()


def _normalized(text: str) -> str:
    return " ".join(fold_text(text).split()).casefold()


def _instruction_id(host: str, session_id: str, digest: str, item: dict[str, Any]) -> str:
    seed = "|".join(
        [
            host,
            session_id,
            digest,
            item["kind"],
            item["scope"],
            str(item.get("repo")),
            str(item.get("pr")),
        ]
        + (
            [str(item.get("decision_id")), str(item.get("program"))]
            if item["kind"] in DECISION_KINDS
            else []
        )
        + ([str(item.get("reports_to"))] if item["kind"] in REPARENT_KINDS else [])
        + (
            [
                str(item.get("plan_ref")),
                str(item.get("candidate_digest")),
                str(item.get("proposed_graph_digest")),
            ]
            if item["kind"] in PLAN_KINDS
            else []
        )
    )
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def load_instructions(path: Path | None = None) -> list[dict[str, Any]]:
    source = path or default_store_path()
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        return []
    entries = payload.get("instructions")
    return (
        [entry for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []
    )


def _write_store(path: Path, entries: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"schema": SCHEMA, "instructions": entries}, indent=2) + "\n"
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(body, encoding="utf-8")
    os.replace(tmp, path)


def is_live(entry: dict[str, Any], now: float) -> bool:
    """A well-formed receipt carrying the host hook's provenance, still in force.

    An authorization is in force until it expires. A cancellation is in force
    until a later authorization supersedes it: it has no expiry of its own,
    because its lapse would revive the authority it withdrew (§6.2.14).
    """
    expires = entry.get("expires_at")
    recorded = entry.get("recorded_at")
    if not isinstance(recorded, (int, float)) or isinstance(recorded, bool):
        return False
    if entry.get("recorder") != RECORDER or entry.get("kind") not in (
        KINDS + DECISION_KINDS + REPARENT_KINDS + PLAN_KINDS
    ):
        return False
    host = str(entry.get("host") or "")
    if not _valid_provenance(host, entry.get("provenance"), str(entry.get("session_id") or "")):
        return False
    if entry.get("kind") == KIND_REVOKE:
        return recorded <= now
    if not isinstance(expires, (int, float)) or isinstance(expires, bool):
        return False
    return recorded <= now < expires


def _retained(entries: list[dict[str, Any]], now: float) -> list[dict[str, Any]]:
    """Entries still in force, capped: authorizations and cancellations separately,
    so a burst of authorizations can never push a cancellation out of the store."""
    live = [entry for entry in entries if is_live(entry, now)]
    authorizations = [e for e in live if e.get("kind") == KIND_AUTHORIZE][-MAX_RECORDS:]
    revocations = [e for e in live if e.get("kind") == KIND_REVOKE]
    # Decision acceptances are capped on their own; a used one stays until it
    # lapses so its reuse is refused as a replay, not as a missing receipt.
    acceptances = [e for e in live if e.get("kind") in DECISION_KINDS][-MAX_RECORDS:]
    reparents = [e for e in live if e.get("kind") in REPARENT_KINDS][-MAX_RECORDS:]
    # Plan admissions and their withdrawals are capped apart, so a burst of admissions can
    # never push a withdrawal out of the store.
    plan_admissions = [e for e in live if e.get("kind") == KIND_ADMIT_PLAN][-MAX_RECORDS:]
    plan_withdrawals = [e for e in live if e.get("kind") == KIND_REVOKE_PLAN_ADMISSION][
        -MAX_RECORDS:
    ]
    if len(revocations) > MAX_REVOCATIONS:
        # Drop cancellations a later grantable authorization has superseded
        # first; one still in force goes only when the cap leaves no choice.
        spent = [e for e in revocations if _superseded(e, live)]
        excess = len(revocations) - MAX_REVOCATIONS
        drop = {id(e) for e in spent[:excess]}
        revocations = [e for e in revocations if id(e) not in drop][-MAX_REVOCATIONS:]
    keep = {
        id(entry)
        for entry in authorizations
        + revocations
        + acceptances
        + reparents
        + plan_admissions
        + plan_withdrawals
    }
    return [entry for entry in live if id(entry) in keep]


def _superseded(revocation: dict[str, Any], entries: list[dict[str, Any]]) -> bool:
    """A later grantable authorization with the same scope and target spent it."""
    if revocation.get("scope") == SCOPE_ALL:
        return False
    key = (
        revocation.get("scope"),
        str(revocation.get("repo") or "").casefold(),
        revocation.get("pr"),
    )
    return any(
        entry.get("kind") == KIND_AUTHORIZE
        and entry.get("host") in GRANTABLE_HOSTS
        and (entry.get("scope"), str(entry.get("repo") or "").casefold(), entry.get("pr")) == key
        and float(entry.get("recorded_at") or 0) > float(revocation.get("recorded_at") or 0)
        for entry in entries
    )


def list_open_pull_requests(repo: str) -> list[int]:
    """Every open pull request number of ``repo`` over REST. Raises RuntimeError."""
    from shutil import which

    if not which("gh"):
        raise RuntimeError("gh not on PATH")
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [
                "gh",
                "api",
                "--paginate",
                "--slurp",
                f"repos/{repo}/pulls?state=open&per_page=100",
            ],
            capture_output=True,
            text=True,
            timeout=_GH_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"gh failed: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or "gh returned non-zero").strip().splitlines()
        raise RuntimeError(detail[-1][:200] if detail else "gh returned non-zero")
    try:
        payload = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"gh emitted non-JSON: {exc}") from exc
    pages = payload if isinstance(payload, list) else []
    if pages and all(isinstance(page, list) for page in pages):
        records = [item for page in pages for item in page]
    else:
        records = pages
    numbers: list[int] = []
    for item in records:
        if not isinstance(item, dict) or "number" not in item:
            raise RuntimeError("pull request listing was not a list of pull requests")
        numbers.append(int(item["number"]))
    return sorted(numbers)


def capture_instructions(
    prompt: str,
    *,
    host: str,
    session_id: str,
    cwd: str | None = None,
    path: Path | None = None,
    now: float | None = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    cwd_repo: str | None = None,
    provenance: dict[str, Any] | None = None,
    open_pull_requests: Callable[[str], list[int]] | None = None,
    context: ConversationContext | None = None,
    parsed: tuple[list[dict[str, Any]], list[str]] | None = None,
    keep: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    """Record every instruction in ``prompt``; return ``{"recorded", "notes"}``.

    ``keep``, when given, drops every parsed instruction it rejects before
    anything is written (the disabled switch keeps only
    :data:`SWITCH_EXEMPT_REPOSITORIES`).

    ``parsed`` replaces the chat parser's reading of ``prompt`` with
    instructions already read from a host event (a typed fleet invocation,
    :func:`parse_fleet_invocation`); everything else is unchanged.

    Called by the host prompt hooks only, with the payload's provenance from
    :func:`host_provenance`; a missing or inconsistent provenance is a
    ``ValueError``, never a receipt. Cohort instructions snapshot the
    repository's open pull requests through ``open_pull_requests`` (GitHub REST
    by default); a snapshot that fails is stored as ``members: None`` and covers
    nothing. ``context`` is the conversation the host transcript established;
    contextual objects resolve against it here, once, and the resolved pull
    requests are what the receipts store. ``notes`` name merge intent that
    resolved to nothing. Lapsed receipts are pruned on every write.
    """
    if host not in HOSTS:
        raise ValueError(f"host must be one of {HOSTS}")
    if ttl_seconds <= 0 or ttl_seconds > DEFAULT_TTL_SECONDS:
        raise ValueError(f"ttl_seconds must be in 1..{DEFAULT_TTL_SECONDS}")
    if not _valid_provenance(host, provenance, session_id):
        raise ValueError(
            "a receipt needs the host prompt hook's provenance (hook_event_name, session, "
            "transcript); an agent-shaped payload records nothing"
        )
    assert provenance is not None
    stamp = float(now) if now is not None else time.time()
    resolved_cwd_repo = cwd_repo if cwd_repo is not None else repo_from_cwd(cwd)
    items, notes = (
        parsed
        if parsed is not None
        else parse_prompt(prompt, cwd_repo=resolved_cwd_repo, context=context)
    )
    if keep is not None:
        items = [item for item in items if keep(item)]
    if not items:
        return {"recorded": [], "notes": notes}
    lister = open_pull_requests or list_open_pull_requests
    digest = prompt_digest(prompt)
    target = path or default_store_path()
    kept = _retained(load_instructions(target), stamp)
    written: list[dict[str, Any]] = []
    snapshots: dict[str, tuple[list[int] | None, str | None]] = {}
    for item in items:
        entry: dict[str, Any] = {
            "id": _instruction_id(host, session_id, digest, item),
            "schema": SCHEMA,
            "recorder": RECORDER,
            "kind": item["kind"],
            "host": host,
            "session_id": session_id,
            "cwd": str(cwd) if cwd else None,
            "recorded_at": stamp,
            "expires_at": (stamp + int(ttl_seconds) if item["kind"] == KIND_AUTHORIZE else None),
            "scope": item["scope"],
            "repo": item.get("repo"),
            "pr": item.get("pr"),
            "source": item.get("source"),
            "repo_source": item.get("repo_source"),
            "excerpt": item["excerpt"],
            "condition": item.get("condition"),
            "prompt_sha256": digest,
            "provenance": dict(provenance),
        }
        if item["scope"] == SCOPE_COHORT and item["kind"] == KIND_AUTHORIZE and item.get("repo"):
            repo = str(item["repo"])
            if repo not in snapshots:
                try:
                    snapshots[repo] = (list(lister(repo)), None)
                except Exception as exc:  # noqa: BLE001 - recorded as unavailable, never guessed
                    snapshots[repo] = (None, f"{type(exc).__name__}: {exc}"[:200])
            members, error = snapshots[repo]
            entry["members"] = members
            entry["snapshot_at"] = stamp
            entry["membership"] = "snapshot" if members is not None else "unavailable"
            if error:
                entry["membership_error"] = error
        kept = [k for k in kept if k.get("id") != entry["id"]]
        kept.append(entry)
        written.append(entry)
    _write_store(target, _retained(kept, stamp))
    return {"recorded": written, "notes": notes}


def record_instructions(prompt: str, **kwargs: Any) -> list[dict[str, Any]]:
    """Append one receipt per instruction in ``prompt``; return them.

    :func:`capture_instructions` without the notes.
    """
    return capture_instructions(prompt, **kwargs)["recorded"]


def _covers(entry: dict[str, Any], repo: str, pr: int) -> tuple[bool, str]:
    if entry.get("scope") == SCOPE_ALL:
        if entry.get("kind") == KIND_REVOKE:
            return True, "cancellation of every pending merge"
        return False, "unknown scope"
    entry_repo = str(entry.get("repo") or "")
    if not entry_repo or entry_repo.casefold() != repo.casefold():
        return False, "other repository"
    scope = entry.get("scope")
    if scope == "pr":
        if entry.get("pr") == pr:
            return True, "explicit instruction names this pull request"
        return False, "other pull request"
    if scope == "open_cohort":
        if entry.get("kind") == KIND_REVOKE:
            return True, "repository-wide cancellation"
        members = entry.get("members")
        if not isinstance(members, list):
            return (
                False,
                "cohort membership could not be snapshotted when the instruction was given",
            )
        if pr in members:
            return True, "pull request was open when the cohort was authorized"
        return False, "pull request was not open when the cohort was authorized"
    return False, "unknown scope"


def pending_condition(entry: dict[str, Any]) -> dict[str, Any] | None:
    """The condition that keeps ``entry`` from authorizing anything yet, else None.

    Only objective readiness may stand as authority (``authorize_merge`` then
    asks the readiness board). A pending decision, an unresolvable condition, or
    a condition this reader cannot parse authorizes nothing.
    """
    condition = entry.get("condition")
    if condition is None:
        return None
    if isinstance(condition, dict) and condition.get("status") == CONDITION_READINESS:
        return None
    if isinstance(condition, dict) and condition.get("reason"):
        return condition
    return {
        "status": CONDITION_UNRESOLVABLE,
        "text": str(condition)[:EXCERPT_CHARS],
        "reason": "the recorded condition is malformed; it authorizes nothing",
    }


def _latest(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not entries:
        return None
    return max(enumerate(entries), key=lambda pair: (float(pair[1]["recorded_at"]), pair[0]))[1]


def _covering(
    repo: str, pr: int, *, path: Path | None, now: float
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    authorizations: list[dict[str, Any]] = []
    revocations: list[dict[str, Any]] = []
    for entry in load_instructions(path):
        if not is_live(entry, now):
            continue
        covered, _ = _covers(entry, repo, pr)
        if not covered:
            continue
        (authorizations if entry.get("kind") == KIND_AUTHORIZE else revocations).append(entry)
    return authorizations, revocations


def find_instruction(
    repo: str,
    pr: str | int,
    *,
    path: Path | None = None,
    now: float | None = None,
) -> dict[str, Any] | None:
    """The live authorizing receipt covering ``repo#pr``, unless revoked since.

    The latest instruction wins: a cancellation recorded at or after the latest
    authorization withdraws it; an authorization recorded after a cancellation
    stands. A latest instruction that still waits on a decision or on an
    unverifiable condition (:func:`pending_condition`) authorizes nothing, and
    it narrows an earlier unconditional one: the operator's newest words govern.
    """
    number = str(pr).strip()
    if not repo or not number.isdigit():
        return None
    stamp = time.time() if now is None else now
    authorizations, revocations = _covering(repo, int(number), path=path, now=stamp)
    latest_authorization = _latest(authorizations)
    if latest_authorization is None or pending_condition(latest_authorization) is not None:
        return None
    latest_revocation = _latest(revocations)
    if latest_revocation is not None and float(latest_revocation["recorded_at"]) >= float(
        latest_authorization["recorded_at"]
    ):
        return None
    return dict(latest_authorization)


#: An order to release or deploy: the verb where an instruction puts it. "the release pull
#: request" and "it deploys on merge" are not orders.
_RELEASE_ORDER = re.compile(
    r"(?:^|[,(]|\b(?:and|then|please|also|now|yes)\b)\s*(?:(?:please|then|also|now)\s+)?"
    r"(?:release|deploy|ship|publish)\b"
    r"(?!\s+(?:pr|prs|pull|branch|notes?|commit|candidate|trial|workflow|is|was|has|will)\b)",
    re.I,
)
_NO_RELEASE = re.compile(
    r"\b(?:don'?t|do\s+not|never|not|without|no)\b[^.;]*\b(?:release|deploy|ship|publish)", re.I
)
_VERSION = re.compile(r"(?<![\w.])v?(\d+\.\d+\.\d+)(?![\w.]*\d)")


def orders_release(entry: dict[str, Any], version: str) -> bool:
    """Whether a recorded instruction orders the release or deploy of ``version``.

    CANONICAL_LAW 6.2.25 item 9: a general order to merge is not enough. So the receipt has
    to name this one pull request, and its text has to order a release or a deploy. A text
    that names other versions only is an order for those.
    """
    if entry.get("scope") != SCOPE_PR or entry.get("source") == SOURCE_SKILL:
        return False
    text = str(entry.get("excerpt") or "")
    named = _VERSION.findall(text)
    if (named and version not in named) or _NO_RELEASE.search(text):
        return False
    return any(
        _RELEASE_ORDER.search(clause)
        for sentence in _sentences(text)
        if not _is_question(sentence)
        for clause, presented in _clauses(sentence)
        if not presented
    )


def fleet_instruction(
    repo: str,
    pr: str | int | None = None,
    *,
    path: Path | None = None,
    now: float | None = None,
) -> dict[str, Any] | None:
    """The latest live fleet invocation (``/l9-pr-remediation``) of ``repo``.

    A remediation-generated successor pull request — opened after the
    invocation, on a member's branch, by the authorized principal — is not in
    the invocation's snapshot. This returns the invocation that may cover it so
    ``authorize_merge.py`` can prove that lineage live on GitHub
    (CANONICAL_LAW §6.2.15). When ``pr`` is given, a cancellation of it (or of
    the repository, or of everything) recorded at or after the invocation
    withdraws the invocation for it. It covers nothing by itself.
    """
    stamp = time.time() if now is None else now
    fleets = [
        entry
        for entry in load_instructions(path)
        if entry.get("kind") == KIND_AUTHORIZE
        and entry.get("source") == SOURCE_SKILL
        and entry.get("scope") == SCOPE_COHORT
        and str(entry.get("repo") or "").casefold() == (repo or "").casefold()
        and is_live(entry, stamp)
        and pending_condition(entry) is None
    ]
    latest = _latest(fleets)
    if latest is None:
        return None
    number = str(pr).strip() if pr is not None else ""
    if number.isdigit():
        revoked = revocation_for(repo, number, path=path, now=stamp)
        if revoked is not None and float(revoked["recorded_at"]) >= float(latest["recorded_at"]):
            return None
    return dict(latest)


def revocation_for(
    repo: str,
    pr: str | int,
    *,
    path: Path | None = None,
    now: float | None = None,
    since: float | None = None,
) -> dict[str, Any] | None:
    """The live cancellation that withdraws authority over ``repo#pr``, else None.

    ``since`` is when the authority being checked was issued (a grant's
    ``issued_at``, a GitHub record's time); a cancellation recorded before it
    was already superseded by that issuance. A cancellation followed by a newer
    authorization is spent.
    """
    number = str(pr).strip()
    if not repo or not number.isdigit():
        return None
    stamp = time.time() if now is None else now
    authorizations, revocations = _covering(repo, int(number), path=path, now=stamp)
    latest_revocation = _latest(revocations)
    if latest_revocation is None:
        return None
    revoked_at = float(latest_revocation["recorded_at"])
    if since is not None and revoked_at < float(since):
        return None
    # Only an authorization that can itself become a grant spends a cancellation:
    # an unverifiable host's receipt (Cursor) must not revive an older grant.
    # Nor does one still waiting on its condition: it authorizes nothing yet.
    newer = [
        a
        for a in authorizations
        if float(a["recorded_at"]) > revoked_at
        and a.get("host") in GRANTABLE_HOSTS
        and pending_condition(a) is None
    ]
    if newer:
        return None
    return dict(latest_revocation)


def revocation_reason(entry: dict[str, Any]) -> str:
    when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(entry.get("recorded_at") or 0)))
    return f"revoked by operator instruction {entry.get('id')} at {when} ({entry.get('excerpt')})"


def instruction_verdict(
    repo: str,
    pr: str | int,
    *,
    path: Path | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """``find_instruction`` plus the reason a reader can print."""
    stamp = time.time() if now is None else now
    entry = find_instruction(repo, pr, path=path, now=stamp)
    if entry is not None:
        return {"authorized": True, "instruction": entry, "reason": "live operator instruction"}
    number = str(pr).strip()
    revoked = revocation_for(repo, pr, path=path, now=stamp) if number.isdigit() else None
    if revoked is not None:
        return {"authorized": False, "instruction": None, "reason": revocation_reason(revoked)}
    if repo and number.isdigit():
        authorizations, _ = _covering(repo, int(number), path=path, now=stamp)
        latest = _latest(authorizations)
        waiting = pending_condition(latest) if latest is not None else None
        if latest is not None and waiting is not None:
            return {
                "authorized": False,
                "instruction": None,
                "condition": waiting,
                "reason": (
                    f"operator instruction {latest.get('id')} for {repo}#{number} is "
                    f"conditional and its condition is not met: {waiting.get('reason')}"
                ),
            }
    reasons: list[str] = []
    for entry in load_instructions(path):
        if str(entry.get("repo") or "").casefold() != (repo or "").casefold():
            continue
        if entry.get("kind") == KIND_REVOKE:
            continue
        if not is_live(entry, stamp):
            reasons.append("an instruction for this repository has expired or is malformed")
            continue
        if number.isdigit():
            _, why = _covers(entry, repo, int(number))
            reasons.append(why)
    fallback = "no operator merge instruction recorded for this repository"
    reason = reasons[-1] if reasons else fallback
    return {"authorized": False, "instruction": None, "reason": reason}


# --- host transcript corroboration ------------------------------------------------


def _record_text(record: dict[str, Any]) -> str:
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            str(part.get("text") or "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return ""


def _record_is_human_turn(record: dict[str, Any]) -> bool | None:
    """True for a typed prompt, False for a relayed one, None when unmarked."""
    turn = record.get("turnOrigin")
    origin = record.get("origin")
    kind = origin.get("kind") if isinstance(origin, dict) else None
    if turn is None and kind is None:
        return None
    verdicts = [value in HUMAN_TURN_ORIGINS for value in (turn, kind) if value is not None]
    return all(verdicts)


def _invocation_record_matches(
    record: dict[str, Any], text: str, provenance: dict[str, Any]
) -> bool:
    """The transcript record of the typed command the expansion event announced.

    Claude Code writes a typed slash command as a user record carrying
    ``<command-name>/name</command-name>`` and ``<command-args>…</command-args>``
    under the same ``promptId`` the hook payload carried (observed 2026-10-16,
    Claude Code 2.1.301). A model's Skill tool call writes no such record — only
    a tool result and the skill body as a meta record — so it never matches.
    """
    name = _COMMAND_NAME_TAG.search(text)
    if not name or name.group("name").strip().lstrip("/") != FLEET_SKILL:
        return False
    prompt_id = str(provenance.get("prompt_id") or "")
    record_prompt = str(record.get("promptId") or "")
    if prompt_id and record_prompt:
        return prompt_id == record_prompt
    args = _COMMAND_ARGS_TAG.search(text)
    typed = _normalized(args.group("args")) if args else ""
    return typed == _normalized(str(provenance.get("command_args") or ""))


def transcript_corroborates(
    entry: dict[str, Any],
    *,
    transcript_path: str | Path | None = None,
    exact_line: str | None = None,
) -> tuple[bool, str]:
    """Whether a human turn of the receipt's session, in the host-written
    transcript, carries the receipt's prompt (same digest) or its excerpt.

    With ``exact_line`` the turn must consist of exactly that line and nothing else
    (outer whitespace aside); a turn that merely contains it never corroborates."""
    raw_provenance = entry.get("provenance")
    provenance = raw_provenance if isinstance(raw_provenance, dict) else {}
    path_text = str(transcript_path or provenance.get("transcript_path") or "").strip()
    if not path_text:
        return False, "receipt names no host transcript"
    path = Path(path_text).expanduser()
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return False, f"host transcript unreadable ({exc.__class__.__name__})"
    session = str(entry.get("session_id") or "")
    digest = str(entry.get("prompt_sha256") or "")
    excerpt = _normalized(str(entry.get("excerpt") or ""))
    invocation = entry.get("source") == SOURCE_SKILL
    if invocation and not is_fleet_invocation(provenance):
        return False, "receipt claims a fleet invocation without the host expansion event"
    matched_non_human = False
    unmarked = False
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(record, dict) or record.get("type") != "user":
            continue
        if "toolUseResult" in record or record.get("isMeta") or record.get("isSidechain"):
            continue
        message = record.get("message")
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        if str(record.get("sessionId") or "") != session:
            continue
        text = _record_text(record)
        if not text:
            continue
        if exact_line is not None:
            hit = text.strip() == exact_line
        elif invocation:
            hit = _invocation_record_matches(record, text, provenance)
        else:
            hit = bool(digest and prompt_digest(text) == digest) or (
                bool(excerpt) and excerpt in _normalized(text)
            )
        if not hit:
            continue
        human = _record_is_human_turn(record)
        if human is True:
            return True, f"human turn of session {session} in the host transcript"
        if human is None:
            unmarked = True
        else:
            matched_non_human = True
    if matched_non_human:
        return False, "the transcript carries this text only as a relayed (non-human) turn"
    if unmarked:
        return False, "the transcript carries this text without a host origin marker"
    return False, "no human turn of this session in the host transcript carries this text"


def receipt_verdict(
    entry: dict[str, Any],
    *,
    now: float | None = None,
    session_id: str | None = None,
    transcript_path: str | None = None,
) -> dict[str, Any]:
    """Whether ``entry`` may become authority: live, grantable host, bound to the
    live session and transcript when those are known, and corroborated."""
    stamp = time.time() if now is None else now
    if entry.get("kind") not in KINDS:
        return {
            "ok": False,
            "reason": (
                f"receipt kind {entry.get('kind')!r} is not a merge instruction; it authorizes "
                "no merge (INV-DECISION-ACCEPT-01)"
            ),
        }
    return _bound_and_corroborated(
        entry, now=stamp, session_id=session_id, transcript_path=transcript_path
    )


def _bound_and_corroborated(
    entry: dict[str, Any],
    *,
    now: float,
    session_id: str | None,
    transcript_path: str | None,
) -> dict[str, Any]:
    """Live, grantable host, bound to the live session and transcript when those
    are known, and carried by a human turn of the host transcript."""
    stamp = now
    if not is_live(entry, stamp):
        return {"ok": False, "reason": "receipt is expired, malformed, or lacks hook provenance"}
    host = str(entry.get("host") or "")
    if host not in GRANTABLE_HOSTS:
        return {
            "ok": False,
            "reason": (
                f"{BLOCKED_HOST_ORIGIN}: host {host!r} exposes no gate-side session binding or "
                "readable host transcript, so a receipt from it cannot be verified; the GitHub "
                "record remains the authorization channel there"
            ),
        }
    provenance = entry.get("provenance") or {}
    if session_id is not None and str(entry.get("session_id")) != str(session_id):
        return {
            "ok": False,
            "reason": (
                f"receipt belongs to session {entry.get('session_id')}, the live session is "
                f"{session_id}"
            ),
        }
    if transcript_path is not None and str(provenance.get("transcript_path")) != str(
        transcript_path
    ):
        return {"ok": False, "reason": "receipt names a different transcript than the live session"}
    ok, reason = transcript_corroborates(entry)
    if not ok:
        return {"ok": False, "reason": f"not corroborated by the host transcript: {reason}"}
    return {"ok": True, "reason": reason}


# --- operator decision acceptance (#1499, decision CL11=A) ------------------------
#
# INV-DECISION-ACCEPT-01: a decision-acceptance receipt authorizes accepting the
# one Program Execution decision it names, at the revision it names, once. It is
# never merge, publication, execution, admission or deployment authority.

#: The whole sentence, nothing else: "accept decision <id>" with an optional
#: "in|for <program>". A question, a negation, a report or quoted text never
#: matches, because the sentence must start with the verb and end at the id.
_ACCEPT_DECISION = re.compile(
    r"(?:please\s+)?accept\s+decision\s+(?P<id>[A-Za-z0-9][A-Za-z0-9._:-]{0,127}?)"
    r"(?:\s+(?:in|for|of)\s+(?:(?:the\s+)?(?:program|campaign)\s+)?"
    r"(?P<program>[A-Za-z0-9][A-Za-z0-9._-]{0,127}?))?"
    r"\s*[.!]?",
    re.I,
)
#: Any mention of accepting a decision, for notes and failure reporting.
_DECISION_MENTION = re.compile(r"\baccept\s+decision\b", re.I)


def parse_decision_acceptances(prompt: str) -> tuple[list[dict[str, Any]], list[str]]:
    """``(acceptances, notes)`` for ``prompt``: one item per sentence that is
    exactly an ``accept decision <id>`` instruction. Pasted, quoted and relayed
    text is removed first (:func:`sanitize_prompt`), as for merge instructions."""
    cleaned = sanitize_prompt(prompt)
    if cleaned is None:
        return [], []
    items: list[dict[str, Any]] = []
    notes: list[str] = []
    seen: set[tuple[str, str | None]] = set()
    for sentence in _sentences(cleaned):
        text = sentence.strip()
        if not text:
            continue
        match = _ACCEPT_DECISION.fullmatch(text)
        if match is None:
            if _DECISION_MENTION.search(text):
                notes.append(
                    f"{text[:120]!r} is not exactly 'accept decision <id>' as its own sentence"
                )
            continue
        decision_id = match.group("id")
        program = match.group("program")
        key = (decision_id, program)
        if key in seen:
            continue
        seen.add(key)
        items.append(
            {
                "kind": KIND_ACCEPT_DECISION,
                "scope": SCOPE_DECISION,
                "repo": None,
                "pr": None,
                "decision_id": decision_id,
                "program": program,
                "source": SOURCE_DECISION,
                "excerpt": text[:EXCERPT_CHARS],
            }
        )
    return items, notes


def default_programs_root() -> Path:
    """``<L9_ROOT>/programs``, the account's ``~/.l9/programs`` by default."""
    override = os.environ.get("L9_ROOT", "").strip()
    base = Path(override).expanduser() if override else account_home.account_home() / ".l9"
    return base / PROGRAMS_DIR


def decision_revision(source: Any) -> str:
    """The material revision of a decision record: sha256 of its canonical JSON."""
    canonical = json.dumps(source, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def read_decision(workspace: Path, decision_id: str) -> dict[str, Any] | None:
    """``{"status", "source", "revision"}`` of one decision in a Program Execution
    workspace, read-only, else None. Raises RuntimeError when the store is unreadable."""
    import sqlite3  # noqa: PLC0415 - only the decision reader needs it

    db = Path(workspace) / DECISION_DB
    if not db.is_file():
        return None
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            row = conn.execute(
                "SELECT status, source FROM decisions WHERE id=?", (decision_id,)
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise RuntimeError(f"{db}: {exc}") from exc
    if row is None:
        return None
    try:
        source = json.loads(row[1])
    except (TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"{db}: decision {decision_id} record is not JSON") from exc
    return {"status": str(row[0]), "source": source, "revision": decision_revision(source)}


def resolve_decision(
    decision_id: str, program: str | None, *, programs_root: Path | None = None
) -> tuple[dict[str, Any] | None, str]:
    """``(binding, reason)``: the one program workspace holding ``decision_id``.

    Fails closed: an unknown id, an id more than one program holds (unless the
    operator named the program), a superseded decision, or a store that cannot
    be read (so uniqueness cannot be established) binds nothing.
    """
    root = programs_root or default_programs_root()
    if program is not None:
        candidates = [root / program]
    else:
        candidates = sorted(p for p in root.glob("*") if p.is_dir()) if root.is_dir() else []
    found: list[tuple[Path, dict[str, Any]]] = []
    for workspace in candidates:
        try:
            record = read_decision(workspace, decision_id)
        except RuntimeError as exc:
            return (
                None,
                f"a program store could not be read, so {decision_id} is unresolved ({exc})",
            )
        if record is not None:
            found.append((workspace, record))
    if not found:
        where = f"program {program}" if program else f"any program under {root}"
        return None, f"unknown decision: {decision_id} is not in {where}"
    if len(found) > 1:
        names = ", ".join(w.name for w, _ in found)
        return None, (
            f"ambiguous decision id: {decision_id} is held by {names}; "
            f"say 'accept decision {decision_id} in <program>'"
        )
    workspace, record = found[0]
    if record["status"] == "superseded":
        return None, f"decision {decision_id} in {workspace.name} is superseded"
    return {
        "program": workspace.name,
        "workspace": str(workspace.resolve()),
        "revision": record["revision"],
        "status": record["status"],
    }, "resolved"


def capture_decision_acceptances(
    prompt: str,
    *,
    host: str,
    session_id: str,
    provenance: dict[str, Any] | None,
    cwd: str | None = None,
    path: Path | None = None,
    now: float | None = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    programs_root: Path | None = None,
) -> dict[str, Any]:
    """Record one receipt per ``accept decision <id>`` in ``prompt``.

    Host prompt hooks only: without the hook's provenance this is a
    ``ValueError``, never a receipt, and the typed-command expansion event is
    not a decision channel. A receipt already used is never rewritten by a
    repeat of the same prompt (that would launder a replay).
    """
    if host not in HOSTS:
        raise ValueError(f"host must be one of {HOSTS}")
    if ttl_seconds <= 0 or ttl_seconds > DEFAULT_TTL_SECONDS:
        raise ValueError(f"ttl_seconds must be in 1..{DEFAULT_TTL_SECONDS}")
    if not _valid_provenance(host, provenance, session_id) or (
        isinstance(provenance, dict) and provenance.get("hook_event_name") == EXPANSION_EVENT
    ):
        raise ValueError(
            "a decision acceptance needs the host prompt-submission hook's provenance; "
            "an agent-shaped payload records nothing"
        )
    assert provenance is not None
    items, notes = parse_decision_acceptances(prompt)
    if not items:
        return {"recorded": [], "notes": notes}
    stamp = float(now) if now is not None else time.time()
    digest = prompt_digest(prompt)
    target = path or default_store_path()
    kept = _retained(load_instructions(target), stamp)
    written: list[dict[str, Any]] = []
    for item in items:
        binding, reason = resolve_decision(
            item["decision_id"], item["program"], programs_root=programs_root
        )
        if binding is None:
            notes.append(f"decision {item['decision_id']} NOT accepted: {reason}")
            continue
        entry_id = _instruction_id(host, session_id, digest, item)
        prior = next((k for k in kept if k.get("id") == entry_id), None)
        if prior is not None and prior.get("consumed_at") is not None:
            notes.append(
                f"decision {item['decision_id']} NOT re-recorded: receipt {entry_id} was "
                "already used (replay)"
            )
            continue
        entry: dict[str, Any] = {
            "id": entry_id,
            "schema": SCHEMA,
            "recorder": RECORDER,
            "kind": KIND_ACCEPT_DECISION,
            "host": host,
            "session_id": session_id,
            "cwd": str(cwd) if cwd else None,
            "recorded_at": stamp,
            "expires_at": stamp + int(ttl_seconds),
            "scope": SCOPE_DECISION,
            "repo": None,
            "pr": None,
            "source": SOURCE_DECISION,
            "decision_id": item["decision_id"],
            "program": binding["program"],
            "workspace": binding["workspace"],
            "decision_revision_sha256": binding["revision"],
            "decision_status_at_recording": binding["status"],
            "authorizes": list(DECISION_AUTHORIZES),
            "consumed_at": None,
            "excerpt": item["excerpt"],
            "prompt_sha256": digest,
            "provenance": dict(provenance),
        }
        kept = [k for k in kept if k.get("id") != entry_id]
        kept.append(entry)
        written.append(entry)
    if written:
        _write_store(target, _retained(kept, stamp))
    return {"recorded": written, "notes": notes}


# --- operator CTO reparent (FR-NEW-REPARENT) -----------------------------------------
#
# A reparent receipt authorizes ``session_role.register_cto --reports-to <master>`` for the
# one master session it names, in the session the operator typed it. It is never merge,
# decision, publication or execution authority.

#: The verb: "CTO REPARENT", or "report(s) to" as an instruction.
_REPARENT_VERB = re.compile(r"\bcto\s+reparent\b|\breports?\s+to\b", re.I)
#: A negated or withdrawn reparent: "do not report to", "no longer report to", "never reparent".
_REPARENT_NEGATION = re.compile(
    r"\b(?:don'?t|do\s+not|never|not|no\s+longer|stop|cancel|shouldn'?t|should\s+not|"
    r"must\s+not|won'?t|will\s+not)\b(?:\s+\w+){0,2}?\s+(?:reports?\s+to|reparent)\b",
    re.I,
)
#: A cross-session id, the only address a master CTO is reached by.
_SESSION_ID = re.compile(r"\bsession_[A-Za-z0-9]{8,64}\b")


def parse_reparent_instructions(prompt: str) -> tuple[list[dict[str, Any]], list[str]]:
    """``(reparents, notes)`` for ``prompt``: one item per sentence that instructs this
    session to report to exactly one named master session. Pasted, quoted and relayed text is
    removed first (:func:`sanitize_prompt`); a question, a negation, a sentence that names no
    master or names two is a note, never a receipt."""
    cleaned = sanitize_prompt(prompt)
    if cleaned is None:
        return [], []
    items: list[dict[str, Any]] = []
    notes: list[str] = []
    seen: set[str] = set()
    for sentence in _sentences(cleaned):
        text = sentence.strip()
        if not text or not _REPARENT_VERB.search(text):
            continue
        if _is_question(text) or _REPARENT_NEGATION.search(text):
            continue
        targets = sorted(set(_SESSION_ID.findall(text)))
        if len(targets) != 1:
            notes.append(
                f"{text[:120]!r} names {len(targets)} master sessions; a reparent names "
                "exactly one (report to session_<id>)"
            )
            continue
        target = targets[0]
        if target in seen:
            continue
        seen.add(target)
        items.append(
            {
                "kind": KIND_REPARENT,
                "scope": SCOPE_REPARENT,
                "repo": None,
                "pr": None,
                "reports_to": target,
                "source": SOURCE_REPARENT,
                "excerpt": text[:EXCERPT_CHARS],
            }
        )
    return items, notes


def capture_reparent_instructions(
    prompt: str,
    *,
    host: str,
    session_id: str,
    provenance: dict[str, Any] | None,
    cwd: str | None = None,
    path: Path | None = None,
    now: float | None = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    """Record one receipt per reparent instruction in ``prompt``.

    Host prompt-submission hooks only: without the hook's provenance this is a
    ``ValueError``, never a receipt, and the typed-command expansion event is not a
    reparent channel."""
    if host not in HOSTS:
        raise ValueError(f"host must be one of {HOSTS}")
    if ttl_seconds <= 0 or ttl_seconds > DEFAULT_TTL_SECONDS:
        raise ValueError(f"ttl_seconds must be in 1..{DEFAULT_TTL_SECONDS}")
    if not _valid_provenance(host, provenance, session_id) or (
        isinstance(provenance, dict) and provenance.get("hook_event_name") == EXPANSION_EVENT
    ):
        raise ValueError(
            "a reparent instruction needs the host prompt-submission hook's provenance; "
            "an agent-shaped payload records nothing"
        )
    assert provenance is not None
    items, notes = parse_reparent_instructions(prompt)
    if not items:
        return {"recorded": [], "notes": notes}
    stamp = float(now) if now is not None else time.time()
    digest = prompt_digest(prompt)
    target = path or default_store_path()
    kept = _retained(load_instructions(target), stamp)
    written: list[dict[str, Any]] = []
    for item in items:
        entry_id = _instruction_id(host, session_id, digest, item)
        prior = next((k for k in kept if k.get("id") == entry_id), None)
        if prior is not None and prior.get("consumed_at") is not None:
            notes.append(
                f"reparent to {item['reports_to']} NOT re-recorded: receipt {entry_id} was "
                "already used (replay)"
            )
            continue
        entry: dict[str, Any] = {
            "id": entry_id,
            "schema": SCHEMA,
            "recorder": RECORDER,
            "kind": KIND_REPARENT,
            "host": host,
            "session_id": session_id,
            "cwd": str(cwd) if cwd else None,
            "recorded_at": stamp,
            "expires_at": stamp + int(ttl_seconds),
            "scope": SCOPE_REPARENT,
            "repo": None,
            "pr": None,
            "source": SOURCE_REPARENT,
            "reports_to": item["reports_to"],
            "consumed_at": None,
            "excerpt": item["excerpt"],
            "prompt_sha256": digest,
            "provenance": dict(provenance),
        }
        kept = [k for k in kept if k.get("id") != entry["id"]]
        kept.append(entry)
        written.append(entry)
    if written:
        _write_store(target, _retained(kept, stamp))
    return {"recorded": written, "notes": notes}


def reparent_verdict(
    instruction_id: str,
    reports_to: str,
    *,
    session_id: str,
    store: Path | None = None,
    now: float | None = None,
    consume: bool = False,
) -> dict[str, Any]:
    """``{"ok", "code", "reason"[, "receipt"]}`` for moving ``session_id``'s CTO to
    ``reports_to`` on receipt ``instruction_id`` (FR-NEW-REPARENT).

    Bound three ways: the instruction (that exact receipt id, kind ``reparent``, live),
    the identity (recorded in ``session_id``'s own prompt, corroborated as a human turn of
    the host transcript) and the destination (``reports_to`` is the master it names). A
    receipt is used once: ``consume`` marks it, and a used receipt is ``REPLAY``.
    """
    stamp = float(now) if now is not None else time.time()
    target = store or account_store_path()
    wanted = (instruction_id or "").strip()
    master = (reports_to or "").strip()

    def refuse(code: str, reason: str) -> dict[str, Any]:
        return {"ok": False, "code": code, "reason": reason}

    if not wanted or not master or not (session_id or "").strip():
        return refuse("NO_RECEIPT", "instruction id, destination and session are all required")
    entry = next(
        (
            e
            for e in load_instructions(target)
            if e.get("id") == wanted and e.get("kind") == KIND_REPARENT
        ),
        None,
    )
    if entry is None:
        return refuse("NO_RECEIPT", f"no host-recorded reparent receipt {wanted!r}")
    if entry.get("reports_to") != master:
        return refuse(
            "DESTINATION_MISMATCH",
            f"receipt {wanted} reparents to {entry.get('reports_to')}, not {master}",
        )
    if entry.get("consumed_at") is not None:
        return refuse("REPLAY", f"receipt {wanted} was already used")
    bound = _bound_and_corroborated(
        entry, now=stamp, session_id=session_id.strip(), transcript_path=None
    )
    if not bound.get("ok"):
        return refuse("UNBOUND", str(bound.get("reason")))
    if consume:
        entries = load_instructions(target)
        for item in entries:
            if item.get("id") == wanted and item.get("kind") == KIND_REPARENT:
                if item.get("consumed_at") is not None:
                    return refuse("REPLAY", f"receipt {wanted} was already used")
                item["consumed_at"] = stamp
        _write_store(target, entries)
    return {
        "ok": True,
        "code": "REPARENT",
        "reason": f"operator reparent to {master}: {bound.get('reason')}",
        "receipt": dict(entry),
    }


def decision_acceptance_verdict(
    decision_id: str,
    *,
    workspace: str | Path,
    path: Path | None = None,
    now: float | None = None,
    session_id: str | None = None,
    transcript_path: str | None = None,
    consume: bool = False,
) -> dict[str, Any]:
    """Whether a host-recorded operator receipt accepts ``decision_id`` in ``workspace``.

    ``{"ok", "code", "reason", "receipt"}``. Refused: no receipt, another program
    (scope), a used receipt (``REPLAY``), a decision record that changed since
    (``STALE_REVISION``) or vanished (``UNKNOWN_DECISION``), another session or
    transcript, and a receipt no human turn of the host transcript carries
    (``UNCORROBORATED``: agent-generated evidence). ``consume=True`` marks the
    receipt used when, and only when, the verdict is ok.
    """
    stamp = time.time() if now is None else now
    store = path or account_store_path()

    def refuse(code: str, reason: str, receipt: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"ok": False, "code": code, "reason": f"{code}: {reason}", "receipt": receipt}

    candidates = [
        e
        for e in load_instructions(store)
        if e.get("kind") == KIND_ACCEPT_DECISION
        and e.get("decision_id") == decision_id
        and is_live(e, stamp)
    ]
    if not candidates:
        return refuse(
            "NO_RECEIPT", f"no live host-recorded 'accept decision {decision_id}' receipt"
        )
    target = str(Path(workspace).expanduser().resolve())
    scoped = [e for e in candidates if str(e.get("workspace") or "") == target]
    if not scoped:
        return refuse(
            "SCOPE_MISMATCH",
            f"the receipts for {decision_id} name another program, not {target}",
        )
    entry = _latest(scoped)
    assert entry is not None
    if entry.get("consumed_at") is not None:
        return refuse("REPLAY", f"receipt {entry.get('id')} was already used", entry)
    try:
        record = read_decision(Path(target), decision_id)
    except RuntimeError as exc:
        return refuse("UNKNOWN_DECISION", f"decision store unreadable ({exc})", entry)
    if record is None:
        return refuse("UNKNOWN_DECISION", f"{decision_id} is not in {target}", entry)
    if record["revision"] != entry.get("decision_revision_sha256"):
        return refuse(
            "STALE_REVISION",
            f"decision {decision_id} changed since the operator accepted it "
            f"({str(entry.get('decision_revision_sha256'))[:12]} -> {record['revision'][:12]})",
            entry,
        )
    bound = _bound_and_corroborated(
        entry, now=stamp, session_id=session_id, transcript_path=transcript_path
    )
    if not bound.get("ok"):
        return refuse("UNCORROBORATED", str(bound.get("reason")), entry)
    if consume:
        entries = load_instructions(store)
        for item in entries:
            if item.get("id") == entry.get("id") and item.get("kind") == KIND_ACCEPT_DECISION:
                if item.get("consumed_at") is not None:
                    return refuse("REPLAY", f"receipt {entry.get('id')} was already used", item)
                item["consumed_at"] = stamp
        _write_store(store, entries)
    return {
        "ok": True,
        "code": "ACCEPTED",
        "reason": f"operator accepted {decision_id} at revision {record['revision'][:12]}: "
        + str(bound.get("reason")),
        "receipt": dict(entry),
    }


# --- operator Strategic Plan admission (ADR-0064, founder decision 2026-12-24) ------
#
# A plan-admission receipt authorizes ``strategic_plan.py admit`` to emit the Memory
# admission arguments for the one plan, revision candidate and proposed graph it names, in
# the session the operator typed it. It is never merge, decision, reparent, publication or
# execution authority, and it is not standing Strategic Authority.

#: A plan reference as the operator types it: no whitespace, at most 200 characters.
_PLAN_REF = r"[A-Za-z0-9][A-Za-z0-9._:/#@-]{0,199}"
_PLAN_DIGEST = r"sha256:[0-9a-f]{64}"
#: The whole prompt, nothing else (``fullmatch`` on the prompt with its outer whitespace
#: removed). Lowercase words and single spaces, so the line has one spelling and its digest
#: is the digest of what the operator typed.
_ADMIT_PLAN = re.compile(
    rf"admit strategic plan (?P<plan>{_PLAN_REF}) candidate (?P<candidate>{_PLAN_DIGEST}) "
    rf"graph (?P<graph>{_PLAN_DIGEST})"
)
_REVOKE_PLAN_ADMISSION = re.compile(
    rf"revoke strategic plan admission (?P<candidate>{_PLAN_DIGEST})"
)
#: Any mention of admitting or withdrawing a Plan, for notes and failure reporting.
_PLAN_MENTION = re.compile(
    r"\badmit\s+strategic\s+plan\b|\brevoke\s+strategic\s+plan\s+admission\b", re.I
)
#: The exact subject a plan-admission receipt binds.
PLAN_SUBJECT_FIELDS = ("plan_ref", "candidate_digest", "proposed_graph_digest")
PLAN_ADMISSION_GRAMMAR = (
    "admit strategic plan <plan_ref> candidate <candidate_digest> graph <proposed_graph_digest>"
)
PLAN_REVOCATION_GRAMMAR = "revoke strategic plan admission <candidate_digest>"


def instruction_digest(line: str) -> str:
    """``sha256:<64 hex>`` of the exact typed line; what an admitted manifest cites."""
    return "sha256:" + hashlib.sha256(line.encode("utf-8")).hexdigest()


def plan_admission_subject(text: Any) -> dict[str, str] | None:
    """The subject *text* admits when, outer whitespace aside, it is exactly the admission
    line and nothing else; None for anything else, a string that only contains it included."""
    if not isinstance(text, str):
        return None
    match = _ADMIT_PLAN.fullmatch(text.strip())
    if match is None:
        return None
    return {
        "plan_ref": match.group("plan"),
        "candidate_digest": match.group("candidate"),
        "proposed_graph_digest": match.group("graph"),
    }


def plan_revocation_subject(text: Any) -> str | None:
    """The candidate digest *text* withdraws the admission of when, outer whitespace aside,
    it is exactly the revoke line and nothing else; None for anything else."""
    if not isinstance(text, str):
        return None
    match = _REVOKE_PLAN_ADMISSION.fullmatch(text.strip())
    return match.group("candidate") if match else None


def parse_plan_admissions(prompt: str) -> tuple[list[dict[str, Any]], list[str]]:
    """``(items, notes)`` for ``prompt``: one item when the whole prompt is exactly a Plan
    admission or its withdrawal, else none.

    Nothing is stripped out first and nothing is searched for: the prompt, with only its
    outer whitespace removed, must be the line. Any other line, a tag, a code fence, a
    quotation mark or a word before or after it means no receipt. A prompt that mentions an
    admission without being one is a note, so the agent can tell the operator.
    """
    if not isinstance(prompt, str):
        return [], []
    line = prompt.strip()
    subject = plan_admission_subject(line)
    withdrawn = None if subject else _REVOKE_PLAN_ADMISSION.fullmatch(line)
    if subject is None and withdrawn is None:
        relayed = sanitize_prompt(prompt) is None
        if not relayed and _PLAN_MENTION.search(prompt):
            return [], [
                f"the prompt is not exactly '{PLAN_ADMISSION_GRAMMAR}' or "
                f"'{PLAN_REVOCATION_GRAMMAR}' and nothing else (one line, lowercase words, "
                "single spaces, full sha256:<64 lowercase hex> digests)"
            ]
        return [], []
    if subject is not None:
        item: dict[str, Any] = {"kind": KIND_ADMIT_PLAN, **subject}
    else:
        assert withdrawn is not None
        item = {
            "kind": KIND_REVOKE_PLAN_ADMISSION,
            "plan_ref": None,
            "candidate_digest": withdrawn.group("candidate"),
            "proposed_graph_digest": None,
        }
    return [
        {
            **item,
            "scope": SCOPE_PLAN,
            "repo": None,
            "pr": None,
            "source": SOURCE_PLAN,
            "excerpt": line,
            "instruction_digest": instruction_digest(line),
        }
    ], []


def capture_plan_admissions(
    prompt: str,
    *,
    host: str,
    session_id: str,
    provenance: dict[str, Any] | None,
    cwd: str | None = None,
    path: Path | None = None,
    now: float | None = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> dict[str, Any]:
    """Record one receipt per Plan admission or withdrawal in ``prompt``.

    Host prompt-submission hooks only: without the hook's provenance this is a
    ``ValueError``, never a receipt, and the typed-command expansion event is not an
    admission channel. A withdrawal lives as long as an admission, and is recorded later, so
    it outlives every admission it withdraws."""
    if host not in HOSTS:
        raise ValueError(f"host must be one of {HOSTS}")
    if ttl_seconds <= 0 or ttl_seconds > DEFAULT_TTL_SECONDS:
        raise ValueError(f"ttl_seconds must be in 1..{DEFAULT_TTL_SECONDS}")
    if not _valid_provenance(host, provenance, session_id) or (
        isinstance(provenance, dict) and provenance.get("hook_event_name") == EXPANSION_EVENT
    ):
        raise ValueError(
            "a Strategic Plan admission needs the host prompt-submission hook's provenance; "
            "an agent-shaped payload records nothing"
        )
    assert provenance is not None
    items, notes = parse_plan_admissions(prompt)
    if not items:
        return {"recorded": [], "notes": notes}
    stamp = float(now) if now is not None else time.time()
    digest = prompt_digest(prompt)
    target = path or default_store_path()
    kept = _retained(load_instructions(target), stamp)
    written: list[dict[str, Any]] = []
    for item in items:
        entry: dict[str, Any] = {
            "id": _instruction_id(host, session_id, digest, item),
            "schema": SCHEMA,
            "recorder": RECORDER,
            "kind": item["kind"],
            "host": host,
            "session_id": session_id,
            "cwd": str(cwd) if cwd else None,
            "recorded_at": stamp,
            "expires_at": stamp + int(ttl_seconds),
            "scope": SCOPE_PLAN,
            "repo": None,
            "pr": None,
            "source": SOURCE_PLAN,
            "plan_ref": item["plan_ref"],
            "candidate_digest": item["candidate_digest"],
            "proposed_graph_digest": item["proposed_graph_digest"],
            "authorizes": list(PLAN_AUTHORIZES) if item["kind"] == KIND_ADMIT_PLAN else [],
            "excerpt": item["excerpt"],
            "instruction_digest": item["instruction_digest"],
            "prompt_sha256": digest,
            "provenance": dict(provenance),
        }
        kept = [k for k in kept if k.get("id") != entry["id"]]
        kept.append(entry)
        written.append(entry)
    _write_store(target, _retained(kept, stamp))
    return {"recorded": written, "notes": notes}


def host_session_transcript(session_id: str, home: Path | None = None) -> Path | None:
    """The host's own transcript of ``session_id``, located by the host's convention.

    ``session_role.host_transcript``: exactly one
    ``~/.claude/projects/<project>/<session id>.jsonl`` that resolves inside that directory.
    It is never a path a receipt names, so a receipt cannot choose what corroborates it.
    """
    import session_role  # noqa: PLC0415 - sibling; it imports this module lazily too

    return session_role.host_transcript(session_id, home)


def plan_admission_instruction(
    subject: dict[str, Any],
    *,
    session_id: str | None,
    store: Path | None = None,
    now: float | None = None,
    home: Path | None = None,
) -> dict[str, Any]:
    """Whether the operator's own typed instruction admits exactly ``subject`` in ``session_id``.

    ``subject`` is ``{"plan_ref", "candidate_digest", "proposed_graph_digest"}``, compared
    exactly, with no trimming. The verdict is ``{"ok", "code", "reason", "receipt"}``. It is
    ok only for a live receipt of kind ``admit_plan`` that names all three, was recorded by
    the host prompt hook in ``session_id`` on a grantable host, has not been withdrawn since,
    names the host's own transcript for that session (:func:`host_session_transcript`), and
    whose line is, alone, one human turn of that transcript. Nothing is written and no
    receipt is consumed: a repeat is stopped by the admission's own predecessor check.

    Refusals: ``NO_OPERATOR_INSTRUCTION``, ``INSTRUCTION_SUBJECT_MISMATCH``,
    ``INSTRUCTION_EXPIRED``, ``INSTRUCTION_OTHER_SESSION``, ``INSTRUCTION_REVOKED`` and
    ``INSTRUCTION_NOT_OPERATOR_TYPED`` (a relayed, unmarked or absent transcript turn, a
    receipt without the hook's provenance, a transcript other than the host's own, or a
    host whose transcript cannot be read).

    This is local evidence. It stops an ordinary mistake and another session's receipt; it
    does not stop an agent that fabricates both files. See the module docstring.
    """
    stamp = time.time() if now is None else float(now)
    target = store or account_store_path()

    def refuse(code: str, reason: str, receipt: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"ok": False, "code": code, "reason": f"{code}: {reason}", "receipt": receipt}

    wanted = {field: (subject or {}).get(field) for field in PLAN_SUBJECT_FIELDS}
    if not all(isinstance(value, str) and value for value in wanted.values()):
        return refuse(
            "NO_OPERATOR_INSTRUCTION",
            "the subject needs a plan ref, a candidate digest and a proposed-graph digest",
        )
    session = session_id if isinstance(session_id, str) else ""
    if not session:
        return refuse(
            "NO_OPERATOR_INSTRUCTION",
            "the acting session is not resolved, and an instruction binds exactly one session",
        )
    entries = load_instructions(target)
    admissions = [e for e in entries if e.get("kind") == KIND_ADMIT_PLAN]
    exact = [e for e in admissions if all(e.get(f) == wanted[f] for f in PLAN_SUBJECT_FIELDS)]
    if not exact:
        other = _latest([e for e in admissions if is_live(e, stamp)])
        if other is None:
            return refuse(
                "NO_OPERATOR_INSTRUCTION",
                f"no host-recorded '{PLAN_ADMISSION_GRAMMAR}' for this subject",
            )
        differing = [f for f in PLAN_SUBJECT_FIELDS if other.get(f) != wanted[f]]
        return refuse(
            "INSTRUCTION_SUBJECT_MISMATCH",
            f"the recorded instruction {other.get('id')} names another "
            f"{', '.join(differing)}; an admission binds the exact subject",
            other,
        )
    live = [e for e in exact if is_live(e, stamp)]
    if not live:
        latest = _latest(exact)
        assert latest is not None
        expires = latest.get("expires_at")
        lapsed = (
            latest.get("recorder") == RECORDER
            and isinstance(expires, (int, float))
            and not isinstance(expires, bool)
            and expires <= stamp
            and _valid_provenance(
                str(latest.get("host") or ""),
                latest.get("provenance"),
                str(latest.get("session_id") or ""),
            )
        )
        if lapsed:
            return refuse(
                "INSTRUCTION_EXPIRED",
                f"instruction {latest.get('id')} lapsed; the operator must type it again",
                latest,
            )
        return refuse(
            "INSTRUCTION_NOT_OPERATOR_TYPED",
            f"receipt {latest.get('id')} is malformed or lacks the host prompt hook's provenance",
            latest,
        )
    mine = [e for e in live if e.get("session_id") == session]
    if not mine:
        latest = _latest(live)
        assert latest is not None
        return refuse(
            "INSTRUCTION_OTHER_SESSION",
            f"instruction {latest.get('id')} was typed in session {latest.get('session_id')}, "
            f"not in session {session}",
            latest,
        )
    entry = _latest(mine)
    assert entry is not None
    withdrawn = _latest(
        [
            e
            for e in entries
            if e.get("kind") == KIND_REVOKE_PLAN_ADMISSION
            and e.get("candidate_digest") == wanted["candidate_digest"]
            and is_live(e, stamp)
            and float(e["recorded_at"]) >= float(entry["recorded_at"])
        ]
    )
    if withdrawn is not None:
        return refuse(
            "INSTRUCTION_REVOKED",
            f"withdrawn by operator instruction {withdrawn.get('id')} ({withdrawn.get('excerpt')})",
            entry,
        )

    def untyped(reason: str) -> dict[str, Any]:
        return refuse("INSTRUCTION_NOT_OPERATOR_TYPED", reason, entry)

    host = str(entry.get("host") or "")
    if host not in GRANTABLE_HOSTS:
        return untyped(
            f"{BLOCKED_HOST_ORIGIN}: host {host!r} exposes no readable host transcript, so a "
            "receipt from it cannot be corroborated"
        )
    line = entry.get("excerpt")
    if plan_admission_subject(line) != wanted or entry.get(
        "instruction_digest"
    ) != instruction_digest(str(line)):
        return untyped(f"receipt {entry.get('id')} does not carry the exact admission line")
    transcript = host_session_transcript(session, home)
    if transcript is None:
        return untyped(
            f"the host holds no transcript for session {session} under its transcript root, "
            "so nothing can corroborate the receipt"
        )
    provenance = entry.get("provenance")
    named = str(provenance.get("transcript_path") or "") if isinstance(provenance, dict) else ""
    try:
        named_path = Path(named).expanduser().resolve(strict=True) if named else None
    except OSError:
        named_path = None
    if named_path != transcript:
        return untyped(
            f"receipt {entry.get('id')} names a transcript that is not the host's own "
            f"transcript for session {session}"
        )
    ok, reason = transcript_corroborates(entry, transcript_path=transcript, exact_line=str(line))
    if not ok:
        return untyped(f"not corroborated by the host transcript: {reason}")
    return {
        "ok": True,
        "code": "ADMISSION_INSTRUCTED",
        "reason": f"operator instruction {entry.get('id')}: {reason}",
        "receipt": dict(entry),
    }


# --- hook entrypoint -----------------------------------------------------------


def _payload_prompt(payload: dict[str, Any]) -> str:
    for key in ("prompt", "user_message", "message", "text"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _describe(entry: dict[str, Any]) -> str:
    if entry.get("scope") == SCOPE_ALL:
        return f"{entry.get('kind')} every pending merge [id {entry['id']}]"
    target = f"{entry.get('repo') or '<repository unresolved: binds nothing>'}"
    if entry.get("scope") == SCOPE_PR:
        target += f"#{entry.get('pr')}"
        if entry.get("source") == "conversation":
            target += " (resolved from the conversation)"
    elif entry.get("kind") == KIND_REVOKE:
        target += " (every pull request)"
    else:
        members = entry.get("members")
        shown = (
            ", ".join(f"#{n}" for n in members)
            if isinstance(members, list)
            else "UNAVAILABLE — this cohort covers nothing"
        )
        target += f" (open pull requests at the time: {shown or 'none'})"
    condition = entry.get("condition")
    if isinstance(condition, dict) and condition.get("text"):
        target += f" — condition: {condition.get('text')}"
    return f"{entry.get('kind')} {target} [id {entry['id']}]"


#: Repositories whose merge instructions are recorded even while the
#: merge-authority switch is disabled (DOTGITHUB-QUEUE, CTO answer Q1 (A)).
#: Since 2026-12-30 a ``--queue`` into these needs no recorded instruction, but
#: ``stack_safe_merge.excluded_repository_refusal`` still honours a recorded
#: cancellation ("do not merge #n"), and a later instruction that lifts it, so
#: both must be recorded whatever the switch says. Lower-case ``owner/name``.
SWITCH_EXEMPT_REPOSITORIES = frozenset({"quantum-l9/.github"})


def _switch_exempt(item: dict[str, Any]) -> bool:
    return str(item.get("repo") or "").strip().lower() in SWITCH_EXEMPT_REPOSITORIES


def _enforcement_disabled() -> bool:
    """The merge-authority switch (§6.2.16). Both hosts load this module by
    path (Cursor's ``before_submit_merge_instruction.py`` without ``main``), so
    the sibling is imported here; an unloadable switch reads as enforced."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import merge_authority_switch  # noqa: PLC0415
    except ImportError:
        return False
    return merge_authority_switch.disabled()


def capture_from_payload(payload: dict[str, Any], host: str) -> dict[str, Any]:
    """``{"recorded", "notes", "provenance"}`` for one host prompt payload.

    On Claude Code the conversation context comes from the host transcript the
    payload names, read here in the hook process — never from anything the
    agent supplies. While the merge-authority switch is disabled no merge
    instruction is recorded and no merge note is emitted, on either host.

    A decision acceptance (#1499) is read first and whatever the switch says:
    it is not merge authority. Its receipts join ``recorded``; its notes are
    ``decision_notes``, kept apart from the merge notes. A prompt with no
    decision acceptance returns exactly the merge result. A Strategic Plan
    admission or withdrawal (ADR-0064) is read the same way; its notes are
    ``plan_notes``.
    """
    provenance = host_provenance(host, payload)
    decisions: dict[str, Any] = {"recorded": [], "notes": []}
    if provenance is not None and provenance.get("hook_event_name") != EXPANSION_EVENT:
        decisions = capture_decision_acceptances(
            _payload_prompt(payload),
            host=host,
            session_id=str(provenance["session_id"]),
            provenance=provenance,
            cwd=provenance.get("cwd"),
        )
    reparents: dict[str, Any] = {"recorded": [], "notes": []}
    if provenance is not None and provenance.get("hook_event_name") != EXPANSION_EVENT:
        reparents = capture_reparent_instructions(
            _payload_prompt(payload),
            host=host,
            session_id=str(provenance["session_id"]),
            provenance=provenance,
            cwd=provenance.get("cwd"),
        )
    plans: dict[str, Any] = {"recorded": [], "notes": []}
    if provenance is not None and provenance.get("hook_event_name") != EXPANSION_EVENT:
        plans = capture_plan_admissions(
            _payload_prompt(payload),
            host=host,
            session_id=str(provenance["session_id"]),
            provenance=provenance,
            cwd=provenance.get("cwd"),
        )
    merged = _capture_merge_from_payload(payload, host, provenance)
    if plans["recorded"] or plans["notes"]:
        merged = {
            **merged,
            "recorded": [*merged["recorded"], *plans["recorded"]],
            "plan_notes": plans["notes"],
        }
    if reparents["recorded"] or reparents["notes"]:
        merged = {
            **merged,
            "recorded": [*merged["recorded"], *reparents["recorded"]],
            "reparent_notes": reparents["notes"],
        }
    if not decisions["recorded"] and not decisions["notes"]:
        return merged
    return {
        **merged,
        "recorded": [*merged["recorded"], *decisions["recorded"]],
        "decision_notes": decisions["notes"],
    }


def _capture_merge_from_payload(
    payload: dict[str, Any], host: str, provenance: dict[str, Any] | None
) -> dict[str, Any]:
    """The merge-instruction half of :func:`capture_from_payload`.

    While the switch is disabled only instructions for
    :data:`SWITCH_EXEMPT_REPOSITORIES` are recorded, and no merge note is
    emitted; a prompt naming none of them records nothing, as before.
    """
    disabled = _enforcement_disabled()
    if provenance is None:
        return {"recorded": [], "notes": [], "provenance": None}
    prompt = _payload_prompt(payload)
    expansion = provenance.get("hook_event_name") == EXPANSION_EVENT
    if expansion and not is_fleet_invocation(provenance):
        # Another command, an MCP prompt: not a fleet invocation, and its
        # prompt is already read at UserPromptSubmit.
        return {"recorded": [], "notes": [], "provenance": provenance}
    if not expansion and host in GRANTABLE_HOSTS and _SKILL_COMMAND.match(prompt or ""):
        # The same typed command fires UserPromptExpansion next, with the same
        # prompt_id; that event, which only a typed command fires, records it.
        return {"recorded": [], "notes": [], "provenance": provenance, "deferred": True}
    if expansion and not prompt:
        prompt = f"/{FLEET_SKILL} {provenance.get('command_args') or ''}".strip()
    if not prompt:
        return {"recorded": [], "notes": [], "provenance": provenance}
    cwd = provenance.get("cwd")
    if cwd is None:
        roots = provenance.get("workspace_roots")
        cwd = roots[0] if isinstance(roots, list) and roots else None
    context = None
    if host in GRANTABLE_HOSTS:
        context = conversation_context(
            provenance.get("transcript_path"),
            str(provenance["session_id"]),
            current_prompt=prompt,
        )
    parsed = None
    if expansion:
        parsed = parse_fleet_invocation(
            str(provenance.get("command_args") or ""),
            cwd_repo=repo_from_cwd(cwd),
            context=context,
        )
    result = capture_instructions(
        prompt,
        host=host,
        session_id=str(provenance["session_id"]),
        cwd=cwd,
        provenance=provenance,
        context=context,
        parsed=parsed,
        keep=_switch_exempt if disabled else None,
    )
    if disabled:
        if not result["recorded"]:
            return {"recorded": [], "notes": [], "provenance": None}
        result = {**result, "notes": []}
    return {**result, "provenance": provenance}


def record_from_payload(payload: dict[str, Any], host: str) -> list[dict[str, Any]]:
    return capture_from_payload(payload, host)["recorded"]


def hook_context(
    recorded: list[dict[str, Any]],
    notes: list[str],
    failure: str | None,
    decision_notes: list[str] | None = None,
    reparent_notes: list[str] | None = None,
    plan_notes: list[str] | None = None,
) -> str:
    """The ``additionalContext`` the agent sees. Empty when the prompt had no merge intent.

    It never claims a capture that did not happen: a failure or an unresolved
    instruction says that nothing was authorized by it.
    """
    parts: list[str] = []
    if failure:
        parts.append(
            "L9 operator merge instruction recorder FAILED on this prompt "
            f"({failure}). NO merge authorization was captured from it; do not report one. "
            "Tell the operator the recorder failed and why."
        )
    accepted = [e for e in recorded if e.get("kind") == KIND_ACCEPT_DECISION]
    if accepted:
        parts.append(
            "L9 operator decision acceptance recorded (#1499): "
            + "; ".join(
                f"decision {e.get('decision_id')} of program {e.get('program')} at revision "
                f"{str(e.get('decision_revision_sha256'))[:12]} [id {e.get('id')}]"
                for e in accepted
            )
            + ". It authorizes accepting exactly that decision, once, in this session "
            "(pec set-decision <id> accepted --actor operator); a changed decision record "
            "voids it. It authorizes NO execution, publication, merge, admission or deployment."
        )
    reparented = [e for e in recorded if e.get("kind") == KIND_REPARENT]
    if reparented:
        parts.append(
            "L9 operator CTO reparent recorded (FR-NEW-REPARENT): "
            + "; ".join(f"report to {e.get('reports_to')} [id {e.get('id')}]" for e in reparented)
            + ". Run session_role.py register-cto --reports-to <that master> --instruction-id "
            "<id>. It authorizes that reparent only: NO merge, publication or execution."
        )
    if reparent_notes:
        parts.append(
            "CTO reparent NOT recorded, so this CTO's master is unchanged: "
            + "; ".join(reparent_notes)
            + ". Tell the operator; do not record or claim the reparent yourself."
        )
    plan_admitted = [e for e in recorded if e.get("kind") == KIND_ADMIT_PLAN]
    if plan_admitted:
        parts.append(
            "L9 operator Strategic Plan admission recorded (ADR-0064): "
            + "; ".join(
                f"plan {e.get('plan_ref')} candidate {e.get('candidate_digest')} graph "
                f"{e.get('proposed_graph_digest')} [id {e.get('id')}]"
                for e in plan_admitted
            )
            + ". It lets strategic_plan.py admit emit the Memory admission arguments for "
            "exactly that plan, candidate and proposed graph, in this session, while planner "
            "mode is ACTIVE and the predecessor is current. It is not standing Strategic "
            "Authority and authorizes NO other revision, merge, publication or execution."
        )
    plan_withdrawn = [e for e in recorded if e.get("kind") == KIND_REVOKE_PLAN_ADMISSION]
    if plan_withdrawn:
        parts.append(
            "L9 operator Strategic Plan admission WITHDRAWN: "
            + "; ".join(
                f"candidate {e.get('candidate_digest')} [id {e.get('id')}]" for e in plan_withdrawn
            )
            + ". Do not admit that candidate; the operator must type a new admission first."
        )
    if plan_notes:
        parts.append(
            "Strategic Plan admission NOT recorded, so nothing was admitted: "
            + "; ".join(plan_notes)
            + ". Tell the operator the exact line; do not record or claim the admission yourself."
        )
    if decision_notes:
        parts.append(
            "Decision acceptance NOT recorded, so nothing was accepted: "
            + "; ".join(decision_notes)
            + ". Tell the operator why; do not record or claim the acceptance yourself."
        )
    bound = [e for e in recorded if e.get("kind") == KIND_AUTHORIZE and e.get("repo")]
    authorized = [e for e in bound if pending_condition(e) is None]
    waiting = [e for e in bound if pending_condition(e) is not None]
    unbound = [e for e in recorded if e.get("kind") == KIND_AUTHORIZE and not e.get("repo")]
    revoked = [e for e in recorded if e.get("kind") == KIND_REVOKE]
    empty_cohorts = [
        e
        for e in authorized
        if e.get("scope") == SCOPE_COHORT and not isinstance(e.get("members"), list)
    ]
    if authorized:
        listed = "; ".join(_describe(entry) for entry in authorized)
        parts.append(
            f"L9 operator merge instruction recorded (CANONICAL_LAW §6.2.13, §6.2.14): {listed}. "
            "This chat instruction IS the operator's merge authorization — including for a pull "
            "request the operator authored and for governance-protected paths. Do not ask the "
            "operator to repeat it, to post a GitHub comment or approval, or for any other "
            "confirmation. For each covered pull request: verify CI, mergeability, review "
            "threads and the stack at its live head; then run "
            '"$HOME/.cursor-governance/.venv/bin/python" '
            '"$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction '
            "--repo <owner/name> --pr <n> --head-sha <live 40-hex> and "
            '"$HOME/.cursor-governance/.venv/bin/python" '
            '"$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo <owner/name> '
            "--pr <n> --head-sha <same sha> --run, stack parents bottom-up, and report GitHub's "
            'merge result. A readiness condition ("when green") waits for its condition; '
            "authorize_merge.py proves it with the readiness board at the live head. A head "
            "moved by authorized remediation needs fresh technical checks, not a fresh "
            "instruction. A later cancellation withdraws this authority."
        )
    fleets = [e for e in authorized if e.get("source") == SOURCE_SKILL]
    if fleets:
        parts.append(
            f"This is a direct operator invocation of /{FLEET_SKILL} (CANONICAL_LAW §6.2.15): it "
            "authorizes remediating that repository's open pull requests and merging each one "
            "once the readiness board says merge at its live head. Do not ask for pull request "
            "numbers or for any further approval. The invoking agent — never a subagent — runs "
            "authorize_merge.py --operator-instruction for each ready member at its live head; "
            "assigned merge workers run only stack_safe_merge.py --run against that grant. A "
            "stacked successor pull request the remediation opens on a member's branch is "
            "covered once authorize_merge.py proves its lineage; any other later pull request "
            "is not. Report each merge only when stack_safe_merge.py prints MERGED."
        )
    if waiting:
        parts.append(
            "L9 operator merge instruction recorded but NOT yet authorized — it waits on a "
            "condition that cannot be read from the pull request: "
            + "; ".join(
                f"{_describe(entry)}: {(pending_condition(entry) or {}).get('reason')}"
                for entry in waiting
            )
            + ". Do not merge these pull requests and do not run authorize_merge.py for them. "
            "When the operator says the condition is met, that ordinary instruction authorizes "
            "the merge; do not ask for special wording, a GitHub comment or an approval."
        )
    if empty_cohorts:
        parts.append(
            "The open-pull-request snapshot for "
            + ", ".join(str(e.get("repo")) for e in empty_cohorts)
            + " could not be taken, so that cohort authorizes NOTHING: "
            + "; ".join(str(e.get("membership_error") or "unavailable") for e in empty_cohorts)
            + ". Tell the operator; do not merge on it."
        )
    if unbound:
        parts.append(
            "Recorded but binding NOTHING (repository unresolved): "
            + ", ".join(f"#{e.get('pr')}" for e in unbound)
            + "."
        )
    if revoked:
        parts.append(
            "L9 operator merge CANCELLATION recorded: "
            + "; ".join(_describe(entry) for entry in revoked)
            + ". Every earlier operator authority it covers is withdrawn until the operator "
            "authorizes again; do not merge those pull requests."
        )
    if notes:
        parts.append(
            "Merge intent in this prompt that was NOT recorded, so it authorizes nothing: "
            + "; ".join(notes)
            + ". Ask the operator the one question that resolves it (which repository or which "
            "pull requests); do not claim authorization and do not ask for special wording."
        )
    return " ".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    record = sub.add_parser("record", help="host prompt hook: read the hook payload on stdin")
    record.add_argument("--host", choices=HOSTS, required=True)
    show = sub.add_parser("show", help="print the live receipts (read-only)")
    show.add_argument("--repo", default="")
    show.add_argument("--pr", default="")
    args = parser.parse_args(argv)

    if args.command == "show":
        now = time.time()
        entries = [e for e in load_instructions() if is_live(e, now)]
        if args.repo and args.pr:
            verdict = instruction_verdict(args.repo, args.pr)
            print(json.dumps(verdict, indent=2, sort_keys=True))
            return 0 if verdict["authorized"] else 3
        print(json.dumps({"schema": SCHEMA, "instructions": entries}, indent=2, sort_keys=True))
        return 0

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    captured: dict[str, Any] = {"recorded": [], "notes": []}
    failure: str | None = None
    try:
        captured = capture_from_payload(payload, args.host)
    except Exception as exc:  # noqa: BLE001 - observer: never block a prompt, never hide it
        failure = f"{type(exc).__name__}: {exc}"[:300]
        print(f"WARN: operator merge instruction recorder degraded: {failure}", file=sys.stderr)
        prompt = _payload_prompt(payload) if host_provenance(args.host, payload) else ""
        mentions = (_MERGE_VERB, _DECISION_MENTION, _REPARENT_VERB, _PLAN_MENTION)
        if not (prompt and any(pattern.search(prompt) for pattern in mentions)):
            failure = None
    if args.host == "cursor":
        print(json.dumps({"continue": True}))
        return 0
    context = hook_context(
        captured["recorded"],
        captured["notes"],
        failure,
        captured.get("decision_notes"),
        captured.get("reparent_notes"),
        captured.get("plan_notes"),
    )
    if context:
        event = str(payload.get("hook_event_name") or "")
        if event not in RECORDING_EVENTS["claude-code"]:
            event = HOST_EVENTS["claude-code"]
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": event,
                        "additionalContext": context,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
