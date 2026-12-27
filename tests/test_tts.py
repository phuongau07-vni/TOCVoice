"""Tests for TTS synthesis and gTTS fallback behavior."""

from pathlib import Path

import pytest

from tocvoice import tts


@pytest.mark.asyncio
async def test_synthesize_speech_uses_edge_tts(monkeypatch) -> None:
    async def fake_edge(text: str, edge_voice: str, rate: str, output_path: Path) -> None:
        output_path.write_bytes(b"fake-mp3-edge")

    monkeypatch.setattr(tts, "_synthesize_edge", fake_edge)
    path = await tts.synthesize_speech("Xin chào", voice_key="vi_female", rate="+0%")
    try:
        assert path.exists()
        assert path.read_bytes() == b"fake-mp3-edge"
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_synthesize_speech_falls_back_to_gtts(monkeypatch) -> None:
    async def failing_edge(text: str, edge_voice: str, rate: str, output_path: Path) -> None:
        raise RuntimeError("network error")

    def fake_gtts(text: str, lang: str, output_path: Path) -> None:
        assert lang == "vi"
        output_path.write_bytes(b"fake-mp3-gtts")

    monkeypatch.setattr(tts, "_synthesize_edge", failing_edge)
    monkeypatch.setattr(tts, "_synthesize_gtts", fake_gtts)

    path = await tts.synthesize_speech("Xin chào", voice_key="vi_female")
    try:
        assert path.exists()
        assert path.read_bytes() == b"fake-mp3-gtts"
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_synthesize_speech_raises_when_all_fail(monkeypatch) -> None:
    async def failing_edge(text: str, edge_voice: str, rate: str, output_path: Path) -> None:
        raise RuntimeError("edge down")

    def failing_gtts(text: str, lang: str, output_path: Path) -> None:
        raise RuntimeError("gtts down")

    monkeypatch.setattr(tts, "_synthesize_edge", failing_edge)
    monkeypatch.setattr(tts, "_synthesize_gtts", failing_gtts)

    with pytest.raises(tts.TTSError):
        await tts.synthesize_speech("Xin chào")


@pytest.mark.asyncio
async def test_synthesize_speech_rejects_empty() -> None:
    with pytest.raises(ValueError):
        await tts.synthesize_speech("   ")
