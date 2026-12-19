import asyncio
import json
import unittest

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import (
    Entity,
    ReferenceContext,
    ReferenceSlot,
    Technique,
    TechniqueCatalog,
)
from machine_techniques.grammar import Scalar


class CanonicalReplayTests(unittest.TestCase):
    def test_generated_scalar_corpus_replays_across_registered_forms(self):
        def record(value: Scalar) -> str:
            raise AssertionError("Compilation must stay passive")

        moves = Moves()
        moves.learn(record)
        catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["record"]),
            [
                Technique(
                    "record", "record", "Record.", "Record {value}.", ("Note {value}.",)
                )
            ],
        )
        values = [
            "",
            "it",
            "null",
            "3.14",
            "é",
            "e\u0301",
            "🧪",
            "O’Neil",
            'A "quote"',
            "line\nbreak",
            "\x00",
            chr(92),
            "two  words",
            -3,
            0,
            37,
            -0.0,
            1e-6,
            True,
            False,
            None,
        ]
        for verb in ("Record", "NOTE"):
            for value in values:
                with self.subTest(verb=verb, value=value):
                    original = catalog.resolve(
                        f"{verb} {json.dumps(value, ensure_ascii=False)}."
                    )
                    self.assertTrue(original.canonical_replayable)
                    replay = catalog.resolve(original.canonical)
                    self.assertEqual(
                        json.dumps(dict(original.arguments)),
                        json.dumps(dict(replay.arguments)),
                    )
                    self.assertEqual(original.technique, replay.technique)

    def test_reference_name_collision_is_explicit_in_the_preview(self):
        def inspect(target: str) -> str:
            return target

        moves = Moves()
        moves.learn(inspect)
        catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["inspect"]),
            [
                Technique(
                    "inspect",
                    "inspect",
                    "Inspect.",
                    "Inspect {target}.",
                    reference_slots=(ReferenceSlot("target", "project"),),
                )
            ],
        )
        first = Entity("one", "project", "Shared", "workspace/one", ("first",))
        second = Entity("two", "project", "Shared", "workspace/two", ("second",))
        context = ReferenceContext((first,))
        plan = catalog.compile("Inspect first.", context=context)
        self.assertTrue(plan.invocation.canonical_replayable)
        self.assertEqual(
            catalog.resolve(plan.invocation.canonical, context=context)
            .references[0]
            .entity_id,
            "one",
        )
        collision = ReferenceContext((first, second))
        preview = catalog.compile("Inspect first.", context=collision).to_dict()
        self.assertEqual(preview["canonical"], 'Inspect "Shared".')
        self.assertFalse(preview["canonical_replayable"])

        seen = []

        def authorize(current):
            seen.append(current.to_dict()["canonical_replayable"])
            return True

        result = asyncio.run(
            catalog.execute(plan, context=collision, authorize=authorize)
        )
        self.assertEqual(result, "workspace/one")
        self.assertEqual(seen, [False])

    def test_replay_checks_grammar_ambiguity_and_command_budget(self):
        def record(value: str) -> str:
            return value

        moves = Moves()
        moves.learn(record)
        capabilities = CapabilityCatalog(moves, ["record"])
        catalog = TechniqueCatalog(
            capabilities,
            [
                Technique(
                    "first", "record", "First.", "Record {value}.", ("First {value}.",)
                ),
                Technique("second", "record", "Second.", "Record {value}."),
            ],
        )
        self.assertFalse(
            catalog.compile("First sample.").to_dict()["canonical_replayable"]
        )

        simple = TechniqueCatalog(
            capabilities, [Technique("note", "record", "Note.", "Note {value}.")]
        )
        raw = json.dumps("🧪" * 400, ensure_ascii=False)
        self.assertFalse(
            simple.compile(f"Note {raw}.").to_dict()["canonical_replayable"]
        )
