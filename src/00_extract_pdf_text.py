"""Stage 0: extract raw text from the dictionary PDF.

PDF text extraction lives only in this module.
"""

import argparse
from pathlib import Path

import pymupdf

FIRST_DICT_PAGE = 11
LAST_DICT_PAGE = 167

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


def load_credentials(credentials_path: Path) -> tuple[str, str]:
    """Return the email and transaction number from the credentials file."""
    lines = credentials_path.read_text(encoding="utf-8-sig").splitlines()
    if len(lines) < 2:
        raise ValueError(
            f"Credentials file must contain at least two lines: {credentials_path}"
        )

    email = lines[0].strip()
    transaction = lines[1].strip()
    if not email or not transaction:
        raise ValueError(
            f"Credentials file lines 1 and 2 must not be empty: {credentials_path}"
        )

    return email, transaction


def strip_watermark(text: str, email: str, transaction: str) -> str:
    """Remove watermark lines containing the email and transaction number."""
    lines = text.splitlines()
    return "\n".join(
        line
        for line in lines
        if not (
            "exclusively for" in line.lower()
            and email in line
            and transaction in line
        )
    )


def strip_page_number(text: str, page_number: int) -> str:
    """Remove the leading page number from a page of extracted text."""
    lines = text.splitlines()

    for index, line in enumerate(lines):
        if not line.strip():
            continue
        if line.strip() == str(page_number):
            del lines[index]
        break

    return "\n".join(lines)


def strip_first_page_header(text: str) -> str:
    """Remove the title and column headers from the first dictionary page."""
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

    return "\n".join(lines[:title_index] + lines[end_index + 1 :])


def extract_pdf_text(pdf_path: Path, email: str, transaction: str) -> str:
    """Extract and clean the dictionary pages from *pdf_path*."""
    with pymupdf.open(pdf_path) as doc:
        if doc.page_count < LAST_DICT_PAGE:
            raise ValueError(
                f"PDF has {doc.page_count} pages, expected at least "
                f"{LAST_DICT_PAGE}."
            )

        doc.select(range(FIRST_DICT_PAGE, LAST_DICT_PAGE))

        parts: list[str] = []
        for offset, page in enumerate(doc):
            page_number = FIRST_DICT_PAGE + offset
            text = page.get_text()
            text = strip_watermark(text, email, transaction)
            text = strip_page_number(text, page_number)
            if page_number == FIRST_DICT_PAGE:
                text = strip_first_page_header(text)

            text = text.lstrip("\n")
            if text.strip():
                parts.append(text)

    return "\n".join(parts)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract cleaned raw text from the dictionary PDF."
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the source PDF file.",
    )
    parser.add_argument(
        "--credentials",
        required=True,
        type=Path,
        help="Path to the credentials file containing the email and transaction.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to the output text file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    credentials_path: Path = args.credentials
    output_path: Path = args.output

    if not input_path.is_file():
        raise FileNotFoundError(f"Input PDF not found: {input_path}")
    if not credentials_path.is_file():
        raise FileNotFoundError(f"Credentials file not found: {credentials_path}")

    email, transaction = load_credentials(credentials_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    text = extract_pdf_text(input_path, email, transaction)
    output_path.write_text(text, encoding="utf-8")
    print(f"Extracted {len(text)} characters to {output_path}")


if __name__ == "__main__":
    main()
