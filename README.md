# gfd2anki

A pipeline that turns a **Greek frequency dictionary in PDF form** into an **Anki deck**: each word keeps its frequency rank, part of speech,
IPA transcription and example sentences, and is enriched with generated **audio** and
**images** for a better learning experience.

Built for the Greek Frequency Dictionary series published by
[MostUsedWords](https://mostusedwords.com/) — see the [disclaimer](#disclaimer) below.

> **Status:** the core pipeline is already functional end-to-end. There is still room for quality improvements (see [Roadmap](#roadmap)).
>
> **Note:** After importing the `.apkg`, Anki may show only one card direction at first (English → Greek). To study both directions, select the cards in Anki's browser, use **Reposition**, and enable the option to shift positions of existing cards (so both card types get interleaved/reordered as you prefer).

New to Python/command-line tools? See [Setup and run (beginner-friendly)](#setup-and-run-beginner-friendly).

AI usage: Core pipeline architecture, data structures, and deck logic are designed and written by hand. AI assistants were used for boilerplate, some parsing glue, and iterating on image-generation prompts. All output was reviewed, tested, and is understood line by line. See AI Usage for details.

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
terrible study tool: no spaced repetition, no audio, no way to drill the example
sentences, no images to stimulate the visual memory.
This project converts the dictionary into the Anki format,
so that the data can actually be *used* for daily practice instead of sitting in a document.

## Pipeline

The project is a chain of small numbered scripts in `src/`, each consuming the output
of the previous one. Intermediate results are kept as files so every step can be
inspected and re-run independently.

| Step | Script | Input | Output |
| --- | --- | --- | --- |
| 1 | `src/01_parse_json_entries.py` | Dictionary PDF | JSON file of `BasicEntry` records |
| 2 | `src/02_create_audios.py` | Entries JSON | Audio files (`.ogg`) for the deck |
| 3 | `src/03_create_images.py` | Entries JSON | Image files (`.jpg`) for the deck |
| 4 | `src/04_enrich_entries_morphologically.py` | Entries JSON + Babiniotis PDF | Enriched entries JSON (`Entry` records) |
| omega | `src/OMEGA_create_anki_package.py` | Enriched entries JSON + audio/images | Anki deck package (`.apkg`) |


<details>
<summary>Click to expand diagram of the pipeline</summary>

```mermaid
flowchart TD
    A[("Dictionary PDF")] -->|"01_parse_json_entries.py"| C["JSON file of `BasicEntry` records"]
    C --> |"02_create_audios.py"| E["Audio files (`.ogg`)"]
    C -->|"03_create_images.py"| G["Image files (`.jpg`)"]
    B[("Babiniotis PDF")] --> D
    C -->|"04_enrich_entries_morphologically.py"| D["Enriched entries JSON (`Entry` records)"]

    D --> |"feed into"| H["Build together"]
    E --> |"feed into"| H
    G --> |"feed into"| H
    H --> |"OMEGA_create_anki_package.py"| Z["Anki deck package (`.apkg`)"]
```

</details>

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

Audio generation uses local TTS models: [Piper](https://github.com/OHF-Voice/piper1-gpl)
with the Greek JOY voice for Greek text, and [Coqui TTS](https://github.com/coqui-ai/TTS)
(`tts_models/en/ljspeech/glow-tts`) for English text.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (the project is fully managed with it, including
  the pinned Python version in `.python-version`),
- **your own legally purchased copy** of the Greek Frequency Dictionary PDF by
  MostUsedWords — it is not included in this repository and must not be
  (see [Disclaimer](#disclaimer)),
- [Anki](https://apps.ankiweb.net/) to import and study the finished deck,
- a GPU is optional: TTS/image generation fall back to CPU automatically (slower).

## Usage

Clone the repository and sync the environment:

```bash
git clone https://github.com/carlolalu/gfd2anki.git
cd gfd2anki
uv sync
```

Then run the steps in order. Use `--help` to see the current arguments for each script:

```bash
# 1. Extract and parse the dictionary PDF into structured JSON entries
uv run python src/01_parse_json_entries.py --help

# 2. Generate audio for the entries
uv run python src/02_create_audios.py --help

# 3. Generate images for the entries
uv run python src/03_create_images.py --help

# 4. Enrich entries with morphological information
uv run python src/04_enrich_entries_morphologically.py --help

# omega. Build the Anki package (from enriched entries + media)
uv run python src/OMEGA_create_anki_package.py --help
```

Run each script with the arguments shown by `--help`. Adjust paths to taste;
intermediate files under a `build/` directory are a convenient convention and
already covered by `.gitignore`. Since the intermediate files contain the
publisher's copyrighted content, **never publish them** — your purchased PDF and
the generated artifacts belong only on your local disk.

## Setup and run (beginner-friendly)

<details>
<summary>Click to expand step-by-step instructions</summary>

### 1. Install the required tools

- Install [uv](https://docs.astral.sh/uv/). `uv` manages Python and project dependencies for you.
- Install [Anki](https://apps.ankiweb.net/) if you want to study the final deck.
- Make sure you have your own legally purchased copy of the dictionary PDF on your computer.

### 2. Download this project

Open a terminal and run:

```bash
git clone https://github.com/carlolalu/gfd2anki.git
cd gfd2anki
```

If you downloaded the project as a ZIP instead of using Git, unzip it and open a terminal inside the project folder.

### 3. Install Python dependencies

Run:

```bash
uv sync
```

This creates a local environment for the project.

### 4. Run the pipeline step by step

Each script has a `--help` option that shows the exact arguments it expects:

```bash
uv run python src/01_parse_json_entries.py --help
```

Run the steps in order (1 -> 2/3/4 -> omega; steps 2, 3, and 4 all take step 1 output). A simple convention is to put generated files in a `build/` folder, for example:

- `build/entries.json` (step 1 output)
- `build/audio/` (step 2 output)
- `build/images/` (step 3 output)
- `build/enriched_entries.json` (step 4 output)
- `build/deck.apkg` (omega output)

The exact command depends on your PDF/pages and chosen paths, so always check `--help` first.

### 5. Import the deck into Anki

Open the generated `.apkg` file with Anki (double-click it, or use Anki's import feature).

After importing, you may notice that only one card direction is shown at first (English → Greek). This is expected with the current package ordering. To make both directions appear, open Anki's **Browse** screen, select the deck's cards, choose **Reposition**, and tick the option that shifts positions of existing cards. Then reorder/reposition the cards as you want.

### Important notes

- Do **not** publish or share the PDF, extracted text, JSON files, generated audio/images, or `.apkg` deck.
- The first run may download model files (TTS/image models) and can take a while.
- If you don't have a GPU, the pipeline can still run on CPU, but image/audio generation will be slower.

</details>

## Third-party models and attribution

This project can use third-party TTS/image models to generate media locally. Model files
and generated media are not included in this repository.

### Greek TTS (Piper)

- **JOY Greek voice** (`el_GR-joy-medium`) — Chara Kaltsou / Gemma4GR project
- License: [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
- Source: https://huggingface.co/Efso/joy-greek-tts
- Project: https://github.com/Efs-O/Gemma4GR
- Attribution: "JOY Greek voice — Gemma4GR project, CC BY-NC 4.0"

If you redistribute the JOY model files, comply with the
CC BY-NC 4.0 terms (attribution and non-commercial use).

### English TTS (Coqui TTS)

- **Coqui TTS** library: [MPL-2.0](https://github.com/coqui-ai/TTS/blob/dev/LICENSE.txt)
- Default model used by this project: `tts_models/en/ljspeech/glow-tts`
  (license listed as MPL in the Coqui model registry)
- Coqui model registry/licenses: https://github.com/coqui-ai/TTS/blob/dev/TTS/.models.json

If you change the Coqui model, check the selected model's license/terms in the
Coqui model registry before redistributing model files.

## Roadmap

The core pipeline is already functional end-to-end (PDF -> parsed entries -> audio/images -> `.apkg`).

Possible improvements:

- [ ] **Clean up verb grammar info**: clean the grammar information for verb entries.
- [ ] **Richer grammar info**: enrich also non-verb entries with grammar informations from a personal/legal Babiniotis reference.
- [ ] **Better image prompts**: generate more concrete image anchors/prompts (instead of simple templates) using a local instruction model (e.g. a small Ministral/Mistral-class model), then feed those prompts into the image-generation step.

## AI Usage

This is the first project where I surrendered to AI and decided to use opencode with Big Pickle to redevelop the already existent part of the pipeline and do the ANKI packaging (I already developed by hand the first part a few months ago in Julia and Rust).

Here is where AI did and did not contribute:

### Written by hand
- Overall pipeline architecture and the choice of intermediate formats for the entries (JSON), the audios (OGG) and the images (JPEG)
- The deck-building logic and note/card model design
- All debugging of the messy real-world problems: PDF extraction edge
  cases, TTS/pytorch environment quirks, prompt iteration strategy

### AI-assisted (generated, then reviewed and adapted)
- Boilerplate and glue code: argument parsing, file handling,
  JSON read/write helpers
- Documentation polish for this README

### Explicitly rejected
- Letting AI design the data schema unreviewed
- Committing generated code I could not rewrite from scratch on demand

### Why this split
If you are evaluating this repo as a portfolio piece: the interesting
decisions are mine, the boilerplate is machine-written, and I can walk
you through any function live. Ask me.

### A final comment on AI for coding

This technology is amazing. You can develop in hours what before you could develop in weeks or months. The downside is that one looses touch with the technology itself. I am glad to have learned Rust, C/C++ and Python before the arrival of AI agents: I would have never mastered otherwise such knowledge as I do now. For this reason, I believe that if you need to produce a project (i.e. you focus on the output) the AI usage is helpful, but if you focus on learning a context (a library, a programming language, a protocol), you should not let AI do anything for you, or maybe at most you should let it have the attitude of a teacher. But you should do things yourself, to learn a context. And knowing contexts is, for now at least, still relevant, in order to desing a proper architecture for the software you build.

## License

See [LICENSE](LICENSE).
