"""Helpers for normalizing Greek text."""

from __future__ import annotations

import unicodedata


def get_text_without_diacritics(text: str) -> str:
    """Return *text* with Greek diacritics removed.

    The original string is not modified. Decomposition is performed with NFD,
    combining marks are removed, and the result is normalized back to NFC.
    """
    decomposed = unicodedata.normalize("NFD", text)
    without_diacritics = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )
    return unicodedata.normalize("NFC", without_diacritics)


def get_greek_nfc_normalised(text: str) -> str:
    """Return *text* normalized to NFC form.

    The original string is not modified.
    """
    return unicodedata.normalize("NFC", text)


def _normalise_for_lexicographic_comparison(text: str) -> str:
    """Return a normalized key for dictionary-style Greek lexicographic comparison."""
    normalized = get_text_without_diacritics(get_greek_nfc_normalised(text))
    normalized = normalized.casefold().strip()
    # Final sigma is the same letter as sigma; normalize it so ordering is stable.
    return normalized.replace("ς", "σ")


def lexic_leq(word_a: str, word_b: str) -> bool:
    """Return whether *word_a* comes before or at the same position as *word_b*.

    This implements ``<=`` for dictionary-style (lexicographic) ordering of Greek
    words. Both inputs are normalized before comparison so differences that do not
    affect alphabetical order are ignored:

    - Unicode is normalized to NFC, then decomposed so diacritics/combining marks
      (such as tonos and dialytika) can be removed.
    - Text is casefolded for case-insensitive comparison.
    - Final sigma (``ς``) is treated as regular sigma (``σ``).
    - Leading and trailing whitespace is ignored.

    After this normalization, the two values are compared with Python's standard
    string comparison. This matches Greek alphabetical order for normalized Greek
    letters.
    """
    return _normalise_for_lexicographic_comparison(
        word_a
    ) <= _normalise_for_lexicographic_comparison(word_b)
