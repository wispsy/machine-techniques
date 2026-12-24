"""Portable program vectors checked against the public compiler and execution API."""

import asyncio
import copy
import json
import math
import unittest
from dataclasses import dataclass, replace
from pathlib import Path
from unittest.mock import patch

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog
from jsonschema import Draft202012Validator, ValidationError

from machine_techniques import (
    CatalogIdentity,
    CommandError,
    Entity,
    ReferenceContext,
    ReferenceSlot,
    Technique,
    TechniqueCatalog,
)
from machine_techniques.techniques import builtin_catalog, uppercase

_SPEC = Path(__file__).resolve().parents[1] / "specification"
_SCHEMA = json.loads((_SPEC / "portable-program-v1.schema.json").read_bytes())
_VALIDATOR = Draft202012Validator(_SCHEMA)
_MAX_INTEGER = 2**53 - 1
_MAX_BYTES = 1024 * 1024
_COMPOSITION = {"id": "example.word-search", "version": "1"}
_DOCUMENTS = {"id": "example.document-heading", "version": "2"}
_PAYLOAD = "REVIEW FIXTURE CONTENT"
_SCALAR_TYPES = {
    str: "string", int: "integer", float: "number", bool: "boolean", type(None): "null",
}


@dataclass(frozen=True)
class ReferenceBinding:
    space: str
    context: ReferenceContext
    revisions: dict[tuple[str, str], str]


def _examples(name):
    return (_SPEC / "examples" / f"{name}.json").read_bytes()


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False)


def _distinct_keys(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("duplicate keys")
    return values


def _check_json_values(value, depth=0):
    if isinstance(value, (list, dict)):
        if depth >= 64:
            raise ValueError("document nesting")
        items = value.values() if isinstance(value, dict) else value
        if isinstance(value, dict):
            for key in value:
                key.encode("utf-8")
        for item in items:
            _check_json_values(item, depth + 1)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif type(value) is int and abs(value) > _MAX_INTEGER:
        raise ValueError("unsafe integer")
    elif type(value) is float and not math.isfinite(value):
        raise ValueError("nonfinite JSON number")


def _read(data):
    if len(data) > _MAX_BYTES:
        raise ValueError("document size")
    record = json.loads(data.decode("utf-8"), object_pairs_hook=_distinct_keys)
    _check_json_values(record)
    _VALIDATOR.validate(record)
    return record


def _scalar(value):
    _check_json_values(value)
    return {"type": _SCALAR_TYPES[type(value)], "value": repr(value) if type(value) is float else value}


def _scalars(steps):
    for step in steps:
        if step["kind"] == "if":
            yield step["test"]["equals"]
            yield from _scalars(step["then"])
            yield from _scalars(step["else"])
        else:
            for argument in step["arguments"].values():
                if "literal" in argument:
                    yield argument["literal"]


def _workflow_identity(workflow):
    normalized = copy.deepcopy(workflow)
    for scalar in _scalars(normalized["steps"]):
        if scalar["type"] == "number":
            number = float(scalar["value"])
            if not math.isfinite(number):
                raise ValueError("nonfinite workflow number")
            scalar["value"] = repr(number)
        elif scalar["type"] == "integer" and type(scalar["value"]) is not int:
            raise ValueError("expected a JSON integer token")
    return _json(normalized)


def _project(catalog, plan, reference_binding=None):
    """Project public preview data for the conformance oracle."""
    snapshots = {}
    outputs = {}
    reference_space = None

    def argument(value, entity):
        nonlocal reference_space
        if entity is not None:
            kind, entity_id = entity["kind"], entity["entity_id"]
            if reference_binding is None or (kind, entity_id) not in reference_binding.revisions:
                raise ValueError("missing entity revision")
            reference_space = reference_binding.space
            return {
                "entity": {"kind": kind, "id": entity_id,
                           "version": reference_binding.revisions[kind, entity_id]}
            }
        return value if isinstance(value, dict) else {"literal": _scalar(value)}

    def steps(statements, *, export=False):
        for statement in statements:
            if "if" in statement:
                condition = statement["if"]
                yield {
                    "kind": "if",
                    "test": {"result": condition["result"], "equals": _scalar(condition["equals"])},
                    "then": list(steps(statement["then"])),
                    "else": list(steps(statement["else"])),
                }
                continue
            technique, result = statement["technique"], statement["result"]
            if export and result is not None:
                outputs[result] = statement["result_types"]
            contract = catalog.contract(technique)
            snapshots[technique] = {
                "technique": contract["technique"], "capability": contract["capability"],
                "effects": statement["effects"], "annotations": statement["annotations"],
            }
            entities = {item["argument"]: item for item in statement["references"]}
            yield {
                "kind": "call", "technique": technique, "result": result,
                "arguments": {
                    name: argument(value, entities.get(name))
                    for name, value in statement["arguments"].items()
                },
            }

    workflow = {"steps": list(steps(plan.to_dict()["statements"], export=True)), "outputs": outputs}
    return {
        "catalog": catalog.contract(min(snapshots))["catalog"],
        "reference_space": reference_space,
        "contracts": [snapshots[technique] for technique in sorted(snapshots)],
        "workflow": workflow,
    }


def _verify(data, catalog, program, references=None):
    record = _read(data)
    if record["program"] != program:
        raise ValueError("requested program identity")
    context = references.context if references else None
    plan = catalog.compile_program(record["source"], context=context)
    projected = _project(catalog, plan, references)
    for field in ("catalog", "reference_space", "contracts"):
        if _json(record[field]) != _json(projected[field]):
            raise ValueError(f"stale {field}")
    if _workflow_identity(record["workflow"]) != _workflow_identity(projected["workflow"]):
        raise ValueError("stale workflow")
    return plan


def _document_catalog():
    moves = Moves()
    moves.learn(uppercase, namespace="text")
    return TechniqueCatalog(
        CapabilityCatalog(moves, ["text.uppercase"]),
        [Technique(
            "document.uppercase", "text.uppercase", "Uppercase document text.",
            "Uppercase document {text}.", reference_slots=(ReferenceSlot("text", "document"),),
            version="1", effects=("pure",),
        )],
        identity=CatalogIdentity("example.document-catalog", "1"),
        capability_versions={"text.uppercase": "1"},
    )


def _document_binding(*, space="example.editor", focus="draft", draft_revision="7", include_margin=True):
    entities = (
        Entity("draft", "document", "Draft", _PAYLOAD),
        Entity("notes", "document", "Notes", _PAYLOAD, ("margin draft",)),
    )
    revisions = {("document", "draft"): draft_revision}
    if include_margin:
        revisions["document", "notes"] = "5"
    return ReferenceBinding(space, ReferenceContext(entities, focus=(focus,)), revisions)


class PortableSpecificationTests(unittest.TestCase):
    def test_schema_and_reviewed_workflow_match_the_current_compiler(self):
        Draft202012Validator.check_schema(_SCHEMA)
        catalog = builtin_catalog()
        data = _examples("word-search")
        record = _read(data)
        with patch.object(CapabilityCatalog, "invoke", side_effect=AssertionError("Unexpected dispatch")):
            plan = _verify(data, catalog, _COMPOSITION)
            with self.assertRaisesRegex(CommandError, "denied"):
                asyncio.run(catalog.execute_program(plan, authorize=lambda _: False))
        self.assertEqual(record["workflow"]["outputs"], {"words": ["integer"]})
        self.assertEqual(asyncio.run(catalog.execute_program(plan, authorize=lambda _: True)), {"words": 2})

    def test_rejects_stale_program_catalog_contracts_and_unselected_branch_drift(self):
        catalog = builtin_catalog()
        original = _read(_examples("word-search"))
        for field, message in (("program", "requested program"), ("catalog", "stale catalog")):
            record = copy.deepcopy(original)
            record[field]["version"] = "different"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                _verify(_json(record).encode(), catalog, _COMPOSITION)
        for mode in ("revision", "schema", "annotation", "order", "extra"):
            record = copy.deepcopy(original)
            contracts = record["contracts"]
            if mode == "revision":
                contracts[0]["capability"]["version"] = "different"
            elif mode == "schema":
                contracts[0]["capability"]["output_schema"] = {"type": "string"}
            elif mode == "annotation":
                contracts[0]["annotations"]["read_only"] = False
            elif mode == "order":
                contracts.reverse()
            else:
                unexpected = copy.deepcopy(contracts[0])
                unexpected["technique"]["id"] = "extra.call"
                contracts.append(unexpected)
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "stale contracts"):
                _verify(_json(record).encode(), catalog, _COMPOSITION)
        record = copy.deepcopy(original)
        record["workflow"]["steps"][1]["else"][0]["arguments"]["text"]["literal"]["value"] = "changed"
        with self.assertRaisesRegex(ValueError, "stale workflow"):
            _verify(_json(record).encode(), catalog, _COMPOSITION)

    def test_references_pin_scope_revision_and_entity_even_for_equal_payloads(self):
        data = _examples("document-heading")
        self.assertNotIn(_PAYLOAD.encode(), data)
        catalog = _document_catalog()
        binding = _document_binding()
        plan = _verify(data, catalog, _DOCUMENTS, binding)
        self.assertEqual(
            asyncio.run(catalog.execute_program(plan, context=binding.context, authorize=lambda _: True)),
            {"heading": _PAYLOAD},
        )
        cases = (
            (_document_binding(space="example.other"), "stale reference_space"),
            (_document_binding(draft_revision="8"), "stale workflow"),
            (_document_binding(focus="notes"), "stale workflow"),
            (_document_binding(include_margin=False), "missing entity revision"),
        )
        for current, message in cases:
            with self.subTest(current=current), self.assertRaisesRegex(ValueError, message):
                _verify(data, catalog, _DOCUMENTS, current)

    def test_compatibility_ignores_object_order_comments_and_display_names(self):
        record = _read(_examples("word-search"))
        record["source"] = "# Run the reviewed workflow\n" + record["source"]
        reordered = dict(reversed(tuple(record.items())))
        _verify(json.dumps(reordered).encode(), builtin_catalog(), _COMPOSITION)

        references = _document_binding()
        draft, notes = references.context.entities
        renamed = replace(
            references,
            context=ReferenceContext((replace(draft, name="New title"), notes), focus=(draft.id,)),
        )
        _verify(_examples("document-heading"), _document_catalog(), _DOCUMENTS, renamed)

    def test_decimal_number_tags_preserve_type_and_signed_zero(self):
        catalog = builtin_catalog()
        record = _read(_examples("word-search"))
        condition = record["workflow"]["steps"][1]["test"]
        condition["equals"] = {"type": "number", "value": "2.00"}
        _verify(_json(record).encode(), catalog, _COMPOSITION)
        condition["equals"] = {"type": "integer", "value": 2}
        with self.assertRaisesRegex(ValueError, "stale workflow"):
            _verify(_json(record).encode(), catalog, _COMPOSITION)
        condition["equals"] = {"type": "integer", "value": 2.0}
        with self.assertRaisesRegex(ValueError, "integer token"):
            _verify(_json(record).encode(), catalog, _COMPOSITION)
        condition["equals"] = {"type": "number", "value": "1e309"}
        with self.assertRaisesRegex(ValueError, "nonfinite workflow"):
            _verify(_json(record).encode(), catalog, _COMPOSITION)
        record["source"] = record["source"].replace("2.0:", "-0.0:")
        condition["equals"] = {"type": "number", "value": "-0.0"}
        _verify(_json(record).encode(), catalog, _COMPOSITION)
        condition["equals"]["value"] = "0.0"
        with self.assertRaisesRegex(ValueError, "stale workflow"):
            _verify(_json(record).encode(), catalog, _COMPOSITION)

    def test_wire_limits_and_closed_shapes(self):
        invalid_json = (
            b'{"key":1,"key":2}', b'{"value":NaN}', b'{"value":1e309}',
            b'{"value":9007199254740992}', b'{"value":"\\ud800"}',
            b'\xef\xbb\xbf{}', b"[" * 65 + b"]" * 65, b" " * (_MAX_BYTES + 1),
        )
        for data in invalid_json:
            with self.subTest(prefix=data[:80]), self.assertRaises(ValueError):
                _read(data)
        for field, value in (("format", "unknown"), ("language", "mt/v2"), ("authorization", True)):
            record = _read(_examples("word-search"))
            record[field] = value
            with self.subTest(field=field), self.assertRaises(ValidationError):
                _read(_json(record).encode())
