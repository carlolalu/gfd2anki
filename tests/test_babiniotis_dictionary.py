"""Unit tests for BabiniotisDictionary page-range lookup."""

from __future__ import annotations

import pytest

from gfd2anki.babiniotis_dictionary import BabiniotisDictionary, CornerGuideWord

SECTION_START_PAGE = 10
SECTION_END_PAGE = 20


@pytest.fixture
def dictionary() -> BabiniotisDictionary:
    """Return a dictionary with a synthetic index; no PDF is opened."""
    dictionary = BabiniotisDictionary.__new__(BabiniotisDictionary)
    dictionary.letter_page_ranges = {"Α": (SECTION_START_PAGE, SECTION_END_PAGE)}
    dictionary.index_words_by_letter = {
        "Α": [
            CornerGuideWord("αβ", "l", 11),
            CornerGuideWord("αγ", "r", 11),
            CornerGuideWord("αδ", "l", 12),
            CornerGuideWord("αε", "r", 13),
            CornerGuideWord("αζασ", "l", 14),
            CornerGuideWord("αζαυ", "r", 14),
        ]
    }
    return dictionary


@pytest.mark.parametrize(
    ("searched_word", "expected_range"),
    [
        pytest.param("αβ", (11, 12), id="exact-left-corner"),
        pytest.param("ΑΒ", (11, 12), id="exact-left-corner-case-insensitive"),
        pytest.param("άβ", (11, 12), id="exact-left-corner-without-diacritics"),
        pytest.param("αγ", (11, 13), id="exact-right-corner"),
        pytest.param("αα", (SECTION_START_PAGE, 12), id="before-first-guide-word"),
        pytest.param("αβγ", (11, 12), id="between-guide-words-same-page"),
        pytest.param("αγα", (11, 13), id="between-guide-words-adjacent-pages"),
        pytest.param("αδε", (12, 14), id="between-left-and-right-on-different-pages"),
        pytest.param("αζας", (14, 15), id="exact-left-corner-final-sigma"),
        pytest.param("αωΩΩ", None, id="after-last-guide-word"),
    ],
)
def test_page_range_for_word(
    dictionary: BabiniotisDictionary,
    searched_word: str,
    expected_range: tuple[int, int] | None,
) -> None:
    assert dictionary.page_range_for_word(searched_word) == expected_range


def test_page_range_for_empty_word_raises(dictionary: BabiniotisDictionary) -> None:
    with pytest.raises(ValueError, match="empty word"):
        dictionary.page_range_for_word("")


def test_page_range_for_unsupported_corner_raises(
    dictionary: BabiniotisDictionary,
) -> None:
    dictionary.index_words_by_letter["Α"] = [
        CornerGuideWord("αβ", "x", 11)  # type: ignore[arg-type]
    ]

    with pytest.raises(ValueError, match="Unsupported corner value"):
        dictionary.page_range_for_word("αβ")
