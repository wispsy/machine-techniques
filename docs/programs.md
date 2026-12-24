# `.mt` programs

A `.mt` file contains one statement per line. An action uses an ordinary
registered imperative. Add `let name =` to bind its result, and write `$name`
as a whole argument token in a later action. Quoted `$name` is ordinary text.

```text
let greeting = Uppercase "hello there".
let words = Count words in $greeting.
if $words == 2:
    Find $words in "0 1 2".
else:
    Uppercase "unexpected count".
```

An `if` compares an earlier result with a JSON scalar. Each branch contains
at least one statement and starts four spaces deeper than its header. `else:`
is optional. A branch sees names from its enclosing scope. Names declared in
a branch remain local to that branch. Names are case-sensitive, contain up to
64 ASCII letters, digits, or underscores, and start with a letter or underscore.
A name can be bound once within its visible scope.

Blank lines and full-line `#` comments are allowed. A program accepts up to
32,768 characters, 64 statements across all branches, and eight levels of
conditional nesting. The grammar supports finite sequences and conditions.

`machine_techniques.program.parse_program(source)` returns immutable syntax with
source line numbers. Parsing checks syntax and lexical scope without consulting
a catalog or running actions.

## Preview and run a program

```sh
machine-techniques compile-program example.mt
machine-techniques run-program example.mt
```

Both commands use the bundled catalog. `compile-program` prints a JSON preview
of every potential action and branch, including source lines, selected moves,
argument sources, named result types, reference provenance and declared effects.
`run-program` prints the top-level named results as a JSON object. Unnamed
actions run in sequence and their results are discarded.

The compiler checks every arm against the selected Hidden Moves schemas before
any action can run. A named result requires a declared scalar output. Its full
set of possible types must fit a consuming slot. An integer can flow into a
number input, and a possessive slot accepts strings. Conditions use scalar
equality, with numeric comparison across integers and numbers and booleans
compared as their own type. Function Sequence executes the ordered actions and
resolves earlier results. Only the selected branch runs.

```python
import asyncio

from machine_techniques.techniques import builtin_catalog

catalog = builtin_catalog()
program = catalog.compile_program(
    'let greeting = Uppercase "hello there".\n'
    'let words = Count words in $greeting.\n'
    'if $words == 2:\n'
    '    Uppercase "count confirmed".\n'
)


def authorize(plan):
    return plan.invocation.technique in {"text.uppercase", "text.count_words"}


assert asyncio.run(catalog.execute_program(program, authorize=authorize)) == {
    "greeting": "HELLO THERE",
    "words": 2,
}
```

The host receives the ordinary `Plan` with concrete arguments before every
reached action. Only an explicit `True` authorizes that action. Expanded
imperatives obey the ordinary command grammar and length limit. A denied or
failed action stops the program and includes its source line in the diagnostic.
Earlier actions may already have taken effect.

Supply the current `ReferenceContext` to both methods when an action includes
an entity expression. Write that expression directly in the sentence. The
compiler checks reference bindings again before starting the program.

The [portable program specification](../specification/portable-programs.md)
defines reusable records, persistent entity identities, and compatibility checks.
