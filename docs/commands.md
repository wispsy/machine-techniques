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

## Persist an invocation preview

Portable plans require a `CatalogIdentity`, a `version` on every technique, and
a `capability_versions` mapping keyed by the qualified names of the moves used
by the catalog. The built-in catalog supplies these values. Custom catalogs can
continue to compile and execute instance-bound plans without version metadata.

```python
import json

from machine_techniques.techniques import builtin_catalog

source = builtin_catalog()
plan = source.compile('Convert "hello" to uppercase.')
saved = json.dumps(source.export_plan(plan))

destination = builtin_catalog()
preview = destination.restore_plan(json.loads(saved))
assert preview.invocation.arguments == {"text": "hello"}
```

Format 1 records contain the original preview and the selected contract.
`catalog.contract(technique_id)` exposes the same contract independently of
compilation. It includes the exact catalog, technique and capability revisions,
the technique's forms and reference slots, and the capability's input and
output schemas. Revisions are opaque strings compared for equality. Hosts must
advance the catalog revision when its selection or grounding policy changes,
the technique revision when its interpretation or applicability changes, and
the capability revision when its callable behavior changes. A compatible
replacement explicitly retains those revisions and the same contract.

Supply the current `context` when exporting, restoring, or executing a plan
with references. Restoration recompiles the original sentence and checks its
arguments, reference provenance, and canonical preview against the record.
Unsupported formats, contract drift, and changed previews fail before dispatch.
The restored preview is bound to the destination catalog and still requires
authorization through `execute`. Choose the trusted destination catalog in the
host. Serialized records contain argument values and reference details, so
store them under the same policy as the source inputs.

## Find a suitable technique

Use `discover` to inspect registered techniques before choosing a command.
Each result includes its input and output schemas, applicability, effects,
examples, and available complexity, resource, and alternative notes.

```sh
machine-techniques discover "ordered search" --input value integer --output integer --effect pure
```

```python
from machine_techniques.techniques import builtin_catalog

matches = builtin_catalog().discover(
    applicable_to="ordered search", inputs={"value": "integer"}, output="integer"
)
assert [item["id"] for item in matches] == ["search.binary"]
```

Results are ordered by technique ID. Search matches every supplied term
case-insensitively. The applicability and effect filters match complete labels
case-insensitively. A type filter matches a named input property or a declared
output JSON type, including a member of `anyOf`. The search above includes binary
search because its output can be an integer or `null`. Read the complete schema
for the other possible values. A technique with undeclared effects matches only
queries without an effect filter.

Discovery consults registration data and schemas. The selected technique's
preconditions still apply to the actual input, and executing any invocation
still requires the host's authorization.

## Alternate imperatives

Declare additional forms in `Technique.forms`. A verb and one argument can
form a command, such as `Count {text}.`. Write a possessive slot as
`{text}'s`, as in `Count {text}'s words.`. Both `sample's` and `sample’s`
bind the value `sample`. Quote a multiword possessor before its suffix, as in
`Count "the example"'s words.`. All alternate forms still render the technique's
declared canonical form. If two interpretations match, change the wording or
narrow the catalog.

### Ground a form from engl

The core grammar works on Python 3.11+. Install `machine-techniques[engl]` on
Python 3.14+ to use `engl` records. `engl.parse_sentence` reads a reviewed
CoNLL-U annotation, and `engl.normalize_entry` provides lexical and morphological
records. Machine Techniques still owns command slots and their dispatch semantics.

```python
from engl import normalize_entry, parse_sentence
from machine_techniques.engl import imperative_form

verb = normalize_entry(
    {"word": "test", "lang_code": "en", "pos": "verb"},
    source="reviewed lexicon",
)
example = parse_sentence(
    [
        "1\tTest\ttest\tVERB\t_\tMood=Imp\t0\troot\t_\t_",
        "2\tproject\tproject\tNOUN\t_\t_\t1\tobj\t_\t_",
    ],
    source="reviewed commands",
)
form = imperative_form(verb, example, slots={2: "target"})
assert form == "Test {target}."
```

The caller explicitly selects token IDs to bind as arguments. The adapter expects
a first-position imperative verb, a reviewed lexical match, and a single
positive clause. It can attach a separately annotated possessive marker to a
selected slot. Add the returned template to a technique's forms. Compilation
still uses the ordinary bounded matcher and the selected Hidden Moves schema.

## Resolve references in an explicit context

Declare a `ReferenceSlot` when an argument names an entity supplied by the host.
The entity has a stable ID, a kind, a canonical name, optional aliases, and a
scalar value to pass to the capability. Names and aliases match without regard
to case within the declared kind. Quoted names can contain spaces.

```python
import asyncio

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog
from machine_techniques import Entity, ReferenceContext, ReferenceSlot, Technique, TechniqueCatalog


def describe_project(target: str) -> str:
    return f"Selected {target}"


moves = Moves()
moves.learn(describe_project)
catalog = TechniqueCatalog(
    CapabilityCatalog(moves, ["describe_project"]),
    [
        Technique(
            id="project.describe",
            move="describe_project",
            description="Describe a project.",
            canonical="Describe {target}.",
            reference_slots=(ReferenceSlot("target", "project"),),
        )
    ],
)
context = ReferenceContext(
    entities=(Entity("project-1", "project", "Evok", "workspace/evok", ("build tool",)),),
    focus=("project-1",),
)
plan = catalog.compile("Describe it.", context=context)
assert plan.to_dict()["references"][0]["entity_id"] == "project-1"
result = asyncio.run(
    catalog.execute(
        plan,
        context=context,
        authorize=lambda preview: preview.invocation.references[0].entity_id == "project-1",
    )
)
assert result == "Selected workspace/evok"
```

Bare `it`, `this`, and `that` select a single focused entity of the expected
kind. Quoted pronouns are literal names or aliases. If several entities match
or the context supplies none, resolution asks for a unique explicit name.
The canonical sentence uses the entity's canonical name. The plan also records
the expression, resolution method, kind, and stable identity for authorization.

The preview's `canonical_replayable` flag checks whether the canonical sentence
resolves to the same technique, typed arguments, and entity identities within
the current catalog and context. A unique alias may resolve even when several
entities share the canonical name. In that case the preview keeps the display
sentence and sets the flag to `false`. The original sentence and its verified
binding still determine what executes. The flag also covers grammar ambiguity
or a canonical representation over the command length limit.

Pass the host's current context to `execute`. The catalog resolves the original
sentence again and rejects missing or changed bindings before requesting
authorization. An updated snapshot with the same binding can still execute.
Ordinary scalar arguments retain their behavior without a context.

## Diagnostics and contract ownership

`CommandError.to_dict()` produces the same JSON shape as compiler errors on
CLI stderr. Use the `error` code in application logic. The optional `details`
object describes technique candidates, reference slots and candidate entities,
the failing technique and move, or the cause of a stale binding. The message is
for people and may evolve.

Technique applicability, effects, determinism, and textual preconditions are
descriptive metadata. Hidden Moves validates capability input and output
schemas. A capability or its host enforces domain preconditions, and the
host's explicit authorization callback decides whether a verified plan may run.

The engl extra uses a Python version marker, so installing it on Python 3.11
through 3.13 keeps the core available. Importing `machine_techniques.engl` reports
the Python 3.14+ requirement and how to install the extra. On Python 3.14+, the
adapter reports a missing extra with the same installation guidance.

## Develop and qualify with Evok

Install `evok==0.9.0` and `evok-build==0.2.0` into a tool environment for the
Python version under test, then add its executables to your path. Run
`ev install` for the Python 3.11 core, or `ev install --group engl-test` for the
Python 3.14 integration. Evok writes a lock for the current target locally.
The dependency group tracks the optional `engl` extra in package metadata.

```sh
ev exec -m unittest discover -s tests -v
ev build --backend declared
```

The release workflow builds through the declared backend and uses clean Python
environments to install the core on Python 3.11 and the Engl extra on Python
3.14 from the wheel and source distribution. Each install runs dependency
checks, conformance, and the installed command-line smoke test.
