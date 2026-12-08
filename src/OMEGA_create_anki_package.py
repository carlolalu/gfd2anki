"""Omega stage: package dictionary entries and media into an Anki .apkg deck."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import genanki

from gfd2anki import anki_model
from gfd2anki.entries import BasicEntry
from gfd2anki.rank_range import parse_rank_range, select_entries_for_processing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Package parsed dictionary entries and media files into an Anki .apkg deck."
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the input JSON file produced by step 1.",
    )
    parser.add_argument(
        "--audios-dir",
        required=True,
        type=Path,
        help="Directory containing generated .ogg audio files.",
    )
    parser.add_argument(
        "--images-dir",
        required=True,
        type=Path,
        help="Directory containing generated .jpg image files.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path to the output .apkg file to create.",
    )
    parser.add_argument(
        "--deck-name",
        default="Greek Frequency Dictionary",
        help="Name of the Anki deck (default: %(default)s).",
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


def collect_media_paths(
    entry: BasicEntry, *, images_dir: Path, audios_dir: Path
) -> list[str]:
    """Return the expected media file paths for an entry."""
    rank = entry.frequency_rank
    paths = [
        images_dir / f"image-{rank}.jpg",
        audios_dir / f"greek-word-{rank}.ogg",
        audios_dir / f"greek-sentence-{rank}.ogg",
        audios_dir / f"english-word-{rank}.ogg",
        audios_dir / f"english-sentence-{rank}.ogg",
    ]
    return [str(path) for path in paths]


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    audios_dir: Path = args.audios_dir
    images_dir: Path = args.images_dir
    output_path: Path = args.output
    deck_name: str = args.deck_name

    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON not found: {input_path}")
    if not audios_dir.is_dir():
        raise FileNotFoundError(f"Audios directory not found: {audios_dir}")
    if not images_dir.is_dir():
        raise FileNotFoundError(f"Images directory not found: {images_dir}")

    with open(input_path, "r", encoding="utf-8") as file:
        data = json.load(file)
    entries = [BasicEntry.from_dict(item) for item in data]

    selected_entries = select_entries_for_processing(
        entries,
        args.rank_range,
        large_range_threshold=1000,
    )

    model = anki_model.build_model()
    deck = genanki.Deck(anki_model.DECK_ID, deck_name)
    media_files: list[str] = []

    for entry in selected_entries:
        note = anki_model.build_note(
            entry,
            model=model,
            images_dir=images_dir,
            audios_dir=audios_dir,
        )
        deck.add_note(note)
        media_files.extend(
            collect_media_paths(entry, images_dir=images_dir, audios_dir=audios_dir)
        )

    package = genanki.Package(deck)
    package.media_files = media_files

    output_path.parent.mkdir(parents=True, exist_ok=True)
    package.write_to_file(str(output_path))

    if args.rank_range is None:
        range_description = "all entries"
    else:
        start_rank, end_rank = parse_rank_range(args.rank_range)
        range_description = f"range {start_rank},{end_rank}"

    print(
        f"Created Anki package with {len(selected_entries)} note(s) "
        f"({range_description}): {output_path}"
    )


if __name__ == "__main__":
    main()
