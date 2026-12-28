"""Slash commands for TOCVoice Discord Text-to-Speech Bot."""

from __future__ import annotations

import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from tocvoice.config import ALLOWED_RATES, VOICES
from tocvoice.sanitizer import sanitize_text
from tocvoice.settings import SettingsStore
from tocvoice.voice_manager import SpeechRequest, VoiceManager

logger = logging.getLogger(__name__)

VOICE_CHOICES = [
    app_commands.Choice(name=opt.label, value=opt.key) for opt in VOICES.values()
]

RATE_CHOICES = [
    app_commands.Choice(name=f"Rất chậm ({r})" if r == "-40%" else f"Chậm ({r})" if r.startswith("-") else "Bình thường (+0%)" if r == "+0%" else f"Nhanh ({r})", value=r)
    for r in ALLOWED_RATES
]


class TTSCog(commands.Cog):
    """Provides /s and voice control slash commands for TOCVoice."""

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

    @app_commands.command(name="s", description="Đọc văn bản thành giọng nói trong kênh thoại của bạn")
    @app_commands.describe(
        text="Nội dung văn bản muốn TOCVoice đọc",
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
                    f"TOCVoice chưa có quyền **Connect / Speak** trong kênh **{target_channel.name}**.",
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
                f"TOCVoice đang đọc ở kênh **{current_vc.channel.name}**. Hãy đợi đọc xong hoặc dùng `/stop`.",
                ephemeral=True,
            )
            return

        cleaned = sanitize_text(
            text,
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
        if not cleaned:
            await interaction.response.send_message(
                "Không có nội dung hợp lệ để đọc.",
                ephemeral=True,
            )
            return

        guild_settings = self.settings_store.get(guild.id)
        chosen_voice_key = voice.value if voice else guild_settings.voice_key
        chosen_voice = VOICES[chosen_voice_key]

        await interaction.response.defer(thinking=False)

        try:
            position = await player.enqueue(
                target_channel,
                SpeechRequest(
                    text=cleaned,
                    voice_key=chosen_voice_key,
                    rate=guild_settings.rate,
                    author_name=interaction.user.display_name,
                ),
            )
        except discord.ClientException as exc:
            await interaction.followup.send(
                f"Không thể kết nối vào kênh thoại: `{exc}`",
                ephemeral=True,
            )
            return
        except Exception as exc:
            logger.exception("Failed to enqueue /s in guild %s: %s", guild.id, exc)
            await interaction.followup.send(
                f"Đã xảy ra lỗi khi kết nối kênh thoại (`{type(exc).__name__}: {exc}`). Vui lòng thử lại.",
                ephemeral=True,
            )
            return

        queue_note = f" (hàng đợi #{position})" if position > 0 else ""
        await interaction.followup.send(
            f"🔊 **TOCVoice** [{chosen_voice.label}]{queue_note}: {cleaned}"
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
            f"🎙️ Đã đổi giọng đọc mặc định của **TOCVoice** thành: **{name.name}**"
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
            f"⏩ Đã chỉnh tốc độ đọc của **TOCVoice** thành: **{rate.name}**"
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
            await interaction.response.send_message("TOCVoice hiện không đọc câu nào.", ephemeral=True)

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

    @app_commands.command(name="leave", description="Cho TOCVoice rời khỏi kênh thoại")
    async def leave(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        player = self.voice_manager.get_player(interaction.guild)
        disconnected = await player.disconnect()
        if disconnected:
            await interaction.response.send_message("👋 TOCVoice đã rời kênh thoại.")
        else:
            await interaction.response.send_message("TOCVoice chưa ở trong kênh thoại nào.", ephemeral=True)

    @app_commands.command(name="status", description="Xem cấu hình và trạng thái hiện tại của TOCVoice")
    async def status(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            await interaction.response.send_message("Lệnh này chỉ dùng trong máy chủ.", ephemeral=True)
            return
        settings = self.settings_store.get(interaction.guild.id)
        voice_label = VOICES[settings.voice_key].label
        player = self.voice_manager.get_player(interaction.guild)
        vc = player.voice_client
        channel_name = vc.channel.name if (vc and vc.is_connected() and vc.channel) else "Chưa kết nối"

        embed = discord.Embed(title="🔊 Trạng thái TOCVoice", color=discord.Color.blurple())
        embed.add_field(name="Giọng đọc", value=voice_label, inline=True)
        embed.add_field(name="Tốc độ", value=settings.rate, inline=True)
        embed.add_field(name="Kênh thoại", value=channel_name, inline=True)
        embed.add_field(name="Hàng đợi", value=f"{player.queue.qsize()} câu", inline=True)
        await interaction.response.send_message(embed=embed)

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        """Auto-leave voice channel when all human listeners have left."""
        guild = member.guild
        vc = guild.voice_client
        if not isinstance(vc, discord.VoiceClient) or not vc.is_connected() or vc.channel is None:
            return
        # If the bot itself was kicked/disconnected, clear queue state
        if self.bot.user and member.id == self.bot.user.id and after.channel is None:
            await self.voice_manager.cleanup_guild(guild.id)
            return
        # Check remaining non-bot members in the bot's channel
        humans = [m for m in vc.channel.members if not m.bot]
        if not humans:
            logger.info("No human members left in %s (%s); disconnecting.", vc.channel.name, guild.id)
            player = self.voice_manager.get_player(guild)
            await player.disconnect()
