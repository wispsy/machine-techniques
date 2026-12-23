# `.mt` programs

A `.mt` file contains one statement per line. An action uses an ordinary
registered imperative. Add `let name =` to bind its result, and write `$name`
as a whole argument token in a later action. Quoted `$name` is ordinary text.

```text
let greeting = Uppercase "hello there".
let words = Count words in $greeting.
if $words == 2:
    Find $words in "0 1 2".
else:
    Uppercase "unexpected count".
```

An `if` compares an earlier result with a JSON scalar. Each branch contains
at least one statement and starts four spaces deeper than its header. `else:`
is optional. A branch sees names from its enclosing scope. Names declared in
a branch remain local to that branch. Names are case-sensitive, contain up to
64 ASCII letters, digits, or underscores, and start with a letter or underscore.
A name can be bound once within its visible scope.

Blank lines and full-line `#` comments are allowed. A program accepts up to
32,768 characters, 64 statements across all branches, and eight levels of
conditional nesting. The grammar supports finite sequences and conditions.

`machine_techniques.program.parse_program(source)` returns immutable syntax with
source line numbers. Parsing checks syntax and lexical scope without consulting
a catalog or running actions.
