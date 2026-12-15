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
