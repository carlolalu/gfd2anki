"""Stage 2: generate audio files for dictionary entries."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from pathlib import Path

import gfd2anki.ai_audio as ai
from gfd2anki.cli_config import load_yaml_config
from gfd2anki.entries import BasicEntry
from gfd2anki.rank_range import parse_rank_range, select_entries_for_processing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate OGG audio files for parsed dictionary entries (from step 1). "
            "Pass parameters either via CLI flags or via --config with a YAML file."
        ),
        epilog=(
            "YAML config keys (for --config):\n"
            "  input: build/entries.json    # required\n"
            "  output_dir: build/audio      # required\n"
            '  range: "1,12"                # optional, omit or null for all entries\n'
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
            "Path to the input JSON file produced by step 1 "
            "(required when --config is not used)."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help=(
            "Directory where generated .ogg audio files will be written (created if "
            "needed; required when --config is not used)."
        ),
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
        "output_dir": "--output-dir",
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
            allowed_keys=("input", "output_dir", "range"),
            required_keys=("input", "output_dir"),
            path_keys=("input", "output_dir"),
            int_keys=(),
            str_keys=("range",),
        )
        return argparse.Namespace(
            config=args.config,
            input=config["input"],
            output_dir=config["output_dir"],
            rank_range=config.get("range"),
        )

    missing_flags = [
        flag
        for name, flag in param_flags.items()
        if name != "rank_range" and getattr(args, name) is None
    ]
    if missing_flags:
        parser.error(
            "the following arguments are required when --config is not used: "
            + ", ".join(missing_flags)
        )

    return args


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
