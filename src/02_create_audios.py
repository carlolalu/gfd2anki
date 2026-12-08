"""Stage 2: generate audio files for dictionary entries."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from pathlib import Path

import gfd2anki.ai_creation as ai
from gfd2anki.entries import BasicEntry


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
    return parser.parse_args()


def create_audios_for_entries(
    entries: Iterable[BasicEntry],
    output_dir_path: Path,
) -> int:
    """Generate audio files for each entry and return the number of entries processed."""
    greek_tts = ai.get_greek_tts_api()
    english_tts = ai.get_english_tts_api()

    processed_count = 0
    for entry in entries:
        print(f"Processing entry number {entry.frequency_rank}")
        rank = entry.frequency_rank

        (output_dir_path / f"greek-word-{rank}.ogg").write_bytes(
            ai.synthesize_ogg_bytes(greek_tts, entry.greek_word)
        )
        (output_dir_path / f"greek-sentence-{rank}.ogg").write_bytes(
            ai.synthesize_ogg_bytes(greek_tts, entry.greek_sentence)
        )
        (output_dir_path / f"english-word-{rank}.ogg").write_bytes(
            ai.synthesize_ogg_bytes(english_tts, entry.english_word)
        )
        (output_dir_path / f"english-sentence-{rank}.ogg").write_bytes(
            ai.synthesize_ogg_bytes(english_tts, entry.english_sentence)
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

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    entries = [BasicEntry.from_dict(entry_data) for entry_data in data]
    processed_count = create_audios_for_entries(entries, output_dir_path)

    print(f"Created 4 audio files for each of {processed_count} entries.")


if __name__ == "__main__":
    main()
