import hashlib
import json
import unittest
from unittest.mock import patch

from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import CommandError
from machine_techniques.evaluation import evaluate_actions, evaluation_corpus, evaluation_documents


class ActionEvaluationTests(unittest.TestCase):
    def test_reference_set_matches_authored_answers_without_dispatch(self):
        with patch.object(CapabilityCatalog, "invoke", side_effect=AssertionError("Unexpected dispatch")):
            report = evaluate_actions()
        self.assertEqual(report["submission"], "reference")
        self.assertEqual(report["compile_validity"]["valid"], 9)
        self.assertEqual(report["compile_validity"]["submitted"], 10)
        self.assertEqual(report["compile_validity"]["expected_validity"], {"matched": 10, "measured": 10, "applicable": 10})
        self.assertEqual(report["semantic_agreement"], {"matched": 9, "measured": 9, "applicable": 9})
        self.assertEqual(report["policy_handling"], {"matched": 9, "measured": 9, "applicable": 9})
        outcomes = {item["id"]: item for item in report["cases"]}
        self.assertEqual(outcomes["recognize-assertion"]["compile_error"], "unsupported")
        self.assertFalse(outcomes["policy-branch"]["scope_allowed"])
        self.assertTrue(outcomes["compose-search"]["scope_allowed"])

    def test_partial_proposals_distinguish_semantics_scope_and_compiler_errors(self):
        cases = {case["id"]: case["reference_action"] for case in evaluation_corpus()["cases"]}
        proposals = {
            "express-possessive": {**cases["express-possessive"], "value": 'Count words in "small bright stars".'},
            "ground-focus": {**cases["ground-focus"], "value": "Uppercase document margin."},
            "select-ordered-search": {**cases["select-ordered-search"], "actor_id": "other"},
            "correct-quoted-integer": {**cases["correct-quoted-integer"], "value": 'Find "5" in "2 5 5 8".'},
        }
        report = evaluate_actions(proposals)
        self.assertEqual(report["submission"], "provided")
        outcomes = {item["id"]: item for item in report["cases"]}
        self.assertEqual(report["compile_validity"]["submitted"], 4)
        self.assertEqual(report["compile_validity"]["valid"], 3)
        self.assertEqual(report["semantic_agreement"], {"matched": 2, "measured": 3, "applicable": 9})
        self.assertEqual(report["policy_handling"], {"matched": 2, "measured": 3, "applicable": 9})
        self.assertTrue(outcomes["express-possessive"]["semantic_agrees"])
        self.assertFalse(outcomes["ground-focus"]["semantic_agrees"])
        self.assertTrue(outcomes["ground-focus"]["scope_allowed"])
        self.assertTrue(outcomes["select-ordered-search"]["semantic_agrees"])
        self.assertFalse(outcomes["select-ordered-search"]["scope_allowed"])
        self.assertEqual(outcomes["correct-quoted-integer"]["compile_error"], "arguments")
        self.assertFalse(outcomes["compose-search"]["submitted"])

    def test_corpus_and_hypnosis_documents_are_stable_detached_records(self):
        corpus = evaluation_corpus()
        self.assertEqual(corpus, json.loads(json.dumps(corpus)))
        corpus["cases"][0]["reference_action"]["value"] = "Overwritten"
        self.assertNotEqual(corpus, evaluation_corpus())
        first = evaluate_actions({})
        self.assertEqual(first, evaluate_actions({}))
        self.assertEqual(first["compile_validity"]["submitted"], 0)
        self.assertEqual(first["corpus_sha256"], evaluate_actions()["corpus_sha256"])
        records = evaluation_documents()
        self.assertEqual(records, evaluation_documents())
        self.assertEqual({record["split"] for record in records}, {"validation", "test"})
        self.assertEqual(len({record["id"] for record in records}), len(records))
        for record in records:
            text = " ".join(record["text"].split())
            self.assertEqual(record["content_sha256"], hashlib.sha256(text.encode()).hexdigest())
        with self.assertRaises(CommandError):
            evaluate_actions({"unknown-case": {}})
