#!/usr/bin/env python3
"""Converge the whole memory pin to one release, atomically (MEM-FOLLOW-DEPLOYED, MC-A164).

The ``refresh`` of the ``memory`` binding in ``.l9/bindings.yaml``. Core's binding
engine (l9-ci-core ``tools/l9_bindings/apply.py`` ``refresh``) runs it in this checkout
as ``python3 ops/scripts/memory_pin_refresh.py --package {package} --version {version}
--lock {lock}``, re-reads the lock and blocks unless it pins ``version``, then rewrites
the declared fields of ``ops/config/memory-binding.json`` (to the values this already
wrote, so its pass is a no-op on them).

The engine hands a refresh only {package, version, lock}, and it writes only the fields
it declares. Every other rebind obligation of
``skills/l9-memory-consumer-rebind/references/binding-owners.md`` is therefore this
script's, or it goes stale on every release (#2134 left the wheel name, the sdist, the
tag object, the publish run, the canonical epoch and the law section at the previous
pin). One run converges all of them:

* ``pyproject.toml``: every exact pin of ``--package`` (extras included), then
  ``uv lock --upgrade-package`` regenerates that one distribution.
* ``ops/config/memory-binding.json``: version, source ref and peeled commit, tag and tag
  object, wheel digest, sdist name and digest, publish run, the build recipe facts
  (``source_date_epoch``, ``build_backend_constraint``) and the prose that names them.
* ``ops/config/memory-canonical-epoch.json``: the same release identity.
* ``ops/config/memory-receipt-contract.json``: the release its receipts are read from.
* ``CANONICAL_LAW.md``: one added pin section, and ``AGENTS.md``: one pin-fact
  correction (both ``additive_only``; never a rewrite). Each goes right after the previous
  pin's section, not at the end of the file, where other lanes append and two appends
  conflict.
* The prose that states the live pin (``PROSE_CARRIERS``): the "package pin is" line of
  ``rules/03-graphiti-memory.mdc`` and ``rules/98-graphiti-memory-gate.mdc``, and the
  four pin statements of ``ops/memory/README.md``. Every earlier rebind moved these by
  hand (MEM-REBIND-348); a refresh that skipped them left always-apply rules naming the
  previous pin (F-membinding-02). Their generated projections
  (``environment/generated/llm-rules/**``, ``RULES-MANIFEST``) stay the projector's:
  ``ops/scripts/sync_generated_artifacts.py`` regenerates them, never this script.

Evidence comes from the producer named by the binding's ``source.repository``, over the
GitHub REST API: the annotated tag (object and peeled commit), the release assets and
their digests, the successful ``publish.yml`` run for that commit, and the build recipe
at that commit. Then it is checked against an independent source: the wheel and sdist
hashes ``uv lock`` resolved from the registry must equal the release assets. Missing or
contradictory evidence refuses convergence.

Atomic: all evidence is fetched and checked before anything is written; a failed lock
restores ``pyproject.toml`` and ``uv.lock``; the three documents are written to temporary
files and swapped in only after every check passed, and any failure while swapping
restores every original. Idempotent: a second run for the same release writes nothing.
It never claims a proof: ``proved_at`` becomes pending when the pin moves, because only
``.github/workflows/memory-cross-repo.yml`` proves a binding.

Standard library only, since the engine runs it before any environment exists.
"""

from __future__ import annotations

import argparse
import base64
import dataclasses
import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
from collections.abc import Callable, Mapping
from json.decoder import scanstring
from pathlib import Path
from typing import Any

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
PACKAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REPOSITORY_RE = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
EPOCH_RE = re.compile(r"""\bSOURCE_DATE_EPOCH:\s*["']?(\d+)["']?""")
SETUPTOOLS_RE = re.compile(r"^setuptools==\d+(?:\.\d+)*$")

BINDING = "ops/config/memory-binding.json"
EPOCH = "ops/config/memory-canonical-epoch.json"
RECEIPTS = "ops/config/memory-receipt-contract.json"
_RECEIPTS_NOTE_RE = re.compile(r"receipts of package \d+\.\d+\.\d+")
LAW = "CANONICAL_LAW.md"
AGENTS = "AGENTS.md"
PUBLISH_WORKFLOW = "publish.yml"

# Prose that states the live pin. Each pattern must match at least once; its ``version``
# group (and ``commit``, where present) is what the refresh rewrites and --check compares.
# A carrier that no longer matches refuses: an unrecognised pin statement is unknown, not
# converged (F-membinding-02).
_V = r"(?P<version>\d+\.\d+\.\d+)"
_RULE_PIN_RE = re.compile(
    r"This repository's package pin is\s+" + _V + r"\s+\(`ops/config/memory-binding\.json`"
)


def prose_carriers(package: str) -> dict[str, tuple[re.Pattern[str], ...]]:
    """Every prose file that states the live pin, with the patterns that find it."""
    return {
        "rules/03-graphiti-memory.mdc": (_RULE_PIN_RE,),
        "rules/98-graphiti-memory-gate.mdc": (_RULE_PIN_RE,),
        "ops/memory/README.md": (
            re.compile(r"`(?P<commit>[0-9a-f]{40})`, the commit annotated tag `v" + _V + "`"),
            re.compile(r"in `ops/config/memory-binding\.json` is `" + _V + "` / "),
            re.compile(r"`" + re.escape(package) + r"\[postgres\]==" + _V + "`"),
            re.compile(r"`" + _V + r"` is the current exact package binding\."),
        ),
    }


def prose_text(
    text: str, patterns: tuple[re.Pattern[str], ...], version: str, commit: str, where: str
) -> str:
    """``text`` with every pin statement naming ``version`` (and ``commit``)."""
    edits: list[tuple[int, int, str]] = []
    for pattern in patterns:
        matches = list(pattern.finditer(text))
        if not matches:
            raise RefreshError(f"{where} no longer states the memory pin ({pattern.pattern})")
        for match in matches:
            for name, value in (("version", version), ("commit", commit)):
                if name in pattern.groupindex:
                    edits.append((match.start(name), match.end(name), value))
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start] + value + text[end:]
    return text


def prose_problems(
    text: str, patterns: tuple[re.Pattern[str], ...], version: str, commit: str, where: str
) -> list[str]:
    """Every pin statement in ``text`` that names another release, or is missing."""
    problems: list[str] = []
    for pattern in patterns:
        matches = list(pattern.finditer(text))
        if not matches:
            problems.append(f"{where} states no memory pin ({pattern.pattern})")
        for match in matches:
            for name, value in (("version", version), ("commit", commit)):
                if name in pattern.groupindex and match.group(name) != value:
                    problems.append(
                        f"{where} pin statement is {match.group(name)!r}, "
                        f"the pinned release is {value!r}"
                    )
    return problems


Fetch = Callable[[str], Any]
JsonPath = tuple[str | int, ...]


class RefreshError(RuntimeError):
    """The pin could not be converged; the message says why. Nothing was left moved."""


# --- pyproject ------------------------------------------------------------------------


def pin_pattern(package: str) -> re.Pattern[str]:
    """``"<package>[extras]==X.Y.Z"`` inside a quoted dependency string."""
    return re.compile(
        r'(?P<head>"' + re.escape(package) + r"(?:\[[A-Za-z0-9_,.\- ]+\])?==)"
        r'(?P<version>\d+\.\d+\.\d+)(?P<tail>")'
    )


def rewrite_pyproject(text: str, package: str, version: str) -> tuple[str, int]:
    """Return the rewritten text and how many exact pins it carried."""
    pattern = pin_pattern(package)
    count = len(pattern.findall(text))
    if count == 0:
        raise RefreshError(f"pyproject.toml has no exact pin of {package} to move")
    return pattern.sub(lambda m: f"{m['head']}{version}{m['tail']}", text), count


# --- format-preserving JSON splice ----------------------------------------------------

_SCALAR_RE = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null")


def _ws(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t\r\n":
        i += 1
    return i


def _expect(text: str, i: int, char: str) -> int:
    if i >= len(text) or text[i] != char:
        raise RefreshError(f"malformed JSON at offset {i}: expected {char!r}")
    return i + 1


def _value(text: str, i: int, path: JsonPath, spans: dict[JsonPath, tuple[int, int]]) -> int:
    start = i
    if i >= len(text):
        raise RefreshError("malformed JSON: unexpected end")
    char = text[i]
    if char == "{":
        i = _ws(text, i + 1)
        if text[i] == "}":
            i += 1
        else:
            while True:
                i = _expect(text, i, '"')
                key, i = scanstring(text, i)
                i = _expect(text, _ws(text, i), ":")
                i = _ws(text, _value(text, _ws(text, i), (*path, key), spans))
                if text[i] == ",":
                    i = _ws(text, i + 1)
                    continue
                i = _expect(text, i, "}")
                break
    elif char == "[":
        i = _ws(text, i + 1)
        index = 0
        if text[i] == "]":
            i += 1
        else:
            while True:
                i = _ws(text, _value(text, i, (*path, index), spans))
                index += 1
                if text[i] == ",":
                    i = _ws(text, i + 1)
                    continue
                i = _expect(text, i, "]")
                break
    elif char == '"':
        _, i = scanstring(text, i + 1)
    else:
        match = _SCALAR_RE.match(text, i)
        if not match:
            raise RefreshError(f"malformed JSON at offset {i}")
        i = match.end()
    spans[path] = (start, i)
    return i


def splice(text: str, changes: Mapping[JsonPath, Any]) -> str:
    """Replace the values at ``changes`` paths in place, keeping every other byte.

    Each path must already exist: a refresh converges a known document, it never grows
    one. The result is re-parsed and must equal the original with exactly ``changes``
    applied, so a splice can never corrupt a neighbouring value.
    """
    spans: dict[JsonPath, tuple[int, int]] = {}
    end = _ws(text, _value(text, _ws(text, 0), (), spans))
    if end != len(text):
        raise RefreshError("malformed JSON: trailing content")
    for path in changes:
        if path not in spans:
            raise RefreshError(f"{'.'.join(map(str, path))} is not in the document")
    out = text
    for path in sorted(changes, key=lambda p: spans[p][0], reverse=True):
        start, stop = spans[path]
        out = out[:start] + json.dumps(changes[path]) + out[stop:]
    expected = json.loads(text)
    for path, value in changes.items():
        node = expected
        for part in path[:-1]:
            node = node[part]
        node[path[-1]] = value
    if json.loads(out) != expected:
        raise RefreshError("splice changed more than the requested values")
    return out


# --- evidence -------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Release:
    """One release identity, every fact of which was read, none assumed."""

    version: str
    tag: str
    tag_object: str
    commit: str
    wheel: str
    wheel_sha256: str
    sdist: str
    sdist_sha256: str
    publish_run: int
    source_date_epoch: int
    build_backend_constraint: str


def _gh_usable(environ: Mapping[str, str]) -> bool:
    """Whether ``gh api`` can authenticate here.

    In GitHub Actions, ``gh`` refuses to run without ``GH_TOKEN``/``GITHUB_TOKEN`` in its
    environment, and the unattended caller supplies neither: l9-repo-template
    ``binding-schedule.yml`` calls Core ``binding-converge.yml``, whose Converge step
    passes the consumer-scoped App token to Core as ``--token`` only, and Core's
    ``apply.refresh`` runs this script with that inherited environment (MC-A235 F-MEM-2 a).
    There the producer, a public repository, is read anonymously over urllib instead.
    """
    if environ.get("GH_TOKEN") or environ.get("GITHUB_TOKEN"):
        return True
    return environ.get("GITHUB_ACTIONS") != "true"


def gh_fetch(path: str, *, environ: Mapping[str, str] | None = None) -> Any:
    """GET ``path`` from the GitHub REST API.

    ``gh api`` where it can authenticate (a workstation's ``gh`` login, or a token in the
    environment); otherwise urllib, with ``GITHUB_TOKEN``/``GH_TOKEN`` when one is set and
    anonymously when none is (the producer is public; a private one then fails closed).
    """
    env = os.environ if environ is None else environ
    gh = shutil.which("gh")
    if gh and _gh_usable(env):
        result = subprocess.run(
            [gh, "api", path], capture_output=True, text=True, check=False, timeout=60
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()[:300]
            raise RefreshError(f"GET {path} failed: {detail}")
        return json.loads(result.stdout)
    token = env.get("GITHUB_TOKEN") or env.get("GH_TOKEN") or ""
    request = urllib.request.Request(f"https://api.github.com/{path}")
    request.add_header("Accept", "application/vnd.github+json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed host
            return json.loads(response.read().decode("utf-8"))
    except OSError as exc:
        raise RefreshError(f"GET {path} failed: {exc}") from exc


def _digest(asset: Mapping[str, Any]) -> str:
    raw = str(asset.get("digest") or "")
    if not raw.startswith("sha256:") or not SHA256_RE.fullmatch(raw[7:]):
        raise RefreshError(f"release asset {asset.get('name')} carries no sha256 digest")
    return raw[7:]


def _file_at(fetch: Fetch, repository: str, path: str, commit: str) -> str:
    body = fetch(f"repos/{repository}/contents/{path}?ref={commit}")
    if not isinstance(body, dict) or body.get("encoding") != "base64":
        raise RefreshError(f"{path} at {commit[:12]} is not a file")
    return base64.b64decode(str(body["content"])).decode("utf-8")


def resolve_release(fetch: Fetch, repository: str, distribution: str, version: str) -> Release:
    """Read the release identity of ``v<version>`` from the producer, refusing gaps."""
    tag = f"v{version}"
    ref = fetch(f"repos/{repository}/git/ref/tags/{tag}")
    obj = ref.get("object") or {}
    if obj.get("type") != "tag":
        raise RefreshError(f"{tag} is not an annotated tag (ref object type {obj.get('type')!r})")
    tag_object = str(obj.get("sha") or "")
    peeled = fetch(f"repos/{repository}/git/tags/{tag_object}")
    target = peeled.get("object") or {}
    if peeled.get("tag") != tag or target.get("type") != "commit":
        raise RefreshError(f"tag object {tag_object[:12]} does not peel {tag} to a commit")
    commit = str(target.get("sha") or "")
    if not (SHA1_RE.fullmatch(tag_object) and SHA1_RE.fullmatch(commit)):
        raise RefreshError(f"{tag} names no full object or commit sha")

    stem = distribution.replace("-", "_")
    wheel, sdist = f"{stem}-{version}-py3-none-any.whl", f"{stem}-{version}.tar.gz"
    release = fetch(f"repos/{repository}/releases/tags/{tag}")
    assets = {str(a.get("name")): a for a in release.get("assets") or ()}
    for name in (wheel, sdist):
        if name not in assets:
            raise RefreshError(f"release {tag} has no asset {name}")

    runs = fetch(
        f"repos/{repository}/actions/workflows/{PUBLISH_WORKFLOW}/runs"
        f"?head_sha={commit}&status=success&per_page=100"
    )
    run_ids = [int(r["id"]) for r in runs.get("workflow_runs") or () if r.get("head_sha") == commit]
    if not run_ids:
        raise RefreshError(f"no successful {PUBLISH_WORKFLOW} run published {tag} ({commit[:12]})")

    project = tomllib.loads(_file_at(fetch, repository, "pyproject.toml", commit))
    requires = project.get("build-system", {}).get("requires", [])
    pins = [str(r) for r in requires if str(r).startswith("setuptools")]
    if len(pins) != 1 or not SETUPTOOLS_RE.fullmatch(pins[0]):
        raise RefreshError(
            f"[build-system] requires at {tag} pins no single exact setuptools: {requires}"
        )
    workflow = _file_at(fetch, repository, f".github/workflows/{PUBLISH_WORKFLOW}", commit)
    epochs = set(EPOCH_RE.findall(workflow))
    if len(epochs) != 1:
        raise RefreshError(
            f"{PUBLISH_WORKFLOW} at {tag} sets SOURCE_DATE_EPOCH {sorted(epochs) or 'nowhere'}"
        )

    return Release(
        version=version,
        tag=tag,
        tag_object=tag_object,
        commit=commit,
        wheel=wheel,
        wheel_sha256=_digest(assets[wheel]),
        sdist=sdist,
        sdist_sha256=_digest(assets[sdist]),
        publish_run=max(run_ids),
        source_date_epoch=int(epochs.pop()),
        build_backend_constraint=pins[0],
    )


def check_lock(lock_text: str, distribution: str, release: Release) -> None:
    """The registry bytes ``uv lock`` resolved must be the release's bytes."""
    packages = [
        p for p in tomllib.loads(lock_text).get("package", []) if p.get("name") == distribution
    ]
    if len(packages) != 1:
        raise RefreshError(f"uv.lock holds {len(packages)} entries for {distribution}")
    (locked,) = packages
    if locked.get("version") != release.version:
        raise RefreshError(
            f"uv.lock pins {distribution} {locked.get('version')}, not {release.version}"
        )
    wheels = [
        w.get("hash")
        for w in locked.get("wheels", [])
        if str(w.get("url", "")).endswith("/" + release.wheel)
    ]
    if wheels != [f"sha256:{release.wheel_sha256}"]:
        raise RefreshError(
            f"uv.lock wheel {release.wheel} is {wheels}, "
            f"the release asset is sha256:{release.wheel_sha256}"
        )
    sdist = locked.get("sdist") or {}
    if not str(sdist.get("url", "")).endswith("/" + release.sdist) or sdist.get("hash") != (
        f"sha256:{release.sdist_sha256}"
    ):
        raise RefreshError(
            f"uv.lock sdist is {sdist.get('hash')}, the release asset {release.sdist} is "
            f"sha256:{release.sdist_sha256}"
        )


# --- the documents --------------------------------------------------------------------


def _append_once(history: str, key: str, entry: str) -> str:
    if key in history:
        return history
    return f"{history}; {entry}" if history else entry


def binding_changes(
    document: Mapping[str, Any], release: Release, date: str
) -> dict[JsonPath, Any]:
    r = release
    evidence = document["release_evidence"]
    contract = document["expected_contract_version"]
    run = r.publish_run
    changes: dict[JsonPath, Any] = {
        ("description",): (
            "Cursor-Governance binding to the canonical memory control plane "
            f"(l9-graphiti-memory). Release {r.version} (tag {r.tag}; official PyPI wheel "
            f"from publish run {run}). Expected control-plane contract: {contract}."
        ),
        ("expected_package_version",): r.version,
        ("source", "ref"): r.commit,
        ("source", "ref_note"): (
            f"Annotated tag {r.tag} (object {r.tag_object}) peels to {r.commit}. Pin is that "
            f"full commit SHA. The official wheel is the PyPI upload from publish run {run}, "
            "byte-identical to the GitHub release asset. scripts/build_release_artifacts.sh "
            "under the recorded SOURCE_DATE_EPOCH is the release recipe. uv build --wheel "
            f"--build-constraint {r.build_backend_constraint} is not the release recipe, so "
            "the cross-repo job runs the release recipe and refuses any other bytes. Written "
            "by ops/scripts/memory_pin_refresh.py from the release."
        ),
        ("release_evidence", "description"): (
            "Exact-head proof of the binding (audit P1-01/P2-02). artifact_sha256 is the "
            f"official published wheel (PyPI {r.version} and publish run {run}); sdist_sha256 "
            "is the PyPI sdist of the same run. Both match the GitHub release assets. They "
            "are reproduced by the release recipe below, not by uv build --wheel. "
            ".github/workflows/memory-cross-repo.yml resolves source.ref, runs "
            "scripts/build_release_artifacts.sh at source_date_epoch, refuses any other "
            "digest, installs that wheel into a clean environment, and runs "
            "tests/ops/memory/test_cross_repo_lifecycle.py with "
            "L9_MEMORY_CROSS_REPO_REQUIRED=1 (a skip is a failure) and no provider credential "
            "in the environment. build_backend_constraint stays the exact setuptools pin in "
            "the memory [build-system] requires; the job refuses a checkout whose pin differs. "
            "A digest here without that job green on the same Cursor head is a claim, not a "
            "proof."
        ),
        ("release_evidence", "memory_sha"): r.commit,
        ("release_evidence", "memory_tag"): r.tag,
        ("release_evidence", "memory_tag_object_sha"): r.tag_object,
        ("release_evidence", "package_version"): r.version,
        ("release_evidence", "artifact_sha256"): r.wheel_sha256,
        ("release_evidence", "sdist"): r.sdist,
        ("release_evidence", "sdist_sha256"): r.sdist_sha256,
        ("release_evidence", "publish_run"): run,
        ("release_evidence", "build"): (
            f"SOURCE_DATE_EPOCH={r.source_date_epoch} bash scripts/build_release_artifacts.sh "
            f"<out-dir> at {r.commit} (python -m build, then "
            "tools/assurance/reproducible_artifacts.py canonicalize). [build-system] requires "
            f"{r.build_backend_constraint}."
        ),
        ("release_evidence", "build_backend_constraint"): r.build_backend_constraint,
        ("release_evidence", "source_date_epoch"): r.source_date_epoch,
        ("release_evidence", "rebound_at"): _append_once(
            str(evidence.get("rebound_at") or ""),
            f"pin {r.tag} / {r.commit}",
            f"{date} (pin {r.tag} / {r.commit}; official PyPI wheel {r.wheel_sha256}, sdist "
            f"{r.sdist_sha256}; publish run {run})",
        ),
    }
    if f"pin {r.tag} / {r.commit}" not in str(evidence.get("proved_at") or ""):
        # A proof dated for another pin is not this pin's proof. The pin is proved only
        # when the cross-repo job passes at the head carrying it; whoever records that
        # names the pin, and a recorded proof that names it is kept.
        changes[("release_evidence", "proved_at")] = (
            f"pending: .github/workflows/memory-cross-repo.yml for pin {r.tag} / {r.commit}"
        )
    return changes


def receipt_changes(document: Mapping[str, Any], release: Release) -> dict[JsonPath, Any]:
    """The receipt contract names the release its receipts were read from: the bound one.

    The contract narrows required receipt fields; the cross-repo proof's live schema probe
    of the bound interpreter still wins, so moving its provenance with the pin keeps it
    honest instead of naming a release no longer installed.
    """
    source = document.get("source") or {}
    if source.get("repository") != "Quantum-L9/l9-graphiti-memory":
        raise RefreshError(f"{RECEIPTS} source.repository is {source.get('repository')!r}")
    note = str(source.get("note") or "")
    if not _RECEIPTS_NOTE_RE.search(note):
        raise RefreshError(f"{RECEIPTS} source.note names no 'receipts of package X.Y.Z'")
    return {
        ("source", "ref"): release.commit,
        ("source", "memory_sha"): release.commit,
        ("source", "note"): _RECEIPTS_NOTE_RE.sub(
            f"receipts of package {release.version}", note, count=1
        ),
    }


def epoch_changes(document: Mapping[str, Any], release: Release, date: str) -> dict[JsonPath, Any]:
    r = release
    return {
        ("epoch", "memory_release"): r.version,
        ("epoch", "memory_source_ref"): r.commit,
        ("epoch", "memory_source_sha"): r.commit,
        ("epoch", "memory_artifact_sha256"): r.wheel_sha256,
        ("epoch", "memory_rebound_at"): _append_once(
            str(document["epoch"].get("memory_rebound_at") or ""),
            f"pin {r.tag} / {r.commit}",
            f"{date} (pin {r.tag} / {r.commit}, official PyPI wheel {r.wheel_sha256})",
        ),
    }


#: A release section's marker. A return to a release recorded earlier (a rollback: Core
#: follows a deployed version older than the pin) is recorded again, as revision ``_R<n>``,
#: so the last section is always the live pin (MC-A235 F-MEM-2 c).
#: Group 1 is the marker id (``3410`` or ``3410_R2``), group 2 the section, group 3 the version.
_RELEASE_HEADING_RE = re.compile(
    r"^<!-- MEMORY_RELEASE_(\d+(?:_R\d+)?)_V1 -->\n## (8\.\d+) Memory release (\d+\.\d+\.\d+) ",
    re.MULTILINE,
)
_PIN_CORRECTION_RE = re.compile(
    r"^<!-- MEMORY_PIN_(\d+)(?:_R\d+)?_STRUCTURAL_CORRECTIONS_V1 -->\n## Memory pin correction "
    r"(\d+\.\d+\.\d+) ",
    re.MULTILINE,
)
_SECTION_RE = re.compile(r"^## 8\.(\d+) ", re.MULTILINE)
_NEXT_MARKER_RE = re.compile(r"^<!-- ", re.MULTILINE)


def _marker_id(version: str) -> str:
    return version.replace(".", "")


def _revision_id(matches: list[re.Match[str]], version: str, version_group: int) -> str:
    """``<id>`` for a release's first record, ``<id>_R<n>`` for its n-th (a return to it)."""
    count = sum(1 for match in matches if match.group(version_group) == version)
    ident = _marker_id(version)
    return ident if count == 0 else f"{ident}_R{count + 1}"


def _insert_after(text: str, previous: re.Match[str], block: str) -> str:
    """``block`` right after the section ``previous`` opens: the pin sections stay together.

    Not at the end of the file: other lanes append their own amendments there, and two
    appends at one end conflict textually. The block goes before the next section marker
    that follows ``previous`` (or at the end when there is none); nothing is rewritten.
    """
    following = _NEXT_MARKER_RE.search(text, previous.end())
    if following is None:
        return text.rstrip("\n") + "\n\n" + block
    head = text[: following.start()].rstrip("\n")
    return head + "\n\n" + block + "\n" + text[following.start() :]


def live_release(law: str) -> tuple[str, str, str]:
    """The live pin record of ``law``: its marker id, section and version.

    The live pin is the last release section. ``refresh`` reads it from the law text it
    is about to write, so the AGENTS correction cites exactly the section and marker the
    same refresh appended (MC-A273 a), never one an earlier record of the release holds.
    """
    recorded = list(_RELEASE_HEADING_RE.finditer(law))
    if not recorded:
        raise RefreshError(f"{LAW} records no memory release section")
    last = recorded[-1]
    return last.group(1), last.group(2), last.group(3)


def law_section(law: str, release: Release) -> str:
    """The law section that records ``release`` as the live pin, existing or about to be.

    The live pin is the last release section. When that already records ``release`` it
    is the answer; otherwise (a new release, or a return to an earlier one) the section
    is the next number, because ``law_text`` appends one.
    """
    recorded = list(_RELEASE_HEADING_RE.finditer(law))
    if recorded and recorded[-1].group(3) == release.version:
        return recorded[-1].group(2)
    return f"8.{max(int(m.group(1)) for m in _SECTION_RE.finditer(law)) + 1}"


def law_text(law: str, release: Release, distribution: str, pins: int, date: str) -> str:
    """``law`` with one pin section for ``release`` added; unchanged if it is the live pin.

    Only the last release section is live. Returning to a release recorded earlier
    appends a new section (marker revision ``_R<n>``) rather than leaving a later
    release's section as the live statement of a pin the binding no longer holds.
    """
    r = release
    previous = list(_RELEASE_HEADING_RE.finditer(law))
    if not previous:
        raise RefreshError(f"{LAW} records no previous memory release section to supersede")
    if previous[-1].group(3) == r.version:
        return law
    marker = f"<!-- MEMORY_RELEASE_{_revision_id(previous, r.version, 3)}_V1 -->"
    prev_section, prev_version = previous[-1].group(2), previous[-1].group(3)
    earlier = [m.group(2) for m in previous if m.group(3) == r.version]
    number = int(law_section(law, r).split(".")[1])
    heading = (
        f"## 8.{number} Memory release {r.version} ({date}) — supersedes the "
        f"{prev_version} consumer pin recorded in §{prev_section}"
    )
    returning = (
        f" This is a return to {r.version}, recorded earlier in §{', §'.join(earlier)}; the"
        f" {prev_version} pin it supersedes is no longer live."
        if earlier
        else ""
    )
    section = f"""{marker}
{heading}

Append-only. §{prev_section} stays the historical record of the {prev_version} pin.{returning}
This section is the live package pin. It does not retag `{r.tag}`, does not republish the
wheel, and does not put a database connection string in git. It was written by
`ops/scripts/memory_pin_refresh.py` from the release itself.

1. **Bound head.** `ops/config/memory-binding.json` `source.ref` and
   `release_evidence.memory_sha` are `{r.commit}`. Annotated tag `{r.tag}`, tag
   object `{r.tag_object}`. Package `{distribution}=={r.version}` ({pins} exact
   pins in `pyproject.toml`).
2. **Wheel.** Official published artifact `{r.wheel}`, sha256
   `{r.wheel_sha256}`. Sdist `{r.sdist}`, sha256
   `{r.sdist_sha256}`. Publish run `{r.publish_run}`. These digests are the GitHub
   release assets and equal the registry hashes in `uv.lock`. There is no path override.
3. **Recipe.** `SOURCE_DATE_EPOCH={r.source_date_epoch}`; `[build-system]` requires
   `{r.build_backend_constraint}`; both read from the release commit.
"""
    return _insert_after(law, previous[-1], section)


def agents_text(
    agents: str,
    release: Release,
    distribution: str,
    pins: int,
    section: str,
    date: str,
    law_marker: str | None = None,
) -> str:
    """``AGENTS.md`` with one pin-fact correction for ``release``; unchanged if it has one.

    ``tests/ops/scripts/test_arc_l_memory_pin_consumers_audit.py`` requires every stale
    root-law pin statement to be followed by a structural correction naming the bound
    version, so this obligation moves with the pin like the law section does.

    ``section`` and ``law_marker`` name the live law record this correction reads (from
    ``live_release`` over the law text the same refresh wrote). The AGENTS marker keeps
    its own revision count, because the two documents need not record the same releases.
    """
    r = release
    previous = list(_PIN_CORRECTION_RE.finditer(agents))
    if not previous:
        raise RefreshError("AGENTS.md records no previous memory pin correction to supersede")
    if previous[-1].group(2) == r.version:
        return agents
    revision = _revision_id(previous, r.version, 2)
    marker = f"<!-- MEMORY_PIN_{revision}_STRUCTURAL_CORRECTIONS_V1 -->"
    cited = law_marker or _marker_id(r.version)
    prev_version = previous[-1].group(2)
    block = f"""{marker}
## Memory pin correction {r.version} ({date}) — supersedes the {prev_version} pin fact above

Append-only. A version-pin fact only, the same reading as `CANONICAL_LAW.md`
§{section} (`MEMORY_RELEASE_{cited}_V1`). This checkout's bound package is
`{distribution}=={r.version}` ({pins} exact pins in `pyproject.toml`, extras included;
`uv.lock`). `ops/config/memory-binding.json` `source.ref` is `{r.commit}`, at tag
`{r.tag}`. The {prev_version} correction above is the historical record. The binding file
is the live pin. Written by `ops/scripts/memory_pin_refresh.py` from the release.

This amendment changes no rule, gate, test, status or admission field.
"""
    return _insert_after(agents, previous[-1], block)


# --- completeness (MC-A235 F-MEM-2 b) -------------------------------------------------


def _record_body(text: str, record: re.Match[str]) -> str:
    """The record that opens at ``record``, up to the next marker, with whitespace folded."""
    following = _NEXT_MARKER_RE.search(text, record.end())
    end = following.start() if following else len(text)
    return re.sub(r"\s+", " ", text[record.start() : end])


def check_binding(workspace: Path, package: str) -> list[str]:
    """Every owner that does not carry the release the binding pins; empty when complete.

    Offline and read-only. Core's convergence evaluator compares only the declared
    version and revision fields and the lock version, so a binding whose version is right
    but whose other carriers (tag object, wheel and sdist, publish run, canonical epoch,
    receipt contract, the live law and AGENTS pin records, the pyproject pins, the lock's
    registry bytes, the prose pin statements of ``prose_carriers``) still name another
    release would read as converged. This names each
    such carrier, so a caller can refuse the binding as incomplete.
    """
    problems: list[str] = []
    binding = json.loads((workspace / BINDING).read_text(encoding="utf-8"))
    evidence = binding.get("release_evidence") or {}
    version = str(binding.get("expected_package_version") or "")
    commit = str((binding.get("source") or {}).get("ref") or "")
    if not VERSION_RE.fullmatch(version):
        return [f"{BINDING} expected_package_version {version!r} is not MAJOR.MINOR.PATCH"]

    def expect(where: str, actual: Any, wanted: Any) -> None:
        if actual != wanted:
            problems.append(f"{where} is {actual!r}, the pinned release is {wanted!r}")

    expect(f"{BINDING} release_evidence.package_version", evidence.get("package_version"), version)
    expect(f"{BINDING} release_evidence.memory_sha", evidence.get("memory_sha"), commit)
    expect(f"{BINDING} release_evidence.memory_tag", evidence.get("memory_tag"), f"v{version}")
    if not SHA1_RE.fullmatch(commit):
        problems.append(f"{BINDING} source.ref {commit!r} is not a 40-hex commit")
    if not SHA1_RE.fullmatch(str(evidence.get("memory_tag_object_sha") or "")):
        problems.append(f"{BINDING} release_evidence.memory_tag_object_sha is not a 40-hex object")
    wheel_sha = str(evidence.get("artifact_sha256") or "")
    for field in ("artifact_sha256", "sdist_sha256"):
        if not SHA256_RE.fullmatch(str(evidence.get(field) or "")):
            problems.append(f"{BINDING} release_evidence.{field} is not a sha256")
    sdist = str(evidence.get("sdist") or "")
    if f"-{version}." not in sdist:
        problems.append(f"{BINDING} release_evidence.sdist {sdist!r} is not the {version} sdist")
    if not isinstance(evidence.get("publish_run"), int):
        problems.append(f"{BINDING} release_evidence.publish_run is not a run id")
    if f"pin v{version} / {commit}" not in str(evidence.get("rebound_at") or ""):
        problems.append(f"{BINDING} release_evidence.rebound_at records no rebind to v{version}")

    epoch = json.loads((workspace / EPOCH).read_text(encoding="utf-8")).get("epoch") or {}
    expect(f"{EPOCH} epoch.memory_release", epoch.get("memory_release"), version)
    expect(f"{EPOCH} epoch.memory_source_ref", epoch.get("memory_source_ref"), commit)
    expect(f"{EPOCH} epoch.memory_source_sha", epoch.get("memory_source_sha"), commit)
    expect(f"{EPOCH} epoch.memory_artifact_sha256", epoch.get("memory_artifact_sha256"), wheel_sha)

    receipts = json.loads((workspace / RECEIPTS).read_text(encoding="utf-8")).get("source") or {}
    expect(f"{RECEIPTS} source.ref", receipts.get("ref"), commit)
    expect(f"{RECEIPTS} source.memory_sha", receipts.get("memory_sha"), commit)
    if f"receipts of package {version}" not in str(receipts.get("note") or ""):
        problems.append(f"{RECEIPTS} source.note does not name receipts of package {version}")

    # The live records must state this release, not merely be headed with its version
    # (MC-A273 b): every fact they carry is compared with the binding.
    law_doc = (workspace / LAW).read_text(encoding="utf-8")
    law = list(_RELEASE_HEADING_RE.finditer(law_doc))
    expect(f"{LAW} live release section", law[-1].group(3) if law else None, version)
    if law:
        body = _record_body(law_doc, law[-1])
        for fact, value in (
            ("commit", commit),
            ("tag object", evidence.get("memory_tag_object_sha")),
            ("wheel sha256", wheel_sha),
            ("sdist", sdist),
            ("sdist sha256", evidence.get("sdist_sha256")),
        ):
            if f"`{value}`" not in body:
                problems.append(f"{LAW} live release section does not state the {fact} {value!r}")
        if f"Publish run `{evidence.get('publish_run')}`" not in body:
            problems.append(
                f"{LAW} live release section does not state publish run "
                f"{evidence.get('publish_run')!r}"
            )
    agents_doc = (workspace / AGENTS).read_text(encoding="utf-8")
    agents = list(_PIN_CORRECTION_RE.finditer(agents_doc))
    expect(f"{AGENTS} live pin correction", agents[-1].group(2) if agents else None, version)
    if agents:
        body = _record_body(agents_doc, agents[-1])
        if f"`source.ref` is `{commit}`" not in body:
            problems.append(f"{AGENTS} live pin correction does not state source.ref {commit!r}")
        if law and f"(`MEMORY_RELEASE_{law[-1].group(1)}_V1`)" not in body:
            problems.append(
                f"{AGENTS} live pin correction does not cite the live law record "
                f"MEMORY_RELEASE_{law[-1].group(1)}_V1"
            )

    pyproject = (workspace / "pyproject.toml").read_text(encoding="utf-8")
    pinned = {m["version"] for m in pin_pattern(package).finditer(pyproject)}
    expect("pyproject.toml exact pins", pinned, {version})
    locked = [
        p
        for p in tomllib.loads((workspace / "uv.lock").read_text(encoding="utf-8")).get(
            "package", []
        )
        if p.get("name") == package
    ]
    expect("uv.lock version", [p.get("version") for p in locked], [version])
    for name, patterns in prose_carriers(package).items():
        text = (workspace / name).read_text(encoding="utf-8")
        problems.extend(prose_problems(text, patterns, version, commit, name))
    if locked:
        hashes = [w.get("hash") for w in locked[0].get("wheels", [])]
        if f"sha256:{wheel_sha}" not in hashes:
            problems.append(f"uv.lock holds no wheel with the pinned sha256 {wheel_sha}")
        if (locked[0].get("sdist") or {}).get("hash") != f"sha256:{evidence.get('sdist_sha256')}":
            problems.append("uv.lock sdist hash is not the pinned sdist_sha256")
    return problems


# --- the refresh ----------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Report:
    pins: int
    release: Release
    changed: tuple[str, ...]


def _write_atomically(targets: Mapping[Path, str]) -> None:
    """Swap every target in, or restore every original."""
    originals = {path: path.read_text(encoding="utf-8") for path in targets}
    staged: dict[Path, Path] = {}
    try:
        for path, text in targets.items():
            fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            staged[path] = Path(name)
        for path, temp in staged.items():
            os.replace(temp, path)
    except BaseException:
        for path, text in originals.items():
            path.write_text(text, encoding="utf-8")
        raise
    finally:
        for temp in staged.values():
            temp.unlink(missing_ok=True)


def refresh(
    workspace: Path,
    package: str,
    version: str,
    lock: str,
    *,
    run: Callable[..., Any] = subprocess.run,
    fetch: Fetch = gh_fetch,
    date: str | None = None,
) -> Report:
    if not VERSION_RE.fullmatch(version):
        raise RefreshError(f"version {version!r} is not MAJOR.MINOR.PATCH")
    if not PACKAGE_RE.fullmatch(package):
        raise RefreshError(f"package {package!r} is not a distribution name")
    lock_path = workspace / lock
    if lock_path.name != "uv.lock" or lock_path.parent.resolve() != workspace.resolve():
        raise RefreshError(f"lock {lock!r} is not this checkout's uv.lock")
    pyproject = workspace / "pyproject.toml"
    binding_path, epoch_path, law_path = workspace / BINDING, workspace / EPOCH, workspace / LAW
    receipts_path = workspace / RECEIPTS
    receipts_text = receipts_path.read_text(encoding="utf-8")
    original = pyproject.read_text(encoding="utf-8")
    moved, pins = rewrite_pyproject(original, package, version)
    binding_text = binding_path.read_text(encoding="utf-8")
    binding = json.loads(binding_text)
    if binding.get("distribution") != package:
        raise RefreshError(f"{BINDING} binds {binding.get('distribution')!r}, not {package!r}")
    repository = str((binding.get("source") or {}).get("repository") or "")
    if not REPOSITORY_RE.fullmatch(repository):
        raise RefreshError(f"source.repository {repository!r} is not owner/name")
    epoch_text = epoch_path.read_text(encoding="utf-8")
    law = law_path.read_text(encoding="utf-8")
    agents_path = workspace / AGENTS
    agents = agents_path.read_text(encoding="utf-8")
    prose = {
        workspace / name: (name, patterns, (workspace / name).read_text(encoding="utf-8"))
        for name, patterns in prose_carriers(package).items()
    }
    day = date or _dt.datetime.now(_dt.UTC).date().isoformat()

    # 1. Every fact first: a gap or a contradiction here has touched nothing.
    release = resolve_release(fetch, repository, package, version)

    # 2. The lock, restored with pyproject.toml if it fails or resolves other bytes.
    lock_original = lock_path.read_text(encoding="utf-8")
    pyproject.write_text(moved, encoding="utf-8")
    try:
        result = run(
            ["uv", "lock", "--upgrade-package", f"{package}=={version}"],
            cwd=workspace,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()[:800]
            raise RefreshError(f"uv lock failed ({result.returncode}): {detail}")
        check_lock(lock_path.read_text(encoding="utf-8"), package, release)

        # 3. The documents, built and verified in memory, then swapped in together. The
        #    AGENTS correction cites the live law record of the law text written here.
        new_law = law_text(law, release, package, pins, day)
        law_marker, section, live_version = live_release(new_law)
        if live_version != release.version:
            raise RefreshError(f"{LAW} live pin is {live_version}, not {release.version}")
        targets = {
            binding_path: splice(binding_text, binding_changes(binding, release, day)),
            epoch_path: splice(epoch_text, epoch_changes(json.loads(epoch_text), release, day)),
            receipts_path: splice(
                receipts_text, receipt_changes(json.loads(receipts_text), release)
            ),
            law_path: new_law,
            agents_path: agents_text(
                agents, release, package, pins, section, day, law_marker=law_marker
            ),
        }
        for path, (name, patterns, text) in prose.items():
            targets[path] = prose_text(text, patterns, release.version, release.commit, name)
        _write_atomically(targets)
    except BaseException:
        pyproject.write_text(original, encoding="utf-8")
        lock_path.write_text(lock_original, encoding="utf-8")
        raise
    before = {
        pyproject: original,
        lock_path: lock_original,
        binding_path: binding_text,
        epoch_path: epoch_text,
        receipts_path: receipts_text,
        law_path: law,
        agents_path: agents,
        **{path: text for path, (_, _, text) in prose.items()},
    }
    changed = tuple(
        str(path.relative_to(workspace))
        for path, text in before.items()
        if path.read_text(encoding="utf-8") != text
    )
    return Report(pins=pins, release=release, changed=changed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--package", required=True)
    parser.add_argument("--version", default=None)
    parser.add_argument("--lock", default="uv.lock")
    parser.add_argument("--workspace", default=".")
    parser.add_argument("--date", default=None, help="rebind date (YYYY-MM-DD); default today")
    parser.add_argument(
        "--check",
        action="store_true",
        help="read-only: exit 1 naming every owner that does not carry the pinned release",
    )
    args = parser.parse_args(argv)
    if args.check:
        try:
            problems = check_binding(Path(args.workspace), args.package)
        except (OSError, KeyError, ValueError) as exc:
            problems = [f"unreadable binding owner: {exc}"]
        if args.version and not problems:
            pinned = json.loads((Path(args.workspace) / BINDING).read_text(encoding="utf-8"))
            if pinned.get("expected_package_version") != args.version:
                problems.append(
                    f"the binding pins {pinned.get('expected_package_version')}, not {args.version}"
                )
        for problem in problems:
            print(f"memory_pin_refresh: incomplete: {problem}", file=sys.stderr)
        if not problems:
            print("memory_pin_refresh: complete: every owner carries the pinned release")
        return 1 if problems else 0
    if not args.version:
        parser.error("--version is required unless --check")
    try:
        report = refresh(
            Path(args.workspace), args.package, args.version, args.lock, date=args.date
        )
    except (RefreshError, OSError, KeyError, ValueError) as exc:
        print(f"memory_pin_refresh: {exc}", file=sys.stderr)
        return 1
    r = report.release
    print(
        f"memory_pin_refresh: {args.package} -> {r.version} ({report.pins} pins, {args.lock}); "
        f"{r.tag} object {r.tag_object} -> {r.commit}; wheel {r.wheel_sha256}; "
        f"changed: {', '.join(report.changed) or 'nothing'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
