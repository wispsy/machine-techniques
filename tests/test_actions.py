import asyncio
import json
import unittest

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import (
    COMMAND_ACTION,
    PROGRAM_ACTION,
    ActionInterface,
    CatalogIdentity,
    CommandError,
    Technique,
    TechniqueCatalog,
)
from machine_techniques.techniques import builtin_catalog


def proposal(target, text, *, actor="editor", kind=COMMAND_ACTION):
    return {"actor_id": actor, "kind": kind, "target": target, "value": text}


class VocabularyTests(unittest.TestCase):
    def test_versioned_export_is_stable_and_matches_contracts(self):
        catalog = builtin_catalog()
        first = json.loads(json.dumps(catalog.export_vocabulary()))
        self.assertEqual(first, builtin_catalog().export_vocabulary())
        self.assertEqual(first["format"], 1)
        ids = [item["id"] for item in first["techniques"]]
        self.assertEqual(ids, ["search.binary", "text.count_words", "text.uppercase"])
        for item in first["techniques"]:
            contract = catalog.contract(item["id"])
            self.assertEqual(first["catalog"], contract["catalog"])
            self.assertEqual(item["capability"], contract["capability"])
            self.assertTrue(item["canonical_examples"])
            for example in item["canonical_examples"]:
                plan = catalog.compile(example)
                self.assertEqual(plan.invocation.technique, item["id"])
                self.assertEqual(plan.invocation.canonical, example)
        first["techniques"][0]["capability"]["input_schema"].clear()
        self.assertTrue(catalog.export_vocabulary()["techniques"][0]["capability"]["input_schema"])
        with self.assertRaises(CommandError):
            catalog.export_vocabulary(technique_ids=("missing",))


class ActionTests(unittest.TestCase):
    def test_selected_vocabulary_and_explicit_branches(self):
        catalog = builtin_catalog()
        interface = ActionInterface(catalog, "editor", ("text.count_words",), True)
        self.assertEqual([item["id"] for item in interface.vocabulary()["techniques"]], ["text.count_words"])
        schema = interface.action_schema()
        self.assertEqual(schema["properties"]["actor_id"], {"const": "editor"})
        self.assertEqual(schema["oneOf"][0]["properties"]["target"], {"enum": ["text.count_words"]})
        source = (
            'let words = Count words in "two words".\n'
            'if $words == 2:\n'
            '    Count words in "two words".\n'
            'else:\n'
            '    Uppercase "outside selection".'
        )
        program = proposal(None, source, kind=PROGRAM_ACTION)
        with self.assertRaises(CommandError) as denied:
            interface.preview(program)
        self.assertEqual(denied.exception.code, "action_policy")
        broader = ActionInterface(catalog, "editor", ("text.count_words", "text.uppercase"), True)
        self.assertEqual(broader.preview(program).techniques, {"text.count_words", "text.uppercase"})

    def test_malformed_wrong_actor_and_mismatched_target_are_refused(self):
        interface = ActionInterface(builtin_catalog(), "editor", ("text.uppercase",))
        self.assertEqual(len(interface.action_schema()["oneOf"]), 1)
        cases = (
            ("Uppercase draft.", "action"),
            ({**proposal("text.uppercase", "Uppercase draft."), "answer": 1}, "action"),
            (proposal("text.uppercase", "Uppercase draft.", actor="reader"), "action_policy"),
            (proposal("text.count_words", "Count draft."), "action_policy"),
            (proposal("text.uppercase", "Count draft."), "action_target"),
            (proposal(None, "Uppercase draft.", kind=PROGRAM_ACTION), "action_policy"),
            (proposal("text.uppercase", "x" * 4097), "action"),
        )
        for record, code in cases:
            with self.subTest(code=code), self.assertRaises(CommandError) as rejected:
                interface.preview(record)
            self.assertEqual(rejected.exception.code, code)

    def test_export_and_preview_are_passive_and_execution_requires_authorization(self):
        calls = []

        def record(text: str) -> str:
            calls.append(text)
            return text

        moves = Moves()
        moves.learn(record)
        catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["record"]),
            [Technique(
                "text.record", "record", "Record text.", "Record {text}.",
                forms=("Keep {text}.",), examples=("Keep draft.",), version="1",
            )],
            identity=CatalogIdentity("examples", "1"),
            capability_versions={"record": "1"},
        )
        actions = ActionInterface(catalog, "editor", ("text.record",))
        self.assertEqual(actions.vocabulary()["techniques"][0]["canonical_examples"], ['Record "draft".'])
        plan = actions.preview(proposal("text.record", "Keep draft."))
        self.assertEqual(calls, [])
        with self.assertRaises(CommandError) as denied:
            asyncio.run(catalog.execute(plan, authorize=lambda _: False))
        self.assertEqual(denied.exception.code, "denied")
        self.assertEqual(calls, [])
        self.assertEqual(asyncio.run(catalog.execute(plan, authorize=lambda _: True)), "draft")
