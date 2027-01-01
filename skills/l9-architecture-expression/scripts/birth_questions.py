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
# For a service the compiler prints its own list of requirements, and repeats it in its refusals. Under
# the same name another kind can get a mere ``true``, so the list is known by its schema.
SERVICE_LIST = "l9.semantic-compiler.service-requirements/"
OF_A_SERVICE = ("service_requirement_", "service_birth_requirement_")
# What a build makes. It is absent because something above is open, and no declaration supplies it.
MADE_BY_A_BUILD = {"product-build", "package-build", "unresolved", "packaging"}
MADE_FOR_THE_BIRTH = {"package.birth_artifact", "package.distribution", "product.manifest"}


def open_questions(birth: dict[str, Any]) -> dict[str, Any]:
    """The open needs of one product, from the requirements and the refusals the compiler gave."""
    requirements = birth.get("requirements") or {}
    refused = [r for r in birth.get("refusals") or [] if isinstance(r, dict)]
    listing = birth.get("service")
    service: dict[str, Any] = listing if isinstance(listing, dict) else {}
    if not str(service.get("schema")).startswith(SERVICE_LIST):
        service = {}
    asked: dict[str, dict[str, Any]] = {}
    follows: list[dict[str, Any]] = []
    undefined = []
    for need in [*stated(requirements), *refused]:
        code, field = str(need.get("code") or ""), str(need.get("field") or "")
        if service and code.startswith(OF_A_SERVICE):
            continue  # its list says the same, with the requirement and the owner of each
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
    listed = of_a_service(service, asked, follows) if service else {}
    found: dict[str, Any] = {
        "asked": True,
        "questions": [asked[field] for field in sorted(asked)],
        "follows_from_them": follows,
        **listed,
    }
    if undefined:
        found["no_strict_birth_for_this_kind"] = undefined
    if birth.get("not_answered"):
        found["not_answered"] = birth["not_answered"]
    return found


def of_a_service(
    service: dict[str, Any], asked: dict[str, dict[str, Any]], follows: list[dict[str, Any]]
) -> dict[str, Any]:
    """Sort the compiler's list for a service: a declaration that is missing is a question by its
    field, what no field settles keeps the compiler's own question and the owner it names, and what
    a build would show follows. What is fulfilled is only counted."""
    counts = {"fulfilled": 0, "missing": 0, "not_decidable": 0}
    settled_elsewhere: list[dict[str, Any]] = []
    held: dict[tuple[str, str], dict[str, Any]] = {}
    for group in ("requirements", "birth_requirements_of_this_compiler"):
        for entry in service.get(group) or []:
            name, verdict, owner = entry["requirement"], entry["verdict"], entry.get("owner")
            counts[verdict] = counts.get(verdict, 0) + 1
            fields = str(entry.get("field") or "")
            if verdict == "fulfilled":
                continue
            if verdict != "missing" or name == "package.unresolved_realization":
                question = entry.get("question") or f"{fields}: {said(entry)}"
                row = {"requirement": name, "question": question, "for": owner}
                settled_elsewhere.append(row)
            elif name in MADE_FOR_THE_BIRTH or made_by_a_build(fields):
                key = (fields, said(entry))
                if key not in held:
                    held[key] = {"field": fields, "compiler_says": key[1], "needed_for": []}
                    follows.append(held[key])
                held[key]["needed_for"].append(name)
            else:
                for field in fields.split(", "):
                    question = asked.setdefault(field, question_for(field))
                    if group == "requirements" and field.startswith("deployment."):
                        question["artifact"] = TOPOLOGY  # the rules of a service read it there
                    if owner not in (None, "the product"):
                        question["for"] = OTHER_OWNER.get(field, owner)
                    if said(entry) not in question["compiler_says"]:
                        question["compiler_says"].append(said(entry))
                    if name not in question["needed_for"]:
                        question["needed_for"].append(name)
    return {
        "no_field_settles_them": settled_elsewhere,
        "service_requirements": {
            "counts": counts,
            "not_applicable": service.get("not_applicable") or [],
        },
    }


def made_by_a_build(field: str) -> bool:
    gate = field.startswith(("resolved_manifest_gate.", "resolved_manifest_gate:"))
    return gate or field in MADE_BY_A_BUILD or "/" in field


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
