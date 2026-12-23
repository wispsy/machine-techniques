# Development checks

The base package supports Python 3.11 and later. Use an isolated development
environment with evok 0.9.0 and evok-build 0.2.0 installed.

On Python 3.11, qualify the core floor and the declared backend:

```sh
ev install --group spec
ev exec -m unittest discover -s tests -v
ev build --backend declared
```

On Python 3.14, use the optional engl profile and peaches 0.8.0:

```sh
ev install --group engl-test --group conformance --group spec
ev exec -m peaches check --target-version 3.11 src tests scripts
ev exec -m peaches lint --target-version 3.11 src tests scripts
ev exec -m peaches test tests --backend unittest
```

Peaches does not run on the Python 3.11 floor, so that profile runs the same
unittest suite directly. Use separate checkouts or remove the generated evok
environment before switching interpreters.

The `spec` group supplies Draft 2020-12 validation for the portable program
records. Managed qualification installs these test dependencies in its
temporary environments after checking the installed package and CLI.

The GitHub conformance workflow is manual, for `main` only. Pushes and pull
requests do not dispatch hosted jobs. Routine verification is local; this
repository is not yet enrolled in the private qualification App. Release
qualification and PyPI publishing remain separate.
