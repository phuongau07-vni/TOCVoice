"""Lightweight audio decoding and Opus loader (no FFmpeg binary required)."""

from __future__ import annotations

import io
import logging
import shutil
from pathlib import Path

import discord

logger = logging.getLogger(__name__)


def ensure_opus_loaded() -> bool:
    """Ensure libopus is loaded in discord.py (system libopus or bundled opuscodec)."""
    if discord.opus.is_loaded():
        return True

    try:
        discord.opus._load_default()
        if discord.opus.is_loaded():
            return True
    except Exception:
        pass

    try:
        import opuscodec

        discord.opus.load_opus(opuscodec.__file__)
        if discord.opus.is_loaded():
            logger.info("Loaded Opus from bundled opuscodec: %s", opuscodec.__file__)
            return True
    except Exception as exc:
        logger.warning("Failed to load bundled opuscodec: %s", exc)

    return discord.opus.is_loaded()


def create_audio_source(audio_path: Path, *, ffmpeg_executable: str = "ffmpeg") -> discord.AudioSource:
    """Create a Discord AudioSource from an MP3 file.

    Prefers in-memory miniaudio decoding + libopus (tiny footprint, no FFmpeg needed),
    with automatic fallback to FFmpegOpusAudio if available.
    """
    try:
        import miniaudio

        if ensure_opus_loaded():
            decoded = miniaudio.decode_file(
                str(audio_path),
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=2,
                sample_rate=48000,
            )
            return discord.PCMAudio(io.BytesIO(decoded.samples.tobytes()))
    except Exception as exc:
        logger.warning("miniaudio decoding failed (%s); falling back to FFmpeg.", exc)

    if shutil.which(ffmpeg_executable) or Path(ffmpeg_executable).is_file():
        return discord.FFmpegOpusAudio(str(audio_path), executable=ffmpeg_executable)

    raise RuntimeError(
        "Không thể giải mã âm thanh: thiếu miniaudio/opuscodec và không tìm thấy FFmpeg."
    )
