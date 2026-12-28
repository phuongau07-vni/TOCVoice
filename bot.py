"""Entrypoint for the TOCVoice Discord Text-to-Speech bot."""

from __future__ import annotations

import logging
import shutil
import sys

import discord
from discord.ext import commands

from tocvoice.cogs.tts_cog import TTSCog
from tocvoice.config import BotConfig, build_invite_url
from tocvoice.settings import SettingsStore
from tocvoice.voice_manager import VoiceManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("tocvoice")


class TOCVoiceBot(commands.Bot):
    """Discord bot specialized in text-to-speech via /s."""

    def __init__(self, config: BotConfig) -> None:
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)
        self.config = config
        self.settings_store = SettingsStore(
            config.data_dir / "guild_settings.json",
            default_voice=config.default_voice,
            default_rate=config.default_rate,
        )
        self.voice_manager = VoiceManager(
            idle_timeout_seconds=config.idle_timeout_seconds,
            ffmpeg_executable=config.ffmpeg_executable,
        )

    async def setup_hook(self) -> None:
        await self.add_cog(
            TTSCog(
                self,
                voice_manager=self.voice_manager,
                settings_store=self.settings_store,
                max_text_length=self.config.max_text_length,
            )
        )

        if self.config.guild_id:
            guild = discord.Object(id=self.config.guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            logger.info("Synced %d slash command(s) to guild %s.", len(synced), self.config.guild_id)
        else:
            synced = await self.tree.sync()
            logger.info("Synced %d global slash command(s).", len(synced))

    async def on_ready(self) -> None:
        if self.user is None:
            return
        invite_url = build_invite_url(self.application_id or self.user.id)
        logger.info("Logged in as %s (ID: %s)", self.user, self.user.id)
        logger.info("Invite TOCVoice to your server: %s", invite_url)
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.listening,
                name="/s <nội dung>",
            )
        )


def main() -> None:
    config = BotConfig.from_env()
    if not config.token:
        logger.error(
            "Thiếu biến môi trường DISCORD_TOKEN. "
            "Hãy tạo file .env từ .env.example và dán Bot Token từ Discord Developer Portal."
        )
        sys.exit(1)

    from pathlib import Path

    if shutil.which(config.ffmpeg_executable) is None and not Path(config.ffmpeg_executable).is_file():
        logger.warning(
            "Không tìm thấy '%s'. TOCVoice cần FFmpeg để phát âm thanh vào kênh thoại.",
            config.ffmpeg_executable,
        )
    else:
        logger.info("Using FFmpeg executable: %s", config.ffmpeg_executable)

    bot = TOCVoiceBot(config)
    bot.run(config.token, log_handler=None)


if __name__ == "__main__":
    main()
