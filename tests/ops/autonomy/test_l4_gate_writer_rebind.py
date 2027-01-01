"""L4-1069b (#1069, CL12): the gate's own writer commit re-binds only when reproduced.

`run_pr_gate.sh` commits what its writers rewrote after `authorize-release`
and re-bound the receipt with `extend-release`, which checks branch and
ancestry only, so anything in that commit inherited the authorization. It now
calls `rebind-writers`, which replays the declared writers on the authorized
bytes and re-binds only when the reconstruction hashes to the authorized tree.

Each test builds a throwaway governance root: a stand-in generator, a
pre-commit config pinning the fixers and the installed ruff, and that ruff.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import l4_local  # noqa: E402
from l4_local import (  # noqa: E402
    RECEIPT_FILENAME,
    _eof_fix,
    _trailing_ws_fix,
    authorize_release,
    begin,
    current_head,
    load_receipt,
    rebind_writers,
    release_allows_remote,
    write_autonomy_json,
)

REGISTRY = "ops/generated/skill-registry.json"
MANIFEST = "skills/AUTONOMY_MANIFEST.yaml"
PY = "tools/calc.py"
MD = "docs/notes.md"

FAKE_GENERATOR = """
import argparse
import json
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent

GENERATED_PATH_PREFIXES = (
    "ops/generated/skill-registry.json",
    "skills/AUTONOMY_MANIFEST.yaml",
)


def build(root):
    names = sorted(p.parent.name for p in (root / "skills").glob("*/SKILL.md"))
    out = root / "ops" / "generated" / "skill-registry.json"
    out.write_text(json.dumps({"skills": names}) + "\\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    parser.add_argument("--changed-file", type=Path)
    build(parser.parse_args().root)
"""

# Unformatted as authored; the literal bytes the gate's writers produce.
PY_AUTHORED = b"def add( a,b ):\n  return a+b\n\n\n"
PY_WRITTEN = b"def add(a, b):\n    return a + b\n"
MD_AUTHORED = b"# Notes \nhard break  \nend"
MD_WRITTEN = b"# Notes\nhard break  \nend\n"


def _ruff() -> Path:
    for candidate in (Path(sys.executable).parent / "ruff", ROOT / ".venv" / "bin" / "ruff"):
        if candidate.is_file():
            return candidate
    found = shutil.which("ruff")
    assert found, "ruff must be installed in the test environment"
    return Path(found)


def _ruff_version() -> str:
    return subprocess.run(
        [str(_ruff()), "--version"], check=True, capture_output=True, text=True
    ).stdout.split()[1]


def _precommit_config(ruff_rev: str) -> str:
    return f"""exclude: '(^|/)reports/'
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: end-of-file-fixer
        exclude_types: [diff]
      - id: trailing-whitespace
        args: ["--markdown-linebreak-ext=md,mdc"]
        exclude_types: [diff]
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v{ruff_rev}
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def gov_root(tmp_path: Path) -> Path:
    root = tmp_path / "gov"
    scripts = root / "ops" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "sync_generated_artifacts.py").write_text(FAKE_GENERATOR, encoding="utf-8")
    (root / ".pre-commit-config.yaml").write_text(
        _precommit_config(_ruff_version()), encoding="utf-8"
    )
    (root / ".venv" / "bin").mkdir(parents=True)
    os.symlink(_ruff(), root / ".venv" / "bin" / "ruff")
    return root


@pytest.fixture
def ws(stacked_repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("L9_LOCAL_PUSH_AUTHORIZED", "L9_AUTONOMY_STATE_DIR", "L9_L4_GENERATED_HEAL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")
    repo = stacked_repo
    (repo / "skills" / "alpha").mkdir(parents=True)
    (repo / MANIFEST).write_text("tiers: {}\n", encoding="utf-8")
    (repo / "skills" / "alpha" / "SKILL.md").write_text("# alpha\n", encoding="utf-8")
    (repo / "ops" / "generated").mkdir(parents=True)
    # Stale as authorized: the gate's heal will regenerate it.
    (repo / REGISTRY).write_text(json.dumps({"skills": []}) + "\n", encoding="utf-8")
    (repo / "tools").mkdir()
    (repo / PY).write_bytes(PY_AUTHORED)
    (repo / "docs").mkdir()
    (repo / MD).write_bytes(MD_AUTHORED)
    (repo / "other.txt").write_text("authored\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "authored work")
    return repo


def _authorize(repo: Path, gov_root: Path) -> dict:
    begin(repo, contract_id="t-1069b", stacked_base="main")
    return authorize_release(repo, generated_heal=False, gov_root=gov_root)


def _gate_writer_commit(repo: Path, *, heal: bool = False) -> None:
    """What run_pr_gate.sh's writers and _gate_commit_writer_dirt leave behind."""
    (repo / PY).write_bytes(PY_WRITTEN)
    (repo / MD).write_bytes(MD_WRITTEN)
    paths = [PY, MD]
    if heal:
        (repo / REGISTRY).write_text(json.dumps({"skills": ["alpha"]}) + "\n", encoding="utf-8")
        paths.append(REGISTRY)
    _git(repo, "add", "--", *paths)
    _git(repo, "commit", "-q", "-m", "style: commit gate writer rewrites so make pr finishes once")


# ---------------------------------------------------------------------------
# Reproduced writer delta -> new receipt with lineage
# ---------------------------------------------------------------------------


def test_reproduced_writer_delta_yields_a_new_receipt_with_lineage(
    ws: Path, gov_root: Path
) -> None:
    original = _authorize(ws, gov_root)
    _gate_writer_commit(ws)
    allowed, reason = release_allows_remote(ws)
    assert not allowed and "L4 receipt stale" in reason

    rebound = rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)

    assert rebound["receipt_id"] != original["receipt_id"]
    assert rebound["authorization_kind"] == "gate_writer_rebind"
    assert rebound["head_sha"] == current_head(ws) != original["head_sha"]
    assert rebound["writers"] == original["writers"]
    (link,) = rebound["lineage"]
    assert link["receipt_id"] == original["receipt_id"]
    assert link["head_sha"] == original["head_sha"]
    assert link["replayed_writer_paths"] == [MD, PY]
    assert link["changed_generated_paths"] == []
    assert link["writer_digest"] == original["writers"]["digest"]
    allowed, reason = release_allows_remote(ws)
    assert allowed, reason


def test_writer_delta_with_generator_heal_is_reproduced(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    _gate_writer_commit(ws, heal=True)
    rebound = rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)
    assert rebound["lineage"][-1]["changed_generated_paths"] == [REGISTRY]
    assert release_allows_remote(ws)[0]


# ---------------------------------------------------------------------------
# Any other delta -> "L4 receipt stale"
# ---------------------------------------------------------------------------


def test_non_writer_change_inside_the_gate_commit_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    (ws / PY).write_bytes(b"def add(a, b):\n    return a - b\n")
    (ws / MD).write_bytes(MD_WRITTEN)
    _git(ws, "commit", "-q", "-am", "style: commit gate writer rewrites so make pr finishes once")
    with pytest.raises(RuntimeError, match=r"L4 receipt stale: tools/calc\.py is not what"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)
    assert load_receipt(ws)["receipt_id"] == original["receipt_id"]
    assert not release_allows_remote(ws)[0]


def test_hand_edit_under_an_output_prefix_in_the_gate_commit_refuses_stale(
    ws: Path, gov_root: Path
) -> None:
    """A path under an output prefix is generated only if the generator produces it."""
    original = _authorize(ws, gov_root)
    (ws / PY).write_bytes(PY_WRITTEN)
    (ws / MD).write_bytes(MD_WRITTEN)
    (ws / REGISTRY).write_text(json.dumps({"skills": ["forged"]}) + "\n", encoding="utf-8")
    _git(ws, "commit", "-q", "-am", "style: commit gate writer rewrites so make pr finishes once")
    with pytest.raises(RuntimeError, match="L4 receipt stale: not what the generator produces"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)
    assert load_receipt(ws)["receipt_id"] == original["receipt_id"]


def test_change_outside_the_gate_commit_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    _gate_writer_commit(ws)
    (ws / "other.txt").write_text("edited after authorization\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="L4 receipt stale: the tree differs .* outside"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_file_added_by_the_gate_commit_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    (ws / "tools" / "new.py").write_bytes(b"x = 1\n")
    _git(ws, "add", "tools/new.py")
    _git(ws, "commit", "-q", "-m", "style: commit gate writer rewrites so make pr finishes once")
    with pytest.raises(RuntimeError, match="L4 receipt stale: tools/new.py was added or deleted"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_writer_version_change_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    _gate_writer_commit(ws)
    (gov_root / ".pre-commit-config.yaml").write_text(_precommit_config("0.0.1"), encoding="utf-8")
    with pytest.raises(RuntimeError, match="L4 receipt stale: writer identity changed.*ruff_rev"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_generator_version_change_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    _gate_writer_commit(ws, heal=True)
    script = gov_root / "ops/scripts/sync_generated_artifacts.py"
    script.write_text(script.read_text() + "\n# v2\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="L4 receipt stale: generator identity changed"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_receipt_without_writer_identity_refuses_stale(ws: Path, gov_root: Path) -> None:
    original = _authorize(ws, gov_root)
    write_autonomy_json(ws, RECEIPT_FILENAME, {k: v for k, v in original.items() if k != "writers"})
    _gate_writer_commit(ws)
    with pytest.raises(RuntimeError, match="L4 receipt stale: the receipt records no writer"):
        rebind_writers(ws, from_head=original["head_sha"], gov_root=gov_root)


def test_prior_head_the_receipt_does_not_attest_refuses_stale(ws: Path, gov_root: Path) -> None:
    _authorize(ws, gov_root)
    _gate_writer_commit(ws)
    with pytest.raises(RuntimeError, match="L4 receipt stale: receipt authorizes"):
        rebind_writers(ws, from_head=current_head(ws), gov_root=gov_root)


# ---------------------------------------------------------------------------
# Program Execution manifests: the gate's third writer (CTO ANSWER L4-1069b)
# ---------------------------------------------------------------------------

PE = "environment/program-execution"
PE_JSON = f"{PE}/MANIFEST.json"
PE_CORE_YAML = f"{PE}/core/MANIFEST.yaml"

# Stand-ins with the real generators' contract: the core generator takes a
# target directory and, like the real one, keeps a field of its PRIOR output
# (the real one keeps the prior entry shape); the root generator describes
# every file outside core/.
FAKE_PE_CORE = """
import hashlib, sys
from pathlib import Path

target = Path(sys.argv[1])
out = target / "MANIFEST.yaml"
shape = "shape: v1"
if out.is_file():
    shape = out.read_text(encoding="utf-8").splitlines()[0]
lines = [shape]
for path in sorted(target.rglob("*")):
    if path.is_file() and path.name != "MANIFEST.yaml":
        rel = path.relative_to(target).as_posix()
        lines.append(f"{rel}: {hashlib.sha256(path.read_bytes()).hexdigest()}")
out.write_text("\\n".join(lines) + "\\n", encoding="utf-8")
"""

FAKE_PE_ROOT = """
import hashlib, json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = {}
for path in sorted(root.rglob("*")):
    rel = path.relative_to(root)
    if path.is_file() and rel.parts[0] != "core" and path.name != "MANIFEST.json":
        files[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
(root / "MANIFEST.json").write_text(json.dumps(files, sort_keys=True) + "\\n", encoding="utf-8")
"""


def _run_pe(repo: Path) -> None:
    pe = repo / PE
    subprocess.run(
        [sys.executable, "-B", str(pe / "core/scripts/generate_manifest.py"), str(pe / "core")],
        check=True,
    )
    subprocess.run([sys.executable, "-B", str(pe / "scripts/generate_manifest.py")], check=True)


@pytest.fixture
def pe_ws(ws: Path) -> Path:
    """ws plus a Program Execution tree whose manifests are current, then an input change."""
    pe = ws / PE
    (pe / "core" / "scripts").mkdir(parents=True)
    (pe / "scripts").mkdir(parents=True)
    (pe / "core/scripts/generate_manifest.py").write_text(FAKE_PE_CORE, encoding="utf-8")
    (pe / "scripts/generate_manifest.py").write_text(FAKE_PE_ROOT, encoding="utf-8")
    (pe / "core" / "rules.txt").write_text("core rule\n", encoding="utf-8")
    (pe / "adapter.txt").write_text("adapter v1\n", encoding="utf-8")
    (pe / "core" / "MANIFEST.yaml").write_text("shape: v1\n", encoding="utf-8")
    _run_pe(ws)
    _git(ws, "add", PE)
    _git(ws, "commit", "-q", "-m", "program execution layout")
    # Authored after the manifests: the gate's PE writer will regenerate them.
    (pe / "adapter.txt").write_text("adapter v2\n", encoding="utf-8")
    _git(ws, "commit", "-q", "-am", "change a PE input")
    return ws


@pytest.mark.optional_consumer
def test_genuine_pe_manifest_regeneration_rebinds(pe_ws: Path, gov_root: Path) -> None:
    original = _authorize(pe_ws, gov_root)
    assert original["pe_generator"]["outputs"] == [PE_CORE_YAML, PE_JSON]
    _run_pe(pe_ws)
    _git(
        pe_ws, "commit", "-q", "-am", "style: commit gate writer rewrites so make pr finishes once"
    )
    rebound = rebind_writers(pe_ws, from_head=original["head_sha"], gov_root=gov_root)
    assert rebound["lineage"][-1]["changed_generated_paths"] == [PE_JSON]
    assert rebound["pe_generator"] == original["pe_generator"]
    allowed, reason = release_allows_remote(pe_ws)
    assert allowed, reason


@pytest.mark.optional_consumer
def test_hand_edited_pe_manifest_refuses_stale(pe_ws: Path, gov_root: Path) -> None:
    original = _authorize(pe_ws, gov_root)
    _run_pe(pe_ws)
    forged = json.loads((pe_ws / PE_JSON).read_text())
    forged["adapter.txt"] = "0" * 64
    (pe_ws / PE_JSON).write_text(json.dumps(forged, sort_keys=True) + "\n", encoding="utf-8")
    _git(
        pe_ws, "commit", "-q", "-am", "style: commit gate writer rewrites so make pr finishes once"
    )
    with pytest.raises(
        RuntimeError, match=f"L4 receipt stale: not what the generator produces.*{PE_JSON}"
    ):
        rebind_writers(pe_ws, from_head=original["head_sha"], gov_root=gov_root)
    assert load_receipt(pe_ws)["receipt_id"] == original["receipt_id"]


@pytest.mark.optional_consumer
def test_pe_regeneration_starts_from_the_authorized_prior_manifest(
    pe_ws: Path, gov_root: Path
) -> None:
    """A field the generator copies from its prior output cannot launder an edit."""
    original = _authorize(pe_ws, gov_root)
    yaml_path = pe_ws / PE_CORE_YAML
    lines = yaml_path.read_text().splitlines()
    yaml_path.write_text("\n".join(["shape: forged", *lines[1:]]) + "\n", encoding="utf-8")
    _run_pe(pe_ws)  # keeps "shape: forged": regenerating from the live prior output
    _git(
        pe_ws, "commit", "-q", "-am", "style: commit gate writer rewrites so make pr finishes once"
    )
    with pytest.raises(
        RuntimeError, match=f"L4 receipt stale: not what the generator produces.*{PE_CORE_YAML}"
    ):
        rebind_writers(pe_ws, from_head=original["head_sha"], gov_root=gov_root)


@pytest.mark.optional_consumer
def test_pe_generator_version_change_refuses_stale(pe_ws: Path, gov_root: Path) -> None:
    original = _authorize(pe_ws, gov_root)
    script = pe_ws / PE / "scripts/generate_manifest.py"
    script.write_text(script.read_text() + "# v2\n", encoding="utf-8")
    _git(
        pe_ws, "commit", "-q", "-am", "style: commit gate writer rewrites so make pr finishes once"
    )
    with pytest.raises(
        RuntimeError, match="L4 receipt stale: Program Execution manifest generator changed"
    ):
        rebind_writers(pe_ws, from_head=original["head_sha"], gov_root=gov_root)


@pytest.mark.optional_consumer
def test_a_pe_command_is_part_of_the_identity(pe_ws: Path, monkeypatch) -> None:
    before = l4_local.pe_generator_identity(pe_ws)
    declared = l4_local._declared_generation()
    declared["steps"] = declared["steps"][::-1]
    monkeypatch.setattr(l4_local, "_declared_generation", lambda: declared)
    after = l4_local.pe_generator_identity(pe_ws)
    assert after["files"] == before["files"] and after["digest"] != before["digest"]


@pytest.mark.optional_consumer
def test_a_changed_command_argument_alone_changes_the_digest(pe_ws: Path, monkeypatch) -> None:
    """The outputs and the generator files stay the same; only one command's argument differs."""
    before = l4_local.pe_generator_identity(pe_ws)
    declared = l4_local._declared_generation()
    declared["steps"][-1]["command"].append("--other")  # this step is never skipped
    monkeypatch.setattr(l4_local, "_declared_generation", lambda: declared)
    after = l4_local.pe_generator_identity(pe_ws)
    assert (after["files"], after["outputs"]) == (before["files"], before["outputs"])
    assert after["digest"] != before["digest"]


@pytest.mark.optional_consumer
def test_a_workspace_with_only_some_declared_generators_is_refused(
    pe_ws: Path, gov_root: Path
) -> None:
    (pe_ws / PE / "scripts/generate_manifest.py").unlink()
    with pytest.raises(RuntimeError, match="declared generator missing from this workspace"):
        _authorize(pe_ws, gov_root)


@pytest.mark.optional_consumer
def test_a_receipt_from_before_the_declaration_is_refused_everywhere(
    pe_ws: Path, gov_root: Path
) -> None:
    """A v1 identity (a target list, no commands) is named as such, never accepted."""
    receipt = _authorize(pe_ws, gov_root)
    old = {k: v for k, v in receipt["pe_generator"].items() if k != "commands"}
    old.update(schema="l9.l4_pe_generator_identity/v1", targets=["core"])
    path = l4_local.receipt_path(pe_ws)
    path.write_text(json.dumps({**receipt, "pe_generator": old}), encoding="utf-8")

    reason = "records its manifest generators as 'l9.l4_pe_generator_identity/v1'"
    allowed, said = release_allows_remote(pe_ws)
    assert not allowed and reason in said and "authorize-release" in said
    head = receipt["head_sha"]
    for call in (
        lambda: rebind_writers(pe_ws, from_head=head, gov_root=gov_root),
        lambda: l4_local.rebind_generated(pe_ws, from_head=head, gov_root=gov_root),
        lambda: l4_local.extend_release(pe_ws, from_head=head, reason="r"),
    ):
        with pytest.raises(RuntimeError, match=reason):
            call()
    _authorize(pe_ws, gov_root)  # the named remedy works
    assert release_allows_remote(pe_ws)[0]


# ---------------------------------------------------------------------------
# The replayed fixers match pre-commit-hooks v6.0.0 on the edge cases
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"", b""),
        (b"x", b"x\n"),
        (b"x\n", b"x\n"),
        (b"x\n\n\n", b"x\n"),
        (b"x\r\n\r\n", b"x\r\n"),
        (b"\n\n", b""),
    ],
)
def test_end_of_file_fixer_replay(data: bytes, expected: bytes) -> None:
    assert _eof_fix(data) == expected


@pytest.mark.parametrize(
    ("data", "is_markdown", "expected"),
    [
        (b"a  \n", False, b"a\n"),
        (b"a  \n", True, b"a  \n"),
        (b"a   \n", True, b"a  \n"),
        (b"  \n", True, b"\n"),
        (b"a \r\n", False, b"a\r\n"),
        (b"a \rb \n", False, b"a \rb\n"),
    ],
)
def test_trailing_whitespace_replay(data: bytes, is_markdown: bool, expected: bytes) -> None:
    assert _trailing_ws_fix(data, is_markdown=is_markdown) == expected


# ---------------------------------------------------------------------------
# The gate calls rebind-writers, never the ancestry-only extend-release
# ---------------------------------------------------------------------------


def test_gate_writer_commit_rebinds_through_rebind_writers() -> None:
    text = (ROOT / "ops/scripts/run_pr_gate.sh").read_text(encoding="utf-8")
    start = text.index("_gate_extend_l4_receipt() {")
    body = text[start : text.index("\n}\n", start)]
    assert "rebind-writers" in body
    assert '--from-head "$before"' in body
    assert '--workspace "$WS" extend-release' not in body
