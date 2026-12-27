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
