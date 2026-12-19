import unittest

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import CommandError, Technique, TechniqueCatalog

try:
    from engl import normalize_entry, parse_sentence

    from machine_techniques.engl import imperative_form
except ModuleNotFoundError as error:
    if error.name != "engl":
        raise
    raise unittest.SkipTest("engl extra requires Python 3.14 or later.") from error

from machine_techniques.engl import imperative_form


def verb(form="Run", *, features="Mood=Imp"):
    return f"1\t{form}\trun\tVERB\t_\t{features}\t0\troot\t_\t_"


_POSSESSIVE = (
    verb(),
    "2\tproject\tproject\tNOUN\t_\t_\t4\tnmod:poss\t_\t_",
    "3\t's\t's\tPART\t_\t_\t2\tcase\t_\t_",
    "4\ttests\ttest\tNOUN\t_\t_\t1\tobj\t_\t_",
    "5\t.\t.\tPUNCT\t_\t_\t1\tpunct\t_\t_",
)


class EnglGroundingTests(unittest.TestCase):
    def setUp(self):
        self.lexeme = normalize_entry(
            {
                "word": "run",
                "lang_code": "en",
                "pos": "verb",
                "forms": [{"form": "rerun", "tags": ["imperative"]}],
            },
            source="local test lexicon",
        )

    def form(self, rows, slots):
        return imperative_form(
            self.lexeme, parse_sentence(rows, source="local annotations"), slots=slots
        )

    def test_annotated_possessive_form_compiles_through_the_public_catalog(self):
        pattern = self.form(_POSSESSIVE, {2: "target"})
        self.assertEqual(pattern, "Run {target}'s tests.")

        def tests(target: str) -> str:
            return target

        moves = Moves()
        moves.learn(tests)
        catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["tests"]),
            [
                Technique(
                    "tests.run",
                    "tests",
                    "Run tests.",
                    "Run tests on {target}.",
                    (pattern,),
                )
            ],
        )
        plan = catalog.compile("Run Evok’s tests.").to_dict()
        self.assertEqual(plan["canonical"], 'Run tests on "Evok".')
        with self.assertRaises(CommandError):
            catalog.compile("Do not run Evok’s tests.")

    def test_annotated_verb_only_form_uses_lexical_morphology(self):
        rows = (
            verb("Rerun"),
            "2\tproject\tproject\tNOUN\t_\t_\t1\tobj\t_\t_",
        )
        self.assertEqual(self.form(rows, {2: "target"}), "Rerun {target}.")
        for altered in (
            (verb("Ran"), rows[1]),
            (verb(features="Mood=Ind"), rows[1]),
            (verb(features="Mood=Imp|Polarity=Neg"), rows[1]),
            (verb(), rows[1], "3\t?\t?\tPUNCT\t_\t_\t1\tpunct\t_\t_"),
            (verb(), rows[1].replace("\tobj\t", "\tnsubj\t")),
        ):
            with self.subTest(rows=altered), self.assertRaises(ValueError):
                self.form(altered, {2: "target"})

    def test_annotated_slots_only_select_valid_unique_arguments(self):
        for slots in ({1: "target"}, {3: "target"}, {999: "target"}, {2: "bad slot"}):
            with self.subTest(slots=slots), self.assertRaises(ValueError):
                self.form(_POSSESSIVE, slots)
