"""Tests for configuration loading and invite URL generation."""

from pathlib import Path

from tocvoice.config import (
    BOT_PERMISSIONS_INT,
    DEFAULT_RATE,
    DEFAULT_VOICE_KEY,
    BotConfig,
    build_invite_url,
    read_token_file,
    resolve_ffmpeg_executable,
)


def test_build_invite_url() -> None:
    url = build_invite_url("1234567890")
    assert "client_id=1234567890" in url
    assert f"permissions={BOT_PERMISSIONS_INT}" in url
    assert "scope=bot%20applications.commands" in url


def test_bot_config_defaults(monkeypatch) -> None:
    monkeypatch.setenv("DISCORD_TOKEN", "test-token")
    monkeypatch.delenv("DISCORD_GUILD_ID", raising=False)
    monkeypatch.setenv("DEFAULT_VOICE", "invalid_voice")
    monkeypatch.setenv("DEFAULT_RATE", "invalid_rate")

    cfg = BotConfig.from_env()
    assert cfg.token == "test-token"
    assert cfg.guild_id is None
    assert cfg.default_voice == DEFAULT_VOICE_KEY
    assert cfg.default_rate == DEFAULT_RATE


def test_resolve_ffmpeg_returns_string() -> None:
    exe = resolve_ffmpeg_executable("nonexistent_ffmpeg_binary_xyz")
    assert isinstance(exe, str) and len(exe) > 0


def test_read_token_file_formats(tmp_path: Path) -> None:
    kv_file = tmp_path / "kv.txt"
    kv_file.write_text("# comment\nDISCORD_TOKEN=abc.123.xyz\n", encoding="utf-8")
    assert read_token_file(kv_file) == "abc.123.xyz"

    raw_file = tmp_path / "raw.txt"
    raw_file.write_text("  raw.token.value  \n", encoding="utf-8")
    assert read_token_file(raw_file) == "raw.token.value"

    placeholder_file = tmp_path / "placeholder.txt"
    placeholder_file.write_text("DISCORD_TOKEN=DAN_TOKEN_CUA_ANH_VAO_DAY\n", encoding="utf-8")
    assert read_token_file(placeholder_file) == ""
