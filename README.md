# Machine Techniques

Machine Techniques catalogs reusable computational techniques and grounds
controlled English instructions in typed Hidden Moves capabilities. A technique
has a canonical command, optional alternate forms, and metadata about where it
applies.

Install with `uv tool install machine-techniques` or add the package to a Python
3.11+ environment.

```sh
machine-techniques list
machine-techniques analyze 'Find 5 in "2 5 5 8".'
machine-techniques compile 'Find 5 in "2 5 5 8".'
machine-techniques run 'Find 5 in "2 5 5 8".'
```

`compile` emits a JSON preview with the technique ID, capability name, arguments,
and canonical form. `run` explicitly invokes one of the bundled pure techniques
and emits its result as JSON. The search above returns `1`, the zero-based index
of the first `5`. A missing value returns `null`.

Version 0.2.0 adds typed references, structured diagnostics, and optional `engl` grounding.
The base package still supports Python 3.11+, and the `engl` extra uses Python
3.14+.

See the [command and integration guide](docs/commands.md) for the grammar and
Python host API, and the [implementation plan](IMPLEMENTATION_PLAN.md) for
milestones and ecosystem boundaries.
