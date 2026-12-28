"""Low-latency Text-to-Speech synthesizer (in-memory Edge Neural TTS + gTTS + LRU cache)."""

from __future__ import annotations

import asyncio
import io
import logging
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import Tuple

import aiohttp
import edge_tts
from gtts import gTTS

from tocvoice.config import DEFAULT_RATE, DEFAULT_VOICE_KEY, VOICES

logger = logging.getLogger(__name__)

_AUDIO_CACHE_MAX_ITEMS = 64
_AUDIO_CACHE: "OrderedDict[Tuple[str, str, str], bytes]" = OrderedDict()
_SHARED_CONNECTOR: aiohttp.TCPConnector | None = None


class TTSError(RuntimeError):
    """Raised when all TTS backends fail to synthesize audio."""


def _get_connector() -> aiohttp.TCPConnector:
    """Return a shared keep-alive TCPConnector bound to the current running event loop."""
    global _SHARED_CONNECTOR
    loop = asyncio.get_running_loop()
    if (
        _SHARED_CONNECTOR is None
        or _SHARED_CONNECTOR.closed
        or getattr(_SHARED_CONNECTOR, "_loop", None) is not loop
    ):
        _SHARED_CONNECTOR = aiohttp.TCPConnector(
            limit=16,
            ttl_dns_cache=300,
            keepalive_timeout=60,
        )
    return _SHARED_CONNECTOR


def _cache_get(key: Tuple[str, str, str]) -> bytes | None:
    data = _AUDIO_CACHE.get(key)
    if data is not None:
        _AUDIO_CACHE.move_to_end(key)
    return data


def _cache_put(key: Tuple[str, str, str], data: bytes) -> None:
    _AUDIO_CACHE[key] = data
    _AUDIO_CACHE.move_to_end(key)
    while len(_AUDIO_CACHE) > _AUDIO_CACHE_MAX_ITEMS:
        _AUDIO_CACHE.popitem(last=False)


def clear_tts_cache() -> None:
    """Clear the in-memory TTS audio cache (useful in tests)."""
    _AUDIO_CACHE.clear()


async def synthesize_speech_bytes(
    text: str,
    *,
    voice_key: str = DEFAULT_VOICE_KEY,
    rate: str = DEFAULT_RATE,
) -> bytes:
    """Synthesize speech directly to MP3 bytes in memory with LRU caching."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Cannot synthesize empty text.")

    voice = VOICES.get(voice_key, VOICES[DEFAULT_VOICE_KEY])
    cache_key = (voice.key, rate, cleaned.lower())
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    if voice.edge_voice:
        try:
            audio_bytes = await asyncio.wait_for(
                _synthesize_edge_bytes(cleaned, voice.edge_voice, rate),
                timeout=8.0,
            )
            if audio_bytes:
                _cache_put(cache_key, audio_bytes)
                return audio_bytes
            raise RuntimeError("edge-tts produced empty audio.")
        except Exception as edge_exc:
            logger.warning("edge-tts failed (%s); falling back to gTTS.", edge_exc)

    try:
        audio_bytes = await asyncio.to_thread(_synthesize_gtts_bytes, cleaned, voice.gtts_lang)
        if audio_bytes:
            _cache_put(cache_key, audio_bytes)
            return audio_bytes
        raise RuntimeError("gTTS produced empty audio.")
    except Exception as gtts_exc:
        raise TTSError(f"Không thể tạo giọng đọc: {gtts_exc}") from gtts_exc


async def synthesize_speech(
    text: str,
    *,
    voice_key: str = DEFAULT_VOICE_KEY,
    rate: str = DEFAULT_RATE,
) -> Path:
    """Synthesize speech to a temporary MP3 file and return its path.

    Caller is responsible for deleting the returned file after playback.
    """
    audio_bytes = await synthesize_speech_bytes(text, voice_key=voice_key, rate=rate)
    tmp = tempfile.NamedTemporaryFile(prefix="tocvoice_", suffix=".mp3", delete=False)
    output_path = Path(tmp.name)
    tmp.write(audio_bytes)
    tmp.close()
    return output_path


async def _synthesize_edge_bytes(text: str, edge_voice: str, rate: str) -> bytes:
    connector = _get_connector()
    communicate = edge_tts.Communicate(
        text=text,
        voice=edge_voice,
        rate=rate,
        connector=connector,
        connect_timeout=5,
        receive_timeout=8,
    )
    buffer = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            buffer.extend(chunk["data"])
    return bytes(buffer)


def _synthesize_gtts_bytes(text: str, lang: str) -> bytes:
    buf = io.BytesIO()
    gTTS(text=text, lang=lang).write_to_fp(buf)
    return buf.getvalue()
