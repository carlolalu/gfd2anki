"""Stage 4: enrich parsed dictionary entries with morphological information."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from gfd2anki.entries import BasicEntry, Entry
from gfd2anki.part_of_speech import get_noun_articles
from gfd2anki.rank_range import parse_rank_range, select_entries_for_processing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Enrich parsed dictionary entries with morphological information. "
            "Noun articles are derived from the part of speech. Verb morphology "
            "extraction from Babiniotis is not implemented yet."
        )
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the input JSON file produced by step 1.",
    )
    parser.add_argument(
        "--babiniotis-pdf",
        required=True,
        type=Path,
        help=(
            "Path to your legally purchased copy of Babiniotis, "
            "Λεξικό της Νέας Ελληνικής Γλώσσας, 2nd edition (2002), "
            "October 2004 reprint. Verb morphology extraction is not implemented yet."
        ),
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to the output enriched JSON file. Parent directories are created if needed.",
    )
    parser.add_argument(
        "--range",
        dest="rank_range",
        help=(
            "Optional rank range to process, in the format START,END (inclusive). "
            "Ranks refer to entry frequency_rank values (e.g. --range 1,12). "
            "If omitted, all entries are selected (confirmation required)."
        ),
    )
    return parser.parse_args()


def build_enriched_entry(entry: BasicEntry) -> Entry:
    """Build an enriched entry, filling the fields available at this stage."""
    return Entry.from_basic_entry(
        entry,
        article=get_noun_articles(entry.part_of_speech),
        full_form="",
    )


def enrich_entries(entries: list[BasicEntry]) -> list[Entry]:
    """Enrich entries with the morphological information available at this stage."""
    return [build_enriched_entry(entry) for entry in entries]


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    babiniotis_pdf: Path = args.babiniotis_pdf
    output_path: Path = args.output

    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON not found: {input_path}")
    if not babiniotis_pdf.is_file():
        raise FileNotFoundError(f"Babiniotis PDF not found: {babiniotis_pdf}")

    with open(input_path, "r", encoding="utf-8") as file:
        data = json.load(file)
    entries = [BasicEntry.from_dict(item) for item in data]

    selected_entries = select_entries_for_processing(
        entries,
        args.rank_range,
        large_range_threshold=1000,
    )
    enriched_entries = enrich_entries(selected_entries)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(
            [asdict(entry) for entry in enriched_entries],
            handle,
            ensure_ascii=False,
            indent=2,
        )
        handle.write("\n")

    if args.rank_range is None:
        range_description = "all entries"
    else:
        start_rank, end_rank = parse_rank_range(args.rank_range)
        range_description = f"range {start_rank},{end_rank}"

    print(
        f"Enriched {len(enriched_entries)} entries ({range_description}): {output_path}"
    )
    print("Verb morphology extraction is not implemented yet; full_form is empty.")


if __name__ == "__main__":
    main()
