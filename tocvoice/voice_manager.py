"""Per-guild low-latency voice playback queue and connection lifecycle manager."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Dict

import discord

from tocvoice.audio import create_audio_source_from_bytes
from tocvoice.tts import synthesize_speech_bytes

logger = logging.getLogger(__name__)


@dataclass
class SpeechRequest:
    """Single queued TTS item for a guild with optional pre-started synthesis task."""

    text: str
    voice_key: str
    rate: str
    author_name: str
    audio_task: asyncio.Task[bytes] | None = None
    created_at: float = field(default_factory=time.perf_counter)


class GuildVoicePlayer:
    """Manages TTS queue, parallel pre-synthesis, playback, and idle disconnect for a guild."""

    def __init__(
        self,
        guild: discord.Guild,
        *,
        idle_timeout_seconds: int = 1800,
        ffmpeg_executable: str = "ffmpeg",
    ) -> None:
        self.guild = guild
        self.idle_timeout_seconds = idle_timeout_seconds
        self.ffmpeg_executable = ffmpeg_executable
        self.queue: asyncio.Queue[SpeechRequest] = asyncio.Queue()
        self.current_request: SpeechRequest | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self._playback_done = asyncio.Event()
        self._lock = asyncio.Lock()

    @property
    def voice_client(self) -> discord.VoiceClient | None:
        vc = self.guild.voice_client
        return vc if isinstance(vc, discord.VoiceClient) else None

    @property
    def is_busy(self) -> bool:
        vc = self.voice_client
        return bool(
            (vc and (vc.is_playing() or vc.is_paused()))
            or self.current_request is not None
            or not self.queue.empty()
        )

    async def ensure_connected(
        self, channel: discord.VoiceChannel | discord.StageChannel
    ) -> discord.VoiceClient:
        """Connect to or move into the target voice channel."""
        async with self._lock:
            vc = self.voice_client
            if vc and vc.is_connected():
                if vc.channel != channel:
                    await vc.move_to(channel)
                return vc
            return await channel.connect(self_deaf=True)

    async def enqueue(
        self,
        channel: discord.VoiceChannel | discord.StageChannel,
        request: SpeechRequest,
    ) -> int:
        """Start TTS synthesis immediately in parallel with voice connection, then enqueue."""
        if request.audio_task is None:
            request.audio_task = asyncio.create_task(
                synthesize_speech_bytes(
                    request.text,
                    voice_key=request.voice_key,
                    rate=request.rate,
                ),
                name=f"tocvoice-tts-{self.guild.id}",
            )

        try:
            await self.ensure_connected(channel)
        except Exception:
            if request.audio_task and not request.audio_task.done():
                request.audio_task.cancel()
            raise

        position = self.queue.qsize() + (1 if self.current_request is not None else 0)
        await self.queue.put(request)
        self._ensure_worker()
        return position

    def _ensure_worker(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(
                self._worker_loop(),
                name=f"tocvoice-worker-{self.guild.id}",
            )

    async def _wait_for_voice_ready(self, vc: discord.VoiceClient, timeout: float = 2.0) -> None:
        """Return immediately if DAVE E2EE is ready, else wait briefly for handshake."""
        conn = getattr(vc, "_connection", None)
        if conn is None or getattr(conn, "can_encrypt", False):
            return
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            if not vc.is_connected():
                return
            if getattr(conn, "can_encrypt", False):
                return
            dave_ver = getattr(conn, "dave_protocol_version", 0)
            if dave_ver == 0 and getattr(conn, "dave_session", None) is None:
                await asyncio.sleep(0.15)
                if getattr(conn, "dave_protocol_version", 0) == 0:
                    return
            await asyncio.sleep(0.02)

    async def _worker_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            try:
                request = await asyncio.wait_for(
                    self.queue.get(),
                    timeout=self.idle_timeout_seconds,
                )
            except asyncio.TimeoutError:
                logger.info("Idle timeout reached in guild %s; disconnecting.", self.guild.id)
                await self.disconnect()
                return
            except asyncio.CancelledError:
                return

            self.current_request = request
            try:
                vc = self.voice_client
                if not vc or not vc.is_connected():
                    if request.audio_task and not request.audio_task.done():
                        request.audio_task.cancel()
                    logger.info("Voice client disconnected before playing in guild %s.", self.guild.id)
                    continue

                if request.audio_task is not None:
                    audio_bytes = await request.audio_task
                else:
                    audio_bytes = await synthesize_speech_bytes(
                        request.text,
                        voice_key=request.voice_key,
                        rate=request.rate,
                    )

                vc = self.voice_client
                if not vc or not vc.is_connected():
                    continue

                # Decode in RAM (~6ms) and wait for DAVE readiness in parallel
                source, _ = await asyncio.gather(
                    asyncio.to_thread(
                        create_audio_source_from_bytes,
                        audio_bytes,
                        ffmpeg_executable=self.ffmpeg_executable,
                    ),
                    self._wait_for_voice_ready(vc),
                )

                conn = getattr(vc, "_connection", None)
                latency_ms = (time.perf_counter() - request.created_at) * 1000.0
                logger.info(
                    "Playing TTS in guild %s | latency=%.0fms | bytes=%d | dave_ver=%s | can_encrypt=%s",
                    self.guild.id,
                    latency_ms,
                    len(audio_bytes),
                    getattr(conn, "dave_protocol_version", None),
                    getattr(conn, "can_encrypt", None),
                )

                self._playback_done.clear()

                def _after_playback(err: Exception | None) -> None:
                    if err:
                        logger.error("Playback error in guild %s: %s", self.guild.id, err)
                    loop.call_soon_threadsafe(self._playback_done.set)

                vc.play(source, after=_after_playback)
                await self._playback_done.wait()
            except asyncio.CancelledError:
                if request.audio_task and not request.audio_task.done():
                    request.audio_task.cancel()
                raise
            except Exception as exc:
                logger.exception("Error playing TTS in guild %s: %s", self.guild.id, exc)
            finally:
                self.current_request = None
                self.queue.task_done()

    def skip(self) -> bool:
        """Skip the currently playing audio item."""
        vc = self.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            return True
        return False

    def clear_queue(self) -> int:
        """Remove all pending items from the queue and cancel their pre-synthesis tasks."""
        cleared = 0
        while not self.queue.empty():
            try:
                item = self.queue.get_nowait()
                if item.audio_task and not item.audio_task.done():
                    item.audio_task.cancel()
                self.queue.task_done()
                cleared += 1
            except asyncio.QueueEmpty:
                break
        return cleared

    async def stop_and_clear(self) -> int:
        """Clear pending items and stop current playback."""
        cleared = self.clear_queue()
        self.skip()
        return cleared

    async def disconnect(self) -> bool:
        """Clear queue, stop playback, and disconnect from voice channel."""
        self.clear_queue()
        vc = self.voice_client
        if vc and vc.is_playing():
            vc.stop()
        if vc and vc.is_connected():
            await vc.disconnect(force=False)
            return True
        return False


class VoiceManager:
    """Registry of GuildVoicePlayer instances keyed by guild ID."""

    def __init__(
        self,
        *,
        idle_timeout_seconds: int = 1800,
        ffmpeg_executable: str = "ffmpeg",
    ) -> None:
        self._idle_timeout_seconds = idle_timeout_seconds
        self._ffmpeg_executable = ffmpeg_executable
        self._players: Dict[int, GuildVoicePlayer] = {}

    def get_player(self, guild: discord.Guild) -> GuildVoicePlayer:
        player = self._players.get(guild.id)
        if player is None:
            player = GuildVoicePlayer(
                guild,
                idle_timeout_seconds=self._idle_timeout_seconds,
                ffmpeg_executable=self._ffmpeg_executable,
            )
            self._players[guild.id] = player
        return player

    async def cleanup_guild(self, guild_id: int) -> None:
        player = self._players.pop(guild_id, None)
        if player:
            await player.disconnect()
