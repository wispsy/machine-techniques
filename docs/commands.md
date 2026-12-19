# Commands and host integration

A command is one line of up to 4,096 characters. Separate tokens with spaces or
tabs, with an optional period at the end. Registered literal words match without
regard to case. Quoted argument values use JSON string syntax. Single bare words
are strings with their original casing, except `true`, `false`, and `null`,
which are scalars. Bare JSON numbers are numeric. Use quotes for numeric text,
spaces, or punctuation inside an argument.

The compiler matches entire sentences against templates. A template starts with
a literal word and binds each named argument once. All forms of one technique
bind the same set of arguments. The compiler rejects unsupported constructs and
multiple distinct interpretations, even when one interpretation would fail schema
validation. Capability-specific preconditions, such as the sorted values in the
binary-search technique, can depend on data or runtime state. Capabilities and
their hosts enforce those preconditions.

The CLI prints one JSON document on stdout for successful operations. Syntax,
argument, and execution failures produce a JSON diagnostic on stderr and exit
with status 2. Syntactically valid sentences with no matching command form yield
an empty candidate list from `analyze`.

## Bind a Python capability

```python
import asyncio

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog
from machine_techniques import Plan, Technique, TechniqueCatalog


def truncate(text: str, limit: int) -> str:
    return text[:limit]


moves = Moves()
moves.learn(truncate, namespace="text")
selected = CapabilityCatalog(moves, ["text.truncate"])
catalog = TechniqueCatalog(
    selected,
    [
        Technique(
            id="text.truncate",
            move="text.truncate",
            description="Return the first characters of text.",
            canonical="Truncate {text} to {limit} characters.",
            applicable_to=("text transformation",),
            deterministic=True,
        )
    ],
)


def authorize(plan: Plan) -> bool:
    return (
        plan.invocation.move == "text.truncate"
        and 0 <= plan.invocation.arguments["limit"] <= 100
    )


plan = catalog.compile('Truncate "hello" to 3 characters.')
print(plan.to_dict())
print(asyncio.run(catalog.execute(plan, authorize=authorize)))  # hel
```

`analyze` finds syntax matches, `resolve` selects one interpretation and validates
its arguments, and `compile` returns a catalog-bound plan. `execute` verifies that
plan and passes a fresh preview to the authorization callback. Only an explicit
`True` from the callback permits dispatch. The asynchronous execution interface
supports synchronous and asynchronous capabilities and returns JSON-compatible
results through Hidden Moves.

Build the selection using trusted Python callables with typed schemas. Keep
credentials and environmental configuration in the host or bound capability.
Use a separate application action channel for commands. Retrieved documents
and capability results remain data unless the host explicitly accepts them as
actions.
