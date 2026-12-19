import asyncio
import unittest

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import (
    CommandError,
    Entity,
    ReferenceContext,
    ReferenceSlot,
    Technique,
    TechniqueCatalog,
)


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def inspect_project(target: str) -> str:
            self.calls.append(target)
            return target

        self.moves = Moves()
        self.moves.learn(inspect_project)
        self.capabilities = CapabilityCatalog(self.moves, ["inspect_project"])
        self.catalog = TechniqueCatalog(
            self.capabilities,
            [
                Technique(
                    "project.inspect",
                    "inspect_project",
                    "Inspect a project.",
                    "Inspect {target}.",
                    ("Inspect {target}'s files.",),
                    reference_slots=(ReferenceSlot("target", "project"),),
                ),
            ],
        )
        self.evok = Entity(
            "p1", "project", "Evok", "workspace/evok", ("build tool", "builder")
        )
        self.peaches = Entity(
            "p2", "project", "Peaches", "workspace/peaches", ("checker",)
        )
        self.readme = Entity("d1", "document", "Builder", "docs/builder")

    def test_explicit_names_and_aliases_preserve_typed_provenance(self):
        context = ReferenceContext(
            (self.evok, self.peaches, self.readme), focus=("p2",)
        )
        cases = (
            ("Inspect EVOK.", "EVOK", "name"),
            ('Inspect "build tool"\'s files.', "build tool", "alias"),
            ("Inspect builder.", "builder", "alias"),
        )
        for sentence, expression, via in cases:
            with self.subTest(sentence=sentence):
                self.assertEqual(
                    self.catalog.analyze(sentence).candidates, ("project.inspect",)
                )
                plan = self.catalog.compile(sentence, context=context).to_dict()
                self.assertEqual(plan["arguments"], {"target": "workspace/evok"})
                self.assertEqual(plan["canonical"], 'Inspect "Evok".')
                self.assertEqual(
                    plan["references"],
                    [
                        {
                            "argument": "target",
                            "expression": expression,
                            "via": via,
                            "entity_id": "p1",
                            "kind": "project",
                            "name": "Evok",
                        }
                    ],
                )
        self.assertEqual(self.calls, [])

    def test_pronouns_use_typed_focus_and_quoted_pronouns_are_names(self):
        named_it = Entity("p3", "project", "It", "workspace/literal")
        context = ReferenceContext(
            (self.evok, self.readme, named_it), focus=("p1", "d1")
        )
        for pronoun in ("it", "this", "that"):
            with self.subTest(pronoun=pronoun):
                invocation = self.catalog.resolve(
                    f"Inspect {pronoun}.", context=context
                )
                self.assertEqual(invocation.arguments, {"target": "workspace/evok"})
                self.assertEqual(invocation.references[0].via, "pronoun")
        explicit = self.catalog.resolve('Inspect "it".', context=context)
        self.assertEqual(explicit.arguments, {"target": "workspace/literal"})
        self.assertEqual(explicit.references[0].via, "name")

    def test_missing_and_ambiguous_references_ask_for_clarification(self):
        duplicate = Entity("p3", "project", "Other", "workspace/other", ("builder",))
        contexts = {
            "both": ReferenceContext((self.evok, duplicate), focus=("p1", "p3")),
            "none": ReferenceContext((self.evok,)),
        }
        cases = (
            ("Inspect Evok.", None, "reference_context"),
            ("Inspect unknown.", contexts["none"], "reference_missing"),
            ("Inspect it.", contexts["none"], "reference_missing"),
            ("Inspect builder.", contexts["both"], "reference_ambiguous"),
            ("Inspect it.", contexts["both"], "reference_ambiguous"),
            ("Inspect 7.", contexts["none"], "reference_missing"),
        )
        for sentence, context, code in cases:
            with (
                self.subTest(sentence=sentence, code=code),
                self.assertRaises(CommandError) as error,
            ):
                self.catalog.compile(sentence, context=context)
            self.assertEqual(error.exception.code, code)
        self.assertEqual(self.calls, [])

    def test_reference_diagnostics_expose_slots_and_candidates(self):
        other = Entity("p3", "project", "Other", "workspace/other", ("builder",))
        context = ReferenceContext((other, self.evok))
        with self.assertRaises(CommandError) as error:
            self.catalog.compile("Inspect builder.", context=context)
        self.assertEqual(
            error.exception.to_dict()["details"],
            {
                "argument": "target",
                "kind": "project",
                "expression": "builder",
                "candidates": [
                    {"entity_id": "p1", "name": "Evok"},
                    {"entity_id": "p3", "name": "Other"},
                ],
            },
        )
        with self.assertRaises(CommandError) as error:
            self.catalog.compile("Inspect unknown.", context=context)
        self.assertEqual(error.exception.details["expression"], "unknown")

    def test_execution_rejects_stale_bindings_before_authorization(self):
        initial = ReferenceContext((self.evok,), focus=("p1",))
        plan = self.catalog.compile("Inspect it.", context=initial)
        seen = []

        def authorize(preview):
            seen.append(preview.to_dict())
            return True

        same_value_new_identity = Entity("p3", "project", "Evok", "workspace/evok")
        new_value_same_identity = Entity("p1", "project", "Evok", "other/evok")
        for current in (
            None,
            ReferenceContext((self.evok,)),
            ReferenceContext((same_value_new_identity,), focus=("p3",)),
            ReferenceContext((new_value_same_identity,), focus=("p1",)),
            ReferenceContext((self.evok, self.peaches), focus=("p2",)),
        ):
            with (
                self.subTest(current=current),
                self.assertRaises(CommandError) as error,
            ):
                asyncio.run(
                    self.catalog.execute(plan, context=current, authorize=authorize)
                )
            self.assertEqual(error.exception.code, "stale_context")
        self.assertEqual(seen, [])
        self.assertEqual(self.calls, [])

        refreshed = ReferenceContext((self.evok, self.readme), focus=("p1",))
        result = asyncio.run(
            self.catalog.execute(plan, context=refreshed, authorize=authorize)
        )
        self.assertEqual(result, "workspace/evok")
        self.assertEqual(seen, [plan.to_dict()])
        self.assertEqual(self.calls, ["workspace/evok"])

    def test_reference_values_still_use_the_capability_schema(self):
        context = ReferenceContext((Entity("p1", "project", "Evok", 7),))
        with self.assertRaises(CommandError) as error:
            self.catalog.compile("Inspect Evok.", context=context)
        self.assertEqual(error.exception.code, "arguments")
        self.assertEqual(
            error.exception.to_dict()["details"],
            {"technique": "project.inspect", "move": "inspect_project"},
        )
        self.assertEqual(self.calls, [])

    def test_registration_and_context_reject_invalid_definitions(self):
        for slots in (
            (ReferenceSlot("missing", "project"),),
            (ReferenceSlot("target", ""),),
            (ReferenceSlot("target", "project"), ReferenceSlot("target", "document")),
        ):
            with self.subTest(slots=slots), self.assertRaises(ValueError):
                TechniqueCatalog(
                    self.capabilities,
                    [
                        Technique(
                            "inspect",
                            "inspect_project",
                            "Inspect.",
                            "Inspect {target}.",
                            reference_slots=slots,
                        )
                    ],
                )
        with self.assertRaises(ValueError):
            ReferenceContext((self.evok, self.evok))
        with self.assertRaises(ValueError):
            ReferenceContext((self.evok,), focus=("missing",))
        with self.assertRaises(ValueError):
            Entity("bad", "project", "Bad", float("inf"))


if __name__ == "__main__":
    unittest.main()
