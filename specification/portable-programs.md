# Portable `.mt` program contracts, version 1

A portable program is a passive JSON record for reviewing and transferring a
reusable `.mt` definition between hosts. The record carries source, the checked
workflow, the contracts for every potential call, and the program's declared
identity and outputs. The [format 1 schema](portable-program-v1.schema.json)
defines its structure. The rules below also apply to any conforming reader.

## Record and identity

| Member | Meaning |
| --- | --- |
| `format` | `machine-techniques.program/v1` for this record format |
| `language` | `mt/v1` for the bounded [program grammar](../docs/programs.md) |
| `program` | Stable `id` and opaque `version` of the reusable definition |
| `catalog` | Exact catalog `id` and `version` |
| `reference_space` | Host-owned persistent namespace or `null` for a reference-free program |
| `source` | Original `.mt` source as a UTF-8-compatible JSON string |
| `contracts` | One snapshot per technique used in any branch, sorted by technique ID |
| `workflow` | Ordered `steps` and the `outputs` available to a caller |

Publishers choose the program identifier in their own namespace. Advance the
program version when changing its checked workflow, selected contracts,
persistent bindings, or outputs. Hosts bind a requested program identity to a
trusted copy or approval independently of the record's self-declared identity.
Versions are opaque strings compared for equality.

A contract entry uses the `technique` and `capability` snapshots from
`TechniqueCatalog.contract()` and adds `effects` and `annotations` from the
checked action. The technique snapshot carries its revision, command forms,
and reference slots. The capability snapshot carries its revision and input
and output schemas. Every use of a technique shares its one snapshot. An exact
match includes schema content and the order of arrays. Publishers advance the
appropriate revision for behavior changes that schemas cannot describe,
including provider defaults or an implementation replacement.

## Workflow and values

`workflow.steps` contains `call` or `if` nodes in source order. A `call` selects a
technique, optionally names its result, and maps bound slot names to one of
these tagged expressions.

| Example | Meaning |
| --- | --- |
| `{"literal":{"type":"string","value":"draft"}}` | A scalar present in the source |
| `{"result":"words"}` | An earlier named result in the current lexical scope |
| `{"entity":{"kind":"document","id":"draft","version":"7"}}` | An entity in the record's reference space |

An `if` node carries a `test` with an earlier `result` and a tagged `equals`
scalar. Its ordered `then` block has at least one node. Its `else` block is empty
when there is no alternative. Both arms see the enclosing scope. Each arm's
local names stay in that arm. `workflow.outputs` maps each top-level named
result to its sorted, unique declared scalar types. Unnamed results and
branch-local names are omitted from the outputs. Result use, equality, and
argument compatibility follow `mt/v1`.

Scalar tags are `string`, `integer`, `number`, `boolean`, and `null`. An integer
uses a JSON integer in the interoperable range of −(2⁵³−1) through 2⁵³−1. A
`number` uses a decimal **string** containing a fractional part or exponent.
Readers convert it using round-to-nearest binary64 and require a finite result.
Compare its value at binary64 precision, including the sign of zero. The tag
distinguishes a number such as `1.0` from the integer `1`, even on hosts with
one numeric type. Program conditions still use `mt/v1` equality. A `null`,
boolean, or string uses the corresponding JSON value.

## Persistent references

The destination host selects the reference space and supplies the current
`ReferenceContext` with an authoritative revision for each referenced
`(kind, id)` pair. The persistent identity comprises space, kind, ID, and
revision. Revisions must change when the entity's authoritative scalar value
or its meaning changes. A publisher can retain a revision through a rename
when the source expression still resolves to the same entity.

The workflow records the persistent identity for each reference slot. Its
resolved capability value comes from the current host context. Names, aliases,
and pronouns remain in the source for re-grounding. A same-name entity, a moved
focus, a missing revision, or a different reference space cannot substitute
for the original binding. Two entities that carry identical scalar values still
have separate identities. When any action uses a reference, the record requires
a non-null reference space. A reference-free record uses `null`.

Source can contain literal values, comments, and entity expressions. Handle the
record under the same storage and sharing policy as the source.

## Compatibility and conformance

1. Decode strict UTF-8 JSON without a byte-order mark. Reject duplicate keys,
   nonfinite values, unsafe integer magnitudes, unpaired surrogates, documents
   above 1 MiB, or nesting above 64 arrays and objects. Validate the schema
   and fail on unknown formats, language versions, and record fields.
2. Check the program identity against the host's requested definition. Select
   the trusted catalog and, where required, the reference space and current
   entity revisions explicitly. The record carries no provider locator or grant.
3. Compile the source in the selected catalog and current reference context.
   Apply the existing limits of 32,768 source characters, 64 statements across
   all arms, and eight branch levels. Match the exact set of checked techniques
   and their contract snapshots, including those on paths that may never run.
4. Project the fresh plan into the tagged workflow, matching the persisted
   entities against current IDs and revisions. Compare all ordered statements,
   branches, named results, literal types, argument references, and output
   types. Ignore object-member order. Diagnostic source lines and canonical
   display text are derived from source. A mismatch requires a fresh record
   and review. Keep migration explicit across format, language, catalog, or
   binding revisions.
5. Treat the freshly checked plan as an execution candidate. The host still
   supplies its current authorization decision before each reached action.
   A record can be inspected without activating a provider or running a move.

Conformance covers decoding and shape validation, a projection of the current
compiler's preview, exact contract and reference matching, and authorization
at the existing execution boundary. Record compatibility is a structural
comparison. A content hash alone grants neither trust nor execution approval.

The [word-search record](examples/word-search.json) shows a typed condition,
an earlier-result argument, and a branch-local result. The [document-heading
record](examples/document-heading.json) shows persistent references across
both a focused pronoun and an alias. The portable specification suite checks
these records and their incompatible variants with the development `spec`
dependency group.

## Function Sequence and Astree

Function Sequence owns execution, result flow, and recovery. Its schema-2
workflow describes a linear list of operation steps, so the `.mt` record retains
the branch tree and persistent reference rules as Machine Techniques data.
Saved programs describe reusable definitions. Progress, retry, and checkpoint
identities belong to the execution layer.

Astree can traverse the JSON structure of a record on Python 3.14. Its current
adapters cover structural data and language trees. Machine Techniques retains
its typed `.mt` parser and Python 3.11 floor. An Astree inspection adapter can
use the documented `steps` tree when a consumer needs traversal or transforms.
Apply the strict decoding and record validation rules before generic traversal.
Any transformed record must pass the same compile-and-compare checks.
