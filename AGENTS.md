# AGENTS.md

Guidelines for AI coding agents working in this repository.

## Project overview

Pipeline that builds a Greek frequency dictionary from a PDF book in `private-data/`, a folder non-accessible to agents.
Intermediate artifacts are written to `intermediate-data/`.

## Pipeline stages

0. `src/00_extract_pdf_text.py` extracts raw text from pages 11–167 of `private-data/greek-freq-dict.pdf` to `intermediate-data/raw-extracted-text.txt`. It removes the repeated watermark containing the email and transaction number from lines 1 and 2 of `private-data/credentials`, the page number at the top of each page, and the title/column-header block that appears only on page 11. Credentials must never be printed or written to output.
1. `src/01_parse_json_entries.py` parses `intermediate-data/raw-extracted-text.txt` into JSON data in `intermediate-data/entries.json`.
2. `src/02_build_audio.py` use some text-to-speech python library (coqui-tts) to build English and Greek audio for both words and sentences coming from the first stage and puts the audios in `intermediate/audios-greek-words`, `intermediate/audio-greek-sentences`, `intermediate/audio-eng-words` and `intermediate/audio-eng-sentences`.
3. `src/03_build_images.py` use some diffusion image creation python library to build an image for english word/sentence and puts it into `intermediate/images`.
4. `src/04_parse_all_into_anki_package.py` writes the final anki package to `final-data/` exploting the python library genanki.

Each stage reads from the previous stage's output. Run stages in order.

## Commands

Do not run any command. You are responsible to write only the code in `src/`.

## Rules for agents

* Do not ever read into `private-data`.
* Paths are always passed as arguments. Never hardcode absolute paths or assume locations.
* Never delete files under `intermediate-data/`. This directory is read only input.
* Write all artifacts to directories ending with `data`. Never write results to paths outside the workspace.
* `uv.lock` is the source of truth for dependencies. To add a dependency, edit `pyproject.toml` via `uv add` and commit the regenerated lockfile. Never install packages ad hoc into the environment.
* Do not use or install container tools (`podman`, `docker`) from inside this sandbox. The environment here is the execution environment.
* Style is enforced by Ruff. Do not hand format code; run `ruff format` instead.
* Ask before overwriting an existing file in `final-data/` that was produced by a previous full pipeline run.
* PDF text and style extraction lives only in `src/00_extract_pdf_text.py`. Do not call PyMuPDF directly from other modules.
* `private-data/credentials` contains the email on line 1 and the transaction number on line 2.

## Environment notes

Python version and all dependencies come from `uv.lock`. Inside the agent sandbox they are installed at image build time. The host `uv` installation is used only for curation (`uv add`, `uv lock`), never for executing the pipeline on real corpora.

## Verification before finishing

Do not run commands. When you believe a task is complete, report which files under `src/` you created or modified and any assumptions you made.