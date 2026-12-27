"""Tests for Discord text sanitization."""

from tocvoice.sanitizer import sanitize_text


def test_sanitize_basic_vietnamese() -> None:
    assert sanitize_text("  Xin chào   mọi người!  ") == "Xin chào mọi người!"


def test_sanitize_urls_and_code_blocks() -> None:
    raw = "Xem link https://example.com/abc và ```print('hi')``` nhé"
    assert sanitize_text(raw) == "Xem link liên kết và đoạn mã nhé"


def test_sanitize_mentions_and_custom_emoji() -> None:
    raw = "Chào <@111> ở <#222> với <@&333> <:cuoi_to:999>"
    cleaned = sanitize_text(
        raw,
        resolve_user=lambda uid: "Nam" if uid == 111 else None,
        resolve_channel=lambda cid: "chung" if cid == 222 else None,
        resolve_role=lambda rid: "Admin" if rid == 333 else None,
    )
    assert cleaned == "Chào Nam ở chung với Admin cuoi to"


def test_sanitize_markdown_and_spoilers() -> None:
    raw = "**Chú ý** ||bí mật|| _nhé_ ~~ok~~"
    assert sanitize_text(raw) == "Chú ý bí mật nhé ok"


def test_sanitize_truncates_at_word_boundary() -> None:
    raw = "một hai ba bốn năm sáu bảy"
    cleaned = sanitize_text(raw, max_length=12)
    assert len(cleaned) <= 12
    assert cleaned == "một hai ba"


def test_sanitize_empty() -> None:
    assert sanitize_text("   ***   ") == ""
