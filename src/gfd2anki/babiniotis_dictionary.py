"""Helpers for looking up entries in a Babiniotis dictionary PDF."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pymupdf

from gfd2anki import greek_text_processing as greek


@dataclass(frozen=True)
class CornerGuideWord:
    """Guide word from a page corner, stored as a lexicographic comparison key."""

    word: str
    corner: Literal["l", "r"]
    page_index: int

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this guide word."""
        return {
            "word": self.word,
            "corner": self.corner,
            "page_index": self.page_index,
        }


@dataclass(frozen=True)
class WordLookup:
    """Forms involved in resolving a word lookup in Babiniotis.

    ``input_word`` is the word as supplied by the caller, ``search_word`` is the
    normalized word actually used for the lookup, and ``comparison_key`` is the
    accent-insensitive form used for guide-word ordering.
    """

    input_word: str
    search_word: str
    comparison_key: str


def prepare_word_lookup(word: str) -> WordLookup:
    """Return the input, search, and comparison forms for a word lookup.

    Dictionary headwords are assumed to be lowercase (with accents as printed),
    so search_word deliberately preserves case for case-sensitive matching.
    comparison_key handles case- and diacritic-insensitive guide-word ordering.
    Uppercase or accentless all-caps input is currently unsupported.
    """
    search_word = greek.get_greek_nfc_normalised(word).strip()

    return WordLookup(
        input_word=word,
        search_word=search_word,
        comparison_key=greek.get_lexicographic_comparison_key(search_word),
    )


def prepare_verb_lookup(verb: str) -> WordLookup:
    """Return the input, search, and comparison forms for a verb lookup."""
    word_lookup = prepare_word_lookup(verb)
    search_word = word_lookup.search_word
    if not search_word.endswith("άω"):
        return word_lookup

    search_word = search_word[:-2] + "ώ"
    return WordLookup(
        input_word=word_lookup.input_word,
        search_word=search_word,
        comparison_key=greek.get_lexicographic_comparison_key(search_word),
    )


class BabiniotisDictionary:
    """Helper for retrieving information from a Babiniotis dictionary PDF."""

    def __init__(self, pdf_path: Path, debug: bool = False) -> None:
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
        self.index_words_by_letter: dict[str, list[CornerGuideWord]] = {}
        self.__build_index_words(debug)

    def page_range_for_letter(self, letter: str) -> tuple[int, int]:
        """Return the (start, end_exclusive) 0-based page range for *letter*."""
        try:
            return self.letter_page_ranges[letter]
        except KeyError as exc:
            raise ValueError(
                f"Unsupported Babiniotis letter section: {letter!r}"
            ) from exc

    @staticmethod
    def python_page_range_to_human(page_range: tuple[int, int]) -> tuple[int, int]:
        """Convert a 0-based [start, end_exclusive) range to 1-based [start, end]."""
        start_index, end_index_exclusive = page_range
        if start_index < 0 or end_index_exclusive < start_index:
            raise ValueError(f"Invalid 0-based page range: {page_range!r}")
        if start_index == end_index_exclusive:
            raise ValueError(f"Empty 0-based page range: {page_range!r}")
        return (start_index + 1, end_index_exclusive)

    def guide_words_for_page_range(
        self, page_range: tuple[int, int]
    ) -> list[CornerGuideWord]:
        """Return the guide words found on pages in a 0-based page range.

        The range is ``(start, end_exclusive)``. Results are ordered by page,
        then by corner (left before right).
        """
        start_page, end_page_exclusive = page_range
        if start_page < 0 or end_page_exclusive < start_page:
            raise ValueError(f"Invalid 0-based page range: {page_range!r}")

        return sorted(
            (
                guide_word
                for guide_words in self.index_words_by_letter.values()
                for guide_word in guide_words
                if start_page <= guide_word.page_index < end_page_exclusive
            ),
            key=lambda guide_word: (guide_word.page_index, guide_word.corner),
        )

    def page_range_for_word(self, word_lookup: WordLookup) -> tuple[int, int] | None:
        """Return the 0-based page range where *word_lookup* is expected.

        The range is expressed as ``(start, end_exclusive)``, using Python/page-index
        semantics. The lookup finds the first guide word ``ceiling_guide_word`` that
        is lexicographically >= the lookup's comparison key.

        Special cases, handled in this order:

        - If no guide word is >= the lookup, return ``None``.
        - If the lookup is the same as ``ceiling_guide_word`` and the ceiling is a
          left-corner guide word, the word is on that page: ``(p, p + 1)``.
        - If the lookup is the same as ``ceiling_guide_word`` and the ceiling is a
          right-corner guide word, the word may spill onto the next page:
          ``(p, p + 2)``.

        Otherwise the lookup lies between ``floor_guide_word`` (the guide word
        immediately before the ceiling) and ``ceiling_guide_word``, so the range is
        ``(floor.page_index, ceiling.page_index + 1)``. If the ceiling is the first
        guide word of the letter section, the section's first page is used as the
        floor.

        Comparisons use the precomputed comparison keys, so "same word" ignores
        diacritics, case and final sigma.
        """
        comparison_key = word_lookup.comparison_key
        if not comparison_key:
            raise ValueError("Cannot determine Babiniotis page range for an empty word")

        initial = comparison_key[0].upper()
        # Some PDF extractions confuse visually identical Greek/Latin glyphs.
        # A common case is capital Greek Nu ('Ν', U+039D) being extracted as Latin
        # 'V' (U+0056), e.g. "να" -> "Va" after uppercasing the initial. That makes
        # section lookup fail because 'V' is not a Babiniotis Greek-letter section.
        if initial == "V":
            initial = "Ν"

        if initial == "O":
            initial = "Ο"

        section_start_index, _section_end_index = self.page_range_for_letter(initial)
        guide_words = self.index_words_by_letter[initial]

        # Advance while the lookup is strictly after the current guide word.
        index = 0
        while index < len(guide_words) and guide_words[index].word < comparison_key:
            index += 1

        # No guide word is >= the lookup: it is after the last guide word.
        if index >= len(guide_words):
            return None

        ceiling_guide_word = guide_words[index]
        ceiling_page_index = ceiling_guide_word.page_index
        ceiling_corner = ceiling_guide_word.corner
        if ceiling_corner not in ("l", "r"):
            raise ValueError(
                f"Unsupported corner value {ceiling_corner!r} for guide word "
                f"{ceiling_guide_word.word!r} (page_index={ceiling_page_index})"
            )

        search_word_is_ceiling_word = comparison_key == ceiling_guide_word.word
        if search_word_is_ceiling_word:
            if ceiling_corner == "l":
                return (ceiling_page_index, ceiling_page_index + 1)
            return (ceiling_page_index, ceiling_page_index + 2)

        if index == 0:
            floor_page_index = section_start_index
        else:
            floor_guide_word = guide_words[index - 1]
            floor_page_index = floor_guide_word.page_index

        return (floor_page_index, ceiling_page_index + 1)

    def to_index_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of the built index data."""
        return {
            "letter_page_ranges": {
                letter: [start_index, end_index]
                for letter, (start_index, end_index) in self.letter_page_ranges.items()
            },
            "index_words_by_letter": {
                letter: [guide_word.to_dict() for guide_word in guide_words]
                for letter, guide_words in self.index_words_by_letter.items()
            },
        }

    def extract_verb_morphology(
        self,
        verb_lookup: WordLookup,
        page_range: tuple[int, int] | None = None,
    ) -> str:
        """Extract morphology for a prepared verb lookup.

        *verb_lookup* must be prepared with :func:`prepare_verb_lookup`. If
        *page_range* is not supplied, it is resolved from the lookup first.
        """
        searched_word = verb_lookup.search_word
        if not searched_word:
            raise ValueError("Cannot extract morphology for an empty verb")

        if page_range is None:
            page_range = self.page_range_for_word(verb_lookup)
        if page_range is None:
            raise ValueError(
                "Could not determine Babiniotis page range for verb: "
                f"{searched_word!r} (input: {verb_lookup.input_word!r}, "
                f"comparison key: {verb_lookup.comparison_key!r})"
            )
        start_page, end_page_exclusive = page_range

        flat: list[str] = []
        with pymupdf.open(self.pdf_path) as doc:
            for page_index in range(start_page, end_page_exclusive):
                page = doc.load_page(page_index)
                for block_text in self.page_block_texts(page):
                    flat.append(greek.get_greek_nfc_normalised(block_text))

        global_haystack = "\n".join(str(item) for item in flat)
        pattern = re.compile(rf"(?<!\S){re.escape(searched_word)}")
        occurrences = [match.start() for match in pattern.finditer(global_haystack)]

        candidates: list[str] = []
        start_markers = (" ρ ", " ρ. ", " μετβ.", " αμετβ.")
        end_markers = ("1.", "}")

        max_candidates = 5
        min_candidate_length = 4
        max_candidate_length = 150
        for index, occ in enumerate(occurrences):
            if len(candidates) > max_candidates:
                break

            search_start = occ + len(searched_word)
            next_occ = (
                occurrences[index + 1]
                if index + 1 < len(occurrences)
                else len(global_haystack)
            )

            start_candidates = [
                idx
                for marker in start_markers
                for idx in [global_haystack.find(marker, search_start, next_occ)]
                if idx != -1
            ]
            if not start_candidates:
                continue
            morph_start = min(start_candidates)

            end_candidates = [
                idx + len(marker)
                for marker in end_markers
                for idx in [global_haystack.find(marker, morph_start, next_occ)]
                if idx != -1
            ]
            morph_end = min(end_candidates) if end_candidates else next_occ
            candidate = global_haystack[morph_start:morph_end].strip()
            if (
                len(candidate) < min_candidate_length
                or len(candidate) > max_candidate_length
            ):
                continue
            candidates.append(candidate)

        return " !!NEXT!! ".join(candidates)

    def __build_index_words(self, debug: bool = False) -> None:
        """Build a per-letter index of upper-corner guide words.

        At least one corner guide word is expected on the topmost header band of
        every page in a letter section except the first page of that section. If
        one side is missing, a warning is printed to stderr.
        """
        self.index_words_by_letter = {letter: [] for letter in self.letter_page_ranges}

        with pymupdf.open(self.pdf_path) as doc:
            for letter, (start_index, end_index) in self.letter_page_ranges.items():
                # The first page of each letter section has no upper-corner guide words.
                for page_index in range(start_index + 1, end_index):
                    page = doc.load_page(page_index)
                    header_line = self._get_top_header_line(page)
                    raw_left_word, raw_right_word = (
                        self._extract_corner_guide_words_from_line(
                            header_line, page.rect
                        )
                    )

                    if raw_left_word is None and raw_right_word is None:
                        if debug:
                            self.__print_debug_diagnostics(
                                page=page,
                                header_line=header_line,
                                letter=letter,
                                page_index=page_index,
                                raw_left_word=raw_left_word,
                                raw_right_word=raw_right_word,
                            )
                        raise ValueError(
                            "Missing both corner guide words "
                            f"(letter={letter!r}, page_index={page_index})"
                        )

                    if raw_left_word is None:
                        print(
                            "Warning: missing left corner guide word "
                            f"(letter={letter!r}, page_index={page_index})",
                            file=sys.stderr,
                        )
                    if raw_right_word is None:
                        print(
                            "Warning: missing right corner guide word "
                            f"(letter={letter!r}, page_index={page_index})",
                            file=sys.stderr,
                        )

                    # Store comparison keys so lookups compare directly against them.
                    if raw_left_word is not None:
                        raw_left_word = self._clean_guide_word(raw_left_word)
                        left_comparison_key = greek.get_lexicographic_comparison_key(
                            raw_left_word
                        )
                        self.index_words_by_letter[letter].append(
                            CornerGuideWord(
                                word=left_comparison_key,
                                corner="l",
                                page_index=page_index,
                            )
                        )

                    if raw_right_word is not None:
                        raw_right_word = self._clean_guide_word(raw_right_word)
                        right_comparison_key = greek.get_lexicographic_comparison_key(
                            raw_right_word
                        )
                        self.index_words_by_letter[letter].append(
                            CornerGuideWord(
                                word=right_comparison_key,
                                corner="r",
                                page_index=page_index,
                            )
                        )

    def __print_debug_diagnostics(
        self,
        *,
        page: pymupdf.Page,
        header_line: dict[str, object],
        letter: str,
        page_index: int,
        raw_left_word: str | None,
        raw_right_word: str | None,
    ) -> None:
        """Print diagnostic details for a page with missing corner guide words.

        The output is emitted only when *debug* is enabled.
        """

        page_height = float(page.rect.height)
        y_max = page_height / 6.0
        print(
            "[debug] Missing both corner guide words "
            f"(letter={letter!r}, page_index={page_index})",
            file=sys.stderr,
        )
        print(
            "[debug] Dumping non-empty page lines with "
            f"y0 <= {y_max:.2f} (top 1/6 of page, "
            f"page_height={page_height:.2f})",
            file=sys.stderr,
        )

        data = page.get_text("dict")
        lines: list[tuple[float, float, str]] = []
        for block in data.get("blocks", []):
            if not isinstance(block, dict):
                continue
            for line in block.get("lines", []):
                if not isinstance(line, dict):
                    continue
                spans = line.get("spans", [])
                if not isinstance(spans, list):
                    continue
                text = "".join(
                    str(span.get("text", ""))
                    for span in spans
                    if isinstance(span, dict)
                ).strip()
                bbox = line.get("bbox")
                if not text or not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                    continue
                y0, x0 = float(bbox[1]), float(bbox[0])
                if y0 <= y_max:
                    lines.append((y0, x0, text))

        for y0, x0, text in sorted(lines, key=lambda t: (t[0], t[1])):
            print(
                f"[debug] y0={y0:7.2f} x0={x0:7.2f} | {text}",
                file=sys.stderr,
            )

        header_spans = header_line.get("spans", [])
        if isinstance(header_spans, list):
            print(
                "[debug] Captured header spans (synthetic top-header line):",
                file=sys.stderr,
            )
            span_items: list[tuple[float, str]] = []
            for span in header_spans:
                if not isinstance(span, dict):
                    continue
                bbox = span.get("bbox")
                if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                    continue
                span_items.append((float(bbox[0]), str(span.get("text", ""))))
            for x0, text in sorted(span_items, key=lambda item: item[0]):
                print(
                    f"[debug]   x0={x0:7.2f} | {text!r}",
                    file=sys.stderr,
                )

        print(
            "[debug] Extracted corner guide words: "
            f"left={raw_left_word!r}, right={raw_right_word!r}",
            file=sys.stderr,
        )

    def page_block_texts(self, page: pymupdf.Page) -> list[str]:
        """Return body block texts in reading order.

        The header band (page number and corner guide words) is stripped. The
        remaining text blocks are ordered as two columns: left column top-to-bottom,
        then right column top-to-bottom. Each returned string is the plain text of
        one block.
        """
        upper_most_y, header_lines = self._get_top_header_band_lines(page)
        header_bottom = max(float(line["bbox"][3]) for line in header_lines)  # type: ignore[index]

        text_blocks = [
            block
            for block in page.get_text("blocks")
            # block = (x0, y0, x1, y1, text, block_no, block_type), where block_type=0 means text
            if int(block[6]) == 0 and str(block[4]).strip()
        ]
        body_blocks = [
            block
            for block in text_blocks
            if not (
                float(block[1]) >= upper_most_y - 6.0
                and float(block[3]) <= header_bottom + 1.0
            )
        ]

        mid_x = float(page.rect.width) / 2.0
        left = sorted(
            [b for b in body_blocks if (float(b[0]) + float(b[2])) / 2.0 < mid_x],
            key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)),
        )
        right = sorted(
            [b for b in body_blocks if (float(b[0]) + float(b[2])) / 2.0 >= mid_x],
            key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)),
        )
        return [self.block_text(block) for block in (*left, *right)]

    def block_text(self, block: tuple[object, ...]) -> str:
        """Return a block's plain text, forgetting span/layout information.

        Expects a PyMuPDF text block tuple from ``page.get_text("blocks")``:
        ``(x0, y0, x1, y1, text, block_no, block_type)``.
        Line-break hyphenation is united so split words are restored.
        """
        text = str(block[4]).replace("\r\n", "\n").replace("\r", "\n")
        # Soft hyphen (U+00AD) before a line break.
        text = re.sub(r"\u00ad\s*\n\s*", "", text)
        # ASCII hyphen used as syllabification break at end of line.
        text = re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)", "", text, flags=re.UNICODE)
        return re.sub(r"\s+", " ", text, flags=re.UNICODE).strip()

    def _clean_guide_word(self, word: str) -> str:
        """Correct known Babiniotis guide-word extraction artifacts."""
        # In this Babiniotis extraction, a consecutive double tau ("ττ") is a
        # misread form and should be a single pi ("π").
        cleaned = word.replace("ττ", "π").replace("ΤΤ", "Π")

        # Guide words sometimes contain stray punctuation artifacts and spaces.
        cleaned = cleaned.replace(".", "").replace("-", "").replace(" ", "")

        # Page 1371 (human format)
        if cleaned == "πέρρση":
            cleaned = "πέραση"

        # Page 546 (human format)
        if cleaned == "ΕΛΕ":
            cleaned = "ΕΔΕ"

        return cleaned

    def _get_top_header_band_lines(
        self, page: pymupdf.Page
    ) -> tuple[float, list[dict[str, object]]]:
        """Return ``(upper_most_y, header_lines)`` for the top page-header band.

        A "band" means all non-empty lines whose top coordinate ``y0`` falls within
        a small tolerance of the minimum ``y0`` on the page, i.e. the same visual
        header row across columns.
        """
        data = page.get_text("dict")
        blocks = data.get("blocks", [])
        if not isinstance(blocks, list):
            raise TypeError("Unexpected PyMuPDF page structure: missing blocks list")

        lines: list[dict[str, object]] = []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            block_lines = block.get("lines", [])
            if not isinstance(block_lines, list):
                continue
            for line in block_lines:
                if not isinstance(line, dict):
                    continue
                spans = line.get("spans", [])
                if not isinstance(spans, list):
                    continue
                line_text = "".join(
                    str(span.get("text", ""))
                    for span in spans
                    if isinstance(span, dict)
                ).strip()
                if line_text:
                    lines.append(line)

        if not lines:
            raise ValueError("No non-empty lines found on page")

        lines_with_bbox: list[dict[str, object]] = []
        for line in lines:
            bbox = line.get("bbox")
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                lines_with_bbox.append(line)
        if not lines_with_bbox:
            raise ValueError("No non-empty lines with a valid bbox found on page")

        # y0 = bbox[1] is the top edge of a line; smaller y0 means higher on the page.
        upper_most_y = min(float(line["bbox"][1]) for line in lines_with_bbox)  # type: ignore[index]
        header_lines = [
            line
            for line in lines_with_bbox
            if abs(float(line["bbox"][1]) - upper_most_y) < 6.0  # type: ignore[index]
        ]
        return upper_most_y, header_lines

    def _get_top_header_line(self, page: pymupdf.Page) -> dict[str, object]:
        """Return a synthetic line containing spans from the top page-header band.

        PyMuPDF coordinates use a bbox ``(x0, y0, x1, y1)`` where ``x0,y0`` is the
        top left point and ``x1, y1`` is the right down one. The ``y`` axis grows
        downward from the top of the page (smaller ``y0`` means visually higher on
        the page).

        A PyMuPDF "line" is one text-line object (its spans share one line position
        within one block/column). On two-column pages, the header may be split into
        different lines/blocks at the same vertical level: for example the left guide
        word in the left column and the page number/right guide word in the right
        column. A "band" here means all non-empty lines whose top coordinate ``y0``
        falls within a small tolerance of the minimum ``y0`` on the page, i.e. the same
        visual header row across columns. We merge spans from that band so extraction
        can see both corner guide words.
        """
        upper_most_y, header_lines = self._get_top_header_band_lines(page)

        header_spans: list[dict[str, object]] = []
        for line in header_lines:
            spans = line.get("spans", [])
            if not isinstance(spans, list):
                continue
            for span in spans:
                if isinstance(span, dict):
                    header_spans.append(span)

        # Return a synthetic "line" so existing span-based extraction can consume it.
        return {"bbox": (0.0, upper_most_y, 0.0, 0.0), "spans": header_spans}

    def _extract_corner_guide_words_from_line(
        self, line: dict[str, object], page_bound: pymupdf.Rect
    ) -> tuple[str | None, str | None]:
        """Return raw (left, right) corner guide words from a header line.

        The page number is the centered numeric token on the same line; it is not a
        guide word and is discarded. The left side is the guide word for the first
        entry on the page, and the right side is the guide word for the last entry.
        """
        spans = line.get("spans", [])
        if not isinstance(spans, list):
            return None, None

        span_items: list[dict[str, object]] = []
        for span in spans:
            if not isinstance(span, dict):
                continue
            text = str(span.get("text", ""))
            if not text.strip():
                continue
            bbox = span.get("bbox")
            if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                continue
            span_items.append(span)

        span_items.sort(key=lambda span: float(span["bbox"][0]))  # type: ignore[index]

        span_items_without_digits_and_trademark = [
            span
            for span in span_items
            if not any(
                char.isdigit() or char == "®"
                for char in str(span.get("text", "")).strip()
            )
        ]

        if not span_items_without_digits_and_trademark:
            return None, None

        left_spans: list[dict[str, object]] = []
        right_spans: list[dict[str, object]] = []
        for span in span_items_without_digits_and_trademark:
            bbox = span["bbox"]  # already validated above
            x0_span, x1_span = float(bbox[0]), float(bbox[2])
            dist_left = abs(x0_span - page_bound.x0)
            dist_right = abs(x1_span - page_bound.x1)
            if dist_left <= dist_right:
                left_spans.append(span)
            else:
                right_spans.append(span)

        left_part = (
            "".join(str(span.get("text", "")) for span in left_spans).strip() or None
        )
        right_part = (
            "".join(str(span.get("text", "")) for span in right_spans).strip() or None
        )
        return left_part, right_part
