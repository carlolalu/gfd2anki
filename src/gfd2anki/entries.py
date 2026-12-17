from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class BasicEntry:
    frequency_rank: int
    greek_word: str
    english_word: str
    part_of_speech: str
    ipa: str
    greek_sentence: str
    english_sentence: str

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> BasicEntry:
        return cls(**data)


@dataclass(slots=True)
class Entry(BasicEntry):
    article: str
    full_form_on_babiniotis: str
    human_readable_babiniotis_page_range: tuple[int, int] | None

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> Entry:
        return cls(**data)

    @classmethod
    def from_basic_entry(
        cls,
        entry: BasicEntry,
        *,
        article: str,
        full_form_on_babiniotis: str,
        human_readable_babiniotis_page_range: tuple[int, int] | None,
    ) -> Entry:
        return cls(
            frequency_rank=entry.frequency_rank,
            greek_word=entry.greek_word,
            english_word=entry.english_word,
            part_of_speech=entry.part_of_speech,
            ipa=entry.ipa,
            greek_sentence=entry.greek_sentence,
            english_sentence=entry.english_sentence,
            article=article,
            full_form_on_babiniotis=full_form_on_babiniotis,
            human_readable_babiniotis_page_range=human_readable_babiniotis_page_range,
        )
