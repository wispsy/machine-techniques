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
from machine_techniques.techniques import builtin_catalog


class ProgramTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def choose(flag: bool) -> bool:
            self.calls.append(("choose", flag))
            return flag

        async def record(text: str) -> str:
            self.calls.append(("record", text))
            return text

        def inspect(target: str, note: str) -> str:
            self.calls.append(("inspect", target, note))
            return target

        def candidate(value: int | None) -> int | None:
            self.calls.append(("candidate", value))
            return value

        def inspect_value(target: int | bool) -> int | bool:
            self.calls.append(("inspect_value", target))
            return target

        moves = Moves()
        for function in (choose, record, inspect, candidate, inspect_value):
            moves.learn(function)
        self.catalog = TechniqueCatalog(
            CapabilityCatalog(moves, ["choose", "record", "inspect", "candidate", "inspect_value"]),
            [
                Technique("choice", "choose", "Choose.", "Choose {flag}."),
                Technique("record", "record", "Record.", "Record {text}.", effects=("write",)),
                Technique(
                    "inspect", "inspect", "Inspect.", "Inspect {target} with {note}.",
                    reference_slots=(ReferenceSlot("target", "project"),),
                ),
                Technique("candidate", "candidate", "Candidate.", "Candidate {value}."),
                Technique(
                    "inspect.value", "inspect_value", "Inspect value.", "Inspect value {target}.",
                    reference_slots=(ReferenceSlot("target", "value"),),
                ),
            ],
        )

    def test_preview_and_execute_both_branch_paths(self):
        source = (
            'let pick = Choose true.\n'
            'let label = Record "one".\n'
            'if $pick == true:\n'
            '    let local = Record $label.\n'
            '    if $local == "one":\n'
            '        Record "nested".\n'
            'else:\n'
            '    Record "alternative".\n'
            'Record "done".'
        )
        checked = self.catalog.compile_program(source)
        preview = checked.to_dict()["statements"]
        self.assertEqual(self.calls, [])
        self.assertEqual(preview[0]["result_types"], ["boolean"])
        self.assertEqual(preview[2]["then"][0]["arguments"], {"text": {"result": "label"}})
        self.assertEqual(preview[2]["else"][0]["effects"], ["write"])
        for pick, branch_calls in ((True, ["one", "nested"]), (False, ["alternative"])):
            self.calls.clear()
            authorized = []
            command = f"Choose {str(pick).lower()}"
            plan = self.catalog.compile_program(source.replace("Choose true", command))

            def authorize(action):
                authorized.append((action.invocation.move, *action.invocation.arguments.values()))
                return True

            outputs = asyncio.run(self.catalog.execute_program(plan, authorize=authorize))
            self.assertEqual(outputs, {"pick": pick, "label": "one"})
            expected = [("choose", pick)]
            expected.extend(("record", value) for value in ["one", *branch_calls, "done"])
            self.assertEqual(self.calls, expected)
            self.assertEqual(authorized, self.calls)

    def test_deny_after_substitution_stops_dispatch_and_later_actions(self):
        plan = self.catalog.compile_program(
            'let value = Record "quoted \\"text\\"".\nRecord $value.\nRecord "after".'
        )
        seen = []

        def authorize(action):
            seen.append(action.invocation.arguments["text"])
            return len(seen) == 1

        with self.assertRaises(CommandError) as caught:
            asyncio.run(self.catalog.execute_program(plan, authorize=authorize))
        self.assertEqual(caught.exception.code, "denied")
        self.assertEqual(caught.exception.details["line"], 2)
        self.assertEqual(seen, ['quoted "text"', 'quoted "text"'])
        self.assertEqual(self.calls, [("record", 'quoted "text"')])

    def test_static_types_cover_unreached_actions_and_nullable_values(self):
        cases = (
            ('let pick = Choose true.\nif $pick == true:\n    Record yes.\nelse:\n    Record $pick.', 5),
            ("let pick = Choose true.\nif $pick == 1:\n    Record yes.", 2),
            ("let maybe = Candidate 1.\nChoose $maybe.", 2),
        )
        for source, line in cases:
            with self.subTest(source=source), self.assertRaises(CommandError) as caught:
                self.catalog.compile_program(source)
            self.assertEqual(caught.exception.code, "program_type")
            self.assertEqual(caught.exception.details["line"], line)
        self.assertEqual(self.calls, [])

        plan = self.catalog.compile_program(
            "let maybe = Candidate null.\nif $maybe == null:\n    Candidate $maybe."
        )
        self.assertEqual(
            asyncio.run(self.catalog.execute_program(plan, authorize=lambda _: True)),
            {"maybe": None},
        )
        self.assertEqual(self.calls, [("candidate", None), ("candidate", None)])

    def test_reference_context_and_catalog_binding_are_checked_before_dispatch(self):
        context = ReferenceContext((Entity("one", "project", "Example", "root/one"),), focus=("one",))
        stale = ReferenceContext((Entity("two", "project", "Example", "root/two"),), focus=("two",))
        source = "let note = Record hello.\nlet location = Inspect it with $note."
        plan = self.catalog.compile_program(source, context=context)
        self.assertEqual(plan.to_dict()["statements"][1]["references"][0]["entity_id"], "one")
        for catalog, live_context in ((self.catalog, stale), (builtin_catalog(), context)):
            with (
                self.subTest(catalog=catalog, context=live_context),
                self.assertRaises(CommandError) as caught,
            ):
                asyncio.run(catalog.execute_program(
                    plan, context=live_context, authorize=lambda _: self.fail("Authorization called")
                ))
            self.assertEqual(caught.exception.code, "program_plan")
        self.assertEqual(self.calls, [])
        self.assertEqual(
            asyncio.run(self.catalog.execute_program(plan, context=context, authorize=lambda _: True)),
            {"note": "hello", "location": "root/one"},
        )

    def test_equal_python_values_do_not_hide_a_changed_reference_type(self):
        context = ReferenceContext((Entity("one", "value", "Example", 1),))
        stale = ReferenceContext((Entity("one", "value", "Example", True),))
        plan = self.catalog.compile_program("Inspect value Example.", context=context)
        with self.assertRaises(CommandError) as caught:
            asyncio.run(self.catalog.execute_program(
                plan, context=stale, authorize=lambda _: self.fail("Authorization called")
            ))
        self.assertEqual(caught.exception.code, "program_plan")
        self.assertEqual(self.calls, [])

    def test_bundled_possessive_action_and_unexported_branch_name(self):
        catalog = builtin_catalog()
        plan = catalog.compile_program(
            'let text = Uppercase "two words".\nlet size = Count $text\'s words.\n'
            'if $size == 2:\n    let index = Find $size in "1 2 3".\n'
            'Uppercase "$text".'
        )
        self.assertEqual(
            asyncio.run(catalog.execute_program(plan, authorize=lambda _: True)),
            {"text": "TWO WORDS", "size": 2},
        )
