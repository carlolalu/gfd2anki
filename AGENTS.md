# AGENTS.md

## Project overview
- `gfd2anki` is a pipeline that converts a legally purchased Greek Frequency Dictionary PDF (MostUsedWords) into an Anki deck.
- The repository contains pipeline code only. Do **not** read, add or distribute publisher-owned content.

## Critical content/legal constraints
- Never read, commit, publish, or redistribute dictionary source material or derived artifacts, including:
  - purchased PDF copies
  - extracted raw text
  - intermediate JSON files
  - generated audio/images
  - compiled decks (`.apkg`)
- Follow the project disclaimer in `README.md`.

## Repository layout
- `src/01_parse_json_entries.py` — PDF -> structured JSON entries (`BasicEntry` records)
- `src/02_create_audios.py` — entries JSON -> audio files (`.ogg`)
- `src/03_create_images.py` — entries JSON -> image files (`.jpg`)
- `src/04_enrich_entries_morphologically.py` — entries JSON + Babiniotis PDF -> enriched entries JSON (`Entry` records)
- `src/OMEGA_create_anki_package.py` — enriched entries JSON + images + audios -> Anki package (`.apkg`)
- Pipeline is intentionally stepwise; each script consumes previous steps’ output and should remain runnable independently.

## Data/format expectations (from current pipeline)
- Parsed entries include: frequency rank, Greek headword, English translation, part of speech, IPA, Greek example sentence, English example sentence.
- Parsing is strict by design (sequential ranks, Greek/English validation, fail loudly on malformed input). Preserve this behavior unless explicitly requested otherwise.

## Environment / command policy
- Do **not** run `uv` commands yourself.
- When environment setup, dependency changes, or script execution is needed, suggest the exact `uv` commands for the user to run (do not execute them).
- Do **not** read or modify `.opencode/service.json` (restricted by project config).

## Git policy
- Never run git commands that mutate repository state.
  - Examples of forbidden mutating commands: `git add`, `git commit`, `git push`, `git pull`, `git merge`, `git rebase`, `git checkout`, `git switch` (when changing state), `git restore`, `git reset`, `git clean`, `git stash`, `git tag` (mutating), `git apply`.
- The user handles all git commits and any other git state changes themselves.
- Read-only git inspection commands are allowed only when needed (e.g., `git status`, `git diff`).

## Code change workflow
- When asked to implement changes, write the code.
- After writing/editing code, remind the user to run `ruff` in this order:
  1. `ruff format ...`
  2. `ruff check ...`
- Do **not** run `ruff` yourself (neither `ruff format` nor `ruff check`).
- Do **not** auto-fix lint issues (do not suggest `ruff check --fix` unless the user explicitly asks).
- If the user shares `ruff check` output, explain the issues and the possible fixes clearly, then ask the user whether they want you to implement those fixes.
- Keep changes minimal and consistent with existing project structure and style.

## Agent working rules
- Prefer inspecting actual files before making assumptions.
- Before deleting or overwriting unfamiliar files, confirm they are not user work/artifacts.
- Do not invent tests or commands; base suggestions on the actual project state.
