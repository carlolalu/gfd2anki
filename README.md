# gfd2anki

A pipeline that turns a **Greek frequency dictionary in PDF form** into an **Anki deck**: each word keeps its frequency rank, part of speech,
IPA transcription and example sentences, and is enriched with generated **audio** and
**images** for a better learning experience.

Built for the Greek Frequency Dictionary series published by
[MostUsedWords](https://mostusedwords.com/) — see the [disclaimer](#disclaimer) below.

> **Status:** work in progress. 

## Disclaimer

This project is **not affiliated with, endorsed by, or connected to**
MostUsedWords (M.U.W. Edu Media & Publishing Ltd) in any way.

The pipeline is intended strictly for processing **a copy of the dictionary that you
have legally purchased** and for using the resulting deck for your own personal,
non-commercial study. The dictionary content — including the word lists, translations,
example sentences and images — is copyrighted by the publisher and is **not**
included in this repository. Do not commit, publish or otherwise distribute the
extracted text, the intermediate JSON files, the generated audio, or the compiled
deck: redistribution of the publisher's content is prohibited by their
[terms of service](https://mostusedwords.com/policies/terms-of-service).
This repository contains only the code of the pipeline itself.

## Why

Learning a language from a frequency dictionary is terribly effective, but a plain PDF is a
terrible study tool: 
no spaced repetition, no audio, no way to drill the example
sentences, no images to stimulate the visual memory. 
This project converts the dictionary into the Anki format,
so that the data can actually be *used* for daily practice instead of sitting in a document.

## Pipeline

The project is a chain of small numbered scripts in `src/`, each consuming the output
of the previous one. Intermediate results are kept as files so every step can be
inspected and re-run independently.

| Step | Script | Input | Output |
| --- | --- | --- | --- |
| 0 | `src/00_extract_pdf_text.py` | Dictionary PDF | Raw extracted text file |
| 1 | `src/01_parse_json_entries.py` | Raw extracted text | JSON file of `BasicEntry` records |
| 2 | `src/02_create_audios.py` | Entries JSON | Audio files (`.ogg`) for the deck |
| 3 | `src/03_create_images.py` | Entries JSON | Image files (`.jpg`) for the deck |
| omega | `src/OMEGA_create_anki_package.py` | Entries JSON (+ optional audio/images) | Anki deck package (`.apkg`) |

Each entry produced by step 1 contains:

- frequency rank,
- Greek headword,
- English translation,
- part of speech,
- IPA transcription,
- Greek example sentence,
- English example sentence.

Parsing is deliberately strict: ranks must be sequential, Greek words must contain
Greek characters, English sentences must be English, and malformed input aborts with
a descriptive error rather than silently producing a broken deck.

Audio generation uses [Coqui TTS](https://github.com/coqui-ai/TTS): a dedicated Greek
VITS model for the Greek side and the multilingual XTTS v2 model for English.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (the project is fully managed with it, including
  the pinned Python version in `.python-version`),
- **your own legally purchased copy** of the Greek Frequency Dictionary PDF by
  MostUsedWords — it is not included in this repository and must not be
  (see [Disclaimer](#disclaimer)),
- [Anki](https://apps.ankiweb.net/) to import and study the finished deck,
- a GPU is optional: TTS falls back to CPU automatically.

## Usage

Clone the repository and sync the environment:

```bash
git clone https://github.com/carlolalu/gfd2anki.git
cd gfd2anki
uv sync
```

Then run the steps in order. Use `--help` to see the current arguments for each script:

```bash
# 0. Extract the raw text from your copy of the dictionary PDF
uv run python src/00_extract_pdf_text.py --help

# 1. Parse the raw text into structured JSON entries
uv run python src/01_parse_json_entries.py --help

# 2. Generate audio for the entries
uv run python src/02_create_audios.py --help

# 3. Generate images for the entries
uv run python src/03_create_images.py --help

# omega. Build the Anki package
uv run python src/OMEGA_create_anki_package.py --help
```

Run each script with the arguments shown by `--help`. Adjust paths to taste;
intermediate files under a `build/` directory are a convenient convention and
already covered by `.gitignore`. Since the intermediate files contain the
publisher's copyrighted content, **never publish them** — your purchased PDF and
the generated artifacts belong only on your local disk.

## Third-party models and attribution

This project can use third-party TTS models to generate audio locally. Model files
and generated audio are not included in this repository.

### Greek TTS (Piper)

- **JOY Greek voice** (`el_GR-joy-medium`) — Chara Kaltsou / Gemma4GR project
- License: [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
- Source: https://huggingface.co/Efso/joy-greek-tts
- Project: https://github.com/Efs-O/Gemma4GR
- Attribution: "JOY Greek voice — Gemma4GR project, CC BY-NC 4.0"

### English TTS (Coqui TTS)

- **Coqui TTS** library: [MPL-2.0](https://github.com/coqui-ai/TTS/blob/dev/LICENSE.txt)
- Default model used by this project: `tts_models/en/ljspeech/glow-tts`
  (license listed as MPL in the Coqui model registry)
- Coqui model registry/licenses: https://github.com/coqui-ai/TTS/blob/dev/TTS/.models.json

## Roadmap

- [ ] Finish audio generation and batch it over all entries
- [ ] Extract and attach dictionary images to entries
- [ ] Enrich entries with further grammar information
- [ ] Export the final deck as an importable `.apkg`
- [ ] Reproducible end-to-end run script

## Notes

This is the first project where I surrendered to AI and decided to try to use opencode with Big Pickle to develop at least the extraction into entries part (the part I already developed by hand a few months ago in Julia and Rust).

From the audio generation on, everything is developed by hand, so that I can avoid the brain rot of letting Big Pickle manage technologies that I know too superficially: if you don't struggle, you can't learn certain things.

## License

See [LICENSE](LICENSE).
