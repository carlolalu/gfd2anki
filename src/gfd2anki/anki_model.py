"""Genanki model and note-building helpers for the Greek Frequency Dictionary deck."""

from __future__ import annotations

import random
from pathlib import Path

import genanki

from gfd2anki.entries import BasicEntry

# This could end up being the same, but it is highly unlikely
MODEL_ID = random.randrange(1 << 30, 1 << 31)
DECK_ID = random.randrange(1 << 30, 1 << 31)

FIELDS = [
    {"name": "frequency_rank"},
    {"name": "greek_word"},
    {"name": "english_word"},
    {"name": "part_of_speech"},
    {"name": "ipa"},
    {"name": "greek_sentence"},
    {"name": "english_sentence"},
    {"name": "image"},
    {"name": "greek_word_audio"},
    {"name": "greek_sentence_audio"},
    {"name": "english_word_audio"},
    {"name": "english_sentence_audio"},
    {"name": "article"},
    {"name": "full_form_on_babiniotis"},
    {"name": "babiniotis_page_range"},
]

CSS = """
.card {
  font-family: arial;
  font-size: 20px;
  text-align: center;
}

.word {
  font-size: 26px;
}
""".strip()

EN_TO_GR_TEMPLATE = {
    "name": "EN -> GR",
    "qfmt": """
{{image}}
<div class="word">{{english_word}}</div>
<div>{{english_word_audio}}</div>
""".strip(),
    "afmt": """
{{FrontSide}}
<hr id="answer">
<div class="word">{{greek_word}}</div>
<div>{{greek_word_audio}}</div>
<div>Rank: {{frequency_rank}}</div>
<div>IPA: {{ipa}}</div>
<div>Part of speech: {{part_of_speech}}</div>
<div>{{article}}</div>
<div>Babiniotis pages: {{babiniotis_page_range}}</div>
<div>{{english_sentence}}</div>
<div>{{english_sentence_audio}}</div>
<div>{{hint:greek_sentence}}</div>
<div>{{greek_sentence_audio}}</div>
<div>{{hint:full_form_on_babiniotis}}</div>
""".strip(),
}

GR_TO_EN_TEMPLATE = {
    "name": "GR -> EN",
    "qfmt": """
<div class="word">{{greek_word}}</div>
<div>{{greek_word_audio}}</div>
""".strip(),
    "afmt": """
{{FrontSide}}
<hr id="answer">
{{image}}
<div class="word">{{english_word}}</div>
<div>{{english_word_audio}}</div>
<div>Rank: {{frequency_rank}}</div>
<div>IPA: {{ipa}}</div>
<div>Part of speech: {{part_of_speech}}</div>
<div>{{article}}</div>
<div>Babiniotis pages: {{babiniotis_page_range}}</div>
<div>{{greek_sentence}}</div>
<div>{{greek_sentence_audio}}</div>
<div>{{hint:english_sentence}}</div>
<div>{{english_sentence_audio}}</div>
<div>{{hint:full_form_on_babiniotis}}</div>
""".strip(),
}


def build_model() -> genanki.Model:
    """Return the genanki model used for dictionary notes."""
    return genanki.Model(
        MODEL_ID,
        "Greek Frequency Dictionary",
        fields=FIELDS,
        templates=[EN_TO_GR_TEMPLATE, GR_TO_EN_TEMPLATE],
        css=CSS,
    )


def _format_babiniotis_page_range(entry: BasicEntry) -> str:
    """Return the Babiniotis page range as a display string."""
    value = getattr(entry, "human_readable_babiniotis_page_range", None)
    if value is None:
        return ""
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return f"{value[0]}-{value[1]}"
    return str(value)


def build_note(
    entry: BasicEntry,
    *,
    model: genanki.Model,
    images_dir: Path,
    audios_dir: Path,
) -> genanki.Note:
    """Build a genanki note for an entry, failing if required media is missing."""
    rank = entry.frequency_rank

    image_path = images_dir / f"image-{rank}.jpg"
    greek_word_audio_path = audios_dir / f"greek-word-{rank}.ogg"
    greek_sentence_audio_path = audios_dir / f"greek-sentence-{rank}.ogg"
    english_word_audio_path = audios_dir / f"english-word-{rank}.ogg"
    english_sentence_audio_path = audios_dir / f"english-sentence-{rank}.ogg"

    required_paths = [
        image_path,
        greek_word_audio_path,
        greek_sentence_audio_path,
        english_word_audio_path,
        english_sentence_audio_path,
    ]
    missing_paths = [path for path in required_paths if not path.is_file()]
    if missing_paths:
        missing_list = ", ".join(str(path) for path in missing_paths)
        raise FileNotFoundError(
            f"Missing required media file(s) for rank {rank}: {missing_list}"
        )

    return genanki.Note(
        model=model,
        fields=[
            str(entry.frequency_rank),
            entry.greek_word,
            entry.english_word,
            entry.part_of_speech,
            entry.ipa,
            entry.greek_sentence,
            entry.english_sentence,
            f'<img src="{image_path.name}">',
            f"[sound:{greek_word_audio_path.name}]",
            f"[sound:{greek_sentence_audio_path.name}]",
            f"[sound:{english_word_audio_path.name}]",
            f"[sound:{english_sentence_audio_path.name}]",
            str(getattr(entry, "article", "")),
            str(getattr(entry, "full_form_on_babiniotis", "")),
            _format_babiniotis_page_range(entry),
        ],
    )
