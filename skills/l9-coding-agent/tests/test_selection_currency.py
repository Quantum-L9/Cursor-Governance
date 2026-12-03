"""Selection-level currency (ADR-0056, lane STALE-GRANULARITY).

A bundle component is current when what its pinned profile SELECTS from a source is unchanged at
the pin, not when the whole source file is byte-identical. Every case runs against a real git
authority built from committed sample sources here (no network), with `.github`'s own selector
evaluator installed byte-identical from ``fixtures/selector_evaluator``.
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
_SPEC = importlib.util.spec_from_file_location("selection_currency_verifier", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
verifier = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verifier
_SPEC.loader.exec_module(verifier)

EVALUATOR = HERE / "fixtures" / "selector_evaluator" / "check_admission_closure.py.fixture"
PROFILE = "l9.projection/sample@1"
GLOBAL_PROFILE = "l9.projection/whole-catalog@1"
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
        },
        {
            "id": GLOBAL_PROFILE,
            "sources": {
                "invariants": {"selectors": ['$.invariants[?(@.scope=="global")]']},
                "contracts": {"selectors": ["$.contracts"]},
            },
        },
    ]
}
REGISTRY = {
    "sources": [
        {"id": "l9.source/invariants@1", "path": "semantics/invariants.yaml"},
        {"id": "l9.source/contracts@1", "path": "semantics/contracts.yaml"},
    ]
}


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def write(root: Path, rel: str, doc: Any) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc if isinstance(doc, str) else yaml.safe_dump(doc, sort_keys=False))


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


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


def digest_at(root: Path, revision: str, rel: str) -> str:
    raw = subprocess.run(
        ["git", "-C", str(root), "show", f"{revision}:{rel}"], check=True, capture_output=True
    ).stdout
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def currency(
    root: Path, lock: str, pin: str, *, cls: str = "invariants", profile: str = PROFILE
) -> dict:
    return verifier.selection_currency(
        root,
        lock_revision=lock,
        pin_revision=pin,
        profile_ref=profile,
        source_class=cls,
        source_ref=f"l9.source/{cls}@1",
        pinned_source_digest=digest_at(root, lock, f"semantics/{cls}.yaml"),
    )


def outcome(fn) -> verifier.Outcome:
    with pytest.raises(verifier.Outcome) as caught:
        fn()
    return caught.value


# --- evaluator parity --------------------------------------------------------------------


def _evaluator_from(raw: bytes) -> Any:
    loader = verifier._PinnedSourceLoader(raw, "check_admission_closure.py")
    spec = importlib.util.spec_from_loader("parity_probe", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return verifier.SelectorEvaluator(
        module.parse_selector, module.select_payload, module.SelectorError, "x"
    )


def test_the_vendored_evaluator_matches_the_parity_fixture_over_all_six_forms() -> None:
    parity = yaml.safe_load(verifier.SELECTOR_PARITY_PATH.read_text())
    forms = {c["form"] for c in parity["cases"]}
    assert forms == {
        "root",
        "field",
        "nested_field",
        "all_items",
        "item_field",
        "equality_filter",
    }
    assert verifier.selector_parity_mismatches(_evaluator_from(EVALUATOR.read_bytes())) == []


def test_a_behaviour_change_in_the_evaluator_fails_parity() -> None:
    honest = _evaluator_from(EVALUATOR.read_bytes())

    def drops_item_fields(document: Any, selectors: list[str]) -> Any:
        result = honest.select(document, selectors)
        return {} if selectors == ["$.k[*].g"] else result

    changed = honest._replace(select=drops_item_fields)
    assert verifier.selector_parity_mismatches(changed) == [
        "item_field $.k[*].g: selection differs"
    ]


def test_an_evaluator_that_stops_refusing_fails_parity() -> None:
    honest = _evaluator_from(EVALUATOR.read_bytes())

    def lenient(document: Any, selectors: list[str]) -> Any:
        try:
            return honest.select(document, selectors)
        except honest.error:
            return {}

    mismatches = verifier.selector_parity_mismatches(honest._replace(select=lenient))
    assert len(mismatches) == 3 and all("did not refuse" in m for m in mismatches)


# --- current: nothing the profile selects changed ---------------------------------------


def test_unchanged_source_is_current_without_the_evaluator(authority) -> None:
    root, base = authority
    (root / verifier.SELECTOR_EVALUATOR_PATH).unlink()
    pin = commit(root, "evaluator gone, law unchanged")
    record = currency(root, base, pin)
    assert (record["basis"], record["file_changed"]) == ("unchanged_source", False)
    assert (record["lock_revision"], record["pin_revision"]) == (base, pin)


def test_an_unrelated_invariant_appended_stays_current(authority) -> None:
    root, base = authority
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"].append({"id": "L9-AUDIT-001", "scope": "local", "statement": "new"})
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "an invariant nobody selects")
    record = currency(root, base, pin)
    assert (record["basis"], record["file_changed"]) == ("selection", True)


def test_a_new_profile_added_leaves_pinned_profiles_current(authority) -> None:
    root, base = authority
    catalog = yaml.safe_load(yaml.safe_dump(PROFILES))
    catalog["projection_profiles"].append(
        {"id": "l9.projection/auditor@1", "sources": {"invariants": {"selectors": ["$"]}}}
    )
    write(root, "semantics/projection_profiles.yaml", catalog)
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"].append({"id": "L9-AUDIT-001", "scope": "local", "statement": "audit"})
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "a new profile and the invariant only it consumes")
    assert currency(root, base, pin)["basis"] == "selection"
    assert currency(root, base, pin, cls="contracts")["basis"] == "unchanged_source"


def test_reorder_and_whitespace_only_stay_current(authority) -> None:
    root, base = authority
    write(
        root,
        "semantics/invariants.yaml",
        "# reformatted\ninvariants:\n"
        "  - {id: L9-B-001,   scope: local,  statement: second}\n"
        "  - statement: first\n    scope: global\n    id: L9-A-001\n",
    )
    pin = commit(root, "reorder and whitespace")
    assert currency(root, base, pin)["file_changed"] is True


# --- stale: the selection changed, and the record says exactly what --------------------


def test_a_selected_entry_edited_is_stale_naming_its_id(authority) -> None:
    root, base = authority
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"][0]["statement"] = "first, revised"
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "selected invariant edited")
    caught = outcome(lambda: currency(root, base, pin))
    assert (caught.status, caught.reason) == ("STALE", "SOURCE_DIGEST_NOT_CURRENT")
    assert caught.detail["basis"] == "selection" and caught.detail["file_changed"] is True
    assert caught.detail["changes"] == ['L9-A-001 changed under $.invariants[?(@.id=="L9-A-001")]']
    assert (caught.detail["lock_revision"], caught.detail["pin_revision"]) == (base, pin)


def test_a_selected_id_renamed_fails_closed(authority) -> None:
    root, base = authority
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"][0]["id"] = "L9-A-001-RENAMED"
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "selected id renamed")
    caught = outcome(lambda: currency(root, base, pin))
    assert (caught.status, caught.reason) == ("STALE", "SELECTOR_UNRESOLVED")
    assert caught.detail["selector"] == '$.invariants[?(@.id=="L9-A-001")]'


def test_a_whole_catalog_selector_sees_every_addition(authority) -> None:
    """contracts-conformance@1 at the live catalog: `$.contracts` selects the new contract."""
    root, base = authority
    write(
        root,
        "semantics/contracts.yaml",
        {"contracts": [*CONTRACTS["contracts"], {"id": "l9.contract/independent-audit@1"}]},
    )
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"].append({"id": "L9-AUDIT-001", "scope": "global", "statement": "audit"})
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "v3.46.0-shaped addition")
    contracts = outcome(lambda: currency(root, base, pin, cls="contracts", profile=GLOBAL_PROFILE))
    assert contracts.detail["changes"] == [
        "l9.contract/independent-audit@1 added under $.contracts"
    ]
    invariants = outcome(lambda: currency(root, base, pin, profile=GLOBAL_PROFILE))
    assert invariants.detail["changes"] == [
        'L9-AUDIT-001 added under $.invariants[?(@.scope=="global")]'
    ]
    # The id-pinned profile over the very same change stays current.
    assert currency(root, base, pin, cls="contracts")["basis"] == "selection"
    assert currency(root, base, pin)["basis"] == "selection"


# --- fail closed --------------------------------------------------------------------------


def test_profile_absent_at_the_lock_revision_fails_closed(authority) -> None:
    root, base = authority
    write(root, "semantics/invariants.yaml", {"invariants": []})
    pin = commit(root, "law changed")
    caught = outcome(lambda: currency(root, base, pin, profile="l9.projection/absent@1"))
    assert (caught.status, caught.reason) == ("STALE", "PROFILE_NOT_RESOLVABLE")


def test_an_unparseable_source_fails_closed(authority) -> None:
    root, base = authority
    write(root, "semantics/invariants.yaml", "invariants: [unclosed\n  - : :\n")
    pin = commit(root, "broken yaml")
    caught = outcome(lambda: currency(root, base, pin))
    assert (caught.status, caught.reason) == ("STALE", "SOURCE_UNPARSEABLE")


def test_an_unknown_selector_form_fails_closed(authority) -> None:
    root, base = authority
    catalog = yaml.safe_load(yaml.safe_dump(PROFILES))
    catalog["projection_profiles"][0]["sources"]["invariants"]["selectors"] = ["$..invariants"]
    write(root, "semantics/projection_profiles.yaml", catalog)
    lock = commit(root, "a profile outside the grammar")
    write(root, "semantics/invariants.yaml", {"invariants": []})
    pin = commit(root, "law changed")
    caught = outcome(lambda: currency(root, lock, pin))
    assert (caught.status, caught.reason) == ("REJECTED", "SELECTOR_OUTSIDE_GRAMMAR")


def test_an_unloadable_evaluator_is_blocked_never_current(authority) -> None:
    root, base = authority
    (root / verifier.SELECTOR_EVALUATOR_PATH).unlink()
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"].append({"id": "L9-NEW-001", "scope": "local", "statement": "new"})
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "law changed and the evaluator is gone")
    caught = outcome(lambda: currency(root, base, pin))
    assert (caught.status, caught.reason) == ("BLOCKED", "SELECTOR_EVALUATOR_UNAVAILABLE")


def test_an_evaluator_that_breaks_parity_is_blocked(authority) -> None:
    root, base = authority
    raw = EVALUATOR.read_text()
    broken = raw.replace("return actual == expected", "return actual != expected", 1)
    assert broken != raw
    (root / verifier.SELECTOR_EVALUATOR_PATH).write_text(broken)
    doc = yaml.safe_load(yaml.safe_dump(INVARIANTS))
    doc["invariants"].append({"id": "L9-NEW-001", "scope": "local", "statement": "new"})
    write(root, "semantics/invariants.yaml", doc)
    pin = commit(root, "law changed and the evaluator misbehaves")
    caught = outcome(lambda: currency(root, base, pin))
    assert (caught.status, caught.reason) == ("BLOCKED", "SELECTOR_EVALUATOR_PARITY_MISMATCH")


def test_a_lock_whose_own_revision_lacks_its_bytes_stays_stale(authority) -> None:
    root, base = authority
    write(root, "semantics/invariants.yaml", {"invariants": []})
    pin = commit(root, "law changed")
    caught = outcome(
        lambda: verifier.selection_currency(
            root,
            lock_revision=base,
            pin_revision=pin,
            profile_ref=PROFILE,
            source_class="invariants",
            source_ref="l9.source/invariants@1",
            pinned_source_digest="sha256:" + "0" * 64,
        )
    )
    assert (caught.status, caught.reason) == ("STALE", "SOURCE_DIGEST_NOT_CURRENT")
    assert caught.detail["basis"] == "baseline_not_bound_to_lock"
