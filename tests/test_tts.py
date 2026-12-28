"""Tests for low-latency in-memory TTS synthesis, LRU cache, and gTTS fallback."""

import pytest

from tocvoice import tts


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    tts.clear_tts_cache()


@pytest.mark.asyncio
async def test_synthesize_speech_uses_edge_tts_and_caches(monkeypatch) -> None:
    calls = 0

    async def fake_edge(text: str, edge_voice: str, rate: str) -> bytes:
        nonlocal calls
        calls += 1
        return b"fake-mp3-edge"

    monkeypatch.setattr(tts, "_synthesize_edge_bytes", fake_edge)
    first = await tts.synthesize_speech_bytes("Xin chào", voice_key="vi_female", rate="+0%")
    second = await tts.synthesize_speech_bytes("xin chào", voice_key="vi_female", rate="+0%")
    assert first == b"fake-mp3-edge"
    assert second == b"fake-mp3-edge"
    assert calls == 1  # Second call served directly from LRU cache


@pytest.mark.asyncio
async def test_synthesize_speech_google_fast_voice_skips_edge(monkeypatch) -> None:
    async def fail_if_called(text: str, edge_voice: str, rate: str) -> bytes:
        raise AssertionError("edge-tts should not be called for vi_google")

    def fake_gtts(text: str, lang: str) -> bytes:
        assert lang == "vi"
        return b"fast-gtts-mp3"

    monkeypatch.setattr(tts, "_synthesize_edge_bytes", fail_if_called)
    monkeypatch.setattr(tts, "_synthesize_gtts_bytes", fake_gtts)

    data = await tts.synthesize_speech_bytes("Alo", voice_key="vi_google")
    assert data == b"fast-gtts-mp3"


@pytest.mark.asyncio
async def test_synthesize_speech_falls_back_to_gtts(monkeypatch) -> None:
    async def failing_edge(text: str, edge_voice: str, rate: str) -> bytes:
        raise RuntimeError("network error")

    def fake_gtts(text: str, lang: str) -> bytes:
        assert lang == "vi"
        return b"fake-mp3-gtts"

    monkeypatch.setattr(tts, "_synthesize_edge_bytes", failing_edge)
    monkeypatch.setattr(tts, "_synthesize_gtts_bytes", fake_gtts)

    path = await tts.synthesize_speech("Xin chào", voice_key="vi_female")
    try:
        assert path.exists()
        assert path.read_bytes() == b"fake-mp3-gtts"
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_synthesize_speech_raises_when_all_fail(monkeypatch) -> None:
    async def failing_edge(text: str, edge_voice: str, rate: str) -> bytes:
        raise RuntimeError("edge down")

    def failing_gtts(text: str, lang: str) -> bytes:
        raise RuntimeError("gtts down")

    monkeypatch.setattr(tts, "_synthesize_edge_bytes", failing_edge)
    monkeypatch.setattr(tts, "_synthesize_gtts_bytes", failing_gtts)

    with pytest.raises(tts.TTSError):
        await tts.synthesize_speech_bytes("Xin chào")


@pytest.mark.asyncio
async def test_synthesize_speech_rejects_empty() -> None:
    with pytest.raises(ValueError):
        await tts.synthesize_speech_bytes("   ")
