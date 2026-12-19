import asyncio
import unittest
from dataclasses import replace

from hidden_moves import Moves, UnknownMoveError
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import CommandError, Technique, TechniqueCatalog


class TechniqueCatalogTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.moves = Moves()

        def label(value: str, count: int, enabled: bool = True) -> list[str]:
            self.calls.append((value, count, enabled))
            return [value] if enabled else []

        self.moves.learn(label, namespace="text")
        self.capabilities = CapabilityCatalog(self.moves, ["text.label"])
        self.definition = Technique(
            "text.label",
            "text.label",
            "Apply a label.",
            "Label {value} with count {count}.",
            ("Apply count {count} to {value}.",),
        )
        self.catalog = TechniqueCatalog(self.capabilities, [self.definition])

    def test_analyze_resolve_and_compile_are_passive(self):
        sentence = 'apply count 2 to "a phrase."'
        self.assertEqual(self.catalog.analyze(sentence).candidates, ("text.label",))
        self.assertEqual(
            self.catalog.resolve(sentence).arguments, {"value": "a phrase.", "count": 2}
        )
        preview = self.catalog.compile(sentence).to_dict()
        self.assertEqual(preview["canonical"], 'Label "a phrase." with count 2.')
        self.assertEqual(preview["move"], "text.label")
        self.assertEqual(self.calls, [])

    def test_wrong_scalar_type_is_rejected_without_invocation(self):
        for value in ('"2"', "true", "null", "1.5", "1e400"):
            with self.subTest(value=value), self.assertRaises(CommandError):
                self.catalog.compile(f"Label example with count {value}.")
        self.assertEqual(self.calls, [])

    def test_unsupported_sentences_have_no_execution_path(self):
        examples = [
            "I labeled example with count 2.",
            "Label example with count 2?",
            "Do not label example with count 2.",
            '"Label example with count 2."',
            'Label "x"with count 2.',
            'Label "\\ud800" with count 2.',
            "Label example with count 2. Label example with count 3.",
            "Label example\nwith count 2.",
            "x" * 4097,
        ]
        for sentence in examples:
            with self.subTest(sentence=sentence), self.assertRaises(CommandError):
                self.catalog.compile(sentence)
        self.assertEqual(self.calls, [])

    def test_ambiguity_precedes_execution(self):
        other = replace(self.definition, id="text.other")
        catalog = TechniqueCatalog(self.capabilities, [self.definition, other])
        self.assertEqual(
            catalog.analyze("Label x with count 2.").candidates,
            ("text.label", "text.other"),
        )
        with self.assertRaises(CommandError) as caught:
            catalog.compile("Label x with count 2.")
        self.assertEqual(caught.exception.code, "ambiguous")
        self.assertEqual(self.calls, [])

    def test_registration_rejects_unselected_methods_and_wrong_slots(self):
        with self.assertRaises(UnknownMoveError):
            TechniqueCatalog(
                self.capabilities, [replace(self.definition, move="text.missing")]
            )
        with self.assertRaises(ValueError):
            TechniqueCatalog(
                self.capabilities,
                [replace(self.definition, canonical="Label {value}.")],
            )
        with self.assertRaises(ValueError):
            TechniqueCatalog(
                self.capabilities, [replace(self.definition, forms=("Label {count}.",))]
            )

    def test_execution_requires_exact_host_authorization_for_preview(self):
        plan = self.catalog.compile("Label example with count 2.")
        seen = []

        def authorize(preview):
            seen.append(preview.to_dict())
            return preview.invocation.arguments["count"] <= 2

        for denied in (False, None, 1):
            with self.assertRaises(CommandError) as caught:
                asyncio.run(
                    self.catalog.execute(
                        plan, authorize=lambda _, decision=denied: decision
                    )
                )
            self.assertEqual(caught.exception.code, "denied")
        self.assertEqual(self.calls, [])
        result = asyncio.run(self.catalog.execute(plan, authorize=authorize))
        self.assertEqual(result, ["example"])
        self.assertEqual(seen, [plan.to_dict()])
        self.assertEqual(self.calls, [("example", 2, True)])

    def test_execution_rejects_foreign_and_modified_plans(self):
        plan = self.catalog.compile("Label example with count 2.")
        other = TechniqueCatalog(self.capabilities, [self.definition])
        with self.assertRaises(CommandError):
            asyncio.run(other.execute(plan, authorize=lambda _: True))
        with self.assertRaises(CommandError):
            corrupted = replace(plan, sentence="Label example with count 9.")
            asyncio.run(self.catalog.execute(corrupted, authorize=lambda _: True))
        with self.assertRaises(TypeError):
            plan.invocation.arguments["count"] = 9
        self.assertEqual(self.calls, [])

    def test_execution_awaits_async_capabilities(self):
        async def double(value: int) -> int:
            return value * 2

        self.moves.learn(double, namespace="numbers")
        catalog = TechniqueCatalog(
            CapabilityCatalog(self.moves, ["numbers.double"]),
            [
                Technique(
                    "numbers.double",
                    "numbers.double",
                    "Double a number.",
                    "Double {value}.",
                )
            ],
        )
        result = asyncio.run(
            catalog.execute(catalog.compile("Double -3."), authorize=lambda _: True)
        )
        self.assertEqual(result, -6)
