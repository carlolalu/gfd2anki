"""Stage 1: extract PDF text data.

PDF text extraction lives only in this module.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pymupdf

FIRST_DICT_PAGE = 11
LAST_DICT_PAGE = 167


def extract_pdf_text(pdf_path: Path) -> str:
    """Return the concatenated plain text of all pages in *pdf_path*."""
    parts: list[str] = []
    with pymupdf.open(pdf_path) as doc:
        doc.select(range(FIRST_DICT_PAGE, LAST_DICT_PAGE))
        for page in doc:
            text = page.get_text()
            if text:
                parts.append(text)
    return "\n".join(parts)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract raw text from a PDF file.")
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the source PDF file.",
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
    output_path: Path = args.output

    if not input_path.is_file():
        raise FileNotFoundError(f"Input PDF not found: {input_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    text = extract_pdf_text(input_path)
    output_path.write_text(text, encoding="utf-8")
    print(f"Extracted {len(text)} characters to {output_path}")


if __name__ == "__main__":
    main()
