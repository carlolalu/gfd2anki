"""AI/TTS helpers for generating audio data."""

from __future__ import annotations

import io
import wave
from pathlib import Path

import soundfile as sf
import torch
from piper_tts import PiperVoice
from TTS.api import TTS

cache_dir = Path(".cache")
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def download_greek_piper_model() -> Path:
    """Download the Greek Piper JOY voice model into the local cache if missing."""
    piper_cache_dir = cache_dir / "piper"
    piper_cache_dir.mkdir(parents=True, exist_ok=True)

    from piper_tts.download_voices import download_voice

    voice_name = "el_GR-joy-medium"
    resolved_voice_name = download_voice(voice_name, piper_cache_dir)
    return piper_cache_dir / f"{resolved_voice_name}.onnx"


def load_greek_piper_voice(model_path: Path) -> PiperVoice:
    """Load a Piper voice model from a local .onnx path."""
    return PiperVoice.load(str(model_path), use_cuda=(DEVICE == "cuda"))


def wav_buffer_to_ogg_bytes(wav_buffer: io.BytesIO) -> bytes:
    """Convert a WAV audio buffer to OGG/Vorbis bytes."""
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


def synthesize_english_ogg_bytes(tts_api: TTS, *, english_text: str) -> bytes:
    """Synthesize English text to OGG/Vorbis audio bytes."""
    wav_buffer = io.BytesIO()
    tts_api.tts_to_file(text=english_text, file_path=wav_buffer)
    return wav_buffer_to_ogg_bytes(wav_buffer)


def synthesize_greek_ogg_bytes(voice: PiperVoice, *, greek_text: str) -> bytes:
    """Synthesize Greek text to OGG/Vorbis audio bytes."""
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, "wb") as wav_file:
        voice.synthesize_wav(greek_text, wav_file)
    return wav_buffer_to_ogg_bytes(wav_buffer)


def get_english_tts_api() -> TTS:
    """Return a TTS API configured for English speech synthesis."""
    return TTS("tts_models/en/ljspeech/glow-tts").to(DEVICE)
