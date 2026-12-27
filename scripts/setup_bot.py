"""Verify DISCORD_TOKEN via Discord API and print the TOCVoice invite URL."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

# Allow running directly as `python scripts/setup_bot.py`
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tocvoice.config import build_invite_url  # noqa: E402

DISCORD_API_BASE = "https://discord.com/api/v10"


def _api_get(endpoint: str, token: str) -> dict:
    req = urllib.request.Request(
        f"{DISCORD_API_BASE}{endpoint}",
        headers={
            "Authorization": f"Bot {token}",
            "User-Agent": "TOCVoice (https://github.com, 1.0)",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    load_dotenv(ROOT / ".env")
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token:
        print("Chưa tìm thấy DISCORD_TOKEN trong file .env hoặc biến môi trường.")
        print("Hướng dẫn:")
        print("  1. Mở https://discord.com/developers/applications")
        print("  2. Tạo Application tên TOCVoice -> mục Bot -> Reset Token để lấy Bot Token")
        print("  3. Tạo file .env với dòng: DISCORD_TOKEN=<token_cua_ban>")
        sys.exit(1)

    try:
        bot_user = _api_get("/users/@me", token)
        app_info = _api_get("/oauth2/applications/@me", token)
    except urllib.error.HTTPError as exc:
        print(f"Token không hợp lệ hoặc bị từ chối (HTTP {exc.code}). Hãy kiểm tra lại DISCORD_TOKEN.")
        sys.exit(1)
    except Exception as exc:
        print(f"Không thể kết nối Discord API: {exc}")
        sys.exit(1)

    client_id = app_info.get("id") or bot_user.get("id")
    username = bot_user.get("username", "TOCVoice")
    invite_url = build_invite_url(client_id)

    print("=== XÁC THỰC BOT THÀNH CÔNG ===")
    print(f"Tên Bot       : {username}")
    print(f"Application ID: {client_id}")
    print(f"Link mời Bot  : {invite_url}")
    print("\nMở link trên bằng trình duyệt, chọn máy chủ Discord của bạn và nhấn Authorize để thêm TOCVoice.")


if __name__ == "__main__":
    main()
