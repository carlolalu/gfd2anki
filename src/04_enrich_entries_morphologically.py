"""Stage 4: enrich parsed dictionary entries with morphological information."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from gfd2anki.babiniotis_dictionary import BabiniotisDictionary
from gfd2anki.entries import BasicEntry, Entry
from gfd2anki.part_of_speech import get_noun_articles, is_verb
from gfd2anki.rank_range import parse_rank_range, select_entries_for_processing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Enrich parsed dictionary entries with morphological information. "
            "Noun articles are derived from the part of speech. Verb morphology "
            "is extracted from Babiniotis."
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
            "October 2004 reprint."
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


def format_babiniotis_search_details(
    babiniotis: BabiniotisDictionary, page_range: tuple[int, int] | None
) -> str:
    """Return diagnostic text describing where a Babiniotis lookup searched."""
    if page_range is None:
        return "searched Babiniotis page range: unavailable; guide words: unavailable"

    start_page, end_page = BabiniotisDictionary.python_page_range_to_human(page_range)
    guide_words = babiniotis.guide_words_for_page_range(page_range)

    descriptions: list[str] = []
    for guide_word in guide_words:
        corner = {"l": "left", "r": "right"}.get(guide_word.corner, guide_word.corner)
        descriptions.append(
            f"{guide_word.word} ({corner}, p. {guide_word.page_index + 1})"
        )
    guide_words_text = ", ".join(descriptions) if descriptions else "none"

    return (
        f"searched Babiniotis pages {start_page}-{end_page}; "
        f"guide words: {guide_words_text}"
    )


def build_enriched_entry(entry: BasicEntry, babiniotis: BabiniotisDictionary) -> Entry:
    """Build an enriched entry, filling the fields available at this stage."""
    page_range = babiniotis.page_range_for_word(entry.greek_word)
    if page_range is None:
        print(
            "Warning: could not determine Babiniotis page range for word "
            f"{entry.greek_word!r} (rank {entry.frequency_rank})",
            file=sys.stderr,
        )
        human_readable_babiniotis_page_range = None
        full_form_on_babiniotis = ""
        if is_verb(entry.part_of_speech):
            print(
                "Warning: could not extract Babiniotis morphology for verb "
                f"{entry.greek_word!r} (rank {entry.frequency_rank}); "
                f"{format_babiniotis_search_details(babiniotis, page_range)}",
                file=sys.stderr,
            )
    else:
        human_readable_babiniotis_page_range = (
            BabiniotisDictionary.python_page_range_to_human(page_range)
        )
        full_form_on_babiniotis = ""
        if is_verb(entry.part_of_speech):
            full_form_on_babiniotis = babiniotis.extract_verb_morphology(
                entry.greek_word
            )
            if not full_form_on_babiniotis.strip():
                print(
                    "Warning: empty Babiniotis morphology for verb "
                    f"{entry.greek_word!r} (rank {entry.frequency_rank}); "
                    f"{format_babiniotis_search_details(babiniotis, page_range)}",
                    file=sys.stderr,
                )

    return Entry.from_basic_entry(
        entry,
        article=get_noun_articles(entry.part_of_speech),
        full_form_on_babiniotis=full_form_on_babiniotis,
        human_readable_babiniotis_page_range=human_readable_babiniotis_page_range,
    )


def enrich_entries(
    entries: list[BasicEntry], babiniotis: BabiniotisDictionary
) -> list[Entry]:
    """Enrich entries with the morphological information available at this stage."""
    return [build_enriched_entry(entry, babiniotis) for entry in entries]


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

    print("Building Babiniotis index...")
    babiniotis = BabiniotisDictionary(babiniotis_pdf)

    enriched_entries = enrich_entries(selected_entries, babiniotis)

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

    missing_page_range_count = sum(
        1
        for entry in enriched_entries
        if entry.human_readable_babiniotis_page_range is None
    )
    verb_count = sum(1 for entry in selected_entries if is_verb(entry.part_of_speech))
    missing_verb_morphology_count = sum(
        1
        for entry in enriched_entries
        if is_verb(entry.part_of_speech) and not entry.full_form_on_babiniotis.strip()
    )

    print(
        f"Enriched {len(enriched_entries)} entries ({range_description}): {output_path}"
    )
    print(
        "Verb morphology extracted for verb entries; full_form_on_babiniotis set for verbs."
    )
    print(f"Words without Babiniotis page range: {missing_page_range_count}")
    print(f"Verbs present: {verb_count}")
    print(f"Verbs without retrieved morphology: {missing_verb_morphology_count}")


if __name__ == "__main__":
    main()
