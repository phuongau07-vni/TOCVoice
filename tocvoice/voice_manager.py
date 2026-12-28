"""Per-guild voice playback queue and connection lifecycle manager."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import discord

from tocvoice.audio import create_audio_source
from tocvoice.tts import synthesize_speech

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SpeechRequest:
    """Single queued TTS item for a guild."""

    text: str
    voice_key: str
    rate: str
    author_name: str


class GuildVoicePlayer:
    """Manages TTS queue, playback, and idle disconnect for a single guild."""

    def __init__(
        self,
        guild: discord.Guild,
        *,
        idle_timeout_seconds: int = 300,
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

    async def ensure_connected(self, channel: discord.VoiceChannel | discord.StageChannel) -> discord.VoiceClient:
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
        """Ensure voice connection and enqueue a speech request. Returns queue position."""
        await self.ensure_connected(channel)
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

    async def _wait_for_voice_ready(self, vc: discord.VoiceClient, timeout: float = 3.0) -> None:
        """Wait briefly for Discord DAVE E2EE session to finish handshake before sending audio."""
        conn = getattr(vc, "_connection", None)
        if conn is None:
            return
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            if not vc.is_connected():
                return
            can_encrypt = getattr(conn, "can_encrypt", False)
            dave_ver = getattr(conn, "dave_protocol_version", 0)
            if can_encrypt:
                return
            if dave_ver == 0 and getattr(conn, "dave_session", None) is None:
                # Non-DAVE channel or handshake not started yet; give brief settle window
                await asyncio.sleep(0.3)
                if getattr(conn, "dave_protocol_version", 0) == 0:
                    return
            await asyncio.sleep(0.05)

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
            audio_path: Path | None = None
            try:
                vc = self.voice_client
                if not vc or not vc.is_connected():
                    logger.info("Voice client disconnected before playing in guild %s.", self.guild.id)
                    continue

                logger.info(
                    "Synthesizing TTS in guild %s (voice=%s, rate=%s): %s",
                    self.guild.id,
                    request.voice_key,
                    request.rate,
                    request.text,
                )
                audio_path = await synthesize_speech(
                    request.text,
                    voice_key=request.voice_key,
                    rate=request.rate,
                )
                logger.info(
                    "Synthesized TTS file (%d bytes) for guild %s.",
                    audio_path.stat().st_size,
                    self.guild.id,
                )

                vc = self.voice_client
                if not vc or not vc.is_connected():
                    continue

                await self._wait_for_voice_ready(vc)
                conn = getattr(vc, "_connection", None)
                logger.info(
                    "Starting TTS playback in guild %s | dave_ver=%s | can_encrypt=%s",
                    self.guild.id,
                    getattr(conn, "dave_protocol_version", None),
                    getattr(conn, "can_encrypt", None),
                )

                self._playback_done.clear()

                def _after_playback(err: Exception | None) -> None:
                    if err:
                        logger.error("Playback error in guild %s: %s", self.guild.id, err)
                    loop.call_soon_threadsafe(self._playback_done.set)

                source = await asyncio.to_thread(
                    create_audio_source,
                    audio_path,
                    ffmpeg_executable=self.ffmpeg_executable,
                )
                vc.play(source, after=_after_playback)
                await self._playback_done.wait()
                logger.info("Finished TTS playback in guild %s.", self.guild.id)
            except asyncio.CancelledError:
                if audio_path:
                    audio_path.unlink(missing_ok=True)
                raise
            except Exception as exc:
                logger.exception("Error playing TTS in guild %s: %s", self.guild.id, exc)
            finally:
                self.current_request = None
                if audio_path:
                    audio_path.unlink(missing_ok=True)
                self.queue.task_done()

    def skip(self) -> bool:
        """Skip the currently playing audio item."""
        vc = self.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            return True
        return False

    def clear_queue(self) -> int:
        """Remove all pending items from the queue."""
        cleared = 0
        while not self.queue.empty():
            try:
                self.queue.get_nowait()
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
        idle_timeout_seconds: int = 300,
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
