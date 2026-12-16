"""CLI test helper: dump Babiniotis index data to JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from gfd2anki.babiniotis_dictionary import BabiniotisDictionary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build a BabiniotisDictionary index and dump its letter ranges and guide "
            "words to JSON."
        )
    )
    parser.add_argument(
        "--babiniotis",
        required=True,
        type=Path,
        help="Path to the Babiniotis PDF file.",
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
    babiniotis_path: Path = args.babiniotis
    output_path: Path = args.output

    if not babiniotis_path.is_file():
        raise FileNotFoundError(f"Babiniotis PDF not found: {babiniotis_path}")

    dictionary = BabiniotisDictionary(babiniotis_path, debug=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(dictionary.to_index_dict(), file, ensure_ascii=False, indent=2)
        file.write("\n")

    print(f"Wrote Babiniotis index data to: {output_path}")


if __name__ == "__main__":
    main()
