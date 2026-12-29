"""Stage 1: extract dictionary PDF pages and parse them into structured JSON entries."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pymupdf

from gfd2anki.cli_config import load_yaml_config
from gfd2anki.entries import BasicEntry

MAX_SENTENCE_PIECES = 4

HEADER_LINES = {
    "Greek English Frequency Dictionary",
    "Rank",
    "Greek",
    "Part of Speech",
    "IPA",
    "English equivalent",
    "Greek sentence",
    "-English sentence",
    "English sentence",
    "- English sentence",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Extract selected dictionary pages from a PDF and parse them into "
            "structured JSON entries. "
            "Page arguments use human PDF page numbering (the first page of the PDF is 1). "
            "Pass parameters either via CLI flags or via --config with a YAML file."
        ),
        epilog=(
            "YAML config keys (for --config):\n"
            "  input: path/to/dictionary.pdf        # required\n"
            "  credentials: path/to/credentials.txt # optional\n"
            "  first_page_dict: 15                  # required, integer (human PDF page)\n"
            "  last_page_dict: 30                   # required, integer (human PDF page)\n"
            "  output: build/entries.json           # required\n"
            "Relative paths in the YAML file are resolved relative to the directory "
            "containing the YAML file."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=Path,
        help=(
            "Path to a YAML file containing all parameters for this step. Cannot be "
            "combined with any parameter flags. Relative paths inside the YAML file "
            "are resolved relative to the YAML file's directory."
        ),
    )
    parser.add_argument(
        "--input",
        type=Path,
        help=(
            "Path to the source dictionary PDF file (required when --config is not used)."
        ),
    )
    parser.add_argument(
        "--credentials",
        type=Path,
        help=(
            "Optional path to a credentials text file used to strip a purchaser watermark. "
            "The file must contain exactly 2 non-empty lines: line 1 = purchaser email, "
            "line 2 = transaction/order number. "
            "If the PDF contains a watermark, this argument should be provided so the "
            "watermark is removed. If omitted, the script asks for confirmation before "
            "continuing without watermark stripping."
        ),
    )
    parser.add_argument(
        "--first-page-dict",
        type=int,
        dest="first_page_dict",
        help=(
            "First dictionary page to extract, counted from the first page of the PDF as 1 "
            "(human PDF-page numbering; required when --config is not used). This is NOT "
            "necessarily the printed page number shown inside the PDF, and NOT a 0-based "
            "Python/PyMuPDF index."
        ),
    )
    parser.add_argument(
        "--last-page-dict",
        type=int,
        dest="last_page_dict",
        help=(
            "Last dictionary page to extract (inclusive), counted from the first page of the "
            "PDF as 1 (human PDF-page numbering; required when --config is not used). This "
            "is NOT necessarily the printed page number shown inside the PDF, and NOT a "
            "0-based Python/PyMuPDF index."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "Path to the output JSON file. Parent directories are created if needed "
            "(required when --config is not used)."
        ),
    )
    args = parser.parse_args()

    param_flags = {
        "input": "--input",
        "credentials": "--credentials",
        "first_page_dict": "--first-page-dict",
        "last_page_dict": "--last-page-dict",
        "output": "--output",
    }

    if args.config is not None:
        mixed_flags = [
            flag
            for name, flag in param_flags.items()
            if getattr(args, name) is not None
        ]
        if mixed_flags:
            parser.error(
                "--config cannot be combined with parameter flags: "
                + ", ".join(mixed_flags)
            )

        config = load_yaml_config(
            args.config,
            allowed_keys=param_flags.keys(),
            required_keys=("input", "first_page_dict", "last_page_dict", "output"),
            path_keys=("input", "credentials", "output"),
            int_keys=("first_page_dict", "last_page_dict"),
        )
        return argparse.Namespace(
            config=args.config,
            input=config["input"],
            credentials=config.get("credentials"),
            first_page_dict=config["first_page_dict"],
            last_page_dict=config["last_page_dict"],
            output=config["output"],
        )

    missing_flags = [
        flag
        for name, flag in param_flags.items()
        if name != "credentials" and getattr(args, name) is None
    ]
    if missing_flags:
        parser.error(
            "the following arguments are required when --config is not used: "
            + ", ".join(missing_flags)
        )

    return args


def load_credentials(credentials_path: Path) -> tuple[str, str]:
    """Return the purchaser email and transaction/order number from a credentials file."""
    lines = credentials_path.read_text(encoding="utf-8-sig").splitlines()
    if len(lines) < 2:
        raise ValueError(
            "Credentials file must contain at least 2 lines: "
            "line 1 = purchaser email, line 2 = transaction/order number. "
            f"Got {len(lines)} line(s): {credentials_path}"
        )

    email = lines[0].strip()
    transaction = lines[1].strip()
    if not email or not transaction:
        raise ValueError(
            "Credentials file lines 1 and 2 must not be empty "
            f"(email and transaction/order number): {credentials_path}"
        )

    return email, transaction


def confirm_continue_without_credentials() -> None:
    """Ask for explicit confirmation before continuing without watermark stripping."""
    message = (
        "WARNING: No --credentials file was provided.\n"
        "Some purchased dictionary PDFs include a purchaser watermark on pages "
        "(typically containing the purchaser email and transaction/order number). "
        "If your PDF contains such a watermark, it should be stripped before using the "
        "extracted text.\n"
        "To strip it, rerun with --credentials <path> where the file has exactly 2 lines:\n"
        "  line 1: purchaser email\n"
        "  line 2: transaction/order number\n"
        "If you are sure this PDF has no watermark, you may continue without credentials."
    )
    print(message, file=sys.stderr)
    try:
        answer = input("Continue without stripping watermark? [y/N]: ")
    except EOFError:
        answer = ""

    if answer.strip().lower() not in {"y", "yes"}:
        raise SystemExit(
            "Aborted: no credentials were provided and continuation was not confirmed. "
            "Rerun with --credentials <path> if the PDF contains a watermark."
        )


def human_pdf_page_to_zero_based_index(page_number_human: int, *, arg_name: str) -> int:
    """Convert a human PDF page number (1 = first PDF page) to a 0-based index."""
    if page_number_human < 1:
        raise ValueError(
            f"{arg_name} must be >= 1 (human PDF-page numbering where the first PDF page is 1). "
            f"Got: {page_number_human}"
        )
    return page_number_human - 1


def validate_page_range(
    *, first_page_human: int, last_page_human: int, page_count: int
) -> tuple[int, int]:
    """Validate human page numbers and return (first_index, last_index) as 0-based."""
    first_index = human_pdf_page_to_zero_based_index(
        first_page_human, arg_name="--first-page-dict"
    )
    last_index = human_pdf_page_to_zero_based_index(
        last_page_human, arg_name="--last-page-dict"
    )

    if first_page_human > last_page_human:
        raise ValueError(
            "--first-page-dict must be <= --last-page-dict "
            f"(got {first_page_human}..{last_page_human})."
        )

    if last_index >= page_count:
        raise ValueError(
            "Requested page range exceeds PDF page count: "
            f"PDF has {page_count} page(s), but --last-page-dict is {last_page_human} "
            f"(human numbering; first PDF page is 1)."
        )

    return first_index, last_index


def strip_watermark(text: str, email: str, transaction: str) -> str:
    """Remove watermark lines containing the purchaser email and transaction number."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        is_watermark_line = (
            "exclusively for" in line.lower() and email in line and transaction in line
        )
        if not is_watermark_line:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def detect_printed_page_number(text: str, *, pdf_page_human: int) -> int:
    """Detect the printed dictionary page number from page text.

    The printed page number is expected to be the first non-empty standalone line that
    contains only digits.
    """
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.isdigit():
            return int(stripped)
        raise ValueError(
            "Could not detect a printed page number on the selected PDF page "
            f"(human PDF page {pdf_page_human}). Expected the first non-empty line to be a "
            f"standalone digit line, but found: {stripped!r}"
        )

    raise ValueError(
        "Could not detect a printed page number on the selected PDF page "
        f"(human PDF page {pdf_page_human}): page text is empty."
    )


def strip_printed_page_number(text: str, expected_page_number: int) -> str:
    """Remove the expected printed page number line from extracted page text."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped == str(expected_page_number):
            del lines[index]
            return "\n".join(lines)
        if stripped.isdigit():
            raise ValueError(
                "Printed page number mismatch while stripping page header: "
                f"expected {expected_page_number}, found {stripped}."
            )
        raise ValueError(
            "Expected a printed page number line while stripping page header, but found "
            f"{stripped!r} (expected {expected_page_number})."
        )

    raise ValueError(
        f"Expected printed page number {expected_page_number}, but page text is empty."
    )


def strip_first_page_header(text: str) -> str:
    """Remove the title/column-header block from the first extracted dictionary page."""
    lines = text.splitlines()
    title_index = next(
        (
            index
            for index, line in enumerate(lines)
            if line.strip() == "Greek English Frequency Dictionary"
        ),
        None,
    )
    if title_index is None:
        return text

    end_index = title_index
    for index in range(title_index + 1, len(lines)):
        stripped = lines[index].strip()
        if not stripped:
            continue
        if stripped in HEADER_LINES:
            end_index = index
            continue
        break

    del lines[title_index : end_index + 1]
    return "\n".join(lines)


def extract_pdf_text(
    *,
    pdf_path: Path,
    first_page_human: int,
    last_page_human: int,
    credentials: tuple[str, str] | None,
) -> str:
    """Extract and clean selected dictionary pages from *pdf_path*.

    Page selection uses human PDF-page numbering (method 1): first PDF page = 1.
    Internally this is converted to 0-based Python/PyMuPDF indexes (method 2).
    Printed page numbers inside the PDF (method 3) are detected and stripped.
    """
    with pymupdf.open(pdf_path) as doc:
        first_index, last_index = validate_page_range(
            first_page_human=first_page_human,
            last_page_human=last_page_human,
            page_count=doc.page_count,
        )

        cleaned_pages: list[str] = []
        expected_printed_page_number: int | None = None

        # range(..., last_index + 1) because last page is inclusive in human numbering.
        for offset, page_index in enumerate(range(first_index, last_index + 1)):
            pdf_page_human = page_index + 1
            page = doc.load_page(page_index)
            text = page.get_text()

            if credentials is not None:
                email, transaction = credentials
                text = strip_watermark(text, email, transaction)

            if expected_printed_page_number is None:
                expected_printed_page_number = detect_printed_page_number(
                    text, pdf_page_human=pdf_page_human
                )

            printed_page_number = expected_printed_page_number + offset
            text = strip_printed_page_number(text, printed_page_number)

            if offset == 0:
                text = strip_first_page_header(text)

            text = text.lstrip("\n")
            text = "\n".join(
                [line.strip() for line in text.splitlines() if line.strip()]
            )

            if text.strip():
                cleaned_pages.append(text)

    return "\n".join(cleaned_pages)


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

    # Empty lines are already stripped during PDF extraction.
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
    credentials_path: Path | None = args.credentials
    output_path: Path = args.output
    first_page_human: int = args.first_page_dict
    last_page_human: int = args.last_page_dict

    if not input_path.is_file():
        raise FileNotFoundError(f"Input PDF not found: {input_path}")

    credentials: tuple[str, str] | None = None
    if credentials_path is None:
        confirm_continue_without_credentials()
    else:
        if not credentials_path.is_file():
            raise FileNotFoundError(f"Credentials file not found: {credentials_path}")
        credentials = load_credentials(credentials_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    text = extract_pdf_text(
        pdf_path=input_path,
        first_page_human=first_page_human,
        last_page_human=last_page_human,
        credentials=credentials,
    )
    entries = parse_entries(text)

    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(
            [asdict(entry) for entry in entries],
            handle,
            ensure_ascii=False,
            indent=2,
        )
        handle.write("\n")

    print(
        f"Extracted {len(text)} characters and parsed {len(entries)} entries to {output_path}"
    )


if __name__ == "__main__":
    main()
