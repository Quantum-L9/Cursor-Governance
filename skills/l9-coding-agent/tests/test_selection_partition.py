"""Complete selection partition of a binding's components (lane W4-DOG).

``selection_partition`` judges every bundle component with the one currency check
(``selection_currency``) and returns reused and affected components together; unlike
``verify_content_at`` it never stops at the first stale component. Every case runs against a
real git authority built from committed sample sources (no network), with ``.github``'s own
selector evaluator installed byte-identical from ``fixtures/selector_evaluator``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "verify_canonical_binding.py"
_SPEC = importlib.util.spec_from_file_location("selection_partition_verifier", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
verifier = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verifier
_SPEC.loader.exec_module(verifier)

EVALUATOR = HERE / "fixtures" / "selector_evaluator" / "check_admission_closure.py.fixture"
PROFILE = "l9.projection/sample@1"
INVARIANTS = {
    "invariants": [
        {"id": "L9-A-001", "scope": "global", "statement": "first"},
        {"id": "L9-B-001", "scope": "local", "statement": "second"},
    ]
}
CONTRACTS = {"contracts": [{"id": "l9.contract/one@1", "purpose": "one"}]}
PROFILES = {
    "projection_profiles": [
        {
            "id": PROFILE,
            "sources": {
                "invariants": {"selectors": ['$.invariants[?(@.id=="L9-A-001")]']},
                "contracts": {"selectors": ['$.contracts[?(@.id=="l9.contract/one@1")]']},
            },
        }
    ]
}
REGISTRY = {
    "sources": [
        {"id": "l9.source/invariants@1", "path": "semantics/invariants.yaml"},
        {"id": "l9.source/contracts@1", "path": "semantics/contracts.yaml"},
    ]
}
BINDING = {"input": {"authority": {"projection_profile_ref": PROFILE}}}


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def write(root: Path, rel: str, doc: Any) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(doc, sort_keys=False))


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def digest_at(root: Path, revision: str, rel: str) -> str:
    raw = subprocess.run(
        ["git", "-C", str(root), "show", f"{revision}:{rel}"], check=True, capture_output=True
    ).stdout
    return "sha256:" + hashlib.sha256(raw).hexdigest()


@pytest.fixture
def authority(tmp_path: Path) -> tuple[Path, str]:
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    write(root, "semantics/canonical_sources.yaml", REGISTRY)
    write(root, "semantics/projection_profiles.yaml", PROFILES)
    write(root, "semantics/invariants.yaml", INVARIANTS)
    write(root, "semantics/contracts.yaml", CONTRACTS)
    dest = root / verifier.SELECTOR_EVALUATOR_PATH
    dest.parent.mkdir(parents=True)
    dest.write_bytes(EVALUATOR.read_bytes())
    return root, commit(root, "fixture law")


def lock_for(root: Path, revision: str, classes: list[str]) -> dict[str, Any]:
    return {
        "authority": {"revision": revision},
        "components": [
            {
                "source_class": cls,
                "source_ref": f"l9.source/{cls}@1",
                "source_digest": digest_at(root, revision, f"semantics/{cls}.yaml"),
            }
            for cls in classes
        ],
    }


def edit_invariant(root: Path, entry_id: str, statement: str) -> str:
    doc = yaml.safe_load((root / "semantics/invariants.yaml").read_text())
    for entry in doc["invariants"]:
        if entry["id"] == entry_id:
            entry["statement"] = statement
    write(root, "semantics/invariants.yaml", doc)
    return commit(root, f"edit {entry_id}")


def test_unchanged_source_is_reused_with_basis_unchanged_source(authority) -> None:
    root, lock_rev = authority
    lock = lock_for(root, lock_rev, ["invariants"])
    write(root, "semantics/contracts.yaml", {"contracts": [{"id": "l9.contract/one@1"}]})
    pin = commit(root, "unrelated source moves")
    part = verifier.selection_partition(root, pin, lock, BINDING)
    assert part["affected"] == []
    assert part["reused"] == [
        {
            "source_class": "invariants",
            "source_ref": "l9.source/invariants@1",
            "basis": "unchanged_source",
        }
    ]
    assert (part["lock_revision"], part["pin_revision"], part["components"]) == (lock_rev, pin, 1)


def test_changed_selected_entry_is_affected_and_named(authority) -> None:
    root, lock_rev = authority
    lock = lock_for(root, lock_rev, ["invariants"])
    pin = edit_invariant(root, "L9-A-001", "first, amended")
    part = verifier.selection_partition(root, pin, lock, BINDING)
    assert part["reused"] == []
    [hit] = part["affected"]
    assert hit["source_class"] == "invariants"
    assert (hit["status"], hit["reason"], hit["basis"]) == (
        "STALE",
        "SOURCE_DIGEST_NOT_CURRENT",
        "selection",
    )
    assert hit["changed_entry_ids"] == ["L9-A-001"]
    assert any("L9-A-001" in line for line in hit["changes"])


def test_change_outside_the_selectors_is_reused_with_basis_selection(authority) -> None:
    root, lock_rev = authority
    lock = lock_for(root, lock_rev, ["invariants"])
    pin = edit_invariant(root, "L9-B-001", "second, amended")
    part = verifier.selection_partition(root, pin, lock, BINDING)
    assert part["affected"] == []
    assert [(c["source_class"], c["basis"]) for c in part["reused"]] == [
        ("invariants", "selection")
    ]


def test_a_stale_first_component_does_not_hide_the_second(authority) -> None:
    root, lock_rev = authority
    lock = lock_for(root, lock_rev, ["invariants", "contracts"])
    pin = edit_invariant(root, "L9-A-001", "first, amended")
    # The existing whole-binding check still stops at the first stale component...
    with pytest.raises(verifier.Outcome) as caught:
        for component in lock["components"]:
            verifier.selection_currency(
                root,
                lock_revision=lock_rev,
                pin_revision=pin,
                profile_ref=PROFILE,
                source_class=component["source_class"],
                source_ref=component["source_ref"],
                pinned_source_digest=component["source_digest"],
            )
    assert caught.value.detail["source_class"] == "invariants"
    # ...the partition reports both components.
    part = verifier.selection_partition(root, pin, lock, BINDING)
    assert part["components"] == 2
    assert [(c["source_class"], c["changed_entry_ids"]) for c in part["affected"]] == [
        ("invariants", ["L9-A-001"])
    ]
    assert [(c["source_class"], c["basis"]) for c in part["reused"]] == [
        ("contracts", "unchanged_source")
    ]


def test_two_stale_components_are_both_affected(authority) -> None:
    root, lock_rev = authority
    lock = lock_for(root, lock_rev, ["invariants", "contracts"])
    edit_invariant(root, "L9-A-001", "first, amended")
    moved = {"contracts": [{"id": "l9.contract/one@1", "purpose": "1"}]}
    write(root, "semantics/contracts.yaml", moved)
    pin = commit(root, "contract moves")
    part = verifier.selection_partition(root, pin, lock, BINDING)
    assert part["reused"] == []
    assert [(c["source_class"], c["changed_entry_ids"]) for c in part["affected"]] == [
        ("invariants", ["L9-A-001"]),
        ("contracts", ["l9.contract/one@1"]),
    ]


def test_an_id_less_selection_change_names_no_entry(authority) -> None:
    # A selection with no id-bearing record changes: `_describe_change` emits its fallback
    # line, which must not be read as an entry called "content" (PR #1511 review).
    root, _ = authority
    profiles = yaml.safe_load((root / "semantics/projection_profiles.yaml").read_text())
    profiles["projection_profiles"][0]["sources"]["notes"] = {"selectors": ["$.notes"]}
    write(root, "semantics/projection_profiles.yaml", profiles)
    registry = yaml.safe_load((root / "semantics/canonical_sources.yaml").read_text())
    registry["sources"].append({"id": "l9.source/notes@1", "path": "semantics/notes.yaml"})
    write(root, "semantics/canonical_sources.yaml", registry)
    write(root, "semantics/notes.yaml", {"notes": {"rules": ["a", "b"]}})
    lock_rev = commit(root, "id-less source")
    lock = lock_for(root, lock_rev, ["notes"])
    write(root, "semantics/notes.yaml", {"notes": {"rules": ["a", "c"]}})
    pin = commit(root, "id-less change")
    part = verifier.selection_partition(root, pin, lock, BINDING)
    [hit] = part["affected"]
    assert (hit["source_class"], hit["reason"]) == ("notes", "SOURCE_DIGEST_NOT_CURRENT")
    assert hit["changes"] == ["content changed under $.notes"]
    assert hit["changed_entry_ids"] == []
