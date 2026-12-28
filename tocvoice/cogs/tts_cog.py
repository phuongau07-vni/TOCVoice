"""Slash commands and voice event listeners for TOCVoice Discord TTS Bot."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, Optional, Tuple

import discord
from discord import app_commands
from discord.ext import commands

from tocvoice.config import ALLOWED_RATES, VOICES
from tocvoice.sanitizer import sanitize_text
from tocvoice.settings import SettingsStore
from tocvoice.tts import synthesize_speech_bytes
from tocvoice.voice_manager import SpeechRequest, VoiceManager

logger = logging.getLogger(__name__)

VOICE_CHOICES = [
    app_commands.Choice(name=opt.label, value=opt.key) for opt in VOICES.values()
]

RATE_CHOICES = [
    app_commands.Choice(
        name=(
            f"Rất chậm ({r})"
            if r == "-40%"
            else f"Chậm ({r})"
            if r.startswith("-")
            else "Bình thường (+0%)"
            if r == "+0%"
            else f"Nhanh ({r})"
        ),
        value=r,
    )
    for r in ALLOWED_RATES
]

TOGGLE_CHOICES = [
    app_commands.Choice(name="Bật", value="on"),
    app_commands.Choice(name="Tắt", value="off"),
]

GREET_COOLDOWN_SECONDS = 5.0


class TTSCog(commands.Cog):
    """Provides /s, /autoread, /greet, and voice control slash commands for TOCVoice."""

    def __init__(
        self,
        bot: commands.Bot,
        *,
        voice_manager: VoiceManager,
        settings_store: SettingsStore,
        max_text_length: int = 300,
    ) -> None:
        self.bot = bot
        self.voice_manager = voice_manager
        self.settings_store = settings_store
        self.max_text_length = max_text_length
        self._greet_cooldowns: Dict[Tuple[int, int], float] = {}

    def _clean_text(self, guild: discord.Guild, raw_text: str) -> str:
        return sanitize_text(
            raw_text,
            max_length=self.max_text_length,
            resolve_user=lambda uid: (
                m.display_name if (m := guild.get_member(uid)) else None
            ),
            resolve_role=lambda rid: (
                r.name if (r := guild.get_role(rid)) else None
            ),
            resolve_channel=lambda cid: (
                c.name if (c := guild.get_channel(cid)) else None
            ),
        )

    @app_commands.command(name="s", description="Đọc văn bản thành giọng nói trong kênh thoại của bạn")
    @app_commands.describe(
        text="Nội dung văn bản muốn bot đọc",
        voice="Tuỳ chọn đổi giọng đọc riêng cho câu này",
    )
    @app_commands.choices(voice=VOICE_CHOICES)
    async def speak(
        self,
        interaction: discord.Interaction,
        text: str,
        voice: Optional[app_commands.Choice[str]] = None,
    ) -> None:
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message(
                "Lệnh `/s` chỉ dùng được trong máy chủ Discord.",
                ephemeral=True,
            )
            return

        voice_state = interaction.user.voice
        if voice_state is None or voice_state.channel is None:
            await interaction.response.send_message(
                "Bạn cần vào một **kênh thoại (Voice Channel)** trước khi dùng `/s`.",
                ephemeral=True,
            )
            return

        target_channel = voice_state.channel
        me = interaction.guild.me
        if me is not None:
            perms = target_channel.permissions_for(me)
            if not perms.connect or not perms.speak:
                await interaction.response.send_message(
                    f"Bot chưa có quyền **Connect / Speak** trong kênh **{target_channel.name}**.",
                    ephemeral=True,
                )
                return

        guild = interaction.guild
        player = self.voice_manager.get_player(guild)
        current_vc = player.voice_client
        if (
            current_vc
            and current_vc.is_connected()
            and current_vc.channel != target_channel
            and player.is_busy
        ):
            await interaction.response.send_message(
                f"Bot đang đọc ở kênh **{current_vc.channel.name}**. Hãy đợi đọc xong hoặc dùng `/stop`.",
                ephemeral=True,
            )
            return

        cleaned = self._clean_text(guild, text)
        if not cleaned:
            await interaction.response.send_message(
                "Không có nội dung hợp lệ để đọc.",
                ephemeral=True,
            )
            return

        guild_settings = self.settings_store.get(guild.id)
        chosen_voice_key = voice.value if voice else guild_settings.voice_key
        chosen_voice = VOICES[chosen_voice_key]

        # Start TTS synthesis immediately so it overlaps with Discord interaction ACK & voice connect
        audio_task = asyncio.create_task(
            synthesize_speech_bytes(
                cleaned,
                voice_key=chosen_voice_key,
                rate=guild_settings.rate,
            ),
            name=f"tocvoice-tts-{guild.id}",
        )

        await interaction.response.defer(thinking=False)

        try:
            position = await player.enqueue(
                target_channel,
                SpeechRequest(
                    text=cleaned,
                    voice_key=chosen_voice_key,
                    rate=guild_settings.rate,
                    author_name=interaction.user.display_name,
                    audio_task=audio_task,
                ),
            )
        except discord.ClientException as exc:
            if not audio_task.done():
                audio_task.cancel()
            await interaction.followup.send(
                f"Không thể kết nối vào kênh thoại: `{exc}`",
                ephemeral=True,
            )
            return
        except Exception as exc:
            if not audio_task.done():
                audio_task.cancel()
            logger.exception("Failed to enqueue /s in guild %s: %s", guild.id, exc)
            await interaction.followup.send(
                f"Đã xảy ra lỗi khi kết nối kênh thoại (`{type(exc).__name__}: {exc}`). Vui lòng thử lại.",
                ephemeral=True,
            )
            return

        queue_note = f" (hàng đợi #{position})" if position > 0 else ""
        bot_name = interaction.guild.me.display_name if interaction.guild.me else "TOCVoice"
        await interaction.followup.send(
            f"🔊 **{bot_name}** [{chosen_voice.label}]{queue_note}: {cleaned}"
        )

    @app_commands.command(
        name="autoread",
        description="Bật/tắt chế độ tự đọc tin nhắn ở 1 kênh text mà không cần gõ /s",
    )
    @app_commands.describe(
        action="Chọn Bật hoặc Tắt chế độ tự đọc kênh",
        channel="Kênh text muốn tự đọc (bỏ trống sẽ chọn kênh hiện tại)",
    )
    @app_commands.choices(action=TOGGLE_CHOICES)
    async def autoread(
        self,
        interaction: discord.Interaction,
        action: app_commands.Choice[str],
        channel: Optional[discord.TextChannel] = None,
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return

        if action.value == "off":
            self.settings_store.set_auto_read_channel(interaction.guild.id, None)
            await interaction.response.send_message("🔇 Đã **tắt** chế độ tự đọc kênh chat.")
            return

        target = channel or (
            interaction.channel if isinstance(interaction.channel, discord.TextChannel) else None
        )
        if target is None:
            await interaction.response.send_message(
                "Vui lòng chọn một **kênh text** hợp lệ để bật tự đọc.",
                ephemeral=True,
            )
            return

        self.settings_store.set_auto_read_channel(interaction.guild.id, target.id)
        warning = ""
        if not self.bot.intents.message_content:
            warning = (
                "\n\n⚠️ **Lưu ý:** Bạn cần bật **Message Content Intent** trong "
                "Discord Developer Portal → mục **Bot** rồi khởi động lại bot thì tính năng tự đọc kênh mới nhận được nội dung tin nhắn."
            )
        await interaction.response.send_message(
            f"💬 Đã **bật** chế độ tự đọc cho kênh {target.mention}. "
            f"Mọi người đang ở trong phòng thoại chỉ cần nhắn trực tiếp vào kênh này là bot tự đọc luôn!{warning}"
        )

    @app_commands.command(
        name="greet",
        description="Bật/tắt tự động chào khi có người vào hoặc rời phòng thoại",
    )
    @app_commands.describe(action="Chọn Bật hoặc Tắt thông báo vào/ra phòng")
    @app_commands.choices(action=TOGGLE_CHOICES)
    async def greet(
        self,
        interaction: discord.Interaction,
        action: app_commands.Choice[str],
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        enabled = action.value == "on"
        self.settings_store.set_greet_enabled(interaction.guild.id, enabled)
        state_text = "bật" if enabled else "tắt"
        emoji = "👋" if enabled else "🔕"
        await interaction.response.send_message(
            f"{emoji} Đã **{state_text}** tính năng chào khi có người vào/rời phòng thoại."
        )

    @app_commands.command(name="voice", description="Đổi giọng đọc mặc định cho máy chủ")
    @app_commands.describe(name="Chọn giọng đọc mặc định")
    @app_commands.choices(name=VOICE_CHOICES)
    async def set_voice(
        self,
        interaction: discord.Interaction,
        name: app_commands.Choice[str],
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        self.settings_store.set_voice(interaction.guild.id, name.value)
        await interaction.response.send_message(
            f"🎙️ Đã đổi giọng đọc mặc định thành: **{name.name}**"
        )

    @app_commands.command(name="speed", description="Điều chỉnh tốc độ đọc mặc định cho máy chủ")
    @app_commands.describe(rate="Tốc độ đọc (mặc định +0%)")
    @app_commands.choices(rate=RATE_CHOICES)
    async def set_speed(
        self,
        interaction: discord.Interaction,
        rate: app_commands.Choice[str],
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        self.settings_store.set_rate(interaction.guild.id, rate.value)
        await interaction.response.send_message(
            f"⏩ Đã chỉnh tốc độ đọc thành: **{rate.name}**"
        )

    @app_commands.command(name="skip", description="Bỏ qua câu đang đọc hiện tại")
    async def skip(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        player = self.voice_manager.get_player(interaction.guild)
        if player.skip():
            await interaction.response.send_message("⏭️ Đã bỏ qua câu đang đọc.")
        else:
            await interaction.response.send_message("Bot hiện không đọc câu nào.", ephemeral=True)

    @app_commands.command(name="stop", description="Dừng đọc và xóa toàn bộ hàng đợi")
    async def stop(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        player = self.voice_manager.get_player(interaction.guild)
        cleared = await player.stop_and_clear()
        await interaction.response.send_message(
            f"⏹️ Đã dừng đọc và xóa **{cleared}** câu trong hàng đợi."
        )

    @app_commands.command(name="leave", description="Cho bot rời khỏi kênh thoại")
    async def leave(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        player = self.voice_manager.get_player(interaction.guild)
        disconnected = await player.disconnect()
        if disconnected:
            await interaction.response.send_message("👋 Đã rời kênh thoại.")
        else:
            await interaction.response.send_message("Bot chưa ở trong kênh thoại nào.", ephemeral=True)

    @app_commands.command(name="status", description="Xem cấu hình và trạng thái hiện tại của bot")
    async def status(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        settings = self.settings_store.get(interaction.guild.id)
        voice_label = VOICES[settings.voice_key].label
        player = self.voice_manager.get_player(interaction.guild)
        vc = player.voice_client
        channel_name = vc.channel.name if (vc and vc.is_connected() and vc.channel) else "Chưa kết nối"
        auto_read_text = (
            f"<#{settings.auto_read_channel_id}>" if settings.auto_read_channel_id else "Đang tắt"
        )
        greet_text = "Đang bật" if settings.greet_enabled else "Đang tắt"

        bot_name = interaction.guild.me.display_name if interaction.guild.me else "TOCVoice"
        embed = discord.Embed(title=f"🔊 Trạng thái {bot_name}", color=discord.Color.blurple())
        embed.add_field(name="Giọng đọc", value=voice_label, inline=True)
        embed.add_field(name="Tốc độ", value=settings.rate, inline=True)
        embed.add_field(name="Kênh thoại", value=channel_name, inline=True)
        embed.add_field(name="Hàng đợi", value=f"{player.queue.qsize()} câu", inline=True)
        embed.add_field(name="Tự đọc kênh (/autoread)", value=auto_read_text, inline=True)
        embed.add_field(name="Chào vào/ra (/greet)", value=greet_text, inline=True)
        await interaction.response.send_message(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Auto-read normal messages posted in the configured auto-read text channel."""
        if message.author.bot or message.guild is None:
            return
        if not isinstance(message.author, discord.Member):
            return

        settings = self.settings_store.get(message.guild.id)
        if settings.auto_read_channel_id != message.channel.id:
            return

        raw = message.content.strip()
        if not raw or raw.startswith(("/", "!")):
            return

        voice_state = message.author.voice
        if voice_state is None or voice_state.channel is None:
            return

        target_channel = voice_state.channel
        me = message.guild.me
        if me is not None:
            perms = target_channel.permissions_for(me)
            if not perms.connect or not perms.speak:
                return

        player = self.voice_manager.get_player(message.guild)
        current_vc = player.voice_client
        if (
            current_vc
            and current_vc.is_connected()
            and current_vc.channel != target_channel
            and player.is_busy
        ):
            return

        cleaned = self._clean_text(message.guild, raw)
        if not cleaned:
            return

        try:
            await player.enqueue(
                target_channel,
                SpeechRequest(
                    text=cleaned,
                    voice_key=settings.voice_key,
                    rate=settings.rate,
                    author_name=message.author.display_name,
                ),
            )
        except Exception as exc:
            logger.warning("Auto-read enqueue failed in guild %s: %s", message.guild.id, exc)

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        """Greet members joining/leaving the bot's voice channel, and auto-leave when empty."""
        guild = member.guild
        vc = guild.voice_client
        if not isinstance(vc, discord.VoiceClient) or not vc.is_connected() or vc.channel is None:
            return

        # If the bot itself was kicked/disconnected, clear queue state
        if self.bot.user and member.id == self.bot.user.id and after.channel is None:
            await self.voice_manager.cleanup_guild(guild.id)
            return

        if member.bot:
            return

        # Auto-leave if no human members remain in the bot's channel
        humans = [m for m in vc.channel.members if not m.bot]
        if not humans:
            logger.info("No human members left in %s (%s); disconnecting.", vc.channel.name, guild.id)
            player = self.voice_manager.get_player(guild)
            await player.disconnect()
            return

        settings = self.settings_store.get(guild.id)
        if not settings.greet_enabled:
            return

        joined_bot_channel = before.channel != vc.channel and after.channel == vc.channel
        left_bot_channel = before.channel == vc.channel and after.channel != vc.channel
        if not joined_bot_channel and not left_bot_channel:
            return

        now = time.monotonic()
        cooldown_key = (guild.id, member.id)
        last_time = self._greet_cooldowns.get(cooldown_key, 0.0)
        if now - last_time < GREET_COOLDOWN_SECONDS:
            return
        self._greet_cooldowns[cooldown_key] = now

        spoken_name = sanitize_text(
            member.display_name,
            max_length=50,
            expand_slang=False,
        ) or "một thành viên"

        greeting_text = (
            f"Chào mừng {spoken_name} đã vào phòng!"
            if joined_bot_channel
            else f"{spoken_name} vừa rời phòng."
        )

        player = self.voice_manager.get_player(guild)
        try:
            await player.enqueue(
                vc.channel,
                SpeechRequest(
                    text=greeting_text,
                    voice_key=settings.voice_key,
                    rate=settings.rate,
                    author_name=member.display_name,
                ),
            )
        except Exception as exc:
            logger.warning("Failed to enqueue greeting in guild %s: %s", guild.id, exc)
