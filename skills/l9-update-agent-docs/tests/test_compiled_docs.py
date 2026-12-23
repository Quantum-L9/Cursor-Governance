"""Root documents the Semantic Compiler owns are verified by digest and never rewritten."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import generate_module_readmes as readmes
import test_repo_docs as base
from compiled_docs import HEADER_MARKER, INDEX_PATH, compiled_document_state

DOCS = ("AGENTS.md", "README.md", "llm.txt")


def _install(root: Path, names: tuple[str, ...] = DOCS) -> None:
    entries = []
    for name in names:
        text = f"{HEADER_MARKER}document={name} -->\n\n# Compiled {name}\n"
        base.write(root / name, text)
        entries.append({"path": name, "sha256": "sha256:" + _sha(root / name)})
    base.write(root / INDEX_PATH, json.dumps({"compiled_documents": entries}))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _repo(tmp_path: Path) -> tuple[Path, str]:
    base.init(tmp_path)
    base.stack(tmp_path)
    block = base.dp.load_policy()["managed_regions"]["blocks"][0]
    agents = tmp_path / "AGENTS.md"
    agents.write_text(
        agents.read_text(encoding="utf-8") + f"\n{block['start']}\nx\n{block['end']}\n",
        encoding="utf-8",
    )
    return tmp_path, base.commit(tmp_path, "base")


def _receipt(root: Path, since: str, **options):
    defaults = {"write_llm": False, "write_filetree": False, "write_module_readmes": False}
    return base.rd.audit_repository(root, changed_since=since, **{**defaults, **options})


def _codes(receipt) -> set[str]:
    return {item["code"] for item in receipt["structural_failures"]}


def test_repository_without_a_list_is_unaffected(tmp_path):
    base.write(tmp_path / "AGENTS.md", "# AGENTS\n")
    assert compiled_document_state(tmp_path) == {
        "status": "NotApplicable",
        "documents": {},
        "findings": [],
    }


def test_installing_compiled_documents_replaces_the_managed_blocks(tmp_path):
    root, since = _repo(tmp_path)
    _install(root)
    base.commit(root, "install")
    receipt = _receipt(root, since)
    assert not _codes(receipt) & {"compiled_documents", "managed_regions"}
    owned = [o for o in receipt["obligations"] if o["target"].get("path") in DOCS]
    assert {o["target"]["path"] for o in owned} >= {"AGENTS.md"}
    assert {o["lifecycle"]["status"] for o in owned} == {"PRESERVED"}
    assert all("l9-semantic-compiler" in o["lifecycle"]["reason"] for o in owned)


def test_a_hand_edit_fails_the_receipt_and_loses_the_managed_block_exemption(tmp_path):
    root, since = _repo(tmp_path)
    _install(root)
    with (root / "AGENTS.md").open("a", encoding="utf-8") as handle:
        handle.write("- one more rule\n")
    base.commit(root, "edit")
    receipt = _receipt(root, since)
    assert receipt["final_status"] == "FAIL"
    assert _codes(receipt) >= {"compiled_documents", "managed_regions"}


@pytest.mark.parametrize("name", DOCS)
def test_a_missing_or_unlisted_compiled_document_is_a_finding(tmp_path, name):
    _install(tmp_path)
    assert compiled_document_state(tmp_path)["status"] == "PASS"
    (tmp_path / name).unlink()
    assert compiled_document_state(tmp_path)["documents"][name] is False
    _install(tmp_path)
    (tmp_path / INDEX_PATH).unlink()
    assert len(compiled_document_state(tmp_path)["findings"]) == len(DOCS)


@pytest.mark.parametrize(
    "entries",
    [
        "x",
        [{"path": "../AGENTS.md", "sha256": "0" * 64}],
        [{"path": "AGENTS.md", "sha256": "short"}],
        [{"path": "AGENTS.md", "sha256": "0" * 64}] * 2,
    ],
)
def test_a_malformed_list_is_refused(tmp_path, entries):
    base.write(tmp_path / INDEX_PATH, json.dumps({"compiled_documents": entries}))
    state = compiled_document_state(tmp_path)
    assert state["status"] == "FAIL" and state["documents"] == {}


def test_full_recompile_leaves_compiled_documents_alone(tmp_path):
    root, _ = _repo(tmp_path)
    base.write(root / "pkg" / "a.py", '"""A."""\n')
    base.write(root / "pkg" / "b.py", '"""B."""\n')
    _install(root)
    since = base.commit(root, "install")
    before = {name: _sha(root / name) for name in DOCS}
    plan = readmes.plan_module_readmes(root, force=True)
    root_items = [item for item in plan.items if item.path == "README.md"]
    assert [item.action for item in root_items] == ["preserve"]
    _receipt(root, since, full=True)
    assert {name: _sha(root / name) for name in DOCS} == before
