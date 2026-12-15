"""Helpers for looking up entries in a Babiniotis dictionary PDF."""

from __future__ import annotations

from pathlib import Path

from gfd2anki import greek_text_processing as greek


class BabiniotisDictionary:
    """Helper for retrieving information from a Babiniotis dictionary PDF."""

    def __init__(self, pdf_path: Path) -> None:
        self.pdf_path = pdf_path
        # Human page numbers (1-based, first PDF page = 1) converted to Python 0-based indexes.
        # "ΤΟ ΛΕΞΙΚΟ" starts at the same human page as "Α" (38).
        # "Λεξικογραφικό Επίμετρο" starts at human page 2004 and is used as the upper bound for "Ω".
        self.letter_page_ranges: dict[str, tuple[int, int]] = {
            "Α": (37, 333),
            "Β": (333, 390),
            "Γ": (390, 445),
            "Δ": (445, 535),
            "Ε": (535, 701),
            "Ζ": (701, 716),
            "Η": (716, 734),
            "Θ": (734, 761),
            "Ι": (761, 792),
            "Κ": (792, 978),
            "Λ": (978, 1026),
            "Μ": (1026, 1157),
            "Ν": (1157, 1204),
            "Ξ": (1204, 1228),
            "Ο": (1228, 1291),
            "Π": (1291, 1521),
            "Ρ": (1521, 1556),
            "Σ": (1556, 1729),
            "Τ": (1729, 1817),
            "Υ": (1817, 1859),
            "Φ": (1859, 1919),
            "Χ": (1919, 1976),
            "Ψ": (1976, 1994),
            "Ω": (1994, 2002),
        }

    def page_range_for_letter(self, letter: str) -> tuple[int, int]:
        """Return the (start, end_exclusive) 0-based page range for *letter*."""
        try:
            return self.letter_page_ranges[letter]
        except KeyError as exc:
            raise ValueError(
                f"Unsupported Babiniotis letter section: {letter!r}"
            ) from exc

    def page_range_for_word(self, word: str) -> tuple[int, int]:
        """Return the (start, end_exclusive) 0-based page range for *word*."""
        normalized = greek.get_greek_nfc_normalised(word).strip()
        if not normalized:
            raise ValueError("Cannot determine Babiniotis page range for an empty word")

        initial = greek.get_text_without_diacritics(normalized[0]).upper()
        return self.page_range_for_letter(initial)
