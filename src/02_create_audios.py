import json
import torch
from pathlib import Path
import argparse
from collections.abc import Iterable
from TTS.api import TTS
from gfd2anki.entries import BasicEntry
import soundfile as sf

GREEK_WORDS_RELATIVE_PATH = "greek-words"
ENG_WORDS_RELATIVE_PATH = "eng-words"
GREEK_SENTENCES_RELATIVE_PATH = "greek-sentences"
ENG_SENTENCES_RELATIVE_PATH = "eng-sentences"


def create_ogg_audio(tts_api: TTS, text: str, file_path: Path):
    """Writes the OGG file. We need to use a temporary wav file to catch the sample rate."""
    tts_api.tts_to_file(text=text, file_path=f"{file_path}")

    wav_data, sample_rate = sf.read(f"{file_path}")
    sf.write(
        f"{file_path}.ogg",
        wav_data,
        samplerate=sample_rate,
        format="OGG",
        subtype="VORBIS",
    )

    file_path.unlink(missing_ok=True)


def create_all_audios(basic_entries: Iterable[BasicEntry], output_dir_path: Path):

    gr_words_path = output_dir_path.joinpath(GREEK_WORDS_RELATIVE_PATH)
    eng_words_path = output_dir_path.joinpath(ENG_WORDS_RELATIVE_PATH)
    gr_sentences_path = output_dir_path.joinpath(GREEK_SENTENCES_RELATIVE_PATH)
    eng_sentences_path = output_dir_path.joinpath(ENG_SENTENCES_RELATIVE_PATH)

    device = "cuda" if torch.cuda.is_available() else "cpu"

    api_greek = TTS("tts_models/ell/fairseq/vits").to(device)
    api_eng = TTS("tts_models/en/ljspeech/glow-tts").to(device)

    TTS(TTS.list_models()[0])

    for basic_entry in basic_entries:
        print(f"Processing entry number {basic_entry.frequency_rank}")

        create_ogg_audio(
            tts_api=api_greek,
            text=basic_entry.greek_word,
            file_path=gr_words_path.joinpath(f"{basic_entry.frequency_rank}"),
        )

        create_ogg_audio(
            tts_api=api_greek,
            text=basic_entry.greek_sentence,
            file_path=gr_sentences_path.joinpath(f"{basic_entry.frequency_rank}"),
        )

        create_ogg_audio(
            tts_api=api_eng,
            text=basic_entry.english_word,
            file_path=eng_words_path.joinpath(f"{basic_entry.frequency_rank}"),
        )

        create_ogg_audio(
            tts_api=api_eng,
            text=basic_entry.english_sentence,
            file_path=eng_sentences_path.joinpath(f"{basic_entry.frequency_rank}"),
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Process the audio for the json data of the entries."
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the source JSON file.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Path to the directory of the audio files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    output_dir_path: Path = args.output_dir

    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON not found: {input_path}")

    output_dir_path.parent.mkdir(parents=True, exist_ok=True)

    with open(input_path, "r") as file:
        data = json.load(file)
        entries = [BasicEntry.from_dict(d) for d in data]
        create_all_audios(iter(entries), output_dir_path)

    print("Created 4 audio files for each of the given json entries.")


if __name__ == "__main__":
    main()
