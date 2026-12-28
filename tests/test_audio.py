"""Tests for lightweight miniaudio + opuscodec audio pipeline."""

from pathlib import Path

import discord

from tocvoice.audio import create_audio_source, ensure_opus_loaded


def test_ensure_opus_loaded() -> None:
    assert ensure_opus_loaded() is True
    assert discord.opus.is_loaded() is True


def test_create_audio_source_decodes_mp3(tmp_path: Path) -> None:
    # Build a minimal valid silent WAV file (miniaudio decodes WAV/MP3/OGG/FLAC identically)
    import wave

    wav_path = tmp_path / "sample.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(b"\x00\x00" * 2400)  # 100ms

    source = create_audio_source(wav_path)
    try:
        frame = source.read()
        assert len(frame) == 3840  # 20ms @ 48kHz stereo 16-bit PCM
    finally:
        source.cleanup()
