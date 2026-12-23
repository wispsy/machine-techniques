"""Deterministic text and ordered-search techniques."""

import re
from bisect import bisect_left
from itertools import pairwise

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from .catalog import CatalogIdentity, Technique, TechniqueCatalog


def uppercase(text: str) -> str:
    """Convert text to Unicode uppercase."""
    return text.upper()


def count_words(text: str) -> int:
    """Count whitespace-separated words."""
    return len(text.split())


def find_integer(value: int, ordered: str) -> int | None:
    """Return the first index of a value in an ordered list of decimal integers."""
    words = ordered.split()
    if any(re.fullmatch(r"[+-]?[0-9]+", word) is None for word in words):
        raise ValueError(
            "The ordered list must contain whitespace-separated decimal integers."
        )
    values = [int(word) for word in words]
    if any(left > right for left, right in pairwise(values)):
        raise ValueError("The integer list must be sorted in ascending order.")
    index = bisect_left(values, value)
    return index if index < len(values) and values[index] == value else None


_TECHNIQUES = (
    Technique(
        id="text.uppercase",
        move="text.uppercase",
        description="Convert text to Unicode uppercase.",
        canonical="Uppercase {text}.",
        forms=("Convert {text} to uppercase.",),
        applicable_to=("text transformation",),
        effects=("pure",),
        deterministic=True,
        version="1",
        examples=('Uppercase "Straße".',),
        complexity="Linear in the input and output length.",
        resources=("Allocates a new Unicode string.",),
        alternatives=("Use Unicode case folding for caseless comparison.",),
    ),
    Technique(
        id="text.count_words",
        move="text.count_words",
        description="Count whitespace-separated words.",
        canonical="Count words in {text}.",
        forms=("Count {text}'s words.", "Count {text}."),
        applicable_to=("text analysis",),
        effects=("pure",),
        deterministic=True,
        version="1",
        examples=('Count words in "two words".',),
        complexity="Linear in the length of the input text.",
        resources=("Stores whitespace-delimited substrings before counting.",),
        alternatives=(
            "Use language-aware segmentation when whitespace does not mark word boundaries.",
        ),
    ),
    Technique(
        id="search.binary",
        move="search.find_integer",
        description="Find the first index of a value in a sorted list of decimal integers.",
        canonical="Find {value} in {ordered}.",
        preconditions=("The whitespace-separated list is sorted in ascending order.",),
        applicable_to=("ordered search",),
        effects=("pure",),
        deterministic=True,
        version="1",
        examples=('Find 5 in "2 5 5 8".',),
        complexity=(
            "Linear parsing and order validation, followed by logarithmic search "
            "in the number of values."
        ),
        resources=("Stores the parsed decimal integers in memory.",),
        alternatives=(
            "Use a linear scan for unsorted input or binary search over an already "
            "validated list for repeated queries.",
        ),
    ),
)


def builtin_catalog() -> TechniqueCatalog:
    """Construct an explicit selection of the bundled pure capabilities."""
    moves = Moves()
    moves.learn(uppercase, namespace="text")
    moves.learn(count_words, namespace="text")
    moves.learn(find_integer, namespace="search")
    return TechniqueCatalog(
        CapabilityCatalog(moves, [item.move for item in _TECHNIQUES]),
        _TECHNIQUES,
        identity=CatalogIdentity("machine-techniques.builtin", "1"),
        capability_versions={item.move: "1" for item in _TECHNIQUES},
    )
