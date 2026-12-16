"""The memory binding converges to the deployed release in one atomic refresh (MC-A164).

Pins `.l9/bindings.yaml` to Core's l9.bindings/v1 `version_source` shape (l9-ci-core
#552, docs/CONVERGENCE.md) and `ops/scripts/memory_pin_refresh.py`, the binding's
`refresh`. Core's engine hands the refresh only {package, version, lock} and writes only
its declared fields, so every other obligation of
`skills/l9-memory-consumer-rebind/references/binding-owners.md` is the refresh's: #2134
moved the version and left the wheel name, sdist, tag object, publish run, canonical
epoch and law section at the previous pin.

Acceptance (MC-A164 A'), each pinned below against a fake producer and a fake lock:
(1) a coherent binding; (2) missing or contradictory evidence refuses convergence;
(3) a failed refresh leaves no partial update; (4) a second run is a no-op; (5) the next
release converges with no manual repair; (6) the cross-repo proof stays mandatory.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "ops" / "scripts" / "memory_pin_refresh.py"
BINDINGS = REPO / ".l9" / "bindings.yaml"
MANIFEST = REPO / "ops" / "config" / "memory-binding.json"
PRODUCER = "Quantum-L9/l9-graphiti-memory"
DIST = "l9-graphite-memory"

PYPROJECT = """[project]
dependencies = [
    "cryptography>=42,<51",
    "l9-graphite-memory==3.4.7",
    "l9-graphite-memory[postgres]==3.4.7",
    "l9-graphite-memory-tools==3.4.7",
]
"""

# Hand formatted on purpose (a compact list, a nested object on one line): the refresh
# must splice values in place and keep every other byte.
BINDING = """{
  "description": "old",
  "distribution": "l9-graphite-memory",
  "expected_package_version": "3.4.7",
  "expected_contract_version": "memory-control-plane/v1",
  "required_cli_operations": ["resolve", "health"],
  "aliases": {"HealthReceipt": ["HealthReport"]},
  "source": {
    "kind": "git",
    "repository": "Quantum-L9/l9-graphiti-memory",
    "ref": "7777777777777777777777777777777777777777",
    "ref_note": "old"
  },
  "release_evidence": {
    "description": "old",
    "memory_sha": "7777777777777777777777777777777777777777",
    "memory_tag": "v3.4.7",
    "memory_tag_object_sha": "7070707070707070707070707070707070707070",
    "package_version": "3.4.7",
    "artifact_sha256": "@WHEEL@",
    "sdist": "l9_graphite_memory-3.4.7.tar.gz",
    "sdist_sha256": "@SDIST@",
    "publish_run": 1,
    "build": "old",
    "build_backend_constraint": "setuptools==84.0.0",
    "build_backend_note": "history, kept",
    "source_date_epoch": 1700000000,
    "proved_at": "2026-12-10 (pin v3.4.7 / 7777777777777777777777777777777777777777)",
    "rebound_at": "2026-12-10 (pin v3.4.7 / 7777777777777777777777777777777777777777)",
    "installed_record_digest": null
  }
}
""".replace("@WHEEL@", "a" * 64).replace("@SDIST@", "b" * 64)

EPOCH = """{
  "schema_version": "1.0.0",
  "epoch": {
    "memory_release": "3.4.7",
    "memory_source_ref": "7777777777777777777777777777777777777777",
    "memory_source_sha": "7777777777777777777777777777777777777777",
    "memory_artifact_sha256": "@WHEEL@",
    "memory_rebound_at": "2026-12-10 (pin v3.4.7 / 7777777777777777777777777777777777777777)"
  }
}
""".replace("@WHEEL@", "a" * 64)

LAW = """# Law

<!-- MEMORY_RELEASE_347_V1 -->
## 8.20 Memory release 3.4.7 (2026-12-10) — supersedes an older pin

The 3.4.7 pin.

<!-- OTHER_LANE_V1 -->
## 8.22 Something else, appended by another lane

Its text.
"""

RECEIPTS = """{
  "schema": "l9.memory.receipt-contract/v1",
  "source": {
    "repository": "Quantum-L9/l9-graphiti-memory",
    "ref": "7777777777777777777777777777777777777777",
    "memory_sha": "7777777777777777777777777777777777777777",
    "note": "Consumer contract for the memory-control-plane/v1 receipts of package 3.4.7. Kept."
  },
  "aliases": {"HealthReceipt": ["HealthReport"]}
}
"""

AGENTS = """# Agents

Its package remains `l9-graphite-memory==2.6.0`.

<!-- MEMORY_PIN_347_STRUCTURAL_CORRECTIONS_V1 -->
## Memory pin correction 3.4.7 (2026-12-10) — supersedes an older pin fact

`l9-graphite-memory==3.4.7`.

<!-- OTHER_LANE_V1 -->
## Something else, appended by another lane
"""


RULE = """# Rule

Tag `v3.0.0` is deployed (2026-11-16). This repository's package pin is
3.4.7 (`ops/config/memory-binding.json`; `pyproject.toml` / `uv.lock`). Do not
install another version in place of that pin.
"""

README = """# Memory

(`cursor.memory-cross-repo-proof/v1`). The live `source.ref` is
`7777777777777777777777777777777777777777`, the commit annotated tag `v3.4.7`
peels to. Earlier tags stay immutable history.

The release binding
in `ops/config/memory-binding.json` is `3.4.7` / `memory-control-plane/v1`.

(`l9-graphite-memory[postgres]==3.4.7`), so `uv sync --locked` installs the

`3.4.7` is the current exact package binding. The First E2E ran on `2.6.0`.
"""

PROSE = {
    "rules/03-graphiti-memory.mdc": RULE,
    "rules/98-graphiti-memory-gate.mdc": RULE,
    "ops/memory/README.md": README,
}


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("memory_pin_refresh", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


mpr = _load()


def _sha(seed: str, width: int = 40) -> str:
    return (seed * width)[:width]


def _release(version: str) -> dict[str, Any]:
    n = version.replace(".", "")
    return {
        "version": version,
        "commit": _sha(n[-1] + "c"),
        "tag_object": _sha(n[-1] + "d"),
        "wheel_sha": _sha(n[-1] + "e", 64),
        "sdist_sha": _sha(n[-1] + "f", 64),
        "run": 1000 + int(n),
        "epoch": 1784592000,
        "setuptools": "setuptools==84.2.1",
    }


def _b64(text: str) -> dict[str, str]:
    return {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}


class Producer:
    """A fake GitHub REST producer serving the evidence of ``releases``."""

    def __init__(self, *releases: dict[str, Any]) -> None:
        self.routes: dict[str, Any] = {}
        self.calls: list[str] = []
        for r in releases:
            self.add(r)

    def add(self, r: dict[str, Any]) -> None:
        tag, stem = f"v{r['version']}", DIST.replace("-", "_")
        p = f"repos/{PRODUCER}"
        self.routes[f"{p}/git/ref/tags/{tag}"] = {"object": {"type": "tag", "sha": r["tag_object"]}}
        self.routes[f"{p}/git/tags/{r['tag_object']}"] = {
            "tag": tag,
            "object": {"type": "commit", "sha": r["commit"]},
        }
        self.routes[f"{p}/releases/tags/{tag}"] = {
            "assets": [
                {
                    "name": f"{stem}-{r['version']}-py3-none-any.whl",
                    "digest": f"sha256:{r['wheel_sha']}",
                },
                {"name": f"{stem}-{r['version']}.tar.gz", "digest": f"sha256:{r['sdist_sha']}"},
                {"name": "SHA256SUMS", "digest": f"sha256:{'0' * 64}"},
            ]
        }
        self.routes[
            f"{p}/actions/workflows/publish.yml/runs?head_sha={r['commit']}&status=success&per_page=100"
        ] = {
            "workflow_runs": [
                {"id": r["run"] - 500, "head_sha": r["commit"]},
                {"id": r["run"], "head_sha": r["commit"]},
            ]
        }
        self.routes[f"{p}/contents/pyproject.toml?ref={r['commit']}"] = _b64(
            f'[build-system]\nrequires = ["{r["setuptools"]}"]\n'
        )
        self.routes[f"{p}/contents/.github/workflows/publish.yml?ref={r['commit']}"] = _b64(
            f'env:\n  SOURCE_DATE_EPOCH: "{r["epoch"]}"\n'
        )

    def __call__(self, path: str) -> Any:
        self.calls.append(path)
        if path not in self.routes:
            raise mpr.RefreshError(f"GET {path} failed: 404")
        return self.routes[path]


def _lock(version: str, wheel_sha: str, sdist_sha: str) -> str:
    base = f"https://files.example/{DIST.replace('-', '_')}-{version}"
    sdist = f'{{ url = "{base}.tar.gz", hash = "sha256:{sdist_sha}" }}'
    wheel = f'{{ url = "{base}-py3-none-any.whl", hash = "sha256:{wheel_sha}" }}'
    return (
        "version = 1\n\n[[package]]\n"
        f'name = "{DIST}"\nversion = "{version}"\n'
        f"sdist = {sdist}\nwheels = [\n    {wheel},\n]\n"
    )


class Uv:
    """A fake ``uv lock`` that writes the lock the registry would resolve."""

    def __init__(self, ws: Path, *, returncode: int = 0, wheel_sha: str | None = None) -> None:
        self.ws, self.returncode, self.wheel_sha = ws, returncode, wheel_sha
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], **_kw: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv)
        if self.returncode:
            (self.ws / "uv.lock").write_text("half written", encoding="utf-8")
            return subprocess.CompletedProcess(argv, self.returncode, "", "no solution")
        version = argv[-1].split("==")[1]
        r = _release(version)
        (self.ws / "uv.lock").write_text(
            _lock(version, self.wheel_sha or r["wheel_sha"], r["sdist_sha"]), encoding="utf-8"
        )
        return subprocess.CompletedProcess(argv, 0, "", "")


FILES = (
    "pyproject.toml",
    "uv.lock",
    "ops/config/memory-binding.json",
    "ops/config/memory-canonical-epoch.json",
    "CANONICAL_LAW.md",
    "AGENTS.md",
    "ops/config/memory-receipt-contract.json",
    *PROSE,
)


def _workspace(tmp_path: Path) -> Path:
    (tmp_path / "ops" / "config").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (tmp_path / "uv.lock").write_text(_lock("3.4.7", "a" * 64, "b" * 64), encoding="utf-8")
    (tmp_path / "ops/config/memory-binding.json").write_text(BINDING, encoding="utf-8")
    (tmp_path / "ops/config/memory-canonical-epoch.json").write_text(EPOCH, encoding="utf-8")
    (tmp_path / "CANONICAL_LAW.md").write_text(LAW, encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(AGENTS, encoding="utf-8")
    (tmp_path / "ops/config/memory-receipt-contract.json").write_text(RECEIPTS, encoding="utf-8")
    for name, text in PROSE.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def _snapshot(ws: Path) -> dict[str, str]:
    return {name: (ws / name).read_text(encoding="utf-8") for name in FILES}


def _converge(ws: Path, version: str, producer: Producer, **kw: Any) -> Any:
    return mpr.refresh(
        ws,
        DIST,
        version,
        "uv.lock",
        run=kw.pop("run", Uv(ws)),
        fetch=producer,
        date="2026-12-15",
        **kw,
    )


def _json(ws: Path, name: str) -> dict[str, Any]:
    return json.loads((ws / name).read_text(encoding="utf-8"))


# --- (1) one coherent release identity ------------------------------------------------


def test_one_refresh_converges_every_owner_to_one_release(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r = _release("3.4.10")
    report = _converge(ws, "3.4.10", Producer(r))
    assert report.pins == 2
    assert set(report.changed) == set(FILES)

    text = (ws / "pyproject.toml").read_text(encoding="utf-8")
    assert '"l9-graphite-memory==3.4.10"' in text
    assert '"l9-graphite-memory[postgres]==3.4.10"' in text
    assert '"l9-graphite-memory-tools==3.4.7"' in text  # another distribution, untouched

    b = _json(ws, "ops/config/memory-binding.json")
    ev = b["release_evidence"]
    assert b["expected_package_version"] == ev["package_version"] == "3.4.10"
    assert b["source"]["ref"] == ev["memory_sha"] == r["commit"]
    assert ev["memory_tag"] == "v3.4.10"
    assert ev["memory_tag_object_sha"] == r["tag_object"]
    assert ev["artifact_sha256"] == r["wheel_sha"]
    assert ev["sdist"] == "l9_graphite_memory-3.4.10.tar.gz"
    assert ev["sdist_sha256"] == r["sdist_sha"]
    assert ev["publish_run"] == r["run"]  # the newest successful publish of that commit
    assert ev["source_date_epoch"] == r["epoch"]
    assert ev["build_backend_constraint"] == r["setuptools"]
    for prose in (b["description"], b["source"]["ref_note"], ev["description"], ev["build"]):
        assert "3.4.7" not in prose and "7777777" not in prose
    assert r["commit"] in ev["build"] and r["tag_object"] in b["source"]["ref_note"]

    e = _json(ws, "ops/config/memory-canonical-epoch.json")["epoch"]
    assert e["memory_release"] == "3.4.10"
    assert e["memory_source_ref"] == e["memory_source_sha"] == r["commit"]
    assert e["memory_artifact_sha256"] == r["wheel_sha"]

    law = (ws / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    assert "<!-- MEMORY_RELEASE_3410_V1 -->\n## 8.23 Memory release 3.4.10 (2026-12-15)" in law
    assert "supersedes the 3.4.7 consumer pin recorded in §8.20" in law
    for fact in (r["commit"], r["tag_object"], r["wheel_sha"], r["sdist_sha"], str(r["run"])):
        assert fact in law

    agents = (ws / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- MEMORY_PIN_3410_STRUCTURAL_CORRECTIONS_V1 -->" in agents
    assert "`l9-graphite-memory==3.4.10`" in agents and "§8.23 (`MEMORY_RELEASE_3410_V1`)" in agents
    assert r["commit"] in agents

    receipts = _json(ws, "ops/config/memory-receipt-contract.json")["source"]
    assert receipts["ref"] == receipts["memory_sha"] == r["commit"]
    assert "receipts of package 3.4.10. Kept." in receipts["note"]

    # F-membinding-02: the prose that states the pin moves with it.
    for name in ("rules/03-graphiti-memory.mdc", "rules/98-graphiti-memory-gate.mdc"):
        rule = (ws / name).read_text(encoding="utf-8")
        assert "package pin is\n3.4.10 (`ops/config/memory-binding.json`" in rule
        assert "3.4.7" not in rule
    readme = (ws / "ops/memory/README.md").read_text(encoding="utf-8")
    assert f"`{r['commit']}`, the commit annotated tag `v3.4.10`" in readme
    assert "is `3.4.10` / `memory-control-plane/v1`" in readme
    assert "`l9-graphite-memory[postgres]==3.4.10`" in readme
    assert "`3.4.10` is the current exact package binding." in readme
    assert "3.4.7" not in readme and "7777777" not in readme


def test_a_receipt_contract_naming_no_release_refuses(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    path = ws / "ops/config/memory-receipt-contract.json"
    path.write_text(RECEIPTS.replace("receipts of package 3.4.7", "receipts"), encoding="utf-8")
    before = _snapshot(ws)
    with pytest.raises(mpr.RefreshError, match="names no 'receipts of package"):
        _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    assert _snapshot(ws) == before


@pytest.mark.parametrize(("name", "original"), [("CANONICAL_LAW.md", LAW), ("AGENTS.md", AGENTS)])
def test_pin_sections_are_added_beside_the_previous_pin_and_nothing_is_rewritten(
    tmp_path: Path, name: str, original: str
) -> None:
    """Added after the previous pin's section, not at the end where other lanes append."""
    ws = _workspace(tmp_path)
    _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    text = (ws / name).read_text(encoding="utf-8")
    new = text.index("3410_")
    assert text.index("347_") < new < text.index("<!-- OTHER_LANE_V1 -->")
    # Removing the added block gives back the original byte for byte: nothing rewritten.
    start = text.rindex("\n<!-- ", 0, new) + 1
    end = text.index("<!-- OTHER_LANE_V1 -->")
    assert text[:start] + text[end:] == original


def test_the_splice_keeps_every_byte_it_does_not_converge(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    text = (ws / "ops/config/memory-binding.json").read_text(encoding="utf-8")
    assert '  "required_cli_operations": ["resolve", "health"],\n' in text
    assert '  "aliases": {"HealthReceipt": ["HealthReport"]},\n' in text
    assert '"build_backend_note": "history, kept"' in text
    assert '"installed_record_digest": null' in text


def test_history_is_appended_never_rewritten(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r = _release("3.4.10")
    _converge(ws, "3.4.10", Producer(r))
    ev = _json(ws, "ops/config/memory-binding.json")["release_evidence"]
    old = "2026-12-10 (pin v3.4.7 / 7777777777777777777777777777777777777777)"
    assert ev["rebound_at"].startswith(old + "; 2026-12-15 (pin v3.4.10 / " + r["commit"])
    epoch = _json(ws, "ops/config/memory-canonical-epoch.json")["epoch"]
    assert epoch["memory_rebound_at"].startswith(old + "; 2026-12-15 (pin v3.4.10 / ")


def test_a_moved_pin_claims_no_proof(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r = _release("3.4.10")
    _converge(ws, "3.4.10", Producer(r))
    proved = _json(ws, "ops/config/memory-binding.json")["release_evidence"]["proved_at"]
    assert proved.startswith("pending: .github/workflows/memory-cross-repo.yml")
    assert f"pin v3.4.10 / {r['commit']}" in proved


def test_a_recorded_proof_of_this_pin_is_kept(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r = _release("3.4.10")
    _converge(ws, "3.4.10", Producer(r))
    path = ws / "ops/config/memory-binding.json"
    recorded = f"2026-12-16 (pin v3.4.10 / {r['commit']}; memory-cross-repo run 42)"
    path.write_text(
        mpr.splice(path.read_text(encoding="utf-8"), {("release_evidence", "proved_at"): recorded}),
        encoding="utf-8",
    )
    _converge(ws, "3.4.10", Producer(r))
    assert _json(ws, "ops/config/memory-binding.json")["release_evidence"]["proved_at"] == recorded


# --- (2) missing or contradictory evidence refuses convergence ------------------------


def _drop(path_suffix: str) -> Callable[[Producer, dict[str, Any]], None]:
    def apply(p: Producer, _r: dict[str, Any]) -> None:
        (key,) = [k for k in p.routes if k.endswith(path_suffix) or path_suffix in k]
        del p.routes[key]

    return apply


def _set(path_part: str, value: Any) -> Callable[[Producer, dict[str, Any]], None]:
    def apply(p: Producer, _r: dict[str, Any]) -> None:
        (key,) = [k for k in p.routes if path_part in k]
        p.routes[key] = value

    return apply


@pytest.mark.parametrize(
    ("break_evidence", "reason"),
    [
        (_drop("/git/ref/tags/v3.4.10"), "404"),
        (
            _set("/git/ref/tags/", {"object": {"type": "commit", "sha": "1" * 40}}),
            "not an annotated tag",
        ),
        (
            _set("/git/tags/", {"tag": "v9.9.9", "object": {"type": "commit", "sha": "1" * 40}}),
            "does not peel",
        ),
        (_set("/releases/tags/", {"assets": []}), "has no asset"),
        (
            _set(
                "/releases/tags/",
                {
                    "assets": [
                        {"name": "l9_graphite_memory-3.4.10-py3-none-any.whl"},
                        {
                            "name": "l9_graphite_memory-3.4.10.tar.gz",
                            "digest": "sha256:" + "f" * 64,
                        },
                    ]
                },
            ),
            "no sha256 digest",
        ),
        (_set("/runs?", {"workflow_runs": []}), "no successful publish.yml run"),
        (
            _set(
                "/contents/pyproject.toml", _b64('[build-system]\nrequires = ["setuptools>=80"]\n')
            ),
            "single exact setuptools",
        ),
        (
            _set(
                "/contents/.github/workflows/publish.yml",
                _b64('a:\n  SOURCE_DATE_EPOCH: "1"\nb:\n  SOURCE_DATE_EPOCH: "2"\n'),
            ),
            "SOURCE_DATE_EPOCH",
        ),
    ],
    ids=[
        "no-tag",
        "lightweight-tag",
        "tag-peels-elsewhere",
        "no-assets",
        "asset-without-digest",
        "no-publish-run",
        "unpinned-backend",
        "two-epochs",
    ],
)
def test_missing_or_contradictory_evidence_touches_nothing(
    tmp_path: Path, break_evidence: Callable[[Producer, dict[str, Any]], None], reason: str
) -> None:
    ws = _workspace(tmp_path)
    before = _snapshot(ws)
    r = _release("3.4.10")
    producer = Producer(r)
    break_evidence(producer, r)
    uv = Uv(ws)
    with pytest.raises(mpr.RefreshError, match=reason):
        _converge(ws, "3.4.10", producer, run=uv)
    assert uv.calls == []  # evidence is complete before the lock is touched
    assert _snapshot(ws) == before


def test_registry_bytes_that_contradict_the_release_refuse_and_restore(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    before = _snapshot(ws)
    uv = Uv(ws, wheel_sha="9" * 64)  # PyPI serves other bytes than the release asset
    with pytest.raises(mpr.RefreshError, match="the release asset is"):
        _converge(ws, "3.4.10", Producer(_release("3.4.10")), run=uv)
    assert _snapshot(ws) == before


# --- (3) a failed refresh leaves no publishable partial update ------------------------


def test_a_failing_lock_restores_every_file(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    before = _snapshot(ws)
    with pytest.raises(mpr.RefreshError, match="uv lock failed"):
        _converge(ws, "3.4.10", Producer(_release("3.4.10")), run=Uv(ws, returncode=1))
    assert _snapshot(ws) == before


def test_a_failure_while_swapping_restores_every_file(tmp_path: Path, monkeypatch) -> None:
    ws = _workspace(tmp_path)
    before = _snapshot(ws)
    real_replace = mpr.os.replace
    swaps: list[str] = []

    def replace(src: Any, dst: Any) -> None:
        swaps.append(str(dst))
        if len(swaps) == 2:
            raise OSError("disk full")
        real_replace(src, dst)

    monkeypatch.setattr(mpr.os, "replace", replace)
    with pytest.raises(OSError, match="disk full"):
        _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    assert _snapshot(ws) == before
    assert not [p for p in (ws / "ops/config").iterdir() if p.name.startswith(".")]


# --- (4) idempotent -------------------------------------------------------------------


def test_a_second_run_is_a_no_op(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    producer = Producer(_release("3.4.10"))
    _converge(ws, "3.4.10", producer)
    after = _snapshot(ws)
    report = mpr.refresh(
        ws, DIST, "3.4.10", "uv.lock", run=Uv(ws), fetch=producer, date="2027-01-01"
    )
    assert report.changed == ()
    assert _snapshot(ws) == after


# --- (5) the next release needs no manual repair --------------------------------------


def test_the_next_release_converges_from_the_last_with_no_repair(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r10, r11 = _release("3.4.10"), _release("3.4.11")
    producer = Producer(r10, r11)
    _converge(ws, "3.4.10", producer)
    _converge(ws, "3.4.11", producer)
    b = _json(ws, "ops/config/memory-binding.json")
    ev = b["release_evidence"]
    assert (b["expected_package_version"], ev["memory_sha"], ev["memory_tag_object_sha"]) == (
        "3.4.11",
        r11["commit"],
        r11["tag_object"],
    )
    assert ev["sdist"] == "l9_graphite_memory-3.4.11.tar.gz"
    assert r10["commit"] in ev["rebound_at"] and r11["commit"] in ev["rebound_at"]
    law = (ws / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    assert law.count("<!-- MEMORY_RELEASE_") == 3
    heading = "## 8.24 Memory release 3.4.11 (2026-12-15) — supersedes the 3.4.10 consumer pin"
    assert f"{heading} recorded in §8.23" in law


# --- (6) MC-A235 F-MEM-2 c: returning to a recorded release is coherent ------------------


def test_a_return_to_a_recorded_release_makes_it_the_live_pin_again(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r10, r11 = _release("3.4.10"), _release("3.4.11")
    producer = Producer(r10, r11)
    _converge(ws, "3.4.10", producer)
    _converge(ws, "3.4.11", producer)
    report = _converge(ws, "3.4.10", producer)  # Core follows an older deployed release
    assert "CANONICAL_LAW.md" in report.changed and "AGENTS.md" in report.changed

    law = (ws / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    # The 3.4.10 and 3.4.11 records stay; a third record makes 3.4.10 live again.
    assert law.count("<!-- MEMORY_RELEASE_3410_V1 -->") == 1
    assert "<!-- MEMORY_RELEASE_3410_R2_V1 -->\n## 8.25 Memory release 3.4.10 (2026-12-15)" in law
    assert "supersedes the 3.4.11 consumer pin recorded in §8.24" in law
    assert "This is a return to 3.4.10, recorded earlier in §8.23" in law
    agents = (ws / "AGENTS.md").read_text(encoding="utf-8")
    assert "<!-- MEMORY_PIN_3410_R2_STRUCTURAL_CORRECTIONS_V1 -->" in agents
    assert "§8.25 (`MEMORY_RELEASE_3410_R2_V1`)" in agents
    # The live records, the binding and every other owner agree again.
    assert mpr.check_binding(ws, DIST) == []
    # And it is idempotent at the returned release.
    after = _snapshot(ws)
    assert _converge(ws, "3.4.10", producer).changed == ()
    assert _snapshot(ws) == after


# --- (7) MC-A235 F-MEM-2 b: an incomplete binding is detected at the right version ------


def test_check_finds_a_complete_binding_complete(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    assert mpr.check_binding(ws, DIST) == []
    assert mpr.main(["--package", DIST, "--workspace", str(ws), "--check"]) == 0


@pytest.mark.parametrize(
    ("name", "old", "new", "carrier"),
    [
        (
            "ops/config/memory-canonical-epoch.json",
            '"memory_release": "3.4.10"',
            '"memory_release": "3.4.7"',
            "epoch.memory_release",
        ),
        ("CANONICAL_LAW.md", "<!-- MEMORY_RELEASE_3410_V1 -->", "<!-- retired -->", "live release"),
        (
            "AGENTS.md",
            "<!-- MEMORY_PIN_3410_STRUCTURAL",
            "<!-- RETIRED_3410_STRUCTURAL",
            "live pin",
        ),
        (
            "ops/config/memory-receipt-contract.json",
            "receipts of package 3.4.10",
            "receipts of package 3.4.7",
            "source.note",
        ),
        (
            "rules/03-graphiti-memory.mdc",
            "package pin is\n3.4.10",
            "package pin is\n3.4.8",
            "rules/03-graphiti-memory.mdc pin statement is '3.4.8'",
        ),
        (
            "rules/98-graphiti-memory-gate.mdc",
            "package pin is\n3.4.10",
            "package pin is\n3.4.8",
            "rules/98-graphiti-memory-gate.mdc pin statement is '3.4.8'",
        ),
        (
            "ops/memory/README.md",
            "`3.4.10` is the current",
            "`3.4.8` is the current",
            "ops/memory/README.md pin statement is '3.4.8'",
        ),
        (
            "rules/03-graphiti-memory.mdc",
            "This repository's package pin is",
            "The package pin was",
            "rules/03-graphiti-memory.mdc states no memory pin",
        ),
    ],
)
def test_check_names_a_stale_carrier_even_when_the_version_is_right(
    tmp_path: Path, name: str, old: str, new: str, carrier: str
) -> None:
    ws = _workspace(tmp_path)
    _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    path = ws / name
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    # Core's evaluator reads these as converged: version, revision and lock all agree.
    b = _json(ws, "ops/config/memory-binding.json")
    assert b["expected_package_version"] == "3.4.10"
    problems = mpr.check_binding(ws, DIST)
    assert any(carrier in problem for problem in problems), problems
    assert mpr.main(["--package", DIST, "--workspace", str(ws), "--check"]) == 1


def test_check_names_a_stale_tag_object_and_wheel_digest(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    path = ws / "ops/config/memory-binding.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["release_evidence"]["artifact_sha256"] = "c" * 64
    document["release_evidence"]["sdist"] = "l9_graphite_memory-3.4.7.tar.gz"
    path.write_text(json.dumps(document), encoding="utf-8")
    problems = mpr.check_binding(ws, DIST)
    assert any("epoch.memory_artifact_sha256" in p for p in problems), problems
    assert any("release_evidence.sdist" in p for p in problems), problems
    assert any("uv.lock holds no wheel" in p for p in problems), problems


# --- (7b) MC-A273: AGENTS cites the law record the same refresh appended ---------------


def test_a_rollback_to_a_release_only_the_law_recorded_cites_the_appended_section(
    tmp_path: Path,
) -> None:
    # The live tree's shape: the law recorded 3.4.1 long ago, AGENTS never did. A return
    # to 3.4.1 appends MEMORY_RELEASE_341_R2_V1; the AGENTS correction must cite that
    # section, not the superseded MEMORY_RELEASE_341_V1.
    ws = _workspace(tmp_path)
    law = (ws / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    old = (
        "<!-- MEMORY_RELEASE_341_V1 -->\n"
        "## 8.19 Memory release 3.4.1 (2026-11-01) — supersedes an older pin\n\n"
        "The 3.4.1 pin.\n\n"
    )
    (ws / "CANONICAL_LAW.md").write_text(
        law.replace("<!-- MEMORY_RELEASE_347_V1 -->", old + "<!-- MEMORY_RELEASE_347_V1 -->"),
        encoding="utf-8",
    )
    producer = Producer(_release("3.4.10"), _release("3.4.1"))
    _converge(ws, "3.4.10", producer)
    _converge(ws, "3.4.1", producer)

    law = (ws / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    marker, section, version = mpr.live_release(law)
    assert (marker, version) == ("341_R2", "3.4.1")
    assert f"<!-- MEMORY_RELEASE_341_R2_V1 -->\n## {section} Memory release 3.4.1" in law
    agents = (ws / "AGENTS.md").read_text(encoding="utf-8")
    correction = agents[agents.index("<!-- MEMORY_PIN_341_STRUCTURAL_CORRECTIONS_V1 -->") :]
    assert f"§{section} (`MEMORY_RELEASE_341_R2_V1`)" in correction
    assert "(`MEMORY_RELEASE_341_V1`)" not in correction
    assert mpr.check_binding(ws, DIST) == []


def test_check_refuses_an_agents_correction_citing_a_superseded_law_record(
    tmp_path: Path,
) -> None:
    ws = _workspace(tmp_path)
    producer = Producer(_release("3.4.10"), _release("3.4.11"))
    for version in ("3.4.10", "3.4.11", "3.4.10"):
        _converge(ws, version, producer)
    path = ws / "AGENTS.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "`MEMORY_RELEASE_3410_R2_V1`", "`MEMORY_RELEASE_3410_V1`"
        ),
        encoding="utf-8",
    )
    problems = mpr.check_binding(ws, DIST)
    assert any("does not cite the live law record MEMORY_RELEASE_3410_R2_V1" in p for p in problems)


# --- (7c) MC-A273 b: the live records' facts, not only their headings ---------------------


@pytest.mark.parametrize(
    ("key", "fact"),
    [
        ("commit", "commit"),
        ("tag_object", "tag object"),
        ("wheel_sha", "wheel sha256"),
        ("sdist_sha", "sdist sha256"),
        ("run", "publish run"),
    ],
)
def test_check_refuses_a_live_law_record_stating_another_releases_fact(
    tmp_path: Path, key: str, fact: str
) -> None:
    ws = _workspace(tmp_path)
    r = _release("3.4.10")
    _converge(ws, "3.4.10", Producer(r))
    path = ws / "CANONICAL_LAW.md"
    law = path.read_text(encoding="utf-8")
    start = law.index("<!-- MEMORY_RELEASE_3410_V1 -->")
    stale = "9" * len(str(r[key]))
    path.write_text(law[:start] + law[start:].replace(str(r[key]), stale, 1), encoding="utf-8")
    # Heading, binding, lock, epoch and receipts all still name 3.4.10.
    problems = mpr.check_binding(ws, DIST)
    assert any(
        f"does not state the {fact}" in p or f"does not state {fact}" in p for p in problems
    ), problems


def test_check_refuses_a_live_agents_correction_naming_another_source_ref(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    r = _release("3.4.10")
    _converge(ws, "3.4.10", Producer(r))
    path = ws / "AGENTS.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            f"`source.ref` is `{r['commit']}`", f"`source.ref` is `{'8' * 40}`"
        ),
        encoding="utf-8",
    )
    problems = mpr.check_binding(ws, DIST)
    assert any("live pin correction does not state source.ref" in p for p in problems), problems


# --- (8) MC-A235 F-MEM-2 a: the unattended caller's environment ------------------------


@pytest.mark.parametrize(
    ("environ", "uses_gh"),
    [
        # l9-repo-template binding-schedule.yml -> Core binding-converge.yml: Actions, no token.
        ({"GITHUB_ACTIONS": "true"}, False),
        ({"GITHUB_ACTIONS": "true", "GH_TOKEN": "t"}, True),
        ({"GITHUB_ACTIONS": "true", "GITHUB_TOKEN": "t"}, True),
        ({}, True),  # a workstation, where gh carries its own login
    ],
)
def test_gh_is_used_only_where_it_can_authenticate(
    monkeypatch: pytest.MonkeyPatch, environ: dict[str, str], uses_gh: bool
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(mpr.shutil, "which", lambda name: "/usr/bin/gh")

    def fake_run(argv: list[str], **_: Any) -> Any:
        calls.append("gh")
        return type("R", (), {"returncode": 0, "stdout": '{"ok": true}', "stderr": ""})()

    class FakeResponse:
        def __enter__(self) -> FakeResponse:
            return self

        def __exit__(self, *_: Any) -> None:
            return None

        def read(self) -> bytes:
            return b'{"ok": true}'

    def fake_urlopen(request: Any, timeout: int) -> FakeResponse:
        calls.append("urllib:" + str(request.get_header("Authorization") or "anonymous"))
        return FakeResponse()

    monkeypatch.setattr(mpr.subprocess, "run", fake_run)
    monkeypatch.setattr(mpr.urllib.request, "urlopen", fake_urlopen)
    assert mpr.gh_fetch("repos/o/r", environ=environ) == {"ok": True}
    if uses_gh:
        assert calls == ["gh"]
    else:
        assert calls == ["urllib:anonymous"]


# --- inputs ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("package", "version", "lock", "reason"),
    [
        (DIST, "3.4", "uv.lock", "MAJOR.MINOR.PATCH"),
        (DIST, "3.4.8; rm -rf /", "uv.lock", "MAJOR.MINOR.PATCH"),
        ("not-pinned-here", "3.4.8", "uv.lock", "no exact pin"),
        (DIST, "3.4.8", "../uv.lock", "not this checkout"),
        (DIST, "3.4.8", "other.lock", "not this checkout"),
    ],
)
def test_refuses_rather_than_half_moving(
    tmp_path: Path, package: str, version: str, lock: str, reason: str
) -> None:
    ws = _workspace(tmp_path)
    before = _snapshot(ws)
    uv, producer = Uv(ws), Producer(_release("3.4.8"))
    with pytest.raises(mpr.RefreshError, match=reason):
        mpr.refresh(ws, package, version, lock, run=uv, fetch=producer)
    assert uv.calls == [] and producer.calls == []
    assert _snapshot(ws) == before


def test_the_binding_must_name_the_refreshed_distribution(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    path = ws / "ops/config/memory-binding.json"
    path.write_text(
        path.read_text(encoding="utf-8").replace('"l9-graphite-memory"', '"other"'),
        encoding="utf-8",
    )
    with pytest.raises(mpr.RefreshError, match="binds 'other'"):
        _converge(ws, "3.4.10", Producer(_release("3.4.10")))


def test_splice_refuses_a_path_the_document_lacks() -> None:
    with pytest.raises(mpr.RefreshError, match="not in the document"):
        mpr.splice('{"a": 1}\n', {("b",): 2})


def test_cli_reports_a_refusal_with_exit_1(tmp_path: Path) -> None:
    ws = _workspace(tmp_path)
    assert mpr.main(["--package", DIST, "--version", "x", "--workspace", str(ws)]) == 1


# --- the declaration and (6) the proof stays mandatory --------------------------------


def _memory_binding() -> dict[str, Any]:
    data = yaml.safe_load(BINDINGS.read_text(encoding="utf-8"))
    assert data["schema"] == "l9.bindings/v1"
    (binding,) = [b for b in data["bindings"] if b["id"] == "memory"]
    return binding


def test_binding_follows_the_deployed_readiness_version() -> None:
    binding = _memory_binding()
    assert binding["version_source"] == {
        "kind": "deployed-readiness",
        "url": "https://memory.quantumaipartners.com/readyz",
        "field": "package_version",
        "environment": "production",
    }
    # Core refuses version_source on a deployed-class binding.
    assert binding["class"] == "contract"
    assert binding["producer"] == PRODUCER
    assert binding["channel"] == "v3"


def test_binding_moves_pyproject_lock_and_manifest_together() -> None:
    binding = _memory_binding()
    assert binding["lock"] == "uv.lock"
    assert binding["package"] == DIST
    refresh = binding["refresh"]
    assert "{package}" in refresh and "{version}" in refresh and "{lock}" in refresh
    assert refresh.split()[1] == "ops/scripts/memory_pin_refresh.py"
    assert binding["file"] == "ops/config/memory-binding.json"


def test_the_cross_repo_proof_stays_mandatory() -> None:
    binding = _memory_binding()
    assert binding["proof"] == ".github/workflows/memory-cross-repo.yml"
    assert binding["policy"]["requires_proof"] is True
    assert binding["policy"]["auto_merge"] is False
    assert (REPO / binding["proof"]).is_file()


def _dotted(document: dict[str, Any], path: str) -> Any:
    node: Any = document
    for part in path.split("."):
        node = node[part]
    return node


def test_every_declared_field_exists_in_the_manifest() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for name, destination in _memory_binding()["fields"].items():
        paths = destination["path"] if isinstance(destination, dict) else destination
        for path in [paths] if isinstance(paths, str) else paths:
            assert _dotted(manifest, path) is not None, f"{name}: {path} missing"
    assert _dotted(manifest, "release_evidence.memory_tag") == (
        "v" + manifest["expected_package_version"]
    )


def test_the_live_binding_is_the_refresh_fixed_point() -> None:
    """The committed binding, epoch and law are what the refresh writes for their release.

    The Release is rebuilt from the committed binding, so this does not prove the facts
    (the cross-repo proof and tests/ops/memory/test_runtime_binding.py check them against
    the producer and uv.lock); it proves nothing was hand-edited away from the refresh.
    """
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ev = manifest["release_evidence"]
    version = manifest["expected_package_version"]
    release = mpr.Release(
        version=version,
        tag=ev["memory_tag"],
        tag_object=ev["memory_tag_object_sha"],
        commit=ev["memory_sha"],
        wheel=f"l9_graphite_memory-{version}-py3-none-any.whl",
        wheel_sha256=ev["artifact_sha256"],
        sdist=ev["sdist"],
        sdist_sha256=ev["sdist_sha256"],
        publish_run=ev["publish_run"],
        source_date_epoch=ev["source_date_epoch"],
        build_backend_constraint=ev["build_backend_constraint"],
    )
    text = MANIFEST.read_text(encoding="utf-8")
    assert mpr.splice(text, mpr.binding_changes(manifest, release, "any")) == text
    epoch_path = REPO / "ops" / "config" / "memory-canonical-epoch.json"
    epoch_text = epoch_path.read_text(encoding="utf-8")
    assert (
        mpr.splice(epoch_text, mpr.epoch_changes(json.loads(epoch_text), release, "any"))
        == epoch_text
    )
    law = (REPO / "CANONICAL_LAW.md").read_text(encoding="utf-8")
    assert mpr.law_text(law, release, manifest["distribution"], 2, "any") == law
    agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    receipts_path = REPO / "ops" / "config" / "memory-receipt-contract.json"
    receipts_text = receipts_path.read_text(encoding="utf-8")
    receipts = json.loads(receipts_text)
    # Tied to the binding: the receipt contract names the bound release.
    assert receipts["source"]["memory_sha"] == manifest["release_evidence"]["memory_sha"]
    assert f"receipts of package {version}" in receipts["source"]["note"]
    assert mpr.splice(receipts_text, mpr.receipt_changes(receipts, release)) == receipts_text
    section = mpr.law_section(law, release)
    assert mpr.agents_text(agents, release, manifest["distribution"], 2, section, "any") == agents
    # F-membinding-02: the rules and README that state the pin are at the fixed point too.
    for name, patterns in mpr.prose_carriers(manifest["distribution"]).items():
        text = (REPO / name).read_text(encoding="utf-8")
        assert mpr.prose_text(text, patterns, version, release.commit, name) == text, name


def test_a_prose_carrier_that_no_longer_states_the_pin_refuses_and_restores(
    tmp_path: Path,
) -> None:
    ws = _workspace(tmp_path)
    readme = ws / "ops/memory/README.md"
    readme.write_text(README.replace("is the current exact package binding", "is old"), "utf-8")
    before = _snapshot(ws)
    with pytest.raises(mpr.RefreshError, match="ops/memory/README.md no longer states"):
        _converge(ws, "3.4.10", Producer(_release("3.4.10")))
    assert _snapshot(ws) == before
