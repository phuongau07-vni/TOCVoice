"""Text-to-Speech synthesizer using Microsoft Edge Neural TTS with gTTS fallback."""

from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path

import edge_tts
from gtts import gTTS

from tocvoice.config import DEFAULT_RATE, DEFAULT_VOICE_KEY, VOICES

logger = logging.getLogger(__name__)


class TTSError(RuntimeError):
    """Raised when all TTS backends fail to synthesize audio."""


async def synthesize_speech(
    text: str,
    *,
    voice_key: str = DEFAULT_VOICE_KEY,
    rate: str = DEFAULT_RATE,
) -> Path:
    """Synthesize speech to a temporary MP3 file and return its path.

    Caller is responsible for deleting the returned file after playback.
    """
    if not text.strip():
        raise ValueError("Cannot synthesize empty text.")

    voice = VOICES.get(voice_key, VOICES[DEFAULT_VOICE_KEY])
    tmp = tempfile.NamedTemporaryFile(prefix="tocvoice_", suffix=".mp3", delete=False)
    output_path = Path(tmp.name)
    tmp.close()

    try:
        await asyncio.wait_for(
            _synthesize_edge(text, voice.edge_voice, rate, output_path),
            timeout=12.0,
        )
        if output_path.exists() and output_path.stat().st_size > 0:
            return output_path
        raise RuntimeError("edge-tts produced an empty audio file.")
    except Exception as edge_exc:
        logger.warning("edge-tts failed (%s); falling back to gTTS.", edge_exc)

    try:
        await asyncio.to_thread(_synthesize_gtts, text, voice.gtts_lang, output_path)
        if output_path.exists() and output_path.stat().st_size > 0:
            return output_path
        raise RuntimeError("gTTS produced an empty audio file.")
    except Exception as gtts_exc:
        output_path.unlink(missing_ok=True)
        raise TTSError(f"Không thể tạo giọng đọc: {gtts_exc}") from gtts_exc


async def _synthesize_edge(text: str, edge_voice: str, rate: str, output_path: Path) -> None:
    communicate = edge_tts.Communicate(text=text, voice=edge_voice, rate=rate)
    await communicate.save(str(output_path))


def _synthesize_gtts(text: str, lang: str, output_path: Path) -> None:
    tts = gTTS(text=text, lang=lang)
    tts.save(str(output_path))
