"""Per-guild settings persistence for TOCVoice."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Dict

from tocvoice.config import ALLOWED_RATES, DEFAULT_RATE, DEFAULT_VOICE_KEY, VOICES

logger = logging.getLogger(__name__)


@dataclass
class GuildSettings:
    """Voice and behavior preferences for a single Discord server."""

    voice_key: str = DEFAULT_VOICE_KEY
    rate: str = DEFAULT_RATE
    auto_read_channel_id: int | None = None
    greet_enabled: bool = True


class SettingsStore:
    """JSON-backed storage for guild voice preferences."""

    def __init__(
        self,
        file_path: Path,
        *,
        default_voice: str = DEFAULT_VOICE_KEY,
        default_rate: str = DEFAULT_RATE,
    ) -> None:
        self._file_path = file_path
        self._default_voice = default_voice if default_voice in VOICES else DEFAULT_VOICE_KEY
        self._default_rate = default_rate if default_rate in ALLOWED_RATES else DEFAULT_RATE
        self._cache: Dict[str, GuildSettings] = {}
        self._load()

    def _load(self) -> None:
        if not self._file_path.exists():
            return
        try:
            raw = json.loads(self._file_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return
            for guild_id, entry in raw.items():
                if not isinstance(entry, dict):
                    continue
                voice_key = entry.get("voice_key", self._default_voice)
                rate = entry.get("rate", self._default_rate)
                if voice_key not in VOICES:
                    voice_key = self._default_voice
                if rate not in ALLOWED_RATES:
                    rate = self._default_rate

                raw_channel = entry.get("auto_read_channel_id")
                auto_read_channel_id = int(raw_channel) if isinstance(raw_channel, int) else None
                greet_enabled = bool(entry.get("greet_enabled", True))

                self._cache[str(guild_id)] = GuildSettings(
                    voice_key=voice_key,
                    rate=rate,
                    auto_read_channel_id=auto_read_channel_id,
                    greet_enabled=greet_enabled,
                )
        except Exception as exc:
            logger.warning("Failed to load guild settings from %s: %s", self._file_path, exc)

    def _save(self) -> None:
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {gid: asdict(settings) for gid, settings in self._cache.items()}
        self._file_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def get(self, guild_id: int) -> GuildSettings:
        key = str(guild_id)
        if key not in self._cache:
            return GuildSettings(voice_key=self._default_voice, rate=self._default_rate)
        return self._cache[key]

    def set_voice(self, guild_id: int, voice_key: str) -> GuildSettings:
        if voice_key not in VOICES:
            raise ValueError(f"Unsupported voice key: {voice_key}")
        updated = replace(self.get(guild_id), voice_key=voice_key)
        self._cache[str(guild_id)] = updated
        self._save()
        return updated

    def set_rate(self, guild_id: int, rate: str) -> GuildSettings:
        if rate not in ALLOWED_RATES:
            raise ValueError(f"Unsupported rate: {rate}")
        updated = replace(self.get(guild_id), rate=rate)
        self._cache[str(guild_id)] = updated
        self._save()
        return updated

    def set_auto_read_channel(self, guild_id: int, channel_id: int | None) -> GuildSettings:
        updated = replace(self.get(guild_id), auto_read_channel_id=channel_id)
        self._cache[str(guild_id)] = updated
        self._save()
        return updated

    def set_greet_enabled(self, guild_id: int, enabled: bool) -> GuildSettings:
        updated = replace(self.get(guild_id), greet_enabled=enabled)
        self._cache[str(guild_id)] = updated
        self._save()
        return updated
