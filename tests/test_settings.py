"""Tests for per-guild settings persistence."""

from pathlib import Path

import pytest

from tocvoice.config import DEFAULT_RATE, DEFAULT_VOICE_KEY
from tocvoice.settings import SettingsStore


def test_settings_defaults_and_persistence(tmp_path: Path) -> None:
    store_file = tmp_path / "guild_settings.json"
    store = SettingsStore(store_file)

    default = store.get(123)
    assert default.voice_key == DEFAULT_VOICE_KEY
    assert default.rate == DEFAULT_RATE

    store.set_voice(123, "vi_male")
    store.set_rate(123, "+20%")

    reloaded = SettingsStore(store_file)
    loaded = reloaded.get(123)
    assert loaded.voice_key == "vi_male"
    assert loaded.rate == "+20%"


def test_settings_rejects_invalid_values(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "guild_settings.json")
    with pytest.raises(ValueError):
        store.set_voice(1, "nonexistent")
    with pytest.raises(ValueError):
        store.set_rate(1, "+999%")


def test_settings_autoread_and_greet_persistence(tmp_path: Path) -> None:
    store_file = tmp_path / "guild_settings.json"
    store = SettingsStore(store_file)

    assert store.get(456).auto_read_channel_id is None
    assert store.get(456).greet_enabled is True

    store.set_auto_read_channel(456, 999888777)
    store.set_greet_enabled(456, False)

    reloaded = SettingsStore(store_file)
    loaded = reloaded.get(456)
    assert loaded.auto_read_channel_id == 999888777
    assert loaded.greet_enabled is False

    reloaded.set_auto_read_channel(456, None)
    assert SettingsStore(store_file).get(456).auto_read_channel_id is None
