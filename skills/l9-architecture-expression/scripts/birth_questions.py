"""Turn what a birth still needs into questions, each for whoever can decide it.

The compiler writes ``birth-requirements.json`` and, with ``--birth-ready``, refuses a product that
is not complete for its birth. Nobody told the author about those needs, so they arrive after
everything else is done. Here each becomes one question with the compiler's own words beside it.

A question never carries an answer, a default or an example value. What the pack already declares
the compiler does not ask for, so it is not asked here either.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

TOPOLOGY, REPOSITORY = "product-topology.yaml", "repository-spec.yaml"
# The sections whose questions belong in the ProductTopology. Its schema also has `deployment`, and it is
# left out: the compiler reads that block (l9.node-deployment/v1) from the RepositorySpec only.
IN_TOPOLOGY = frozenset(
    "adapters admission architecture bindings boundary build capabilities communication "
    "compatibility configuration conformance consumption contracts distribution effects "
    "failure governance identity interfaces lifecycle observability operations ports product "
    "provenance providers purpose receipts recovery relationships requirements runtime security "
    "state technology unknowns".split()
)
# The compiler's sentence states what is missing. For these its author also gets a plain question.
WORDED = {
    "commands.validate": "Which command validates this repository?",
    "distribution.artifact_forms": "In which forms is this product distributed?",
    "mission.summary": "What is this repository for, in one sentence?",
    "repository.birth_class": "As which class of repository is this product born?",
    "projection_compilation.outputs": "Which outputs are compiled for this repository? If none is, "
    "it must not say that they are declared.",
    "conformance.profile_refs": "Which admitted fixture profile proves each required class?",
    "packaging.dependency_lock": "Is the lock file that the compiler names beside the "
    "RepositorySpec? A tool writes it, and no decision is missing.",
    "conformance.final_conformance_required": "Must this product pass a final conformance proof?",
}
# No product decides these: the need is recorded with the owner RC-6 names.
OTHER_OWNER = {"repository.role": "foundation"}
# A strict closure this compiler does not have for the kind is no question to anybody's product.
NOT_DEFINED = "birth_ready_not_defined_for_product_kind"


def open_questions(birth: dict[str, Any]) -> dict[str, Any]:
    """The open needs of one product, from the requirements and the refusals the compiler gave."""
    requirements = birth.get("requirements") or {}
    refused = [r for r in birth.get("refusals") or [] if isinstance(r, dict)]
    asked: dict[str, dict[str, Any]] = {}
    follows, undefined = [], []
    for need in [*stated(requirements), *refused]:
        code, field = str(need.get("code") or ""), str(need.get("field") or "")
        if code == NOT_DEFINED:
            undefined.append(said(need))
        elif code and not code.endswith((".unknown", "unresolved")):
            # An artifact or an entrypoint that is absent because a question above is open.
            follows.append({"field": field, "compiler_says": said(need)})
        else:
            question = asked.setdefault(field, question_for(field))
            if said(need) not in question["compiler_says"]:
                question["compiler_says"].append(said(need))
            if need.get("blocks") and need["blocks"] not in question["needed_for"]:
                question["needed_for"].append(need["blocks"])
    found: dict[str, Any] = {
        "asked": True,
        "questions": [asked[field] for field in sorted(asked)],
        "follows_from_them": follows,
    }
    if undefined:
        found["no_strict_birth_for_this_kind"] = undefined
    if birth.get("not_answered"):
        found["not_answered"] = birth["not_answered"]
    return found


def stated(requirements: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Needs that ``birth-requirements.json`` itself leaves open, strict or not."""
    birth_class = requirements.get("birth_class") or {}
    if birth_class.get("unknown"):
        yield birth_class["unknown"]
    conformance = requirements.get("conformance") or {}
    for candidate in conformance.get("admission_candidates") or []:
        if candidate.get("unknown"):
            yield {**candidate["unknown"], "field": "conformance.profile_refs"}
    yield from (conformance.get("birth_package") or {}).get("unknowns") or []


def question_for(field: str) -> dict[str, Any]:
    section = field.partition(".")[0].partition("[")[0]
    return {
        "field": field,
        "artifact": TOPOLOGY if section in IN_TOPOLOGY else REPOSITORY,
        "pointer": "/" + field.replace(".", "/"),
        "question": WORDED.get(field) or f"What is decided for {field}?",
        "for": OTHER_OWNER.get(field, "architecture"),
        "compiler_says": [],
        "needed_for": [],
    }


def said(need: dict[str, Any]) -> str:
    return str(need.get("detail") or need.get("reason") or "")
