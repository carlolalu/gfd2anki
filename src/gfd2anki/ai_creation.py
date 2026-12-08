"""AI/TTS helpers for generating audio data."""

from __future__ import annotations

import io

import soundfile as sf
import torch
from TTS.api import TTS


def synthesize_ogg_bytes(tts_api: TTS, text: str) -> bytes:
    """Synthesize *text* to OGG/Vorbis audio bytes.

    The intermediate WAV is generated in memory (no temporary file on disk).
    """
    wav_buffer = io.BytesIO()
    tts_api.tts_to_file(text=text, file_path=wav_buffer)

    # Reset the buffer cursor to the initial position
    wav_buffer.seek(0)

    wav_data, sample_rate = sf.read(wav_buffer)

    ogg_buffer = io.BytesIO()
    sf.write(
        ogg_buffer,
        wav_data,
        samplerate=sample_rate,
        format="OGG",
        subtype="VORBIS",
    )
    return ogg_buffer.getvalue()


def get_greek_tts_api() -> TTS:
    """Return a TTS API configured for Greek speech synthesis."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return TTS("tts_models/ell/fairseq/vits").to(device)


def get_english_tts_api() -> TTS:
    """Return a TTS API configured for English speech synthesis."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return TTS("tts_models/en/ljspeech/glow-tts").to(device)
