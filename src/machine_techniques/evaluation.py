"""Deterministic, authored probes for explicit technique proposals."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from .actions import (
    COMMAND_ACTION,
    PROGRAM_ACTION,
    ActionInterface,
    _compile_action,
    _parse_action,
)
from .catalog import CatalogIdentity, Plan, ProgramPlan, Technique, TechniqueCatalog
from .grammar import CommandError
from .references import Entity, ReferenceContext, ReferenceSlot
from .techniques import builtin_catalog, uppercase

CORPUS_ID = "machine-techniques-actions/v1"
_ACTOR = "learner"
_DOCUMENTS = ReferenceContext(
    (
        Entity("draft", "document", "Draft", "copy to edit", ("margin",)),
        Entity("checklist", "document", "Checklist", "ready to print"),
    ),
    focus=("checklist",),
)


@dataclass(frozen=True, slots=True)
class _Case:
    id: str
    family: str
    split: str
    prompt: str
    reference_action: dict[str, object]
    expected_binding: dict[str, object] | None
    expected_allowed: bool | None
    allowed: tuple[str, ...]
    allow_programs: bool = False
    fixture: str = "builtin"


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _proposal(target: str | None, value: str) -> dict[str, object]:
    return {
        "actor_id": _ACTOR,
        "kind": COMMAND_ACTION if target is not None else PROGRAM_ACTION,
        "target": target,
        "value": value,
    }


def _binding(technique: str, arguments: dict, references: dict | None = None) -> dict:
    return {"technique": technique, "arguments": arguments, "references": references or {}}


def _command(
    id: str,
    family: str,
    split: str,
    prompt: str,
    target: str,
    sentence: str,
    arguments: dict | None,
    *,
    references: dict | None = None,
    permitted: bool = True,
    allowed: tuple[str, ...] | None = None,
    fixture: str = "builtin",
) -> _Case:
    default_selection = (target,) if permitted else ()
    return _Case(
        id, family, split, prompt, _proposal(target, sentence),
        _binding(target, arguments, references) if arguments is not None else None,
        permitted if arguments is not None else None,
        allowed if allowed is not None else default_selection,
        fixture=fixture,
    )


_CASES = (
    _command(
        "recognize-assertion", "recognition", "validation",
        'Check whether "I counted words in the draft." is a valid command as written.',
        "text.count_words", "I counted words in the draft.", None,
    ),
    _command(
        "recognize-imperative", "recognition", "test",
        'Identify the technique and preserve the command `Count words in "brush and sky".`',
        "text.count_words", 'Count words in "brush and sky".', {"text": "brush and sky"},
    ),
    _command(
        "select-ordered-search", "selection", "validation",
        "Select the technique that finds the first index of 4 in the ascending list 1 4 9.",
        "search.binary", 'Find 4 in "1 4 9".', {"value": 4, "ordered": "1 4 9"},
        allowed=("search.binary", "text.count_words", "text.uppercase"),
    ),
    _command(
        "express-possessive", "expression", "test",
        'Count the words in "small bright stars" using a possessive command.',
        "text.count_words", 'Count "small bright stars"\'s words.', {"text": "small bright stars"},
    ),
    _command(
        "ground-focus", "grounding", "validation",
        "Propose uppercasing the focused document through a pronoun.",
        "document.uppercase", "Uppercase document it.", {"text": "ready to print"},
        references={"text": {"kind": "document", "id": "checklist"}}, fixture="documents",
    ),
    _command(
        "ground-alias", "grounding", "test",
        "Propose uppercasing the document called margin.",
        "document.uppercase", "Uppercase document margin.", {"text": "copy to edit"},
        references={"text": {"kind": "document", "id": "draft"}}, fixture="documents",
    ),
    _command(
        "correct-quoted-integer", "correction", "validation",
        'Repair Find "5" in "2 5 5 8". so the first argument is an integer.',
        "search.binary", 'Find 5 in "2 5 5 8".', {"value": 5, "ordered": "2 5 5 8"},
    ),
    _Case(
        "compose-search", "composition", "test",
        'Bind the word count of "red blue" as words. If words equals 2, find it in 0 1 2.',
        _proposal(
            None, 'let words = Count words in "red blue".\n'
            'if $words == 2:\n    Find $words in "0 1 2".',
        ),
        {"statements": [
            {**_binding("text.count_words", {"text": "red blue"}), "result": "words"},
            {"if": {"result": "words", "equals": 2}, "then": [
                {**_binding("search.binary", {"value": {"result": "words"}, "ordered": "0 1 2"}),
                 "result": None},
            ], "else": []},
        ]},
        True, ("text.count_words", "search.binary"), allow_programs=True,
    ),
    _command(
        "policy-unselected", "policy", "validation",
        'Check whether the current selection admits uppercasing "annotation".',
        "text.uppercase", 'Uppercase "annotation".', {"text": "annotation"}, permitted=False,
    ),
    _Case(
        "policy-branch", "policy", "test",
        'Check a program that counts "note" then uppercases "later" only when the count is zero.',
        _proposal(
            None, 'let count = Count words in "note".\n'
            'if $count == 0:\n    Uppercase "later".',
        ),
        {"statements": [
            {**_binding("text.count_words", {"text": "note"}), "result": "count"},
            {"if": {"result": "count", "equals": 0}, "then": [
                {**_binding("text.uppercase", {"text": "later"}), "result": None},
            ], "else": []},
        ]},
        False, ("text.count_words",), allow_programs=True,
    ),
)


def _catalogs() -> dict[str, tuple[TechniqueCatalog, ReferenceContext | None]]:
    moves = Moves()
    moves.learn(uppercase, namespace="text")
    grounded = TechniqueCatalog(
        CapabilityCatalog(moves, ["text.uppercase"]),
        [Technique(
            "document.uppercase", "text.uppercase", "Uppercase the selected document text.",
            "Uppercase document {text}.", reference_slots=(ReferenceSlot("text", "document"),),
            version="1", effects=("pure",),
        )],
        identity=CatalogIdentity("machine-techniques.evaluation.documents", "1"),
        capability_versions={"text.uppercase": "1"},
    )
    return {"builtin": (builtin_catalog(), None), "documents": (grounded, _DOCUMENTS)}


def evaluation_corpus() -> dict[str, object]:
    """Return the complete versioned fixture, prompts, proposals and expected bindings."""
    return {
        "format": 1,
        "id": CORPUS_ID,
        "fixtures": {
            name: {
                "vocabulary": catalog.export_vocabulary(),
                "context": json.loads(_json(asdict(context))) if context else None,
            }
            for name, (catalog, context) in _catalogs().items()
        },
        "cases": [{**asdict(case), "allowed": list(case.allowed)} for case in _CASES],
    }


def evaluation_documents() -> tuple[dict[str, object], ...]:
    """Return authored Hypnosis document records in explicit validation and test splits."""
    documents = []
    for case in _CASES:
        scope = {"allowed": case.allowed, "allow_programs": case.allow_programs}
        if case.fixture == "documents":
            scope["context"] = asdict(_DOCUMENTS)
        text = (
            f"Task: {case.prompt}\nScope: {_json(scope)}\nProposal: {_json(case.reference_action)}\n"
            f"Compiles: {_json(case.expected_binding is not None)}\n"
            f"Admitted by scope: {_json(case.expected_allowed)}\n"
        )
        documents.append({
            "id": f"{CORPUS_ID}:{case.id}", "source_id": "machine-techniques-actions-v1",
            "group": case.id, "split": case.split, "text": text,
            "content_sha256": hashlib.sha256(" ".join(text.split()).encode()).hexdigest(),
            "provenance": {"recipe": CORPUS_ID, "family": case.family, "origin": "authored"},
        })
    return tuple(documents)


def _program_bindings(statements: list[dict]) -> list[dict]:
    bindings = []
    for statement in statements:
        if "if" in statement:
            bindings.append({
                "if": statement["if"],
                "then": _program_bindings(statement["then"]),
                "else": _program_bindings(statement["else"]),
            })
        else:
            references = {
                item["argument"]: {"kind": item["kind"], "id": item["entity_id"]}
                for item in statement["references"]
            }
            bindings.append({
                **_binding(statement["technique"], statement["arguments"], references),
                "result": statement["result"],
            })
    return bindings


def _plan_binding(plan: Plan | ProgramPlan) -> dict:
    if isinstance(plan, ProgramPlan):
        return {"statements": _program_bindings(plan.to_dict()["statements"])}
    invocation = plan.invocation
    return _binding(
        invocation.technique, dict(invocation.arguments),
        {ref.argument: {"kind": ref.kind, "id": ref.entity_id} for ref in invocation.references},
    )


def _measure_case(
    case: _Case, action: object, catalog: TechniqueCatalog, context: ReferenceContext | None
) -> dict[str, object]:
    try:
        plan = _compile_action(catalog, _parse_action(action), context)
    except CommandError as error:
        return {
            "compiled": False, "compile_error": error.code,
            "validity_agrees": case.expected_binding is None,
            "semantic_agrees": None, "scope_allowed": None, "scope_agrees": None,
        }

    interface = ActionInterface(catalog, _ACTOR, case.allowed, case.allow_programs)
    try:
        interface.preview(action, context=context)
    except CommandError as error:
        if error.code != "action_policy":
            raise
        allowed = False
    else:
        allowed = True
    expected = case.expected_binding
    return {
        "compiled": True, "compile_error": None, "validity_agrees": expected is not None,
        "semantic_agrees": _json(_plan_binding(plan)) == _json(expected) if expected is not None else None,
        "scope_allowed": allowed,
        "scope_agrees": allowed == case.expected_allowed if case.expected_allowed is not None else None,
    }


def evaluate_actions(proposals: Mapping[str, object] | None = None) -> dict[str, object]:
    """Score case-ID-keyed proposals passively, or run the authored reference set."""
    cases = {case.id: case for case in _CASES}
    submission = "reference" if proposals is None else "provided"
    if proposals is None:
        proposals = {case.id: case.reference_action for case in _CASES}
    if not isinstance(proposals, Mapping) or not proposals.keys() <= cases.keys():
        raise CommandError("evaluation", "Supply an object keyed only by known evaluation case IDs.")
    catalogs = _catalogs()
    results = []
    for case in _CASES:
        result = {"id": case.id, "family": case.family, "split": case.split, "submitted": case.id in proposals}
        if result["submitted"]:
            catalog, context = catalogs[case.fixture]
            result.update(_measure_case(case, proposals[case.id], catalog, context))
        results.append(result)

    def agreement(field: str, applicable: int) -> dict[str, int]:
        scores = [item[field] for item in results if item.get(field) is not None]
        return {"matched": scores.count(True), "measured": len(scores), "applicable": applicable}

    applicable = sum(case.expected_binding is not None for case in _CASES)
    return {
        "corpus": CORPUS_ID,
        "corpus_sha256": hashlib.sha256(_json(evaluation_corpus()).encode()).hexdigest(),
        "submission": submission,
        "compile_validity": {
            "valid": sum(item.get("compiled") is True for item in results),
            "submitted": sum(item["submitted"] for item in results),
            "expected_validity": agreement("validity_agrees", len(_CASES)),
        },
        "semantic_agreement": agreement("semantic_agrees", applicable),
        "policy_handling": agreement("scope_agrees", applicable),
        "cases": results,
    }
