"""Configuration and voice catalog for TOCVoice."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class VoiceOption:
    """Represents a selectable TTS voice."""

    key: str
    label: str
    edge_voice: str
    gtts_lang: str


VOICES: Dict[str, VoiceOption] = {
    "vi_female": VoiceOption(
        key="vi_female",
        label="Tiếng Việt - Hoài My (Nữ)",
        edge_voice="vi-VN-HoaiMyNeural",
        gtts_lang="vi",
    ),
    "vi_male": VoiceOption(
        key="vi_male",
        label="Tiếng Việt - Nam Minh (Nam)",
        edge_voice="vi-VN-NamMinhNeural",
        gtts_lang="vi",
    ),
    "vi_google": VoiceOption(
        key="vi_google",
        label="Tiếng Việt - Chị Google (Siêu nhanh)",
        edge_voice="",
        gtts_lang="vi",
    ),
    "en_female": VoiceOption(
        key="en_female",
        label="English - Jenny (Female)",
        edge_voice="en-US-JennyNeural",
        gtts_lang="en",
    ),
    "en_male": VoiceOption(
        key="en_male",
        label="English - Guy (Male)",
        edge_voice="en-US-GuyNeural",
        gtts_lang="en",
    ),
    "ja_female": VoiceOption(
        key="ja_female",
        label="日本語 - Nanami (Female)",
        edge_voice="ja-JP-NanamiNeural",
        gtts_lang="ja",
    ),
    "ko_female": VoiceOption(
        key="ko_female",
        label="한국어 - SunHi (Female)",
        edge_voice="ko-KR-SunHiNeural",
        gtts_lang="ko",
    ),
    "zh_female": VoiceOption(
        key="zh_female",
        label="中文 - Xiaoxiao (Female)",
        edge_voice="zh-CN-XiaoxiaoNeural",
        gtts_lang="zh-CN",
    ),
}

DEFAULT_VOICE_KEY = "vi_female"
DEFAULT_RATE = "+0%"
ALLOWED_RATES = ("-40%", "-20%", "-10%", "+0%", "+10%", "+20%", "+40%", "+60%")

# Permissions bitmask: View Channel (1024) + Send Messages (2048) + Connect (1048576) + Speak (2097152)
BOT_PERMISSIONS_INT = 3148800


_PLACEHOLDER_TOKENS = {
    "",
    "your_discord_bot_token_here",
    "dan_token_cua_anh_vao_day",
    "dan_token_cua_ban_vao_day",
}


def _is_valid_token_value(value: str) -> bool:
    cleaned = value.strip().strip('"').strip("'")
    return cleaned.lower() not in _PLACEHOLDER_TOKENS


def read_token_file(file_path: Path) -> str:
    """Read DISCORD_TOKEN from a plain text file (supports KEY=VALUE or raw token)."""
    if not file_path.is_file():
        return ""
    for raw_line in file_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, _, val = line.partition("=")
            if key.strip() == "DISCORD_TOKEN":
                candidate = val.strip().strip('"').strip("'")
                return candidate if _is_valid_token_value(candidate) else ""
        elif " " not in line:
            candidate = line.strip('"').strip("'")
            return candidate if _is_valid_token_value(candidate) else ""
    return ""


@dataclass(frozen=True)
class BotConfig:
    """Runtime configuration loaded from environment variables."""

    token: str
    guild_id: int | None
    default_voice: str
    default_rate: str
    max_text_length: int
    idle_timeout_seconds: int
    data_dir: Path
    ffmpeg_executable: str

    @classmethod
    def from_env(cls) -> "BotConfig":
        raw_token = os.getenv("DISCORD_TOKEN", "").strip().strip('"').strip("'")
        token = raw_token if _is_valid_token_value(raw_token) else ""
        if not token:
            for candidate_path in (Path("token.txt"), Path(__file__).resolve().parent.parent / "token.txt"):
                token = read_token_file(candidate_path)
                if token:
                    break

        raw_guild_id = os.getenv("DISCORD_GUILD_ID", "").strip()
        guild_id = int(raw_guild_id) if raw_guild_id.isdigit() else None

        default_voice = os.getenv("DEFAULT_VOICE", DEFAULT_VOICE_KEY).strip()
        if default_voice not in VOICES:
            default_voice = DEFAULT_VOICE_KEY

        default_rate = os.getenv("DEFAULT_RATE", DEFAULT_RATE).strip()
        if default_rate not in ALLOWED_RATES:
            default_rate = DEFAULT_RATE

        max_text_length = int(os.getenv("MAX_TEXT_LENGTH", "300"))
        idle_timeout_seconds = int(os.getenv("IDLE_TIMEOUT_SECONDS", "1800"))
        data_dir = Path(os.getenv("DATA_DIR", "data"))
        raw_ffmpeg = os.getenv("FFMPEG_EXECUTABLE", "ffmpeg").strip() or "ffmpeg"
        ffmpeg_executable = resolve_ffmpeg_executable(raw_ffmpeg)

        return cls(
            token=token,
            guild_id=guild_id,
            default_voice=default_voice,
            default_rate=default_rate,
            max_text_length=max(20, min(max_text_length, 1000)),
            idle_timeout_seconds=max(30, idle_timeout_seconds),
            data_dir=data_dir,
            ffmpeg_executable=ffmpeg_executable,
        )


def resolve_ffmpeg_executable(preferred: str = "ffmpeg") -> str:
    """Return system FFmpeg path if installed, else fall back to bundled imageio-ffmpeg."""
    if shutil.which(preferred):
        return preferred
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return preferred


def build_invite_url(client_id: int | str, permissions: int = BOT_PERMISSIONS_INT) -> str:
    """Build the OAuth2 invite URL for adding TOCVoice to a Discord server."""
    return (
        f"https://discord.com/oauth2/authorize"
        f"?client_id={client_id}"
        f"&permissions={permissions}"
        f"&scope=bot%20applications.commands"
    )
