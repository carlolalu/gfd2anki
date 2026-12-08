"""AI/TTS helpers for generating audio data."""

from __future__ import annotations

import io
from pathlib import Path

import soundfile as sf
import torch
from TTS.api import TTS

cache_dir = Path(".cache")


def download_greek_piper_model() -> Path:
    """Download the Greek Piper JOY voice model into the local cache if missing."""
    piper_cache_dir = cache_dir / "piper"
    piper_cache_dir.mkdir(parents=True, exist_ok=True)

    from piper_tts.download_voices import download_voice

    voice_name = "el_GR-joy-medium"
    resolved_voice_name = download_voice(voice_name, piper_cache_dir)
    return piper_cache_dir / f"{resolved_voice_name}.onnx"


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
