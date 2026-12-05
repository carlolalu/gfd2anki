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
    def from_dict(cls, d: dict) -> "BasicEntry":
        return cls(**d)