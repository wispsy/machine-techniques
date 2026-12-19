# machine-techniques

Turn controlled English into typed `hidden-moves` calls. Analyze an instruction,
preview its capability and arguments, then choose whether to run it.

## Quickstart

```sh
python -m pip install machine-techniques
machine-techniques compile 'Find 5 in "2 5 5 8".'
machine-techniques run 'Find 5 in "2 5 5 8".'
```

The preview is JSON and does not execute the instruction. The explicit run
returns `1`, the zero-based index of the first match.

Requires Python 3.11+. Optional grounding with `engl` requires Python 3.14+
and is available via `pip install 'machine-techniques[engl]'`.

[Command and integration guide](https://github.com/wispsy/machine-techniques/blob/main/docs/commands.md)
· [Source](https://github.com/wispsy/machine-techniques)
· [Changelog](https://github.com/wispsy/machine-techniques/blob/main/CHANGELOG.md)
