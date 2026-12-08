"""Stage 2: generate audio files for dictionary entries."""

from __future__ import annotations

import argparse
import json
import sys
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


def parse_rank_range(range_value: str) -> tuple[int, int]:
    """Parse a START,END rank range (inclusive)."""
    parts = range_value.split(",")
    if len(parts) != 2:
        raise ValueError(
            "Invalid --range value. Expected format START,END (e.g. 1,12). "
            f"Got: {range_value!r}"
        )

    start_text, end_text = (part.strip() for part in parts)
    if not start_text or not end_text:
        raise ValueError(
            "Invalid --range value. START and END must be integers (e.g. 1,12). "
            f"Got: {range_value!r}"
        )

    try:
        start = int(start_text)
        end = int(end_text)
    except ValueError as exc:
        raise ValueError(
            "Invalid --range value. START and END must be integers (e.g. 1,12). "
            f"Got: {range_value!r}"
        ) from exc

    if start < 1 or end < 1:
        raise ValueError(
            f"Invalid --range value. START and END must be >= 1. Got: {range_value!r}"
        )
    if start > end:
        raise ValueError(
            f"Invalid --range value. START must be <= END. Got: {range_value!r}"
        )

    return start, end


def confirm_action(message: str, *, prompt: str) -> None:
    """Ask the user for confirmation; exit loudly if not confirmed."""
    print(message, file=sys.stderr)
    try:
        answer = input(prompt)
    except EOFError:
        answer = ""

    if answer.strip().lower() not in {"y", "yes"}:
        raise SystemExit("Aborted by user.")


def select_entries_for_processing(
    entries: list[BasicEntry],
    rank_range_value: str | None,
) -> list[BasicEntry]:
    """Select entries to process, applying range validation and confirmations."""
    if rank_range_value is None:
        confirm_action(
            "WARNING: No --range was provided. "
            f"This will process all {len(entries)} entries and may take a long time.",
            prompt="Continue processing all entries? [y/N]: ",
        )
        return entries

    start_rank, end_rank = parse_rank_range(rank_range_value)
    expected_ranks = list(range(start_rank, end_rank + 1))
    entries_by_rank = {entry.frequency_rank: entry for entry in entries}

    missing_ranks = [rank for rank in expected_ranks if rank not in entries_by_rank]
    if missing_ranks:
        preview = ", ".join(str(rank) for rank in missing_ranks[:10])
        suffix = "" if len(missing_ranks) <= 10 else ", ..."
        raise ValueError(
            "Cannot process --range "
            f"{start_rank},{end_rank}: missing {len(missing_ranks)} rank(s) in input JSON "
            f"({preview}{suffix})."
        )

    selected_entries = [entries_by_rank[rank] for rank in expected_ranks]
    selected_count = len(selected_entries)

    if selected_count > 1000:
        confirm_action(
            "WARNING: The selected --range "
            f"{start_rank},{end_rank} will process {selected_count} entries and may take a long time.",
            prompt="Continue processing this range? [y/N]: ",
        )

    return selected_entries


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
    rank_range_value: str | None = args.rank_range

    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    entries = [BasicEntry.from_dict(entry_data) for entry_data in data]
    selected_entries = select_entries_for_processing(entries, rank_range_value)

    output_dir_path.mkdir(parents=True, exist_ok=True)
    processed_count = create_audios_for_entries(selected_entries, output_dir_path)

    print(f"Created 4 audio files for each of {processed_count} entries.")


if __name__ == "__main__":
    main()
