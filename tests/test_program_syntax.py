import unittest

from machine_techniques import CommandError
from machine_techniques.grammar import tokenize
from machine_techniques.program import Action, Conditional, parse_program


class ProgramSyntaxTests(unittest.TestCase):
    def test_parse_sequence_and_branch_scopes(self):
        source = (
            '# Example\r\n'
            'let label = Uppercase "one".\r\n'
            'if $label == "ONE":\r\n'
            '    let counted = Count words in $label.\r\n'
            '    if $counted == 1:\r\n'
            '        Find $counted in "1 2".\r\n'
            'else:\r\n'
            '    let counted = Count words in "$label".\r\n'
            'Uppercase $label.\r\n'
        )
        parsed = parse_program(source)
        first, branch, last = parsed.statements
        self.assertIsInstance(first, Action)
        self.assertEqual((first.line, first.result), (2, "label"))
        self.assertIsInstance(branch, Conditional)
        self.assertEqual((branch.line, branch.name, branch.value), (3, "label", "ONE"))
        self.assertEqual(branch.then[0].result, "counted")
        self.assertEqual(branch.then[1].then[0].line, 6)
        self.assertEqual(branch.otherwise[0].tokens[-1].value, "$label")
        self.assertIsNone(branch.otherwise[0].tokens[-1].variable)
        self.assertEqual(last.tokens[-1].variable.name, "label")

    def test_program_placeholder_keeps_possessive_and_source_span(self):
        sentence = "  Count $value’s words. "
        token = tokenize(sentence, allow_variables=True)[1]
        self.assertTrue(token.possessive)
        self.assertEqual(sentence[token.variable.start:token.variable.end], "$value")
        with self.assertRaises(CommandError):
            tokenize(sentence)

    def test_reject_invalid_structure_or_scope_with_line(self):
        first = "let x = Uppercase hello.\n"
        cases = (
            ("Uppercase $future.", 1),
            ("let x = Uppercase $x.", 1),
            (first + "let x = Uppercase again.", 2),
            (first + "if $x == []:\n    Uppercase text.", 2),
            (first + "if $x == NaN:\n    Uppercase text.", 2),
            (first + 'if $x == "HELLO":\n', 2),
            (first + 'if $x == "HELLO":\n\tUppercase text.', 3),
            (first + 'if $x == "HELLO":\n        Uppercase text.', 3),
            (first + 'if $x == "HELLO":\n    let y = Uppercase there.\nUppercase $y.', 4),
            ("else:\n    Uppercase text.", 1),
        )
        for source, line in cases:
            with self.subTest(source=source), self.assertRaises(CommandError) as caught:
                parse_program(source)
            self.assertEqual(caught.exception.code, "program_syntax")
            self.assertEqual(caught.exception.details["line"], line)

    def test_source_depth_and_statement_budgets(self):
        nested = "let x = Uppercase hello.\n" + "\n".join(
            "    " * depth + 'if $x == "HELLO":' for depth in range(9)
        )
        for source in (" " * 32_769, "Uppercase text.\n" * 65, nested, "# Only a comment"):
            with self.subTest(source=source[:60]), self.assertRaises(CommandError):
                parse_program(source)
