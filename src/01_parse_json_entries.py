import argparse
import json
from dataclasses import asdict
from pathlib import Path

from gfd2anki.entries import BasicEntry

MAX_SENTENCE_PIECES = 4


def contains_modern_greek(text: str) -> bool:
    """Return True if *text* contains a modern Greek character."""
    return any("\u0370" <= char <= "\u03ff" for char in text)


def is_frequency_line(line: str) -> bool:
    """Return True if *line* is an entire frequency-rank number."""
    stripped = line.strip()
    return stripped.isascii() and stripped.isdigit()


def is_english(text: str) -> bool:
    """Return True if *text* is English, allowing general punctuation."""
    stripped = text.strip()
    if not stripped or not any(
        char.isascii() and char.isalpha() for char in stripped
    ):
        return False

    return all(
        char.isascii()
        or char.isspace()
        or "\u2000" <= char <= "\u206f"
        for char in stripped
    )


def contains_english(text: str) -> bool:
    """Return True if *text* has an English letter and is not all digits."""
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


def get_line(
    lines: list[str],
    line_number: int,
    field: str,
    rank: int,
) -> str:
    """Return the current line or raise a descriptive end-of-input error."""
    if line_number >= len(lines):
        raise ValueError(
            f"Unexpected end of input while reading {field} "
            f"for the entry of rank {rank}"
        )
    return lines[line_number]


def parse_entries(text: str) -> list[BasicEntry]:
    """Parse cleaned dictionary text into basic entries."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    entries: list[BasicEntry] = []
    line_number = 0
    expected_rank = 1

    while line_number < len(lines):
        rank = parse_frequency_rank(lines[line_number])
        if rank != expected_rank:
            raise ValueError(
                f"Expected frequency rank {expected_rank}, got {rank}"
            )
        expected_rank += 1
        line_number += 1

        greek_word = get_line(lines, line_number, "Greek word", rank)
        if not contains_modern_greek(greek_word):
            raise ValueError(
                f"Greek word for the entry of rank {rank} "
                "does not contain modern Greek"
            )
        line_number += 1

        english_word = get_line(lines, line_number, "English word", rank)
        if not is_english(english_word):
            raise ValueError(
                f"English word for the entry of rank {rank} is not English"
            )
        line_number += 1

        part_of_speech = get_line(
            lines,
            line_number,
            "part of speech",
            rank,
        )
        if not is_english(part_of_speech):
            raise ValueError(
                f"Part of speech for the entry of rank {rank} is not English"
            )
        line_number += 1

        ipa = get_line(lines, line_number, "IPA", rank)
        line_number += 1

        greek_parts: list[str] = []
        while (
            line_number < len(lines)
            and contains_modern_greek(lines[line_number])
        ):
            if len(greek_parts) == MAX_SENTENCE_PIECES:
                raise ValueError(
                    f"Greek sentence for the entry of rank {rank} has more "
                    f"than {MAX_SENTENCE_PIECES} pieces"
                )
            greek_parts.append(lines[line_number])
            line_number += 1

        if not greek_parts:
            raise ValueError(
                f"Missing Greek sentence for the entry of rank {rank}"
            )

        english_parts: list[str] = []
        while (
            line_number < len(lines)
            and not is_frequency_line(lines[line_number])
        ):
            if len(english_parts) == MAX_SENTENCE_PIECES:
                raise ValueError(
                    f"English sentence for the entry of rank {rank} has more "
                    f"than {MAX_SENTENCE_PIECES} pieces"
                )

            piece = lines[line_number]
            if not contains_english(piece) or contains_modern_greek(piece):
                raise ValueError(
                    f"English sentence for the entry of rank {rank} does not "
                    f"contain English text: {piece!r}"
                )

            english_parts.append(piece)
            line_number += 1

        if not english_parts:
            raise ValueError(
                f"Missing English sentence for the entry of rank {rank}"
            )

        if not english_parts[0].lstrip().startswith("-"):
            raise ValueError(
                f"English sentence for the entry of rank {rank} "
                "must start with '-'"
            )

        entries.append(
            BasicEntry(
                frequency_rank=rank,
                greek_word=greek_word,
                english_word=english_word,
                part_of_speech=part_of_speech,
                ipa=ipa,
                greek_sentence=" ".join(greek_parts),
                english_sentence=" ".join(english_parts),
            )
        )

    return entries


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Parse extracted dictionary text into entries."
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the raw extracted text file.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to the output JSON file.",
    )
    return parser.parse_args()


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
