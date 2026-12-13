"""Helpers for interpreting dictionary part-of-speech strings."""

from __future__ import annotations

NOUN_MARKERS = ("m", "f", "n", "mpl", "fpl", "npl")

ARTICLES_BY_NOUN_MARKER = {
    "m": "ο/ένας",
    "f": "η/μία",
    "n": "το/ένα",
    "mpl": "οι/—",
    "fpl": "οι/—",
    "npl": "τα/—",
}


def split_part_of_speech(part_of_speech: str) -> list[str]:
    """Split a part-of-speech string into its individual tokens."""
    return [
        token.strip()
        for part in part_of_speech.split(";")
        for token in part.split("/")
        if token.strip()
    ]


def is_adjective(part_of_speech: str) -> bool:
    return "adj" in part_of_speech


def is_noun(part_of_speech: str) -> bool:
    tokens = set(split_part_of_speech(part_of_speech))
    return any(marker in tokens for marker in NOUN_MARKERS)


def is_verb(part_of_speech: str) -> bool:
    return "vb" in part_of_speech


def is_adverb(part_of_speech: str) -> bool:
    return "adv" in part_of_speech


def get_noun_articles(part_of_speech: str) -> str:
    """Return the definite/indefinite article pair(s) for a noun."""
    if not is_noun(part_of_speech):
        return ""

    tokens = set(split_part_of_speech(part_of_speech))
    return " / ".join(
        ARTICLES_BY_NOUN_MARKER[marker] for marker in NOUN_MARKERS if marker in tokens
    )
