"""Omega stage: package dictionary entries and media into an Anki .apkg deck."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import genanki

from gfd2anki import anki_model
from gfd2anki.cli_config import load_yaml_config
from gfd2anki.entries import Entry
from gfd2anki.rank_range import parse_rank_range, select_entries_for_processing

DEFAULT_DECK_NAME = "Greek Frequency Dictionary"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Package enriched dictionary entries and media files into an Anki .apkg "
            "deck. Pass parameters either via CLI flags or via --config with a YAML file."
        ),
        epilog=(
            "YAML config keys (for --config):\n"
            "  input: build/enriched_entries.json  # required\n"
            "  audios_dir: build/audio             # required\n"
            "  images_dir: build/images            # required\n"
            "  output: build/deck.apkg             # required\n"
            "  deck_name: My Greek Deck            # optional, has a default\n"
            '  range: "1,12"                       # optional, omit or null for all\n'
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
            "Path to the enriched input JSON file produced by step 4 "
            "(required when --config is not used)."
        ),
    )
    parser.add_argument(
        "--audios-dir",
        type=Path,
        help=(
            "Directory containing generated .ogg audio files "
            "(required when --config is not used)."
        ),
    )
    parser.add_argument(
        "--images-dir",
        type=Path,
        help=(
            "Directory containing generated .jpg image files "
            "(required when --config is not used)."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "Path to the output .apkg file to create "
            "(required when --config is not used)."
        ),
    )
    parser.add_argument(
        "--deck-name",
        default=None,
        help=f"Name of the Anki deck (default: {DEFAULT_DECK_NAME}).",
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
    args = parser.parse_args()

    param_flags = {
        "input": "--input",
        "audios_dir": "--audios-dir",
        "images_dir": "--images-dir",
        "output": "--output",
        "deck_name": "--deck-name",
        "rank_range": "--range",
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
            allowed_keys=(
                "input",
                "audios_dir",
                "images_dir",
                "output",
                "deck_name",
                "range",
            ),
            required_keys=("input", "audios_dir", "images_dir", "output"),
            path_keys=("input", "audios_dir", "images_dir", "output"),
            int_keys=(),
            str_keys=("deck_name", "range"),
        )
        deck_name = config.get("deck_name")
        if deck_name is None:
            deck_name = DEFAULT_DECK_NAME
        return argparse.Namespace(
            config=args.config,
            input=config["input"],
            audios_dir=config["audios_dir"],
            images_dir=config["images_dir"],
            output=config["output"],
            deck_name=deck_name,
            rank_range=config.get("range"),
        )

    missing_flags = [
        flag
        for name, flag in param_flags.items()
        if name not in ("deck_name", "rank_range") and getattr(args, name) is None
    ]
    if missing_flags:
        parser.error(
            "the following arguments are required when --config is not used: "
            + ", ".join(missing_flags)
        )

    if args.deck_name is None:
        args.deck_name = DEFAULT_DECK_NAME

    return args


def collect_media_paths(
    entry: Entry, *, images_dir: Path, audios_dir: Path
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
    entries = [Entry.from_dict(item) for item in data]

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
