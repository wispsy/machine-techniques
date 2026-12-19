import sys
import unittest
from importlib import import_module

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import CommandError, Technique, TechniqueCatalog
from machine_techniques.techniques import builtin_catalog


class ImperativeFormsTests(unittest.TestCase):
    def test_possessive_and_verb_only_forms_keep_canonical_output(self):
        catalog = builtin_catalog()
        for sentence in (
            "Count words in sample.",
            "Count sample’s words.",
            "Count sample.",
        ):
            with self.subTest(sentence=sentence):
                plan = catalog.compile(sentence).to_dict()
                self.assertEqual(plan["arguments"], {"text": "sample"})
                self.assertEqual(plan["canonical"], 'Count words in "sample".')
        plan = catalog.compile('Count "some text"\'s words.').to_dict()
        self.assertEqual(plan["arguments"], {"text": "some text"})

    def test_non_imperatives_and_incomplete_forms_are_refused(self):
        catalog = builtin_catalog()
        for sentence in (
            "I counted the words.",
            "Should I count words?",
            "Do not count sample.",
            "Don't count sample.",
            '"Count sample."',
            'The note says "Count sample.".',
            "Count sample words.",
            "Count sample's.",
            "Count sample. Count text.",
        ):
            with self.subTest(sentence=sentence), self.assertRaises(CommandError):
                catalog.compile(sentence)

    def test_verb_only_ambiguity_is_diagnosed_before_argument_validation(self):
        def label(value: str) -> str:
            return value

        def rank(value: int) -> int:
            return value

        moves = Moves()
        moves.learn(label)
        moves.learn(rank)
        catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["label", "rank"]),
            [
                Technique(
                    "label", "label", "Label.", "Label {value}.", ("Mark {value}.",)
                ),
                Technique("rank", "rank", "Rank.", "Rank {value}.", ("Mark {value}.",)),
            ],
        )
        self.assertEqual(catalog.analyze("Mark 7.").candidates, ("label", "rank"))
        with self.assertRaises(CommandError) as result:
            catalog.compile("Mark 7.")
        self.assertEqual(result.exception.code, "ambiguous")
        self.assertEqual(
            result.exception.to_dict()["details"],
            {"candidates": ["label", "rank"], "interpretations": 2},
        )

    @unittest.skipIf(sys.version_info >= (3, 14), "Exercises the Python 3.11 core.")
    def test_requesting_engl_on_the_core_reports_the_required_interpreter_and_extra(
        self,
    ):
        with self.assertRaisesRegex(
            ImportError, r"Python 3\.14.*machine-techniques\[engl\]"
        ):
            import_module("machine_techniques.engl")
