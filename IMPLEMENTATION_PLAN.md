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

### MT-10 · Check canonical replay and expand grammar conformance

Dependencies: MT-06.

- Check each canonical sentence in the same catalog and reference context.
- Report whether replay recovers the same technique, typed arguments, and entity
  identities. Preserve the display sentence when replay is ambiguous or impossible.
- Exercise a bounded corpus covering Unicode, quoting, possessives, numbers,
  ambiguity, and reference collisions.

### MT-11 · Expose structured diagnostics and integration requirements

Dependencies: MT-10.

- Carry machine-readable candidates, reference identities, and compilation
  error context across the Python API and CLI.
- Explain how to use the optional engl integration when the interpreter or
  dependency is unavailable.
- Describe the distinction between descriptive technique metadata, input schema
  checks, capability-specific preconditions, and host authorization.

### MT-12 · Adopt Evok for CI and distribution qualification

Dependencies: MT-11.

- Use a published and pinned Evok toolchain to provision and run the Python
  3.11 core and the Python 3.14 engl integration.
- Build the release distributions with Evok and exercise clean installs.
- Keep the existing Trusted Publishing identity and exact main-tip release gate.

### MT-13 · Qualify and publish 0.2.0

Dependencies: MT-12.

- Merge the checked 0.2 hardening stack and verify final main.
- Publish the verified tag through the release workflow, then compare the PyPI
  files and attestations against the release receipt and smoke-test registry installs.

## 0.3 preparation · Catalog contracts and shared qualification

### MT-14 · Define versioned catalog and capability contracts

Dependencies: MT-13.

- Define versioned catalog, technique, and capability identities for persistent plans.
- Specify compatibility, provenance, and stale-contract checks before portable
  plans can execute.

### MT-16 · Enroll in managed Wispsy qualification

Dependencies: MT-13.

- Integrate with the shared Wispsy qualification process and its supported
  OS, Python, and optional-dependency matrix.
- Qualify installed artifacts and record evidence for each supported target.

## 0.3 · Compositional language

### MT-07 · Lower programs into Function Sequence

Dependencies: MT-14.

- Define the first .mt grammar for sequences, named results, and conditional branches,
  including typed variables, scope, and inspectable effects.
- Lower accepted programs to Function Sequence and preserve per-action authorization.
- Keep the first grammar finite. Iteration requires a separate budget and termination contract.

## 0.4 · Reasoning and evaluation

### MT-08 · Export vocabulary and evaluate explicit model actions

Dependencies: MT-07.

- Export stable schemas and canonical examples for consumer-owned tools.
- Give Thoughtform a restricted action interface and Hypnosis a reproducible evaluation corpus.
- Start with a small authored curriculum for recognition, selection, expression,
  grounding, and correction. Add composition when .mt programs are supported.
- Measure compile validity, semantic agreement, and policy handling independently of model judgment.

## Technique knowledge and selection

### MT-15 · Define structured technique discovery and suitability

Dependencies: MT-14.

- Define searchable applicability, input and output types, effects, and descriptive
  complexity, resource requirements, and trade-offs.
- Build a small corpus of computational methods with examples and alternatives.
- Qualify selection independently of command grounding and execution.

## 0.5+ · Reusable programs and interoperability

### MT-09 · Specify reusable programs and portable contracts

Dependencies: MT-08, MT-15.

- Design persistent references, versioned program contracts, and portable workflow representation.
- Define compatibility and conformance rules before extending the execution language.
- Assess Astree when programs need a shared representation for traversal and transformation.
