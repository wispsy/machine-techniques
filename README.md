<table>
  <tr>
    <td valign="middle">
      <img src="https://raw.githubusercontent.com/wispsy/machine-techniques/main/docs/assets/machine-techniques-avatar.png" width="75" alt="machine-techniques mark" />
    </td>
    <td valign="middle">
      <h1>machine-techniques</h1>
      <a href="https://github.com/wispsy/machine-techniques/actions/workflows/ci.yaml"><img src="https://img.shields.io/badge/CI%20%F0%9F%8D%91-private-blue" alt="CI 🍑 | private" /></a>
      <a href="https://pypi.org/project/machine-techniques/"><img src="https://img.shields.io/pypi/v/machine-techniques" alt="pypi | version" /></a>
      <a href="#quickstart"><img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="python | 3.11+" /></a>
    </td>
  </tr>
</table>

Turn a controlled English instruction into a typed `hidden-moves` call you can
inspect before running it. Each technique has a canonical command, optional
alternate forms, and an explicit capability.

## Quickstart

```sh
python -m pip install machine-techniques
```

Or, from an existing [evok](https://github.com/wispsy/evok) project:

```sh
ev add machine-techniques
ev install
```

```sh
machine-techniques list
machine-techniques analyze 'Find 5 in "2 5 5 8".'
machine-techniques compile 'Find 5 in "2 5 5 8".'
machine-techniques run 'Find 5 in "2 5 5 8".'
```

`compile` previews the technique ID, capability, arguments, and canonical form as
JSON without invoking it. `run` explicitly invokes a bundled pure technique.
This search returns `1`, the zero-based index of the first `5`, or `null` if absent.

`.mt` programs compose imperatives with named results and conditional branches.
Use `compile-program` to inspect a program and `run-program` to execute it.
See the [program guide](docs/programs.md) for the grammar and host authorization API.

Use `vocabulary` to export versioned technique contracts. The [action guide](docs/actions.md)
covers explicit Thoughtform proposals and the authored evaluation corpus for Hypnosis.

The base package supports Python 3.11+. The optional `engl` grounding extra
requires Python 3.14+: `python -m pip install 'machine-techniques[engl]'`.

See the [command and integration guide](https://github.com/wispsy/machine-techniques/blob/main/docs/commands.md), [development checks](https://github.com/wispsy/machine-techniques/blob/main/docs/native-toolchain.md),
and [implementation plan](IMPLEMENTATION_PLAN.md).
