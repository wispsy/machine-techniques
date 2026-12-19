"""Derive an explicit command form from a reviewed engl imperative."""

from __future__ import annotations

import sys
from collections.abc import Mapping

from .grammar import Pattern

if sys.version_info < (3, 14):
    raise ImportError(
        "Engl grounding requires Python 3.14+ and the machine-techniques[engl] extra."
    )

try:
    from engl import Lexeme, Sentence
except ModuleNotFoundError as error:
    if error.name != "engl":
        raise
    raise ImportError(
        "Install machine-techniques[engl] to use Engl grounding."
    ) from error


def imperative_form(
    lexeme: Lexeme,
    example: Sentence,
    *,
    slots: Mapping[int, str],
) -> str:
    """Replace selected basic token IDs in a positive imperative with slot names."""
    if not example.tokens or example.multiwords or example.empty_nodes:
        raise ValueError("Use a basic imperative without multiword or empty nodes.")
    root = example.tokens[0]
    if (
        root.head != 0
        or root.upos != "VERB"
        or ("Mood", "Imp") not in root.features
        or lexeme.upos != "VERB"
        or root.lemma.casefold() != lexeme.lemma.casefold()
    ):
        raise ValueError(
            "The first token must be an imperative root for the supplied verb."
        )
    forms = {lexeme.lemma.casefold()}
    forms.update(
        form.text.casefold() for form in lexeme.forms if "imperative" in form.tags
    )
    if root.form.casefold() not in forms:
        raise ValueError(
            "The root form is absent from the supplied verb's imperative vocabulary."
        )

    words = []
    used_slots = set()
    for index, token in enumerate(example.tokens):
        relation = token.relation.partition(":")[0]
        if (
            relation
            in {
                "nsubj",
                "csubj",
                "advcl",
                "acl",
                "ccomp",
                "xcomp",
                "conj",
                "parataxis",
                "neg",
            }
            or ("Polarity", "Neg") in token.features
            or token.form.casefold() in {"not", "never", "n't", "n’t"}
        ):
            raise ValueError("Use a single positive imperative clause.")
        if token.upos == "PUNCT":
            if token.form == "." and index == len(example.tokens) - 1:
                continue
            raise ValueError("Only a final period is supported in annotated examples.")
        if token.form in ("'s", "’s"):
            if (
                relation == "case"
                and token.head in used_slots
                and index
                and token.head == example.tokens[index - 1].token_id
            ):
                words[-1] += "'s"
                continue
            raise ValueError("Put the possessive marker directly after its slot.")
        if token.token_id in slots:
            if index == 0:
                raise ValueError("Keep the imperative root as a literal word.")
            used_slots.add(token.token_id)
            words.append("{" + slots[token.token_id] + "}")
        else:
            if not token.form or any(character.isspace() for character in token.form):
                raise ValueError("Every literal must occupy a single basic token.")
            words.append(token.form)
    if used_slots != slots.keys():
        raise ValueError("Slots must refer to supported basic tokens.")
    template = " ".join(words) + "."
    pattern = Pattern.from_template(template)
    if pattern.slots != frozenset(slots.values()):
        raise ValueError("Supply one valid argument name per slot.")
    return template
