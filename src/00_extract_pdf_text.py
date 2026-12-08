"""Stage 0: extract raw text from the dictionary PDF.

PDF text extraction lives only in this module.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pymupdf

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
            "Extract cleaned raw text from the dictionary PDF. "
            "Page arguments use human PDF page numbering (the first page of the PDF is 1)."
        )
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the source dictionary PDF file.",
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
        required=True,
        type=int,
        dest="first_page_dict",
        help=(
            "First dictionary page to extract, counted from the first page of the PDF as 1 "
            "(human PDF-page numbering). This is NOT necessarily the printed page number shown inside "
            "the PDF, and NOT a 0-based Python/PyMuPDF index."
        ),
    )
    parser.add_argument(
        "--last-page-dict",
        required=True,
        type=int,
        dest="last_page_dict",
        help=(
            "Last dictionary page to extract (inclusive), counted from the first page of the "
            "PDF as 1 (human PDF-page numbering). This is NOT necessarily the printed page number shown "
            "inside the PDF, and NOT a 0-based Python/PyMuPDF index."
        ),
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to the output text file. Parent directories are created if needed.",
    )
    return parser.parse_args()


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
    output_path.write_text(text, encoding="utf-8")

    print(f"Extracted {len(text)} characters to {output_path}")
    print("Please verify the output manually:")
    print("- The first lines should contain the first/most frequent Greek word entry.")
    print("- The last lines should contain the last/least frequent Greek word entry.")


if __name__ == "__main__":
    main()
