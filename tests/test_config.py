"""Tests for configuration loading and invite URL generation."""

from tocvoice.config import BOT_PERMISSIONS_INT, DEFAULT_RATE, DEFAULT_VOICE_KEY, BotConfig, build_invite_url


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
