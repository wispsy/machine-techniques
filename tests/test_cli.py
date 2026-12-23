import json
import subprocess
import sys
import unittest


class CommandLineTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "machine_techniques.cli", *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def success(self, *args):
        result = self.invoke(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_discover_analyze_and_compile(self):
        technique_ids = {technique["id"] for technique in self.success("list")}
        self.assertEqual(
            technique_ids, {"text.uppercase", "text.count_words", "search.binary"}
        )
        self.assertEqual(self.success("analyze", "I counted words.")["candidates"], [])
        self.assertEqual(
            self.success("analyze", "Find 3 in values.")["candidates"],
            ["search.binary"],
        )
        preview = self.success("compile", 'Convert "a sentence." to uppercase.')
        self.assertEqual(preview["canonical"], 'Uppercase "a sentence.".')
        self.assertEqual(preview["arguments"], {"text": "a sentence."})

    def test_builtin_invocations(self):
        self.assertEqual(self.success("run", 'Uppercase "a sentence.".'), "A SENTENCE.")
        self.assertEqual(self.success("run", 'Count words in "  two\\twords  ".'), 2)
        self.assertEqual(self.success("run", 'Find 5 in "2 5 5 8".'), 1)
        self.assertIsNone(self.success("run", 'Find 6 in "2 5 5 8".'))
        self.assertIsNone(self.success("run", 'Find 6 in "".'), None)

    def test_structured_discovery(self):
        result = self.success(
            "discover", "ordered", "--input", "value", "integer", "--output", "null",
            "--effect", "pure",
        )
        self.assertEqual([technique["id"] for technique in result], ["search.binary"])
        self.assertEqual(result[0]["input_schema"]["properties"]["value"]["type"], "integer")
        self.assertEqual(self.success("discover", "--output", "boolean"), [])

    def test_execution_and_compiler_errors_are_structured(self):
        cases = [
            ("run", "Do not uppercase something.", "unsupported"),
            ("compile", 'Find "1" in "1 2 3".', "arguments"),
            ("run", 'Find 1 in "2 1".', "execution"),
            ("run", 'Find 1 in "1 two".', "execution"),
        ]
        for command, sentence, code in cases:
            with self.subTest(sentence=sentence):
                result = self.invoke(command, sentence)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                diagnostic = json.loads(result.stderr)
                self.assertEqual(diagnostic["error"], code)
                if code == "arguments":
                    self.assertEqual(
                        diagnostic["details"],
                        {
                            "technique": "search.binary",
                            "move": "search.find_integer",
                        },
                    )
