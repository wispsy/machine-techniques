# Machine Techniques implementation plan

Machine Techniques catalogs reusable problem-solving methods and grounds controlled
English in typed computational contracts. Each technique describes what it does,
when it applies, and how to ask for it. A technique can bind to an existing
implementation. The compiler and catalog work without a language model.

## Ownership

| Project | Responsibility |
| --- | --- |
| Machine Techniques | Technique metadata, executable grammar, semantic grounding, and invocation preview |
| Hidden Moves | Capability definitions, binding, schemas, and dispatch |
| engl | General English syntax and morphology |
| Function Sequence | Composition and execution of structured plans |
| Thoughtform | Reasoning and action selection |
| Thoughtformula | Model training and inference primitives |
| Hypnosis | Curriculum and evaluation |

Project 36 tracks the queue at <https://github.com/orgs/wispsy/projects/36>.
Repository issues track acceptance and dependency order.

## 0.1.0 · Typed imperative invocation

The first release supports a single imperative from a catalog of explicitly
registered techniques. Each construction has a canonical form, optional alternate
forms, and named scalar arguments. Input is bounded. Unsupported constructs,
ambiguous matches, and invalid arguments produce diagnostics. Examples use pure
text and search techniques and execute locally.

`analyze` identifies syntactic matches. `resolve` selects one technique and
validates its arguments using the Hidden Moves schema. `compile` creates an
immutable, catalog-bound preview of that invocation. `execute` requires the host
to supply a per-invocation authorization decision over the full preview.
Capability binding, input conversion, invocation, and result serialization
remain in Hidden Moves. Programs, environmental references, model integrations,
and automatic selection of installed providers are later milestones.

### MT-01 · Establish the package and project roadmap

Dependencies: none.

- Set the release scope, architecture, and issue queue.
- Establish MIT licensing, a Python 3.11 floor, and the distribution and import names.
- Produce an installable source-layout package using Wispsy's published build backend.

### MT-02 · Compile imperatives against typed technique definitions

Dependencies: MT-01.

- Define technique metadata and register vocabulary against a selected Hidden Moves catalog.
- Implement bounded matching and distinct analysis, resolution, and compilation operations.
- Validate scalar arguments against capability schemas and expose structured previews.
- Reject unsupported syntax, ambiguity, registration mismatches, invalid plans, and denied calls.
- Verify that compilation and denied execution leave a recording capability untouched.

### MT-03 · Ship a technique catalog and command-line interface

Dependencies: MT-02.

- Ship deterministic text and ordered-search techniques with documented contracts.
- Expose catalog discovery, analysis, compile-to-JSON, and explicit execution through the CLI.
- Demonstrate binding a preexisting Python function and show where the host supplies policy.
- Provide actionable errors and verify installed CLI and library behavior.

### MT-04 · Qualify and publish 0.1.0

Dependencies: MT-03.

- Run conformance on the supported Python floor and a current interpreter.
- Build and check both distributions, then qualify each through an isolated installation.
- Require a version tag at reviewed main and publish via GitHub Actions Trusted Publishing.
- Confirm the PyPI hashes and an installed smoke test, and record results in the tracking issue.

## 0.2 · Linguistic grounding

The core command grammar and reference API retain the Python 3.11 floor.
The optional `engl` integration reads reviewed lexical and dependency records on
Python 3.14+. Hosts supply reference entities, focus, and the current context for
execution. Compiled plans carry their resolved identities for authorization.

### MT-05 · Ground more English constructions using engl

Dependencies: MT-04.

- Evaluate engl's public syntax and morphology APIs against the imperative corpus.
- Add possessive and verb-only constructions with explicit ambiguity diagnostics.
- Preserve canonical output and keep command semantics in Machine Techniques.
- Ship conformance cases for assertions, questions, prohibitions, and quoted instructions.

### MT-06 · Resolve references against explicit context

Dependencies: MT-05.

- Resolve aliases and pronouns against a caller-supplied set of typed entities.
- Require clarification for missing or ambiguous entities and preserve provenance in previews.
- Test stale context, explicit names, and ambiguous references.

## 0.3 · Compositional language

### MT-07 · Lower programs into Function Sequence

Dependencies: MT-06.

- Define the first .mt grammar for sequences, named results, and conditional branches.
- Lower accepted programs to Function Sequence and preserve per-action authorization.
- Add bounded iteration only with a defined iteration budget and conformance for termination.

## 0.4 · Reasoning and evaluation

### MT-08 · Export vocabulary and evaluate explicit model actions

Dependencies: MT-07.

- Export stable schemas and canonical examples for consumer-owned tools.
- Give Thoughtform a restricted action interface and Hypnosis a reproducible evaluation corpus.
- Measure compile validity, semantic agreement, and policy handling independently of model judgment.

## 0.5+ · Reusable programs and interoperability

### MT-09 · Specify reusable programs and portable contracts

Dependencies: MT-08.

- Design persistent references, versioned program contracts, and portable workflow representation.
- Define compatibility and conformance rules before extending the execution language.
- Assess Astree when programs need a shared representation for traversal and transformation.
