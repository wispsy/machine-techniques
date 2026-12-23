import unittest

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import Technique, TechniqueCatalog
from machine_techniques.techniques import builtin_catalog


class DiscoveryTests(unittest.TestCase):
    def test_ordered_search_filters_and_tradeoffs(self):
        catalog = builtin_catalog()
        (result,) = catalog.discover(
            "VALIDATION ordered", applicable_to="Ordered Search", effect="PURE",
            inputs={"value": "integer", "ordered": "string"}, output="integer",
        )
        self.assertEqual(result["id"], "search.binary")
        self.assertTrue(result["preconditions"])
        self.assertTrue(result["resources"])
        self.assertIn("Linear", result["complexity"])
        self.assertIn("linear scan", result["alternatives"][0])
        self.assertEqual(result["examples"], ('Find 5 in "2 5 5 8".',))
        self.assertEqual(catalog.discover(effect="external"), ())
        self.assertEqual(catalog.discover(inputs={"value": "string"}), ())
        self.assertEqual(catalog.discover(inputs={"missing": "integer"}), ())
        self.assertEqual([result["id"] for result in catalog.discover(output="null")], ["search.binary"])

    def test_bundled_examples_compile_and_describe_their_capabilities(self):
        catalog = builtin_catalog()
        results = catalog.discover()
        self.assertEqual([item["id"] for item in results], ["search.binary", "text.count_words", "text.uppercase"])
        for result in results:
            with self.subTest(technique=result["id"]):
                self.assertTrue(result["examples"])
                for example in result["examples"]:
                    self.assertEqual(catalog.compile(example).invocation.technique, result["id"])
                capability = catalog.contract(result["id"])["capability"]
                self.assertEqual(result["input_schema"], capability["input_schema"])
                self.assertEqual(result["output_schema"], capability["output_schema"])

    def test_unversioned_discovery_is_passive_and_defensive(self):
        def record(text: str) -> str:
            self.fail(f"Discovery invoked a capability with {text!r}.")

        moves = Moves()
        moves.learn(record)
        catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["record"]),
            [Technique("text.record", "record", "Record a text value.", "Record {text}.")],
        )
        (result,) = catalog.discover("text value")
        self.assertIsNone(result["version"])
        self.assertEqual(catalog.discover(effect="pure"), ())
        result["input_schema"]["properties"].clear()
        self.assertEqual(len(catalog.discover(inputs={"text": "string"})), 1)
