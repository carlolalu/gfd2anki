"""Stage 2: generate audio files for dictionary entries."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from pathlib import Path

import gfd2anki.ai_audio as ai
from gfd2anki.entries import BasicEntry
from gfd2anki.rank_range import parse_rank_range, select_entries_for_processing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate OGG audio files for parsed dictionary entries (from step 1)."
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the input JSON file produced by step 1.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory where generated .ogg audio files will be written (created if needed).",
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


def create_audios_for_entries(
    entries: Iterable[BasicEntry],
    output_dir_path: Path,
) -> int:
    """Generate audio files for each entry and return the number of entries processed."""
    greek_model_path = ai.download_greek_piper_model()
    greek_voice = ai.load_greek_piper_voice(greek_model_path)
    english_tts = ai.get_english_tts_api()

    processed_count = 0
    for entry in entries:
        print(f"Processing entry number {entry.frequency_rank}")
        rank = entry.frequency_rank

        (output_dir_path / f"greek-word-{rank}.ogg").write_bytes(
            ai.synthesize_greek_ogg_bytes(greek_voice, greek_text=entry.greek_word)
        )
        (output_dir_path / f"greek-sentence-{rank}.ogg").write_bytes(
            ai.synthesize_greek_ogg_bytes(greek_voice, greek_text=entry.greek_sentence)
        )
        (output_dir_path / f"english-word-{rank}.ogg").write_bytes(
            ai.synthesize_english_ogg_bytes(
                english_tts, english_text=entry.english_word
            )
        )
        (output_dir_path / f"english-sentence-{rank}.ogg").write_bytes(
            ai.synthesize_english_ogg_bytes(
                english_tts, english_text=entry.english_sentence
            )
        )

        processed_count += 1

    return processed_count


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    output_dir_path: Path = args.output_dir

    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON file not found: {input_path}")

    output_dir_path.mkdir(parents=True, exist_ok=True)

    with open(input_path, "r", encoding="utf-8") as file:
        data = json.load(file)
    entries = [BasicEntry.from_dict(item) for item in data]

    selected_entries = select_entries_for_processing(
        entries,
        args.rank_range,
        large_range_threshold=1000,
    )
    processed_count = create_audios_for_entries(selected_entries, output_dir_path)

    if args.rank_range is None:
        range_description = "all entries"
    else:
        start_rank, end_rank = parse_rank_range(args.rank_range)
        range_description = f"range {start_rank},{end_rank}"

    print(f"Created audio for {processed_count} entries ({range_description}).")


if __name__ == "__main__":
    main()
