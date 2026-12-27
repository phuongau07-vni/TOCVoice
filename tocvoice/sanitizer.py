"""Text sanitization utilities so Discord markup reads naturally in TTS."""

from __future__ import annotations

import re
from typing import Callable

URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
CUSTOM_EMOJI_PATTERN = re.compile(r"<a?:([a-zA-Z0-9_]+):\d+>")
USER_MENTION_PATTERN = re.compile(r"<@!?(\d+)>")
ROLE_MENTION_PATTERN = re.compile(r"<@&(\d+)>")
CHANNEL_MENTION_PATTERN = re.compile(r"<#(\d+)>")
CODE_BLOCK_PATTERN = re.compile(r"```[\s\S]*?```")
SPOILER_PATTERN = re.compile(r"\|\|(.*?)\|\|", re.DOTALL)
WHITESPACE_PATTERN = re.compile(r"\s+")


def sanitize_text(
    raw_text: str,
    *,
    max_length: int = 300,
    resolve_user: Callable[[int], str | None] | None = None,
    resolve_role: Callable[[int], str | None] | None = None,
    resolve_channel: Callable[[int], str | None] | None = None,
) -> str:
    """Clean Discord formatting, mentions, emojis, and URLs for natural speech."""
    text = raw_text.strip()
    if not text:
        return ""

    # Replace fenced code blocks with a short spoken placeholder
    text = CODE_BLOCK_PATTERN.sub(" đoạn mã ", text)

    # Replace URLs so TTS does not spell out long links
    text = URL_PATTERN.sub(" liên kết ", text)

    # Convert custom emojis <:smile:123> -> smile
    text = CUSTOM_EMOJI_PATTERN.sub(lambda m: f" {m.group(1).replace('_', ' ')} ", text)

    # Resolve mentions when resolvers are provided
    def _replace_user(match: re.Match[str]) -> str:
        uid = int(match.group(1))
        name = resolve_user(uid) if resolve_user else None
        return name if name else "ai đó"

    def _replace_role(match: re.Match[str]) -> str:
        rid = int(match.group(1))
        name = resolve_role(rid) if resolve_role else None
        return name if name else "vai trò"

    def _replace_channel(match: re.Match[str]) -> str:
        cid = int(match.group(1))
        name = resolve_channel(cid) if resolve_channel else None
        return name if name else "kênh"

    text = USER_MENTION_PATTERN.sub(_replace_user, text)
    text = ROLE_MENTION_PATTERN.sub(_replace_role, text)
    text = CHANNEL_MENTION_PATTERN.sub(_replace_channel, text)

    # Unwrap spoilers and strip markdown emphasis symbols
    text = SPOILER_PATTERN.sub(r"\1", text)
    text = re.sub(r"[*_~`>]", "", text)

    # Normalize whitespace
    text = WHITESPACE_PATTERN.sub(" ", text).strip()

    if len(text) > max_length:
        trimmed = text[:max_length].rsplit(" ", 1)[0].strip()
        text = trimmed if trimmed else text[:max_length]

    return text
