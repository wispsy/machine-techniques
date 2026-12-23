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
