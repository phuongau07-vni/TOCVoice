"""Text sanitization and Vietnamese abbreviation/slang expansion for natural TTS."""

from __future__ import annotations

import re
from typing import Callable, Dict

URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
CUSTOM_EMOJI_PATTERN = re.compile(r"<a?:([a-zA-Z0-9_]+):\d+>")
USER_MENTION_PATTERN = re.compile(r"<@!?(\d+)>")
ROLE_MENTION_PATTERN = re.compile(r"<@&(\d+)>")
CHANNEL_MENTION_PATTERN = re.compile(r"<#(\d+)>")
CODE_BLOCK_PATTERN = re.compile(r"```[\s\S]*?```")
SPOILER_PATTERN = re.compile(r"\|\|(.*?)\|\|", re.DOTALL)
WHITESPACE_PATTERN = re.compile(r"\s+")

# Common Vietnamese shorthand and gaming slang mapped to natural spoken Vietnamese
VIETNAMESE_ABBREVIATIONS: Dict[str, str] = {
    # Negation & common words
    "ko": "không",
    "k": "không",
    "kh": "không",
    "khg": "không",
    "khong": "không",
    "hok": "không",
    "dc": "được",
    "đc": "được",
    "dk": "được",
    "vs": "với",
    "ntn": "như thế nào",
    "ns": "nói",
    "r": "rồi",
    "z": "vậy",
    "cx": "cũng",
    "cg": "cũng",
    "dg": "đang",
    "đg": "đang",
    "ng": "người",
    "ngta": "người ta",
    "mn": "mọi người",
    "ae": "anh em",
    "ace": "anh chị em",
    "mk": "mình",
    "bn": "bạn",
    "bt": "bình thường",
    "bth": "bình thường",
    "bh": "bao giờ",
    "trc": "trước",
    "nhìu": "nhiều",
    "nhiu": "nhiều",
    "j": "gì",
    "gj": "gì",
    "hqua": "hôm qua",
    "hnay": "hôm nay",
    "t2": "thứ hai",
    "t3": "thứ ba",
    "t4": "thứ tư",
    "t5": "thứ năm",
    "t6": "thứ sáu",
    "t7": "thứ bảy",
    "cn": "chủ nhật",
    # Polite / chat shorthand
    "tks": "cảm ơn",
    "thx": "cảm ơn",
    "ty": "cảm ơn",
    "sr": "xin lỗi",
    "sry": "xin lỗi",
    "ib": "nhắn tin riêng",
    "rep": "trả lời",
    "cmt": "bình luận",
    "acc": "tài khoản",
    "stt": "trạng thái",
    "avt": "ảnh đại diện",
    "sd": "sử dụng",
    "sdt": "số điện thoại",
    "sđt": "số điện thoại",
    # Gaming & laughter
    "afk": "đi vắng",
    "brb": "đi lát quay lại",
    "gg": "gút gêm",
    "ggwp": "gút gêm chơi hay lắm",
    "ez": "dễ ợt",
    "sp": "hỗ trợ",
    "kk": "ha ha",
    "kkk": "ha ha ha",
    "kkkk": "ha ha ha",
}

_TIME_HHMM_PATTERN = re.compile(r"(?<!\w)(\d{1,2})h(\d{1,2})(?!\w)", re.IGNORECASE)
_TIME_HH_PATTERN = re.compile(r"(?<!\w)(\d{1,2})h(?!\w)", re.IGNORECASE)
_PRICE_K_PATTERN = re.compile(r"(?<!\w)(\d+)k(?!\w)", re.IGNORECASE)
_ABBREV_PATTERN = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(VIETNAMESE_ABBREVIATIONS, key=len, reverse=True)) + r")(?!\w)",
    re.IGNORECASE,
)


def expand_abbreviations(text: str) -> str:
    """Expand common Vietnamese chat shorthand and gaming slang for natural speech."""
    text = _TIME_HHMM_PATTERN.sub(r"\1 giờ \2", text)
    text = _TIME_HH_PATTERN.sub(r"\1 giờ", text)
    text = _PRICE_K_PATTERN.sub(r"\1 nghìn", text)
    text = _ABBREV_PATTERN.sub(lambda m: VIETNAMESE_ABBREVIATIONS[m.group(1).lower()], text)
    return text


def sanitize_text(
    raw_text: str,
    *,
    max_length: int = 300,
    expand_slang: bool = True,
    resolve_user: Callable[[int], str | None] | None = None,
    resolve_role: Callable[[int], str | None] | None = None,
    resolve_channel: Callable[[int], str | None] | None = None,
) -> str:
    """Clean Discord formatting, mentions, emojis, URLs, and chat shorthand for natural speech."""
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

    # Expand Vietnamese chat abbreviations and gaming slang
    if expand_slang:
        text = expand_abbreviations(text)

    # Normalize whitespace
    text = WHITESPACE_PATTERN.sub(" ", text).strip()

    if len(text) > max_length:
        trimmed = text[:max_length].rsplit(" ", 1)[0].strip()
        text = trimmed if trimmed else text[:max_length]

    return text
