# AGENTS.md

Guidelines for AI coding agents working in this repository.

## Project overview

Pipeline that builds a Greek frequency dictionary from a PDF book in `private-data/`, a folder non-accessible to agents.
Intermediate artifacts are written to `intermediate-data/`.

## Pipeline stages

0. `src/00_extract_pdf_text.py` extracts raw text from `private-data/greek-freq-dict.pdf` to `intermediate-data/raw-extracted-text.txt`.
   - Page constants are `FIRST_DICT_PAGE = 11` and `LAST_DICT_PAGE = 167`.
   - Keep the current selection `doc.select(range(FIRST_DICT_PAGE, LAST_DICT_PAGE))`. In this PDF the printed header number equals the Python page index: Okular page = Python index + 1, printed header = Okular page - 1. Using `FIRST_DICT_PAGE - 1` includes the unwanted header 10.
   - Read `private-data/credentials`: line 1 is the email, line 2 is the transaction number.
   - Remove the repeated watermark line containing those values, the leading page number on each page, and the title/column-header block that appears only on the first selected page.
   - Use line-based logic only; do not use `re`.
   - Never print, log, or write credential values.
1. `src/gfd2anki/entries.py` defines `BasicEntry` as a `@dataclass(slots=True)` with fields `frequency_rank`, `greek_word`, `english_word`, `part_of_speech`, `ipa`, `greek_sentence`, and `english_sentence`.
   `src/01_parse_json_entries.py` parses `intermediate-data/raw-extracted-text.txt` into `intermediate-data/entries.json`.
   - Filter out empty and whitespace-only lines with `splitlines()` and `strip()`.
   - Use a single `line_number` index. Do not introduce a cursor, iterator, peekable, or rollback logic.
   - Parse in this order: frequency rank, Greek word, English word, part of speech, IPA, Greek sentence, English sentence.
   - Frequency ranks start at 1 and must increase by exactly 1; otherwise raise an error.
   - The Greek word must contain modern Greek, using only `U+0370–U+03FF`.
   - The English word and part of speech must be English: ASCII plus whitespace and General Punctuation `U+2000–U+206F`, with at least one ASCII letter.
   - IPA is taken by position.
   - The Greek sentence consists of consecutive modern-Greek lines, at most 4, joined with spaces.
   - The English sentence consists of consecutive non-rank lines, at most 4, joined with spaces. Its first line must start with `-` after `lstrip()`; keep the `-`.
   - End-of-file is allowed after the final English sentence; otherwise the next line must be the next frequency rank.
   - `get_line()` must raise: `Unexpected end of input while reading {field} for the entry of rank {rank}`.
   - Write plain JSON using `dataclasses.asdict()` with `ensure_ascii=False` and `indent=2`.
2. `src/02_build_audio.py` use some text-to-speech python library (coqui-tts) to build English and Greek audio for both words and sentences coming from the first stage and puts the audios in `intermediate/audios-greek-words`, `intermediate/audio-greek-sentences`, `intermediate/audio-eng-words` and `intermediate/audio-eng-sentences`.
3. `src/03_build_images.py` use some diffusion image creation python library to build an image for english word/sentence and puts it into `intermediate/images`.
4. `src/04_parse_all_into_anki_package.py` writes the final anki package to `final-data/` exploting the python library genanki.

Each stage reads from the previous stage's output. Run stages in order.

## Commands

Do not run any command. You are responsible to write only the code in `src/`. Only modify `AGENTS.md` when the user explicitly asks.

## Rules for agents

* Do not ever read into `private-data`.
* Paths are always passed as arguments. Never hardcode absolute paths or assume locations.
* Never delete files under `intermediate-data/`. This directory is read only input.
* Write all artifacts to directories ending with `data`. Never write results to paths outside the workspace.
* Do not use `from __future__ import annotations`.
* Do not use `re` for line-based parsing; handle lines individually.
* Genanki is only for final packaging in stage 4. Intermediate data is plain `BasicEntry` JSON, never genanki objects.
* `uv.lock` is the source of truth for dependencies. To add a dependency, edit `pyproject.toml` via `uv add`. Commit the regenerated lockfile only when the user explicitly asks for a commit. Never install packages ad hoc into the environment.
* Do not use or install container tools (`podman`, `docker`) from inside this sandbox. The environment here is the execution environment.
* Style is enforced by Ruff in the normal development environment. In this sandbox, do not run commands; write already-formatted code.
* Ask before overwriting an existing file in `final-data/` that was produced by a previous full pipeline run.
* Do not change the stage 0 page-selection expression without explicit user confirmation.
* PDF text and style extraction lives only in `src/00_extract_pdf_text.py`. Do not call PyMuPDF directly from other modules.
* `private-data/credentials` contains the email on line 1 and the transaction number on line 2.

## Environment notes

Python version and all dependencies come from `uv.lock`. Inside the agent sandbox they are installed at image build time. The host `uv` installation is used only for curation (`uv add`, `uv lock`), never for executing the pipeline on real corpora.

## Verification before finishing

Do not run commands. When you believe a task is complete, report which files under `src/` you created or modified and any assumptions you made.
