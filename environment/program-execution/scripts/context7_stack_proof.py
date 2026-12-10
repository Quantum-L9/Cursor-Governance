#!/usr/bin/env python3
"""Runner-owned stack-doc proof for PE campaigns.

Infer API / MCP / install / Docker / named products from the activate seed,
fetch current docs (Context7 HTTP, then official page GET, plus live MCP
schemas), write $HOME/.l9/primed/<id>/stack-proof.json, and validate.
Agent-written receipts without fetch evidence fail closed.

Context7 HTTP takes its bearer from capability_bind: the process environment
when that is already set, otherwise the Infisical grant, held in-process.
The value is never copied into os.environ, argv, or the receipt.
"""

from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
_OPS_LIB = _REPO_ROOT / "ops" / "lib"
_SECRETS = _REPO_ROOT / "ops" / "secrets"
if str(_OPS_LIB) not in sys.path:
    sys.path.insert(0, str(_OPS_LIB))

from safe_https import tls12_context  # noqa: E402

SCHEMA = "l9.program-execution.stack-proof.v1"
CONTEXT7_SEARCH = "https://context7.com/api/v2/libs/search"
CONTEXT7_CONTEXT = "https://context7.com/api/v2/context"
SECRET_RE = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{20,}"
    r"|CONTEXT7_API_KEY\s*=\s*\S+)",
    re.I,
)

API_RE = re.compile(
    r"\b(rest\s+api|graphql|openapi|vendor\s+api)\b",
    re.I,
)
#: Any URL on a real host is evidence of an upstream API: the classifier fails
#: closed, because an endpoint need not look like one (graph.microsoft.com,
#: hooks.slack.com, an AWS execute-api host). Only a reserved or documentation
#: host (RFC 2606 / RFC 6761) is excluded: it never serves a vendor contract, and
#: test fixtures use it by convention, so `wget -qO- https://example.invalid/x`
#: in a Make-recipe fixture (F-JUDGE-1) is not an integration.
URL_RE = re.compile(r"https?://([^\s/\"'<>`)?#]+)([^\s\"'<>`)]*)", re.I)
_RESERVED_HOSTS = frozenset({"example.com", "example.net", "example.org", "localhost"})
_RESERVED_TLDS = frozenset({"example", "invalid", "test", "localhost"})


def _reserved_host(host: str) -> bool:
    """True for an RFC 2606 / RFC 6761 documentation or special-use host."""
    name = host.rsplit("@", 1)[-1].split(":", 1)[0].strip(".").lower()
    if name in _RESERVED_HOSTS or name.rsplit(".", 1)[-1] in _RESERVED_TLDS:
        return True
    return any(name.endswith("." + reserved) for reserved in _RESERVED_HOSTS)


def names_api_url(text: str) -> bool:
    """True when ``text`` cites a URL on a real (non-reserved) host."""
    return any(not _reserved_host(match.group(1)) for match in URL_RE.finditer(text))


MCP_RE = re.compile(r"\b(mcp__|mcp server|mcp tool|model context protocol)\b", re.I)
INSTALL_RE = re.compile(
    r"\b(pip install|npm install|uv add|brew install|requirements\.txt|package\.json)\b",
    re.I,
)
DOCKER_RE = re.compile(r"\b(docker(?:file| compose)?|container image)\b", re.I)
EXTERNAL_PRODUCT_RE = re.compile(
    r"\b(context7|dataforseo|semgrep|github actions|next\.js)\b",
    re.I,
)
FRAMEWORK_PRODUCT_RE = re.compile(r"\b(fastapi|neo4j|pydantic)\b", re.I)
FRAMEWORK_INTENT_RE = re.compile(
    r"\b(install|upgrade|migrate|docker|driver|cypher|gds|openapi|new)\b",
    re.I,
)
PURE_FILE_RE = re.compile(
    r"\b(edit existing|existing-file|typo|comment only|rename only)\b",
    re.I,
)
LANGUAGE_NAME_ISO_RE = re.compile(
    r"""language_name\s*[:=]\s*["']([a-z]{2})["']""",
    re.I,
)

FetchFn = Callable[[str, dict[str, str] | None], tuple[int, str]]


class StackProofError(RuntimeError):
    def __init__(self, message: str, *, exit_code: int = 2) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def primed_receipt_path(campaign_id: str, primed_dir: Path | None = None) -> Path:
    root = primed_dir or (Path.home() / ".l9" / "primed")
    return root / campaign_id / "stack-proof.json"


def seed_text(seed: dict[str, Any]) -> str:
    parts = [
        str(seed.get("title") or ""),
        str(seed.get("objective") or ""),
        str(seed.get("problem_statement") or ""),
        json.dumps(seed.get("tasks") or [], sort_keys=True),
        json.dumps(seed.get("target") or {}, sort_keys=True),
        str(seed.get("docs_url") or ""),
    ]
    return "\n".join(parts)


def _around_window(text: str, start: int, end: int, size: int = 48) -> str:
    """Up to ``size`` characters either side of the mention, inside its own clause.

    An intent word in a neighbouring clause is not this mention's intent: "(no new
    Neo4j). Factor Pydantic validation" must not read "new" as intent for Pydantic.
    """
    left, right = _clause_bounds(text, start, end)
    return text[max(left, start - size) : min(right, end + size)]


#: Prohibition scoping (lane PEC-STACK-PROOF). A lane that only *forbids* a stack
#: ("no edit to Dockerfile", "do not touch docker-compose.yml", "no Docker changes")
#: does not use it. The judgement is clause-local and fails closed: a mention counts
#: as use unless its own clause is a recognised prohibition of it. A prohibition
#: never reaches across a sentence, a semicolon, a quoted field, a bracket or a
#: contrastive word ("but", "except", "then", ...), and an action verb between the
#: prohibition and the mention ("do not edit X and build the Docker image") or a
#: double negative ("never skip the docker build") leaves the mention as use.
_CLAUSE_BREAK_RE = re.compile(
    r"[.:](?=\s|$)|[;!?\n\r\"(){}\[\]`]|\s[-\u2013\u2014]+\s"
    r"|\b(?:but|except|unless|however|instead|then|other\s+than|apart\s+from|"
    r"only|also|plus|so|while|whereas|although|though)\b",
    re.I,
)
_PROHIBITION_LEAD_RE = re.compile(
    r"(?<![-\w])(?:"
    r"(?:must|should|shall|may|will|would|do|does|did|need|can|could)\s*(?:not\b|n't)"
    r"|cannot\b|can't|won't|mustn't|never\b|without\b|nor\b|zero\b"
    r"|no\b(?!\s+(?:longer|matter|later|sooner|less|more|fewer|doubt)\b)"
    r"|not\b(?!\s+(?:only|just|merely|yet|until)\b)"
    r")",
    re.I,
)
#: Words naming the act a prohibition forbids. Directly after the lead they are the
#: forbidden act ("no edit to", "do not touch"); after the object they start a new,
#: unprohibited instruction ("... and build the image").
_ACTION_WORD_RE = re.compile(
    r"(?:touch|edit|chang|modif|alter|updat|writ|rewrit|wrote|written|add|creat|delet|remov"
    r"|renam|mov|use|using|usag|call|invok|run|ran|build|built|install|introduc|import"
    r"|requir|depend|need|ship|commit|deploy|start|pull|push|mutat|reformat|regenerat"
    r"|bump|upgrad|migrat|implement|configur|launch|execut|spin|wire|wiring|integrat"
    r"|replac|patch|fix|refactor|test|enabl|instal)[a-z']*",
    re.I,
)
#: Verbs that invert a prohibition: "never skip the docker build" requires Docker.
_DOUBLE_NEGATIVE_RE = re.compile(
    r"(?:skip|omit|forget|forgot|neglect|fail|stop|disabl|drop|bypass|ignor|break|broke"
    r"|miss|leav|left|lose|lost|avoid|block|prevent|remov|delet|abandon|exclud|defer"
    r"|postpon|delay|hesitat|worry|overlook)[a-z']*",
    re.I,
)
_PROHIBITION_FILLER = frozenset(
    "to of in on into with for any anything the a an existing current this that these "
    "those its their our your ever further be being been is are by at from".split()
)
_PROHIBITION_MODIFIER = frozenset(
    "new additional extra further more other another second fresh separate".split()
)
_PROHIBITION_SUFFIX_RE = re.compile(
    r"\s*(?:(?:is|are|stays?|remains?|must\s+(?:stay|remain)|will\s+(?:stay|remain))\s+)?"
    r"(?:out\s+of\s+scope|not\s+in\s+scope|forbidden|prohibited|off[- ]limits|unchanged"
    r"|untouched|read[- ]only|excluded|frozen|not\s+(?:to\s+be\s+)?(?:touched|edited|changed"
    r"|modified))\b",
    re.I,
)
_SUFFIX_CONJUNCTION = frozenset("and or nor with while so plus then".split())
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'_-]*")


def _clause_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    """The clause around ``text[start:end]``: from the last break before it to the next."""
    left = 0
    for brk in _CLAUSE_BREAK_RE.finditer(text, 0, start):
        left = brk.end()
    nxt = _CLAUSE_BREAK_RE.search(text, end)
    return left, (nxt.start() if nxt else len(text))


def _prefix_prohibits(prefix: str) -> bool:
    leads = list(_PROHIBITION_LEAD_RE.finditer(prefix))
    if not leads:
        return False
    words = [w.lower() for w in _WORD_RE.findall(prefix[leads[-1].end() :])]
    object_seen = False
    for word in words:
        if _DOUBLE_NEGATIVE_RE.fullmatch(word):
            return False
        if _ACTION_WORD_RE.fullmatch(word):
            if object_seen:
                return False
            continue
        if word in _PROHIBITION_MODIFIER and not object_seen:
            continue
        if word in _PROHIBITION_FILLER or word in {"or", "nor", "and"}:
            continue
        object_seen = True
    return True


def _suffix_prohibits(suffix: str) -> bool:
    """``<stack> changes are out of scope``: a short trailing prohibition, no conjunction."""
    for cut in range(len(suffix) + 1):
        if cut and (suffix[cut - 1].isalnum() or suffix[cut - 1] in "_-"):
            continue
        if _PROHIBITION_SUFFIX_RE.match(suffix, cut):
            gap = [w.lower() for w in _WORD_RE.findall(suffix[:cut])]
            if len(gap) > 3 or any(w in _SUFFIX_CONJUNCTION for w in gap):
                return False
            return not any(_DOUBLE_NEGATIVE_RE.fullmatch(w) for w in gap)
    return False


def _is_prohibited(text: str, start: int, end: int) -> bool:
    """True only when the mention at ``text[start:end]`` sits inside a prohibition of it.

    Fails closed: any mention this cannot positively read as forbidden is use.
    """
    left, right = _clause_bounds(text, start, end)
    prefix, suffix = text[left:start], text[end:right]
    if _double_negation(prefix, suffix):
        return False
    if _prefix_prohibits(prefix):
        return True
    return _suffix_prohibits(suffix)


#: The lead that negates only when nothing else in the clause does: "deploy without
#: Docker" forbids Docker, "never deploy without Docker" requires it. ``nor`` is not
#: one: it continues a prohibition ("No Docker, nor Kubernetes"), it never inverts it
#: (audit of #1764 @ 5ddf5f4a, F1).
_DEPENDENT_LEAD_RE = re.compile(r"without\b", re.I)


def _double_negation(prefix: str, suffix: str) -> bool:
    """True when a ``without`` lead shares its clause with another negation.

    Audit of #1716 @ ce9af273: judging only the last lead read "Never deploy
    without Docker", "No merge without a docker build" and "Do not release without a
    Docker image" as forbidding Docker. Each requires it. Every lead in the clause,
    on either side of the mention, is judged; two negations of which one is
    ``without`` are read as use (fail closed), whatever their order ("Without Docker,
    never deploy", "Neither deploy nor release without Docker"). A ``nor`` with no
    ``without`` carries the prohibition on, so the clause is judged as a prohibition.
    """
    leads = [*_PROHIBITION_LEAD_RE.finditer(prefix), *_PROHIBITION_LEAD_RE.finditer(suffix)]
    if len(leads) < 2:
        return False
    return any(_DEPENDENT_LEAD_RE.fullmatch(lead.group(0)) for lead in leads)


def _used(pattern: re.Pattern[str], text: str) -> bool:
    """True when ``pattern`` names its stack in ``text`` outside a prohibition."""
    return any(not _is_prohibited(text, m.start(), m.end()) for m in pattern.finditer(text))


#: Package resolution for install commands (CTO directive on lane PEC-STACK-PROOF,
#: M2-SCHEMA): "install" is not a library. A Context7 search for libraryName
#: "install" proves nothing about what is installed and comes back empty
#: intermittently, so an install command that names packages proves those packages.
_INSTALL_COMMAND_RE = re.compile(
    r"\b(?:pip3?\s+install|uv\s+pip\s+install|uv\s+add|npm\s+install|brew\s+install)\b",
    re.I,
)
#: The command's argument list ends at a shell separator, a quote, a backtick or a
#: sentence end.
_COMMAND_END_RE = re.compile(r"&&|\|\||[;|\n\r\"`]|\\[nrt\"]|[.,](?=\s|$)")
#: Flags whose next token is their argument, not a package.
_ARG_FLAGS = frozenset(
    {
        "-r",
        "--requirement",
        "-c",
        "--constraint",
        "-e",
        "--editable",
        "-i",
        "--index-url",
        "--extra-index-url",
        "-f",
        "--find-links",
        "-t",
        "--target",
        "--prefix",
        "--root",
        "--python",
        "-p",
        "--group",
        "--optional",
        "--extra",
        "--registry",
        "--workspace",
        "-w",
        "--tag",
        "--cache",
    }
)
#: Words that end a prose argument list ("pip install httpx and pin it").
_ARG_STOPWORDS = frozenset(
    "and or then to in into for with from the a an of on at by as it this that "
    "these those so but if when".split()
)
_PACKAGE_RE = re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")


def _package_name(token: str) -> str:
    """``token`` without its version pin, extras or quoting, or "" when not a package."""
    token = token.strip("'\"`,()").lower()
    if not token or token.startswith(("-", ".", "/", "~")) or "://" in token:
        return ""
    if token.startswith("@"):
        scope, _, rest = token.partition("/")
        name = scope + "/" + rest.split("@", 1)[0]
    else:
        name = token.split("@", 1)[0]
    name = re.split(r"[\[<>=!~;]", name, maxsplit=1)[0]
    if name.endswith((".txt", ".json", ".toml", ".cfg", ".lock", ".whl", ".gz", ".zip")):
        return ""
    return name if _PACKAGE_RE.fullmatch(name) else ""


def install_packages(text: str) -> list[str]:
    """The packages unprohibited install commands in ``text`` name, version pins stripped.

    ``npm install --save-dev --save-exact ajv@8.20.0 ajv-formats@3.0.1`` names
    ``ajv`` and ``ajv-formats``. A command whose arguments name no package (``npm
    install`` from a lockfile, ``pip install -r requirements.txt``) contributes none.
    """
    found: list[str] = []
    for match in _INSTALL_COMMAND_RE.finditer(text):
        if _is_prohibited(text, match.start(), match.end()):
            continue
        end = _COMMAND_END_RE.search(text, match.end())
        args = text[match.end() : end.start() if end else len(text)].split()
        skip_next = False
        for token in args:
            if skip_next:
                skip_next = False
                continue
            if token.startswith("-"):
                skip_next = token.split("=", 1)[0] in _ARG_FLAGS and "=" not in token
                continue
            if token.lower() in _ARG_STOPWORDS:
                break
            name = _package_name(token)
            if not name:
                break
            if name not in found:
                found.append(name)
    return found


def _uses_api_url(text: str) -> bool:
    """``names_api_url``, less URLs that a clause only forbids calling."""
    return any(
        not _reserved_host(m.group(1)) and not _is_prohibited(text, m.start(), m.end())
        for m in URL_RE.finditer(text)
    )


def inference_seed(document: dict[str, Any]) -> dict[str, Any]:
    """The one seed both the stack-proof stage and the compile-time bind infer from.

    A campaign-source (``metadata`` / ``program``) is projected onto the fields the
    stage's seed view carries (``campaign_input.seed_view``): title, objective, problem
    statement, tasks, target and declared stack tools. An activate seed is already that
    shape and is returned unchanged. The bind used to rebuild its own seed (objective
    with a top-level fallback, no title), so the two stages could infer different tool
    sets from one campaign (STACKPROOF-INFER).

    The target is the stage's target too: when the source declares ``targets[]``, its
    resolved execution identity is merged over the raw ``target`` mapping exactly as the
    seed view does (alias gate first, then ``resolve_campaign_target``), so a repository
    name that mentions a product is inferred by both stages or by neither. A resolver
    refusal propagates; the stage refuses the same source.
    """

    if not isinstance(document.get("metadata"), dict) and not isinstance(
        document.get("program"), dict
    ):
        return document
    metadata = document.get("metadata") or {}
    program = document.get("program") or {}
    target = dict(document.get("target") or {})
    if document.get("targets"):
        compiler = _campaign_compiler()
        compiler.resolve_campaign_target_repository(document)
        target.update(compiler.resolve_campaign_target(document))
    return {
        "campaign_id": str(metadata.get("campaign_id") or program.get("id") or "").strip(),
        "title": str(metadata.get("title") or program.get("name") or "").strip(),
        "objective": str(program.get("objective") or "").strip(),
        "problem_statement": str(program.get("problem_statement") or "").strip(),
        "tasks": list(document.get("tasks") or []),
        "target": target,
        "stack_tools": list(document.get("stack_tools") or []),
    }


_COMPILER: Any = None


def _campaign_compiler() -> Any:
    """``compile_campaign_source``, the target resolver the stage's seed view uses.

    Loaded on first use: the compiler loads this module lazily inside its bind, so
    neither import runs at the other's import time.
    """

    global _COMPILER
    if _COMPILER is None:
        existing = sys.modules.get("compile_campaign_source")
        if existing is not None and hasattr(existing, "resolve_campaign_target"):
            _COMPILER = existing
        else:
            path = Path(__file__).resolve().parent / "compile_campaign_source.py"
            spec = importlib.util.spec_from_file_location("compile_campaign_source", path)
            if spec is None or spec.loader is None:
                raise StackProofError(f"cannot load {path}")
            module = importlib.util.module_from_spec(spec)
            sys.modules["compile_campaign_source"] = module
            spec.loader.exec_module(module)
            _COMPILER = module
    return _COMPILER


def _field_texts(seed: dict[str, Any]) -> list[str]:
    """``seed_text``'s fields, one string each.

    Inference judges negation inside one field: a "never" closing the title no longer
    negates the first word of the objective, which made the answer depend on which
    fields a caller happened to join (STACKPROOF-INFER).
    """

    return [
        str(seed.get("title") or ""),
        str(seed.get("objective") or ""),
        str(seed.get("problem_statement") or ""),
        json.dumps(seed.get("tasks") or [], sort_keys=True),
        json.dumps(seed.get("target") or {}, sort_keys=True),
        str(seed.get("docs_url") or ""),
    ]


def infer_tools(seed: dict[str, Any]) -> list[dict[str, str]]:
    fields = [text for text in _field_texts(seed) if text]
    found: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(name: str, kind: str) -> None:
        key = f"{kind}:{name.lower()}"
        if key in seen:
            return
        seen.add(key)
        found.append({"name": name, "kind": kind})

    # A detected product's name is its canonical lower-case spelling, so the tool a
    # receipt records and the tool a later check looks up never differ by case.
    for text in fields:
        for match in EXTERNAL_PRODUCT_RE.finditer(text):
            if not _is_prohibited(text, match.start(), match.end()):
                add(match.group(0).lower(), "product")
    for text in fields:
        for match in FRAMEWORK_PRODUCT_RE.finditer(text):
            if _is_prohibited(text, match.start(), match.end()):
                continue
            if FRAMEWORK_INTENT_RE.search(_around_window(text, match.start(), match.end())):
                add(match.group(0).lower(), "product")
    # API phrases are read in the prose only: a URL is judged by _uses_api_url,
    # so `graphql` in https://example.com/graphql cannot re-admit a reserved host.
    if any(_used(API_RE, URL_RE.sub(" ", text)) or _uses_api_url(text) for text in fields):
        add("upstream-api", "api")
    if any(_used(MCP_RE, text) for text in fields):
        add("mcp", "mcp")
    # An install command proves the packages it names; the generic "install" stands
    # only when an install is in play and no package could be parsed (fail closed).
    packages = [name for text in fields for name in install_packages(text)]
    for name in packages:
        # A package already proven as a product (pydantic) is one tool, not two.
        if not any(item["name"] == name for item in found):
            add(name, "install")
    if not packages and any(_used(INSTALL_RE, text) for text in fields):
        add("install", "install")
    if any(_used(DOCKER_RE, text) for text in fields):
        add("docker", "docker")
    for item in seed.get("stack_tools") or []:
        if isinstance(item, dict) and item.get("name"):
            add(str(item["name"]), str(item.get("kind") or "product"))
        elif isinstance(item, str) and item.strip():
            add(item.strip(), "product")
    return found


def is_pure_file_edit(seed: dict[str, Any], inferred: list[dict[str, str]]) -> bool:
    if inferred:
        return False
    return bool(PURE_FILE_RE.search(seed_text(seed)))


def resolve_context7() -> tuple[str, str]:
    """Bearer for the live Context7 GET, and the bind source name.

    A key already in this process is used as-is and is not entered into the
    bind cache. When it is absent, capability_bind resolves the Infisical
    grant and holds it in-process. This function never writes os.environ.
    """
    present = os.environ.get("CONTEXT7_API_KEY", "").strip()
    if present:
        return present, "env"
    if str(_SECRETS) not in sys.path:
        sys.path.insert(0, str(_SECRETS))
    try:
        import capability_bind as cb
    except ImportError:
        return "", "unknown"
    value = (cb.bind("CONTEXT7_API_KEY") or "").strip()
    source = cb.literal_source(cb.bind_status("CONTEXT7_API_KEY")["source"])
    return value, source


def _headers() -> dict[str, str]:
    key, source = resolve_context7()
    if not key:
        raise StackProofError(
            f"CONTEXT7_API_KEY missing on the live stack-proof path (source={source})"
        )
    return {
        "User-Agent": "l9-pe-stack-proof/1",
        "Authorization": f"Bearer {key}",
    }


ALLOWED_FETCH_SCHEMES = frozenset({"https"})


def require_https_url(url: str) -> urllib.parse.SplitResult:
    """Refuse file:// and every non-https scheme before urllib sees the URL."""
    parsed = urllib.parse.urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_FETCH_SCHEMES:
        msg = f"refusing non-https URL scheme: {scheme or '<empty>'}"
        raise StackProofError(msg)
    if not parsed.netloc:
        msg = "refusing URL without host"
        raise StackProofError(msg)
    if parsed.username or parsed.password:
        msg = "refusing URL with embedded credentials"
        raise StackProofError(msg)
    return parsed


class _HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow https→https only; drop Authorization when the host changes."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = require_https_url(newurl)
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is None:
            return None
        old_host = (urllib.parse.urlsplit(req.full_url).netloc or "").lower()
        if (parsed.netloc or "").lower() != old_host:
            for name in ("Authorization", "authorization"):
                try:
                    new_req.remove_header(name)
                except KeyError:
                    # Header not present on this request; nothing to remove.
                    continue
        return new_req


def default_fetch(url: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
    require_https_url(url)
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "l9-pe-stack-proof/1"})
    context = tls12_context()
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context),
        _HttpsOnlyRedirectHandler(),
    )
    try:
        with opener.open(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return int(exc.code), body
    except StackProofError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise StackProofError(f"GET failed for {url}: {exc}") from exc


def extract_constraints(text: str) -> list[str]:
    constraints: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or len(line) < 12:
            continue
        if SECRET_RE.search(line):
            continue
        if re.search(
            r"\b(must|required|do not|never|one of|enum|"
            r"language_name|language_code)\b",
            line,
            re.I,
        ):
            constraints.append(line[:240])
        if len(constraints) >= 8:
            break
    if not constraints and text.strip():
        snippet = " ".join(text.split())[:240]
        if snippet and not SECRET_RE.search(snippet):
            constraints.append(snippet)
    return constraints


def _digest(body: str) -> str:
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def context7_fetch(
    name: str,
    query: str,
    *,
    fetch: FetchFn,
) -> dict[str, Any] | None:
    params = urllib.parse.urlencode({"libraryName": name, "query": query})
    status, body = fetch(f"{CONTEXT7_SEARCH}?{params}", _headers())
    if status != 200:
        return None
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list) or not results:
        return None
    first = results[0] if isinstance(results[0], dict) else {}
    library_id = str(first.get("id") or "")
    if not library_id:
        return None
    ctx_params = urllib.parse.urlencode({"libraryId": library_id, "query": query, "type": "json"})
    ctx_status, ctx_body = fetch(f"{CONTEXT7_CONTEXT}?{ctx_params}", _headers())
    if ctx_status != 200 or not ctx_body.strip():
        return None
    return {
        "source": "context7",
        "library_id": library_id,
        "page_urls": [CONTEXT7_CONTEXT],
        "body": ctx_body,
        "http_status": ctx_status,
        "digest": _digest(ctx_body),
        "bytes": len(ctx_body.encode("utf-8")),
    }


def official_docs_fetch(
    url: str,
    *,
    fetch: FetchFn,
    source: str,
) -> dict[str, Any] | None:
    if not url.startswith("https://"):
        raise StackProofError(f"docs_url must be https: {url}")
    status, body = fetch(url, {"User-Agent": "l9-pe-stack-proof/1"})
    if status != 200 or len(body.strip()) < 40:
        return None
    return {
        "source": source,
        "library_id": "",
        "page_urls": [url],
        "body": body,
        "http_status": status,
        "digest": _digest(body),
        "bytes": len(body.encode("utf-8")),
    }


#: Validated official-docs records (lane STACK-DOCS): a committed snapshot of an
#: official documentation page, its https source URL, when it was fetched and the
#: sha256 of exactly what was fetched. The snapshot is stored gzip-compressed so
#: whitespace and end-of-file text hooks never rewrite the fetched bytes. The
#: stage verifies the digest offline, so a surface without Context7 (it needs
#: OAuth) still proves a stack from official docs, and a snapshot edited after
#: the fetch no longer proves anything.
STACK_DOCS_DIR = Path(__file__).resolve().parents[1] / "registry" / "stack-docs"
STACK_DOCS_SCHEMA = "l9.program-execution.stack-docs-record.v1"
_RECORD_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")


def stack_docs_record_path(name: str, records_dir: Path | None = None) -> Path | None:
    """Where the record for ``name`` lives, or None when the name cannot be a file name."""
    key = name.strip().lower()
    if not _RECORD_NAME_RE.match(key):
        return None
    return (records_dir or STACK_DOCS_DIR) / f"{key}.json"


def validate_stack_docs_record(record: Any, name: str, records_dir: Path) -> tuple[str, list[str]]:
    """The snapshot body and the reasons ``record`` is not a validated official-docs record."""
    errors: list[str] = []
    if not isinstance(record, dict):
        return "", ["record is not an object"]
    if record.get("schema") != STACK_DOCS_SCHEMA:
        errors.append(f"schema is not {STACK_DOCS_SCHEMA}")
    if str(record.get("name") or "").strip().lower() != name.strip().lower():
        errors.append(f"record names {record.get('name')!r}, not {name!r}")
    url = str(record.get("source_url") or "")
    if not url:
        errors.append("source_url missing")
    else:
        try:
            require_https_url(url)
        except StackProofError as exc:
            errors.append(f"source_url refused: {exc}")
    fetched_at = str(record.get("fetched_at") or "")
    try:
        datetime.fromisoformat(fetched_at.replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"fetched_at is not an ISO-8601 time: {fetched_at!r}")
    if record.get("http_status") != 200:
        errors.append("http_status is not 200")
    snapshot_name = str(record.get("snapshot") or "")
    snapshot = records_dir / snapshot_name
    if not snapshot_name or "/" in snapshot_name or "\\" in snapshot_name:
        errors.append("snapshot must name a file beside the record")
        return "", errors
    if not snapshot.is_file():
        errors.append(f"snapshot missing: {snapshot_name}")
        return "", errors
    if not snapshot_name.endswith(".gz"):
        errors.append("snapshot must be a .gz file (byte-exact; text hooks never rewrite it)")
        return "", errors
    try:
        raw = gzip.decompress(snapshot.read_bytes())
    except (OSError, EOFError) as exc:
        errors.append(f"snapshot is not gzip: {exc}")
        return "", errors
    body = raw.decode("utf-8", errors="replace")
    if record.get("digest") != _digest(body):
        errors.append("digest does not match the snapshot")
    if record.get("bytes") != len(raw):
        errors.append("bytes does not match the snapshot")
    return body, errors


def validated_docs_record_fetch(
    name: str, *, records_dir: Path | None = None
) -> dict[str, Any] | None:
    """A committed, digest-verified official-docs snapshot for ``name``, or None when absent.

    An absent record is a miss, so the stage still FAILs for a stack nobody
    recorded. A present record that does not verify is refused outright rather
    than read as a miss: a wrong digest or a missing URL is a defect to repair.
    """
    path = stack_docs_record_path(name, records_dir)
    if path is None or not path.is_file():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StackProofError(f"stack-docs record for {name} is not JSON: {exc}") from exc
    body, errors = validate_stack_docs_record(record, name, path.parent)
    if errors:
        raise StackProofError(f"stack-docs record for {name} rejected: " + "; ".join(errors))
    return {
        "source": "validated_docs_record",
        "library_id": "",
        "page_urls": [str(record["source_url"])],
        "body": body,
        "http_status": 200,
        "digest": str(record["digest"]),
        "bytes": int(record["bytes"]),
        "fetched_at": str(record["fetched_at"]),
    }


def record_stack_docs(
    name: str,
    url: str,
    *,
    snapshot_suffix: str,
    records_dir: Path | None = None,
    fetch: FetchFn | None = None,
) -> Path:
    """Fetch an official docs page once and commit it as a validated record.

    Operator tooling: the snapshot is exactly the fetched body, so its digest is
    the digest of what was fetched. Never hand-edit a snapshot; re-record it.
    """
    path = stack_docs_record_path(name, records_dir)
    if path is None:
        raise StackProofError(f"not a recordable stack name: {name!r}")
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", snapshot_suffix):
        raise StackProofError(f"snapshot suffix must look like .md: {snapshot_suffix!r}")
    require_https_url(url)
    status, body = (fetch or default_fetch)(url, {"User-Agent": "l9-pe-stack-proof/1"})
    if status != 200 or len(body.strip()) < 40:
        raise StackProofError(f"GET {url} returned {status}; nothing recorded")
    if SECRET_RE.search(body):
        raise StackProofError(f"GET {url} returned secret-shaped content; nothing recorded")
    raw = body.encode("utf-8")
    snapshot = path.with_name(path.stem + snapshot_suffix + ".gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 keeps the archive bytes a function of the fetched bytes alone.
    snapshot.write_bytes(gzip.compress(raw, mtime=0))
    record = {
        "schema": STACK_DOCS_SCHEMA,
        "name": path.stem,
        "source_url": url,
        "fetched_at": utc_now(),
        "http_status": status,
        "bytes": len(raw),
        "digest": _digest(body),
        "snapshot": snapshot.name,
    }
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def inspect_mcp_schemas(name: str) -> dict[str, Any] | None:
    roots = [
        Path.home() / ".claude" / "plugins" / "cache" / "claude-plugins-official" / "context7",
        Path.home() / ".cursor" / "mcp.json",
    ]
    blobs: list[str] = []
    urls: list[str] = []
    for root in roots:
        if root.is_file():
            text = root.read_text(encoding="utf-8", errors="replace")
            if name.lower() in text.lower() or "context7" in text.lower():
                blobs.append(text[:4000])
                urls.append(str(root))
        elif root.is_dir():
            for path in root.rglob("*.json"):
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if "resolve-library-id" in text or "query-docs" in text:
                    blobs.append(text[:4000])
                    urls.append(str(path))
                    break
    if not blobs:
        return None
    body = "\n".join(blobs)
    return {
        "source": "mcp_schema",
        "library_id": "",
        "page_urls": urls[:4],
        "body": body,
        "http_status": 200,
        "digest": _digest(body),
        "bytes": len(body.encode("utf-8")),
    }


def tool_cache_key(tool: dict[str, str], seed: dict[str, Any]) -> str:
    """Fingerprint of everything a single tool's proof actually depends on.

    Deliberately narrower than the seed: proving `neo4j` reads the tool's own
    identity, the objective used as the search query, and a docs override. It
    does not read the task list. Keying the whole receipt on the whole seed --
    which is what preparation used to do -- meant editing one task's validation
    command re-fetched every tool's documentation over the network, so the stage
    an operator repeats most was also the one that paid full price every time.
    """
    return _digest(
        json.dumps(
            {
                "name": tool.get("name"),
                "kind": tool.get("kind"),
                "query": str(seed.get("objective") or tool.get("name") or "")[:200],
                "docs_url": str(seed.get("docs_url") or tool.get("docs_url") or "").strip(),
            },
            sort_keys=True,
        )
    )


def fetch_one_tool(
    tool: dict[str, str],
    seed: dict[str, Any],
    *,
    fetch: FetchFn,
) -> dict[str, Any]:
    name = tool["name"]
    query = str(seed.get("objective") or name)[:200]
    docs_url = str(seed.get("docs_url") or tool.get("docs_url") or "").strip()
    last_error = "unknown"
    for attempt in (1, 2):
        fetched: dict[str, Any] | None = None
        try:
            if tool["kind"] == "mcp":
                fetched = inspect_mcp_schemas(name)
            context7_error = ""
            if fetched is None:
                # Context7 unavailable (no key: it needs OAuth on some surfaces)
                # is a miss, not the end of the attempt: the official-docs
                # fallbacks below still run, and still demand fetch evidence.
                try:
                    fetched = context7_fetch(name, query, fetch=fetch)
                except StackProofError as exc:
                    context7_error = f" ({exc})"
            if fetched is None and docs_url:
                fetched = official_docs_fetch(docs_url, fetch=fetch, source="docs_url")
            if fetched is None:
                fetched = validated_docs_record_fetch(name)
            if fetched is None:
                last_error = (
                    f"Context7 miss{context7_error} and no validated official docs for {name}"
                )
                continue
            constraints = extract_constraints(str(fetched.get("body") or ""))
            if not constraints:
                last_error = f"no constraints extracted for {name}"
                continue
            return {
                "name": name,
                "kind": tool["kind"],
                "source": fetched["source"],
                "library_id": fetched.get("library_id") or "",
                "page_urls": list(fetched.get("page_urls") or []),
                "constraints": constraints,
                "fetch_evidence": {
                    "http_status": fetched["http_status"],
                    "bytes": fetched["bytes"],
                    "digest": fetched["digest"],
                    **({"fetched_at": fetched["fetched_at"]} if fetched.get("fetched_at") else {}),
                },
                "attempts": attempt,
            }
        except StackProofError as exc:
            last_error = str(exc)
    raise StackProofError(last_error)


def validate_receipt(receipt: dict[str, Any], inferred: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    if str(receipt.get("schema") or "") != SCHEMA:
        errors.append("receipt schema is not stack-proof.v1")
    if str(receipt.get("status") or "") != "pass":
        errors.append("receipt status is not pass")
    tools = receipt.get("tools")
    if not isinstance(tools, list):
        errors.append("receipt tools missing")
        return errors
    by_name = {str(item.get("name")): item for item in tools if isinstance(item, dict)}
    for tool in inferred:
        item = by_name.get(tool["name"])
        if item is None:
            errors.append(f"missing tool {tool['name']}")
            continue
        if not item.get("constraints"):
            errors.append(f"{tool['name']} has no constraints")
        evidence = item.get("fetch_evidence")
        if not isinstance(evidence, dict) or not evidence.get("digest"):
            errors.append(f"{tool['name']} missing fetch evidence")
        dumped = json.dumps(item, sort_keys=True)
        if SECRET_RE.search(dumped):
            errors.append(f"{tool['name']} receipt contains secret material")
    return errors


def seed_contradicts(seed: dict[str, Any], receipt: dict[str, Any]) -> list[str]:
    text = seed_text(seed)
    errors: list[str] = []
    constraints = []
    for item in receipt.get("tools") or []:
        if isinstance(item, dict):
            constraints.extend(str(c) for c in (item.get("constraints") or []))
    joined = "\n".join(constraints)
    iso = LANGUAGE_NAME_ISO_RE.search(text)
    if iso and re.search(r"language_name.*(English|full (english )?name)", joined, re.I):
        errors.append(
            f"seed sets language_name={iso.group(1)!r} but docs require the full English name"
        )
    return errors


def write_receipt(path: Path, receipt: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_receipt(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise StackProofError(f"stack-proof receipt missing: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StackProofError(f"stack-proof receipt is not JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise StackProofError("stack-proof receipt must be an object")
    return raw


def prove_stack(
    seed: dict[str, Any],
    *,
    primed_dir: Path | None = None,
    fetch: FetchFn | None = None,
    tool_cache: Any | None = None,
) -> dict[str, Any]:
    campaign_id = str(seed.get("campaign_id") or "").strip()
    if not campaign_id:
        raise StackProofError("seed campaign_id is required")
    inferred = infer_tools(inference_seed(seed))
    if not inferred:
        receipt = {
            "schema": SCHEMA,
            "campaign_id": campaign_id,
            "status": "pass",
            "pure_file_edit": is_pure_file_edit(seed, inferred),
            "skipped": "no-external-stack",
            "tools": [],
            "fetched_at": utc_now(),
            "validator": {"ok": True, "errors": []},
        }
        path = primed_receipt_path(campaign_id, primed_dir)
        write_receipt(path, receipt)
        receipt["path"] = str(path)
        return receipt
    fetch_fn = fetch or default_fetch
    tools: list[dict[str, Any]] = []
    if inferred:
        for tool in inferred:
            # Prove each tool once, and only the tools this campaign still owes
            # evidence for. The receipt is still whole -- coverage is a gate, not
            # an optimisation -- but a tool already proven costs no network.
            key = tool_cache_key(tool, seed)
            proven = tool_cache.get("stack_proof_tool", key) if tool_cache is not None else None
            if not isinstance(proven, dict):
                proven = fetch_one_tool(tool, seed, fetch=fetch_fn)
                if tool_cache is not None:
                    tool_cache.put("stack_proof_tool", key, proven)
            tools.append(proven)
    receipt = {
        "schema": SCHEMA,
        "campaign_id": campaign_id,
        "status": "pass",
        "pure_file_edit": not inferred,
        "tools": tools,
        "fetched_at": utc_now(),
        "validator": {"ok": True, "errors": []},
    }
    errors = validate_receipt(receipt, inferred)
    errors.extend(seed_contradicts(seed, receipt))
    if errors:
        receipt["status"] = "fail"
        receipt["validator"] = {"ok": False, "errors": errors}
        write_receipt(primed_receipt_path(campaign_id, primed_dir), receipt)
        raise StackProofError("stack-proof failed: " + "; ".join(errors))
    path = primed_receipt_path(campaign_id, primed_dir)
    write_receipt(path, receipt)
    receipt["path"] = str(path)
    return receipt


def require_existing_receipt(
    campaign_id: str,
    extra_text: str = "",
    *,
    primed_dir: Path | None = None,
) -> dict[str, Any]:
    inferred = infer_tools(
        {
            "campaign_id": campaign_id,
            "objective": extra_text,
            "problem_statement": extra_text,
            "tasks": [{"title": extra_text, "objective": extra_text}],
        }
    )
    path = primed_receipt_path(campaign_id, primed_dir)
    if not path.is_file():
        if not inferred:
            return {"status": "pass", "skipped": "no-receipt-no-new-tools"}
        raise StackProofError(
            "re-entry stack-proof required for new tools: "
            + ", ".join(tool["name"] for tool in inferred)
        )
    receipt = load_receipt(path)
    covered = {str(item.get("name", "")).lower() for item in receipt.get("tools") or []}
    missing = [tool["name"] for tool in inferred if tool["name"].lower() not in covered]
    if missing:
        raise StackProofError("re-entry stack-proof required for new tools: " + ", ".join(missing))
    errors = validate_receipt(receipt, [t for t in inferred if t["name"].lower() in covered])
    if receipt.get("status") != "pass" or errors:
        raise StackProofError("existing stack-proof is not valid for re-entry")
    return receipt


def main(argv: list[str] | None = None) -> int:
    """`record NAME URL --suffix .md`: fetch an official docs page into a validated record."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    record = sub.add_parser("record", help="fetch an official docs page as a stack-docs record")
    record.add_argument("name")
    record.add_argument("url")
    record.add_argument("--suffix", default=".md", help="snapshot file suffix (.md, .rst, ...)")
    args = parser.parse_args(argv)
    try:
        path = record_stack_docs(args.name, args.url, snapshot_suffix=args.suffix)
    except StackProofError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return exc.exit_code
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
