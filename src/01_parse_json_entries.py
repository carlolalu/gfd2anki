"""Stage 1: parse cleaned dictionary text into structured JSON entries."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from gfd2anki.entries import BasicEntry

MAX_SENTENCE_PIECES = 4


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Parse cleaned dictionary text (from step 0) into structured JSON entries."
        )
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the cleaned raw text file produced by step 0.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to the output JSON file. Parent directories are created if needed.",
    )
    return parser.parse_args()


def contains_modern_greek(text: str) -> bool:
    """Return True if *text* contains a modern Greek character."""
    return any("\u0370" <= char <= "\u03ff" for char in text)


def is_frequency_line(line: str) -> bool:
    """Return True if *line* is a full frequency-rank number line."""
    stripped = line.strip()
    return stripped.isascii() and stripped.isdigit()


def is_english(text: str) -> bool:
    """Return True if *text* is English, allowing general punctuation."""
    stripped = text.strip()
    if not stripped or not any(char.isascii() and char.isalpha() for char in stripped):
        return False

    return all(
        char.isascii() or char.isspace() or "\u2000" <= char <= "\u206f"
        for char in stripped
    )


def contains_english(text: str) -> bool:
    """Return True if *text* has an English letter and is not only digits/whitespace."""
    stripped = text.strip()
    if not stripped:
        return False
    if all(char.isdigit() or char.isspace() for char in stripped):
        return False
    return any(char.isascii() and char.isalpha() for char in stripped)


def parse_frequency_rank(line: str) -> int:
    """Parse a frequency-rank line, which must be entirely numeric."""
    stripped = line.strip()
    if not (stripped.isascii() and stripped.isdigit()):
        raise ValueError(f"Expected a numeric frequency rank, got: {line!r}")
    return int(stripped)


def get_required_line(
    lines: list[str],
    index: int,
    field_name: str,
    rank: int,
) -> str:
    """Return the line at *index* or raise a descriptive end-of-input error."""
    if index >= len(lines):
        raise ValueError(
            f"Unexpected end of input while reading {field_name} for the entry of rank {rank}"
        )
    return lines[index]


def read_greek_sentence_parts(
    lines: list[str],
    start_index: int,
    rank: int,
) -> tuple[list[str], int]:
    """Read Greek sentence parts starting at *start_index*.

    Returns (parts, next_index).
    """
    parts: list[str] = []
    index = start_index

    while index < len(lines) and contains_modern_greek(lines[index]):
        if len(parts) == MAX_SENTENCE_PIECES:
            raise ValueError(
                f"Greek sentence for the entry of rank {rank} has more than "
                f"{MAX_SENTENCE_PIECES} pieces"
            )
        parts.append(lines[index])
        index += 1

    if not parts:
        raise ValueError(f"Missing Greek sentence for the entry of rank {rank}")

    return parts, index


def read_english_sentence_parts(
    lines: list[str],
    start_index: int,
    rank: int,
) -> tuple[list[str], int]:
    """Read English sentence parts starting at *start_index*.

    Stops when a frequency-rank line is encountered or input ends.
    Returns (parts, next_index).
    """
    parts: list[str] = []
    index = start_index

    while index < len(lines) and not is_frequency_line(lines[index]):
        if len(parts) == MAX_SENTENCE_PIECES:
            raise ValueError(
                f"English sentence for the entry of rank {rank} has more than "
                f"{MAX_SENTENCE_PIECES} pieces"
            )

        piece = lines[index]
        if not contains_english(piece) or contains_modern_greek(piece):
            raise ValueError(
                f"English sentence for the entry of rank {rank} does not contain "
                f"English text: {piece!r}"
            )

        parts.append(piece)
        index += 1

    if not parts:
        raise ValueError(f"Missing English sentence for the entry of rank {rank}")

    first_english_part = parts[0].lstrip()
    if not first_english_part.startswith("-"):
        raise ValueError(
            f"English sentence for the entry of rank {rank} must start with '-'"
        )
    parts[0] = first_english_part[1:].lstrip()

    return parts, index


def parse_entries(text: str) -> list[BasicEntry]:
    """Parse cleaned dictionary text into basic entries."""

    # Empty lines are already stripped in the step 00
    lines = [line.strip() for line in text.splitlines()]

    entries: list[BasicEntry] = []
    line_index = 0
    expected_rank = 1

    while line_index < len(lines):
        rank = parse_frequency_rank(lines[line_index])
        if rank != expected_rank:
            raise ValueError(f"Expected frequency rank {expected_rank}, got {rank}")
        expected_rank += 1
        line_index += 1

        greek_word = get_required_line(lines, line_index, "Greek word", rank)
        if not contains_modern_greek(greek_word):
            raise ValueError(
                f"Greek word for the entry of rank {rank} does not contain modern Greek"
            )
        line_index += 1

        english_word = get_required_line(lines, line_index, "English word", rank)
        if not is_english(english_word):
            raise ValueError(
                f"English word for the entry of rank {rank} is not English"
            )
        line_index += 1

        part_of_speech = get_required_line(lines, line_index, "part of speech", rank)
        if not is_english(part_of_speech):
            raise ValueError(
                f"Part of speech for the entry of rank {rank} is not English"
            )
        line_index += 1

        ipa = get_required_line(lines, line_index, "IPA", rank)
        line_index += 1

        greek_sentence_parts, line_index = read_greek_sentence_parts(
            lines, line_index, rank
        )
        english_sentence_parts, line_index = read_english_sentence_parts(
            lines, line_index, rank
        )

        entries.append(
            BasicEntry(
                frequency_rank=rank,
                greek_word=greek_word,
                english_word=english_word,
                part_of_speech=part_of_speech,
                ipa=ipa,
                greek_sentence=" ".join(greek_sentence_parts),
                english_sentence=" ".join(english_sentence_parts),
            )
        )

    return entries


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    output_path: Path = args.output

    if not input_path.is_file():
        raise FileNotFoundError(f"Input text file not found: {input_path}")

    text = input_path.read_text(encoding="utf-8")
    entries = parse_entries(text)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(
            [asdict(entry) for entry in entries],
            handle,
            ensure_ascii=False,
            indent=2,
        )
        handle.write("\n")

    print(f"Parsed {len(entries)} entries to {output_path}")


if __name__ == "__main__":
    main()
