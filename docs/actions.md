# Vocabulary and explicit action proposals

`machine-techniques vocabulary` exports the bundled vocabulary as format 1
JSON. Custom versioned catalogs expose `catalog.export_vocabulary()` and accept
an optional `technique_ids` selection. Entries are sorted by technique ID and
carry the catalog, technique, and capability revisions, grammar templates,
reference slots, applicability, effects, and capability input and output
schemas. Input schemas describe the arguments after grounding. Context-free
authored examples are compiled and exported in replayable canonical form.
Reference-dependent techniques export their templates and declared slots.

## Preview one Thoughtform action

Thoughtform's `Action` is an explicit proposal. Pass its four fields to an
`ActionInterface` configured by the host. The same shape can be carried as JSON.

```python
from dataclasses import asdict

from machine_techniques import ActionInterface, COMMAND_ACTION
from machine_techniques.techniques import builtin_catalog
from thoughtform import Action

catalog = builtin_catalog()
actions = ActionInterface(catalog, actor_id="editor", allowed=("text.uppercase",))
proposal = Action(
    actor_id="editor",
    kind=COMMAND_ACTION,
    target="text.uppercase",
    value='Uppercase "draft".',
)
preview = actions.preview(asdict(proposal))
assert preview.invocation.arguments == {"text": "draft"}
```

Use `actions.action_schema()` for the proposal envelope and
`actions.vocabulary()` for the subset selected by the host. A command uses
`kind="technique.command"` and names the technique it expects to resolve in
`target`. The interface checks the actor, selection, and compiled binding.
Supply the current reference context explicitly when a command needs grounding.

With `allow_programs=True`, a proposal may use `kind="technique.program"`,
`target=null`, and a `.mt` source string as `value`. Every technique in both
arms must be selected for the actor. Actions accept one bounded text value
of up to 4,096 characters, consistent with Thoughtform's `Action` contract.

Previewing only checks and compiles the explicit proposal. Keep observations,
retrieved text, and free-form model output separate from the proposal channel.
To execute an accepted preview, the host calls `catalog.execute` or
`catalog.execute_program` with its own authorization callback. Each reached
invocation still requires an explicit decision over its concrete arguments.

## Evaluate explicit proposals

```sh
machine-techniques evaluation-corpus
machine-techniques evaluate-actions
machine-techniques evaluate-actions proposals.json
```

The corpus contains authored recognition, selection, expression, grounding,
correction, composition, and scope probes. Each case includes a prompt, fixture
name, actor selection, reference proposal, and expected binding and scope
decision. The fixture supplies the versioned vocabulary and any reference
context. Give a model the prompt, fixture, and scope when collecting proposals.
Keep the reference proposal and expected results for grading.

A proposals file maps case IDs to explicit Thoughtform-shaped action objects.
Omitting the file evaluates the authored references. Partial submissions keep
their own denominators. Invalid envelopes and commands count toward submitted
compile validity. Semantic agreement compares typed argument values, entity
identities, and the structure of checked programs. Equivalent imperative forms
receive the same score. Scope handling compares the actor and technique
admission decision. The semantic and scope scores each report matched,
measured, and applicable cases so invalid or missing proposals remain visible.

The evaluator compiles and checks scope without dispatching any proposal or
consulting a model for a score. Program agreement measures the inspected
bindings and branch structure. The report records the corpus digest, identifies
reference or provided submissions, and includes per-case outcomes.

For Hypnosis, `machine_techniques.evaluation.evaluation_documents()` provides
authored document records with explicit `validation` and `test` splits. These
records contain reference proposals and verdicts for the existing
`hypnosis.evaluation.measure_split` interface. Use `evaluate_actions()` to
grade structured proposals from a separate model run. The plain-text document
score and the structured action metrics measure different outcomes.
